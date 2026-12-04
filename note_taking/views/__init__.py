"""Vues de `note_taking`, par domaine (#190).

- `notes` : pages des notes (accueil, tableau, note, création, édition, suppression) ;
- `capture` : capture rapide dans la note du jour (#386) ;
- `search` : page de recherche ;
- `saved_searches` : recherches enregistrées (#203) ;
- `transfer` : import et export ;
- `images` : pages et actions des images ;
- `debug` : pages de développement (#235) ;
- `project_renames` : bilan d'un titre de projet renommé dans une note (#170) ;
- `regroup` : regroupement des titres répétés d'une note (#315) ;
- `common` : aides partagées (nom d'une note, avertissements, page suivante).

Tout est réexporté ici : `urls.py` écrit `views.NoteDetail`.
"""

from .capture import quick_capture
from .debug import debug_note_json, note_json
from .images import (
    ImageDetail,
    ImageList,
    delete_image,
    delete_unused_images,
    download_image,
    image_capture,
    image_suggestions,
    import_images,
    rename_image,
)
from .notes import (
    NoteDetail,
    NoteList,
    delete_note,
    edit_note,
    index,
    new_note,
    note_by_id,
    note_suggestions,
    note_today,
)
from .project_renames import project_rename_review
from .regroup import regroup_review
from .saved_searches import (
    create_saved_search,
    delete_saved_search,
    rename_saved_search,
)
from .search import notes_search
from .transfer import (
    export_note,
    export_notes,
    import_files,
    import_note_file,
    keep_imported_version,
)

__all__ = [
    "ImageDetail",
    "ImageList",
    "NoteDetail",
    "NoteList",
    "create_saved_search",
    "debug_note_json",
    "delete_image",
    "delete_unused_images",
    "download_image",
    "delete_note",
    "delete_saved_search",
    "edit_note",
    "export_note",
    "export_notes",
    "image_capture",
    "image_suggestions",
    "import_images",
    "import_files",
    "import_note_file",
    "keep_imported_version",
    "index",
    "new_note",
    "note_by_id",
    "note_json",
    "note_suggestions",
    "note_today",
    "notes_search",
    "project_rename_review",
    "quick_capture",
    "regroup_review",
    "rename_image",
    "rename_saved_search",
]
