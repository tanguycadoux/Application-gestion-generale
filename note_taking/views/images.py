"""Pages et actions des images : liste, détail, suppression, suggestions de
l'éditeur (#90), image collée (#196) et images importées depuis la liste (#321)."""

from django.contrib import messages
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import DetailView, ListView

from core.exceptions import AppError
from core.suggestions import rank_by_name
from images.exceptions import ImageError
from images.models import Image
from images.services import delete_image as delete_image_service
from images.services import download_filename

from .. import importing
from ..captures import import_capture
from ..models import Note


class ImageList(ListView):
    model = Image
    context_object_name = "images"
    template_name = "note_taking/images_list.html"


class ImageDetail(DetailView):
    model = Image
    context_object_name = "image"
    template_name = "note_taking/image_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["notes"] = (
            Note.objects.filter(passages__images=self.object)
            .distinct()
            .order_by("date")
        )
        return context


@require_POST
def delete_image(request, pk):
    """Supprime une image inutilisée ; une image utilisée est refusée."""
    image = get_object_or_404(Image, pk=pk)
    name = image.name
    try:
        delete_image_service(image)
    except AppError as e:
        messages.error(request, str(e))
        return redirect("note_taking:image_detail", pk=pk)
    messages.success(request, f"L'image « {name} » est supprimée.")
    return redirect("note_taking:images_list")


@require_GET
def image_suggestions(request):
    """Les images, pour les suggestions de l'éditeur (#90) : la référence à écrire
    dans la note et l'adresse de la vignette ; `?q=` filtre par nom."""
    images = rank_by_name(
        Image.objects.all(), request.GET.get("q", ""), lambda image: image.name
    )
    return JsonResponse(
        {
            "results": [
                {
                    "name": image.name,
                    "reference": f"images/{image.name}",
                    "url": image.file.url,
                }
                for image in images
            ]
        }
    )


@require_POST
def image_capture(request):
    """Importe une image collée ou déposée (#196) : l'éditeur insère la référence
    renvoyée ; la page des images se recharge ensuite (`notify`) et y affiche le
    message de succès ou de refus."""
    notify = bool(request.POST.get("notify"))

    def refuse(text: str):
        if notify:
            messages.error(request, text)
        return JsonResponse({"error": text}, status=400)

    file = request.FILES.get("image")
    if file is None:
        return refuse("Aucune image reçue.")
    try:
        image = import_capture(file)
    except ImageError as e:
        return refuse(str(e))
    if notify:
        messages.success(request, f"L'image « {image.name} » est importée.")
    return JsonResponse(
        {
            "name": image.name,
            "reference": f"images/{image.name}",
            "url": image.file.url,
        },
        status=201,
    )


@require_GET
def download_image(request, pk: int):
    """Le fichier d'une image en pièce jointe, sous le nom de sa légende (#516) :
    `?name=`, calculé au rendu de la note, nettoyé ici."""
    image = get_object_or_404(Image, pk=pk)
    return FileResponse(
        image.file.open("rb"),
        as_attachment=True,
        filename=download_filename(image, request.GET.get("name", "")),
    )


@require_POST
def import_images(request):
    """Importe les images choisies ou déposées sur la page des images (#321), sous
    leur nom d'origine, puis le compte rendu."""
    files = request.FILES.getlist("import_images")
    if not files:
        messages.warning(request, "Aucun fichier sélectionné.")
        return redirect("note_taking:images_list")
    return render(
        request,
        "note_taking/images_import_report.html",
        {"report": importing.import_image_files(files)},
    )
