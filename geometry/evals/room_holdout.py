"""Paired room evaluation. Run separately for each arm in a fresh interpreter.

    python room_holdout.py path/to/geometry control > before.json
    python room_holdout.py path/to/geometry joint > after.json

Each of 16 rooms has 9 unseen furniture lengths. Repeat the same room, camera
starts and Gaussian click errors with exact vs displaced planes and with zero
vs one extra misclick. Conditions within a room are paired, not independent.
The simulator uses upright pinhole projections, not rendered images. It tests
given correspondences, without simulating occlusion, distortion or tracking.

Primary scores: all returned absolute errors (including flagged/provisional),
and <=6 mm hits over ALL requested dimensions (failures are misses). Also show
scores on dimensions with neither endpoint flagged, with coverage. A flag
means a residual over 6 px on either axis, rejection or provisional status.
Room anchor flags are separate, not silently used to drop whole rooms. A
flagged bad click is localized to the clicked view; detection at the point
level is reported separately. Timings exclude imports and generation.
"""
import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter

for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[key] = '1'

import numpy as np


SIZE = (3024, 2268)
SEEDS = (613, 884, 1351, 2252, 3518, 4907, 6783, 8719)
SIGMA = 2.
CUTOFF = 6.


def project(cam, xyz):
    gaze = np.subtract(cam['target'], cam['eye'])
    gaze /= np.linalg.norm(gaze)
    right = np.cross(gaze, cam.get('up', [0., 0., 1.]))
    right /= np.linalg.norm(right)
    delta = np.subtract(xyz, cam['eye'])
    depth = delta @ gaze
    if depth <= 0:
        raise ValueError('Landmark behind camera')
    f = SIZE[0] * cam['lens'] / 36
    sx, sy = cam.get('shift', (0., 0.))
    center = np.array(SIZE) / 2 + SIZE[0] * np.array([-sx, sy])
    return center + f / depth * np.array([delta @ right, delta @ np.cross(gaze, right)])


def room(n, seed, displaced, mistake):
    rng = np.random.default_rng([seed, n])
    u = rng.uniform
    half, far, top = u(2.4, 2.9), u(5.9, 6.6), u(2.65, 3.1)
    dy, dz = rng.choice([-1, 1], 2) * u([.035, .02], [.075, .055]) * displaced
    starts, truth = {}, {}
    for i, x in enumerate(np.linspace(-1.95, 1.95, n)):
        eye = np.array([x + u(-.12, .12), u(.2, .8), u(1.3, 1.78)])
        look = np.array([u(-.25, .25), 4.8, u(1.18, 1.58)])
        lens = u(17, 21)
        key = f'view{i}'
        truth[key] = dict(eye=eye, target=look, lens=lens)
        starts[key] = dict(eye=(eye+rng.normal(0, .08, 3)).tolist(),
                           target=(look+rng.normal(0, .1, 3)).tolist(),
                           lens=lens * u(.90, 1.10))

    def clicks(xyz):
        result = {}
        for k, camera in truth.items():
            p = project(camera, xyz) + rng.normal(0, SIGMA, 2)
            if np.all((p > 100) & (p < np.subtract(SIZE, 100))):
                result[k] = p.tolist()
        return result

    # Surveyed jambs fix scale, axes and origin. Other observations share
    # a single back wall and ceiling, with independent priors on the planes.
    anchors = {}
    for x in (-half, half):
        for y in (3.65, 4.85):
            for z in (0., 2.05, top):
                xyz = [x, y, z]
                anchors[len(anchors)] = xyz
    for x in (-half, -.95, .95, half):
        for z in (0., 1.05, top):
            anchors[len(anchors)] = [x, far, z]
    points = {}
    for i, (x, y, z) in anchors.items():
        pixels = clicks([x, y, z])
        if len(pixels) < 2:
            continue
        wall, ceil = displaced and y == far, displaced and z == top
        points[f'a{i}'] = dict(xyz=[x, y + dy * wall, z + dz * ceil], pixels=pixels,
                               sigma=[0., .06 if wall else 0., .04 if ceil else 0.],
                               groups=[None, 'back' if wall else None, 'top' if ceil else None])
    for k in starts:
        rows = np.array([a['xyz'] for a in points.values() if k in a['pixels']])
        assert len(rows) >= 8 and np.linalg.matrix_rank(rows - rows[0]) == 3
        assert sum(k in a['pixels'] and not any(a['sigma']) for a in points.values()) >= 3

    # Three assemblies. Only independent clicks on their corners go to
    # measure, never to the camera solver. No known plane for these points.
    furniture, lengths = {}, {}
    for i, x in enumerate((-1.45, 0., 1.45)):
        w, d, h = u(.75, 1.27), u(.38, .84), u(.60, 1.08)
        y = u(3.45, 4.85)
        corner = np.array([x - w/2, y, h])
        furniture[f'{i}o'] = clicks(corner)
        for tag, step in zip('wdh', np.diag([w, d, -h])):
            name = f'{i}{tag}'
            lengths[name] = float(np.linalg.norm(step))
            furniture[name] = clicks(corner + step)
    assert min(map(len, furniture.values())) >= 2
    if mistake:
        pool = ({k: a['pixels'] for k, a in points.items()} if mistake == 'anchor' else furniture)
        key = rng.choice(list(pool))
        view = rng.choice(list(pool[key]))
        angle = u(0., 2*np.pi)
        offset = u(28, 65) * np.array([np.cos(angle), np.sin(angle)])
        pool[key][view] = (pool[key][view] + offset).tolist()
        mistake = [str(key), str(view)]
    return starts, points, furniture, lengths, mistake


def solve(arm, starts, points, furniture, lengths, mistake):
    from calibrate import fit
    from measure import measure
    if arm == 'joint':
        from joint import refine

    sizes = dict.fromkeys(starts, SIZE)
    t0 = perf_counter()
    if arm == 'joint':
        result = refine(starts, sizes, points, pixel_sigma=SIGMA)
        cams, corrected = result['cameras'], result['points']
    else:
        cams, corrected = {}, points
        for k, start in starts.items():
            rows = [a['xyz'] + a['pixels'][k] for a in points.values() if k in a['pixels']]
            cams[k] = fit(start, rows, SIZE)[0]
    total = perf_counter() - t0
    flags, rejected, provisional, errors = set(), set(), set(), {}
    coords = {}

    def check(key, xyz, pixels):
        for k, uv in pixels.items():
            if np.max(np.abs(project(cams[k], xyz) - uv)) > CUTOFF:
                flags.add((key, k))

    for k, a in points.items():
        item = corrected[k]
        check(k, item['xyz'] if isinstance(item, dict) else item, a['pixels'])
    kwargs = dict(robust=True, pixel_sigma=SIGMA) if arm == 'joint' else {}
    for key, pixels in furniture.items():
        t0 = perf_counter()
        try:
            point = measure(cams, sizes, pixels, **kwargs)
            xyz = np.asarray(point['xyz'])
            if xyz.shape != (3,) or not np.isfinite(xyz).all():
                raise ValueError('Invalid estimate')
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            errors[key] = str(exc)
            continue
        finally:
            total += perf_counter() - t0
        coords[key] = xyz
        check(key, xyz, pixels)
        if point.get('status') in ('ambiguous', 'two_view'):
            provisional.add(key)
        rejected.update((key, k) for k in point.get('rejected', []))

    warnings = provisional | {key for key, k in flags | rejected}
    mm, unflagged = [], []
    for key, length in lengths.items():
        origin = key[0] + 'o'
        if key in coords and origin in coords:
            error = 1000 * abs(np.linalg.norm(coords[key] - coords[origin]) - length)
            mm.append(float(error))
            if not warnings.intersection([key, origin]):
                unflagged.append(float(error))
    return dict(mm=mm, unflagged=unflagged, failures=errors, solve_ms=1000*total,
                provisional=len(provisional), rejected=len(rejected),
                anchor_flags=sum(key in points for key, k in flags),
                furniture_flags=sum(key in furniture for key, k in flags),
                flagged_bad=int(bool(mistake and tuple(mistake) in flags)),
                warned_bad_point=int(bool(mistake and mistake[0] in warnings)),
                rejected_bad=int(bool(mistake and tuple(mistake) in rejected)))


def summarize(rows):
    def scores(key):
        mm = [x for row in rows for x in row.get(key, [])]
        return dict(count=len(mm), within_6mm=sum(x <= 6 for x in mm),
                    median_mm=round(float(np.median(mm)), 3) if mm else None,
                    p90_mm=round(float(np.percentile(mm, 90)), 3) if mm else None)

    counts = {k: sum(row.get(k, 0) for row in rows)
              for k in ('provisional', 'rejected', 'anchor_flags', 'furniture_flags',
                        'flagged_bad', 'warned_bad_point', 'rejected_bad')}
    requested = len(rows) * 9
    all_scores = scores('mm')
    times = [row['solve_ms'] for row in rows]
    return dict(rooms=len(rows), requested=requested, failures=requested-all_scores['count'],
                estimates=all_scores, unflagged=scores('unflagged'),
                median_solve_ms=round(float(np.median(times)), 2), **counts)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('geometry', type=Path)
    cli.add_argument('arm', choices=['control', 'joint'])
    cli.add_argument('--raw', action='store_true', help='Include individual runs')
    cli.add_argument('--validation', action='store_true',
                     help='Use a separate set of rooms reserved after pilot tuning')
    args = cli.parse_args()
    seeds = tuple(s + 100000 for s in SEEDS) if args.validation else SEEDS
    sys.path.insert(0, str(args.geometry.resolve(strict=True)))
    import scipy.optimize  # Warm up fit's lazy dependency outside timings.

    runs, results = [], {}
    for n in (3, 8):
        for displaced in (False, True):
            for mistake in (None, 'anchor', 'furniture'):
                label = f"{n}-{'offset' if displaced else 'exact'}-{mistake or 'clean'}"
                rows = []
                for seed in seeds:
                    data = room(n, seed, displaced, mistake)
                    t0 = perf_counter()
                    try:
                        row = solve(args.arm, *data)
                    except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
                        row = dict(failures={'room': str(exc)}, solve_ms=1000*(perf_counter()-t0))
                    rows.append(dict(row, seed=seed, case=label, mistake=data[-1]))
                results[label] = summarize(rows)
                runs.extend(rows)
    results['overall'] = summarize(runs)
    output = dict(arm=args.arm, seeds=seeds, results=results)
    if args.raw:
        output['runs'] = runs
    print(json.dumps(output, allow_nan=False, indent=2))


if __name__ == '__main__':
    main()
