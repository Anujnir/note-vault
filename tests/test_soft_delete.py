from collections.abc import Iterator
import os

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import Session, sessionmaker

os.environ["JWT_SECRET"] = "test-only-secret"

from app.core.deps import get_current_user
from app.database import Base, get_db
from app.main import app
from app.models import Note, User


class PytestDatabaseConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    test_database_url: str


@pytest.fixture
def db() -> Iterator[Session]:
    config = PytestDatabaseConfig()
    development_url = make_url(config.database_url)
    test_url = make_url(config.test_database_url)
    if test_url.get_backend_name() != "mysql":
        pytest.fail("TEST_DATABASE_URL must point to a dedicated MySQL test database")
    if test_url.database == development_url.database:
        pytest.fail("TEST_DATABASE_URL must not point to the development database")

    engine = create_engine(test_url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def users(db: Session) -> tuple[User, User]:
    user_a = User(
        email="a@example.com",
        name="User A",
        hashed_password="not-used",
        is_active=True,
    )
    user_b = User(
        email="b@example.com",
        name="User B",
        hashed_password="not-used",
        is_active=True,
    )
    db.add_all([user_a, user_b])
    db.commit()
    db.refresh(user_a)
    db.refresh(user_b)
    return user_a, user_b


@pytest.fixture
def client(db: Session, users: tuple[User, User]) -> Iterator[TestClient]:
    current_user = users[0]

    def override_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: current_user
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def create_note(db: Session, user: User, title: str = "Test note") -> Note:
    note = Note(title=title, content="Content", is_pinned=False, user_id=user.id)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def test_delete_hides_note_and_adds_it_to_trash(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    note = create_note(db, users[0])

    response = client.delete(f"/notes/{note.id}")
    assert response.status_code == 204
    assert client.get("/notes").json() == []
    assert client.get(f"/notes/{note.id}").status_code == 404

    trash = client.get("/notes/trash")
    assert trash.status_code == 200
    assert trash.json()[0]["id"] == note.id
    assert trash.json()[0]["deleted_at"] is not None


def test_restore_returns_note_to_active_list(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    note = create_note(db, users[0])
    assert client.delete(f"/notes/{note.id}").status_code == 204

    response = client.post(f"/notes/{note.id}/restore")
    assert response.status_code == 200
    assert client.get("/notes").json()[0]["id"] == note.id
    assert client.get("/notes/trash").json() == []


def test_restoring_active_note_returns_409(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    note = create_note(db, users[0])
    assert client.post(f"/notes/{note.id}/restore").status_code == 409


def test_permanently_deleting_active_note_returns_409(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    note = create_note(db, users[0])
    assert client.delete(f"/notes/{note.id}/permanent").status_code == 409


def test_permanently_delete_trashed_note_removes_database_row(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    note = create_note(db, users[0])
    assert client.delete(f"/notes/{note.id}").status_code == 204

    assert client.delete(f"/notes/{note.id}/permanent").status_code == 204
    assert client.get("/notes/trash").json() == []
    assert db.get(Note, note.id) is None


def test_user_cannot_access_another_users_trashed_note(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    user_a, user_b = users
    note = create_note(db, user_a)
    assert client.delete(f"/notes/{note.id}").status_code == 204

    app.dependency_overrides[get_current_user] = lambda: user_b
    assert client.get("/notes/trash").json() == []
    assert client.post(f"/notes/{note.id}/restore").status_code == 404
    assert client.delete(f"/notes/{note.id}/permanent").status_code == 404


def test_already_deleted_note_returns_404(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    note = create_note(db, users[0])
    assert client.delete(f"/notes/{note.id}").status_code == 204
    assert client.delete(f"/notes/{note.id}").status_code == 404


def test_empty_trash_preserves_active_notes(
    client: TestClient, db: Session, users: tuple[User, User]
) -> None:
    trashed = create_note(db, users[0], "Trashed")
    active = create_note(db, users[0], "Active")
    assert client.delete(f"/notes/{trashed.id}").status_code == 204

    assert client.delete("/notes/trash").status_code == 204
    assert db.get(Note, trashed.id) is None
    assert db.get(Note, active.id) is not None
