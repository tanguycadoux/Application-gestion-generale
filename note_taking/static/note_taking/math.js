// Formules LaTeX des notes (#99) : chaque <span class="math inline|display">
// produit par le rendu Markdown est affiché par KaTeX, à l'ouverture de la page
// et après chaque échange htmx (résultats de recherche, par exemple).
// Sans JavaScript, la formule reste lisible telle qu'écrite : \(…\) ou \[…\].
//
// `NoteMath.render` est le rendu d'une formule, partout où les notes en affichent :
// grandeurs et unités de siunitx développées d'abord (siunitx.js, #519), mêmes
// options de KaTeX.

// Avertissements de KaTeX tus : un caractère hors de ses polices (le µ droit des
// unités, un symbole Unicode) s'affiche dans celle du système.
const QUIET_WARNINGS = new Set(["unknownSymbol", "symbolNotInFont"]);

const NoteMath = {
    render(tex, element, displayMode) {
        katex.render(Siunitx.expand(tex), element, {
            displayMode,
            // Une formule invalide est affichée en rouge, sans bloquer les autres.
            throwOnError: false,
            strict: (code) => (QUIET_WARNINGS.has(code) ? "ignore" : "warn"),
        });
    },
};
window.NoteMath = NoteMath;

function renderMath(root) {
    for (const element of root.querySelectorAll("span.math:not([data-math-rendered])")) {
        // Le texte garde les délimiteurs de Pandoc : \( \) ou \[ \].
        const tex = element.textContent.slice(2, -2);
        NoteMath.render(tex, element, element.classList.contains("display"));
        element.dataset.mathRendered = "true";
    }
}

document.addEventListener("DOMContentLoaded", () => renderMath(document.body));
document.addEventListener("htmx:load", (event) => renderMath(event.target));
