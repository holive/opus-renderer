"""Test the bundled Scout UI with a Bob review GLB and a deliberately slow V2 reply.

Run node scout/web/pack.mjs and then
CHROMIUM=/usr/bin/chromium python3 scout/test_preview.py projects/demo/bob/ambiente.glb
"""
import hashlib
import io
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import sync_playwright


def png(width):
    buf = io.BytesIO()
    Image.new('RGB', (width, 10), '#356f4a').save(buf, 'PNG')
    return buf.getvalue()


def check(browser, glb):
    html = (Path(__file__).parent / 'dist/public/index.html').read_text()
    scene_id = hashlib.sha256(glb).hexdigest()[:24]
    page = browser.new_page(viewport={'width': 1366, 'height': 820}, accept_downloads=True)
    page.set_default_timeout(45000)
    errors, calls, delayed = [], [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda e: errors.append(e.text[:200]) if e.type == 'error' else None)
    url = 'http://127.0.0.1:9053/?v2=local-test'
    public = True

    def handle(route):
        req = route.request
        path = urlsplit(req.url).path
        if path == '/':
            page_html = html if public else html.replace("connect-src 'none'", "connect-src 'self'", 1)
            return route.fulfill(content_type='text/html; charset=utf-8', body=page_html)
        assert not public and req.headers.get('x-opus-token') == 'local-test'
        if path == '/scene.glb':
            return route.fulfill(content_type='model/gltf-binary', body=glb)
        assert path == '/preview' and req.method == 'POST'
        data = req.post_data_json
        assert data['format'] == 'opus-scout/1' and data['sceneId'] == scene_id
        assert data['frame'] is None and len(data['shots']) == 1
        calls.append(data)
        if len(calls) == 2:
            delayed.append(route)
            return
        route.fulfill(content_type='image/png', body=png(20 if data['quality'] == 'draft' else 40))

    page.route('http://127.0.0.1:9053/**', handle)
    page.goto(url)
    assert page.is_visible('#choose') and page.is_hidden('#v2') and not calls
    public = False
    with page.expect_request(lambda r: r.url.endswith('/preview') and r.post_data_json['quality'] == 'final'):
        page.reload()
    page.wait_for_selector('#v2Image')
    assert page.is_disabled('#png') and page.is_hidden('#newFile')
    assert page.eval_on_selector('#v2Image', 'el=>el.naturalWidth') == 20
    page.click('[data-r="9:16"]')
    assert page.is_hidden('#v2Image')
    delayed.pop().fulfill(content_type='image/png', body=png(99))
    page.wait_for_selector('#v2Image')
    page.wait_for_selector('#png:enabled')
    assert page.eval_on_selector('#v2Image', 'el=>el.naturalWidth') == 40
    assert [c['quality'] for c in calls] == ['draft', 'final', 'draft', 'final']
    assert calls[-1]['shots'][0]['aspect'] == 9/16
    with page.expect_download() as download:
        page.click('#png')
    assert download.value.suggested_filename == 'Opus-V2.png'
    assert download.value.path().read_bytes() == png(40)
    page.click('#v2')
    assert page.is_hidden('#v2Image') and page.is_enabled('#png')
    page.set_viewport_size({'width': 360, 'height': 800})
    page.click('#v2')
    page.wait_for_selector('#v2Image')
    page.wait_for_selector('#png:enabled')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors, errors
    print('Scout local draft, stale reply, portrait final, PNG export, mobile and public isolation OK')


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),
                                      args=['--enable-unsafe-swiftshader'])
        check(chromium, Path(sys.argv[1]).read_bytes())
        chromium.close()
