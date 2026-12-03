"""Rendu d'une formule dans l'éditeur, au survol de sa pastille ou d'elle-même (#521).

Les modules de l'éditeur sont chargés dans Chrome sans interface, depuis le serveur de
test (des modules ES ne se chargent pas depuis `file://`) : la page crée un éditeur
avec `formulaPreview`, agit, et écrit ce qu'elle constate. Ignoré sans Chrome.
"""

import html
import json
import re
import tempfile
import unittest
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.template import Context, Template
from django.templatetags.static import static
from django.test import TestCase, override_settings
from django.urls import reverse

from core import headless_chrome
from note_taking.models import Note

DOC = r"""Texte $a+b$ fin.

$$
E = mc^2
$$

$$
\frac{1}{
$$

```text
$$
x
$$
```

Masse $$\qty{9.81}{m}$$ ici.
"""

SCRIPT = """
import { EditorState } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { Language, defineLanguageFacet, ensureSyntaxTree } from "@codemirror/language";
import { Strikethrough, Table, TaskList, parser } from "@lezer/markdown";
import { findFormulas, formulaPreview } from "%(module)s";

const tick = (ms = 100) => new Promise((resolve) => setTimeout(resolve, ms));
const markdown = new Language(defineLanguageFacet(), parser.configure([TaskList, Strikethrough, Table]), [], "markdown");
const view = new EditorView({
  state: EditorState.create({ doc: %(doc)s, extensions: [markdown.extension, formulaPreview()] }),
  parent: document.getElementById("editor"),
});
ensureSyntaxTree(view.state, view.state.doc.length, 5000);
view.dispatch({});
await tick();
const tooltip = () => document.getElementById("editor-badge-tooltip");
const tex = () => tooltip()?.querySelector("annotation")?.textContent ?? null;
const badges = () => [...document.querySelectorAll("[data-badge]")];
const result = {
  formulas: findFormulas(view.state).map((f) => [f.tex, f.display]),
  badges: badges().map((b) => ({ line: view.state.doc.lineAt(view.posAtDOM(b)).number, error: b.hasAttribute("data-error"), label: b.getAttribute("aria-label"), describedby: b.getAttribute("aria-describedby") })),
};
badges()[0].dispatchEvent(new FocusEvent("focus"));
await tick();
result.opened = { tex: tex(), display: !!tooltip()?.querySelector(".katex-display"), role: tooltip()?.getAttribute("role") };
const at = view.state.doc.toString().indexOf("mc^2");
view.dispatch({ changes: { from: at + 3, to: at + 4, insert: "3" } });
await tick();
result.typed = tex();
badges()[0].dispatchEvent(new FocusEvent("blur"));
await tick();
result.closed = tooltip() === null;
badges()[1].dispatchEvent(new FocusEvent("focus"));
await tick();
result.invalid = { message: tooltip()?.querySelector("p")?.textContent ?? null };
badges()[1].dispatchEvent(new FocusEvent("blur"));
badges()[2].dispatchEvent(new FocusEvent("focus"));
await tick();
result.siunitx = tex();
badges()[2].dispatchEvent(new FocusEvent("blur"));
await tick();
// Survol d'une formule dans la ligne.
const inline = view.state.doc.toString().indexOf("a+b");
const coords = view.coordsAtPos(inline + 1);
view.contentDOM.dispatchEvent(new MouseEvent("mousemove", { clientX: coords.left + 1, clientY: (coords.top + coords.bottom) / 2, bubbles: true }));
await tick(800);
const hover = document.querySelector(".cm-tooltip-hover");
result.hover = hover ? hover.querySelector("annotation")?.textContent ?? "" : null;
document.body.insertAdjacentHTML("beforeend", '<pre id="out">' + JSON.stringify(result).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</pre>");
"""

PAGE_DIR = Path(tempfile.mkdtemp())


@unittest.skipUnless(headless_chrome.is_available(), "Chrome absent")
@override_settings(STATICFILES_DIRS=[*settings.STATICFILES_DIRS, PAGE_DIR])
class FormulaPreviewTests(StaticLiveServerTestCase):
    result: dict

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        module = "note_taking/formula_preview.js"
        importmap = Template(
            "{% load vendor %}{% codemirror_importmap '" + module + "' %}"
        ).render(Context())
        classic = "".join(
            f'<script src="{static(name)}"></script>'
            for name in (
                "vendor/katex/katex.min.js",
                "note_taking/siunitx.js",
                "note_taking/math.js",
            )
        )
        script = SCRIPT % {"module": static(module), "doc": json.dumps(DOC)}
        (PAGE_DIR / "formula_preview_test.html").write_text(
            '<!doctype html><meta charset="utf-8">'
            f"{importmap}{classic}"
            '<template id="badge-icon-formula"><svg></svg></template>'
            f'<body><div id="editor"></div><script type="module">{script}</script>',
            encoding="utf-8",
        )
        dom = headless_chrome.dump_url(
            f"{cls.live_server_url}/static/formula_preview_test.html"
        )
        # Le dernier : le texte du script, dans la page, en contient un aussi.
        found = re.findall(r'<pre id="out">(.*?)</pre>', dom, re.S)
        cls.result = json.loads(html.unescape(found[-1])) if found else {}

    @unittest.expectedFailure
    def test_formules_reperees_hors_code(self):
        self.assertEqual(
            self.result["formulas"],
            [
                ["a+b", False],
                ["\nE = mc^2\n", True],
                ["\n\\frac{1}{\n", True],
                [r"\qty{9.81}{m}", True],
            ],
        )

    @unittest.expectedFailure
    def test_une_pastille_par_formule_en_bloc_rouge_si_invalide(self):
        self.assertEqual(
            [(b["line"], b["error"]) for b in self.result["badges"]],
            [(3, False), (7, True), (17, False)],
        )
        self.assertEqual(
            self.result["badges"][1]["label"], "Rendu de la formule (invalide)"
        )

    @unittest.expectedFailure
    def test_info_bulle_au_focus_en_mode_bloc(self):
        """Rendue en MathML aussi (sortie de KaTeX), pour les lecteurs d'écran."""
        self.assertEqual(
            self.result["opened"],
            {"tex": "\nE = mc^2\n", "display": True, "role": "tooltip"},
        )
        self.assertEqual(
            self.result["badges"][0]["describedby"], "editor-badge-tooltip"
        )

    @unittest.expectedFailure
    def test_info_bulle_suit_la_frappe(self):
        self.assertEqual(self.result["typed"], "\nE = mc^3\n")

    @unittest.expectedFailure
    def test_fermee_a_la_perte_du_focus(self):
        self.assertTrue(self.result["closed"])

    @unittest.expectedFailure
    def test_formule_invalide_avec_le_message_de_katex(self):
        self.assertIn("KaTeX parse error", self.result["invalid"]["message"] or "")

    @unittest.expectedFailure
    def test_unites_de_siunitx_rendues(self):
        self.assertEqual(self.result["siunitx"], r"{9{,}81\,\mathrm{m}}")

    @unittest.expectedFailure
    def test_formule_dans_la_ligne_au_survol(self):
        self.assertEqual(self.result["hover"], "a+b")


class FormulaPreviewPageTests(TestCase):
    @unittest.expectedFailure
    def test_icone_de_la_pastille_dans_le_gabarit(self):
        note = Note.objects.create(date="2025-11-24", body="# P\n")

        page = self.client.get(
            reverse("note_taking:edit_note", args=[note.date])
        ).content.decode()

        self.assertIn('<template id="badge-icon-formula">', page)
