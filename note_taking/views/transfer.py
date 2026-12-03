"""Import et export : fichiers importés, version importée gardée à la place de
celle en base, source d'une note remplacée, archives zip d'une note ou de toutes."""

import base64
import binascii
import tempfile
from functools import partial

from django.contrib import messages
from django.http import FileResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.exceptions import AppError

from .. import importing
from ..models import Note
from ..qmd.export import write_note_archive, write_notes_archive
from ..rendering import prefix_ids, render_note_body
from ..services import replace_note_body, update_note_from_source_file
from .common import next_page, note_name, save_warnings
from .notes import note_version


@require_POST
def import_files(request):
    """Importe notes, images et archives selon leur type, puis le compte rendu."""
    files = request.FILES.getlist("import_files")
    if not files:
        messages.warning(request, "Aucun fichier sélectionné.")
        return redirect("note_taking:notes_list")
    report = importing.import_files(files)
    comparisons = [
        {
            "version": version,
            "body": base64.b64encode(version.body.encode()).decode(),
            # Plusieurs rendus dans la page : leurs identifiants sont préfixés.
            "saved_html": prefix_ids(
                render_note_body(version.note.body), f"base-{version.note.date}-"
            ),
            "imported_html": prefix_ids(
                render_note_body(version.body), f"import-{version.note.date}-"
            ),
        }
        for version in report.differing
    ]
    return render(
        request,
        "note_taking/import_report.html",
        {"report": report, "comparisons": comparisons},
    )


@require_POST
def keep_imported_version(request, note_date):
    """Remplace une note par la version du fichier importé (#115), choisie dans le
    compte rendu d'import ; refusé si la note a changé depuis l'import.

    Le texte revient encodé en base64 : un formulaire envoie ses fins de ligne en
    CRLF, et le texte doit rester celui du fichier, octet pour octet."""
    note = get_object_or_404(Note, date=note_date)
    try:
        body = base64.b64decode(request.POST.get("body", ""), validate=True).decode()
    except binascii.Error, UnicodeDecodeError:
        return HttpResponseBadRequest("Texte importé illisible.")

    error = ""
    if note_version(note) != request.POST.get("version"):
        error = (
            f"{note_name(note)} a été modifiée depuis l'import : elle n'est pas "
            "remplacée. Réimporter le fichier pour comparer à nouveau."
        )
    else:
        try:
            replace_note_body(note, body, Note.Source.IMPORT)
        except AppError as e:
            error = f"{note_name(note)} n'est pas remplacée : {e}"

    if request.htmx:
        return render(
            request,
            "note_taking/import_report_kept.html",
            {"note": note, "error": error},
        )
    if error:
        messages.error(request, error)
        return redirect("note_taking:note_detail", note.date)
    messages.success(request, f"{note_name(note)} : la version importée est gardée.")
    save_warnings(request, note)
    return redirect(next_page(note))


@require_POST
def update_source_file(request, note_date):
    note = get_object_or_404(Note, date=note_date)
    file = request.FILES.get("note_update_source_file")
    if file is None:
        messages.error(request, "Choisir un fichier.")
    else:
        try:
            update_note_from_source_file(note, file)
        except AppError as e:
            messages.error(request, f"Erreur lors de la mise à jour de la note : {e}")
        else:
            messages.success(request, f"{note_name(note)} est modifiée.")
            save_warnings(request, note)
    return redirect(next_page(note))


def export_notes(request):
    """Télécharge l'archive zip de toutes les notes et de leurs images."""
    return zip_response(write_notes_archive, f"notes-{timezone.localdate()}.zip")


def export_note(request, note_date):
    """Télécharge l'archive zip d'une note et des images qu'elle référence."""
    note = get_object_or_404(Note, date=note_date)
    return zip_response(partial(write_note_archive, note), f"{note.date}.zip")


def zip_response(write, filename: str) -> FileResponse:
    """Réponse de téléchargement d'une archive écrite par `write(fichier)`."""
    archive = tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024)
    write(archive)
    archive.seek(0)
    return FileResponse(
        archive, as_attachment=True, filename=filename, content_type="application/zip"
    )
