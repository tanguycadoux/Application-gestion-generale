// Pastilles de l'éditeur (#521, #522) : un petit bouton en fin de ligne, posé par une
// décoration, qui montre une info-bulle au survol et au focus, et agit au clic, à
// Entrée ou à Espace. Une seule réalisation : chaque usage (formule en bloc, tableau)
// donne ses pastilles, leur icône et leur action.
//
// `find(state)` rend les pastilles : `{ pos, key, icon, label, error, tooltip, run }`
// - `pos` : où la poser (fin d'une ligne) ; `key` : ce qui la distingue d'une autre ;
// - `icon` : l'id d'un <template> du gabarit qui contient son icône ;
// - `label` : son `aria-label` et son infobulle ; `error` : en rouge ;
// - `tooltip(view, pos)` : le contenu de l'info-bulle (un élément), refait quand le
//   texte change pendant qu'elle est ouverte ; `run(view, pos, button)` : l'action.
import { syntaxTree } from "@codemirror/language";
import { StateEffect, StateField } from "@codemirror/state";
import { Decoration, EditorView, ViewPlugin, WidgetType, showTooltip } from "@codemirror/view";

const BUTTON_CLASS =
    "ml-2 inline-flex size-6 cursor-pointer items-center justify-center rounded-md align-middle text-blue-700 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-blue-700";
const ERROR_CLASS = "text-red-700 hover:bg-red-50";
// Une seule info-bulle ouverte à la fois : la pastille la désigne (`aria-describedby`).
const TOOLTIP_ID = "editor-badge-tooltip";
const TOOLTIP_CLASS = "cm-preview-tooltip max-w-[min(40rem,calc(100vw-4rem))] overflow-x-auto p-3 text-base shadow-lg";

/**
 * Le cadre d'une info-bulle de rendu : CodeMirror pose `.cm-tooltip` sur l'élément
 * même, et son fond gris l'emporterait sur une classe Tailwind.
 */
export const previewTooltipTheme = EditorView.baseTheme({
    ".cm-tooltip.cm-preview-tooltip": {
        backgroundColor: "var(--color-white)",
        border: "1px solid var(--color-slate-200)",
        borderRadius: "0.5rem",
    },
});

class BadgeWidget extends WidgetType {
    constructor(badge, setOpen, openField) {
        super();
        this.badge = badge;
        this.setOpen = setOpen;
        this.openField = openField;
    }

    eq(other) {
        const { key, error, label, icon } = this.badge;
        return other.badge.key === key && other.badge.error === error && other.badge.label === label && other.badge.icon === icon;
    }

    toDOM(view) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = `${BUTTON_CLASS} ${this.badge.error ? ERROR_CLASS : ""}`;
        button.setAttribute("aria-label", this.badge.label);
        button.title = this.badge.label;
        button.dataset.badge = this.badge.key;
        if (this.badge.tooltip) button.setAttribute("aria-describedby", TOOLTIP_ID);
        if (this.badge.error) button.dataset.error = "";
        const icon = document.getElementById(this.badge.icon);
        if (icon) button.append(icon.content.cloneNode(true));
        else button.textContent = "∑";
        // La position de la pastille, relue au moment d'agir : le texte a pu changer.
        const pos = () => view.posAtDOM(button);
        const open = () => this.badge.tooltip && view.dispatch({ effects: this.setOpen.of({ pos: pos(), key: this.badge.key }) });
        const close = () => {
            if (view.state.field(this.openField, false)) view.dispatch({ effects: this.setOpen.of(null) });
        };
        button.addEventListener("mouseenter", open);
        button.addEventListener("focus", open);
        button.addEventListener("mouseleave", () => document.activeElement !== button && close());
        button.addEventListener("blur", close);
        button.addEventListener("keydown", (event) => {
            if (event.key === "Escape") close();
        });
        button.addEventListener("click", (event) => {
            event.preventDefault();
            this.badge.run?.(view, pos(), button);
        });
        return button;
    }

    // L'éditeur ne prend pas les événements de la pastille (le clic ne place pas le curseur).
    ignoreEvent() {
        return true;
    }
}

/** Les pastilles que donne `find`, et leur info-bulle. */
export function badges(find) {
    const setOpen = StateEffect.define();
    const open = StateField.define({
        create: () => null,
        update(value, transaction) {
            for (const effect of transaction.effects) if (effect.is(setOpen)) return effect.value;
            // Le texte change : l'info-bulle suit sa pastille, et se refait.
            return value && transaction.docChanged ? { ...value, pos: transaction.changes.mapPos(value.pos) } : value;
        },
        provide: (field) =>
            showTooltip.compute([field], (state) => {
                const value = state.field(field);
                if (!value) return null;
                // Retrouvée par sa ligne : sa position a pu bouger avec le texte tapé.
                const line = state.doc.lineAt(value.pos).number;
                const badge = find(state).find((b) => state.doc.lineAt(b.pos).number === line);
                if (!badge?.tooltip) return null;
                return {
                    pos: value.pos,
                    above: false,
                    create: (view) => {
                        const dom = document.createElement("div");
                        dom.className = TOOLTIP_CLASS;
                        dom.id = TOOLTIP_ID;
                        dom.setAttribute("role", "tooltip");
                        dom.append(badge.tooltip(view, value.pos));
                        return { dom };
                    },
                };
            }),
    });

    const build = (state) =>
        Decoration.set(
            find(state).map((badge) => Decoration.widget({ widget: new BadgeWidget(badge, setOpen, open), side: 1 }).range(badge.pos)),
            true,
        );
    const plugin = ViewPlugin.fromClass(
        class {
            constructor(view) {
                this.decorations = build(view.state);
            }

            update(update) {
                if (update.docChanged || syntaxTree(update.startState) !== syntaxTree(update.state)) {
                    this.decorations = build(update.state);
                }
            }
        },
        { decorations: (plugin) => plugin.decorations },
    );
    return [open, plugin, previewTooltipTheme];
}
