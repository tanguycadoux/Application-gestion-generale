"""Grandeurs et unités à la manière de siunitx dans les formules (#519).

`siunitx.js` développe `\\qty`, `\\unit` et `\\num` en LaTeX que KaTeX connaît, avant
le rendu (`math.js`). Le développement se teste dans Chrome sans interface
(`core.headless_chrome`), ignoré sans Chrome, comme le validateur HTML.
"""

import html
import json
import re
import unittest
from functools import cache
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core import headless_chrome
from note_taking.models import Note

EXPANSIONS = {
    # Nombres : virgule décimale, espace fine des milliers dès 5 chiffres,
    # puissance de dix ; point ou virgule en entrée.
    r"\num{9.81}": r"{9{,}81}",
    r"\num{9,81}": r"{9{,}81}",
    r"\num{1234}": r"{1234}",
    r"\num{12500}": r"{12\,500}",
    r"\num{1 234 567}": r"{1\,234\,567}",
    r"\num{0.123456}": r"{0{,}123\,456}",
    r"\num{.5}": r"{0{,}5}",
    r"\num{1.2e-3}": r"{1{,}2\times 10^{-3}}",
    r"\num{-3.5E+04}": r"{-3{,}5\times 10^{4}}",
    r"\num{e3}": r"{10^{3}}",
    # Unités littérales, en romain.
    r"\unit{Nm}": r"{\mathrm{Nm}}",
    r"\unit{kg.m/s^2}": r"{\mathrm{kg\,m/s^2}}",
    r"\unit{g_{polymer}~mol^{-1}}": r"{\mathrm{g_{polymer}\,mol^{-1}}}",
    r"\unit{kg m}": r"{\mathrm{kg\,m}}",
    r"\unit{m^{0.5}}": r"{\mathrm{m^{0.5}}}",
    r"\unit{°C}": r"{\mathrm{°C}}",
    r"\unit{\micro m}": r"{\mathrm{\text{µ}m}}",
    r"\unit{µs}": r"{\mathrm{\text{µ}s}}",
    r"\unit{k\ohm}": r"{\mathrm{k\Omega}}",
    # Grandeurs : nombre, espace fine, unité.
    r"\qty{9.81}{m/s^2}": r"{9{,}81\,\mathrm{m/s^2}}",
    r"\qty{1.2e-3}{kg}": r"{1{,}2\times 10^{-3}\,\mathrm{kg}}",
    r"F = \qty{10}{N}": r"F = {10\,\mathrm{N}}",
    r"\qty[round-precision=2]{1}{m}": r"{1\,\mathrm{m}}",
    r"\frac{\qty{1}{m}}{2}": r"\frac{{1\,\mathrm{m}}}{2}",
    r"\qty {2} {s}": r"{2\,\mathrm{s}}",
}
# Laissés tels quels : KaTeX les affiche en rouge, comme toute commande inconnue.
UNCHANGED = (
    r"\SI{1}{m}",
    r"\si{m}",
    r"\qty{1}",
    r"\num{abc}",
    r"\num{}",
    r"\qtyx{1}{m}",
    r"a \\qty{1}{m}",
)
RED = (r"\SI{1}{m}", r"\qty{1}", r"\num{abc}")


def static_text(path: str) -> str:
    found = finders.find(path)
    assert found, path
    return Path(found).read_text(encoding="utf-8")


@cache
def run_in_chrome() -> dict:
    """Développe et rend chaque formule dans Chrome ; le résultat en JSON."""
    inputs = list(EXPANSIONS) + list(UNCHANGED)
    page = f"""<!doctype html><meta charset="utf-8">
<script>{static_text("vendor/katex/katex.min.js")}</script>
<script>{static_text("note_taking/siunitx.js")}</script>
<script>{static_text("note_taking/math.js")}</script>
<body><script>
const warnings = [];
const warn = console.warn;
console.warn = (...args) => {{ warnings.push(args.join(" ")); }};
const result = {{expanded: {{}}, red: {{}}, errors: {{}}, warnings}};
for (const tex of {json.dumps(inputs)}) {{
  result.expanded[tex] = Siunitx.expand(tex);
  const element = document.createElement("span");
  NoteMath.render(tex, element, false);
  result.red[tex] = !!element.querySelector('[style*="color"]');
  result.errors[tex] = !!element.querySelector(".katex-error");
}}
console.warn = warn;
document.body.innerHTML = '<pre id="out">' + JSON.stringify(result).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</pre>";
</script>"""
    dom = headless_chrome.dump_dom(page)
    found = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    assert found, dom[-2000:]
    return json.loads(html.unescape(found[1]))


@unittest.skipUnless(headless_chrome.is_available(), "Chrome absent")
class SiunitxExpansionTests(SimpleTestCase):
    @unittest.expectedFailure
    def test_developpements(self):
        expanded = run_in_chrome()["expanded"]

        for tex, expected in EXPANSIONS.items():
            with self.subTest(tex=tex):
                self.assertEqual(expanded[tex], expected)

    @unittest.expectedFailure
    def test_commandes_inconnues_ou_mal_formees_laissees(self):
        expanded = run_in_chrome()["expanded"]

        for tex in UNCHANGED:
            with self.subTest(tex=tex):
                self.assertEqual(expanded[tex], tex)

    @unittest.expectedFailure
    def test_rendu_sans_rouge_ni_erreur(self):
        result = run_in_chrome()

        for tex in EXPANSIONS:
            with self.subTest(tex=tex):
                self.assertFalse(result["red"][tex])
                self.assertFalse(result["errors"][tex])

    @unittest.expectedFailure
    def test_mal_formee_en_rouge(self):
        """Sans bloquer les autres formules : chacune est rendue à part."""
        red = run_in_chrome()["red"]

        for tex in RED:
            with self.subTest(tex=tex):
                self.assertTrue(red[tex])

    @unittest.expectedFailure
    def test_micro_sans_avertissement(self):
        """µ droit : KaTeX n'en a pas dans ses polices, la police du système le donne."""
        self.assertEqual(run_in_chrome()["warnings"], [])


class SiunitxPagesTests(TestCase):
    @unittest.expectedFailure
    def test_charge_avant_le_rendu_des_formules(self):
        note = Note.objects.create(date="2025-11-24", body="# P\n$\\qty{1}{m}$")

        page = self.client.get(
            reverse("note_taking:note_detail", args=[note.date])
        ).content.decode()

        self.assertIn("note_taking/siunitx.js", page)
        self.assertLess(
            page.index("note_taking/siunitx.js"), page.index("note_taking/math.js")
        )

    @unittest.expectedFailure
    def test_ecart_a_quarto_documente(self):
        """La note est exportée telle quelle : un rendu Quarto doit charger siunitx."""
        ecarts = (Path(settings.BASE_DIR) / "docs" / "ecarts-pandoc.md").read_text()

        self.assertIn("siunitx", ecarts)
