from contextlib import closing
import importlib.util
import json
import sqlite3
import zipfile
from pathlib import Path
import pytest
from app.config import ROOT


def test_updater_keeps_journal_and_creates_backup(tmp_path, monkeypatch):
    monkeypatch.delenv("MUSIC_DATA_DIR", raising=False)
    installer=Path(__file__).resolve().parents[2]/'apply_update.py'
    if not installer.exists():
        pytest.skip('Сценарий переноса поставляется во внешней папке обновления')
    spec=importlib.util.spec_from_file_location('music_update_installer',installer)
    updater=importlib.util.module_from_spec(spec);spec.loader.exec_module(updater)
    target=tmp_path/'existing'/'music_service';(target/'app').mkdir(parents=True);(target/'data').mkdir()
    (target/'app/main.py').write_bytes(b'# Existing application\n')
    credentials=target/'data/credentials.json';credentials.write_text('{"original":"hash"}')
    with closing(sqlite3.connect(target/'data/music_service.sqlite3')) as con, con:
        con.executescript((ROOT/'schema.sql').read_text(encoding='utf-8'))
        con.execute("INSERT INTO users VALUES ('u001','user')")
        con.execute("INSERT INTO genres VALUES (1,'Рок')")
        con.execute("INSERT INTO tracks VALUES (1,'Сохранённая песня','Исполнитель',1)")
        con.execute("INSERT INTO requests VALUES (1,'u001',1,'1','2026-12-05 00:00:00','processing',NULL)")
        con.execute('INSERT INTO selection_items VALUES (1,1,1)')
        con.execute("UPDATE requests SET status='completed' WHERE request_id=1")
    backup=updater.apply(target)
    assert backup.exists() and credentials.read_text(encoding='utf-8')=='{"original":"hash"}'
    with zipfile.ZipFile(backup) as archive:
        assert archive.read('app/main.py')==b'# Existing application\n'
        assert archive.read('data/credentials.json')==b'{"original":"hash"}'
    with closing(sqlite3.connect(target/'data/music_service.sqlite3')) as con, con:
        assert con.execute('SELECT status FROM requests WHERE request_id=1').fetchone()[0]=='completed'
        assert con.execute('SELECT title FROM tracks WHERE track_id=1').fetchone()[0]=='Сохранённая песня'
        assert con.execute('SELECT count(*) FROM selection_items').fetchone()[0]==1
        assert con.execute('SELECT count(*) FROM tracks').fetchone()[0]>=1001
        assert con.execute('PRAGMA foreign_key_check').fetchall()==[]
    assert 'ORDER BY RANDOM()' in (target/'app/repository.py').read_text(encoding='utf-8')
