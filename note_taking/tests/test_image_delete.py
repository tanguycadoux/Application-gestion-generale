"""Tests de la suppression d'une image depuis sa page de détail (#85)."""

import shutil
import tempfile

from django.contrib.messages import get_messages
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Project
from images.models import Image
from images.services import import_image
from images.tests.files import image_file
from note_taking.models import Note, Passage, PassageImageLink

MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ImageDeleteTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.image = import_image(image_file("banc.png"))

    def use(self, note_date: str = "2025-11-24") -> None:
        note = Note.objects.get_or_create(date=note_date)[0]
        part = Passage.objects.create(
            note=note, project=Project.objects.get_or_create(name="P")[0]
        )
        PassageImageLink.objects.create(passage=part, image=self.image)

    def delete(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                reverse("note_taking:delete_image", args=[self.image.pk])
            )

    def detail(self) -> str:
        url = reverse("note_taking:image_detail", args=[self.image.pk])
        return self.client.get(url).content.decode()

    def test_suppression_d_une_image_inutilisee(self):
        response = self.delete()

        self.assertRedirects(response, reverse("note_taking:images_list"))
        self.assertFalse(Image.objects.filter(pk=self.image.pk).exists())
        self.assertIn(
            "L'image « banc.png » est supprimée.",
            [m.message for m in get_messages(response.wsgi_request)],
        )

    def test_suppression_refusee_si_l_image_est_utilisee(self):
        self.use()

        response = self.delete()

        self.assertRedirects(
            response, reverse("note_taking:image_detail", args=[self.image.pk])
        )
        self.assertTrue(Image.objects.filter(pk=self.image.pk).exists())
        self.assertEqual(
            [m.level_tag for m in get_messages(response.wsgi_request)], ["error"]
        )

    def test_suppression_uniquement_en_post(self):
        response = self.client.get(
            reverse("note_taking:delete_image", args=[self.image.pk])
        )

        self.assertEqual(response.status_code, 405)

    def test_bouton_actif_avec_confirmation_pour_une_image_inutilisee(self):
        html = self.detail()

        self.assertIn(
            f'action="{reverse("note_taking:delete_image", args=[self.image.pk])}"',
            html,
        )
        self.assertIn('popovertarget="delete-image"', html)
        self.assertIn("Supprimer définitivement l'image\u00a0?", html)
        # L'attribut, pas une classe `disabled:…`.
        self.assertNotRegex(html, r"<button[^>]*\sdisabled(?=[\s>])")

    def test_bouton_desactive_avec_la_raison_si_l_image_est_utilisee(self):
        self.use("2025-11-24")
        self.use("2026-02-03")

        html = self.detail()

        self.assertRegex(html, r"<button[^>]*\sdisabled(?=[\s>])")
        self.assertIn("utilisée par 2 notes", html)

    def test_confirmation_sans_script(self):
        """La popover est native : plus de script de confirmation (#292)."""
        html = self.detail()

        self.assertIsNone(finders.find("core/confirm.js"))
        self.assertNotIn("core/confirm.js", html)

    def test_raison_en_tete_du_contenu_reliee_au_bouton(self):
        """Le bouton est dans la barre de page (#546) : la raison ouvre le contenu."""
        self.use()

        html = self.detail()

        self.assertRegex(html, r'<button [^>]*aria-describedby="image-usage"')
        self.assertRegex(
            html,
            r'<article>\s*(?:\{#.*?#\}\s*)?<p id="image-usage"[^>]*>Suppression impossible',
        )
