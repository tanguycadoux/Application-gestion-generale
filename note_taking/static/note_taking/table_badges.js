// Pastille d'un tableau (#522) : en fin de sa ligne d'en-tête, elle ouvre sa fenêtre
// d'édition (#436), comme « Tableau › Éditer le tableau… » du clic droit. Le widget est
// celui des formules (badges.js, #521). Les tableaux sont ceux que le formatage
// reconnaît (`findTables`) : aucun dans un bloc de code ; une légende fait partie du
// même tableau, qui n'a donc qu'une pastille.
import { badges } from "./badges.js";
import { findTables } from "./tables.js";

/** Les pastilles des tableaux ; `edit(view, pos, button)` ouvre la fenêtre. */
export function tableBadges(edit) {
    return badges((state) =>
        findTables(state).map((table) => ({
            pos: state.doc.lineAt(table.from).to,
            key: `table-${table.from}`,
            icon: "badge-icon-table",
            label: "Éditer le tableau",
            error: false,
            run: edit,
        })),
    );
}
