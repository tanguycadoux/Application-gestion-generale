// Page des images. Coller (Ctrl+V) une image l'importe sous un nom généré (#196), puis la
// page se recharge pour la montrer ; les messages (succès ou refus) viennent du serveur,
// qui les laisse pour le rechargement. Déposer des fichiers sur la page les importe sous
// leur nom, par le formulaire d'import et son compte rendu (#321).
import { imageFiles, uploadCapture } from "./capture.js";

const root = document.getElementById("image-capture");
const form = document.getElementById("images-import");
const input = document.getElementById("import_images");
const zone = document.getElementById("image-drop-zone");

async function importCaptures(files) {
    for (const file of files) {
        try {
            await uploadCapture(root.dataset.captureUrl, file, root.dataset.csrf, { notify: true });
        } catch (error) {
            // Un refus est déjà noté par le serveur pour le rechargement ; une panne
            // réseau n'a pas de message : on l'affiche et on ne recharge pas.
            if (error.network) {
                window.Toast?.show(error.message, "error");
                return;
            }
        }
    }
    window.location.reload();
}

const carriesFiles = (event) => [...(event.dataTransfer?.types ?? [])].includes("Files");

if (root) {
    document.addEventListener("paste", (event) => {
        const files = imageFiles(event.clipboardData);
        if (!files.length) return;
        event.preventDefault();
        importCaptures(files);
    });
}

if (form && input && zone) {
    // `dragenter` et `dragleave` arrivent aussi pour chaque élément survolé : la zone
    // reste visible tant que le compte d'entrées n'est pas revenu à zéro.
    let depth = 0;
    const show = (visible) => {
        zone.hidden = !visible;
    };
    document.addEventListener("dragenter", (event) => {
        if (!carriesFiles(event)) return;
        depth += 1;
        show(true);
    });
    document.addEventListener("dragleave", (event) => {
        if (!carriesFiles(event)) return;
        depth = Math.max(0, depth - 1);
        if (depth === 0) show(false);
    });
    // Sans cela, le navigateur ouvre le fichier déposé à la place de la page.
    document.addEventListener("dragover", (event) => {
        if (carriesFiles(event)) event.preventDefault();
    });
    document.addEventListener("drop", (event) => {
        if (!carriesFiles(event)) return;
        event.preventDefault();
        depth = 0;
        show(false);
        const files = event.dataTransfer.files;
        if (!files.length) return;
        // Tous les fichiers, images ou non : un refus s'affiche, avec sa raison, au
        // compte rendu.
        input.files = files;
        form.requestSubmit();
    });
}
