from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import DATA_DIR
from app.seed import initialize

if __name__ == '__main__':
    initialize(DATA_DIR)
    print(DATA_DIR / 'music_service.sqlite3')
