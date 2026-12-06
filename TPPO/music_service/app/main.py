import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from app.config import ROOT, DATA_DIR, session_secret
from app.catalog import load_catalog
from app.repository import Repository, MOSCOW
from app.seed import initialize
from app.security import authenticate, check_csrf, csrf_token
from app.service import MusicService, now_utc

STATUSES = {'accepted': 'Принята', 'processing': 'Обрабатывается', 'completed': 'Выполнена', 'rejected': 'Отклонена'}


def create_app(data_dir: Path = DATA_DIR) -> FastAPI:
    data_dir = Path(data_dir)
    initialize(data_dir)
    repository = Repository(data_dir / 'music_service.sqlite3')
    service = MusicService(repository)

    async def daily_backup():
        while True:
            try:
                await asyncio.to_thread(repository.backup, data_dir / 'backups', now_utc())
            except Exception:
                logging.exception('Daily backup failed')
            await asyncio.sleep(3600)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(daily_backup())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    app = FastAPI(title='Сервис подбора музыки', version='1.1.0', lifespan=lifespan)
    app.state.repository = repository
    app.state.service = service
    app.add_middleware(SessionMiddleware, secret_key=session_secret(data_dir), session_cookie='music_session',
                       same_site='lax', https_only=os.environ.get('MUSIC_HTTPS_ONLY') == '1', max_age=14400)
    app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')
    templates = Jinja2Templates(directory=ROOT / 'templates')
    templates.env.globals['statuses'] = STATUSES
    catalog_urls = {track['track_id']: track['url'] for track in load_catalog()['tracks']}
    templates.env.globals['catalog_url'] = lambda track_id: catalog_urls.get(track_id)

    def local_time(value):
        return datetime.strptime(value, '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).astimezone(MOSCOW).strftime('%d.%m.%Y %H:%M:%S')

    templates.env.filters['local_time'] = local_time

    def current_user(request):
        code = request.session.get('user_code', '')
        return repository.get_user(code) if code else None

    def require_role(request, role):
        user = current_user(request)
        if user is None:
            raise HTTPException(401, 'Войдите в сервис.')
        if user.role != role:
            raise HTTPException(403, 'У вас нет доступа к этой странице.')
        return user

    def protect(request, token):
        if not check_csrf(request.session, token):
            raise HTTPException(403, 'Форма устарела. Обновите страницу и повторите действие.')

    def render(request, name, status=200, **context):
        return templates.TemplateResponse(request=request, name=name, context={
            'user': current_user(request), 'csrf': csrf_token(request.session), **context}, status_code=status)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exception: HTTPException):
        return render(request, 'error.html', status=exception.status_code,
                      code=exception.status_code, message=exception.detail)

    @app.get('/login', response_class=HTMLResponse)
    def login_page(request: Request):
        return render(request, 'login.html', error=None)

    @app.post('/login')
    def login(request: Request, user_code: str = Form(''), password: str = Form(''), csrf: str = Form('')):
        protect(request, csrf)
        if not authenticate(data_dir / 'credentials.json', user_code, password) or repository.get_user(user_code) is None:
            return render(request, 'login.html', status=401, error='Неверный код пользователя или пароль.')
        request.session.clear()
        request.session['user_code'] = user_code
        csrf_token(request.session)
        return RedirectResponse('/', status_code=303)

    @app.post('/logout')
    def logout(request: Request, csrf: str = Form('')):
        protect(request, csrf)
        request.session.clear()
        return RedirectResponse('/login', status_code=303)

    @app.get('/', response_class=HTMLResponse)
    def selection_form(request: Request):
        user = current_user(request)
        if user is None:
            return RedirectResponse('/login', status_code=303)
        if user.role == 'employee':
            return RedirectResponse('/report', status_code=303)
        return render(request, 'selection.html', genres=repository.genres(), count=repository.catalog_count())

    @app.post('/select')
    def select(request: Request, user_code: str = Form(''), genre_id: str = Form(''), csrf: str = Form('')):
        user = require_role(request, 'user')
        protect(request, csrf)
        request_id = service.submit(user, user_code, genre_id)
        return RedirectResponse(f'/requests/{request_id}', status_code=303)

    @app.get('/requests', response_class=HTMLResponse)
    def own_requests(request: Request):
        user = require_role(request, 'user')
        return render(request, 'requests.html', rows=repository.own_requests(user.user_code))

    @app.get('/requests/{request_id}', response_class=HTMLResponse)
    def selection_result(request: Request, request_id: int):
        user = require_role(request, 'user')
        result = repository.get_request(request_id, user.user_code)
        if result is None:
            raise HTTPException(404, 'Заявка не найдена.')
        return render(request, 'result.html', result=result)

    @app.post('/requests/{request_id}/retry')
    def retry(request: Request, request_id: int, csrf: str = Form('')):
        user = require_role(request, 'user')
        protect(request, csrf)
        row = repository.get_request(request_id, user.user_code)
        if row is None:
            raise HTTPException(404, 'Заявка не найдена.')
        if row['status'] != 'processing':
            raise HTTPException(409, 'Обработка этой заявки уже завершена.')
        service.process(request_id, user)
        return RedirectResponse(f'/requests/{request_id}', status_code=303)

    @app.get('/report', response_class=HTMLResponse)
    def daily_report(request: Request):
        require_role(request, 'employee')
        report = repository.daily_report(now_utc())
        return render(request, 'report.html', report=report,
                      date_label=datetime.fromisoformat(report.report_date).strftime('%d.%m.%Y'))

    @app.get('/health')
    def health():
        return {'status': 'ok', 'tracks_count': repository.catalog_count()}

    return app


app = create_app()
