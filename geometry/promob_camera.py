"""Fit an upright perspective V2 camera to a measured rectangular cabinet.

Pixel coordinates are in the original screenshot, with the origin at top left.
World axes are X right, Y into the cabinet, Z up, in metres. The origin is
the centre of the front face. Only use accepted cameras automatically.
"""
import numpy as np
from scipy.optimize import least_squares

from bob_review import camera


def _numbers(value, shape, label):
    a = np.asarray(value)
    if a.shape != shape or a.dtype.kind not in 'iuf' or not np.isfinite(a).all():
        raise ValueError(f'Invalid {label}, expected finite numbers of shape {shape}')
    return a.astype(float)


def _spec(v, center, size):
    # Horizontal sensor fit, with both lens shifts expressed in image widths.
    u, z, distance, yaw, pitch, focal = v
    forward = np.array([np.sin(yaw)*np.cos(pitch), np.cos(yaw)*np.cos(pitch), np.sin(pitch)])
    right = np.array([np.cos(yaw), -np.sin(yaw), 0.])
    eye = -distance*forward - u*right - z*np.cross(right, forward)
    width, height = size
    shift = [.5-center[0]/width, (center[1]-height/2)/width]
    return dict(eye=eye.tolist(), target=(eye+forward).tolist(),
                lens=float(36*focal/width), shift=list(map(float, shift)))


def _project(spec, size, xyz):
    params, _ = camera(spec)
    eye, right, up, forward = np.reshape(params[:12], (4, 3))
    span, sx, sy, _ = params[12:]
    w, h = size
    q = xyz-eye
    depth = q @ forward
    # Keep trial steps finite. A clipped solution is never accepted.
    pixels = np.column_stack((q @ right, -q @ up)) * (w/span)
    return pixels / np.maximum(depth[:, None], 1.e-6) + [w*(.5-sx), h/2+w*sy], depth


def calibrate(size, viewport, corners, dimensions):
    """Return JSON-ready diagnostics and two V2 specs. Raises ValueError on bad input.

    size = [width, height], viewport = [left, top, right, bottom], exclusive.
    corners = six [x, y] pairs, each row left then right, in this order:
    front top, front bottom, rear top. dimensions = [width, height, depth] mm.
    Holdout errors both_px and single_px are always ordered by the tested
    corner (left then right). Neither holdout uses the final six-point fit.
    """
    size = _numbers(size, (2,), 'size')
    rect = _numbers(viewport, (4,), 'viewport')
    uv = _numbers(corners, (6, 2), 'corners')
    dims = _numbers(dimensions, (3,), 'dimensions')
    lower, upper = rect[:2], rect[2:]
    crop = upper-lower
    if (np.any(size != np.floor(size)) or np.any(rect != np.floor(rect))
            or np.any(size > 1.e6) or np.any(lower < 0)
            or np.any(upper > size) or np.any(crop < 2)):
        raise ValueError('Invalid viewport or screenshot size')
    if np.any(uv < lower) or np.any(uv >= upper):
        raise ValueError('Corners must lie inside the viewport in screenshot pixels')
    if np.any(dims <= 0) or np.any(dims > 500000):
        raise ValueError('Expected positive dimensions in millimetres within the V2 scene range')
    if np.any(uv[::2, 0] >= uv[1::2, 0]) or np.any(uv[:2, 1] >= uv[2:4, 1]):
        raise ValueError('Check left/right and top/bottom corner order')
    w, h, d = dims / 1000
    xyz = np.array([[-w/2, 0, h/2], [w/2, 0, h/2],
                    [-w/2, 0, -h/2], [w/2, 0, -h/2],
                    [-w/2, d, h/2], [w/2, d, h/2]])
    center = (upper+lower)/2
    top, bottom, left, right = np.linalg.norm(uv[[1, 3, 2, 3]]-uv[[0, 2, 0, 1]], axis=1)
    if min(top, bottom, left, right) < 1:
        raise ValueError('Degenerate front face')
    focal = .8*crop[0]
    dist = np.clip(focal*w/top, .02, 450.)
    u, z = (uv[:4].mean(axis=0)-center)*[1, -1]*dist/focal
    initial = [u, z, dist, -.4 if right > left else .4, -.35, focal]
    bounds = ([-500, -500, .001, -1.49, -1.49, .05*crop[0]],
              [500, 500, 500, 1.49, 1.49, 20*crop[0]])
    issues = []

    def fit(indices, start):
        def residual(v):
            pixels, _ = _project(_spec(v, center, size), size, xyz[indices])
            return (pixels-uv[indices]).ravel()

        sol = least_squares(residual, start, bounds=bounds, x_scale='jac', max_nfev=300)
        spec = _spec(sol.x, center, size)
        projected, depth = _project(spec, size, xyz)
        if not sol.success or sol.active_mask.any():
            issues.append('O ajuste não convergiu no interior dos limites de câmera.')
        if depth.min() <= .01 or depth.max() >= 500 or spec['eye'][1] >= 0:
            issues.append('A câmera está fora da faixa visível da face frontal.')
        return sol, projected, np.linalg.norm(projected-uv, axis=1)

    front = [0, 1, 2, 3]
    base, predicted, error = fit(front, initial)
    both = error[4:]
    single = [fit(front+[9-j], base.x)[2][j] for j in (4, 5)]
    final, projected, final_error = fit(list(range(6)), base.x)
    full = _spec(final.x, center, size)
    rms = float(np.sqrt(np.mean(final_error**2)))
    front_rms = float(np.sqrt(np.mean(error[:4]**2)))

    # Heuristics in original pixels, scaled to the object rather than UI size.
    # With near-parallel projections a small residual can hide a free focal length.
    tolerance = max(2., .01*max(top, bottom, left, right))
    parallax = np.linalg.norm(uv[4:]-uv[:2], axis=1)
    if min(top, bottom, left, right) < 32 or min(parallax) < 3*tolerance:
        issues.append('O módulo ou o deslocamento das quinas do fundo é pequeno demais.')
    if np.linalg.matrix_rank(base.jac) < 6 or np.linalg.norm(np.linalg.pinv(base.jac)[5]) > .25*base.x[5]:
        issues.append('A vista frontal não determina a distância focal com estabilidade.')
    if full['eye'][2] <= h/2:
        issues.append('A câmera não vê o topo do módulo.')
    if max(front_rms, rms) > tolerance/2:
        issues.append('Confira as quinas frontais e o centro da área 3D.')
    if max(max(both), max(single)) > tolerance:
        issues.append('A profundidade não confere. Revise medidas, área 3D e quinas traseiras.')
    issues = list(dict.fromkeys(issues))
    return dict(accepted=not issues, quality='review' if issues else 'accepted',
                reason=' '.join(issues) or 'As quinas reservadas confirmam a projeção dentro da tolerância.',
                ambiguities=['A escala absoluta depende das medidas informadas.',
                             'O modelo presume câmera sem rotação lateral e centro óptico no centro da área 3D.'] + issues,
                camera_full=full, camera_crop=_spec(final.x, crop/2, crop),
                focal_px=float(final.x[5]), projected=projected.tolist(), rms_px=rms,
                validation=dict(front_rms_px=front_rms, both_px=both.tolist(),
                                single_px=list(map(float, single)), mean_px=float(np.mean(both)),
                                predicted=predicted.tolist(), tolerance_px=float(tolerance)))
