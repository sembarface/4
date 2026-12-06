import logging
import sqlite3
from datetime import datetime, timezone
from app.models import User
from app.repository import Repository

logger = logging.getLogger(__name__)


def now_utc():
    return datetime.now(timezone.utc)


class MusicService:
    def __init__(self, repository: Repository):
        self.repository = repository

    def submit(self, user: User, submitted_code: str, raw_genre: str):
        error = None
        genre_id = None
        if len(raw_genre) <= 19 and raw_genre.isascii() and raw_genre.isdecimal():
            candidate = int(raw_genre)
            if 0 < candidate <= 2**63 - 1 and self.repository.genre_exists(candidate):
                genre_id = candidate
        if submitted_code != user.user_code:
            error = 'Код пользователя не соответствует текущему пользователю.'
        elif genre_id is None:
            error = 'Выберите существующий жанр из списка.'
        created = now_utc().strftime('%Y-%m-%d %H:%M:%S')
        request_id = self.repository.create_request(user.user_code, genre_id, raw_genre, created, error)
        if error is None:
            self.repository.start_request(request_id)
            self.process(request_id, user)
        return request_id

    def process(self, request_id: int, user: User):
        row = self.repository.get_request(request_id, user.user_code)
        if row is None or row['status'] != 'processing':
            return False
        try:
            tracks = self.repository.find_tracks(row['genre_id'])
            self.repository.save_result(request_id, tracks)
        except (sqlite3.Error, ValueError):
            logger.exception('Result transaction failed for request %s', request_id)
            return False
        return True
