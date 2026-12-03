// Modèles LaTeX à insérer dans une formule, avec champs à remplir (#520).
//
// Sans import : testé seul dans Chrome (`note_taking/tests/test_math_templates.py`).
// Un modèle est écrit pour `snippet` de @codemirror/autocomplete : chaque `${}` est un
// champ, dans l'ordre ; Tab passe au suivant, Maj+Tab revient. Le menu du clic droit
// (« Formule › Modèles », block_templates.js) et les suggestions après `\` dans une
// formule (suggestions.js) les insèrent.

/** Les modèles du menu ; `display` : un environnement en bloc ($$…$$ hors formule). */
export const MATH_TEMPLATES = [
    { label: "Fraction", command: "\\frac", template: "\\frac{${}}{${}}" },
    { label: "Racine", command: "\\sqrt", template: "\\sqrt{${}}" },
    { label: "Racine n-ième", command: "\\sqrt", template: "\\sqrt[${}]{${}}" },
    { label: "Exposant", template: "^{${}}" },
    { label: "Indice", template: "_{${}}" },
    { label: "Somme", command: "\\sum", template: "\\sum_{${}}^{${}}" },
    { label: "Produit", command: "\\prod", template: "\\prod_{${}}^{${}}" },
    { label: "Intégrale", command: "\\int", template: "\\int_{${}}^{${}} ${} \\,\\mathrm{d}${}" },
    { label: "Dérivée", template: "\\frac{\\mathrm{d}${}}{\\mathrm{d}${}}" },
    { label: "Dérivée partielle", command: "\\partial", template: "\\frac{\\partial ${}}{\\partial ${}}" },
    { label: "Limite", command: "\\lim", template: "\\lim_{${} \\to ${}}" },
    { label: "Vecteur", command: "\\vec", template: "\\vec{${}}" },
    { label: "Norme", command: "\\lVert", template: "\\lVert ${} \\rVert" },
    { label: "Parenthèses ajustées", command: "\\left", template: "\\left( ${} \\right)" },
    { label: "Matrice", command: "\\begin{pmatrix}", template: "\\begin{pmatrix} ${} & ${} \\\\ ${} & ${} \\end{pmatrix}" },
    { label: "Cas", command: "\\begin{cases}", template: "\\begin{cases} ${} & \\text{si } ${} \\\\ ${} & \\text{sinon} \\end{cases}" },
    { label: "Équations alignées", command: "\\begin{aligned}", template: "\\begin{aligned} ${} &= ${} \\\\ &= ${} \\end{aligned}", display: true },
    // Développé par siunitx.js (#519).
    { label: "Grandeur avec unité", command: "\\qty", template: "\\qty{${}}{${}}" },
];

const GREEK = [
    "alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta", "theta",
    "vartheta", "iota", "kappa", "lambda", "mu", "nu", "xi", "pi", "rho", "sigma", "tau",
    "upsilon", "phi", "varphi", "chi", "psi", "omega",
    "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma", "Upsilon", "Phi", "Psi", "Omega",
];
const OPERATORS = [
    "times", "cdot", "pm", "mp", "div", "leq", "geq", "neq", "approx", "equiv", "sim",
    "propto", "infty", "nabla", "in", "notin", "subset", "cup", "cap", "forall", "exists",
    "circ", "ldots", "cdots",
];
const ARROWS = [
    "to", "rightarrow", "leftarrow", "Rightarrow", "Leftarrow", "Leftrightarrow",
    "leftrightarrow", "mapsto", "uparrow", "downarrow",
];
const FUNCTIONS = ["sin", "cos", "tan", "exp", "ln", "log", "max", "min"];
// Commandes à un argument : un champ.
const WITH_ARGUMENT = [
    ["mathrm", "Texte droit (unités, indices)"],
    ["text", "Texte"],
    ["mathbf", "Gras"],
    ["operatorname", "Nom d'opérateur"],
    ["overline", "Barre au-dessus"],
    ["bar", "Barre"],
    ["hat", "Chapeau"],
    ["dot", "Dérivée (point)"],
    ["ddot", "Dérivée seconde (deux points)"],
    ["unit", "Unité (siunitx)"],
    ["num", "Nombre (siunitx)"],
];

/** Les commandes suggérées après `\` : `label` est la commande, `template` son modèle. */
export const MATH_COMMANDS = [
    ...MATH_TEMPLATES.filter((t) => t.command).map((t) => ({
        label: t.command,
        detail: t.label,
        template: t.template,
    })),
    ...GREEK.map((name) => ({ label: `\\${name}`, detail: "Lettre grecque" })),
    ...OPERATORS.map((name) => ({ label: `\\${name}`, detail: "Opérateur" })),
    ...ARROWS.map((name) => ({ label: `\\${name}`, detail: "Flèche" })),
    ...FUNCTIONS.map((name) => ({ label: `\\${name}`, detail: "Fonction" })),
    ...WITH_ARGUMENT.map(([name, detail]) => ({
        label: `\\${name}`,
        detail,
        template: `\\${name}{\${}}`,
    })),
];

// Ce qui ouvre un champ pour `snippet` : une sélection qui en contient ne s'y insère pas.
const FIELD_MARK = /[$#]\{/;

// Arrêt final, après le modèle : le dernier champ n'est pas le dernier arrêt, Maj+Tab
// en revient (`snippet` oublie le modèle en entrant dans son dernier champ), et le
// curseur finit après le modèle, même quand la sélection en a rempli le seul champ.
const END = "${}";

/**
 * Le texte à donner à `snippet` : `selected` remplit le premier champ ; hors formule,
 * le modèle est entouré de `$…$`, ou de `$$…$$` sur leurs lignes pour `display` ; un
 * arrêt final le suit. `null` si la sélection ne peut pas s'y insérer.
 */
export function mathSnippet(template, { selected = "", inFormula = true, display = false } = {}) {
    if (FIELD_MARK.test(selected)) return null;
    // Une fonction : `$1` ou `$&` de la sélection ne sont pas des motifs de remplacement.
    let text = selected ? template.replace("${}", () => selected) : template;
    if (!inFormula) text = display ? `$$\n${text}\n$$` : `$${text}$`;
    return text + END;
}
