"""En-tête unique (#543, #544) : l'application en tête du menu, une barre par page.

Plus d'en-tête général sur toute la largeur (#355) : le nom de l'application, la
recherche et la saisie rapide sont en tête du menu, qui prend toute la hauteur ; la
seule barre horizontale est celle de la page, en haut de la colonne du contenu.
"""

import re

from django.test import TestCase
from django.urls import reverse

PAGES = ("core:index", "core:projects", "note_taking:index", "todolist:index")


def tag(html: str, pattern: str) -> str:
    match = re.search(pattern, html, re.S)
    assert match is not None, pattern
    return match.group()


def classes(element: str) -> list[str]:
    return element.split('class="')[1].split('"')[0].split()


def nav(html: str) -> str:
    return tag(html, r"<nav id=\"main-nav\".*?</nav>")


def page_bar(html: str) -> str:
    main = html[html.index("<main") :]
    return tag(main, r"<header [^>]*data-page-bar.*?</header>")


class NoGlobalHeaderTests(TestCase):
    def page(self, name="core:index") -> str:
        return self.client.get(reverse(name)).content.decode()

    def test_plus_d_en_tete_avant_le_menu(self):
        for name in PAGES:
            with self.subTest(page=name):
                html = self.page(name)
                body = html[html.index("<body") :]
                self.assertNotIn("<header", body[: body.index("<main")])
                self.assertLess(body.index("<nav"), body.index("<main"))

    def test_une_seule_rangee_le_menu_sur_toute_la_hauteur(self):
        body = tag(self.page(), r"<body [^>]*>")

        self.assertIn("grid-rows-1", classes(body))
        self.assertIn("h-screen", classes(body))
        self.assertNotIn("col-span-2", self.page())

    def test_lien_d_evitement_reste_le_premier_element(self):
        html = self.page()

        body = html[html.index("<body") :]
        self.assertLess(body.index('href="#contenu"'), body.index("<nav"))

    def test_un_seul_menu_et_un_seul_contenu(self):
        html = self.page()

        self.assertEqual(html.count('aria-label="Menu principal"'), 1)
        self.assertEqual(html.count("<main "), 1)


class MenuApplicationBlockTests(TestCase):
    """En tête du menu : nom et repli, recherche, saisie rapide (#543)."""

    def nav(self, name="core:index") -> str:
        return nav(self.client.get(reverse(name)).content.decode())

    def test_ordre_nom_repli_recherche_saisie_rapide_puis_sections(self):
        menu = self.nav()

        order = [
            menu.index('href="/"'),
            menu.index('id="nav-toggle"'),
            menu.index("<search"),
            menu.index("data-quick-capture"),
            menu.index('id="nav-section-1"'),
        ]
        self.assertEqual(order, sorted(order))

    def test_nom_de_l_application_lien_vers_l_accueil(self):
        link = tag(self.nav("note_taking:index"), r'<a [^>]*href="/"[^>]*>.*?</a>')

        self.assertIn("Gestion générale", link)
        self.assertNotIn("<svg", link)
        self.assertIn("text-[17px]", classes(link))
        self.assertIn("whitespace-nowrap", classes(link))
        # Menu replié, il laisse la place au bouton de dépliage (#542).
        self.assertIn("group-data-collapsed/nav:hidden", classes(link))

    def test_nom_se_comporte_comme_un_logo_sans_fond_ni_etat_actif(self):
        """Identique sur l'accueil et ailleurs : pas de fond, pas de `aria-current`."""
        links = set()
        for name in ("core:index", "note_taking:index"):
            link = tag(self.nav(name), r'<a [^>]*href="/"[^>]*>')
            self.assertNotIn("aria-current", link)
            self.assertNotRegex(link, r"bg-")
            self.assertNotIn("hover:", link)
            links.add(link)
        self.assertEqual(len(links), 1)

    def test_bouton_de_repli_en_haut_plus_en_bas(self):
        button = tag(
            self.nav(), r'<button type="button" id="nav-toggle"[^>]*>.*?</button>'
        )

        self.assertNotIn("mt-auto", classes(button))
        self.assertNotIn("Replier</span>", button)
        self.assertIn('aria-label="Replier le menu"', button)

    def test_saisie_rapide_comme_une_entree_du_menu(self):
        link = tag(self.nav(), r"<a [^>]*data-quick-capture[^>]*>.*?</a>")

        self.assertIn("rounded-2xl", classes(link))
        self.assertIn("hover:bg-white", classes(link))
        label = tag(link, r"<span [^>]*>Saisie rapide</span>")
        self.assertIn("group-data-collapsed/nav:hidden", classes(label))

    def test_le_dialogue_de_saisie_rapide_hors_du_menu(self):
        """Le menu fermé d'un petit écran est masqué : un dialogue dedans ne
        s'ouvrirait pas."""
        html = self.client.get("/").content.decode()

        self.assertNotIn("<dialog", self.nav())
        self.assertNotIn("<dialog", html[html.index("<main") :])
        self.assertEqual(html.count('<dialog id="quick-capture"'), 1)


class PageBarTests(TestCase):
    """La barre de page (#544) : titre et contexte à gauche, actions à droite."""

    def html(self, url="/") -> str:
        return self.client.get(url).content.decode()

    def test_barre_collante_en_haut_du_contenu(self):
        html = self.html()

        main = html[html.index("<main") :]
        bar = tag(main, r"<header [^>]*data-page-bar[^>]*>")
        self.assertLess(main.index("data-page-bar"), main.index('class="flex-1 p-4'))
        for name in ("sticky", "top-0", "z-10", "min-h-15", "bg-white", "border-b"):
            self.assertIn(name, classes(bar))

    def test_le_contenu_a_la_marge_pas_la_barre(self):
        main = tag(self.html(), r'<main id="contenu"[^>]*>')

        self.assertNotIn("p-4", classes(main))
        self.assertIn("overflow-auto", classes(main))

    def test_titre_de_page_tronque_sur_une_ligne(self):
        h1 = tag(page_bar(self.html()), r"<h1 [^>]*>.*?</h1>")

        self.assertIn("Application de gestion générale", h1)
        for name in ("truncate", "text-[22px]", "font-semibold", "min-w-0"):
            self.assertIn(name, classes(h1))

    def test_actions_a_droite_et_retour_a_la_ligne(self):
        bar = page_bar(self.html())

        self.assertIn("flex-wrap", classes(tag(bar, r"<header [^>]*>")))
        self.assertLess(bar.index("</h1>"), bar.index("Bilan de la semaine"))

    def test_un_seul_titre_dans_la_barre_sur_toutes_les_pages(self):
        for name in (*PAGES, "note_taking:notes_search", "todolist:task_list"):
            with self.subTest(page=name):
                html = self.html(reverse(name))
                self.assertEqual(html.count("<h1"), 1)
                self.assertIn("<h1", page_bar(html))
                self.assertRegex(page_bar(html), r"<h1 [^>]*>\s*\S")

    def test_la_barre_ne_se_selectionne_pas_le_titre_si(self):
        """#497 : boutons et menu ne se sélectionnent pas ; le titre se copie."""
        bar = page_bar(self.html())

        actions = tag(bar, r"<div [^>]*>\s*<a [^>]*>[^<]*<svg")
        self.assertIn("select-none", classes(actions))
        self.assertNotIn("select-none", classes(tag(bar, r"<h1 [^>]*>")))

    def test_loupe_sur_petit_ecran_seulement(self):
        """#542 : sans menu visible, la recherche reste à un clic."""
        link = tag(page_bar(self.html()), r"<a [^>]*data-search-open[^>]*>")

        self.assertIn(f'href="{reverse("note_taking:notes_search")}"', link)
        self.assertIn("sm:hidden", classes(link))
        self.assertIn('aria-label="Rechercher dans les notes"', link)
