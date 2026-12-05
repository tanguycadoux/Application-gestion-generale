// Éditeur des notes (#89) : CodeMirror 6 à la place du <textarea> du formulaire.
// Les modules sont ceux de static/vendor/codemirror/, résolus par l'import map de la
// page (aucun CDN). Le <textarea> reste dans la page, caché : c'est lui que le
// formulaire envoie, et il reste l'éditeur si ce script ne se charge pas.
import { EditorSelection, EditorState } from "@codemirror/state";
import { EditorView, drawSelection, dropCursor, keymap } from "@codemirror/view";
import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import {
    HighlightStyle,
    Language,
    defineLanguageFacet,
    syntaxHighlighting,
} from "@codemirror/language";
import { search, searchKeymap } from "@codemirror/search";
import { tags } from "@lezer/highlight";
import { Strikethrough, Table, TaskList, parser } from "@lezer/markdown";
import { imageFiles, uploadCapture } from "./capture.js";
import { editorMenu } from "./editor_menu.js";
import { closeBracketPairs, formattingKeymap } from "./formatting.js";
import { hangingIndent } from "./hanging.js";
import { listKeymap, pandocListMarks } from "./lists.js";
import { formulaPreview } from "./formula_preview.js";
import { followMerges } from "./merge.js";
import { createOutline } from "./outline.js";
import { suggestions } from "./suggestions.js";
import { tableBadges } from "./table_badges.js";
import { openTableDialog } from "./table_dialog.js";

// Sans @codemirror/lang-markdown, qui fait charger l'analyseur HTML : seul l'analyseur
// Markdown est embarqué. Les cases `- [ ]`, le barré `~~x~~` et les tableaux à barres
// (#401) sont ceux de Pandoc.
const markdown = new Language(
    defineLanguageFacet(),
    parser.configure([TaskList, Strikethrough, Table]),
    [],
    "markdown",
);

// Couleurs du thème Tailwind (variables de la feuille compilée).
const highlighting = HighlightStyle.define([
    { tag: tags.heading, fontWeight: "bold", color: "var(--color-blue-900)" },
    { tag: tags.strong, fontWeight: "bold" },
    { tag: tags.emphasis, fontStyle: "italic" },
    { tag: tags.strikethrough, textDecoration: "line-through" },
    { tag: tags.link, color: "var(--color-blue-700)" },
    { tag: tags.url, color: "var(--color-blue-700)" },
    { tag: tags.monospace, color: "var(--color-slate-700)" },
    { tag: tags.quote, color: "var(--color-slate-600)", fontStyle: "italic" },
    { tag: tags.comment, color: "var(--color-slate-500)" },
    { tag: tags.labelName, color: "var(--color-slate-600)" },
    // Marqueurs : #, -, *, >, crochets et backticks.
    { tag: tags.processingInstruction, color: "var(--color-amber-700)" },
    { tag: tags.contentSeparator, color: "var(--color-amber-700)" },
]);

const theme = EditorView.theme({
    // Remplit son conteneur et défile en interne ; la mise au point est dessinée par
    // le conteneur (focus-within), CodeMirror réécrivant lui-même la classe de son
    // élément racine.
    "&": { flex: "1 1 0", minHeight: "0" },
    "&.cm-focused": { outline: "none" },
    ".cm-scroller": { fontFamily: "var(--font-mono)", lineHeight: "1.5" },
    ".cm-content": { padding: "0.25rem 0.5rem" },
    // Où une image déposée s'insérera : un trait bleu bien visible.
    ".cm-dropCursor": { borderLeft: "2px solid var(--color-blue-700)" },
    // Même couleur que les marqueurs connus de l'analyseur (`processingInstruction`), même là
    // où il voit du code (#417).
    ".cm-pandoc-list-mark, .cm-pandoc-list-mark span": { color: "var(--color-amber-700)" },
    ".cm-pandoc-text, .cm-pandoc-text span": { color: "inherit" },
    // Le marqueur d'un élément reste avec le début de son texte (#418, hanging.js).
    ".cm-hanging-prefix": { whiteSpace: "pre" },
});

// Textes du panneau de recherche (Ctrl+F), en anglais par défaut.
const phrases = {
    Find: "Rechercher",
    Replace: "Remplacer",
    next: "suivant",
    previous: "précédent",
    all: "toutes",
    "match case": "respecter la casse",
    "by word": "mot entier",
    regexp: "expression régulière",
    replace: "remplacer",
    "replace all": "tout remplacer",
    close: "fermer",
    "Go to line": "Aller à la ligne",
    go: "aller",
    "current match": "occurrence actuelle",
    "on line": "à la ligne",
    "replaced $ matches": "$ occurrences remplacées",
    "replaced match on line $": "occurrence remplacée à la ligne $",
    "Control character": "Caractère de contrôle",
};

// Images collées ou déposées (#196) : importées, puis `![](images/nom)` à la position du
// curseur (la légende se complète ensuite). Le texte collé n'est pas concerné.
async function insertCaptures(view, files, form) {
    const url = form.dataset.captureUrl;
    const csrf = form.elements.csrfmiddlewaretoken?.value ?? "";
    let separator = "";
    for (const file of files) {
        try {
            const image = await uploadCapture(url, file, csrf);
            const text = `${separator}![](${image.reference})`;
            const { from, to } = view.state.selection.main;
            view.dispatch({
                changes: { from, to, insert: text },
                // Après l'image : une autre capture, ou la suite du texte, vient à la suite.
                selection: EditorSelection.cursor(from + text.length),
                scrollIntoView: true,
                userEvent: "input.paste",
            });
            separator = "\n\n";
            window.Toast?.show(`L'image « ${image.name} » est importée.`, "success");
        } catch (error) {
            window.Toast?.show(error.message, "error");
        }
    }
    view.focus();
}

function mountEditor(textarea) {
    const label = document.querySelector(`label[for="${textarea.id}"]`);
    const invalid = textarea.getAttribute("aria-invalid") === "true";
    const attributes = {
        "aria-label": label ? label.textContent.trim() : "Contenu de la note",
        spellcheck: "true",
        autocapitalize: "sentences",
    };
    if (invalid) attributes["aria-invalid"] = "true";
    // Raccourcis de l'éditeur (suggestions, recherche) : affichés, et lus avec le champ.
    const help = document.getElementById("editor-help");
    if (help) {
        help.hidden = false;
        attributes["aria-describedby"] = help.id;
    }

    // Adresses des listes de suggestions (#90), sur le formulaire.
    const { projectsUrl, sectionsUrl, imagesUrl, notesUrl } = textarea.form.dataset;
    const suggest = projectsUrl && sectionsUrl && imagesUrl
        ? suggestions({
            projects: projectsUrl,
            sections: sectionsUrl,
            images: imagesUrl,
            notes: notesUrl,
        })
        : [];
    let outline;
    // L'éditeur de la note et celui de la fenêtre d'un tableau (#436) : `own`, les extensions
    // qu'ils ne partagent pas.
    const createEditor = (doc, own, editTable = null) => new EditorView({
        state: EditorState.create({
            doc,
            extensions: [
                history(),
                drawSelection(),
                // Trait vertical à l'endroit où une image (ou du texte) déposée s'insérera.
                dropCursor(),
                markdown.extension,
                suggest,
                // Parenthèses et guillemets fermés tout seuls (#434).
                closeBracketPairs,
                syntaxHighlighting(highlighting),
                ...own,
                // Clic droit : copier, coller, insérer, formater les tableaux (#400, #437).
                editorMenu({
                    images: Boolean(imagesUrl),
                    importImages: textarea.form.dataset.captureUrl
                        ? (editorView, files) => insertCaptures(editorView, files, textarea.form)
                        : null,
                    editTable,
                }),
                search({ top: true }),
                // Gras, italique, souligné (#434) : avant Ctrl+I et Ctrl+U de CodeMirror.
                keymap.of([
                    ...formattingKeymap,
                    ...defaultKeymap,
                    ...historyKeymap,
                    ...searchKeymap,
                ]),
                EditorState.phrases.of(phrases),
                EditorView.domEventHandlers({
                    paste(event, editorView) {
                        const files = imageFiles(event.clipboardData);
                        if (!files.length || !textarea.form.dataset.captureUrl) return false;
                        event.preventDefault();
                        insertCaptures(editorView, files, textarea.form);
                        return true;
                    },
                    drop(event, editorView) {
                        const files = imageFiles(event.dataTransfer);
                        if (!files.length || !textarea.form.dataset.captureUrl) return false;
                        event.preventDefault();
                        // Le curseur se place où l'image est déposée.
                        const position = editorView.posAtCoords({ x: event.clientX, y: event.clientY });
                        if (position !== null) editorView.dispatch({ selection: { anchor: position } });
                        insertCaptures(editorView, files, textarea.form);
                        return true;
                    },
                }),
                theme,
            ],
        }),
    });
    const view = createEditor(
        textarea.value,
        [
            // Marqueurs des listes de Pandoc, inconnus de l'analyseur (#328).
            pandocListMarks,
            // La suite d'une ligne longue revient sous son texte (#418).
            hangingIndent,
            // Rendu d'une formule au survol : pastille d'une formule en bloc (#521).
            formulaPreview(),
            // Pastille d'un tableau, qui ouvre sa fenêtre (#522) ; pas dans la fenêtre même.
            tableBadges((noteView, pos, button) =>
                openTableDialog(noteView, pos, createEditor, { returnFocus: button }),
            ),
            EditorView.lineWrapping,
            // Entrée continue les listes (lists.js) avant de passer à la ligne.
            keymap.of(listKeymap),
            EditorView.contentAttributes.of(attributes),
            EditorView.updateListener.of((update) => {
                if (update.docChanged) textarea.value = update.state.doc.toString();
                outline?.update(update);
            }),
        ],
        (noteView, pos) => openTableDialog(noteView, pos, createEditor),
    );

    // Conteneur à nous, aux bordures des champs de formulaire (assets/css/source.css) :
    // il prend la place restante du formulaire, l'éditeur défile dedans.
    const frame = document.createElement("div");
    frame.className = [
        "flex",
        "min-w-0",
        "flex-1",
        "flex-col",
        "overflow-hidden",
        "rounded-lg",
        "border",
        invalid ? "border-red-800" : "border-slate-300",
        "bg-white",
        "focus-within:outline-2",
        "focus-within:outline-offset-2",
        "focus-within:outline-blue-700",
    ].join(" ");
    frame.append(view.dom);

    // L'éditeur et, à côté, le plan de la note (#314) ; le bouton qui l'affiche est
    // cloné du gabarit dans la barre de page (#545), à défaut en tête du formulaire.
    const workspace = document.createElement("div");
    workspace.className = "flex min-h-48 min-w-0 flex-1 gap-3";
    const toolbar =
        document.querySelector("[data-outline-slot]") ??
        textarea.form.querySelector("[data-editor-toolbar]");
    const toggleTemplate = document.getElementById("outline-toggle");
    if (toolbar && toggleTemplate) {
        outline = createOutline(view, { toggleTemplate, toolbar });
        workspace.append(frame, outline.element);
    } else {
        workspace.append(frame);
    }
    textarea.after(workspace);
    textarea.hidden = true;
    // Les lignes réunies par une fusion à l'enregistrement (#472).
    followMerges(view, textarea);
    return view;
}

const textarea = document.getElementById("body");
if (textarea instanceof HTMLTextAreaElement) mountEditor(textarea);
