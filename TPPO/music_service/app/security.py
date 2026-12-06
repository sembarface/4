import hashlib
import hmac
import json
import secrets
from pathlib import Path

ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), ITERATIONS)
    return f'{ITERATIONS}${salt}${digest.hex()}'


def verify_password(password: str, stored: str) -> bool:
    try:
        count, salt, expected = stored.split('$')
        digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), int(count))
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def authenticate(path: Path, code: str, password: str) -> bool:
    credentials = json.loads(path.read_text(encoding='utf-8'))
    stored = credentials.get(code)
    if stored is None:
        hashlib.pbkdf2_hmac('sha256', password.encode(), b'unknown-account', ITERATIONS)
        return False
    return verify_password(password, stored)


def csrf_token(session: dict) -> str:
    if 'csrf' not in session:
        session['csrf'] = secrets.token_hex(24)
    return session['csrf']


def check_csrf(session: dict, token: str) -> bool:
    return bool(session.get('csrf')) and hmac.compare_digest(session['csrf'], token)
