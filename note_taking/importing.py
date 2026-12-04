"""Import unifié : notes qmd, images et archives de l'export (#114).

Chaque fichier sélectionné est traité selon son type :

- `.zip` : archive de l'export, à la disposition d'un dossier Quarto
  (AAAA-MM-JJ.qmd à la racine, images/<nom>) ;
- `.qmd` : une note ;
- image (`.png`, `.jpg`, `.svg`…) : une image ;
- autre : non reconnu.

Les images sont importées avant les notes, qui les citent. La base fait foi :
une image déjà présente sous ce nom est gardée (le fichier importé est écarté,
sans doublon). Une note dont la date existe déjà n'est jamais remplacée par
l'import : si le fichier en diffère, le compte rendu montre les deux versions et
laisse choisir celle à garder, note par note (#115).
"""

import zipfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from django.core.files.base import ContentFile, File

from core.exceptions import AppError
from images.exceptions import ImageError
from images.models import Image
from images.services import import_image

from .models import Note
from .qmd.export import IMAGES_DIR
from .services import create_note, read_source
from .text_merge import Change, describe_changes

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}


@dataclass
class ImportedVersion:
    """Le texte d'un fichier importé pour une note déjà en base, qui en diffère."""

    note: Note
    body: str
    # Date de modification de la note lue à l'import : la remplacer ensuite n'est
    # permis que si elle n'a pas changé entre-temps.
    version: str
    # Ce qui change de la version en base à celle du fichier.
    changes: list[Change]


@dataclass
class ImportReport:
    created: list[Note] = field(default_factory=list)
    # Notes déjà en base au même texte que le fichier importé (lignes vides mises
    # à part) : rien à choisir.
    identical: list[Note] = field(default_factory=list)
    # Notes déjà en base dont le fichier importé diffère : laissées intactes, en
    # attendant le choix de l'utilisateur.
    differing: list[ImportedVersion] = field(default_factory=list)
    # (nom du fichier, message d'erreur)
    failed: list[tuple[str, str]] = field(default_factory=list)
    images_imported: list[str] = field(default_factory=list)
    # (nom du fichier, message d'erreur) : fichier qui n'est pas une image lisible.
    images_failed: list[tuple[str, str]] = field(default_factory=list)
    # Images déjà en base sous ce nom : gardées, le fichier importé est écarté.
    images_kept: list[str] = field(default_factory=list)
    # Fichiers ni note, ni image, ni archive (ou mal placés dans une archive).
    ignored: list[str] = field(default_factory=list)


def import_files(files: Iterable[File]) -> ImportReport:
    """Importe les fichiers sélectionnés selon leur type ; voir le module."""
    report = ImportReport()
    notes: list[File] = []
    images: list[File] = []

    for file in files:
        suffix = PurePosixPath(file.name or "").suffix.lower()
        if suffix == ".zip":
            read_archive(file, notes, images, report)
        elif suffix == ".qmd":
            notes.append(file)
        elif suffix in IMAGE_EXTENSIONS:
            images.append(file)
        else:
            report.ignored.append(file.name or "")

    add_images(images, report)

    for note_file in sorted(notes, key=lambda f: f.name or ""):
        try:
            import_note(note_file, report)
        except AppError as e:
            report.failed.append((note_file.name or "", str(e)))

    return report


def import_image_files(files: Iterable[File]) -> ImportReport:
    """Import depuis la page des images (#321) : chaque image sous son nom d'origine,
    comme à l'import unifié ; un autre fichier est refusé, avec sa raison."""
    report = ImportReport()
    images: list[File] = []
    for file in files:
        name = PurePosixPath(file.name or "").name
        if PurePosixPath(name).suffix.lower() in IMAGE_EXTENSIONS:
            images.append(file)
        else:
            report.images_failed.append(
                (
                    name,
                    "Ce fichier n'est pas une image (.png, .jpg, .gif, .webp, .bmp, "
                    ".svg)\xa0: il n'a pas été importé.",
                )
            )
    add_images(images, report)
    return report


def add_images(images: list[File], report: ImportReport) -> None:
    """Importe les images par ordre de nom ; une image déjà en base sous ce nom est
    gardée, un fichier illisible refusé."""
    for image in sorted(images, key=lambda f: f.name or ""):
        name = PurePosixPath(image.name or "").name
        if Image.objects.filter(name=name).exists():
            report.images_kept.append(name)
            continue
        try:
            import_image(image)
        except ImageError as e:
            report.images_failed.append((name, str(e)))
        else:
            report.images_imported.append(name)


def import_note(file: File, report: ImportReport) -> None:
    """Crée la note du fichier, ou la compare à celle déjà en base à sa date."""
    note_date, body = read_source(file)
    existing = Note.objects.filter(date=note_date).first()
    if existing is None:
        report.created.append(create_note(note_date, body))
        return
    changes = describe_changes(existing.body, body)
    if not changes:
        report.identical.append(existing)
        return
    report.differing.append(
        ImportedVersion(existing, body, existing.updated.isoformat(), changes)
    )


def read_archive(
    file: File, notes: list[File], images: list[File], report: ImportReport
) -> None:
    """Répartit les entrées d'une archive de l'export en notes et images."""
    try:
        archive = zipfile.ZipFile(file)
    except zipfile.BadZipFile:
        report.failed.append((file.name or "", "Ce n'est pas une archive zip valide."))
        return

    for entry in archive.infolist():
        if entry.is_dir():
            continue
        path = PurePosixPath(entry.filename)
        if len(path.parts) == 1 and path.suffix == ".qmd":
            notes.append(ContentFile(archive.read(entry), name=entry.filename))
        elif len(path.parts) == 2 and path.parts[0] == IMAGES_DIR:
            images.append(ContentFile(archive.read(entry), name=path.name))
        else:
            report.ignored.append(f"{file.name}/{entry.filename}")
