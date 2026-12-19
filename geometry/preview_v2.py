"""Preview one local Bob GLB in Scout Web with a persistent V2 renderer."""
import argparse
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import secrets
import struct
import subprocess
import tempfile
import threading

from PIL import Image

from bob_review import ROOT, parse_glb
from native_build import build_native
from render_v2 import dimensions, scout_views, validate_daylight, write_cache

DAYLIGHT = (.72, -.49, .24)
QUALITY = {'draft': (440, 4), 'final': (1280, 16)}
INDEX = ROOT.parent / 'scout/dist/public/index.html'


def camera_request(body, scene_id):
    data = json.loads(body)
    if not isinstance(data['shots'], list) or len(data['shots']) != 1:
        raise ValueError('Choose one Scout camera')
    size, samples = QUALITY[data['quality']]
    (_, ratio, (params, ortho)), = scout_views(data, scene_id)
    w, h = dimensions(size, ratio)
    return struct.pack('<16f4i', *params, w, h, ortho, samples), w, h


def read_frame(worker, request, w, h):
    # Always drain the whole response, even if the browser canceled its fetch.
    worker.stdin.write(request)
    worker.stdin.flush()
    header = f'P6\n{w} {h}\n255\n'.encode()
    if worker.stdout.read(len(header)) != header:
        raise OSError('Invalid V2 stream')
    pixels = worker.stdout.read(3*w*h)
    if len(pixels) != 3*w*h:
        raise OSError('Incomplete frame')
    output = BytesIO()
    Image.frombytes('RGB', (w, h), pixels).save(output, 'PNG', compress_level=1)
    return output.getvalue()


class PreviewServer(ThreadingHTTPServer):
    def __init__(self, html, glb, worker, port=0):
        super().__init__(('127.0.0.1', port), PreviewHandler)
        self.host = f'127.0.0.1:{self.server_port}'
        self.token = secrets.token_urlsafe(32)
        self.html = html.replace(b"connect-src 'none'", b"connect-src 'self'", 1)
        self.glb = glb
        self.scene_id = hashlib.sha256(glb).hexdigest()[:24]
        self.worker = worker
        self.render_lock = threading.Lock()


class PreviewHandler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        # Avoid logging the session URL.
        pass

    def reply(self, status, body, mime='text/plain; charset=utf-8'):
        try:
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionError, TimeoutError):
            pass  # The user moved the camera.

    def authorized(self):
        server = self.server
        if (self.headers.get_all('Host') != [server.host] or
                self.headers.get_all('Origin', []) not in ([], ['http://' + server.host])):
            return False
        if self.command == 'GET' and self.path == '/?v2=' + server.token:
            return True
        return self.headers.get_all('X-Scout-Token') == [server.token]

    def do_GET(self):
        if not self.authorized():
            return self.reply(403, b'Invalid session')
        if self.path == '/scene.glb':
            return self.reply(200, self.server.glb, 'model/gltf-binary')
        if self.path == '/?v2=' + self.server.token:
            return self.reply(200, self.server.html, 'text/html; charset=utf-8')
        self.reply(404, b'Not found')

    def do_POST(self):
        if not self.authorized():
            return self.reply(403, b'Invalid session')
        if self.path != '/preview':
            return self.reply(404, b'Not found')
        if self.headers.get_content_type() != 'application/json':
            return self.reply(415, b'Expected JSON')
        if 'Transfer-Encoding' in self.headers or len(self.headers.get_all('Content-Length', [])) != 1:
            return self.reply(400, b'Invalid body length')
        server = self.server
        try:
            length = int(self.headers['Content-Length'])
            if not 0 < length <= 16384:
                return self.reply(413, b'Expected one camera')
            frame = camera_request(self.rfile.read(length), server.scene_id)
        except (ValueError, TypeError, ArithmeticError, KeyError, RecursionError, struct.error):
            return self.reply(400, b'Invalid camera, scene ID or quality')
        except (ConnectionError, TimeoutError):
            return
        with server.render_lock:
            try:
                png = read_frame(server.worker, *frame)
            except (OSError, ValueError):
                return self.reply(503, b'Please restart the local V2 preview')
        self.reply(200, png, 'image/png')


@contextmanager
def preview_session(html, glb, materials=None, daylight=DAYLIGHT, port=0):
    validate_daylight(daylight)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        write_cache(work, *parse_glb(glb), materials)
        executable = build_native('render', work)
        cmd = [executable, '--serve', *map(str, daylight)]
        with subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
            try:
                with PreviewServer(html, glb, worker, port) as server:
                    yield server
            finally:
                worker.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path)
    parser.add_argument('--materials', type=Path)
    parser.add_argument('--port', type=int, default=0, help='Loopback port, default automatic')
    parser.add_argument('--daylight', type=float, nargs=3, default=DAYLIGHT)
    args = parser.parse_args()
    try:
        html = INDEX.read_bytes() if INDEX.is_file() else b''
        if b'X-Scout-Token' not in html or b"connect-src 'none'" not in html:
            raise ValueError('Build Scout Web first: cd scout && npm ci && node web/pack.mjs')
        if args.glb.stat().st_size > 100_000_000:
            raise ValueError('Scout accepts GLBs up to 100 MB')
        with preview_session(html, args.glb.read_bytes(),
                             args.materials, args.daylight, args.port) as server:
            print(f'http://{server.host}/?v2={server.token}', flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, KeyError, IndexError, TypeError, ArithmeticError,
            AttributeError, struct.error, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
