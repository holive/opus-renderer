"""Fit perspective cameras, optionally refining shared metric landmarks."""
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


def remember(data, camera_name, pixels):
    # Earlier fits also informed this model. Do not promote their clicks to
    # independent checks just because another calibration superseded them.
    saved = data.setdefault('calibration_pixels', {}).setdefault(camera_name, [])
    for pixel in pixels:
        if pixel not in saved:
            saved.append(pixel)


def joint_fit(data, job, anchors, args):
    from joint import refine

    sizes = {r['camera']: dimensions(r['path']) for r in job['views'] + job['plans']}
    if not set(args.fixed) <= sizes.keys():
        raise ValueError('--fixed expects a reference or plan camera')
    sigma = 2.0 if args.pixel_sigma is None else args.pixel_sigma
    fit_result = refine(data['cameras'], sizes, anchors, fixed=args.fixed,
                        lock_lens=args.lock_lens, pixel_sigma=sigma)
    data['cameras'] = fit_result.pop('cameras')
    residuals = []
    for name, anchor in anchors.items():
        for view, uv in anchor['pixels'].items():
            remember(data, view, [uv])
            pred, _ = project(data['cameras'][view], fit_result['points'][name], sizes[view])
            residuals.append((float(np.max(np.abs(pred - uv))), view, name))
    fit_result['worst_marks'] = [
        dict(camera=view, point=name, max_error_px=error)
        for error, view, name in sorted(residuals, reverse=True)[:10]]
    fit_result['pixel_sigma'] = sigma
    data['joint_fit'] = fit_result
    print(f"Joint fit only, {len(residuals)} marks, median "
          f"{fit_result['initial_median_px']:.2f} -> {fit_result['median_px']:.2f} px")
    error, view, name = max(residuals)
    print(f"Worst mark: {name} in {view}, {error:.2f} px")
    if args.max_px is not None and error > args.max_px:
        raise ValueError('Joint fit exceeds --max-px. Recheck the marks and constraints.')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('anchors', type=Path)
    cli.add_argument('--out', required=True, type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--level', action='store_true')
    mode.add_argument('--joint', action='store_true', help='Fit views and shared landmarks together')
    cli.add_argument('--fixed', action='append', default=[], metavar='CAMERA',
                     help='Hold this reference camera fixed in a joint fit. Repeat as needed.')
    cli.add_argument('--lock-lens', action='store_true', help='Keep supplied focal lengths')
    cli.add_argument('--pixel-sigma', type=float, help='Expected marking noise per axis in px (default 2)')
    cli.add_argument('--max-px', type=float, help='Reject a joint fit exceeding this per-axis error')
    args = cli.parse_args()
    if not args.joint and (args.fixed or args.lock_lens or args.pixel_sigma is not None or args.max_px is not None):
        cli.error('--fixed, --lock-lens, --pixel-sigma and --max-px require --joint')
    if args.max_px is not None and not 0 < args.max_px < math.inf:
        cli.error('--max-px must be finite and positive')
    try:
        if args.out.resolve().parent != args.project.resolve().parent:
            raise ValueError('Keep the output next to the source for relative paths')
        job = intake(args.project.resolve())
        data = json.loads(args.project.read_text())
        anchors = json.loads(args.anchors.read_text())
        if not isinstance(anchors, dict) or not anchors or 'cameras' not in data:
            raise ValueError('Expected a Bob project and an anchor map')
        if args.joint:
            joint_fit(data, job, anchors, args)
        else:
            data.pop('joint_fit', None)
            refs = {r['camera']: dimensions(r['path']) for r in job['views']}
            for name, rows in anchors.items():
                fitted, errors = fit(data['cameras'][name], rows, refs[name], args.level)
                data['cameras'][name] = fitted
                remember(data, name, [row[3:] for row in rows])
                print(f'{name} fit only, {len(rows)} anchors, median {np.median(errors):.2f} px, '
                      f'max {max(errors):.2f} px')
        encoded = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
        with args.out.open('x', encoding='utf8') as file:
            file.write(encoded)
    except (ValueError, OSError, TypeError, KeyError, ImportError, AttributeError, np.linalg.LinAlgError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()
