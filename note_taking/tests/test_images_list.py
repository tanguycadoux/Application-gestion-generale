"""Page des images : légendes, tri et recherche par nom (#537)."""

import html
import json
import re
import shutil
import tempfile
import unittest
from datetime import timedelta

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.urls import reverse

from core import headless_chrome
from images.services import import_image
from images.tests.files import image_file
from note_taking.tests.editor_page import PAGE_DIR, PAGE_SETTINGS
from note_taking.tests.test_unused_images import UnusedImagesTestCase

MEDIA_ROOT = tempfile.mkdtemp()


def names(html: str) -> list[str]:
    """Les noms des vignettes, dans l'ordre de la page."""
    return re.findall(r'<figcaption[^>]*>\s*<span class="[^"]*">([^<]+)</span>', html)


class ImagesListTests(UnusedImagesTestCase):
    def setUp(self):
        self.banc = self.image("banc.png", age=timedelta(days=10))
        self.schema = self.image("Schema.png", age=timedelta(days=2))
        self.capture = self.image("capture-1.png", age=timedelta(days=5))
        self.use(self.banc, "2025-11-24")
        self.use(self.banc, "2025-11-25")
        self.use(self.schema, "2025-11-24")

    def test_tri_par_nom_par_defaut_sans_tenir_compte_de_la_casse(self):
        self.assertEqual(
            names(self.page()), ["banc.png", "capture-1.png", "Schema.png"]
        )

    def test_tri_par_date_d_import(self):
        self.assertEqual(
            names(self.page("?sort=-created")),
            ["Schema.png", "capture-1.png", "banc.png"],
        )
        self.assertEqual(
            names(self.page("?sort=created")),
            ["banc.png", "capture-1.png", "Schema.png"],
        )

    def test_tri_inconnu_revient_au_tri_par_nom(self):
        self.assertEqual(
            names(self.page("?sort=taille")),
            ["banc.png", "capture-1.png", "Schema.png"],
        )

    def test_recherche_par_nom_sans_tenir_compte_de_la_casse(self):
        self.assertEqual(names(self.page("?q=SCHE")), ["Schema.png"])

    def test_recherche_et_filtre_inutilisees_ensemble(self):
        self.assertEqual(names(self.page("?filter=unused&q=c")), ["capture-1.png"])

    def test_aucune_image_ne_correspond(self):
        html = self.page("?q=absente")

        self.assertEqual(names(html), [])
        self.assertIn("Aucune image ne correspond à « absente ».", html)

    def test_formulaire_de_recherche_et_de_tri(self):
        html = self.page("?filter=unused&q=ban&sort=-created")

        self.assertRegex(html, r'<form [^>]*role="search"[^>]*method="get"')
        self.assertRegex(
            html, r'<input type="search" name="q" id="images-q" value="ban"'
        )
        self.assertIn('<label for="images-q">', html)
        self.assertRegex(html, r'<option value="-created" selected>')
        # Le filtre « Inutilisées » est gardé quand on cherche ou trie.
        self.assertIn('<input type="hidden" name="filter" value="unused">', html)

    def test_legende_date_et_nombre_de_notes(self):
        html = self.page()

        self.assertRegex(
            html,
            r"(?s)banc\.png</span>.*?<time [^>]*>.*?</time>.*?2 notes",
        )
        self.assertIn("1 note</", html)

    def test_image_inutilisee_signalee(self):
        html = self.page()

        figure = re.search(r"capture-1\.png</span>.*?</figcaption>", html, re.S)[0]
        self.assertIn("Inutilisée", figure)
        self.assertEqual(html.count("Inutilisée</"), 1)

    def test_fiche_d_un_projet_garde_ses_vignettes(self):
        """La grille sert aussi la fiche d'un projet (#205), sans les nouvelles légendes."""
        from core.models import Project

        project = Project.objects.get(name="P")
        html = self.client.get(
            reverse("core:project_detail", args=[project.pk])
        ).content.decode()

        self.assertIn("banc.png", html)
        self.assertNotIn("Inutilisée", html)


class ImagesListLiveUpdateTests(UnusedImagesTestCase):
    """La liste suit la saisie, comme la recherche de notes : htmx ne remplace que les
    vignettes et met l'adresse à jour."""

    def setUp(self):
        self.image("banc.png")
        self.image("schema.png")

    def test_formulaire_envoye_pendant_la_saisie(self):
        html = self.page()
        url = reverse("note_taking:images_list")

        self.assertRegex(
            html,
            r'<form [^>]*role="search"[^>]*'
            + f'data-hx-get="{url}" data-hx-target="#images-results" '
            'data-hx-push-url="true" '
            'data-hx-trigger="input delay:300ms, change delay:200ms"',
        )
        self.assertRegex(html, r'<div id="images-results" aria-live="polite">')

    def test_reponse_htmx_les_vignettes_seulement(self):
        response = self.client.get(
            reverse("note_taking:images_list") + "?q=sche",
            headers={"HX-Request": "true"},
        )
        html = response.content.decode()

        self.assertNotIn("<html", html)
        self.assertNotIn('role="search"', html)
        self.assertEqual(names(html), ["schema.png"])

    def test_reponse_htmx_met_a_jour_les_liens_du_filtre(self):
        """Les liens « Toutes » et « Inutilisées » gardent la recherche en cours."""
        response = self.client.get(
            reverse("note_taking:images_list") + "?q=sche",
            headers={"HX-Request": "true"},
        )
        html = response.content.decode()

        self.assertRegex(html, r'<nav id="images-filter" data-hx-swap-oob="true"')
        self.assertIn('href="?q=sche&amp;filter=unused"', html)

    def test_page_complete_sans_htmx(self):
        html = self.page("?q=sche")

        self.assertIn("<html", html)
        self.assertEqual(names(html), ["schema.png"])


# Taper un nom dans la page des images, chargée dans Chrome : htmx remplace les vignettes
# et le filtre, et met l'adresse à jour.
LIVE_SCRIPT = """
<script type="module">
const tick = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const names = () => [...document.querySelectorAll("#images-results figcaption > span:first-child")].map((s) => s.textContent);
await tick(300);
const result = { before: names() };
const field = document.getElementById("images-q");
field.value = "sche";
field.dispatchEvent(new Event("input", { bubbles: true }));
await tick(1500);
result.after = names();
result.search = location.search;
result.unusedLink = document.querySelector("#images-filter li:last-child a").getAttribute("href");
result.formKept = !!document.querySelector('form[role="search"]');
const text = "<pre id=" + '"out">' + JSON.stringify(result).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</pre>";
document.body.insertAdjacentHTML("beforeend", text);
</script>
"""


@unittest.skipUnless(headless_chrome.is_available(), "Chrome n'est pas installé.")
@PAGE_SETTINGS
class LiveUpdateInChromeTests(StaticLiveServerTestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    @override_settings(MEDIA_ROOT=MEDIA_ROOT)
    def test_la_liste_suit_la_saisie(self):
        for name in ("banc.png", "schema.png"):
            import_image(image_file(name))
        page = self.client.get(reverse("note_taking:images_list")).content.decode()
        (PAGE_DIR / "images_live.html").write_text(
            page.replace("</body>", LIVE_SCRIPT + "</body>"), encoding="utf-8"
        )

        dom = headless_chrome.dump_url(
            f"{self.live_server_url}/static/images_live.html"
        )
        found = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
        result = json.loads(html.unescape(found[1])) if found else {}

        self.assertEqual(result["before"], ["banc.png", "schema.png"])
        self.assertEqual(result["after"], ["schema.png"])
        self.assertEqual(result["search"], "?q=sche&sort=name")
        self.assertEqual(result["unusedLink"], "?q=sche&sort=name&filter=unused")
        self.assertTrue(result["formKept"])
