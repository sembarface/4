import json
from functools import lru_cache
from pathlib import Path
from app.config import ROOT


@lru_cache(maxsize=1)
def load_catalog():
    path = ROOT / 'resources' / 'catalog.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    if len(data['tracks']) < 1000:
        raise ValueError('В каталоге должно быть не менее 1000 записей')
    return data


def active_genre_ids():
    return tuple(genre['genre_id'] for genre in load_catalog()['genres'])


def install_catalog(connection):
    catalog = load_catalog()
    connection.execute('CREATE TEMP TABLE current_genres(id INTEGER PRIMARY KEY)')
    connection.execute('CREATE TEMP TABLE current_tracks(id INTEGER PRIMARY KEY)')
    connection.executemany('INSERT INTO current_genres VALUES (?)', [(g['genre_id'],) for g in catalog['genres']])
    connection.executemany('INSERT INTO current_tracks VALUES (?)', [(t['track_id'],) for t in catalog['tracks']])
    # Исторические результаты остаются неизменными; неиспользуемые старые записи удаляются.
    connection.execute('''DELETE FROM tracks WHERE track_id NOT IN (SELECT id FROM current_tracks)
        AND NOT EXISTS (SELECT 1 FROM selection_items s WHERE s.track_id=tracks.track_id)''')
    connection.execute('''DELETE FROM genres WHERE genre_id NOT IN (SELECT id FROM current_genres)
        AND NOT EXISTS (SELECT 1 FROM tracks t WHERE t.genre_id=genres.genre_id)
        AND NOT EXISTS (SELECT 1 FROM requests r WHERE r.genre_id=genres.genre_id)''')
    connection.executemany('INSERT OR IGNORE INTO genres VALUES (?,?)', [(g['genre_id'],g['name']) for g in catalog['genres']])
    for genre in catalog['genres']:
        row = connection.execute('SELECT name FROM genres WHERE genre_id=?', (genre['genre_id'],)).fetchone()
        if row is None or row[0] != genre['name']:
            raise ValueError('Конфликт кодов или названий жанров; требуется проверка базы')
    connection.executemany('INSERT OR IGNORE INTO tracks VALUES (?,?,?,?)',
        [(t['track_id'],t['title'],t['artist'],t['genre_id']) for t in catalog['tracks']])
    for track in catalog['tracks']:
        genre = connection.execute('SELECT genre_id FROM tracks WHERE track_id=?', (track['track_id'],)).fetchone()
        if genre[0] != track['genre_id']:
            raise ValueError('Конфликт кодов композиций')
    if connection.execute('PRAGMA foreign_key_check').fetchall():
        raise ValueError('Нарушена ссылочная целостность базы')


@lru_cache(maxsize=1)
def tracks_by_genre():
    groups = {genre_id: [] for genre_id in active_genre_ids()}
    for track in load_catalog()['tracks']:
        groups[track['genre_id']].append(track['track_id'])
    return {key: tuple(value) for key,value in groups.items()}
