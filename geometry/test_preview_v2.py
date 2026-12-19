"""Local-only Scout access, request validation and reuse of the V2 worker."""
from contextlib import closing
from http.client import HTTPConnection
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Thread
import unittest

from PIL import Image

from preview_v2 import ROOT, preview_session


class LocalPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            shutil.copyfile(ROOT/'exemplo.pipe', work/'exemplo.pipe')
            bob = Path(shutil.which(os.environ.get('BOB', 'bob'))).resolve()
            subprocess.run([bob, 'eval', '--scene', '--out', 'cabinet.glb', 'exemplo.pipe'],
                           cwd=work, check=True, capture_output=True)
            cls.glb = (work/'cabinet.glb').read_bytes()
        session = preview_session(b"connect-src 'none'", cls.glb)
        cls.server = session.__enter__()
        cls.addClassCleanup(session.__exit__, None, None, None)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(cls.server.shutdown)
        cls.shot = dict(name='Front', position=[0,-2,.46], target=[0,0,.46], focal=36,
                        aspect=2, shiftX=0, shift=0, near=.01)
        cls.camera = dict(sceneId=cls.server.scene_id, format='opus-scout/1', units='meters',
                          frame=None, metersPerUnit=1, up='Z', sensorMM=36, sensorFit='AUTO',
                          far=500, shots=[cls.shot], quality='draft')

    def request(self, path, status, body=None, auth=True, **headers):
        if auth:
            headers['X-Opus-Token'] = self.server.token
        if body is not None:
            headers['Content-Type'] = 'application/json'
        with closing(HTTPConnection(self.server.host, timeout=30)) as client:
            client.request('GET' if body is None else 'POST', path, body, headers)
            response = client.getresponse()
            content = response.read()
            self.assertEqual(response.status, status, content[:80])
            self.assertIsNone(response.getheader('Access-Control-Allow-Origin'))
            self.assertEqual(response.getheader('Cache-Control'), 'no-store')
            return content

    def test_private_html_and_model(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        page = self.request('/?v2=' + self.server.token, 200, auth=False)
        self.assertIn(b"connect-src 'self'", page)
        self.assertEqual(self.request('/scene.glb', 200), self.glb)
        self.request('/?v2=invalid', 403, auth=False)
        self.request('/scene.glb', 403, auth=False)
        self.request('/scene.glb', 403, Host='example.org')
        self.request('/scene.glb', 403, Origin='https://example.org')
        self.request('/preview', 403, '{}', auth=False)
        self.request('/k.bin', 404)

    def test_reject_invalid_previews(self):
        self.request('/preview', 413, b'a'*16385)
        self.request('/preview', 400, '{')
        for fields in (dict(sceneId='other'), dict(quality='custom'), dict(units='mm'),
                       dict(shots=[self.shot]*2), dict(shots=[dict(self.shot, focal=0)])):
            self.request('/preview', 400, json.dumps({**self.camera, **fields}))

    def test_persistent_renderer(self):
        worker = self.server.worker
        for quality, aspect, expected in [('draft', 2, (440,220)), ('final', .5, (640,1280))]:
            camera = dict(self.camera, quality=quality, shots=[dict(self.shot, aspect=aspect)])
            result = self.request('/preview', 200, json.dumps(camera),
                                  Origin='http://' + self.server.host)
            with Image.open(BytesIO(result)) as image:
                self.assertEqual((image.format, image.size), ('PNG', expected))
                lo, hi = image.getextrema()[0]
                self.assertGreater(hi-lo, 20)
            self.assertIs(self.server.worker, worker)
            self.assertIsNone(worker.poll())
