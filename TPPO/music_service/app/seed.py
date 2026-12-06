import json
import sqlite3
from pathlib import Path
from app.config import ROOT
from app.catalog import install_catalog
from app.security import hash_password

ACCOUNTS = {'u001': 'User001!2026', 'u002': 'User002!2026', 'employee01': 'Report!2026'}


def initialize(data_dir: Path):
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / 'music_service.sqlite3'
    if sqlite3.sqlite_version_info < (3, 37, 0):
        raise RuntimeError('Требуется SQLite 3.37 или новее')
    connection = sqlite3.connect(path)
    try:
        exists = connection.execute("SELECT 1 FROM sqlite_master WHERE name='users' AND type='table'").fetchone()
        if exists is None:
            connection.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))
        connection.execute('PRAGMA foreign_keys=ON')
        with connection:
            for code in ACCOUNTS:
                connection.execute('INSERT OR IGNORE INTO users VALUES (?,?)', (code, 'employee' if code == 'employee01' else 'user'))
            install_catalog(connection)
    finally:
        connection.close()
    credentials = data_dir / 'credentials.json'
    if not credentials.exists():
        credentials.write_text(json.dumps({code: hash_password(password) for code, password in ACCOUNTS.items()}, indent=2), encoding='utf-8')
        credentials.chmod(0o600)
