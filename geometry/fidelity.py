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
from review import evidence, intake


def inventory(data, sizes):
    items = data['items']
    for pair in data.get('separations', []):
        a, b = pair['parts']
        if (not a or not b or a == b or not isinstance(pair['parts'], list)
                or not 0 <= pair.get('min_mm', 0) < float('inf')):
            raise ValueError('Expected two different names and a nonnegative minimum gap')
    limits = data.get('prop_limits', {})
    if not isinstance(limits, dict) or any(not pattern.strip() or type(limit) is not int
                                           or limit < 0 for pattern, limit in limits.items()):
        raise ValueError('Use a mesh pattern and nonnegative integer for each prop limit')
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
        primary = item.get('primary', [])
        if not isinstance(primary, list) or any(not item['counts'].get(p) for p in primary):
            raise ValueError(f'{key} primary entries must be positive count patterns')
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
        for section in item.get('sections', []):
            if section['face'] not in ('x-', 'x+', 'y-', 'y+', 'z-', 'z+'):
                raise ValueError('Use a signed bounding face')
            sample = section['sample']
            lo, hi = section['mm']
            if (not section['part'] or len(sample) != 2 or not all(0 < x < 1 for x in sample)
                    or not 0 <= lo <= hi < float('inf')):
                raise ValueError('Use interior sample fractions and a nonnegative depth interval')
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


def recess_mm(mesh, face, sample):
    """Depth of the first triangle along an inward ray from a bounding face."""
    axis = 'xyz'.index(face[0])
    other = [i for i in range(3) if i != axis]
    low, high = mesh.min(axis=(0, 1)), mesh.max(axis=(0, 1))
    uv = low[other] + (high-low)[other] * sample
    # Barycentric coordinates in the two axes parallel to the face.
    a, b, c = mesh.transpose(1, 0, 2)
    p, q, r = (b-a)[:, other], (c-a)[:, other], uv-a[:, other]

    def det(u, v):
        return u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]

    area = det(p, q)
    keep = np.abs(area) > 1e-14
    u = det(r, q)[keep] / area[keep]
    v = det(p, r)[keep] / area[keep]
    inside = (u >= -1e-7) & (v >= -1e-7) & (u+v <= 1+1e-7)
    if not inside.any():
        return None
    z = (a[keep, axis]*(1-u-v) + b[keep, axis]*u + c[keep, axis]*v)[inside]
    depth = z.min()-low[axis] if face[1] == '-' else high[axis]-z.max()
    return max(0., float(depth)*1000)


def part_evidence(item, meshes, counts, checks, sections):
    """Report coverage of named parts separately from assembly count errors."""
    primary = item.get('primary', [])
    names = {name for count in counts.values() for name in count['matched']}
    for pattern, count in counts.items():
        count['missing_count'] = max(0, count['expected'] - len(count['matched']))
        if count['missing_count'] and not any(c in pattern for c in '*?['):
            names.add(pattern)
    names.update(row['part'] for row in checks + sections)
    provenance = item.get('provenance', {})
    if not isinstance(provenance, dict):
        raise ValueError('Expected provenance keyed by part name')
    for name, axes in provenance.items():
        listed = name in names or any(fnmatchcase(name, p) for p in counts)
        if not listed or not isinstance(axes, dict) or not axes or set(axes) - set('xyz'):
            raise ValueError(f'Use a listed part and x, y or z for provenance: {name}')
        names.add(name)
        for axis, entry in axes.items():
            if (not isinstance(entry, dict)
                    or entry.get('source') not in ('measured', 'estimated', 'guessed')
                    or not isinstance(entry.get('basis'), str) or not entry['basis'].strip()
                    or type(entry.get('uncertainty_mm')) not in (int, float)
                    or not 0 <= entry['uncertainty_mm'] < float('inf')):
                raise ValueError(f'Invalid source, basis or uncertainty_mm for {name}.{axis}')
    parts = {}
    for name in sorted(names):
        points = [c for c in checks if c['part'] == name]
        rays = [s for s in sections if s['part'] == name]
        independent = [c for c in points if not c['calibration_anchor']]
        failed = name not in meshes or any(not c['passed'] for c in points + rays)
        parts[name] = dict(
            primary=any(fnmatchcase(name, p) for p in primary), present=name in meshes,
            status='failed' if failed else ('measured' if independent else 'unverified'),
            independent_checks=len(independent), calibration_checks=len(points)-len(independent),
            section_checks=len(rays), provenance=provenance.get(name, {}))
    return parts


def evaluate(item, meshes, cameras, sizes, fitted=None, *, per_part=False):
    if per_part and fitted is not None:
        if not isinstance(fitted, dict):
            raise ValueError('Expected calibration_pixels keyed by camera')
        for name, pixels in fitted.items():
            if name not in sizes or not isinstance(pixels, (list, tuple, np.ndarray)):
                raise ValueError(f'Invalid calibration camera or pixel list: {name}')
            for pixel in pixels:
                uv = np.asarray(pixel)
                if (uv.shape != (2,) or uv.dtype.kind not in 'iuf'
                        or not ((uv >= 0) & (uv < sizes[name])).all()):
                    raise ValueError(f'Invalid calibration pixel for {name}')
    counts, checks = {}, []
    for pattern, expected in item['counts'].items():
        names = sorted(name for name in meshes if fnmatchcase(name, pattern))
        counts[pattern] = dict(expected=expected, matched=names, passed=len(names) == expected)
    for point in item['checks']:
        name, part = point['camera'], point['part']
        reused = any(np.allclose(point['uv'], uv, rtol=0, atol=.5)
                     for uv in (fitted or {}).get(name, []))
        result = dict(point, passed=False, calibration_anchor=reused)
        if part not in meshes:
            result['reason'] = 'missing part'
        else:
            mesh = meshes[part]
            low, high = mesh.min(axis=(0, 1)), mesh.max(axis=(0, 1))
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
    sections = []
    for section in item.get('sections', []):
        mesh = meshes.get(section['part'])
        depth = None if mesh is None else recess_mm(mesh, section['face'], section['sample'])
        lo, hi = section['mm']
        sections.append(dict(section, depth_mm=depth, passed=depth is not None and lo <= depth <= hi))
    failed = any(not c['passed'] for c in [*counts.values(), *checks, *sections])
    primary = item.get('primary', [])
    missing = [p for p in primary if not any(c['part'] in counts[p]['matched']
               and not c['calibration_anchor'] for c in checks)]
    details = {}
    if per_part:
        parts = part_evidence(item, meshes, counts, checks, sections)
        failed = failed or any(p['status'] == 'failed' for p in parts.values())
        uncovered = [name for name, part in parts.items()
                     if part['primary'] and not part['independent_checks']]
        missing = [p for p in primary if counts[p]['missing_count']
                   or any(fnmatchcase(name, p) for name in uncovered)]
        details = dict(parts=parts, unmeasured_parts=uncovered)
    measured = bool(primary) and not missing
    status = 'failed' if failed else ('measured' if measured else 'unverified')
    return dict(id=item['id'], status=status, features=item['features'],
                primary=primary, unmeasured_primary=missing, counts=counts,
                checks=checks, sections=sections, unknown=item.get('unknown', []), **details)


def separation(pair, meshes):
    # Signed gap on the most separated world axis of the two envelopes.
    a, b = pair['parts']
    if a not in meshes or b not in meshes:
        return dict(pair, passed=False, reason='missing part')
    first, second = meshes[a], meshes[b]
    gap = np.maximum(first.min((0, 1)) - second.max((0, 1)),
                     second.min((0, 1)) - first.max((0, 1)))
    mm = float(gap.max()) * 1000
    return dict(pair, gap_mm=mm, axis='xyz'[gap.argmax()],
                passed=mm + .001 >= pair.get('min_mm', 0))


def prop_counts(limits, meshes):
    counts = {}
    for pattern, limit in limits.items():
        count = sum(fnmatchcase(name, pattern) for name in meshes)
        counts[pattern] = dict(count=count, limit=limit, over_limit=count > limit)
    return counts


def run(source, review=None, crops=None, *, per_part=False):
    if per_part and (not review or crops):
        raise ValueError('--per-part requires a review directory')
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
        manifest = review/'evidence.json'
        recorded = json.loads(manifest.read_text()) if manifest.exists() else {}
        current = evidence(job, review)
        # Legacy reviews cannot prove which pixels were used for fitting.
        if not per_part and 'calibration_pixels' not in recorded:
            current.pop('calibration_pixels', None)
        if recorded != current:
            raise ValueError('Stale or missing evidence. Render a fresh review.')
        fitted = job.get('calibration_pixels', {})
        if per_part and fitted is None:
            raise ValueError('Expected calibration_pixels keyed by camera')
        meshes = {}
        for name, mesh in triangles(*read_glb(review/'scene.glb')):
            if per_part and name in meshes:
                raise ValueError(f'Duplicate mesh name: {name}')
            meshes[name] = mesh
        results = [evaluate(item, meshes, cameras, sizes, fitted, per_part=per_part)
                   for item in items]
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
    gaps = [separation(pair, meshes) for pair in data.get('separations', [])]
    for result in gaps:
        if not result['passed']:
            print('Check separation:', *result['parts'])
    passed = passed and all(result['passed'] for result in gaps)
    props = prop_counts(data.get('prop_limits', {}), meshes)
    for pattern, count in props.items():
        if count['over_limit']:
            print(f"Review prop detail: {pattern} has {count['count']} solids, limit {count['limit']}")
    report = dict(all_listed_checks_passed=passed, items=results, prop_counts=props,
                  separations=gaps,
                  scope='Counts, envelopes, sections and projected landmarks only. Inspect visible features manually.')
    if per_part:
        report.update(per_part=True, scope='Measured means the listed projected landmarks passed. '
                      'Depth, full shape and declared provenance require separate verification.')
    (out/'report.json').write_text(json.dumps(report, indent=2, allow_nan=False))
    for result in results:
        print(result['id'], result['status'])
        if per_part:
            for name, part in result['parts'].items():
                if part['status'] == 'failed' or (part['primary'] and part['status'] == 'unverified'):
                    print(' ', name, part['status'])
            for pattern, count in result['counts'].items():
                if not count['passed']:
                    print(f"  {pattern}: expected {count['expected']}, found {len(count['matched'])}")
    return 0 if passed else 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('review', type=Path, nargs='?')
    cli.add_argument('--crops', type=Path)
    cli.add_argument('--per-part', action='store_true',
                     help='Require an independent projected point on every matched primary part')
    args = cli.parse_args()
    if bool(args.review) == bool(args.crops):
        cli.error('Supply a review directory or --crops DIR')
    try:
        return run(args.project.resolve(), args.review, args.crops, per_part=args.per_part)
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
