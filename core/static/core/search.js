// Ctrl+K, ⌘K sur un Mac, met le curseur dans la barre de recherche du menu (#202, #543).
// Sur la page de recherche, il va à sa propre zone de texte (`data-search-page`). Menu
// replié, il le déplie ; sur petit écran, il ouvre le menu (#542). La loupe de la barre
// de page (`data-search-open`, petit écran) fait de même ; sans script, elle mène à la
// page de recherche.
(() => {
    const mac = /Mac|iPhone|iPad/.test(navigator.platform);
    if (mac) {
        for (const hint of document.querySelectorAll("[data-search-shortcut]")) {
            hint.textContent = "⌘ K";
        }
    }

    // offsetParent est nul pour un champ masqué.
    const visible = (selector) =>
        [...document.querySelectorAll(selector)].find((element) => element.offsetParent !== null);

    const nav = document.getElementById("main-nav");
    // Le champ du menu, après avoir déplié ou ouvert le menu qui le cache.
    function menuInput() {
        const input = document.querySelector("[data-search-input]");
        if (!input || !nav) return null;
        if (input.offsetParent === null) {
            const opener = document.getElementById("nav-open");
            const toggle = document.getElementById("nav-toggle");
            if (nav.hasAttribute("data-drawer") && opener && opener.offsetParent !== null) {
                if (!nav.hasAttribute("data-open")) opener.click();
            } else if (nav.hasAttribute("data-collapsed") && toggle) {
                toggle.click();
            }
        }
        return input.offsetParent === null ? null : input;
    }

    function focus(input) {
        input.focus();
        input.select();
    }

    document.addEventListener("keydown", (event) => {
        const modifier = mac ? event.metaKey : event.ctrlKey;
        if (event.key.toLowerCase() !== "k" || !modifier || event.altKey || event.shiftKey) {
            return;
        }
        const input = visible("[data-search-page]") || menuInput();
        if (input) {
            event.preventDefault();
            focus(input);
        }
    });

    // Sur la page de recherche, le champ du menu suit la requête en cours (#542).
    const menuField = document.querySelector("[data-search-input]");
    for (const field of document.querySelectorAll("[data-search-page]")) {
        field.addEventListener("input", () => {
            if (menuField) menuField.value = field.value;
        });
    }

    for (const link of document.querySelectorAll("[data-search-open]")) {
        link.addEventListener("click", (event) => {
            const input = menuInput();
            if (!input) return;
            event.preventDefault();
            // Le clic qui ouvre le menu ne doit pas le refermer aussitôt (clic hors du menu).
            event.stopPropagation();
            focus(input);
        });
    }
})();
