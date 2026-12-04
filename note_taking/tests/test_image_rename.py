"""Renommer une image en réécrivant ses références dans les notes (#197).

Une image est référencée par son nom de fichier, quel que soit le dossier écrit : la
renommer, c'est changer ce nom en base et réécrire les références des notes. Le
fichier stocké ne bouge pas.
"""

import unittest

from django.contrib.messages import get_messages
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from images.models import Image
from note_taking.models import Note
from note_taking.services import process_passages


def rewrite(body: str, old: str, new: str) -> tuple[str, int]:
    from note_taking.image_renaming import rewrite_image_references

    return rewrite_image_references(body, old, new)


class RewriteReferencesTests(SimpleTestCase):
    @unittest.expectedFailure
    def test_dossier_legende_et_attributs_gardes(self):
        body = (
            "![Le banc](images/banc.png){width=50%}\n"
            "texte ![](banc.png) et ![x](../autre/dossier/banc.png)\n"
            "![w](C:\\notes\\banc.png)"
        )

        self.assertEqual(
            rewrite(body, "banc.png", "vue-du-banc.png"),
            (
                "![Le banc](images/vue-du-banc.png){width=50%}\n"
                "texte ![](vue-du-banc.png) et ![x](../autre/dossier/vue-du-banc.png)\n"
                "![w](C:\\notes\\vue-du-banc.png)",
                4,
            ),
        )

    @unittest.expectedFailure
    def test_legende_qui_reprend_l_ancien_nom_inchangee(self):
        self.assertEqual(
            rewrite("![banc.png](images/banc.png)", "banc.png", "b.png"),
            ("![banc.png](images/b.png)", 1),
        )

    @unittest.expectedFailure
    def test_autres_images_liens_et_url_externes_intacts(self):
        body = (
            "![](images/banc2.png) ![](images/grand-banc.png)\n"
            "[le fichier](images/banc.png) ![](https://exemple.fr/banc.png)\n"
            "![](images/Banc.png)"
        )

        self.assertEqual(rewrite(body, "banc.png", "b.png"), (body, 0))


class RenameImageTests(TestCase):
    def setUp(self):
        # Le fichier stocké a un autre nom que l'image : il ne doit pas changer.
        self.image = Image.objects.create(
            name="capture-2026-11-25-180948.png", file="note_images/stocke.png"
        )

    def note(self, day: str, body: str) -> Note:
        note = Note.objects.create(date=day, body=body)
        process_passages(note)
        return note

    def rename(self, name: str, image: Image | None = None):
        image = image or self.image
        return self.client.post(
            reverse("note_taking:rename_image", args=[image.pk]), {"name": name}
        )

    def messages(self, response) -> list[tuple[str, str]]:
        return [(m.level_tag, m.message) for m in get_messages(response.wsgi_request)]

    @unittest.expectedFailure
    def test_renomme_et_reecrit_les_notes(self):
        first = self.note(
            "2026-11-25",
            "# P\n![Capture](images/capture-2026-11-25-180948.png){width=40%}\n"
            "## S\n![](capture-2026-11-25-180948.png)",
        )
        second = self.note("2026-11-26", "![](../img/capture-2026-11-25-180948.png)")
        other = self.note("2026-11-27", "# P\nrien")

        response = self.rename("vue-du-banc")

        self.assertRedirects(
            response, reverse("note_taking:image_detail", args=[self.image.pk])
        )
        self.image.refresh_from_db()
        self.assertEqual(self.image.name, "vue-du-banc.png")
        self.assertEqual(self.image.file.name, "note_images/stocke.png")
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(
            first.body,
            "# P\n![Capture](images/vue-du-banc.png){width=40%}\n"
            "## S\n![](vue-du-banc.png)",
        )
        self.assertEqual(second.body, "![](../img/vue-du-banc.png)")
        self.assertEqual(first.updated_by, Note.Source.IMAGE_RENAME)
        self.assertEqual(
            Note.objects.get(pk=other.pk).updated_by, other.updated_by
        )  # une note sans l'image n'est pas réenregistrée
        # Les passages, recalculés, retrouvent l'image sous son nouveau nom.
        self.assertEqual(
            set(Note.objects.filter(passages__images=self.image).distinct()),
            {first, second},
        )
        self.assertEqual(
            self.messages(response),
            [
                (
                    "success",
                    "L'image « capture-2026-11-25-180948.png » est renommée "
                    "« vue-du-banc.png » : 3 références réécrites dans 2 notes.",
                )
            ],
        )

    @unittest.expectedFailure
    def test_image_inutilisee(self):
        response = self.rename("banc")

        self.image.refresh_from_db()
        self.assertEqual(self.image.name, "banc.png")
        self.assertEqual(
            self.messages(response),
            [
                (
                    "success",
                    "L'image « capture-2026-11-25-180948.png » est renommée "
                    "« banc.png » : aucune note ne l'utilisait.",
                )
            ],
        )

    @unittest.expectedFailure
    def test_une_reference_dans_une_note(self):
        self.note("2026-11-25", "![](images/capture-2026-11-25-180948.png)")

        response = self.rename("banc")

        self.assertEqual(
            self.messages(response)[0][1],
            "L'image « capture-2026-11-25-180948.png » est renommée « banc.png » : "
            "1 référence réécrite dans 1 note.",
        )

    @unittest.expectedFailure
    def test_extension_gardee_meme_ecrite(self):
        self.rename("  banc.png  ")

        self.image.refresh_from_db()
        self.assertEqual(self.image.name, "banc.png")

    @unittest.expectedFailure
    def test_autre_extension_comprise_dans_le_nom(self):
        self.rename("banc.jpg")

        self.image.refresh_from_db()
        self.assertEqual(self.image.name, "banc.jpg.png")

    @unittest.expectedFailure
    def test_changer_la_casse_seulement(self):
        self.rename("Capture-2026-11-25-180948")

        self.image.refresh_from_db()
        self.assertEqual(self.image.name, "Capture-2026-11-25-180948.png")

    @unittest.expectedFailure
    def test_noms_refuses(self):
        Image.objects.create(name="banc.png", file="note_images/banc.png")
        refused = {
            "": "Le nom de l'image ne peut pas être vide.",
            "  .png ": "Le nom de l'image ne peut pas être vide.",
            "capture-2026-11-25-180948": (
                "Le nouveau nom est celui de l'image : rien à renommer."
            ),
            "banc": "Une image nommée « banc.png » existe déjà.",
            "BANC": "Une image nommée « banc.png » existe déjà.",
            "vue du banc": (
                "Le nom de l'image ne peut contenir ni espace ni aucun de ces "
                'caractères : \\ / : * ? " < > | ( ) [ ] # %'
            ),
            "vue(1)": (
                "Le nom de l'image ne peut contenir ni espace ni aucun de ces "
                'caractères : \\ / : * ? " < > | ( ) [ ] # %'
            ),
            "dossier/banc": (
                "Le nom de l'image ne peut contenir ni espace ni aucun de ces "
                'caractères : \\ / : * ? " < > | ( ) [ ] # %'
            ),
            ".cache": "Le nom de l'image ne peut ni commencer ni finir par un point.",
            "banc.": "Le nom de l'image ne peut ni commencer ni finir par un point.",
        }
        note = self.note("2026-11-25", "![](images/capture-2026-11-25-180948.png)")
        body = note.body
        for name, error in refused.items():
            with self.subTest(name=name):
                response = self.rename(name)

                self.assertRedirects(
                    response,
                    reverse("note_taking:image_detail", args=[self.image.pk]),
                )
                self.assertEqual(self.messages(response), [("error", error)])
                self.image.refresh_from_db()
                self.assertEqual(self.image.name, "capture-2026-11-25-180948.png")
                note.refresh_from_db()
                self.assertEqual(note.body, body)

    @unittest.expectedFailure
    def test_nom_trop_long(self):
        response = self.rename("a" * 252)

        self.assertEqual(
            self.messages(response),
            [("error", "Le nom de l'image ne peut pas dépasser 255 caractères.")],
        )

    @unittest.expectedFailure
    def test_tout_ou_rien(self):
        """Une note qui ne s'analyse plus annule tout : image et autres notes."""
        good = self.note("2026-11-25", "![](images/capture-2026-11-25-180948.png)")
        # Date des métadonnées différente de celle de la note : l'analyse échoue.
        Note.objects.create(
            date="2026-11-26",
            body="---\ndate: 2026-01-01\n---\n![](capture-2026-11-25-180948.png)",
        )

        response = self.rename("banc")

        self.assertEqual(self.messages(response)[0][0], "error")
        self.image.refresh_from_db()
        self.assertEqual(self.image.name, "capture-2026-11-25-180948.png")
        good.refresh_from_db()
        self.assertEqual(good.body, "![](images/capture-2026-11-25-180948.png)")
        self.assertTrue(good.passages.filter(images=self.image).exists())

    @unittest.expectedFailure
    def test_uniquement_en_post(self):
        url = reverse("note_taking:rename_image", args=[self.image.pk])

        self.assertEqual(self.client.get(url).status_code, 405)

    @unittest.expectedFailure
    def test_formulaire_sur_la_page_de_l_image(self):
        response = self.client.get(
            reverse("note_taking:image_detail", args=[self.image.pk])
        )

        action = reverse("note_taking:rename_image", args=[self.image.pk])
        self.assertContains(response, f'<form method="post" action="{action}"')
        self.assertContains(response, 'value="capture-2026-11-25-180948"')
        self.assertContains(response, ".png</span>")
