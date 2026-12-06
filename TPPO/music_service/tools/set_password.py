from pathlib import Path
import getpass
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import CREDENTIALS_PATH
from app.security import hash_password

if __name__ == '__main__':
    code = (sys.argv[1] if len(sys.argv) == 2 else input('Код существующего пользователя: ')).strip()
    credentials = json.loads(CREDENTIALS_PATH.read_text(encoding='utf-8'))
    if code not in credentials:
        raise SystemExit('Пользователь не найден')
    password = getpass.getpass('Новый пароль: ')
    if len(password) < 10:
        raise SystemExit('Введите не менее 10 символов')
    credentials[code] = hash_password(password)
    CREDENTIALS_PATH.write_text(json.dumps(credentials, indent=2), encoding='utf-8')
    print('Пароль изменён')
