"""Conservative helpers for Promob desktop screenshots. Pixel coordinates refer to the full screenshot."""
import argparse
import io
import json
from pathlib import Path
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageOps


def viewport(image):
    """Look for long straight frame edges, then the tab strip below the canvas."""
    g = np.asarray(image.convert('L'), dtype=float)
    h, w = g.shape
    if w < 160 or h < 120:
        raise ValueError('Screenshot too small to locate the viewport')

    def edge(axis, lo, hi):
        a = g if axis == 0 else g.T
        n, m = a.shape
        d = np.abs(np.diff(a[:, int(.2*m):int(.65*m)], axis=0))
        score = np.quantile(d, .2, axis=1)
        start, stop = round(n*lo), round(n*hi)
        j = start + int(np.argmax(score[start:stop]))
        if score[j] < 16:
            raise ValueError('No clear Promob viewport frame')
        return j
    left = edge(1, .009, .09)
    # A collapsed tool panel leaves only a thin tab strip at the right.
    # Weight continuity across the viewport to avoid choosing a furniture edge.
    v = np.abs(np.diff(g[int(.19*h):int(.8*h)], axis=1))
    strengths = np.quantile(v, .2, axis=0)
    right = int(.57*w) + int(np.argmax(strengths[int(.57*w):int(.985*w)]))
    if strengths[right] < 16:
        raise ValueError('No clear right edge of the Promob viewport')
    top = edge(0, .081, .24)
    bottom = edge(0, .89, .97)
    # Move past the frame to the first canvas pixel.
    def boundary(a, start, direction):
        n, m = a.shape
        j = start
        for _ in range(max(3, round(n*.006))):
            k = j+direction
            if np.quantile(abs(a[k+1]-a[k])[int(.2*m):int(.65*m)], .2) < 10:
                break
            j = k
        return j+1
    x0 = boundary(g.T, left, 1)
    y0 = boundary(g, top, 1)
    x1 = boundary(g.T, right, -1)
    # Tab separator nearest the canvas, above the status bar.
    band = g[:, x0+6:x1-6]
    low, high = int(.79*h), bottom-round(.022*h)
    levels = np.quantile(abs(np.diff(band, axis=0)), .25, axis=1)
    candidates = np.flatnonzero((levels[low:high] >= 5) & (band[low+1:high+1].mean(1) > 208))
    if not len(candidates):
        if bottom > .95*h:
            raise ValueError('Missing bottom edge of Promob viewport')
        return [x0, y0, x1, bottom+1]
    return [int(x0), int(y0), int(x1), int(low+candidates[0]+1)]


def _ocr(image, digits=False):
    buf = io.BytesIO()
    image.save(buf, format='PNG')
    cmd = ['tesseract', 'stdin', 'stdout', '--psm', '6' if digits else '7']
    if digits:
        cmd += ['-c', 'tessedit_char_whitelist=0123456789,.']
    p = subprocess.run(cmd, input=buf.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                     check=True, timeout=15, env=dict(os.environ, OMP_THREAD_LIMIT='1'))
    return p.stdout.decode('utf8').strip()


def _fields(im, rect):
    from scipy import ndimage as nd
    _, _, r, b = rect
    w = im.width-r
    x0, x1, y0 = r+round(w*.30), r+round(w*.76), int(b*.63)
    a = np.asarray(im)[y0:b, x0:x1]
    out = []
    for level in (185, 155):
        blobs = nd.find_objects(nd.label(nd.maximum_filter(a < level, (2, 5)))[0])
        for y, x in blobs:
            width, height = x.stop-x.start, y.stop-y.start
            if width < .047*w or not .022*w < height < .062*w or width < 1.5*height:
                continue
            out.append((x0+x.start, y0+y.start, width, height))
    return out


def _triple(boxes, w):
    """Find three consecutive aligned input fields. Skip the offsets above them."""
    from itertools import combinations
    groups = []
    fields = sorted(set(boxes), key=lambda b:(b[1], b[0]))
    for a, b, c in combinations(fields[:32], 3):
        xs, ys, widths, heights = map(np.array, zip(a, b, c))
        delta = np.diff(ys)
        if (np.ptp(xs) < .03*w and np.ptp(delta) <= .015*w and
                min(delta) > .045*w and max(delta) < .12*w and
                min(heights) > .026*w and max(widths) < .22*w):
            groups.append((a, b, c))
    if not groups:
        return None
    last = max(g[2][1] for g in groups)
    # If there is a fourth aligned control below the dimensions, it is
    # normally the scale switch. Prefer the start of the last block.
    cluster = [g for g in groups if last-g[2][1] < .09*w]
    return min(cluster, key=lambda g:(g[0][1], -sum(o[2] for o in g)))


def _panel(gray, rect):
    w = gray.width-rect[2]
    if w < 90:
        return None
    group = _triple(_fields(gray, rect), w)
    if not group:
        return None
    # In the compact property grid the row order is W,H,D. The wider
    # resize form has W,D,H. Require geometry validation in either case.
    compact = (group[0][0]-rect[2])/w > .5
    parts = []
    for x, y, width, h in group:
        if compact:
            x = max(x, group[1][0]-1)
        part = gray.crop((x, y-1, x+width, y+h+1))
        parts.append(part)
    for s in (5, 6, 4):
        stride = (max(p.height for p in parts)+6)*s
        atlas = Image.new('L', ((max(p.width for p in parts)+12)*s, stride*3), 255)
        for i, part in enumerate(parts):
            patch = part.resize((part.width*s, part.height*s), Image.Resampling.LANCZOS)
            atlas.paste(ImageOps.autocontrast(patch), (6*s, i*stride+s*3))
        values = _ocr(atlas, True).replace(',', '.').split()
        if len(values) == 3 and all(re.fullmatch(r'\d{2,4}(?:\.\d{1,2})?', v) for v in values):
            dims = list(map(float, values))
            if not compact:
                dims[1], dims[2] = dims[2], dims[1]
            return dims


def parse_footer(text):
    text = re.sub(r'\s+', '', text)
    match = re.search(r'[(](\d{2,4}(?:[.,]\d+)?)[xX×](\d{2,4}(?:[.,]\d+)?)[xX×](\d{2,4}(?:[.,]\d+)?)[)}]', text)
    return [float(v.replace(',', '.')) for v in match.groups()] if match else None


def dimensions(image, rect):
    """Return independent readings. The footer can contain the original catalog size."""
    im = image.convert('L')
    w, h = im.size
    strip = im.crop((0, round(h*.95), round(w*.8), h))
    strip = strip.resize((strip.width*4, strip.height*4), Image.Resampling.LANCZOS)
    return dict(panel=_panel(im, rect), footer=parse_footer(_ocr(strip)))


def prepare(source, out, *, ocr=False):
    """Create reference files only. The user can inspect them before modeling."""
    with Image.open(source) as image:
        rect = viewport(image)
        report = dict(viewport=rect)
        if ocr:
            readings = dimensions(image, rect)
            panel, footer = readings['panel'], readings['footer']
            report['dimensions_mm'] = readings
            report['dimension_conflict'] = (panel != footer if panel and footer else None)
        out.mkdir(parents=True, exist_ok=False)
        image.crop(rect).convert('RGB').save(out/'viewport.png')
        (out/'reference.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path)
    cli.add_argument('--out', type=Path, required=True, help='New directory for reference files')
    cli.add_argument('--ocr', action='store_true', help='Read dimensions with SciPy and Tesseract')
    args = cli.parse_args()
    try:
        report = prepare(args.source, args.out, ocr=args.ocr)
    except (OSError, ValueError, ImportError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
    print(json.dumps(report))


if __name__ == '__main__':
    main()
