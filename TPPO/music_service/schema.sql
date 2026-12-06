PRAGMA foreign_keys = ON;
BEGIN;
CREATE TABLE users (
    user_code TEXT PRIMARY KEY NOT NULL
        CHECK (length(user_code) BETWEEN 1 AND 32
            AND length(trim(user_code)) > 0),
    role TEXT NOT NULL DEFAULT 'user'
        CHECK (role IN ('user', 'employee'))
) STRICT;
CREATE TABLE genres (
    genre_id INTEGER PRIMARY KEY CHECK (genre_id > 0),
    name TEXT NOT NULL UNIQUE
        CHECK (length(name) BETWEEN 1 AND 80
            AND length(trim(name)) > 0)
) STRICT;
CREATE TABLE tracks (
    track_id INTEGER PRIMARY KEY CHECK (track_id > 0),
    title TEXT NOT NULL
        CHECK (length(title) BETWEEN 1 AND 200
            AND length(trim(title)) > 0),
    artist TEXT NOT NULL
        CHECK (length(artist) BETWEEN 1 AND 200
            AND length(trim(artist)) > 0),
    genre_id INTEGER NOT NULL
        REFERENCES genres(genre_id) ON DELETE RESTRICT
) STRICT;
CREATE TABLE requests (
    request_id INTEGER PRIMARY KEY CHECK (request_id > 0),
    user_code TEXT NOT NULL
        REFERENCES users(user_code) ON DELETE RESTRICT,
    genre_id INTEGER REFERENCES genres(genre_id)
        ON DELETE RESTRICT,
    submitted_genre TEXT NOT NULL,
    created_at TEXT NOT NULL
        DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now'))
        CHECK (length(created_at) = 19
            AND julianday(created_at) IS NOT NULL
            AND strftime('%Y-%m-%d %H:%M:%S', created_at)
                = created_at),
    status TEXT NOT NULL DEFAULT 'accepted'
        CHECK (status IN ('accepted', 'processing',
                          'completed', 'rejected')),
    error_reason TEXT,
    CHECK (status = 'rejected' OR genre_id IS NOT NULL),
    CHECK ((status = 'rejected' AND error_reason IS NOT NULL
            AND length(trim(error_reason)) > 0)
        OR (status <> 'rejected' AND error_reason IS NULL))
) STRICT;
CREATE TABLE selection_items (
    request_id INTEGER NOT NULL
        REFERENCES requests(request_id) ON DELETE RESTRICT,
    track_id INTEGER NOT NULL
        REFERENCES tracks(track_id) ON DELETE RESTRICT,
    position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 10),
    PRIMARY KEY (request_id, track_id),
    UNIQUE (request_id, position)
) STRICT;
CREATE INDEX ix_tracks_genre ON tracks(genre_id);
CREATE INDEX ix_requests_created ON requests(created_at);
CREATE INDEX ix_requests_user ON requests(user_code);
CREATE INDEX ix_requests_genre ON requests(genre_id);
CREATE INDEX ix_items_track ON selection_items(track_id);
CREATE TRIGGER selection_insert_guard
BEFORE INSERT ON selection_items
BEGIN
    SELECT RAISE(ABORT, 'Selection genre or status mismatch')
    WHERE NOT EXISTS (
        SELECT 1 FROM requests r JOIN tracks t
            ON t.genre_id = r.genre_id
        WHERE r.request_id = NEW.request_id
          AND t.track_id = NEW.track_id
          AND r.status = 'processing'
    );
END;
CREATE TRIGGER selection_update_guard
BEFORE UPDATE ON selection_items
BEGIN
    SELECT RAISE(ABORT, 'Selection genre or status mismatch')
    WHERE NOT EXISTS (
        SELECT 1 FROM requests r JOIN tracks t
            ON t.genre_id = r.genre_id
        WHERE r.request_id = NEW.request_id
          AND t.track_id = NEW.track_id
          AND r.status = 'processing'
    );
END;
COMMIT;
