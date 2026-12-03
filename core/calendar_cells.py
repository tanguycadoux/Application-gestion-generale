"""Classes Tailwind des cases du calendrier mensuel (#88, #167), communes aux apps.

La grille est dans core/month_calendar.py ; les balises `{% calendar_cell_classes %}`
et `{% calendar_number_classes %}` de `{% load ui %}` (core/templatetags/ui.py)
les appellent depuis le gabarit de case de chaque app.
"""


def calendar_cell_classes(day, inactive: bool = False, clickable: bool = True) -> str:
    """Classes d'une case du calendrier mensuel (#88, #167), communes aux apps.

    `inactive` : jour sans action possible (pointillés) ; `clickable` : la case
    entière est un lien (fond au survol).

    La case garde sa hauteur naturelle (au moins `min-h-24`) : une case qui déborde
    agrandit sa semaine. Son cadre (bordure, fond, anneau du jour) est tracé par
    `::before` sur toute la cellule, bloc de référence (`relative isolate`, dans
    le composant) : les cases d'une semaine ont ainsi toutes la hauteur de la plus
    haute. `height: 100%` sur la case ne marche pas dans les deux moteurs : dans
    une cellule de hauteur fixée, Firefox s'arrête à cette hauteur et coupe
    « + N autres » (#512). Une case lien étend sa zone cliquable de même, par
    `::after`.
    """
    classes = [
        "group flex min-h-24 min-w-0 flex-col gap-1 p-1.5",
        "before:absolute before:inset-0 before:-z-10 before:rounded-lg before:border",
    ]
    if inactive:
        classes.append(
            "cursor-not-allowed before:border-dashed before:border-slate-300"
        )
        classes.append(
            "before:bg-slate-100" if day.is_weekend else "before:bg-transparent"
        )
    else:
        classes.append("before:border-slate-200")
        if clickable:
            classes.append(
                "after:absolute after:inset-0 hover:before:bg-blue-50"
                " focus-visible:outline-hidden focus-visible:before:outline-2"
                " focus-visible:before:outline-offset-2 focus-visible:before:outline-blue-700"
            )
        classes.append("before:bg-slate-100" if day.is_weekend else "before:bg-white")
    if not day.in_month:
        classes.append("opacity-40")
    if day.is_today:
        classes.append("before:ring-2 before:ring-blue-500")
    return " ".join(classes)


def calendar_number_classes(day, inactive: bool = False) -> str:
    """Classes du numéro d'un jour dans sa case."""
    if day.is_today:
        return "text-sm font-bold text-blue-800"
    if inactive:
        return "text-sm text-slate-300"
    if day.is_weekend:
        return "text-sm text-slate-400"
    return "text-sm text-slate-600"
