"""Images inutilisées, à supprimer d'un coup depuis la page des images (#395).

Une image est inutilisée si aucun passage ne la cite (`PassageImageLink`) et si
son nom n'apparaît dans le texte d'aucune note : une note dont l'analyse a échoué
(#221) garde son texte sans que ses liens vers les images soient recalculés.
La recherche par nom est large (un nom contenu dans un autre compte) : elle garde
plus d'images qu'il ne faut, jamais moins.

Une image importée depuis moins de `RECENT_DELAY` est gardée : une capture collée
dans une note pas encore enregistrée (#196) est déjà importée, sans lien.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from images.models import Image
from images.services import delete_images

from .models import Note

RECENT_DELAY = timedelta(hours=24)


@dataclass(frozen=True)
class UnusedImages:
    """Images inutilisées : celles qui partent, et les récentes, gardées."""

    deletable: list[Image]
    recent: list[Image]

    @property
    def all(self) -> list[Image]:
        return sorted([*self.deletable, *self.recent], key=lambda image: image.name)


def find_unused_images(now: datetime | None = None) -> UnusedImages:
    """Les images qu'aucune note n'utilise, rangées par nom."""
    candidates = list(Image.objects.filter(passage_links__isnull=True).distinct())
    if candidates:
        for body in Note.objects.values_list("body", flat=True).iterator():
            candidates = [image for image in candidates if image.name not in body]
            if not candidates:
                break
    limit = (now or timezone.now()) - RECENT_DELAY
    return UnusedImages(
        deletable=[image for image in candidates if image.created_at <= limit],
        recent=[image for image in candidates if image.created_at > limit],
    )


@transaction.atomic
def delete_unused_images(now: datetime | None = None) -> UnusedImages:
    """Supprime les images inutilisées, sauf les récentes, en tout ou rien ;
    renvoie ce qui a été supprimé et ce qui a été gardé."""
    unused = find_unused_images(now)
    delete_images(unused.deletable)
    return unused


def images_text(count: int, adjective: str) -> str:
    """« 1 image inutilisée », « 7 images récentes »."""
    plural = "s" if count > 1 else ""
    return f"{count} image{plural} {adjective}{plural}"


def recent_kept_text(unused: UnusedImages) -> str:
    """« 2 images récentes sont gardées. », ou rien sans image récente."""
    count = len(unused.recent)
    if not count:
        return ""
    verb = "sont gardées" if count > 1 else "est gardée"
    return f"{images_text(count, 'récente')} {verb}."


def confirm_text(unused: UnusedImages) -> str:
    """Question de la confirmation, sans nom d'image (#292)."""
    count = len(unused.deletable)
    images = (
        f"les {images_text(count, 'inutilisée')}" if count > 1 else "l'image inutilisée"
    )
    question = f"Supprimer définitivement {images} ?"
    return " ".join(filter(None, [question, recent_kept_text(unused)]))


def deleted_text(unused: UnusedImages) -> str:
    """Compte rendu de la suppression (#192)."""
    count = len(unused.deletable)
    verb = "sont supprimées" if count > 1 else "est supprimée"
    done = (
        f"{images_text(count, 'inutilisée')} {verb}."
        if count
        else "Aucune image inutilisée à supprimer."
    )
    return " ".join(filter(None, [done, recent_kept_text(unused)]))
