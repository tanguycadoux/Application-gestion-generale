// Rendu d'une formule dans l'éditeur (#521), sans quitter la note.
//
// - Formule en bloc (`$$…$$`) : une pastille en fin de sa ligne d'ouverture (badges.js),
//   qui montre son rendu au survol et au focus ; rouge si la formule est invalide.
// - Formule dans la ligne (`$…$`) : le même rendu au survol de la formule.
// Le rendu est celui de la page (`NoteMath.render`, math.js : siunitx compris, #519) ;
// une formule invalide y est en rouge, avec le message de KaTeX. Il suit la frappe tant
// que l'info-bulle est ouverte. Les formules se repèrent comme `inMath` (formatting.js) :
// par paragraphe, hors code. Seulement au survol : pas de rendu permanent (décision du
// 2026-12-03).
import { syntaxTree } from "@codemirror/language";
import { hoverTooltip } from "@codemirror/view";
import { badges, previewTooltipTheme } from "./badges.js";
import { INLINE_MATH, MATH_TOKEN } from "./formatting.js";

const PARAGRAPH_BREAK = /\n[ \t]*\n/g;
const CODE_NODES = new Set(["FencedCode", "CodeBlock", "InlineCode", "CodeText"]);
const HOVER_CLASS = "cm-preview-tooltip max-w-[min(40rem,calc(100vw-4rem))] overflow-x-auto p-3 text-base shadow-lg";

function inCode(state, pos) {
    for (let node = syntaxTree(state).resolveInner(pos, 1); node; node = node.parent) {
        if (CODE_NODES.has(node.name)) return true;
    }
    return false;
}

/**
 * Les formules de la note : `{ from, to, tex, display }`, `from`-`to` avec leurs dollars.
 * Une formule en bloc encore ouverte n'en est pas une.
 */
export function findFormulas(state) {
    const text = state.doc.toString();
    const formulas = [];
    // Les paragraphes : une formule ne passe pas une ligne vide.
    const starts = [0];
    for (const match of text.matchAll(PARAGRAPH_BREAK)) starts.push(match.index + match[0].length);
    starts.forEach((start, index) => {
        const end = index + 1 < starts.length ? starts[index + 1] : text.length;
        const paragraph = text.slice(start, end);
        const token = new RegExp(MATH_TOKEN.source, MATH_TOKEN.flags);
        const inline = new RegExp(INLINE_MATH.source, INLINE_MATH.flags);
        let opened = null;
        for (let found; (found = token.exec(paragraph)); ) {
            const at = start + found.index;
            if (found[0] === "$$") {
                if (opened === null) {
                    if (!inCode(state, at)) opened = at;
                } else {
                    formulas.push({ from: opened, to: at + 2, tex: text.slice(opened + 2, at), display: true });
                    opened = null;
                }
            } else if (found[0] === "$" && opened === null) {
                inline.lastIndex = found.index;
                if (inline.test(paragraph)) {
                    if (!inCode(state, at)) {
                        formulas.push({ from: at, to: start + inline.lastIndex, tex: paragraph.slice(found.index + 1, inline.lastIndex - 1), display: false });
                    }
                    token.lastIndex = inline.lastIndex;
                }
            }
        }
    });
    return formulas;
}

/** Rend `tex` dans un élément ; `error` : formule invalide, et le message de KaTeX. */
export function renderFormula(tex, display) {
    const element = document.createElement("div");
    window.NoteMath.render(tex, element, display);
    const failed = element.querySelector(".katex-error");
    const error = Boolean(failed || element.querySelector("[style*='color']"));
    if (failed?.title) {
        const message = document.createElement("p");
        message.className = "mt-2 text-sm text-red-800";
        message.textContent = failed.title;
        element.append(message);
    }
    return { element, error };
}

// Une formule invalide ne se rend pas à chaque construction des pastilles.
const errors = new Map();
function hasError(tex) {
    if (!errors.has(tex)) {
        if (errors.size > 500) errors.clear();
        errors.set(tex, renderFormula(tex, true).error);
    }
    return errors.get(tex);
}

/** La formule qui contient `pos`, dans l'état courant (le texte a pu changer). */
function formulaAt(state, pos, display) {
    return findFormulas(state).find((f) => f.display === display && f.from <= pos && pos <= f.to);
}

function displayBadges(state) {
    return findFormulas(state)
        .filter((formula) => formula.display)
        .map((formula) => {
            const error = hasError(formula.tex);
            return {
                pos: state.doc.lineAt(formula.from).to,
                key: `formula-${formula.from}`,
                icon: "badge-icon-formula",
                label: error ? "Rendu de la formule (invalide)" : "Rendu de la formule",
                error,
                tooltip: (view, pos) => {
                    // La pastille est en fin de la ligne d'ouverture : sa formule commence
                    // sur cette ligne.
                    const line = view.state.doc.lineAt(pos);
                    const current = findFormulas(view.state).find((f) => f.display && f.from >= line.from && f.from <= line.to);
                    return renderFormula(current ? current.tex : formula.tex, true).element;
                },
            };
        });
}

/** Au survol d'une formule dans la ligne, son rendu. */
const inlineHover = hoverTooltip((view, pos) => {
    const formula = formulaAt(view.state, pos, false);
    if (!formula) return null;
    return {
        pos: formula.from,
        end: formula.to,
        above: true,
        create: () => {
            const dom = document.createElement("div");
            dom.className = HOVER_CLASS;
            dom.setAttribute("role", "tooltip");
            dom.append(renderFormula(formula.tex, false).element);
            return { dom };
        },
    };
});

/** Les extensions de l'éditeur de la note : pastilles des formules en bloc, survol des autres. */
export function formulaPreview() {
    if (!window.NoteMath) return [];
    return [badges(displayBadges), inlineHover, previewTooltipTheme];
}
