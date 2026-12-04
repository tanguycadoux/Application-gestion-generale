"""Pastille d'un tableau, qui ouvre sa fenêtre d'édition (#522).

Le widget est celui des formules (`badges.js`, #521). La page de test crée un éditeur
avec `tableBadges` et une action qui note où elle est appelée ; l'ouverture de la vraie
fenêtre et le retour du focus se vérifient dans le navigateur. Ignoré sans Chrome.
"""

import json
import re
import unittest
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core import headless_chrome
from note_taking.models import Note
from note_taking.tests.editor_page import PAGE_SETTINGS, run_editor_page

STATIC_DIR = Path(settings.BASE_DIR) / "note_taking" / "static" / "note_taking"

DOC = """# P

| A | B |
|---|---|
| 1 | 2 |

Texte.

: Mesures {#tbl-m}

| C | D |
|---|---|
| 3 | 4 |

```text
| E | F |
|---|---|
| 5 | 6 |
```
"""

SCRIPT = """
import { tableBadges } from "%(module)s";

const calls = [];
const view = createView(%(doc)s, [tableBadges((view, pos, button) => {
  calls.push({ line: view.state.doc.lineAt(pos).number, fromBadge: button.hasAttribute("data-badge") });
})]);
await tick();
const badges = () => [...document.querySelectorAll("[data-badge]")];
const result = {
  badges: badges().map((b) => ({ line: view.state.doc.lineAt(view.posAtDOM(b)).number, label: b.getAttribute("aria-label"), type: b.type, icon: !!b.querySelector("svg") })),
};
badges()[1].click();
await tick();
result.calls = [...calls];
// Une ligne ajoutée au-dessus : la pastille suit son tableau.
view.dispatch({ changes: { from: 0, insert: "Avant\\n\\n" } });
await tick();
badges()[1].click();
await tick();
result.afterTyping = calls.at(-1);
report(result);
"""


@unittest.skipUnless(headless_chrome.is_available(), "Chrome absent")
@PAGE_SETTINGS
class TableBadgesTests(StaticLiveServerTestCase):
    result: dict

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.result = run_editor_page(
            cls.live_server_url,
            "table_badges_test",
            "note_taking/table_badges.js",
            SCRIPT.replace("%(doc)s", json.dumps(DOC)),
            '<template id="badge-icon-table"><svg></svg></template>',
        )

    @unittest.expectedFailure
    def test_une_pastille_par_tableau_sur_son_en_tete(self):
        """Légende comprise, une seule pastille ; rien dans un bloc de code."""
        self.assertEqual([b["line"] for b in self.result["badges"]], [3, 11])

    @unittest.expectedFailure
    def test_bouton_nomme_avec_son_icone(self):
        for badge in self.result["badges"]:
            self.assertEqual(badge["label"], "Éditer le tableau")
            self.assertEqual(badge["type"], "button")
            self.assertTrue(badge["icon"])

    @unittest.expectedFailure
    def test_clic_ouvre_le_bon_tableau(self):
        self.assertEqual(self.result["calls"], [{"line": 11, "fromBadge": True}])

    @unittest.expectedFailure
    def test_la_pastille_suit_son_tableau(self):
        self.assertEqual(self.result["afterTyping"], {"line": 13, "fromBadge": True})


class TableBadgesWiringTests(SimpleTestCase):
    """Le branchement dans l'éditeur, lu dans les sources."""

    def read(self, name: str) -> str:
        return (STATIC_DIR / name).read_text(encoding="utf-8")

    @unittest.expectedFailure
    def test_seul_l_editeur_de_la_note_en_a(self):
        """Pas dans la fenêtre d'édition d'un tableau : seulement dans les extensions
        propres à l'éditeur de la note, pas dans `createEditor`."""
        script = self.read("editor.js")
        own = script[script.index("const view = createEditor(") :]

        self.assertEqual(script.count("tableBadges("), 1)
        self.assertIn("tableBadges(", own)

    @unittest.expectedFailure
    def test_focus_rendu_a_la_pastille(self):
        script = self.read("table_dialog.js")

        self.assertIn("returnFocus", script)
        self.assertRegex(script, r"returnFocus\?\.isConnected")


class TableBadgesPageTests(TestCase):
    @unittest.expectedFailure
    def test_icone_de_la_pastille_dans_le_gabarit(self):
        note = Note.objects.create(date="2025-11-24", body="# P\n")

        page = self.client.get(
            reverse("note_taking:edit_note", args=[note.date])
        ).content.decode()

        self.assertTrue(re.search(r'<template id="badge-icon-table">\s*<svg', page))
