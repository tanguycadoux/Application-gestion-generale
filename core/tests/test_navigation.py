"""Menu commun aux apps, repliable en icônes (#232)."""

import re

from django.templatetags.static import static
from django.test import TestCase
from django.urls import reverse

from core.app_registry import NavItem, NavSection, nav_sections


class NavigationTests(TestCase):
    def test_sections_rangees_par_ordre(self):
        self.assertEqual(
            [section.label for section in nav_sections()],
            ["Notes", "Tâches", "Projets"],
        )

    def test_chaque_entree_est_une_adresse_valide(self):
        for section in nav_sections():
            for item in section.items:
                with self.subTest(item=item.url_name):
                    self.assertTrue(reverse(item.url_name))

    def test_menu_identique_d_une_page_a_l_autre(self):
        def menu(url):
            html = self.client.get(url).content.decode()
            nav = re.search(r"<nav .*?</nav>", html, re.S).group()
            return re.sub(r'\s*aria-current="page"|\s*bg-white', "", nav)

        pages = ("/", reverse("note_taking:index"), reverse("todolist:task_list"))
        self.assertEqual(len({menu(url) for url in pages}), 1)

    def test_libelle_en_aria_label_et_infobulle(self):
        html = self.client.get("/").content.decode()

        for item in (section.items[0] for section in nav_sections()):
            with self.subTest(item=item.label):
                self.assertRegex(
                    html,
                    rf'href="{reverse(item.url_name)}" title="{item.label}" '
                    rf'aria-label="{item.label}"',
                )

    def test_sections_nommees_pour_les_lecteurs_d_ecran(self):
        html = self.client.get("/").content.decode()

        for number in (1, 2, 3):
            self.assertIn(f'<ul aria-labelledby="nav-section-{number}">', html)
            self.assertIn(f'id="nav-section-{number}"', html)

    def test_bouton_de_repli_cache_sans_javascript(self):
        html = self.client.get("/").content.decode()

        button = re.search(r'<button type="button" id="nav-toggle"[^>]*>', html).group()
        self.assertIn(" hidden ", button)
        self.assertIn('aria-controls="main-nav"', button)
        self.assertIn('aria-expanded="true"', button)
        self.assertIn(f'<script src="{static("core/nav.js")}">', html)

    def test_page_courante_marquee(self):
        response = self.client.get(reverse("note_taking:notes_list"))

        self.assertContains(response, 'aria-current="page"', count=1)

    def test_section_declaree_par_une_app(self):
        section = NavSection("Test", 5, (NavItem("core:projects", "Liste", "folder"),))

        self.assertEqual(section.items[0].url_name, "core:projects")


class NarrowScreenTests(TestCase):
    """Sous 640 px (`sm`), le menu laisse toute la largeur au contenu : un bouton
    de la barre de page l'ouvre par-dessus (#513, #544). Le comportement (Échap, clic hors du
    menu, focus) se vérifie dans le navigateur."""

    def setUp(self):
        self.html = self.client.get("/").content.decode()

    def tag(self, pattern: str) -> str:
        match = re.search(pattern, self.html)
        assert match, pattern
        return match.group()

    def test_bouton_d_ouverture_dans_la_barre_de_page_avant_le_titre(self):
        main = self.html[self.html.index("<main") :]
        header = re.search(
            r"<header [^>]*data-page-bar.*?</header>", main, re.S
        ).group()
        button = re.search(r'<button type="button" id="nav-open"[^>]*>', header)
        self.assertLess(header.index('id="nav-open"'), header.index("<h1"))

        self.assertIsNotNone(button)
        button = button.group()
        # Sans JavaScript il ne ferait rien : nav.js le montre.
        self.assertIn(" hidden ", button)
        self.assertIn("sm:hidden", button.split('class="')[1].split('"')[0].split())
        self.assertIn('aria-controls="main-nav"', button)
        self.assertIn('aria-expanded="false"', button)
        self.assertIn('aria-label="Ouvrir le menu"', button)

    def test_menu_en_panneau_seulement_avec_javascript(self):
        classes = self.tag(r'<nav id="main-nav"[^>]*>').split('class="')[1]
        classes = classes.split('"')[0].split()

        self.assertIn("max-sm:data-drawer:fixed", classes)
        self.assertIn("max-sm:data-drawer:not-data-open:hidden", classes)
        # Sans le script (pas de data-drawer), le menu reste à sa place.
        self.assertFalse(
            [c for c in classes if c.startswith("max-sm:") and "data-drawer" not in c]
        )

    def test_contenu_dans_la_seconde_colonne(self):
        """Le menu sorti du flux, le contenu ne glisse pas dans sa colonne."""
        self.assertIn("col-start-2", self.tag(r'<main id="contenu"[^>]*>'))

    def test_repli_en_icones_masque_sur_petit_ecran(self):
        self.assertIn(
            "max-sm:hidden", self.tag(r'<button type="button" id="nav-toggle"[^>]*>')
        )
