"""Renommer une image : réécrire ses références dans les notes (#197).

Une image est référencée par son nom de fichier, quel que soit le dossier écrit
(`rendering.images.image_name`). La renommer change ce nom en base et réécrit, dans le
texte de toutes les notes, les références que l'analyse lie à elle : mêmes motif et
règle de nom que `services.replace_image_paths`, code compris, sans quoi une
référence gardée sous l'ancien nom ferait échouer l'enregistrement suivant. Seul le
nom du fichier change dans la référence : dossier, légende et attributs restent. Le
fichier stocké ne bouge pas.
"""

import re

from django.db import transaction

from images.models import Image
from images.services import new_image_name

from .models import Note
from .rendering import IMAGE_PATH_REGEX, image_name, with_path
from .services import process_passages


def renamed_path(path: str, new_name: str) -> str:
    """Le chemin écrit, son dossier gardé tel quel (`/` ou `\\`), avec `new_name`."""
    folder_end = max(path.rfind("/"), path.rfind("\\")) + 1
    return path[:folder_end] + new_name


def rewrite_image_references(
    body: str, old_name: str, new_name: str
) -> tuple[str, int]:
    """Le texte dont les références à l'image `old_name` désignent `new_name`, et le
    nombre de références réécrites."""
    count = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal count
        path = match["path"]
        if image_name(path) != old_name:
            return match[0]
        count += 1
        return with_path(match, renamed_path(path, new_name))

    return IMAGE_PATH_REGEX.sub(repl, body), count


def rename_image(image: Image, name: str) -> str:
    """Renomme l'image (nom vérifié par `images.services.new_image_name`), réécrit ses
    références dans les notes et recalcule leurs passages. Renvoie le compte rendu.

    Atomique : si une note ne s'analyse plus, rien n'est modifié, image comprise.
    """
    old_name = image.name
    new_name = new_image_name(image, name)
    notes = references = 0
    try:
        with transaction.atomic():
            # Renommée d'abord : le recalcul des passages la retrouve sous son nom.
            image.name = new_name
            image.save(update_fields=["name", "updated_at"])
            # `contains` ignore la casse ASCII sous SQLite : un premier tri seulement.
            for note in Note.objects.filter(body__contains=old_name).order_by("date"):
                body, count = rewrite_image_references(note.body, old_name, new_name)
                if not count:
                    continue
                note.body = body
                note.save(source=Note.Source.IMAGE_RENAME)
                process_passages(note)
                notes += 1
                references += count
    except Exception:
        image.name = old_name
        raise
    done = f"L'image « {old_name} » est renommée « {new_name} »"
    if not references:
        return f"{done} : aucune note ne l'utilisait."
    written = "références réécrites" if references > 1 else "référence réécrite"
    in_notes = "notes" if notes > 1 else "note"
    return f"{done} : {references} {written} dans {notes} {in_notes}."
