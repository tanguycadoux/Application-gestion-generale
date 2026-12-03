"""Aide des tests : garder la version importée d'une note (#115, #134)."""

import base64

from django.urls import reverse

from note_taking.models import Note


def keep_imported(client, note: Note, body: str, version: str = "", **headers):
    """Envoie le choix « Garder la version importée » pour `note`, comme le
    formulaire du compte rendu d'import ; `version` par défaut : celle en base."""
    note.refresh_from_db()
    return client.post(
        reverse("note_taking:keep_imported_version", args=[note.date]),
        {
            "body": base64.b64encode(body.encode()).decode(),
            "version": version or note.updated.isoformat(),
        },
        headers=headers,
    )
