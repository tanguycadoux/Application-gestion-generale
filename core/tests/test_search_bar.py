"""Barre de recherche en tête du menu, Ctrl+K (#202, #355, #543)."""

import re
from pathlib import Path

from django.templatetags.static import static
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.app_registry import nav_sections, search_page


class SearchBarTests(TestCase):
    url = reverse("note_taking:notes_search")

    def page(self, url="/") -> str:
        return self.client.get(url).content.decode()

    def nav(self, url="/") -> str:
        match = re.search(r"<nav .*?</nav>", self.page(url), re.S)
        assert match is not None
        return match.group()

    def test_page_de_recherche_declaree_par_une_app(self):
        page = search_page()

        self.assertIsNotNone(page)
        self.assertEqual(page.url_name, "note_taking:notes_search")

    def test_formulaire_get_vers_la_page_de_recherche(self):
        header = self.nav()

        form = re.search(r"<search.*?<form ([^>]*)>", header, re.S).group(1)
        self.assertIn('method="get"', form)
        self.assertIn(f'action="{self.url}"', form)

    def test_champ_nomme_q_avec_son_libelle(self):
        header = self.nav()

        field = re.search(r'<input type="search"[^>]*>', header).group()
        self.assertIn('name="q"', field)
        self.assertIn('aria-keyshortcuts="Control+K Meta+K"', field)
        self.assertRegex(header, r'<label for="nav-search" class="sr-only">')

    def test_indice_du_raccourci_en_police_mono(self):
        hint = re.search(
            r"<kbd [^>]*data-search-shortcut[^>]*>Ctrl K</kbd>", self.nav()
        )

        self.assertIsNotNone(hint)
        self.assertIn("font-mono", hint.group())
        self.assertNotIn("font-sans", hint.group())

    def test_la_barre_est_en_tete_du_menu(self):
        html = self.page()

        self.assertIn("<search", self.nav())
        main = html[html.index("<main") :]
        self.assertNotIn("<search", main)
        self.assertLess(
            self.nav().index("<search"), self.nav().index('id="nav-section-1"')
        )

    def test_barre_en_pleine_largeur_du_menu(self):
        field = re.search(r'<input type="search"[^>]*>', self.nav()).group()

        for name in ("h-9", "w-full", "rounded-lg", "bg-white"):
            self.assertIn(name, field.split('class="')[1].split('"')[0].split())

    def test_menu_replie_une_loupe_vers_la_page_de_recherche(self):
        """#542 : la barre est masquée, une loupe mène à la page de recherche."""
        nav = self.nav()

        search = re.search(r"<search[^>]*>", nav).group()
        self.assertIn("group-data-collapsed/nav:hidden", search)
        link = re.search(rf'<a href="{self.url}"[^>]*>', nav[nav.index("</search>") :])
        assert link is not None
        self.assertIn("group-data-collapsed/nav:flex", link.group())
        self.assertIn("hidden", link.group().split('class="')[1].split('"')[0].split())

    def test_la_barre_reste_sur_la_page_de_recherche_avec_la_requete(self):
        """#542 : sur la page de recherche, le champ du menu montre la requête."""
        nav = self.nav(self.url + "?q=banc")

        field = re.search(r'<input type="search"[^>]*>', nav).group()
        self.assertIn('value="banc"', field)
        self.assertIn("data-search-input", field)

    def test_requete_absente_ailleurs(self):
        field = re.search(r'<input type="search"[^>]*>', self.nav("/?q=banc")).group()

        self.assertNotIn("value=", field)

    def test_champ_de_la_page_de_recherche_marque_pour_ctrl_k(self):
        html = self.page(self.url)

        main = html[html.index("<main") :]
        self.assertRegex(main, r'<input type="search"[^>]*data-search-page')

    def test_la_page_de_recherche_est_dans_le_menu(self):
        """Pour aller vite filtrer par chemins : la barre de l'en-tête ne suffit pas (#360)."""
        notes = next(s for s in nav_sections() if s.label == "Notes")

        self.assertIn(
            ("note_taking:notes_search", "Recherche de notes"),
            [(item.url_name, item.label) for item in notes.items],
        )

    def test_script_du_raccourci_charge(self):
        self.assertIn(
            f'<script src="{static("core/search.js")}" defer></script>', self.page()
        )

    def test_la_barre_marche_sans_javascript(self):
        """Le champ est un vrai formulaire GET : rien ne dépend du script."""
        header = self.nav()

        self.assertNotRegex(header, r"<search[^>]*\shidden[\s>]")
        self.assertNotRegex(header, r"<form [^>]*data-hx-")


class SearchScriptTests(SimpleTestCase):
    script = (Path(__file__).parents[1] / "static/core/search.js").read_text(
        encoding="utf-8"
    )

    def test_ctrl_k_cherche_le_champ_de_la_page_puis_celui_du_menu(self):
        self.assertIn("[data-search-page]", self.script)
        self.assertIn("[data-search-input]", self.script)
        self.assertLess(
            self.script.index('visible("[data-search-page]")'),
            self.script.index(
                "menuInput()", self.script.index('visible("[data-search-page]")')
            ),
        )

    def test_ctrl_k_deplie_ou_ouvre_le_menu(self):
        """#542 : menu replié, il le déplie ; petit écran, il l'ouvre."""
        self.assertIn('getElementById("nav-toggle")', self.script)
        self.assertIn('getElementById("nav-open")', self.script)
        self.assertIn("[data-search-open]", self.script)

    def test_plus_de_lien_de_repli(self):
        self.assertNotIn("data-search-link", self.script)
        self.assertNotIn("window.location", self.script)
