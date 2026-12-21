"""Estimate Bob landmarks from fixed cameras and upright source pixels."""
import argparse
import json
from itertools import combinations
from numbers import Real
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


def _robust(cameras, sizes, pixels, rays, plane, pixel_sigma):
    """Fit whole marks in pixel space. Noise is independent per image axis."""
    if isinstance(pixel_sigma, bool) or not isinstance(pixel_sigma, Real) or not 0 < pixel_sigma < np.inf:
        raise ValueError('Supply a positive, finite pixel sigma')
    if not rays or (plane is None and len(rays) < 2):
        raise ValueError('Supply two or more views or one known plane')
    if plane is not None and len(rays) != 1:
        raise ValueError('Use one pixel with a known plane')
    names = list(pixels)
    uv = np.array(list(pixels.values()), dtype=float)
    size = np.array([sizes[k] for k in names])
    if size.shape != uv.shape or not np.isfinite(size).all() or (size <= 0).any():
        raise ValueError('Supply a positive width and height per camera')
    # Vectorized calibrate.project and its exact derivative in px/m.
    specs = [camera(cameras[k]) for k in names]
    values = np.array([v for v, _ in specs])
    ortho = np.array([o for _, o in specs])
    eye, right, up, forward = values[:, :12].reshape(-1, 4, 3).transpose(1, 0, 2)
    span, sx, sy, near = values[:, 12:].T
    w, h = size.T
    center = np.column_stack((w*(.5-sx), h*.5 + w*sy))
    dz = np.where(ortho[:, None], 0., forward)
    axes = np.stack((right, -up), axis=1) * (w/span)[:, None, None]

    def evaluate(xyz):
        delta = xyz - eye
        depth = np.sum(delta*forward, axis=1)
        scale = np.where(ortho, 1., np.maximum(depth, near))
        offset = np.sum(axes*delta[:, None, :], axis=2) / scale[:, None]
        pred = center + offset
        jac = (axes - offset[:, :, None]*dz[:, None, :]) / scale[:, None, None]
        visible = (near <= depth) & (depth <= 500) & ((pred >= 0) & (pred < size)).all(axis=1)
        return pred, depth, visible, jac

    def inverse(jac):
        # Reject weak depth constraints before computing a covariance.
        u, s, vt = np.linalg.svd(jac, full_matrices=False)
        if s[-1] <= 1e-3*s[0]:
            raise ValueError('Degenerate projection. Choose more widely separated angles')
        return (vt.T / s) @ u.T

    def fit(group):
        xyz = intersect([rays[i] for i in group], plane)
        indices = list(group)
        if plane is not None:
            # The two free coordinates lie in the plane's tangent space.
            basis = np.linalg.svd(np.asarray(plane, dtype=float)[None, :3])[2][1:].T
        else:
            basis = np.eye(3)
        for _ in range(20):
            pred, depth, visible, jac = evaluate(xyz)
            if (depth[indices] < near[indices]).any() or (depth[indices] > 500).any():
                raise ValueError('Fit contains a clipped point')
            gain = basis @ inverse(jac[indices].reshape(-1, 3) @ basis)
            residual = pred - uv
            step = gain @ residual[indices].ravel()
            if np.linalg.norm(step) <= 1e-10:
                if not visible[indices].all():
                    raise ValueError('Fit projects outside image')
                return xyz, gain, visible, residual
            xyz -= step
        raise ValueError('Reprojection fit failed to converge')

    # Allow small camera-fit errors in the radial consensus test. The CLI's
    # separate per-axis --px gate still applies to every original observation.
    group, status, solution = _consensus(len(names), fit, 4*pixel_sigma)
    xyz, gain, visible, residual = solution
    views = {}
    for i, name in enumerate(names):
        views[name] = dict(projected=(uv[i]+residual[i]).tolist(),
                           max_error_px=float(np.max(np.abs(residual[i]))),
                           visible=bool(visible[i]), inlier=None if status == 'ambiguous' else i in group)
    # Local linearization, conditional on fixed cameras, plane and membership.
    with np.errstate(over='ignore', invalid='ignore'):
        noise = gain * (1000*pixel_sigma)
        cov = noise @ noise.T
    if not np.isfinite(cov).all():
        raise ValueError('Non-finite uncertainty. Check mark noise and camera scale')
    rejected = [name for name, view in views.items() if view['inlier'] is False]
    return dict(xyz=xyz.tolist(), views=views, status=status, rejected=rejected,
                sigma_mm=np.sqrt(np.diag(cov)).tolist(), covariance_mm2=cov.tolist())


def _consensus(count, fit, radius):
    # Each pair proposes its consensus. Refit distinct sets of marks until
    # membership is stable. An inconsistent full fit cannot veto a good pair.
    full = tuple(range(count))
    groups = [full]
    if count > 2:
        groups.extend(combinations(full, 2))
    seen, candidates = set(), []
    fallback = None
    for group in groups:
        if group in seen:
            continue
        seen.add(group)
        try:
            solution = fit(group)
        except ValueError:
            if count <= 2:
                raise
            continue
        _, _, visible, residual = solution
        if group == full:
            fallback = solution
        support = tuple(np.flatnonzero(visible & (np.linalg.norm(residual, axis=1) <= radius)))
        if support == group:
            if group == full:
                return full, {1: 'plane', 2: 'two_view'}.get(count, 'ok'), solution
            error = np.linalg.norm(residual[list(group)])
            candidates.append((len(group), -error, group, solution))
        elif len(support) >= 2 and support not in seen:
            groups.append(support)

    if candidates:
        candidates.sort(reverse=True)
        votes, _, group, solution = candidates[0]
        tied = len(candidates) > 1 and candidates[1][0] == votes
        status = 'ambiguous' if tied or votes*2 <= count else 'rejected'
        return group, status, solution
    if fallback is not None:
        # No consistent subset. Display the full fit for diagnosis only.
        return full, 'ambiguous', fallback
    raise ValueError('Degenerate, clipped or inconsistent rays. Check marks and camera angles')


def distances(results, pairs):
    """Propagate independent point covariance along each named segment."""
    if not isinstance(pairs, dict) or not pairs:
        raise ValueError('Supply a map of distance names to pairs of point names')
    output = {}
    for key, pair in pairs.items():
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or pair[0] == pair[1]
                or not all(isinstance(n, str) and n in results for n in pair)):
            raise ValueError(f'{key}: supply two distinct known point names')
        a, b = (results[n] for n in pair)
        if 'ambiguous' in (a['status'], b['status']):
            output[key] = dict(mm=None, sigma_mm=None)
            continue
        delta = 1000*np.subtract(a['xyz'], b['xyz'])
        length = np.linalg.norm(delta)
        if length < 1e-9:
            raise ValueError(f'{key}: distance uncertainty undefined at coincident points')
        direction = delta / length
        cov = np.add(a['covariance_mm2'], b['covariance_mm2'])
        output[key] = dict(mm=float(length), sigma_mm=float(np.sqrt(max(0., direction @ cov @ direction))))
    return output


def measure(cameras, sizes, pixels, plane=None, *, robust=False, pixel_sigma=2.0):
    """Return XYZ in metres. Robust estimates condition on fixed cameras and plane.

    The robust mode also reports one-sigma noise in mm. Ambiguous fits
    and their uncertainties are provisional, for inspection only.
    """
    if not isinstance(pixels, dict):
        raise ValueError('Map each camera name to one pixel')
    rays = [ray(cameras[name], sizes[name], uv) for name, uv in pixels.items()]
    if robust:
        return _robust(cameras, sizes, pixels, rays, plane, pixel_sigma)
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
    cli.add_argument('--robust', action='store_true', help='fit a consensus and estimate conditional uncertainty')
    cli.add_argument('--pixel-sigma', type=float, help='per-axis mark noise in pixels (default 2, requires --robust)')
    cli.add_argument('--distances', type=Path, help='named point pairs in JSON (requires --robust)')
    args = cli.parse_args()
    if not args.robust and (args.distances or args.pixel_sigma is not None):
        cli.error('--pixel-sigma and --distances require --robust')
    sigma = 2.0 if args.pixel_sigma is None else args.pixel_sigma
    try:
        job = intake(args.project.resolve())
        points = json.loads(args.points.read_text())
        if not isinstance(points, dict) or not points or not 0 < args.px < float('inf'):
            raise ValueError('Supply named points and a positive pixel tolerance')
        sizes = {r['camera']: dimensions(r['path']) for r in job['views'] + job['plans']}
        results = {}
        for key, point in points.items():
            try:
                result = measure(job['cameras'], sizes, robust=args.robust, pixel_sigma=sigma, **point)
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f'{key}: {exc}') from exc
            result['within_tolerance'] = all(v['max_error_px'] <= args.px for v in result['views'].values())
            if result.get('status') in ('rejected', 'ambiguous'):
                result['within_tolerance'] = False
            results[key] = result
        output = results
        if args.distances:
            pairs = json.loads(args.distances.read_text())
            output = dict(points=results, distances=distances(results, pairs))
        print(json.dumps(output, indent=2, allow_nan=False))
        return 0 if all(r['within_tolerance'] for r in results.values()) else 1
    except (ValueError, OSError, TypeError, KeyError, AttributeError, OverflowError, np.linalg.LinAlgError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
