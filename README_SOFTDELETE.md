# Soft-delete notes

## Design

Notes now have a nullable, indexed `deleted_at` column. `NULL` means active; a UTC timestamp
means the note is in the trash. The migration is additive and leaves existing notes active.
Deleting a note only sets `deleted_at`; restore clears it; permanent delete and "empty trash"
remove only trashed rows owned by the current user.

The active-note condition (`deleted_at IS NULL`) is centralized in `note_service.py` through
the `_active_notes_statement()` helper and the active owned-note lookup. Trash and restore
use separate lookups that include trashed rows, always with the user's ownership check.

## Leak points

The `User.notes` and `Tag.notes` SQLAlchemy relationships do not automatically enforce
`deleted_at IS NULL`, so iterating those relationships could expose trashed notes.
Those relationships are not used by the API; all note reads go through the service's explicit
active/trash filters. This README documents that relationship behavior. The bonus endpoint
`DELETE /notes/trash/purge-old` permanently purges the authenticated user's trashed notes
older than 30 days.

## Usage

- `DELETE /notes/{id}`: move a note to trash.
- `GET /notes/trash`: list trashed notes, newest deletion first.
- `POST /notes/{id}/restore`: restore a trashed note.
- `DELETE /notes/{id}/permanent`: permanently delete a trashed note.
- `DELETE /notes/trash`: permanently empty the user's trash.

Run migrations with `uv run alembic upgrade head`; downgrade one revision with
`uv run alembic downgrade -1`.
