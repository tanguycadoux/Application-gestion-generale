"""Pages et actions des images : liste, détail, suppression, renommage (#197),
suggestions de l'éditeur (#90), image collée (#196), images importées depuis la
liste (#321) et suppression des images inutilisées (#395)."""

from pathlib import PurePosixPath

from django.contrib import messages
from django.db.models import Count, F
from django.db.models.functions import Lower
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import DetailView, ListView

from core.exceptions import AppError
from core.suggestions import rank_by_name
from core.tables import Column, Sort, Sorting
from images.exceptions import ImageError
from images.models import Image
from images.services import delete_image as delete_image_service
from images.services import download_filename

from .. import importing
from ..captures import import_capture
from ..image_renaming import rename_image as rename_image_service
from ..models import Note
from ..unused_images import (
    confirm_text,
    deleted_text,
    find_unused_images,
    recent_kept_text,
)
from ..unused_images import delete_unused_images as delete_unused_images_service

IMAGE_SORTING = Sorting(
    {
        "name": Column(Lower("name")),
        "created": Column(F("created_at"), descending_first=True),
    },
    default=Sort("name"),
    ties=[F("name")],
)
# Les tris proposés, dans le menu de la page (#537).
SORT_CHOICES = [
    ("name", "Nom, de A à Z"),
    ("-name", "Nom, de Z à A"),
    ("-created", "Import, les plus récentes d'abord"),
    ("created", "Import, les plus anciennes d'abord"),
]


class ImageList(ListView):
    """Les images ; `?filter=unused` n'affiche que les inutilisées (#395), `?q=`
    celles dont le nom contient un texte et `?sort=` les trie (#537)."""

    model = Image
    context_object_name = "images"
    template_name = "note_taking/images_list.html"

    def get(self, request, *args, **kwargs):
        self.unused = find_unused_images()
        self.unused_only = request.GET.get("filter") == "unused"
        self.query = request.GET.get("q", "").strip()
        self.sort = IMAGE_SORTING.read(request.GET.get("sort"))
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        images = Image.objects.annotate(
            note_count=Count("passages__note", distinct=True)
        )
        if self.unused_only:
            images = images.filter(pk__in=[image.pk for image in self.unused.all])
        if self.query:
            images = images.filter(name__icontains=self.query)
        return IMAGE_SORTING.apply(images, self.sort)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unused_only"] = self.unused_only
        context["oob"] = bool(self.request.htmx)
        context["unused_pks"] = {image.pk for image in self.unused.all}
        context["query"] = self.query
        context["sort"] = self.sort.param
        context["sort_choices"] = SORT_CHOICES
        context["image_count"] = Image.objects.count()
        context["unused_count"] = len(self.unused.all)
        context["not_deletable"] = not self.unused.deletable
        context["delete_unused_label"] = (
            f"Supprimer les images inutilisées ({len(self.unused.deletable)})"
        )
        context["delete_unused_confirm"] = confirm_text(self.unused)
        context["recent_kept"] = recent_kept_text(self.unused)
        return context

    def get_template_names(self):
        # Une réponse htmx ne remplace que les vignettes et le filtre (#537).
        if self.request.htmx:
            return ["note_taking/images_list_results.html"]
        return super().get_template_names()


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
        # Le renommage (#197) change le nom, pas l'extension.
        name = PurePosixPath(self.object.name)
        context["name_stem"] = name.stem if name.suffix else name.name
        context["name_suffix"] = name.suffix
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


@require_POST
def delete_unused_images(request):
    """Supprime d'un coup les images inutilisées, sauf les récentes (#395)."""
    try:
        unused = delete_unused_images_service()
    except AppError as e:
        messages.error(request, str(e))
    else:
        if unused.deletable:
            messages.success(request, deleted_text(unused))
        else:
            messages.info(request, deleted_text(unused))
    return redirect("note_taking:images_list")


@require_POST
def rename_image(request, pk):
    """Renomme une image et réécrit ses références dans les notes (#197)."""
    image = get_object_or_404(Image, pk=pk)
    try:
        report = rename_image_service(image, request.POST.get("name", ""))
    except AppError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, report)
    return redirect("note_taking:image_detail", pk=pk)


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
