"""Check named parts and visible landmarks against a frozen Bob review."""
import argparse
from fnmatch import fnmatchcase
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageOps

from bob_review import read_glb, triangles
from calibrate import project
from review import intake


def inventory(data, sizes):
    items = data['items']
    seen = set()
    if not isinstance(items, list) or not items:
        raise ValueError('List at least one assembly')
    for item in items:
        key = item['id']
        if not re.fullmatch('[A-Za-z0-9_-]+', key) or key in seen:
            raise ValueError('Use unique safe assembly IDs')
        seen.add(key)
        if not item['features'] or not item['counts'] or not item['crops']:
            raise ValueError(f'{key} needs features, counts and crops')
        if not item['checks'] and not item.get('unknown'):
            raise ValueError(f'{key} needs a check or a reason it cannot be verified')
        for pattern, expected in item['counts'].items():
            if not pattern.strip() or type(expected) is not int or expected < 0:
                raise ValueError('Expected a part pattern and a nonnegative integer')
        for name, box in item['crops'].items():
            w, h = sizes[name]
            x, y, r, b = box
            if not all(type(i) is int for i in box) or not (0 <= x < r <= w and 0 <= y < b <= h):
                raise ValueError(f'{key} invalid crop for {name}')
        for check in item['checks']:
            x, y, r, b = item['crops'][check['camera']]
            u, v = check['uv']
            if not x <= u < r or not y <= v < b:
                raise ValueError(f'{key} point outside crop')
            at = np.asarray(check['at'], dtype=float)
            if at.shape != (3,) or not ((at >= 0) & (at <= 1)).all():
                raise ValueError('Use three bounding box fractions in [0, 1]')
            if not check['part'] or not 0 < check['px'] < float('inf'):
                raise ValueError('Name a part and a positive pixel tolerance')
    return items


def evaluate(item, bounds, cameras, sizes):
    counts, checks = {}, []
    for pattern, expected in item['counts'].items():
        names = sorted(name for name in bounds if fnmatchcase(name, pattern))
        counts[pattern] = dict(expected=expected, matched=names, passed=len(names) == expected)
    for point in item['checks']:
        name, part = point['camera'], point['part']
        result = dict(point, passed=False)
        if part not in bounds:
            result['reason'] = 'missing part'
        else:
            low, high = bounds[part]
            xyz = low + (high-low)*point['at']
            spec = cameras[name]
            uv, depth = project(spec, xyz, sizes[name])
            if depth < spec.get('near', .01) or depth > 500:
                result['reason'] = 'clipped point'
            elif (uv < 0).any() or (uv >= sizes[name]).any():
                result['reason'] = 'outside image'
            else:
                error = float(np.max(np.abs(uv-point['uv'])))
                result.update(projected=uv.tolist(), max_error_px=error, passed=error <= point['px'])
        checks.append(result)
    failed = any(not c['passed'] for c in [*counts.values(), *checks])
    status = 'failed' if failed else ('measured' if checks else 'unverified')
    return dict(id=item['id'], status=status, features=item['features'],
                counts=counts, checks=checks, unknown=item.get('unknown', []))


def run(source, review=None, crops=None):
    job = intake(source)
    data = json.loads((source.parent/'furniture.json').read_text())
    refs = {r['camera']: r for r in job['views'] + job['plans']}
    images = {}
    for name, ref in refs.items():
        with Image.open(ref['path']) as im:
            images[name] = ImageOps.exif_transpose(im).convert('RGB')
    sizes = {name: im.size for name, im in images.items()}
    items = inventory(data, sizes)
    out = crops if crops else review/'fidelity'
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use a fresh output directory')
    if review:
        cameras = json.loads((review/'cameras.json').read_text())
        if cameras != job['cameras'] or (review/'scene.pipe').read_bytes() != Path(job['pipe']).read_bytes():
            raise ValueError('Stale review. Render the current model and cameras again.')
        bounds = {k: (v.min(axis=(0, 1)), v.max(axis=(0, 1)))
                  for k, v in triangles(*read_glb(review/'scene.glb'))}
        results = [evaluate(item, bounds, cameras, sizes) for item in items]
    out.mkdir(parents=True, exist_ok=True)
    for name, ref in refs.items():
        original = images[name]
        if review:
            with Image.open(review/('comparison_'+ref['key']+'.png')) as im:
                triptych = im.convert('RGB')
            w, h = triptych.width//3, triptych.height
        for item in items:
            if name not in item['crops']:
                continue
            box = item['crops'][name]
            if review:
                scale = [w/original.width, h/original.height]*2
                x, y, r, b = [round(i*j) for i, j in zip(box, scale)]
                if x == r or y == b:
                    raise ValueError('Crop too small for the review resolution')
                crop = Image.new('RGB', (3*(r-x), b-y))
                for i in range(3):
                    crop.paste(triptych.crop((x+i*w, y, r+i*w, b)), (i*(r-x), 0))
            else:
                crop = original.crop(box)
            crop.save(out/(item['id']+'-'+ref['key']+'.png'))
    if not review:
        return 0
    passed = all(s['status'] == 'measured' for s in results)
    report = dict(all_listed_checks_passed=passed, items=results,
                  scope='Named counts and projected landmarks only. Inspect visible features manually.')
    (out/'report.json').write_text(json.dumps(report, indent=2, allow_nan=False))
    for result in results:
        print(result['id'], result['status'])
    return 0 if passed else 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('review', type=Path, nargs='?')
    cli.add_argument('--crops', type=Path)
    args = cli.parse_args()
    if bool(args.review) == bool(args.crops):
        cli.error('Supply a review directory or --crops DIR')
    try:
        return run(args.project.resolve(), args.review, args.crops)
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
