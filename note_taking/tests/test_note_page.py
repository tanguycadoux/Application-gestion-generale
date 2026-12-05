"""La page d'une note affiche le texte tel qu'écrit ; les passages sont un index (#234)."""

from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from note_taking.models import Note
from note_taking.services import process_passages

BODY = """Introduction avant tout titre.

# Beta

Texte de Beta.

## Suite

::: {.metadata}
tags: [m1]
:::

Texte de la suite.

# Alpha

Texte d'Alpha.
"""


class NotePageTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(date="2025-11-24", body=BODY)
        process_passages(self.note)
        self.html = self.client.get(
            reverse("note_taking:note_detail", args=[self.note.date])
        ).content.decode()

    def test_texte_dans_l_ordre_ecrit(self):
        positions = [
            self.html.index(text)
            for text in (
                "Introduction avant tout titre.",
                "Texte de Beta.",
                "Texte de la suite.",
                "Texte d&#x27;Alpha." if "&#x27;" in self.html else "Texte d'Alpha.",
            )
        ]

        self.assertEqual(positions, sorted(positions))

    def test_titres_du_texte_sous_le_titre_de_la_page(self):
        self.assertInHTML('<h2 id="beta">Beta</h2>', self.html)
        self.assertInHTML('<h3 id="suite">Suite</h3>', self.html)
        self.assertEqual(self.html.count("<h1"), 1)

    def test_tags_du_bloc_de_metadonnees_en_pastille(self):
        self.assertIn(">m1</li>", self.html)
        self.assertNotIn("{.metadata}", self.html)

    def test_actions_conservees(self):
        for name in ("export_note", "edit_note", "delete_note"):
            self.assertIn(
                reverse(f"note_taking:{name}", args=[self.note.date]), self.html
            )

    def test_actions_dans_la_barre_de_page_et_plan_dessous(self):
        """Les actions restent visibles dans la barre de page, et une ancre s'arrête
        sous elle (#421, #545)."""
        main = self.html[self.html.index('<main id="contenu"') :]

        tag = main[: main.index(">")]
        self.assertIn("[--reading-top:calc(var(--page-bar)+1rem)]", tag)
        self.assertIn("scroll-pt-(--reading-top)", tag)
        header = main[main.index("<header") : main.index("</header>")]
        self.assertIn("data-page-bar", header[: header.index(">")])
        self.assertIn(reverse("note_taking:edit_note", args=[self.note.date]), header)
        self.assertIn("data-outline-slot", header)
        self.assertLess(header.index("data-outline-slot"), header.index("Exporter"))

    def test_plus_d_en_tete_collant_propre_a_la_note(self):
        content = self.html[self.html.index('class="flex-1 p-4') :]

        self.assertNotIn("<header", content[: content.index("data-note-reading")])
        self.assertNotIn("-mx-4", self.html)

    def test_feuille_et_scripts_de_meme_largeur(self):
        """Le gabarit et `note_sheet.js` (échelle) ont la même largeur de feuille (#421) ;
        `note_reading.js` lit les colonnes dans le gabarit (#431)."""
        columns = "lg:grid-cols-[minmax(0,240mm)_16rem]"

        self.assertIn(f'data-wide-grid="{columns}"', self.html)
        self.assertIn("grid-cols-[minmax(0,240mm)]", self.html)
        self.assertIn("(240 * 96) / 25.4", self.script("note_sheet.js"))

    def test_echelle_de_la_feuille(self):
        self.assertIn("note_taking/note_sheet.js", self.html)
        self.assertIn("data-note-frame", self.html)
        self.assertIn("[zoom:var(--note-zoom,1)]", self.html)
        # Sans place réservée, la barre de défilement changerait l'échelle, qui la
        # ferait disparaître, et ainsi de suite.
        self.assertIn("[scrollbar-gutter:stable]", self.html)

    def script(self, name: str) -> str:
        path = finders.find(f"note_taking/{name}")
        assert isinstance(path, str)
        return Path(path).read_text(encoding="utf-8")
