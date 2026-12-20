"""Estimate Bob landmarks from fixed cameras and upright source pixels."""
import argparse
import json
from pathlib import Path

import numpy as np

from bob_review import camera, unit
from calibrate import dimensions, project
from review import intake


def ray(spec, size, pixel):
    """Invert calibrate.project, using horizontal sensor fit for both shifts."""
    values, ortho = camera(spec)
    eye, right, up, forward = np.reshape(values[:12], (4, 3))
    span, sx, sy, _ = values[12:]
    w, h = size
    uv = np.asarray(pixel, dtype=float)
    if uv.shape != (2,) or not ((uv >= 0) & (uv < size)).all():
        raise ValueError('Use [u,v] inside the upright reference')
    offset = span / w * ((uv[0] - w*(.5-sx))*right + (h*.5 + w*sy - uv[1])*up)
    return (eye + offset, forward) if ortho else (eye, unit(forward + offset))


def intersect(rays, plane):
    if plane is not None:
        if len(rays) != 1:
            raise ValueError('Use one pixel with a known plane')
        coeff = np.asarray(plane, dtype=float)
        if coeff.shape != (4,) or not np.isfinite(coeff).all():
            raise ValueError('Use plane [a,b,c,d] for aX+bY+cZ=d')
        origin, direction = rays[0]
        normal = coeff[:3]
        denom = normal @ direction
        if abs(denom) <= 1e-3 * np.linalg.norm(normal):
            raise ValueError('Invalid plane or grazing ray')
        return origin + direction * ((coeff[3] - normal @ origin) / denom)

    if len(rays) < 2:
        raise ValueError('Supply two or more views or one known plane')
    # Project onto each ray's perpendicular plane to minimize squared
    # distances in metres. Discard configurations with weak depth constraints.
    matrices = [np.eye(3) - np.outer(d, d) for _, d in rays]
    rhs = [m @ origin for m, (origin, _) in zip(matrices, rays)]
    xyz, _, rank, _ = np.linalg.lstsq(np.vstack(matrices), np.concatenate(rhs), rcond=1e-3)
    if rank < 3:
        raise ValueError('Degenerate rays. Choose more widely separated angles')
    return xyz


def measure(cameras, sizes, pixels, plane=None):
    if not isinstance(pixels, dict):
        raise ValueError('Map each camera name to one pixel')
    rays = [ray(cameras[name], sizes[name], uv) for name, uv in pixels.items()]
    xyz = intersect(rays, plane)
    views = {}
    for name, uv in pixels.items():
        pred, depth = project(cameras[name], xyz, sizes[name])
        if not cameras[name].get('near', .01) <= depth <= 500:
            raise ValueError(f'{name} clipped point')
        if not ((pred >= 0) & (pred < sizes[name])).all():
            raise ValueError(f'{name} projection outside image')
        views[name] = dict(projected=pred.tolist(), max_error_px=float(np.max(np.abs(pred-uv))))
    return dict(xyz=xyz.tolist(), views=views)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('points', type=Path)
    cli.add_argument('--px', type=float, required=True, help='maximum reprojection error per axis')
    args = cli.parse_args()
    try:
        job = intake(args.project.resolve())
        points = json.loads(args.points.read_text())
        if not isinstance(points, dict) or not points or not 0 < args.px < float('inf'):
            raise ValueError('Supply named points and a positive pixel tolerance')
        sizes = {r['camera']: dimensions(r['path']) for r in job['views'] + job['plans']}
        results = {}
        for key, point in points.items():
            try:
                result = measure(job['cameras'], sizes, **point)
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f'{key}: {exc}') from exc
            result['within_tolerance'] = all(v['max_error_px'] <= args.px for v in result['views'].values())
            results[key] = result
        print(json.dumps(results, indent=2, allow_nan=False))
        return 0 if all(r['within_tolerance'] for r in results.values()) else 1
    except (ValueError, OSError, TypeError, KeyError, AttributeError, np.linalg.LinAlgError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
