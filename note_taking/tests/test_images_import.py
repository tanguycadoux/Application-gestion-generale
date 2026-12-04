"""Importer des images depuis leur page : bouton, zone de dépôt, compte rendu (#321)."""

import html
import json
import re
import shutil
import tempfile
import unittest

from django.contrib.messages import get_messages
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core import headless_chrome
from images.models import Image
from images.services import import_image
from images.tests.files import image_file
from note_taking.tests.editor_page import PAGE_DIR, PAGE_SETTINGS

MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ImportImageFilesTests(TestCase):
    """Le service : des images seulement, chacune sous son nom d'origine."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def run_import(self, *files):
        from note_taking.importing import import_image_files

        return import_image_files(list(files))

    @unittest.expectedFailure
    def test_images_importees_sous_leur_nom(self):
        report = self.run_import(image_file("schema.png"), image_file("banc.png"))

        self.assertEqual(report.images_imported, ["banc.png", "schema.png"])
        self.assertEqual(
            set(Image.objects.values_list("name", flat=True)),
            {"banc.png", "schema.png"},
        )

    @unittest.expectedFailure
    def test_nom_deja_pris_image_gardee(self):
        """La base fait foi, comme à l'import unifié : rien n'est remplacé."""
        existing = import_image(image_file("banc.png"))

        report = self.run_import(image_file("banc.png", "autre"))

        self.assertEqual(report.images_kept, ["banc.png"])
        self.assertEqual(report.images_imported, [])
        self.assertEqual(Image.objects.get().pk, existing.pk)

    @unittest.expectedFailure
    def test_fichier_qui_n_est_pas_une_image_refuse_avec_la_raison(self):
        report = self.run_import(SimpleUploadedFile("2025-11-24.qmd", b"# P\n"))

        self.assertEqual(len(report.images_failed), 1)
        name, error = report.images_failed[0]
        self.assertEqual(name, "2025-11-24.qmd")
        self.assertIn("n'est pas une image", error)
        self.assertEqual(report.created, [])
        self.assertEqual(report.ignored, [])

    @unittest.expectedFailure
    def test_contenu_illisible_refuse(self):
        report = self.run_import(SimpleUploadedFile("faux.png", b"pas une image"))

        self.assertEqual([name for name, _ in report.images_failed], ["faux.png"])
        self.assertEqual(Image.objects.count(), 0)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ImportImagesViewTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def post(self, *files):
        data = {"import_images": list(files)} if files else {}
        return self.client.post(reverse("note_taking:import_images"), data)

    @unittest.expectedFailure
    def test_compte_rendu(self):
        import_image(image_file("banc.png"))

        response = self.post(
            image_file("banc.png"),
            image_file("schema.png"),
            SimpleUploadedFile("notes.txt", b"x"),
        )

        self.assertContains(response, "<h1>Compte rendu de l'import d'images</h1>")
        self.assertContains(response, "Images importées (1)")
        self.assertContains(response, "Images gardées, déjà en base sous ce nom (1)")
        self.assertContains(response, "Images en erreur (1)")
        self.assertContains(response, "<code>notes.txt</code>")
        self.assertContains(response, f'href="{reverse("note_taking:images_list")}"')

    @unittest.expectedFailure
    def test_images_importees_ouvertes(self):
        """Sur cette page, les images importées sont ce qu'on vient chercher."""
        response = self.post(image_file("schema.png"))

        self.assertRegex(
            response.content.decode(),
            r"<details open>\s*<summary[^>]*>Images importées \(1\)",
        )

    @unittest.expectedFailure
    def test_sans_fichier(self):
        response = self.post()

        self.assertRedirects(response, reverse("note_taking:images_list"))
        self.assertEqual(
            [str(m) for m in get_messages(response.wsgi_request)],
            ["Aucun fichier sélectionné."],
        )

    @unittest.expectedFailure
    def test_post_seulement(self):
        response = self.client.get(reverse("note_taking:import_images"))

        self.assertEqual(response.status_code, 405)

    def test_l_import_unifie_garde_sa_partie_images(self):
        response = self.client.post(
            reverse("note_taking:import_files"),
            {"import_files": [image_file("banc.png")]},
        )

        self.assertContains(response, '<h2 id="report-images">Images</h2>')
        self.assertContains(response, "Images importées (1)")


class ImagesPageTests(TestCase):
    def html(self) -> str:
        return self.client.get(reverse("note_taking:images_list")).content.decode()

    @unittest.expectedFailure
    def test_formulaire_d_import(self):
        html = self.html()

        self.assertIn(
            f'<form id="images-import" method="post" '
            f'action="{reverse("note_taking:import_images")}" '
            'enctype="multipart/form-data"',
            html,
        )
        self.assertRegex(
            html,
            r'<input type="file" name="import_images" id="import_images"[^>]* multiple',
        )
        self.assertIn('<label for="import_images">', html)
        self.assertIn("Importer des images</button>", html)

    @unittest.expectedFailure
    def test_zone_de_depot_annoncee_et_cachee(self):
        html = self.html()

        self.assertRegex(
            html,
            r'<div id="image-drop-zone"[^>]* hidden[^>]*>\s*<p[^>]*>Déposer pour importer</p>',
        )

    @unittest.expectedFailure
    def test_coller_et_deposer_expliques(self):
        html = self.html()

        self.assertIn("déposez des fichiers sur cette page", html)


# Le script de test : la page des images, puis un fichier glissé, déposé, et un collé.
SCRIPT = """
<script type="module">
const tick = (ms = 50) => new Promise((resolve) => setTimeout(resolve, ms));
const zone = document.getElementById("image-drop-zone");
const form = document.getElementById("images-import");
const input = document.getElementById("import_images");
const result = { submitted: [], uploads: [] };
form.addEventListener("submit", (event) => {
  event.preventDefault();
  result.submitted.push([...input.files].map((f) => f.name));
});
// Le collage passe toujours par l'import des captures, sous un nom généré (#196).
window.fetch = async (url, options) => {
  result.uploads.push({ url, name: options.body.get("image").name });
  return new Response("{}", { status: 400 });
};
await tick(300);
const files = () => {
  const data = new DataTransfer();
  data.items.add(new File(["x"], "schema.png", { type: "image/png" }));
  data.items.add(new File(["y"], "notes.txt", { type: "text/plain" }));
  return data;
};
const fire = (type, target = document.body) => {
  const event = new DragEvent(type, { dataTransfer: files(), bubbles: true, cancelable: true });
  target.dispatchEvent(event);
  return event.defaultPrevented;
};
result.hiddenAtFirst = zone.hidden;
fire("dragenter");
fire("dragenter", document.querySelector("h1"));
fire("dragleave");
result.shownWhileOver = !zone.hidden;
fire("dragleave", document.querySelector("h1"));
result.hiddenAfterLeave = zone.hidden;
fire("dragenter");
result.dragoverPrevented = fire("dragover");
result.dropPrevented = fire("drop");
result.hiddenAfterDrop = zone.hidden;
const paste = new ClipboardEvent("paste", { clipboardData: new DataTransfer(), bubbles: true, cancelable: true });
paste.clipboardData.items.add(new File(["z"], "image.png", { type: "image/png" }));
document.dispatchEvent(paste);
await tick(300);
const text = "<pre id=" + '"out">' + JSON.stringify(result).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</pre>";
document.body.insertAdjacentHTML("beforeend", text);
</script>
"""


@unittest.skipUnless(headless_chrome.is_available(), "Chrome n'est pas installé.")
@PAGE_SETTINGS
class DropZoneInChromeTests(StaticLiveServerTestCase):
    """La vraie page des images, chargée dans Chrome avec un script qui y dépose des
    fichiers ; l'envoi du formulaire est intercepté."""

    def run_page(self) -> dict:
        page = self.client.get(reverse("note_taking:images_list")).content.decode()
        (PAGE_DIR / "images_list.html").write_text(
            page.replace("</body>", SCRIPT + "</body>"), encoding="utf-8"
        )
        dom = headless_chrome.dump_url(
            f"{self.live_server_url}/static/images_list.html"
        )
        found = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
        return json.loads(html.unescape(found[1])) if found else {}

    @unittest.expectedFailure
    def test_deposer_des_fichiers_les_importe_sous_leur_nom(self):
        result = self.run_page()

        self.assertTrue(result["hiddenAtFirst"])
        self.assertTrue(result["shownWhileOver"])
        self.assertTrue(result["hiddenAfterLeave"])
        self.assertTrue(result["dragoverPrevented"])
        self.assertTrue(result["dropPrevented"])
        self.assertTrue(result["hiddenAfterDrop"])
        # Tous les fichiers déposés : un refus s'affiche avec sa raison au compte rendu.
        self.assertEqual(result["submitted"], [["schema.png", "notes.txt"]])

    @unittest.expectedFailure
    def test_coller_importe_toujours_une_capture(self):
        result = self.run_page()

        self.assertEqual(len(result["uploads"]), 1)
        self.assertEqual(result["uploads"][0]["name"], "image.png")
