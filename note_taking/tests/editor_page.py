"""Aide des tests : un module de l'éditeur chargé dans Chrome sans interface (#521, #522).

Des modules ES ne se chargent pas depuis `file://` : la page est écrite dans un dossier
ajouté aux fichiers statiques (`PAGE_SETTINGS`), servie par `StaticLiveServerTestCase`
avec l'import map de l'éditeur, puis lue par `headless_chrome.dump_url`. Le script de la
page agit sur un éditeur et écrit ce qu'il constate par `report(result)`.
"""

import html
import json
import re
import tempfile
from pathlib import Path

from django.conf import settings
from django.template import Context, Template
from django.templatetags.static import static
from django.test import override_settings

from core import headless_chrome

PAGE_DIR = Path(tempfile.mkdtemp())
PAGE_SETTINGS = override_settings(
    STATICFILES_DIRS=[*settings.STATICFILES_DIRS, PAGE_DIR]
)
# Les scripts classiques de la page des notes : rendu des formules (#99, #519).
CLASSIC = ("vendor/katex/katex.min.js", "note_taking/siunitx.js", "note_taking/math.js")

# Le début de chaque script : la langue Markdown de l'éditeur (`editor.js`), une attente,
# et `report`, qui écrit le résultat dans la page.
PRELUDE = """
import { EditorState } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { Language, defineLanguageFacet, ensureSyntaxTree } from "@codemirror/language";
import { Strikethrough, Table, TaskList, parser } from "@lezer/markdown";
const tick = (ms = 100) => new Promise((resolve) => setTimeout(resolve, ms));
const markdown = new Language(defineLanguageFacet(), parser.configure([TaskList, Strikethrough, Table]), [], "markdown");
function createView(doc, extensions) {
  const view = new EditorView({
    state: EditorState.create({ doc, extensions: [markdown.extension, ...extensions] }),
    parent: document.getElementById("editor"),
  });
  ensureSyntaxTree(view.state, view.state.doc.length, 5000);
  view.dispatch({});
  return view;
}
// Le marqueur assemblé ici : écrit en clair, il serait aussi dans le texte du script.
function report(result) {
  document.body.insertAdjacentHTML("beforeend", "<pre id=" + '"out">' + JSON.stringify(result).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</pre>");
}
"""


def run_editor_page(
    live_server_url: str, name: str, module: str, script: str, extra: str = ""
) -> dict:
    """Le résultat du `script` de la page `name`, qui importe `module` : dans le script,
    `%(module)s` est son adresse. `extra` : du HTML ajouté (des <template>)."""
    importmap = Template(
        "{% load vendor %}{% codemirror_importmap '" + module + "' %}"
    ).render(Context())
    classic = "".join(f'<script src="{static(path)}"></script>' for path in CLASSIC)
    body = PRELUDE + script.replace("%(module)s", static(module))
    (PAGE_DIR / f"{name}.html").write_text(
        f'<!doctype html><meta charset="utf-8">{importmap}{classic}{extra}'
        f'<body><div id="editor"></div><script type="module">{body}</script>',
        encoding="utf-8",
    )
    dom = headless_chrome.dump_url(f"{live_server_url}/static/{name}.html")
    found = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    return json.loads(html.unescape(found[1])) if found else {}
