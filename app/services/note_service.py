from datetime import datetime, timezone, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select
 
 
from app.models import Note, User
from app.schemas import NoteCreate, NoteUpdate
 
 
def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _active_notes_statement() -> Select[tuple[Note]]:
    return select(Note).where(Note.deleted_at.is_(None))


def get_owned_note(db: Session, user: User, note_id: int) -> Note:
    note = db.get(Note, note_id)
    if note is None or note.user_id != user.id or note.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return note


def get_owned_note_including_deleted(db: Session, user: User, note_id: int) -> Note:
    note = db.get(Note, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return note
 
 
def list_notes(db: Session, user: User) -> list[Note]:
    stmt = (
        _active_notes_statement()
        .where(Note.user_id == user.id)
        .order_by(Note.is_pinned.desc(), Note.updated_at.desc())
    )
    return list[Note](db.scalars(stmt))


def list_trash(db: Session, user: User) -> list[Note]:
    stmt = (
        select(Note)
        .where(Note.user_id == user.id, Note.deleted_at.is_not(None))
        .order_by(Note.deleted_at.desc())
    )
    return list(db.scalars(stmt))
 
 
def create_note(db: Session, user: User, payload: NoteCreate) -> Note:
    note = Note(**payload.model_dump(), user_id= user.id)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note

def update_note(db: Session, user: User, note_id: int, payload: NoteUpdate) -> Note:
    note = get_owned_note(db, user, note_id)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(note, field, value)
   
    db.commit()
    db.refresh(note)
    return note
   
 
def delete_note(db: Session, user: User, note_id: int) -> None:
    note = get_owned_note(db, user, note_id)
    note.deleted_at = _utc_now()
    db.commit()


def restore_note(db: Session, user: User, note_id: int) -> Note:
    note = get_owned_note_including_deleted(db, user, note_id)
    if note.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Note is not in the trash",
        )
    note.deleted_at = None
    db.commit()
    db.refresh(note)
    return note


def permanently_delete_note(db: Session, user: User, note_id: int) -> None:
    note = get_owned_note_including_deleted(db, user, note_id)
    if note.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Note is still active",
        )
    db.delete(note)
    db.commit()


def empty_trash(db: Session, user: User) -> None:
    stmt = select(Note).where(
        Note.user_id == user.id,
        Note.deleted_at.is_not(None),
    )
    for note in db.scalars(stmt):
        db.delete(note)
    db.commit()


def purge_old_trash(db: Session, user: User, days: int = 30) -> None:
    cutoff = _utc_now() - timedelta(days=days)
    stmt = select(Note).where(
        Note.user_id == user.id,
        Note.deleted_at.is_not(None),
        Note.deleted_at < cutoff,
    )
    for note in db.scalars(stmt):
        db.delete(note)
    db.commit()