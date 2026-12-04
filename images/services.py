"""Services des images : import, suppression (une image, ou plusieurs d'un coup) et
nom d'une image renommée."""

import re
from collections.abc import Iterable
from functools import partial
from pathlib import Path
from xml.etree import ElementTree

from django.db import transaction
from django.db.models import ProtectedError
from PIL import Image as PILImage

from .exceptions import (
    ImageAlreadyExistsError,
    ImageInUseError,
    ImageRenameError,
    InvalidImageError,
)
from .models import VECTOR_EXTENSIONS, Image

SVG_ROOT_TAGS = {"svg", "{http://www.w3.org/2000/svg}svg"}


def import_image(file) -> Image:
    """Importe un fichier image ; son nom sert de référence dans les notes."""
    if Image.objects.filter(name=file.name).exists():
        raise ImageAlreadyExistsError(
            f"Une image avec ce nom de fichier existe déjà\xa0: {file.name}"
        )
    check_image_file(file)

    return Image.objects.create(name=file.name, file=file)


def check_image_file(file) -> None:
    """Vérifie que le contenu est une image (#224) : SVG dont la racine est <svg>,
    ou image matricielle lisible par Pillow. L'extension seule ne suffit pas."""
    if Path(file.name).suffix.lower() in VECTOR_EXTENSIONS:
        valid = is_svg(file)
    else:
        valid = is_raster_image(file)
    file.seek(0)
    if not valid:
        raise InvalidImageError(
            f"Le fichier {file.name} n'est pas une image lisible\xa0: il n'a pas "
            "été importé."
        )


def is_svg(file) -> bool:
    try:
        root = ElementTree.fromstring(file.read())
    except ElementTree.ParseError:
        return False
    return root.tag in SVG_ROOT_TAGS


def is_raster_image(file) -> bool:
    try:
        with PILImage.open(file) as image:
            image.verify()
    except OSError, SyntaxError, ValueError, PILImage.DecompressionBombError:
        return False
    return True


def delete_image(image: Image) -> None:
    """Supprime une image inutilisée, avec ses fichiers.

    Une image utilisée est protégée en base (`on_delete=PROTECT`) : le refus
    de Django devient une erreur métier. Les fichiers ne sont effacés qu'une
    fois la suppression validée, pour ne jamais laisser d'image sans fichier.
    """
    files = [(f.storage, f.name) for f in (image.file, image.source) if f.name]
    try:
        with transaction.atomic():
            image.delete()
            for storage, name in files:
                transaction.on_commit(partial(storage.delete, name))
    except ProtectedError:
        raise ImageInUseError(
            f"L'image {image.name} est utilisée par des notes : elle ne peut pas "
            "être supprimée."
        ) from None


@transaction.atomic
def delete_images(images: Iterable[Image]) -> None:
    """Supprime des images inutilisées, avec leurs fichiers, en tout ou rien (#395).

    Chaque image passe par `delete_image` dans une même transaction : si l'une
    est utilisée, aucune n'est supprimée et aucun fichier n'est effacé.
    """
    try:
        for image in images:
            delete_image(image)
    except ImageInUseError as e:
        raise ImageInUseError(f"{e} Aucune image n'a été supprimée.") from None


# Caractères interdits dans un nom de fichier (Windows), et caractères de contrôle.
FORBIDDEN_FILENAME_REGEX = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
DOWNLOAD_NAME_LENGTH = 120


def download_filename(image: Image, name: str) -> str:
    """Nom du fichier téléchargé (#516) : `name` (la légende, calculée au rendu), ses
    caractères interdits devenus des espaces, espaces réduits, borné, puis l'extension du fichier ; sans
    nom utilisable, le nom de l'image en base."""
    # Remplacé par une espace : « vue/générale » ne devient pas « vuegénérale ».
    stem = " ".join(FORBIDDEN_FILENAME_REGEX.sub(" ", name).split())
    stem = stem[:DOWNLOAD_NAME_LENGTH].strip(" .")
    if not stem:
        return image.name
    return stem + Path(image.file.name or image.name).suffix


# Un nom d'image s'écrit dans les notes, `![…](images/<nom>)`, puis dans l'archive
# exportée : ni caractère interdit d'un nom de fichier, ni ce qui couperait ou
# changerait la référence (parenthèse, crochet, espace, ancre, encodage).
FORBIDDEN_IMAGE_NAME_CHARS = '\\ / : * ? " < > | ( ) [ ] # %'
FORBIDDEN_IMAGE_NAME_REGEX = re.compile(r'[\\/:*?"<>|()\[\]#%\s\x00-\x1f\x7f]')


def new_image_name(image: Image, name: str) -> str:
    """Le nouveau nom de l'image (#197) : `name`, sans les espaces autour, suivi de
    l'extension de l'image, qui ne change pas (écrite à la fin de `name`, elle n'est
    pas doublée). Refusé : vide, caractère interdit, point au début ou à la fin, trop
    long, nom actuel, ou nom d'une autre image, casse ignorée (l'archive exportée
    peut être dézippée sous Windows). Changer la casse seule est permis."""
    suffix = Path(image.name).suffix
    stem = name.strip()
    if suffix and stem.lower().endswith(suffix.lower()):
        stem = stem[: -len(suffix)].strip()
    if not stem:
        raise ImageRenameError("Le nom de l'image ne peut pas être vide.")
    if FORBIDDEN_IMAGE_NAME_REGEX.search(stem):
        raise ImageRenameError(
            "Le nom de l'image ne peut contenir ni espace ni aucun de ces "
            f"caractères : {FORBIDDEN_IMAGE_NAME_CHARS}"
        )
    if stem.startswith(".") or stem.endswith("."):
        raise ImageRenameError(
            "Le nom de l'image ne peut ni commencer ni finir par un point."
        )
    new_name = stem + suffix
    max_length = Image._meta.get_field("name").max_length or 0
    if len(new_name) > max_length:
        raise ImageRenameError(
            f"Le nom de l'image ne peut pas dépasser {max_length} caractères."
        )
    if new_name == image.name:
        raise ImageRenameError("Le nouveau nom est celui de l'image : rien à renommer.")
    taken = next(
        (
            other
            for other in Image.objects.exclude(pk=image.pk).values_list(
                "name", flat=True
            )
            # Le LOWER de SQLite ne replie que l'ASCII : comparé en Python.
            if other.casefold() == new_name.casefold()
        ),
        None,
    )
    if taken is not None:
        raise ImageRenameError(f"Une image nommée « {taken} » existe déjà.")
    return new_name
