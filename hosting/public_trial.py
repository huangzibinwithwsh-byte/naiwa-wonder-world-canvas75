"""Anonymous, isolated browser sessions for the public trial."""
import contextvars
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from http.cookies import SimpleCookie
from pathlib import Path

os.environ['NAILONG_DISABLE_CAMERA'] = '1'
os.environ['NAILONG_DISABLE_MEDIAPIPE'] = '1'
from starlette.responses import FileResponse, PlainTextResponse, Response
from src import config_loader

config_loader._MAC_FONT_CANDIDATES_REGULAR += (Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'),)
config_loader._MAC_FONT_CANDIDATES_BOLD += (Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'),)
from src import server

base = server.studio
current = contextvars.ContextVar('trial_studio')

class StudioProxy:
    def __getattr__(self, name):
        return getattr(current.get(), name)

server.studio = StudioProxy()

class SessionStudio(server.StudioEngine):
    def reload_model(self):
        self._model_bundle = base._model_bundle
        return self._model_bundle is not None

root = Path(tempfile.mkdtemp(prefix='naiwa-public-'))
sessions = {}
lock = threading.Lock()
TTL = 600
MAX_SESSIONS = 6
safe_name = re.compile(r'^[A-Za-z0-9_-]+\.png$')

def session_for(token):
    now = time.monotonic()
    with lock:
        for key, (engine, seen, folder) in list(sessions.items()):
            if now - seen > TTL:
                del sessions[key]
                shutil.rmtree(folder, ignore_errors=True)
        if token in sessions:
            engine, _, folder = sessions[token]
            sessions[token] = (engine, now, folder)
            return engine, token
        if len(sessions) >= MAX_SESSIONS:
            return None, None
        token = secrets.token_urlsafe(32)
        folder = root / token
        (folder / 'captures').mkdir(parents=True)
        (folder / 'drawings').mkdir()
        engine = SessionStudio(captures_dir=folder / 'captures')
        engine.set_release_mode(True)
        sessions[token] = (engine, now, folder)
        return engine, token

class PublicTrial:
    async def __call__(self, scope, receive, send):
        if scope['type'] == 'lifespan':
            while True:
                msg = await receive()
                if msg['type'] == 'lifespan.startup':
                    await send({'type':'lifespan.startup.complete'})
                elif msg['type'] == 'lifespan.shutdown':
                    shutil.rmtree(root, ignore_errors=True)
                    await send({'type':'lifespan.shutdown.complete'})
                    return
        if scope['type'] not in ('http', 'websocket'):
            return
        headers = dict(scope.get('headers', []))
        path = scope['path']
        method = scope.get('method', 'GET')
        if path == '/health' and scope['type'] == 'http' and method in ('GET', 'HEAD'):
            return await PlainTextResponse('ok')(scope, receive, send)
        async def reject(status, message):
            if scope['type'] == 'websocket':
                return await send({'type':'websocket.close','code':4403})
            return await PlainTextResponse(message, status_code=status)(scope, receive, send)
        origin = headers.get(b'origin', b'').decode('latin1')
        host = headers.get(b'host', b'').decode('latin1')
        if origin and origin not in ('https://' + host, 'http://' + host):
            return await reject(403, 'Origin rejected')
        if path.startswith('/api/') and not (
            path in {'/api/config','/api/captures','/api/live/pose','/api/armor/landmarks',
                     '/api/armor/frame','/api/armor/release','/api/armor/capture',
                     '/api/drawing/capture','/api/captures/save_certificate',
                     '/api/game/start','/api/game/stop','/api/interaction/mode'}
            or path.startswith('/api/preview/')):
            return await reject(403, 'Trial only')
        if method not in ('GET', 'HEAD', 'POST', 'OPTIONS'):
            return await reject(403, 'Trial only')
        if path.startswith('/models/') and path != '/models/eval_confusion.png':
            return await reject(403, 'Trial only')
        # Static assets need no session and never contain user captures.
        if path.startswith(('/static/', '/assets/')) and scope['type'] == 'http':
            return await server.app(scope, receive, send)
        cookie = SimpleCookie()
        try:
            cookie.load(headers.get(b'cookie', b'').decode('latin1'))
            token = cookie['naiwa_public_session'].value
        except (KeyError, ValueError):
            token = ''
        if not token and (path != '/' or scope['type'] != 'http'):
            return await reject(401, 'Open the game first')
        old_token = token
        engine, token = session_for(token)
        if engine is None:
            return await reject(503, '试玩人数已满，请稍后再试')
        folder = engine.captures_dir.parent
        if path.startswith(('/captures/', '/drawings/')):
            parts = path.split('/')
            if len(parts) != 3 or not safe_name.fullmatch(parts[2]):
                return await reject(404, 'Not found')
            file = folder / parts[1] / parts[2]
            if not file.is_file():
                return await reject(404, 'Not found')
            return await FileResponse(file, headers={'Cache-Control':'no-store'})(scope, receive, send)
        async def wrapped_send(message):
            if message['type'] == 'http.response.start' and token != old_token:
                response = Response()
                response.set_cookie('naiwa_public_session', token, httponly=True, secure=True,
                                    samesite='lax', max_age=TTL)
                message.setdefault('headers', []).extend(
                    (k,v) for k,v in response.raw_headers if k == b'set-cookie')
            await send(message)
        marker = current.set(engine)
        try:
            if method == 'POST' and path in ('/api/armor/capture','/api/drawing/capture','/api/captures/save_certificate'):
                from fastapi import FastAPI
                extra = FastAPI()
                async def capture(req: server.SaveCertificateRequest):
                    drawing = path == '/api/drawing/capture'
                    route = 'drawings' if drawing else 'captures'
                    return server._save_png_capture(req, folder / route, 'drawing' if drawing else 'armor', route)
                extra.post('/{rest:path}')(capture)
                return await extra(scope, receive, wrapped_send)
            return await server.app(scope, receive, wrapped_send)
        finally:
            current.reset(marker)

app = PublicTrial()
