from django.conf import settings
from django.urls import path

from core import converters  # noqa: F401  (le convertisseur `date`)

from . import views

app_name = "note_taking"

# Une note s'adresse par sa date (#273) ; l'adresse par id redirige.
urlpatterns = [
    path("notes/", views.index, name="index"),
    path("notes/list/", views.NoteList.as_view(), name="notes_list"),
    path("notes/search/", views.notes_search, name="notes_search"),
    path(
        "notes/search/saved/",
        views.create_saved_search,
        name="saved_search_create",
    ),
    path(
        "notes/search/saved/<int:pk>/rename/",
        views.rename_saved_search,
        name="saved_search_rename",
    ),
    path(
        "notes/search/saved/<int:pk>/delete/",
        views.delete_saved_search,
        name="saved_search_delete",
    ),
    path("notes/export/", views.export_notes, name="export_notes"),
    path("notes/import/", views.import_files, name="import_files"),
    path("notes/new/", views.new_note, name="new_note"),
    path("notes/today/", views.note_today, name="note_today"),
    path("notes/capture/", views.quick_capture, name="quick_capture"),
    path("notes/suggestions/", views.note_suggestions, name="note_suggestions"),
    path("notes/<date:note_date>/", views.NoteDetail.as_view(), name="note_detail"),
    path("notes/<date:note_date>/export/", views.export_note, name="export_note"),
    path(
        "notes/<date:note_date>/imported-version/",
        views.keep_imported_version,
        name="keep_imported_version",
    ),
    path("notes/<date:note_date>/edit/", views.edit_note, name="edit_note"),
    path(
        "notes/<date:note_date>/project-rename/",
        views.project_rename_review,
        name="project_rename_review",
    ),
    path(
        "notes/<date:note_date>/regroup/",
        views.regroup_review,
        name="regroup_review",
    ),
    path("notes/<date:note_date>/delete/", views.delete_note, name="delete_note"),
    path(
        "notes/<date:note_date>/import/",
        views.import_note_file,
        name="import_note_file",
    ),
    path("notes/<int:pk>/", views.note_by_id, name="note_by_id"),
    path("notes/<int:pk>/<slug:action>/", views.note_by_id, name="note_by_id_action"),
    path("note_taking/note/<int:pk>/", views.note_by_id),
    path("note_taking/note/<int:pk>/<slug:action>/", views.note_by_id),
    path("images/", views.ImageList.as_view(), name="images_list"),
    path("images/capture/", views.image_capture, name="image_capture"),
    path("images/import/", views.import_images, name="import_images"),
    path("images/suggestions/", views.image_suggestions, name="image_suggestions"),
    path("images/<int:pk>/", views.ImageDetail.as_view(), name="image_detail"),
    path("images/<int:pk>/delete/", views.delete_image, name="delete_image"),
    path("images/<int:pk>/rename/", views.rename_image, name="rename_image"),
    path("images/<int:pk>/download/", views.download_image, name="download_image"),
    path(
        "images/delete-unused/",
        views.delete_unused_images,
        name="delete_unused_images",
    ),
]

# Pages de développement (#235) : sans `DEBUG`, l'adresse n'existe pas.
if settings.DEBUG:
    urlpatterns += [
        path("debug/notes/json/", views.debug_note_json, name="debug_note_json"),
        path("debug/notes/<date:note_date>/json/", views.note_json, name="note_json"),
    ]
