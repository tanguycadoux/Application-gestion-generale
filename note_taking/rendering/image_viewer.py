"""Images d'une note à agrandir et à télécharger (#516).

Dernière étape du rendu : chaque image en base reçoit son identifiant
(`data-image-id`, que lit `image_viewer.js` pour l'agrandir) et son nom de
téléchargement (`data-download-name`), et un bouton « Télécharger » en surimpression.
Le nom se calcule ici, sur le HTML rendu, où les figures sont déjà numérotées :

- la légende de l'image, en texte simple ;
- une figure numérotée garde son numéro devant : « Figure 2 - Légende » ;
- une image d'une figure en colonnes sans légende propre prend la légende commune,
  suivie de son rang : « Légende - 1 » ;
- sans légende, un nom vide : le serveur prend le nom de l'image en base.

Le serveur retire les caractères interdits et ajoute l'extension
(`images.services.download_filename`). Une image manquante ou distante (devenue un
lien) n'est pas en base : ni identifiant, ni bouton.
"""

import re
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
from urllib.parse import unquote, urlencode

from django.conf import settings
from django.urls import reverse

from core.icons import icon_svg
from images.models import Image

# « Figure 2: Légende », écrit par `number_floats`, devient « Figure 2 - Légende ».
NUMBER_REGEX = re.compile(r"^((?:Figure|Table) \d+):\s*")
# Largeur en pourcentage écrite dans la note (`{width=80%}`, voir sanitize.py) : elle
# passe au cadre, que l'image remplit ; dans un cadre ajusté à son contenu, elle
# n'aurait plus de référence.
WIDTH_STYLE_REGEX = re.compile(r'\sstyle="width: (?P<width>\d+(?:\.\d+)?%)"')

# L'image dans son cadre, qui porte le bouton ; dans une figure, centrée comme l'était
# l'image seule.
WRAPPER_CLASSES = "group/image relative inline-block max-w-full align-bottom"
FIGURE_WRAPPER_CLASSES = "group/image relative mx-auto block w-fit max-w-full"
DOWNLOAD_CLASSES = (
    "absolute top-2 right-2 flex rounded-lg bg-white/90 p-1 text-slate-700 shadow"
    " opacity-0 group-hover/image:opacity-100 focus-visible:opacity-100"
    " hover:bg-white hover:text-blue-800 print:hidden"
)


@dataclass
class Figure:
    images: list[int] = field(default_factory=list)
    caption: list[str] = field(default_factory=list)
    parent: int | None = None


@dataclass
class FoundImage:
    start: int
    end: int
    src: str
    in_figure: bool
    figure: int | None
    # Dans un lien : elle suit le lien, sans second lien « Télécharger » dedans.
    in_link: bool


class ImageContexts(HTMLParser):
    """Les images du HTML, avec leur position, et les figures qui les contiennent."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.html = html
        # HTMLParser ne compte que les « \n » comme fins de ligne.
        self.line_starts = [0]
        for line in html.split("\n"):
            self.line_starts.append(self.line_starts[-1] + len(line) + 1)
        self.last_tag = ""
        self.link_depth = 0
        self.figures: list[Figure] = []
        self.open_figures: list[int] = []
        self.images: list[FoundImage] = []
        # Légende en cours : sa figure, et la profondeur des balises à taire (marques
        # d'un lien ouvert dans un nouvel onglet).
        self.caption_of: int | None = None
        self.caption_depth = 0
        self.skip_depth = 0
        self.feed(html)
        self.close()

    def position(self) -> int:
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "img":
            start = self.position()
            text = self.get_starttag_text() or ""
            self.images.append(
                FoundImage(
                    start=start,
                    end=start + len(text),
                    src=values.get("src") or "",
                    in_figure=self.last_tag == "figure",
                    figure=self.open_figures[-1] if self.open_figures else None,
                    in_link=self.link_depth > 0,
                )
            )
            index = len(self.images) - 1
            for figure in self.open_figures:
                self.figures[figure].images.append(index)
            self.last_tag = tag
            return
        if tag == "a":
            self.link_depth += 1
        if tag == "figure":
            parent = self.open_figures[-1] if self.open_figures else None
            self.figures.append(Figure(parent=parent))
            self.open_figures.append(len(self.figures) - 1)
        elif tag == "figcaption" and self.open_figures:
            self.caption_of = self.open_figures[-1]
            self.caption_depth = 0
        elif self.caption_of is not None:
            self.caption_depth += 1
            hidden = (
                values.get("aria-hidden") == "true"
                or "sr-only" in (values.get("class") or "").split()
            )
            if self.skip_depth or hidden:
                self.skip_depth += 1
        self.last_tag = tag

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self.link_depth:
            self.link_depth -= 1
        if tag == "figure" and self.open_figures:
            self.open_figures.pop()
        elif tag == "figcaption":
            self.caption_of = None
        elif self.caption_of is not None:
            self.caption_depth -= 1
            if self.skip_depth:
                self.skip_depth -= 1
        self.last_tag = ""

    def handle_data(self, data: str) -> None:
        if self.caption_of is not None and not self.skip_depth:
            self.figures[self.caption_of].caption.append(data)
        if data.strip():
            self.last_tag = ""

    def caption(self, figure: int) -> str:
        text = " ".join("".join(self.figures[figure].caption).split())
        return NUMBER_REGEX.sub(r"\1 - ", text)

    def download_name(self, index: int) -> str:
        image = self.images[index]
        if image.figure is None:
            return ""
        own = self.figures[image.figure]
        if own.images == [index]:
            if caption := self.caption(image.figure):
                return caption
            columns = own.parent
        else:
            columns = image.figure
        # Figure en colonnes : la légende commune et le rang de l'image.
        while columns is not None and len(self.figures[columns].images) < 2:
            columns = self.figures[columns].parent
        if columns is None or not (caption := self.caption(columns)):
            return ""
        return f"{caption} - {self.figures[columns].images.index(index) + 1}"


def images_by_url(urls: list[str]) -> dict[str, Image]:
    """Les images en base servies à ces adresses, en une requête."""
    prefix = settings.MEDIA_URL
    names = {unquote(url[len(prefix) :]) for url in urls if url.startswith(prefix)}
    if not names:
        return {}
    return {image.file.url: image for image in Image.objects.filter(file__in=names)}


def mark_note_images(html: str) -> str:
    """Les images en base du HTML rendu, avec leur identifiant, leur nom de
    téléchargement et leur bouton « Télécharger »."""
    if "<img" not in html:
        return html
    found = ImageContexts(html)
    known = images_by_url([image.src for image in found.images])
    if not known:
        return html
    parts, cursor = [], 0
    for index, image_tag in enumerate(found.images):
        image = known.get(image_tag.src)
        if image is None or image_tag.in_link:
            continue
        name = found.download_name(index)
        tag = html[image_tag.start : image_tag.end]
        parts.append(html[cursor : image_tag.start])
        parts.append(wrapped(tag, image, name, image_tag.in_figure))
        cursor = image_tag.end
    parts.append(html[cursor:])
    return "".join(parts)


def wrapped(tag: str, image: Image, name: str, in_figure: bool) -> str:
    frame_style = ""
    if width := WIDTH_STYLE_REGEX.search(tag):
        frame_style = f' style="width: {width["width"]}"'
        tag = tag[: width.start()] + ' style="width: 100%"' + tag[width.end() :]
    marked = (
        f'{tag[:-1].rstrip("/ ")} data-image-id="{image.pk}"'
        f' data-download-name="{escape(name)}">'
    )
    url = reverse("note_taking:download_image", args=[image.pk])
    if name:
        url += "?" + urlencode({"name": name})
    label = escape(f"Télécharger l'image : {name or image.name}")
    classes = FIGURE_WRAPPER_CLASSES if in_figure else WRAPPER_CLASSES
    return (
        f'<span class="{classes}"{frame_style} data-note-image>{marked}'
        f'<a href="{escape(url)}" download class="{DOWNLOAD_CLASSES}"'
        f' aria-label="{label}" title="Télécharger l&#x27;image">'
        f"{icon_svg('download', 'size-5 shrink-0')}</a></span>"
    )
