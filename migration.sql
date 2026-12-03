CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> c0109b8271e3

CREATE TABLE users (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    email VARCHAR(255) NOT NULL, 
    name VARCHAR(100) NOT NULL, 
    hashed_password VARCHAR(255) NOT NULL, 
    is_active BOOL NOT NULL, 
    created_at DATETIME NOT NULL DEFAULT (now()), 
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE notes (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    title VARCHAR(200) NOT NULL, 
    content TEXT NOT NULL, 
    is_pinned BOOL NOT NULL, 
    user_id INTEGER NOT NULL, 
    created_at DATETIME NOT NULL DEFAULT (now()), 
    updated_at DATETIME NOT NULL DEFAULT (now()), 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notes_user_id ON notes (user_id);

CREATE TABLE tags (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    name VARCHAR(50) NOT NULL, 
    user_id INTEGER NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_tags_user_name UNIQUE (user_id, name)
);

CREATE INDEX ix_tags_user_id ON tags (user_id);

CREATE TABLE note_tags (
    note_id INTEGER NOT NULL, 
    tag_id INTEGER NOT NULL, 
    PRIMARY KEY (note_id, tag_id), 
    FOREIGN KEY(note_id) REFERENCES notes (id) ON DELETE CASCADE, 
    FOREIGN KEY(tag_id) REFERENCES tags (id) ON DELETE CASCADE
);

INSERT INTO alembic_version (version_num) VALUES ('c0109b8271e3');

-- Running upgrade c0109b8271e3 -> 7e1c460e3bf8

ALTER TABLE users ADD COLUMN bio VARCHAR(255) NOT NULL;

UPDATE alembic_version SET version_num='7e1c460e3bf8' WHERE alembic_version.version_num = 'c0109b8271e3';

