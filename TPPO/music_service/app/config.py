import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get('MUSIC_DATA_DIR', ROOT / 'data')).resolve()
DB_PATH = DATA_DIR / 'music_service.sqlite3'
CREDENTIALS_PATH = DATA_DIR / 'credentials.json'


def session_secret(data_dir: Path) -> str:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / 'session.key'
    if not path.exists():
        try:
            with path.open('x', encoding='utf-8') as stream:
                stream.write(secrets.token_hex(32))
            path.chmod(0o600)
        except FileExistsError:
            pass
    return path.read_text(encoding='utf-8').strip()
