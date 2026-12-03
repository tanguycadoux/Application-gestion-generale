// Images d'une note agrandies, zoomées et téléchargées (#516).
//
// Une image en base du rendu (`.rendered-content img[data-image-id]`, posé par
// rendering/image_viewer.py) devient un bouton : clic, Entrée ou Espace l'ouvrent dans
// la fenêtre #image-viewer, ajustée à l'écran, avec sa légende. Dans la fenêtre :
// molette (centrée sur le pointeur), pincement, boutons + et −, « Ajuster » et
// « 100 % », double-clic pour passer de l'un à l'autre, glisser pour se déplacer ;
// ← et → pour l'image précédente ou suivante de la note, sans boucler ; Échap, le
// bouton × ou un clic sur le fond ferment, et le focus revient à l'image.
// Écouté sur le document : les résultats de recherche arrivent après le chargement.
(() => {
    "use strict";

    const dialog = document.getElementById("image-viewer");
    if (!dialog) return;
    const part = (name) => dialog.querySelector(`[data-viewer-${name}]`);
    const stage = part("stage");
    // L'image agrandie, créée ici : le gabarit ne peut pas avoir d'<img> sans adresse.
    const view = document.createElement("img");
    view.className = "absolute max-w-none";
    view.alt = "";
    view.draggable = false;
    view.dataset.viewerImage = "";
    stage.prepend(view);
    const level = part("level");
    const position = part("position");
    const caption = part("caption");
    const download = part("download");
    const previous = part("previous");
    const next = part("next");
    const zoomIn = part("zoom-in");
    const zoomOut = part("zoom-out");

    const MAX_SCALE = 8;
    const STEP = 1.25;
    const SELECTOR = ".rendered-content img[data-image-id]";

    let images = [];
    let index = 0;
    let trigger = null;
    // Taille réelle de l'image, échelle courante et « ajustée », position de son coin
    // haut gauche dans le fond.
    let natural = { width: 1, height: 1 };
    let scale = 1;
    let fit = 1;
    let x = 0;
    let y = 0;

    function legend(image) {
        return image.dataset.downloadName || image.alt || "";
    }

    function prepare(root) {
        for (const image of root.querySelectorAll(`${SELECTOR}:not([data-viewer-ready])`)) {
            // Une image dans un lien suit le lien.
            if (image.closest("a")) continue;
            image.dataset.viewerReady = "";
            image.tabIndex = 0;
            image.setAttribute("role", "button");
            const text = legend(image);
            image.setAttribute("aria-label", text ? `Agrandir l'image : ${text}` : "Agrandir l'image");
            image.classList.add("cursor-zoom-in");
        }
    }

    // La légende affichée : celle de la figure de l'image, ou de sa figure en colonnes.
    function captionOf(image) {
        const figure = image.closest("figure");
        const own = figure?.querySelector(":scope > figcaption");
        return own ? own.innerHTML : "";
    }

    function stageSize() {
        return { width: stage.clientWidth, height: stage.clientHeight };
    }

    function minScale() {
        return Math.min(fit, 1);
    }

    // De « ajusté » à 800 %, ou à quatre fois « ajusté » pour une image vectorielle
    // petite, qui s'ajuste déjà bien au-delà de sa taille.
    function maxScale() {
        return Math.max(MAX_SCALE, fit * 4);
    }

    function clamp() {
        const size = stageSize();
        const width = natural.width * scale;
        const height = natural.height * scale;
        x = width <= size.width ? (size.width - width) / 2 : Math.min(0, Math.max(size.width - width, x));
        y = height <= size.height ? (size.height - height) / 2 : Math.min(0, Math.max(size.height - height, y));
    }

    function render() {
        clamp();
        const width = natural.width * scale;
        const height = natural.height * scale;
        // Taille réelle plutôt qu'une transformation : une image vectorielle reste nette.
        view.style.width = `${width}px`;
        view.style.height = `${height}px`;
        view.style.left = `${x}px`;
        view.style.top = `${y}px`;
        const size = stageSize();
        const movable = width > size.width + 0.5 || height > size.height + 0.5;
        stage.classList.toggle("cursor-grab", movable);
        level.value = `${Math.round(scale * 100)} %`;
        zoomOut.disabled = scale <= minScale() + 1e-6;
        zoomIn.disabled = scale >= maxScale() - 1e-6;
    }

    // Change l'échelle en gardant immobile le point (cx, cy) du fond.
    function zoomTo(target, cx, cy) {
        const size = stageSize();
        const anchorX = cx ?? size.width / 2;
        const anchorY = cy ?? size.height / 2;
        const bounded = Math.min(maxScale(), Math.max(minScale(), target));
        x = anchorX - ((anchorX - x) * bounded) / scale;
        y = anchorY - ((anchorY - y) * bounded) / scale;
        scale = bounded;
        render();
    }

    function computeFit() {
        const size = stageSize();
        const vector = /\.svg(\?|$)/i.test(view.currentSrc || view.src);
        fit = Math.min(size.width / natural.width, size.height / natural.height);
        // Une image matricielle n'est pas agrandie au-delà de sa taille pour s'ajuster.
        if (!vector) fit = Math.min(fit, 1);
    }

    function fitToStage() {
        computeFit();
        scale = fit;
        render();
    }

    function atFit() {
        return Math.abs(scale - fit) < 1e-3;
    }

    function show() {
        const image = images[index];
        const size = stageSize();
        view.alt = image.alt;
        view.onload = () => {
            natural = {
                width: view.naturalWidth || size.width,
                height: view.naturalHeight || size.height,
            };
            fitToStage();
        };
        view.src = image.currentSrc || image.src;
        if (view.complete && view.naturalWidth) view.onload();
        caption.innerHTML = captionOf(image);
        caption.hidden = !caption.innerHTML.trim();
        const many = images.length > 1;
        position.textContent = many ? `${index + 1} / ${images.length}` : "";
        previous.disabled = !many || index === 0;
        next.disabled = !many || index === images.length - 1;
        const link = image.closest("[data-note-image]")?.querySelector("a[download]");
        download.hidden = !link;
        if (link) {
            download.href = link.href;
            download.setAttribute("aria-label", link.getAttribute("aria-label"));
        }
    }

    function go(step) {
        const target = index + step;
        if (target < 0 || target >= images.length) return;
        index = target;
        show();
    }

    function open(image) {
        const root = image.closest(".rendered-content") || document;
        images = [...root.querySelectorAll(`${SELECTOR}[data-viewer-ready]`)];
        index = Math.max(0, images.indexOf(image));
        trigger = image;
        dialog.showModal();
        show();
    }

    document.addEventListener("click", (event) => {
        const image = event.target.closest?.(`${SELECTOR}[data-viewer-ready]`);
        if (image) open(image);
    });
    document.addEventListener("keydown", (event) => {
        const image = event.target.closest?.(`${SELECTOR}[data-viewer-ready]`);
        if (!image || (event.key !== "Enter" && event.key !== " ")) return;
        event.preventDefault();
        open(image);
    });

    dialog.addEventListener("close", () => {
        view.removeAttribute("src");
        trigger?.focus();
    });
    part("close").addEventListener("click", () => dialog.close());
    previous.addEventListener("click", () => go(-1));
    next.addEventListener("click", () => go(1));
    zoomIn.addEventListener("click", () => zoomTo(scale * STEP));
    zoomOut.addEventListener("click", () => zoomTo(scale / STEP));
    part("fit").addEventListener("click", fitToStage);
    part("actual").addEventListener("click", () => zoomTo(1));

    dialog.addEventListener("keydown", (event) => {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        const actions = {
            ArrowLeft: () => go(-1),
            ArrowRight: () => go(1),
            "+": () => zoomTo(scale * STEP),
            "=": () => zoomTo(scale * STEP),
            "-": () => zoomTo(scale / STEP),
            0: fitToStage,
        };
        const action = actions[event.key];
        if (!action) return;
        event.preventDefault();
        action();
    });

    function point(event) {
        const box = stage.getBoundingClientRect();
        return { x: event.clientX - box.left, y: event.clientY - box.top };
    }

    stage.addEventListener(
        "wheel",
        (event) => {
            event.preventDefault();
            // Lignes ou pages (Firefox) ramenées à des pixels.
            const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? stageSize().height : 1;
            const at = point(event);
            zoomTo(scale * Math.exp(-event.deltaY * unit * 0.002), at.x, at.y);
        },
        { passive: false },
    );

    // Sur l'image : avec la capture du pointeur, la cible est toujours le fond.
    function onImage(event) {
        const box = view.getBoundingClientRect();
        return (
            event.clientX >= box.left &&
            event.clientX <= box.right &&
            event.clientY >= box.top &&
            event.clientY <= box.bottom
        );
    }

    stage.addEventListener("dblclick", (event) => {
        if (!onImage(event)) return;
        const at = point(event);
        // « Ajusté » et 100 % se confondent pour une image plus petite que l'écran :
        // le double-clic passe alors à 200 %.
        if (!atFit()) fitToStage();
        else zoomTo(Math.abs(fit - 1) < 1e-3 ? 2 : 1, at.x, at.y);
    });

    // Glisser (un pointeur) ou pincer (deux) ; un clic sans déplacement sur le fond ferme.
    const pointers = new Map();
    let moved = false;
    let pinch = 0;
    // Avec la capture, `pointerup` vise toujours le fond : la cible est celle d'origine.
    let pressedOnBackground = false;

    function distance() {
        const [a, b] = [...pointers.values()];
        return Math.hypot(a.x - b.x, a.y - b.y);
    }

    stage.addEventListener("pointerdown", (event) => {
        if (event.target.closest("button") || event.button !== 0) return;
        stage.setPointerCapture(event.pointerId);
        pointers.set(event.pointerId, point(event));
        if (pointers.size === 1) {
            moved = false;
            pressedOnBackground = event.target === stage && !onImage(event);
        }
        if (pointers.size === 2) pinch = distance();
    });
    stage.addEventListener("pointermove", (event) => {
        const last = pointers.get(event.pointerId);
        if (!last) return;
        const now = point(event);
        if (Math.hypot(now.x - last.x, now.y - last.y) > 2) moved = true;
        pointers.set(event.pointerId, now);
        if (pointers.size === 2) {
            const current = distance();
            const [a, b] = [...pointers.values()];
            if (pinch) zoomTo((scale * current) / pinch, (a.x + b.x) / 2, (a.y + b.y) / 2);
            pinch = current;
        } else if (pointers.size === 1) {
            x += now.x - last.x;
            y += now.y - last.y;
            render();
        }
    });
    function release(event) {
        if (!pointers.delete(event.pointerId)) return;
        if (pointers.size < 2) pinch = 0;
        if (event.type === "pointerup" && pointers.size === 0 && !moved && pressedOnBackground) {
            dialog.close();
        }
    }
    stage.addEventListener("pointerup", release);
    stage.addEventListener("pointercancel", release);

    window.addEventListener("resize", () => {
        if (!dialog.open) return;
        const wasFit = atFit();
        computeFit();
        if (wasFit) scale = fit;
        else scale = Math.max(scale, minScale());
        render();
    });

    prepare(document);
    document.addEventListener("htmx:load", (event) => prepare(event.target));
})();
