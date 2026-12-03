// Grandeurs et unités à la manière de siunitx (version 3) dans les formules (#519).
//
// KaTeX ne connaît pas siunitx : `Siunitx.expand` développe, avant le rendu
// (math.js), `\qty{valeur}{unité}`, `\unit{unité}` et `\num{nombre}` en LaTeX qu'il
// connaît. Chaque développement est un groupe `{…}`, rendu d'un bloc.
//
// - Nombre : virgule décimale (`{,}`, sans espace après), espace fine pour les
//   milliers dès 5 chiffres (de chaque côté de la virgule), puissance de dix pour
//   `1.2e-3` ; point ou virgule en entrée, blancs ignorés.
// - Unité, en écriture littérale seulement (pas de `\kilo\gram`) : en romain ; `.`,
//   `~` et les blancs, hors accolades, sont le produit (espace fine) ; `/`, `^` et `_`
//   restent tels quels ; `\ohm` et `Ω` donnent Ω, `\micro` et `µ` un µ droit.
// - Grandeur : le nombre, une espace fine, l'unité. Une option `[…]` est ignorée.
//
// Une commande mal formée (argument manquant, nombre illisible) et les anciens noms
// (`\SI`, `\si`) restent tels quels : KaTeX les affiche en rouge, comme toute
// commande inconnue, sans gêner les autres formules.
(function () {
    "use strict";

    const COMMAND = /\\(qty|unit|num)(?![A-Za-z])/g;
    const ARITY = { qty: 2, unit: 1, num: 1 };
    const NUMBER = /^([+-]?)(\d*)(?:[.,](\d*))?(?:[eE]([+-]?\d+))?$/;
    const THIN_SPACE = "\\,";
    // µ droit : KaTeX n'en a pas dans ses polices, `\text` prend celle du système.
    const MICRO = "\\text{µ}";

    // Groupes de trois chiffres, séparés par une espace fine, dès 5 chiffres.
    function group(digits, fromStart) {
        if (digits.length < 5) return digits;
        const groups = [];
        if (fromStart) {
            for (let i = 0; i < digits.length; i += 3) groups.push(digits.slice(i, i + 3));
        } else {
            for (let i = digits.length; i > 0; i -= 3) groups.unshift(digits.slice(Math.max(0, i - 3), i));
        }
        return groups.join(THIN_SPACE);
    }

    function formatNumber(raw) {
        const match = NUMBER.exec(raw.replace(/\s+/g, ""));
        if (!match) return null;
        let [, sign, integer, fraction, exponent] = match;
        if (!integer && fraction === undefined && exponent === undefined) return null;
        if (!integer && fraction === undefined) {
            return `${sign}10^{${Number(exponent)}}`;
        }
        if (!integer) integer = "0";
        let mantissa = sign + group(integer, false);
        if (fraction) mantissa += `{,}${group(fraction, true)}`;
        if (exponent === undefined) return mantissa;
        return `${mantissa}\\times 10^{${Number(exponent)}}`;
    }

    function formatUnit(raw) {
        const body = raw
            .trim()
            .replace(/[µμ]/g, MICRO)
            .replace(/\\micro(?![A-Za-z])\s*/g, MICRO)
            .replace(/\\ohm(?![A-Za-z])\s*/g, "\\Omega ")
            .replace(/[ΩΩ]/g, "\\Omega ");
        // Produit d'unités hors accolades : `m^{0.5}` garde son point.
        let out = "";
        let depth = 0;
        let pendingProduct = false;
        for (let i = 0; i < body.length; i++) {
            const char = body[i];
            if (char === "\\" && /[A-Za-z]/.test(body[i + 1] || "")) {
                // Commande : ses lettres, et le blanc qui la termine n'est pas un produit.
                let end = i + 1;
                while (/[A-Za-z]/.test(body[end] || "")) end++;
                if (pendingProduct) out += THIN_SPACE;
                pendingProduct = false;
                out += body.slice(i, end);
                while (/\s/.test(body[end] || "")) end++;
                i = end - 1;
                // Une lettre collée à la commande s'en séparerait mal : une espace.
                if (/[A-Za-z]/.test(body[end] || "")) out += " ";
                continue;
            }
            if (char === "\\" && i + 1 < body.length) {
                if (pendingProduct) out += THIN_SPACE;
                pendingProduct = false;
                out += body.slice(i, i + 2);
                i++;
                continue;
            }
            if (char === "{") depth++;
            if (char === "}") depth--;
            if (depth === 0 && (char === "." || char === "~" || /\s/.test(char))) {
                pendingProduct = out.length > 0;
                continue;
            }
            if (pendingProduct) out += THIN_SPACE;
            pendingProduct = false;
            out += char;
        }
        return out ? `\\mathrm{${out.replace(/ $/, "")}}` : null;
    }

    // L'argument `{…}` qui commence à `start` (blancs sautés), accolades équilibrées.
    function readGroup(tex, start) {
        let i = start;
        while (/\s/.test(tex[i] || "")) i++;
        if (tex[i] !== "{") return null;
        let depth = 0;
        for (let j = i; j < tex.length; j++) {
            if (tex[j] === "\\") {
                j++;
                continue;
            }
            if (tex[j] === "{") depth++;
            if (tex[j] === "}" && --depth === 0) return { content: tex.slice(i + 1, j), end: j + 1 };
        }
        return null;
    }

    function skipOption(tex, start) {
        let i = start;
        while (/\s/.test(tex[i] || "")) i++;
        if (tex[i] !== "[") return start;
        const close = tex.indexOf("]", i);
        return close === -1 ? start : close + 1;
    }

    // Une barre oblique inverse précédée d'une autre (`\\`, retour à la ligne) n'ouvre
    // pas de commande.
    function escaped(tex, index) {
        let count = 0;
        for (let i = index - 1; i >= 0 && tex[i] === "\\"; i--) count++;
        return count % 2 === 1;
    }

    function expandCommand(name, args) {
        if (name === "num") return formatNumber(args[0]);
        if (name === "unit") return formatUnit(args[0]);
        const value = formatNumber(args[0]);
        const unit = formatUnit(args[1]);
        return value === null || unit === null ? null : `${value}${THIN_SPACE}${unit}`;
    }

    function expand(tex) {
        let out = "";
        let cursor = 0;
        COMMAND.lastIndex = 0;
        let match;
        while ((match = COMMAND.exec(tex))) {
            if (escaped(tex, match.index)) continue;
            const name = match[1];
            let position = skipOption(tex, COMMAND.lastIndex);
            const args = [];
            for (let n = 0; n < ARITY[name]; n++) {
                const found = readGroup(tex, position);
                if (!found) break;
                args.push(found.content);
                position = found.end;
            }
            if (args.length < ARITY[name]) continue;
            const expanded = expandCommand(name, args);
            if (expanded === null) continue;
            out += `${tex.slice(cursor, match.index)}{${expanded}}`;
            cursor = position;
            COMMAND.lastIndex = position;
        }
        return out + tex.slice(cursor);
    }

    window.Siunitx = { expand };
})();
