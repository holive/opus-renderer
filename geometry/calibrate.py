"""Fit perspective poses from measured, upright image landmarks."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from bob_review import camera
from review import intake


def dimensions(path):
    with Image.open(path) as image:
        w, h = image.size
        return (h, w) if image.getexif().get(274) in (5, 6, 7, 8) else (w, h)


def project(spec, points, size):
    """Bob projection. Return upright pixels and signed optical depth."""
    values, ortho = camera(spec)
    eye, right, up, forward = np.reshape(values[:12], (4, 3))
    span, sx, sy, near = values[12:]
    w, h = size
    delta = np.asarray(points, dtype=float) - eye
    depth = delta @ forward
    scale = w / span if ortho else w / (span * np.maximum(depth, near))
    uv = np.stack((w * (.5 - sx) + scale * (delta @ right),
                   h * .5 + w * sy - scale * (delta @ up)), axis=-1)
    return uv, depth


def fit(spec, rows, size, level=False):
    from scipy.optimize import least_squares

    data = np.asarray(rows, dtype=float)
    if data.ndim != 2 or data.shape[1] != 5 or len(data) < 6 or not np.isfinite(data).all():
        raise ValueError('Provide at least six finite [X,Y,Z,u,v] anchors')
    xyz, uv = data[:, :3], data[:, 3:]
    for group in (xyz, uv):
        if len(np.unique(group, axis=0)) != len(data) or np.linalg.matrix_rank(group - group[0]) < 2:
            raise ValueError('Use distinct, non-collinear anchors')
    if (uv < 0).any() or (uv >= size).any():
        raise ValueError('Anchor outside the reference')
    params, ortho = camera(spec)
    if ortho or abs(params[11]) > .99999:
        raise ValueError('Fit a nonvertical perspective camera')
    length = np.linalg.norm(np.subtract(spec['eye'], spec['target']))
    initial = [*spec['eye'], math.atan2(params[9], params[10]), math.log(spec['lens'])]
    if not level:
        initial.append(math.asin(params[11]))

    def pose(v):
        yaw, pitch = v[3], 0. if level else v[5]
        direction = np.array([math.sin(yaw)*math.cos(pitch),
                              math.cos(yaw)*math.cos(pitch), math.sin(pitch)])
        return dict(spec, eye=v[:3].tolist(), target=(v[:3]+length*direction).tolist(),
                    lens=math.exp(v[4]))

    def residual(v):
        pred, depth = project(pose(v), xyz, size)
        return np.r_[(pred - uv).ravel(), np.minimum(0., depth - params[-1]) * size[0]]

    limit = [] if level else [1.565]
    result = least_squares(residual, initial, loss='soft_l1', f_scale=3.,
                           bounds=([-np.inf]*4 + [0.] + [-x for x in limit],
                                   [np.inf]*4 + [math.log(1000)] + limit))
    if not result.success or np.linalg.matrix_rank(result.jac) < len(initial):
        raise ValueError('Camera fit is degenerate or failed to converge')
    fitted = pose(result.x)
    pred, depth = project(fitted, xyz, size)
    if (depth < params[-1]).any() or (depth > 500).any():
        raise ValueError('Calibrated anchors outside clipping range')
    return fitted, np.abs(pred - uv).max(axis=1)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('anchors', type=Path)
    cli.add_argument('--out', required=True, type=Path)
    cli.add_argument('--level', action='store_true')
    args = cli.parse_args()
    try:
        if args.out.resolve().parent != args.project.resolve().parent:
            raise ValueError('Keep the output next to the source for relative paths')
        job = intake(args.project.resolve())
        data = json.loads(args.project.read_text())
        anchors = json.loads(args.anchors.read_text())
        if not isinstance(anchors, dict) or not anchors or 'cameras' not in data:
            raise ValueError('Expected a Bob project and an anchor map')
        refs = {r['camera']: dimensions(r['path']) for r in job['views']}
        for name, rows in anchors.items():
            fitted, errors = fit(data['cameras'][name], rows, refs[name], args.level)
            data['cameras'][name] = fitted
            data.setdefault('calibration_pixels', {})[name] = [row[3:] for row in rows]
            print(f'{name} fit only, {len(rows)} anchors, median {np.median(errors):.2f} px, '
                  f'max {max(errors):.2f} px')
        with args.out.open('x', encoding='utf8') as file:
            json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
    except (ValueError, OSError, TypeError, KeyError, ImportError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()
