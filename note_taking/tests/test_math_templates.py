"""Modèles LaTeX de l'éditeur, avec champs à remplir (#520).

`math_templates.js` (sans import) donne les modèles, les commandes suggérées après `\\`
et le texte à insérer ; il se teste dans Chrome sans interface (`core.headless_chrome`),
ignoré sans Chrome. Le branchement dans l'éditeur (menu, suggestions, Tab) se lit
dans les sources et se vérifie dans le navigateur.
"""

import html
import json
import re
import unittest
from functools import cache
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

from core import headless_chrome

STATIC_DIR = Path(settings.BASE_DIR) / "note_taking" / "static" / "note_taking"

TEMPLATES = {
    "Fraction": r"\frac{${}}{${}}",
    "Racine": r"\sqrt{${}}",
    "Racine n-ième": r"\sqrt[${}]{${}}",
    "Exposant": r"^{${}}",
    "Indice": r"_{${}}",
    "Somme": r"\sum_{${}}^{${}}",
    "Produit": r"\prod_{${}}^{${}}",
    "Intégrale": r"\int_{${}}^{${}} ${} \,\mathrm{d}${}",
    "Dérivée": r"\frac{\mathrm{d}${}}{\mathrm{d}${}}",
    "Dérivée partielle": r"\frac{\partial ${}}{\partial ${}}",
    "Limite": r"\lim_{${} \to ${}}",
    "Vecteur": r"\vec{${}}",
    "Norme": r"\lVert ${} \rVert",
    "Parenthèses ajustées": r"\left( ${} \right)",
    "Matrice": r"\begin{pmatrix} ${} & ${} \\ ${} & ${} \end{pmatrix}",
    "Cas": r"\begin{cases} ${} & \text{si } ${} \\ ${} & \text{sinon} \end{cases}",
    "Équations alignées": r"\begin{aligned} ${} &= ${} \\ &= ${} \end{aligned}",
    "Grandeur avec unité": r"\qty{${}}{${}}",
}
# Ce que siunitx.js (#519) développe ; sans lui, KaTeX les écrit en rouge.
SIUNITX = re.compile(r"\\(qty|unit|num)\b")


def static_text(path: str) -> str | None:
    found = finders.find(path)
    return Path(found).read_text(encoding="utf-8") if found else None


@cache
def run_in_chrome() -> dict:
    module = static_text("note_taking/math_templates.js") or ""
    siunitx = static_text("note_taking/siunitx.js")
    page = f"""<!doctype html><meta charset="utf-8">
<script>{static_text("vendor/katex/katex.min.js")}</script>
<script>{siunitx or ""}</script>
<body><script type="module">
{module}
const filled = (template) => template.replaceAll("${{}}", "x");
const render = (tex, display) => {{
  const element = document.createElement("span");
  const expanded = window.Siunitx ? Siunitx.expand(tex) : tex;
  katex.render(expanded, element, {{displayMode: display, throwOnError: false, strict: "ignore"}});
  return !element.querySelector(".katex-error, [style*='color']");
}};
const result = {{
  templates: Object.fromEntries(MATH_TEMPLATES.map((t) => [t.label, t.template])),
  display: MATH_TEMPLATES.filter((t) => t.display).map((t) => t.label),
  rendered: Object.fromEntries(MATH_TEMPLATES.map((t) => [t.label, render(filled(t.template), true)])),
  commands: MATH_COMMANDS.map((c) => c.label),
  commandsRendered: Object.fromEntries(MATH_COMMANDS.map((c) => [c.label, render(filled(c.template ?? c.label), false)])),
  inFormula: mathSnippet("\\\\frac{{${{}}}}{{${{}}}}", {{}}),
  selected: mathSnippet("\\\\frac{{${{}}}}{{${{}}}}", {{selected: "a+b"}}),
  outside: mathSnippet("\\\\frac{{${{}}}}{{${{}}}}", {{inFormula: false}}),
  outsideSelected: mathSnippet("\\\\vec{{${{}}}}", {{inFormula: false, selected: "u"}}),
  outsideDisplay: mathSnippet("\\\\begin{{aligned}} ${{}} \\\\end{{aligned}}", {{inFormula: false, display: true}}),
  unreadable: [mathSnippet("\\\\vec{{${{}}}}", {{selected: "a${{b}}"}}), mathSnippet("\\\\vec{{${{}}}}", {{selected: "#{{1}}"}})],
}};
document.body.innerHTML = '<pre id="out">' + JSON.stringify(result).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</pre>";
</script>"""
    dom = headless_chrome.dump_dom(page)
    found = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    assert found, dom[-2000:]
    return {"siunitx": siunitx is not None, **json.loads(html.unescape(found[1]))}


@unittest.skipUnless(headless_chrome.is_available(), "Chrome absent")
class MathTemplatesTests(SimpleTestCase):
    @unittest.expectedFailure
    def test_liste_des_modeles(self):
        self.assertEqual(run_in_chrome()["templates"], TEMPLATES)

    @unittest.expectedFailure
    def test_equations_alignees_en_bloc(self):
        self.assertEqual(run_in_chrome()["display"], ["Équations alignées"])

    @unittest.expectedFailure
    def test_chaque_modele_rendu_par_katex(self):
        result = run_in_chrome()

        for label, ok in result["rendered"].items():
            if not result["siunitx"] and SIUNITX.search(TEMPLATES[label]):
                continue
            with self.subTest(label=label):
                self.assertTrue(ok)

    @unittest.expectedFailure
    def test_dans_une_formule_tel_quel(self):
        self.assertEqual(run_in_chrome()["inFormula"], r"\frac{${}}{${}}")

    @unittest.expectedFailure
    def test_selection_dans_le_premier_champ(self):
        """`a+b` sélectionné, Fraction : `\\frac{a+b}{¦}`, le curseur au dénominateur."""
        self.assertEqual(run_in_chrome()["selected"], r"\frac{a+b}{${}}")

    @unittest.expectedFailure
    def test_hors_formule_entoure_de_dollars(self):
        result = run_in_chrome()

        self.assertEqual(result["outside"], r"$\frac{${}}{${}}$")
        self.assertEqual(result["outsideSelected"], r"$\vec{u}$")
        self.assertEqual(
            result["outsideDisplay"],
            "$$\n" + r"\begin{aligned} ${} \end{aligned}" + "\n$$",
        )

    @unittest.expectedFailure
    def test_selection_illisible_pour_les_champs(self):
        """`${` ou `#{` ouvrent un champ de `snippet` : pas de modèle sur une telle
        sélection."""
        self.assertEqual(run_in_chrome()["unreadable"], [None, None])

    @unittest.expectedFailure
    def test_commandes_suggerees(self):
        commands = run_in_chrome()["commands"]

        for label in (
            r"\frac",
            r"\sqrt",
            r"\alpha",
            r"\Omega",
            r"\to",
            r"\times",
            r"\mathrm",
            r"\text",
            r"\sin",
            r"\qty",
        ):
            with self.subTest(label=label):
                self.assertIn(label, commands)

    @unittest.expectedFailure
    def test_chaque_commande_rendue_par_katex(self):
        result = run_in_chrome()

        for label, ok in result["commandsRendered"].items():
            if not result["siunitx"] and SIUNITX.search(label):
                continue
            with self.subTest(label=label):
                self.assertTrue(ok)


class MathTemplatesWiringTests(SimpleTestCase):
    """Le branchement dans l'éditeur, lu dans les sources."""

    def read(self, name: str) -> str:
        return (STATIC_DIR / name).read_text(encoding="utf-8")

    @unittest.expectedFailure
    def test_module_sans_import(self):
        """Testé seul dans Chrome : aucun import."""
        self.assertNotRegex(self.read("math_templates.js"), r"^\s*import\b")

    @unittest.expectedFailure
    def test_sous_menu_modeles_de_la_formule(self):
        script = self.read("block_templates.js")

        self.assertIn('label: "Modèles"', script)
        self.assertIn("MATH_TEMPLATES", script)
        self.assertRegex(
            script,
            r"import \{[^}]*\bsnippet\b[^}]*\} from \"@codemirror/autocomplete\"",
        )

    @unittest.expectedFailure
    def test_suggestions_apres_barre_oblique_dans_une_formule(self):
        script = self.read("suggestions.js")

        self.assertIn("latexSource", script)
        self.assertIn("inMath(", script)
        self.assertIn("snippetCompletion", script)

    @unittest.expectedFailure
    def test_tab_passe_au_champ_suivant_avant_les_listes(self):
        """Dans un élément de liste, Tab irait au niveau suivant : les champs d'abord."""
        script = self.read("suggestions.js")

        self.assertIn("nextSnippetField", script)
        self.assertIn("prevSnippetField", script)
