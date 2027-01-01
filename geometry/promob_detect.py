"""Conservative helpers for Promob desktop screenshots. Pixel coordinates refer to the full screenshot."""
import io
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as nd


def viewport(image):
    """Look for long straight frame edges, then the tab strip below the canvas."""
    g = np.asarray(image.convert('L'), dtype=float)
    h, w = g.shape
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


def _edges(rgb):
    g = rgb.mean(2)
    red = np.minimum(rgb[:, :, 0]-rgb[:, :, 1], rgb[:, :, 0]-rgb[:, :, 2])
    # Fine ink and edges of flat panels. Suppress broad textured areas.
    valley = nd.maximum_filter(g, 5)-g
    return ((valley > 44) & (g < 177)) | (red > 56)


def _lines(mask):
    """Peaks in slope/intercept space, refined on the longest supported run."""
    h, w = mask.shape
    yy, xx = np.nonzero(mask)
    if len(xx) < 25 or len(xx) > .22*h*w:
        return []
    slopes = np.linspace(-.62, .62, 157)
    dx = xx-w/2
    votes = np.array([np.bincount(np.rint(yy-m*dx).astype(int)+w, minlength=h+2*w)
                    for m in slopes])
    votes = nd.gaussian_filter1d(votes.astype(float), .85, axis=1)
    peaks = np.where((votes == nd.maximum_filter(votes, (9, 11))) & (votes > .067*w))
    lines = []
    for i, j in sorted(zip(*peaks), key=lambda p:-votes[p])[:55]:
        m, b = slopes[i], j-w-slopes[i]*w/2
        for _ in range(2):
            ok = abs(yy-(xx*m+b)) < 1.9
            good = np.bincount(xx[ok], minlength=w) > 0
            runs = nd.find_objects(nd.label(nd.binary_closing(good, np.ones(8)))[0])
            if not runs:
                break
            sl = max(runs, key=lambda s:s[0].stop-s[0].start)[0]
            ok &= (xx >= sl.start) & (xx < sl.stop)
            if ok.sum() < 10:
                break
            m, b = np.polyfit(xx[ok], yy[ok], 1)
        else:
            x0, x1 = sl.start, sl.stop-1
            if x1-x0 > .1*w and good[sl].mean() > .68:
                lines.append(np.array([x0, m*x0+b, x1, m*x1+b]))
    return sorted(lines, key=lambda l:l[0]-l[2])


def _at(line, x):
    a, b, c, d = line
    return b+(x-a)*(d-b)/(c-a)


def _cross(horizontal, vertical):
    u, v = horizontal, vertical
    m = (u[3]-u[1])/(u[2]-u[0])
    n = (v[3]-v[1])/(v[2]-v[0])
    x = (_at(v, 0.)+n*_at(u, 0.))/(1-m*n)
    return np.array([x, _at(u, x)])


def _front(edges):
    h, w = edges.shape
    horizontals = _lines(edges)[:24]
    verticals = _lines(edges.T)[:24]
    options = []
    for top in horizontals:
        width = top[2]-top[0]
        if width < .2*w:
            continue
        for left in verticals:
            if abs(left[1]-top[0])+abs(left[0]-top[1]) > .12*width:
                continue
            for right in verticals:
                if abs(right[1]-top[2])+abs(right[0]-top[3]) > .12*width:
                    continue
                a, b = _cross(top, left), _cross(top, right)
                for base in horizontals:
                    c, d = _cross(base, left), _cross(base, right)
                    if min(c[1]-a[1], d[1]-b[1]) < .2*h or d[0]-c[0] < .45*width:
                        continue
                    if base[0] > c[0]+.05*width or base[2] < d[0]-.05*width:
                        continue
                    gap = np.linalg.norm([c-left[3:1:-1], d-right[3:1:-1]])
                    if gap > .10*width or max(abs(left[0]-a[1]), abs(right[0]-b[1])) > .072*width:
                        continue
                    penalty = gap+np.linalg.norm([left[0]-a[1], right[0]-b[1]])+np.linalg.norm([a-top[:2], b-top[2:]])
                    area = (b[0]-a[0])*(c[1]+d[1]-a[1]-b[1])*.5
                    options.append((area/(1+6*penalty/width), np.array([a, b, c, d])))
    if not options:
        raise ValueError('No isolated rectangular module')
    return max(options, key=lambda p:p[0])[1], verticals


def _back(edges, front, verticals):
    # Estimate the rear edge independently of the cabinet dimensions or camera fit.
    a, b = front[:2]
    w = b[0]-a[0]
    m = (b[1]-a[1])/w
    x = np.arange(edges.shape[1])
    y = nd.median_filter(edges.argmax(0), size=7).astype(float)
    valid = (x > a[0]-.20*w) & (x < b[0]+.20*w) & (y > 0) & (y < a[1]+m*(x-a[0])-6)
    if valid.sum() < .32*w:
        raise ValueError('Top face not visible')
    candidates = []
    for slope in np.arange(min(0, m)-.04, max(0, m)+.04, .003):
        intercepts = y[valid]-slope*x[valid]
        h = np.bincount(np.rint(intercepts-intercepts.min()).astype(int))
        count = nd.gaussian_filter1d(h.astype(float), 1.0)
        candidates.append((count.max(), slope, count.argmax()+intercepts.min()))
    _, slope, base = max(candidates)
    use = valid & (abs(y-slope*x-base) < 2.4)
    if use.sum() < .30*w:
        raise ValueError('No continuous rear edge')
    slope, base = np.polyfit(x[use], y[use], 1)
    rear = np.array([0., base+1, 1., base+1+slope])
    ends = []
    for point, sign in ((a, 1), (b, -1)):
        # If a side is visible, its far vertical edge meets the rear line.
        sides = []
        for line in verticals:
            p = _cross(rear, line)
            if .025*w < (point[0]-p[0])*sign < .55*w and line[2]-line[0] > .26*w:
                if np.linalg.norm(line[1::-1]-p) < .055*w:
                    sides.append((line[2]-line[0], p))
        if sides:
            ends.append(max(sides, key=lambda pair:pair[0])[1])
            continue
        # Otherwise extrapolate the sloping side of the top silhouette.
        u = (x-point[0])*sign
        upper = y-slope*x-base
        keep = (u >= 0) & (u < .52*w) & (upper > 1.3) & (y <= point[1]+1) & (y > 0)
        if keep.sum() < 5:
            raise ValueError('Incomplete side of top surface')
        # Find the strongest diagonal leaving this corner, excluding horizontal clutter.
        steps = np.arange(3, .52*w, .25)
        gradient = (_at(rear, point[0]+sign*steps)-point[1])/steps
        residual = abs(y[keep, None]+1-point[1]-u[keep, None]*gradient)
        best = np.argmax((residual < 1.8).sum(0))
        match = residual[:, best] < 2.
        if match.sum() < 5:
            raise ValueError('Rear corner not supported')
        xx, yy = x[keep][match], y[keep][match]+1
        side = np.sum((xx-point[0])*(yy-point[1]))/np.sum((xx-point[0])**2)
        if abs(side-slope) < .08:
            raise ValueError('Ambiguous rear corner')
        end = point[0]+(_at(rear, point[0])-point[1])/(side-slope)
        ends.append(np.array([end, _at(rear, end)]))
    return ends


def corners(image, rect):
    rgb = np.array(image.crop(rect).convert('RGB'), dtype=float)
    edges = _edges(rgb)
    edges[:3] = edges[:, :3] = edges[:, -3:] = False
    front, verticals = _front(edges)
    # A red selection outline and the door edge may be a few pixels apart.
    # Centre on this band only when the overlay covers both ends.
    r, g, b = rgb.transpose(2, 0, 1)
    yy, xx = np.nonzero((r-g > 50) & (r-b > 50))
    a, b = front[:2]
    t = (xx-a[0])/(b[0]-a[0])
    residual = yy-a[1]-(b[1]-a[1])*t
    use = (t >= 0) & (t <= 1) & (abs(residual) < 6)
    if np.unique(xx[use]).size > .24*(b[0]-a[0]) and np.ptp(t[use]) > .75:
        slope, intercept = np.polyfit(t[use], residual[use], 1)
        front[:2, 1] += .5*np.array([intercept, slope+intercept])
    # At a narrow-angle corner prefer the observed endpoint of the upright
    # when the top line extrapolates beyond the first visible pixel.
    for pt in front[:2]:
        near = [v for v in verticals if v[2]-v[0] > .30*edges.shape[0] and np.linalg.norm(v[1::-1]-pt) < 5]
        if near:
            longest = max(near, key=lambda v:v[2]-v[0])
            if longest[0] > pt[1]:
                pt[:] = longest[1::-1]
    rear = _back(edges, front, verticals)
    return (np.vstack([front, rear])+rect[:2]).tolist()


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
