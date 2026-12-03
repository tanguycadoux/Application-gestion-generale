// Suggestions de l'éditeur (#91, #92) : en tapant, l'éditeur propose ce qui existe.
//   `# `        -> les projets ;
//   `## ` ...   -> les niveaux du chemin, sous le projet et les titres déjà écrits ;
//   `![`        -> les images, avec leur vignette (insère `![](images/nom)`) ;
//   `](`        -> les notes, les plus récentes d'abord (insère `AAAA-MM-JJ`, #206) ;
//   `\`         -> dans une formule seulement, les commandes LaTeX courantes, avec leur
//                  rendu à côté ; un modèle s'insère avec ses champs (#520).
// Les listes viennent des vues JSON de #90 (adresses sur le formulaire) ; rien n'est
// créé ici : un nom nouveau se tape tel quel et se crée à l'enregistrement.
import {
    acceptCompletion,
    autocompletion,
    completionStatus,
    moveCompletionSelection,
    nextSnippetField,
    prevSnippetField,
    selectedCompletion,
    snippetCompletion,
} from "@codemirror/autocomplete";
import { EditorSelection, EditorState, Prec } from "@codemirror/state";
import { keymap } from "@codemirror/view";
import { inMath } from "./formatting.js";
import { MATH_COMMANDS, mathSnippet } from "./math_templates.js";
import { readHeadings } from "./outline.js";

const IMAGE_TRIGGER = /!\[([^\]\n]*)$/;
// Une image dont la référence est en cours d'écriture : ![légende](images/ba
const IMAGE_PATH_TRIGGER = /!\[[^\]\n]*\]\(images\/([^)\s]*)$/;

const phrases = { Completions: "Suggestions" };

// Les deux parties de la liste des niveaux : ceux d'ici, puis les noms d'ailleurs.
const HERE = { name: "À ce niveau", rank: 0 };
const ELSEWHERE = { name: "Ailleurs", rank: 1 };

// Ce que l'éditeur a fermé tout seul au bout d'un titre (#434).
const CLOSED_AT_END = /^[)\]}"'`]+[ \t]*$/;

async function fetchResults(url, params, context) {
    const controller = new AbortController();
    context.addEventListener("abort", () => controller.abort());
    const query = new URLSearchParams(params);
    try {
        const response = await fetch(`${url}?${query}`, {
            signal: controller.signal,
            headers: { Accept: "application/json" },
        });
        if (!response.ok) return null;
        return await response.json();
    } catch {
        // Requête annulée (la saisie a changé) ou serveur injoignable : pas de liste.
        return null;
    }
}

// « / » sépare les niveaux d'un chemin saisi, « // » en est un littéral (core/sections.py).
const joinPath = (levels) => levels.map((name) => name.replaceAll("/", "//")).join("/");

/**
 * Le projet et les niveaux au-dessus d'un titre de niveau `level` : la suite des titres
 * parents, dans l'ordre. `null` si un niveau manque (titre qui saute un niveau), ou si
 * aucun projet (`#`) n'est écrit plus haut.
 */
export function pathAbove(headings, line, level) {
    const stack = [];
    for (const heading of headings) {
        if (heading.from >= line.from) break;
        stack[heading.level] = heading.text;
        stack.length = heading.level + 1;
    }
    const levels = [];
    for (let i = 1; i < level; i++) {
        if (stack[i] === undefined) return null;
        levels.push(stack[i]);
    }
    return levels.length ? { project: levels[0], path: levels.slice(1) } : null;
}

function titleSource(urls) {
    return async (context) => {
        const line = context.state.doc.lineAt(context.pos);
        const match = /^(#{1,6})[ \t]+/.exec(line.text);
        if (!match || context.pos - line.from < match[0].length) return null;
        // Le titre doit en être un pour l'analyseur : pas dans un bloc de code.
        const headings = readHeadings(context.state);
        const heading = headings.find((h) => h.from === line.from);
        if (!heading) return null;
        const from = line.from + match[0].length;
        const query = context.state.sliceDoc(from, context.pos);

        let options;
        if (heading.level === 1) {
            const data = await fetchResults(urls.projects, { q: query }, context);
            options = (data?.results ?? []).map((project) => ({ label: project.name }));
        } else {
            // Sans projet connu au-dessus (titre qui saute un niveau), il n'y a rien à ce
            // niveau, mais les noms existants servent encore.
            const above = pathAbove(headings, line, heading.level);
            const data = await fetchResults(
                urls.sections,
                {
                    project: above?.project ?? "",
                    path: joinPath(above?.path ?? []),
                    q: query,
                },
                context,
            );
            options = [
                ...(data?.results ?? []).map((level) => ({ label: level.name, section: HERE })),
                // « Ailleurs » : où le nom est déjà utilisé, pour ne pas confondre deux « Bilan ».
                ...(data?.elsewhere ?? []).map((level) => ({
                    label: level.name,
                    detail: level.where,
                    section: ELSEWHERE,
                })),
            ];
        }
        if (!options.length) return null;
        // La liste est déjà filtrée par le serveur (casse et accents ignorés).
        // `# Projet (|)` : le nom complété apporte sa parenthèse.
        const closed = CLOSED_AT_END.test(context.state.sliceDoc(context.pos, line.to));
        return { from, to: closed ? line.to : context.pos, filter: false, options };
    };
}

/**
 * La fin de l'image à remplacer, dont le texte avant le curseur est `before` et le texte après
 * `after` : le crochet qui ferme `![`, s'il y est (l'éditeur l'ajoute, #434), et l'adresse qui le
 * suit. Dans `[![|](adresse)`, le crochet est celui du lien autour.
 */
function closedImageEnd(before, after) {
    const own = /^[)}"'`]*\](?:\(images\/[^)\s]*\))?/.exec(after);
    if (!own) return 0;
    // Ce qui reste ouvert avant le curseur, et fermé après.
    const open = [...before].reduce((n, c) => (c === "[" ? n + 1 : c === "]" ? Math.max(0, n - 1) : n), 0);
    let depth = 0;
    let close = 0;
    for (const c of after) {
        if (c === "[") depth++;
        else if (c === "]" && depth) depth--;
        else if (c === "]") close++;
    }
    return close >= open ? own[0].length : 0;
}

function imageSource(urls) {
    return async (context) => {
        const line = context.state.doc.lineAt(context.pos);
        const before = context.state.sliceDoc(line.from, context.pos);
        const inPath = IMAGE_PATH_TRIGGER.exec(before);
        const created = inPath ?? IMAGE_TRIGGER.exec(before);
        if (!created) return null;
        const data = await fetchResults(urls.images, { q: inPath ? inPath[1] : created[1] }, context);
        const results = data?.results;
        if (!results?.length) return null;
        const from = context.pos - (inPath ? inPath[1].length : created[0].length);
        const closed = inPath ? 0 : closedImageEnd(before, context.state.sliceDoc(context.pos, line.to));
        return {
            from,
            to: context.pos + closed,
            filter: false,
            options: results.map((image) => ({
                label: image.name,
                // Vignette affichée dans la liste (addToOptions).
                thumbnail: image.url,
                apply: (view, completion, start, end) => {
                    if (inPath) {
                        view.dispatch({
                            changes: { from: start, to: end, insert: image.name },
                            selection: { anchor: start + image.name.length },
                            userEvent: "input.complete",
                        });
                        return;
                    }
                    // ![](images/nom), le curseur entre les crochets pour la légende.
                    const text = `![](images/${image.name})`;
                    view.dispatch({
                        changes: { from: start, to: end, insert: text },
                        selection: EditorSelection.cursor(start + 2),
                        userEvent: "input.complete",
                    });
                },
            })),
        };
    };
}

// Lien vers une note (#206) en cours d'écriture : [texte](2026-03 ; pas une image.
const NOTE_LINK_TRIGGER = /(!?)\[[^\]\n]*\]\(([\d-]*)$/;

function noteSource(urls) {
    return async (context) => {
        if (!urls.notes) return null;
        const before = context.state.sliceDoc(
            context.state.doc.lineAt(context.pos).from,
            context.pos,
        );
        const typed = NOTE_LINK_TRIGGER.exec(before);
        if (!typed || typed[1]) return null;
        const data = await fetchResults(urls.notes, { q: typed[2] }, context);
        const results = data?.results;
        if (!results?.length) return null;
        return {
            from: context.pos - typed[2].length,
            filter: false,
            // AAAA-MM-JJ : l'export en fait `AAAA-MM-JJ.qmd`, que Quarto suit.
            options: results.map((note) => ({
                label: note.reference,
                detail: note.label,
            })),
        };
    };
}

// Une commande LaTeX en cours d'écriture, `\` compris.
const LATEX_COMMAND = /\\[A-Za-z]*$/;
const LATEX_OPTIONS = MATH_COMMANDS.map((command) => {
    const options = { label: command.label, detail: command.detail, tex: command.template ?? command.label, type: "latex" };
    return command.template ? snippetCompletion(mathSnippet(command.template), options) : options;
});

/** Après `\`, dans une formule seulement : les commandes, un modèle avec ses champs. */
function latexSource(context) {
    const before = context.matchBefore(LATEX_COMMAND);
    if (!before || !inMath(context.state, context.pos)) return null;
    // `\\` est un retour à la ligne, pas le début d'une commande.
    if (context.state.sliceDoc(before.from - 1, before.from) === "\\") return null;
    return { from: before.from, options: LATEX_OPTIONS, validFor: /^\\[A-Za-z]*$/ };
}

/** Le rendu d'une commande à côté de sa suggestion, champs vides en carrés. */
function mathPreview(completion) {
    if (!completion.tex) return null;
    const span = document.createElement("span");
    span.className = "mr-2 inline-block min-w-10 text-center";
    span.setAttribute("aria-hidden", "true");
    const tex = completion.tex.replaceAll("${}", "\\square");
    // Celui de la page (math.js, avec siunitx, #519), sinon KaTeX seul.
    if (window.NoteMath) window.NoteMath.render(tex, span, false);
    else if (window.katex) window.katex.render(tex, span, { throwOnError: false });
    return span;
}

function thumbnail(completion) {
    if (!completion.thumbnail) return null;
    const img = document.createElement("img");
    img.src = completion.thumbnail;
    img.alt = "";
    img.loading = "lazy";
    img.className = "mr-2 inline-block size-8 rounded border border-slate-300 bg-white object-contain";
    return img;
}

// Tab complète, comme dans VS Code : la suggestion choisie, ou la première si on n'a pas
// pris les flèches. Sans liste ouverte, Tab garde son rôle (passer au champ suivant).
function acceptWithTab(view) {
    if (completionStatus(view.state) !== "active") return false;
    if (!selectedCompletion(view.state)) moveCompletionSelection(true)(view);
    return acceptCompletion(view);
}

/** Extensions de CodeMirror ; `urls` : adresses des listes (#90, notes #206). */
export function suggestions(urls) {
    return [
        EditorState.phrases.of(phrases),
        // Tab : la suggestion, puis le champ suivant d'un modèle (#520), avant les listes
        // (lists.js), qui changeraient le niveau de l'élément.
        Prec.highest(keymap.of([
            { key: "Tab", run: acceptWithTab },
            { key: "Tab", run: nextSnippetField, shift: prevSnippetField },
        ])),
        autocompletion({
            override: [titleSource(urls), imageSource(urls), noteSource(urls), latexSource],
            // Rien n'est choisi tant qu'on n'a pas pris les flèches : Entrée écrit un
            // nom nouveau en passant à la ligne, sans accepter une suggestion.
            selectOnOpen: false,
            // Tab juste après l'ouverture de la liste doit déjà compléter.
            interactionDelay: 0,
            icons: false,
            addToOptions: [
                { render: thumbnail, position: 10 },
                { render: mathPreview, position: 20 },
            ],
        }),
    ];
}
