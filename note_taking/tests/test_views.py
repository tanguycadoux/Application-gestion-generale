"""Tests des vues d'import depuis la page d'une note, de mise à jour et d'édition
des notes."""

import re
import shutil
import tempfile
import unittest

from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Section
from core.tests.debug_urls import DebugUrlsTestCase
from note_taking.models import Note
from note_taking.services import process_passages

MEDIA_ROOT = tempfile.mkdtemp()

HEADER = "---\ndate: 2025-11-24\n---\n"


def qmd_file(name: str, content: str) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, content.encode("utf-8"))


def image_file(name: str) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, b"image", content_type="image/png")


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ViewTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def messages(self, response) -> list[tuple[str, str]]:
        return [(m.level_tag, str(m)) for m in get_messages(response.wsgi_request)]

    def levels(self, response) -> list[str]:
        return [level for level, _ in self.messages(response)]


class ImportNoteFileViewTests(ViewTestCase):
    """Importer le fichier d'une note depuis sa page (#134) : le même compte rendu
    que l'import en lot, jamais un remplacement sans confirmation."""

    def setUp(self):
        self.note = Note.objects.create(date="2025-11-24", body="# P\nx")

    @property
    def url(self) -> str:
        return reverse("note_taking:import_note_file", args=[self.note.date])

    def post(self, *files, **extra):
        data = {"import_file": files[0]} if files else {}
        return self.client.post(self.url, data, **extra)

    @unittest.expectedFailure
    def test_fichier_different_propose_dans_le_compte_rendu(self):
        response = self.post(qmd_file("2025-11-24.qmd", HEADER + "# P\ny"))

        self.assertContains(response, "Compte rendu de l")
        self.assertContains(response, "Notes déjà en base, différentes du fichier (1)")
        self.assertContains(response, "Garder la version importée")
        self.note.refresh_from_db()
        self.assertEqual(self.note.body, "# P\nx")

    @unittest.expectedFailure
    def test_fichier_identique(self):
        response = self.post(qmd_file("2025-11-24.qmd", HEADER + "# P\nx"))

        self.assertContains(response, "Notes identiques, déjà en base (1)")

    @unittest.expectedFailure
    def test_sans_fichier(self):
        response = self.post()

        self.assertRedirects(
            response, reverse("note_taking:note_detail", args=[self.note.date])
        )
        self.assertEqual(self.levels(response), ["error"])

    @unittest.expectedFailure
    def test_fichier_d_une_autre_note_refuse(self):
        response = self.post(
            qmd_file("2025-11-25.qmd", "---\ndate: 2025-11-25\n---\nz")
        )

        self.assertRedirects(
            response, reverse("note_taking:note_detail", args=[self.note.date])
        )
        [(level, message)] = self.messages(response)
        self.assertEqual(level, "error")
        self.assertIn("2025-11-24.qmd", message)
        self.assertFalse(Note.objects.filter(date="2025-11-25").exists())

    @unittest.expectedFailure
    def test_fichier_qui_n_est_pas_une_note_refuse(self):
        response = self.post(image_file("2025-11-24.png"))

        self.assertEqual(self.levels(response), ["error"])

    @unittest.expectedFailure
    def test_note_inexistante(self):
        response = self.client.post(
            reverse("note_taking:import_note_file", args=["2000-01-01"])
        )

        self.assertEqual(response.status_code, 404)

    @unittest.expectedFailure
    def test_get_refuse(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

    @unittest.expectedFailure
    def test_bouton_importer_sur_la_page_de_la_note(self):
        html = self.client.get(
            reverse("note_taking:note_detail", args=[self.note.date])
        ).content.decode()

        self.assertIn(f'action="{self.url}"', html)
        self.assertIn('enctype="multipart/form-data"', html)
        self.assertRegex(
            html, r'<input type="file" name="import_file"[^>]* accept=".qmd"'
        )
        self.assertIn('aria-label="Importer le fichier de la note"', html)

    @unittest.expectedFailure
    def test_ancienne_adresse_du_fichier_source_retiree(self):
        from django.urls import NoReverseMatch

        with self.assertRaises(NoReverseMatch):
            reverse("note_taking:update_source_file", args=[self.note.date])


class NoteFormViewTests(ViewTestCase):
    def test_creation(self):
        response = self.client.post(
            reverse("note_taking:new_note"), {"date": "2025-11-24", "body": "# P\nx"}
        )

        note = Note.objects.get()
        self.assertRedirects(
            response,
            reverse("note_taking:note_detail", args=[note.date]),
            fetch_redirect_response=False,
        )
        self.assertEqual(note.passages.count(), 1)

    def test_creation_contenu_non_traitable(self):
        """La note est enregistrée même si son contenu ne peut pas être traité."""
        response = self.client.post(
            reverse("note_taking:new_note"),
            {"date": "2025-11-24", "body": "# P\n![a](absente.png)"},
        )

        self.assertTrue(Note.objects.exists())
        self.assertEqual(self.levels(response), ["error"])

    def test_modification(self):
        note = Note.objects.create(date="2025-11-24", body="# P\nx")

        self.client.post(
            reverse("note_taking:edit_note", args=[note.date]),
            {"date": "2025-11-24", "body": "# P\n### A\ny"},
        )

        note.refresh_from_db()
        self.assertEqual(note.body, "# P\n### A\ny")
        self.assertEqual(list(note.passages.values_list("content", flat=True)), ["y"])

    def test_modification_interrompue_garde_les_parts_d_avant(self):
        """#221 : le texte est enregistré, les passages d'avant restent intacts."""
        note = Note.objects.create(date="2025-11-24", body="# P\nx")
        process_passages(note)
        body = "# P\ny\n# Q\n![a](absente.png)"

        response = self.client.post(
            reverse("note_taking:edit_note", args=[note.date]),
            {"date": "2025-11-24", "body": body},
        )

        note.refresh_from_db()
        self.assertEqual(note.body, body)
        self.assertEqual(list(note.passages.values_list("content", flat=True)), ["x"])
        self.assertEqual(self.levels(response), ["error"])

    def test_modification_contenu_non_traitable(self):
        note = Note.objects.create(date="2025-11-24", body="# P\nx")

        response = self.client.post(
            reverse("note_taking:edit_note", args=[note.date]),
            {"date": "2025-11-24", "body": "# P\n![a](absente.png)"},
        )

        note.refresh_from_db()
        self.assertEqual(note.body, "# P\n![a](absente.png)")
        self.assertEqual(self.levels(response), ["error"])


class NoteJsonViewTests(DebugUrlsTestCase):
    def test_analyse_au_format_json(self):
        note = Note.objects.create(date="2025-11-24", body=HEADER + "# P\n### A\nx")

        response = self.client.get(reverse("note_taking:note_json", args=[note.date]))

        self.assertEqual(
            response.json(),
            {
                "file date": "2025-11-24",
                "note metadata": {"date": "2025-11-24"},
                "content": [
                    {"project": "P", "path": ["A"], "tags": [], "content": ["x"]}
                ],
            },
        )

    def test_note_sans_contenu(self):
        note = Note.objects.create(date="2025-11-24", body="")

        response = self.client.get(reverse("note_taking:note_json", args=[note.date]))

        self.assertEqual(response.json()["content"], [])


class ClearNotesRemovedTests(ViewTestCase):
    def test_get_ne_supprime_pas_les_notes(self):
        Note.objects.create(date="2025-11-24", body="# P\nx")

        response = self.client.get("/note_taking/notes/clear/")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Note.objects.count(), 1)

    def test_pages_de_notes_affichees(self):
        note = Note.objects.create(date="2025-11-24", body="# P\nx")

        for url in (
            reverse("note_taking:index"),
            reverse("note_taking:notes_list"),
            reverse("note_taking:note_detail", args=[note.date]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class RenderedPartsDisplayTests(ViewTestCase):
    """Le HTML rendu des passages est affiché tel quel (#56)."""

    RAW = "# P\n## S\nPremier paragraphe.\n\nSecond paragraphe."

    def setUp(self):
        self.note = Note.objects.create(date="2025-11-24", body=self.RAW)
        process_passages(self.note)

    def assertRenderedAsIs(self, response):
        html = response.content.decode()
        self.assertIn("<p>Premier paragraphe.</p>", html)
        self.assertNotIn("<p><p>", html)
        self.assertNotIn("</p><br>", html)

    def test_detail_de_la_note(self):
        response = self.client.get(
            reverse("note_taking:note_detail", args=[self.note.date])
        )

        self.assertRenderedAsIs(response)

    def test_resultats_de_recherche(self):
        response = self.client.get(
            reverse("note_taking:notes_search"),
            {"subjects": [str(Section.objects.get(name="S").pk)]},
        )

        self.assertRenderedAsIs(response)


class RenderedContentContainerTests(ViewTestCase):
    """Le contenu rendu est placé dans un conteneur stylé (listes visibles, #80)."""

    RAW = "# P\n## S\nPremier paragraphe.\n\n- un\n- deux"

    # Le paragraphe rendu se trouve dans le conteneur, avant toute fermeture de div.
    CONTAINER_REGEX = re.compile(
        r'<div class="rendered-content(?: [^"]*)?"[^>]*>(?:(?!</div>).)*'
        r"<p>Premier paragraphe\.</p>",
        re.DOTALL,
    )

    def setUp(self):
        self.note = Note.objects.create(date="2025-11-24", body=self.RAW)
        process_passages(self.note)

    def test_detail_de_la_note(self):
        response = self.client.get(
            reverse("note_taking:note_detail", args=[self.note.date])
        )

        self.assertRegex(response.content.decode(), self.CONTAINER_REGEX)

    def test_resultats_de_recherche(self):
        response = self.client.get(
            reverse("note_taking:notes_search"),
            {"subjects": [str(Section.objects.get(name="S").pk)]},
        )

        self.assertRegex(response.content.decode(), self.CONTAINER_REGEX)
