import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from app.models import DailyReport, User
from app.catalog import active_genre_ids, tracks_by_genre

MOSCOW = timezone(timedelta(hours=3))


class Repository:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        connection.create_collation('UNICODE_NOCASE', self.compare_titles)
        try:
            yield connection
        finally:
            connection.close()

    @staticmethod
    def compare_titles(left: str, right: str) -> int:
        left, right = left.casefold(), right.casefold()
        return (left > right) - (left < right)

    def get_user(self, code: str):
        with self.connect() as connection:
            row = connection.execute('SELECT * FROM users WHERE user_code=?', (code,)).fetchone()
        return User(row['user_code'], row['role']) if row else None

    def genres(self):
        with self.connect() as connection:
            ids = active_genre_ids()
            placeholders = ','.join('?' for _ in ids)
            rows = [dict(row) for row in connection.execute(f'SELECT * FROM genres WHERE genre_id IN ({placeholders}) ORDER BY name COLLATE UNICODE_NOCASE', ids)]
            for row in rows:
                row['track_count'] = len(tracks_by_genre()[row['genre_id']])
            return rows

    def genre_exists(self, genre_id: int) -> bool:
        if genre_id not in active_genre_ids():
            return False
        with self.connect() as connection:
            return connection.execute('SELECT 1 FROM genres WHERE genre_id=?', (genre_id,)).fetchone() is not None

    def catalog_count(self) -> int:
        ids = [track_id for group in tracks_by_genre().values() for track_id in group]
        total = 0
        with self.connect() as connection:
            for offset in range(0, len(ids), 800):
                batch = ids[offset:offset+800]
                placeholders = ','.join('?' for _ in batch)
                total += connection.execute(f'SELECT count(*) FROM tracks WHERE track_id IN ({placeholders})', batch).fetchone()[0]
        return total

    def create_request(self, user_code, genre_id, submitted, created_at, error):
        status = 'rejected' if error else 'accepted'
        with self.connect() as connection:
            with connection:
                cursor = connection.execute('''INSERT INTO requests
                    (user_code,genre_id,submitted_genre,created_at,status,error_reason)
                    VALUES (?,?,?,?,?,?)''', (user_code, genre_id, submitted, created_at, status, error))
                return cursor.lastrowid

    def start_request(self, request_id):
        with self.connect() as connection:
            with connection:
                connection.execute("UPDATE requests SET status='processing' WHERE request_id=? AND status='accepted'", (request_id,))

    def find_tracks(self, genre_id):
        ids = tracks_by_genre().get(genre_id, ())
        if not ids:
            return []
        placeholders = ','.join('?' for _ in ids)
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(f'''SELECT track_id,title,artist FROM tracks
                WHERE genre_id=? AND track_id IN ({placeholders}) ORDER BY RANDOM() LIMIT 10''', (genre_id, *ids))]

    def save_result(self, request_id, tracks):
        with self.connect() as connection:
            with connection:
                connection.execute('BEGIN IMMEDIATE')
                row = connection.execute('SELECT status FROM requests WHERE request_id=?', (request_id,)).fetchone()
                if row is None or row['status'] != 'processing':
                    raise ValueError('Заявка не ожидает сохранения')
                connection.execute('DELETE FROM selection_items WHERE request_id=?', (request_id,))
                for position, track in enumerate(tracks, 1):
                    connection.execute('INSERT INTO selection_items VALUES (?,?,?)', (request_id, track['track_id'], position))
                connection.execute("UPDATE requests SET status='completed' WHERE request_id=?", (request_id,))

    def get_request(self, request_id, user_code):
        with self.connect() as connection:
            row = connection.execute('''SELECT r.*,g.name AS genre_name FROM requests r
                LEFT JOIN genres g ON g.genre_id=r.genre_id
                WHERE r.request_id=? AND r.user_code=?''', (request_id, user_code)).fetchone()
            if row is None:
                return None
            result = dict(row)
            result['tracks'] = [dict(track) for track in connection.execute('''SELECT s.position,t.track_id,t.title,t.artist
                FROM selection_items s JOIN tracks t ON t.track_id=s.track_id
                WHERE s.request_id=? ORDER BY s.position''', (request_id,))]
            return result

    def own_requests(self, user_code):
        with self.connect() as connection:
            return [dict(row) for row in connection.execute('''SELECT r.request_id,r.created_at,r.status,g.name AS genre_name
                FROM requests r LEFT JOIN genres g ON g.genre_id=r.genre_id
                WHERE r.user_code=? ORDER BY r.request_id DESC LIMIT 50''', (user_code,))]

    def daily_report(self, moment: datetime) -> DailyReport:
        local = moment.astimezone(MOSCOW)
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        boundaries = (start.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
                      end.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'))
        with self.connect() as connection:
            row = connection.execute('''SELECT count(*) AS n,
                coalesce(sum(CASE WHEN r.status='completed' AND NOT EXISTS
                    (SELECT 1 FROM selection_items s WHERE s.request_id=r.request_id)
                    THEN 1 ELSE 0 END),0) AS e
                FROM requests r WHERE r.created_at>=? AND r.created_at<?
                AND r.status IN ('completed','rejected')''', boundaries).fetchone()
        return DailyReport(local.date().isoformat(), row['n'], row['e'])

    def backup(self, directory: Path, moment: datetime) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / (moment.astimezone(MOSCOW).strftime('%Y-%m-%d') + '.sqlite3')
        if destination.exists():
            return destination
        temporary = destination.with_suffix('.tmp')
        with self.connect() as source:
            target = sqlite3.connect(temporary)
            try:
                source.backup(target)
            finally:
                target.close()
        temporary.replace(destination)
        return destination
