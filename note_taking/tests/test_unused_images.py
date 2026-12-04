"""Tests de la suppression groupée des images inutilisées (#395)."""

import re
import shutil
import tempfile
import unittest
from datetime import timedelta

from django.contrib.messages import get_messages
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import Project
from images.models import Image
from images.services import import_image
from images.tests.files import image_file
from note_taking.exceptions import ImageNotFoundError
from note_taking.models import Note, Passage, PassageImageLink
from note_taking.services import process_passages

MEDIA_ROOT = tempfile.mkdtemp()

DISABLED_BUTTON = r"<button[^>]*\sdisabled(?=[\s>])"


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class UnusedImagesTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def image(self, name: str, age: timedelta = timedelta(days=3)) -> Image:
        """Une image importée il y a `age` (par défaut, assez vieille pour partir)."""
        image = import_image(image_file(name, name))
        Image.objects.filter(pk=image.pk).update(created_at=timezone.now() - age)
        image.refresh_from_db()
        return image

    def use(self, image: Image, note_date: str = "2025-11-24") -> None:
        note = Note.objects.get_or_create(date=note_date)[0]
        passage = Passage.objects.create(
            note=note, project=Project.objects.get_or_create(name="P")[0]
        )
        PassageImageLink.objects.create(passage=passage, image=image)

    def delete_unused(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("note_taking:delete_unused_images"))

    def page(self, query: str = "") -> str:
        return self.client.get(
            reverse("note_taking:images_list") + query
        ).content.decode()

    def messages(self, response) -> list[tuple[str, str]]:
        return [(m.level_tag, m.message) for m in get_messages(response.wsgi_request)]


class FindUnusedImagesTests(UnusedImagesTestCase):
    @unittest.expectedFailure
    def test_seules_les_images_sans_passage_sont_inutilisees(self):
        from note_taking.unused_images import find_unused_images

        libre = self.image("libre.png")
        self.use(self.image("utilisee.png"))

        unused = find_unused_images()

        self.assertEqual(unused.deletable, [libre])
        self.assertEqual(unused.recent, [])

    @unittest.expectedFailure
    def test_images_recentes_gardees(self):
        """Une capture collée dans une note pas encore enregistrée (#196) part
        pas : l'image importée depuis moins de 24 h est gardée."""
        from note_taking.unused_images import find_unused_images

        ancienne = self.image("ancienne.png", timedelta(hours=25))
        recente = self.image("recente.png", timedelta(hours=23))

        unused = find_unused_images()

        self.assertEqual(unused.deletable, [ancienne])
        self.assertEqual(unused.recent, [recente])

    def test_note_dont_l_analyse_a_echoue_peut_citer_une_image_sans_lien(self):
        """#221 : l'analyse échoue (une autre image manque), le texte est gardé mais
        les liens vers les images ne sont pas recalculés."""
        image = self.image("schema.png")
        note = Note.objects.create(
            date="2025-11-24",
            body="# P\n\n![](images/schema.png)\n![](images/absente.png)\n",
        )

        with self.assertRaises(ImageNotFoundError):
            process_passages(note)

        self.assertFalse(image.passage_links.exists())

    @unittest.expectedFailure
    def test_image_citee_dans_le_texte_d_une_note_gardee(self):
        """Une note dont l'analyse a échoué cite une image sans lien vers elle (#221) :
        son nom dans le texte d'une note suffit à la garder."""
        from note_taking.unused_images import find_unused_images

        self.image("schema.png")
        libre = self.image("libre.png")
        note = Note.objects.create(
            date="2025-11-24",
            body="# P\n\n![](images/schema.png)\n![](images/absente.png)\n",
        )
        with self.assertRaises(ImageNotFoundError):
            process_passages(note)

        self.assertEqual(find_unused_images().deletable, [libre])


class DeleteUnusedImagesViewTests(UnusedImagesTestCase):
    @unittest.expectedFailure
    def test_suppression_des_images_inutilisees(self):
        libre_a = self.image("a.png")
        libre_b = self.image("b.png")
        utilisee = self.image("utilisee.png")
        self.use(utilisee)
        files = [(i.file.storage, i.file.name) for i in (libre_a, libre_b)]

        response = self.delete_unused()

        self.assertRedirects(response, reverse("note_taking:images_list"))
        self.assertEqual(list(Image.objects.all()), [utilisee])
        for storage, name in files:
            self.assertFalse(storage.exists(name))
        self.assertEqual(
            self.messages(response),
            [("success", "2 images inutilisées sont supprimées.")],
        )

    @unittest.expectedFailure
    def test_compte_rendu_cite_les_images_recentes_gardees(self):
        self.image("ancienne.png")
        self.image("recente-1.png", timedelta(hours=1))
        self.image("recente-2.png", timedelta(hours=2))

        response = self.delete_unused()

        self.assertEqual(Image.objects.count(), 2)
        self.assertEqual(
            self.messages(response),
            [
                (
                    "success",
                    "1 image inutilisée est supprimée. 2 images récentes sont gardées.",
                )
            ],
        )

    @unittest.expectedFailure
    def test_rien_a_supprimer_toast_d_information(self):
        self.use(self.image("utilisee.png"))

        response = self.delete_unused()

        self.assertEqual(Image.objects.count(), 1)
        self.assertEqual(
            self.messages(response),
            [("info", "Aucune image inutilisée à supprimer.")],
        )

    @unittest.expectedFailure
    def test_suppression_uniquement_en_post(self):
        self.image("libre.png")

        response = self.client.get(reverse("note_taking:delete_unused_images"))

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Image.objects.count(), 1)


class ImagesListTests(UnusedImagesTestCase):
    @unittest.expectedFailure
    def test_bouton_avec_le_nombre_et_la_confirmation(self):
        self.image("a.png")
        self.image("b.png")
        self.image("recente.png", timedelta(hours=1))

        html = self.page()

        self.assertIn("Supprimer les images inutilisées (2)", html)
        self.assertIn(f'action="{reverse("note_taking:delete_unused_images")}"', html)
        self.assertIn(
            "Supprimer définitivement les 2 images inutilisées ? "
            "1 image récente est gardée.",
            html,
        )
        self.assertNotRegex(html, DISABLED_BUTTON)

    @unittest.expectedFailure
    def test_bouton_desactive_avec_sa_raison_sans_image_inutilisee(self):
        self.use(self.image("utilisee.png"))

        html = self.page()

        match = re.search(
            r'<button[^>]*aria-describedby="([^"]+)"[^>]*\sdisabled(?=[\s>])', html
        )
        self.assertIsNotNone(match)
        self.assertRegex(html, rf'id="{match[1]}"[^>]*>Aucune image inutilisée\.')

    @unittest.expectedFailure
    def test_filtre_inutilisees(self):
        self.image("libre.png")
        self.image("recente.png", timedelta(hours=1))
        self.use(self.image("utilisee.png"))

        tout = self.page()
        inutilisees = self.page("?filter=unused")

        self.assertIn("utilisee.png", tout)
        self.assertIn("?filter=unused", tout)
        self.assertIn("libre.png", inutilisees)
        self.assertIn("recente.png", inutilisees)
        self.assertNotIn(">utilisee.png<", inutilisees)
        self.assertRegex(inutilisees, r'aria-current="true"[^>]*>\s*Inutilisées')
