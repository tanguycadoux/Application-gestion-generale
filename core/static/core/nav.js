// Menu commun replié en icônes (#232). L'état est retenu dans localStorage ; s'il est
// indisponible (navigation privée, stockage bloqué), le menu marche, sans mémoire.
//
// Sous 640 px (`sm` de Tailwind, #513), le menu sort du flux (data-drawer) et le
// contenu prend toute la largeur : le bouton de la barre de page l'ouvre par-dessus
// (data-open). Échap le ferme et rend le focus au bouton ; un clic hors du menu
// ou un focus qui en sort le ferme aussi. Le repli en icônes n'y a pas cours.
//
// La hauteur de la barre de page (#544) est donnée à <main> (`--page-bar`) : ce qui
// colle sous elle (plan d'une note, filtres) s'y place, même quand elle passe sur
// deux lignes. Sans le script, la valeur du gabarit vaut une barre d'une ligne.
//
// Le script est chargé juste après le menu, sans defer : le repli et le panneau sont
// posés avant le premier affichage. La barre de page, qui vient après, est prise en
// main une fois la page lue.
const whenRead = (setUp) => {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", setUp);
    else setUp();
};

whenRead(() => {
    const main = document.getElementById("contenu");
    const bar = main?.querySelector("[data-page-bar]");
    if (!bar) return;
    new ResizeObserver(() => {
        main.style.setProperty("--page-bar", `${bar.offsetHeight}px`);
    }).observe(bar);
});

(() => {
    const KEY = "main-nav-collapsed";
    const nav = document.getElementById("main-nav");
    const toggle = document.getElementById("nav-toggle");
    if (!nav || !toggle) return;
    const narrow = window.matchMedia("(width < 40rem)");

    const read = () => {
        try {
            return localStorage.getItem(KEY) === "1";
        } catch {
            return false;
        }
    };
    const write = (collapsed) => {
        try {
            localStorage.setItem(KEY, collapsed ? "1" : "0");
        } catch {
            // Pas de mémoire : l'état ne survit pas à la page.
        }
    };
    const apply = (collapsed) => {
        nav.toggleAttribute("data-collapsed", collapsed);
        const label = collapsed ? "Déplier le menu" : "Replier le menu";
        toggle.setAttribute("aria-expanded", String(!collapsed));
        toggle.setAttribute("aria-label", label);
        toggle.title = label;
    };

    toggle.hidden = false;
    apply(read() && !narrow.matches);
    toggle.addEventListener("click", () => {
        const collapsed = !nav.hasAttribute("data-collapsed");
        apply(collapsed);
        write(collapsed);
    });

    nav.setAttribute("data-drawer", "");
    whenRead(() => {
        const opener = document.getElementById("nav-open");
        if (!opener) {
            nav.removeAttribute("data-drawer");
            return;
        }
        const isOpen = () => nav.hasAttribute("data-open");
        const setOpen = (open) => {
            nav.toggleAttribute("data-open", open);
            const label = open ? "Fermer le menu" : "Ouvrir le menu";
            opener.setAttribute("aria-expanded", String(open));
            opener.setAttribute("aria-label", label);
            opener.title = label;
        };

        opener.hidden = false;
        opener.addEventListener("click", () => {
            setOpen(!isOpen());
            if (isOpen()) nav.querySelector("a, button")?.focus();
        });
        document.addEventListener("keydown", (event) => {
            if (event.key !== "Escape" || !isOpen() || !narrow.matches) return;
            setOpen(false);
            opener.focus();
        });
        document.addEventListener("click", (event) => {
            if (isOpen() && !nav.contains(event.target) && !opener.contains(event.target)) {
                setOpen(false);
            }
        });
        nav.addEventListener("focusout", (event) => {
            const next = event.relatedTarget;
            if (narrow.matches && next && !nav.contains(next) && next !== opener) setOpen(false);
        });
        // Passage à un grand écran : le menu reprend sa place et son repli retenu.
        narrow.addEventListener("change", () => {
            setOpen(false);
            apply(read() && !narrow.matches);
        });
    });
})();
