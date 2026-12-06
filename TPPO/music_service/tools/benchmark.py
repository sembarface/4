"""Измерение полного HTTP-сценария через Uvicorn на отдельной базе."""
import json
import re
import tempfile
import time
import os
import socket
import subprocess
import sys
from contextlib import contextmanager
import httpx
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from app.main import create_app
from app.seed import ACCOUNTS
from app.catalog import tracks_by_genre


@contextmanager
def live_client(directory):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    environment = dict(os.environ, MUSIC_DATA_DIR=str(directory))
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port)],
                               env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False, follow_redirects=True) as client:
            for _ in range(100):
                try:
                    client.get('/health').raise_for_status()
                    break
                except httpx.HTTPError:
                    time.sleep(.05)
            else:
                raise RuntimeError('Сервер не запустился')
            yield client
    finally:
        process.terminate()
        process.wait(timeout=10)


def benchmark():
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(Path(directory))
        repository = app.state.repository
        stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
        with repository.connect() as connection:
            with connection:
                connection.executemany("INSERT INTO requests(user_code,genre_id,submitted_genre,created_at,status,error_reason) VALUES ('u001',?,'empty',?,'completed',NULL)", [(next(g for g,t in tracks_by_genre().items() if not t),stamp)] * 1000)
        def login(client, code):
            csrf = re.search('name="csrf" value="([^"]+)"', client.get('/login').text).group(1)
            client.post('/login', data={'csrf': csrf, 'user_code': code, 'password': ACCOUNTS[code]})
            return re.search('name="csrf" value="([^"]+)"', client.get('/').text).group(1)
        with live_client(directory) as client:
            csrf = login(client, 'u001')
            selections = []
            for _ in range(50):
                start = time.perf_counter()
                response = client.post('/select', data={'csrf': csrf, 'user_code': 'u001', 'genre_id': '10021'})
                assert response.status_code == 200 and 'Ваша подборка' in response.text
                selections.append((time.perf_counter() - start) * 1000)
            login(client, 'employee01')
            reports = []
            for _ in range(50):
                start = time.perf_counter()
                response = client.get('/report')
                assert response.status_code == 200
                reports.append((time.perf_counter() - start) * 1000)
        return {'tracks': repository.catalog_count(), 'initial_requests': 1000, 'samples_each': 50,
                'selection_ms': {'median': round(median(selections), 3), 'maximum': round(max(selections), 3)},
                'report_ms': {'median': round(median(reports), 3), 'maximum': round(max(reports), 3)},
                'scope': 'Uvicorn + HTTP/TCP loopback; HTML и перенаправление включены; отрисовка браузера исключена'}


if __name__ == '__main__':
    print(json.dumps(benchmark(), ensure_ascii=False, indent=2))
