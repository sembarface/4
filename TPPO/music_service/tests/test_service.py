import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.catalog import load_catalog, active_genre_ids, tracks_by_genre
from app.main import create_app
from app.repository import Repository
from app.seed import ACCOUNTS, initialize

ROCK = 10021


def token(response):
    return re.search(r'name="csrf" value="([^"]+)"', response.text).group(1)


def sign_in(client, code='u001'):
    page = client.get('/login')
    response = client.post('/login', data={'user_code':code,'password':ACCOUNTS[code],'csrf':token(page)},follow_redirects=False)
    assert response.status_code == 303
    return token(client.get('/'))


def submit(client, csrf, genre=ROCK, code='u001'):
    response=client.post('/select',data={'csrf':csrf,'genre_id':str(genre),'user_code':code},follow_redirects=False)
    assert response.status_code == 303
    return int(response.headers['location'].split('/')[-1])


@pytest.fixture
def running(tmp_path):
    app=create_app(tmp_path)
    with TestClient(app) as client:
        yield client,app.state.repository,app.state.service,tmp_path


def empty_genre():
    return next(genre for genre,tracks in tracks_by_genre().items() if not tracks)


def test_catalog_is_real_and_database_matches(running):
    client,repo,_,_=running
    catalog=load_catalog()
    assert len(catalog['tracks'])>=1000 and len(catalog['genres'])==525
    assert repo.catalog_count()==len(catalog['tracks'])
    assert client.get('/health').json()['tracks_count']==len(catalog['tracks'])
    with repo.connect() as con:
        assert {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={'users','genres','tracks','requests','selection_items'}
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert con.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert con.execute("SELECT count(*) FROM tracks WHERE artist LIKE 'Ансамбль %'").fetchone()[0]==0
    assert len({g['name'] for g in catalog['genres']})==525
    assert all(t['url'].startswith('https://music.apple.com/') for t in catalog['tracks'])


def test_random_selection_unique_correct_and_saved(running):
    client,repo,_,_=running;csrf=sign_in(client);sets=[]
    for _ in range(8):
        rid=submit(client,csrf)
        result=repo.get_request(rid,'u001');ids=[t['track_id'] for t in result['tracks']]
        assert result['status']=='completed' and len(ids)==len(set(ids))==10
        assert set(ids)<=set(tracks_by_genre()[ROCK])
        assert [t['position'] for t in result['tracks']]==list(range(1,11))
        assert repo.get_request(rid,'u001')['tracks']==result['tracks']
        assert 'Ваша подборка' in client.get(f'/requests/{rid}').text
        sets.append(frozenset(ids))
    assert len(set(sets))>1


def test_empty_genre_completed(running):
    client,repo,_,_=running;rid=submit(client,sign_in(client),empty_genre())
    assert repo.get_request(rid,'u001')['status']=='completed'
    assert repo.get_request(rid,'u001')['tracks']==[]
    assert 'Композиции не найдены' in client.get(f'/requests/{rid}').text


@pytest.mark.parametrize('genre',['','0','-1','1 OR 1=1','9999999999','9'*5000])
def test_invalid_genre_logged(running,genre):
    client,repo,_,_=running;rid=submit(client,sign_in(client),genre)
    row=repo.get_request(rid,'u001')
    assert row['status']=='rejected' and row['genre_id'] is None
    assert row['submitted_genre']==genre and row['error_reason']


@pytest.mark.parametrize('code',['','u002','missing'])
def test_code_cannot_change_owner(running,code):
    client,repo,_,_=running;rid=submit(client,sign_in(client),code=code)
    assert repo.get_request(rid,'u001')['status']=='rejected'
    assert repo.get_request(rid,'u002') is None


def test_access_and_csrf(running):
    client,repo,_,_=running
    assert client.get('/requests').status_code==401
    csrf=sign_in(client);rid=submit(client,csrf)
    assert client.get('/report').status_code==403
    assert client.post('/select',data={'genre_id':ROCK,'user_code':'u001'}).status_code==403
    sign_in(client,'u002')
    assert client.get(f'/requests/{rid}').status_code==404
    csrf=sign_in(client,'employee01')
    assert client.get('/report').status_code==200
    assert client.post('/select',data={'genre_id':ROCK,'user_code':'employee01','csrf':csrf}).status_code==403


def test_report_counts(running):
    client,repo,_,_=running;csrf=sign_in(client)
    submit(client,csrf);submit(client,csrf,empty_genre());submit(client,csrf,'bad')
    report=repo.daily_report(datetime.now(timezone.utc))
    assert (report.processed_count,report.empty_count)==(3,1)
    sign_in(client,'employee01');html=client.get('/report').text
    assert 'u001' not in html and 'u002' not in html


def test_moscow_boundaries_and_zero(running):
    _,repo,_,_=running;moment=datetime(2026,12,5,12,tzinfo=timezone.utc)
    assert repo.daily_report(moment).processed_count==0
    for stamp in ['2026-12-04 20:59:59','2026-12-04 21:00:00','2026-12-05 20:59:59','2026-12-05 21:00:00']:
        rid=repo.create_request('u001',empty_genre(),str(empty_genre()),stamp,None)
        repo.start_request(rid);repo.save_result(rid,[])
    report=repo.daily_report(moment)
    assert (report.processed_count,report.empty_count)==(2,2)


def test_transaction_rollback_retry(running,monkeypatch):
    client,repo,service,_=running;csrf=sign_in(client)
    original=repo.find_tracks;one=original(ROCK)[0]
    monkeypatch.setattr(repo,'find_tracks',lambda genre:[one,one])
    rid=submit(client,csrf)
    assert repo.get_request(rid,'u001')['status']=='processing'
    assert repo.get_request(rid,'u001')['tracks']==[]
    monkeypatch.setattr(repo,'find_tracks',original)
    assert client.post(f'/requests/{rid}/retry',data={'csrf':csrf}).status_code==200
    assert len(repo.get_request(rid,'u001')['tracks'])==10


def test_persistence_backup_restore(running,tmp_path):
    client,repo,_,_=running;rid=submit(client,sign_in(client))
    copy=repo.backup(tmp_path/'copies',datetime.now(timezone.utc))
    assert Repository(copy).get_request(rid,'u001')==repo.get_request(rid,'u001')
    assert Repository(repo.path).get_request(rid,'u001')['status']=='completed'


def test_migration_preserves_old_results_and_passwords(tmp_path):
    from app.config import ROOT
    data=tmp_path/'legacy';data.mkdir();db=data/'music_service.sqlite3'
    with sqlite3.connect(db) as con:
        con.executescript((ROOT/'schema.sql').read_text())
        con.execute("INSERT INTO users VALUES ('u001','user')")
        con.execute("INSERT INTO genres VALUES (1,'Рок')")
        con.executemany('INSERT INTO tracks VALUES (?,?,?,1)',[(1,'Старая подборка','Старый исполнитель'),(2,'Неиспользуемый','Ансамбль 01-01')])
        con.execute("INSERT INTO requests VALUES (1,'u001',1,'1','2026-12-05 00:00:00','processing',NULL)")
        con.execute('INSERT INTO selection_items VALUES (1,1,1)')
        con.execute("UPDATE requests SET status='completed' WHERE request_id=1")
    credentials=data/'credentials.json';credentials.write_text('{"preserved":"unchanged"}')
    initialize(data)
    repo=Repository(db)
    assert credentials.read_text()=='{"preserved":"unchanged"}'
    assert repo.get_request(1,'u001')['tracks'][0]['title']=='Старая подборка'
    assert not repo.genre_exists(1)
    assert all(g['genre_id']!=1 for g in repo.genres())
    assert all(t['track_id']!=1 for t in repo.find_tracks(ROCK))
    with repo.connect() as con:assert con.execute('SELECT 1 FROM tracks WHERE track_id=2').fetchone() is None
