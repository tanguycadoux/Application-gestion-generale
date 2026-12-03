"""Images d'une note : agrandir, zoomer, télécharger sous le nom de la légende (#516).

L'agrandissement et le zoom (image_viewer.js) se vérifient dans le navigateur ; ici,
le balisage que pose le rendu, le nom de téléchargement et la réponse du serveur.
"""

import re
import shutil
import tempfile
from html import unescape
from urllib.parse import parse_qs, urlsplit

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from images.models import Image
from images.tests.files import png
from note_taking.models import Note
from note_taking.rendering import render_note_body, render_passage

IMG_REGEX = re.compile(r"<img\b[^>]*>")
MEDIA_ROOT = tempfile.mkdtemp()


def images(html: str) -> list[dict[str, str]]:
    """Les attributs de chaque `<img>` du HTML, dans l'ordre."""
    return [
        {
            name: unescape(value)
            for name, value in re.findall(r'([\w-]+)="([^"]*)"', tag)
        }
        for tag in IMG_REGEX.findall(html)
    ]


def download_links(html: str) -> list[str]:
    return [
        unescape(href) for href in re.findall(r'<a href="([^"]*/download/[^"]*)"', html)
    ]


class RenderedImageTests(TestCase):
    """Le rendu marque les images en base : identifiant, nom de téléchargement, bouton."""

    def setUp(self):
        self.a = Image.objects.create(name="banc.png", file="note_images/banc.png")
        self.b = Image.objects.create(name="schema.svg", file="note_images/schema.svg")

    def test_image_en_base_marquee(self):
        html = render_note_body("![Le banc](banc.png)")

        [image] = images(html)
        self.assertEqual(image["data-image-id"], str(self.a.pk))
        self.assertEqual(image["data-download-name"], "Le banc")
        self.assertIn("data-note-image", html)

    def test_bouton_de_telechargement(self):
        html = render_note_body("![Le banc](banc.png)")

        [href] = download_links(html)
        url = urlsplit(href)
        self.assertEqual(
            url.path, reverse("note_taking:download_image", args=[self.a.pk])
        )
        self.assertEqual(parse_qs(url.query), {"name": ["Le banc"]})
        link = re.search(r"<a href=\"[^\"]*/download/[^>]*>", html).group()
        self.assertIn('aria-label="Télécharger l&#x27;image : Le banc"', link)
        # Masqué à l'impression.
        self.assertIn("print:hidden", link)

    def test_passage_marque_aussi(self):
        html = render_passage(f"![Le banc](image:{self.a.pk})")

        self.assertEqual(images(html)[0]["data-image-id"], str(self.a.pk))

    def test_image_dans_sa_ligne_marquee(self):
        html = render_note_body("Voir ![banc](banc.png) ici.")

        self.assertEqual(images(html)[0]["data-image-id"], str(self.a.pk))

    def test_largeur_portee_par_le_cadre(self):
        html = render_note_body("![Le banc](banc.png){width=60%}")

        self.assertEqual(images(html)[0]["style"], "width: 100%")
        self.assertIn('style="width: 60%" data-note-image>', html)

    def test_image_dans_un_lien_sans_bouton(self):
        """Un lien « Télécharger » dans un lien serait du HTML invalide ; l'image suit
        son lien."""
        html = render_note_body("Voir [![banc](banc.png)](https://exemple.org) ici")

        self.assertNotIn("data-image-id", html)
        self.assertEqual(download_links(html), [])
        self.assertEqual(
            images(
                render_note_body("Voir ![banc](banc.png) [lien](https://exemple.org)")
            )[0]["data-image-id"],
            str(self.a.pk),
        )

    def test_image_manquante_sans_bouton(self):
        html = render_note_body("![Perdue](inconnue.png)")

        self.assertNotIn("data-image-id", html)
        self.assertEqual(download_links(html), [])

    def test_image_distante_sans_bouton(self):
        html = render_note_body("![Ailleurs](https://exemple.org/a.png)")

        self.assertNotIn("data-image-id", html)
        self.assertEqual(download_links(html), [])

    def test_nom_d_une_image_de_la_note_dans_la_legende(self):
        """Une légende peut contenir `<img` dans son texte : seules les balises comptent."""
        html = render_note_body("Écrire `<img>` puis\n\n![Le banc](banc.png)")

        self.assertEqual(len(images(html)), 1)


class DownloadNameTests(TestCase):
    """Nom de téléchargement calculé au rendu : la légende en texte simple, avec le
    numéro d'une figure numérotée et le rang dans une figure en colonnes."""

    def setUp(self):
        for name in ("a.png", "b.png", "c.png"):
            Image.objects.create(name=name, file=f"note_images/{name}")

    def names(self, body: str) -> list[str]:
        return [
            image.get("data-download-name", "")
            for image in images(render_note_body(body))
        ]

    def test_legende_simple(self):
        self.assertEqual(self.names("![Banc d'essai](a.png)"), ["Banc d'essai"])

    def test_legende_mise_en_forme_et_lien(self):
        self.assertEqual(
            self.names("![Banc **neuf** du [labo](https://x.org)](a.png)"),
            ["Banc neuf du labo"],
        )

    def test_sans_legende(self):
        """Le serveur prend alors le nom de l'image en base."""
        self.assertEqual(self.names("![](a.png)"), [""])
        self.assertEqual(self.names("Voir ![](a.png) ici"), [""])

    def test_figure_numerotee(self):
        self.assertEqual(
            self.names("![Avant](a.png)\n\n![Banc](b.png){#fig-banc}"),
            ["Avant", "Figure 1 - Banc"],
        )

    def test_figure_numerotee_sans_legende(self):
        self.assertEqual(self.names("![](a.png){#fig-banc}"), ["Figure 1"])

    def test_colonnes_sans_identifiant(self):
        """Sans `#fig-…`, comme dans Quarto, ce n'est pas une figure : le dernier
        paragraphe est une case de la grille, pas une légende commune."""
        body = "::: {layout-ncol=2}\n![](a.png)\n\n![](b.png)\n\nMesures\n:::"

        self.assertEqual(self.names(body), ["", ""])

    def test_figure_en_colonnes_numerotee(self):
        body = (
            "![](c.png){#fig-avant}\n\n"
            "::: {#fig-duo layout-ncol=2}\n![](a.png)\n\n![](b.png)\n\nMesures\n:::"
        )

        self.assertEqual(
            self.names(body),
            ["Figure 1", "Figure 2 - Mesures - 1", "Figure 2 - Mesures - 2"],
        )

    def test_image_d_une_figure_en_colonnes_avec_sa_legende(self):
        body = "::: {#fig-duo layout-ncol=2}\n![Gauche](a.png)\n\n![](b.png)\n\nMesures\n:::"

        self.assertEqual(self.names(body), ["Gauche", "Figure 1 - Mesures - 2"])


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class DownloadViewTests(TestCase):
    """`/images/<pk>/download/?name=…` : le fichier, en pièce jointe, sous ce nom."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.image = Image(name="banc.png")
        self.image.file.save("banc.png", ContentFile(png("banc")), save=True)

    def get(self, name: str | None = None, pk: int | None = None):
        url = reverse("note_taking:download_image", args=[pk or self.image.pk])
        return self.client.get(url, {} if name is None else {"name": name})

    def disposition(self, name: str | None = None) -> str:
        response = self.get(name)
        self.assertEqual(response.status_code, 200)
        return response["Content-Disposition"]

    def test_fichier_en_piece_jointe(self):
        response = self.get("Banc")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), png("banc"))
        self.assertEqual(
            response["Content-Disposition"], 'attachment; filename="Banc.png"'
        )

    def test_nom_avec_accents(self):
        self.assertEqual(
            self.disposition("Figure 2 - Mesure été"),
            "attachment; filename*=utf-8''Figure%202%20-%20Mesure%20%C3%A9t%C3%A9.png",
        )

    def test_caracteres_interdits_retires(self):
        self.assertEqual(
            self.disposition('Banc : vue/générale? "neuf" <a|b> *\\'),
            "attachment; filename*=utf-8''Banc%20vue%20g%C3%A9n%C3%A9rale%20neuf%20a%20b.png",
        )

    def test_espaces_reduits(self):
        self.assertEqual(
            self.disposition("  Banc \n  neuf  "),
            'attachment; filename="Banc neuf.png"',
        )

    def test_nom_tres_long_borne(self):
        disposition = self.disposition("x" * 500)

        filename = re.search(r'filename="([^"]*)"', disposition)[1]
        self.assertEqual(filename, "x" * 120 + ".png")

    def test_sans_nom_le_nom_en_base(self):
        for name in (None, "", "  ", "???"):
            with self.subTest(name=name):
                self.assertEqual(
                    self.disposition(name), 'attachment; filename="banc.png"'
                )

    def test_image_inconnue(self):
        self.assertEqual(self.get(pk=999999).status_code, 404)

    def test_get_seulement(self):
        url = reverse("note_taking:download_image", args=[self.image.pk])

        self.assertEqual(self.client.post(url).status_code, 405)


class ViewerOnNotePagesTests(TestCase):
    """La fenêtre d'agrandissement et son script, partout où le rendu des notes sert."""

    def setUp(self):
        Image.objects.create(name="a.png", file="note_images/a.png")
        self.note = Note.objects.create(date="2025-11-24", body="# P\n![Banc](a.png)")

    def test_page_d_une_note(self):
        html = self.client.get(
            reverse("note_taking:note_detail", args=[self.note.date])
        ).content.decode()

        self.assertIn('src="/static/note_taking/image_viewer.js', html)
        self.assertRegex(
            html, r'<dialog id="image-viewer"[^>]*aria-label="Image agrandie"'
        )
        self.assertIn("data-image-id", html)
