from pathlib import Path
import sys
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import DATA_DIR
from app.repository import Repository

if __name__ == '__main__':
    print(Repository(DATA_DIR/'music_service.sqlite3').backup(DATA_DIR/'backups', datetime.now(timezone.utc)))
