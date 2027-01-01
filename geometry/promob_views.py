"""Find overlapping views by local gradient matches. A plane is not a 3D pose."""
import numpy as np
from scipy import ndimage as nd


def features(image):
    """Upright gradient histograms at three scales. Use images without UI."""
    a = np.asarray(image.convert('L'), dtype=np.float32)
    points, descriptors = [], []
    for scale in (1., .72, .5):
        g = nd.zoom(a, scale, order=1)
        if min(g.shape) < 48:
            continue
        y, x = np.gradient(nd.gaussian_filter(g, 1))
        xx, xy, yy = [nd.gaussian_filter(v, 1.6) for v in (x*x, x*y, y*y)]
        score = xx*yy - xy*xy - .045*(xx+yy)**2
        peaks = np.argwhere((score == nd.maximum_filter(score, 7)) & (score > 8))
        if not len(peaks):
            continue
        peaks = peaks[np.argsort(-score[tuple(peaks.T)])[:850]]
        peaks = peaks[((peaks >= 11) & (peaks < np.array(g.shape)-11)).all(1)]
        if not len(peaks):
            continue
        angle = np.arctan2(y, x) * (4/np.pi)
        weight = np.hypot(x, y)
        # Smooth gradients into a 4x4 grid of local directional distributions.
        offsets = np.arange(-9, 10, 6)
        row = peaks[:, 0, None, None] + offsets[:, None]
        col = peaks[:, 1, None, None] + offsets[None, :]
        parts = []
        for i in range(8):
            delta = abs((angle-i+4) % 8 - 4)
            hist = nd.gaussian_filter(weight*np.maximum(0, 1-delta), 3)
            parts.append(hist[row, col])
        desc = np.stack(parts, axis=-1).reshape(len(peaks), -1)
        desc = np.sqrt(desc / np.maximum(desc.sum(1, keepdims=True), 1.e-6))
        descriptors.append(desc)
        points.append(peaks[:, ::-1] * (np.array(a.shape[::-1])-1)/(np.array(g.shape[::-1])-1))
    if not points:
        return np.empty((0, 2)), np.empty((0, 128))
    return np.vstack(points), np.vstack(descriptors)


def pairs(first, second):
    p, a = first
    q, b = second
    if min(len(a), len(b)) < 2:
        return np.empty((0, 2, 2))
    d = np.maximum(0, 2-2*(a @ b.T))
    j = d.argmin(1)
    i = np.arange(len(a))
    good = (d.argmin(0)[j] == i) & (d[i, j] < .8**2*np.partition(d, 1, axis=1)[:, 1])
    taken = []
    for k in np.argsort(d[i,j]):
        if good[k] and all(np.linalg.norm(p[k]-p[l]) > 6 and np.linalg.norm(q[j[k]]-q[j[l]]) > 6 for l in taken):
            taken.append(k)
        if len(taken) >= 240:
            break
    return np.stack((p[taken], q[j[taken]]), axis=1)


def _model(p, q):
    x = np.column_stack((p, np.ones(len(p))))
    zero = np.zeros_like(x)
    a = np.block([[x, zero], [zero, x]])
    a = np.column_stack((a, -np.tile(p, (2, 1))*q.T.reshape(-1, 1)))
    v, _, rank, _ = np.linalg.lstsq(a, q.T.ravel(), rcond=None)
    if rank < 8:
        raise ValueError('Degenerate point configuration')
    return np.append(v, 1).reshape(3, 3)


def transfer(h, points):
    a = np.column_stack((points, np.ones(len(points)))) @ h.T
    z = a[:, 2:]
    return a[:, :2]/np.where(abs(z) > 1.e-8, z, np.nan)


def overlap(first, second):
    """Return a candidate dominant plane and its support, never a camera."""
    matches = pairs(first, second)
    result = dict(matches=len(matches), overlap_candidate=False)
    if len(matches) < 8:
        return result
    p, q = matches.transpose(1, 0, 2)
    rng = np.random.default_rng(1749)
    best = np.zeros(len(p), dtype=bool)
    for _ in range(640):
        subset = rng.choice(len(p), 4, replace=False)
        try:
            h = _model(p[subset], q[subset])
        except ValueError:
            continue
        support = np.linalg.norm(transfer(h, p)-q, axis=1) < 3
        if support.sum() > best.sum():
            best = support
    if best.sum() < 8:
        return result
    try:
        h = _model(p[best], q[best])
        inv = np.linalg.inv(h)
    except (ValueError, np.linalg.LinAlgError):
        return result
    errors = np.maximum(np.linalg.norm(transfer(h, p)-q, axis=1),
                        np.linalg.norm(transfer(inv, q)-p, axis=1))
    mask = errors < 3
    if mask.sum() < 8:
        return result
    # Reject a tiny cluster such as a badge or a watermark.
    spread = min(np.linalg.svd(u[mask]-u[mask].mean(0), compute_uv=False)[-1]/np.sqrt(mask.sum())
                 for u in (p,q))
    result.update(inliers=int(mask.sum()), median_px=float(np.median(errors[mask])),
                  overlap_candidate=bool(mask.sum() >= 12 and mask.mean() >= .3 and spread > 20),
                  homography=h.tolist())
    return result
