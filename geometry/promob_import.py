"""Optional Promob input analysis. Run with --help. Never changes a source scene."""
import argparse
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageOps

from bob_review import parse_glb
from promob_camera import calibrate
from promob_detect import corners, dimensions, viewport
from promob_fallback import apply_review, local_reviewer, review_request
from promob_views import features, overlap
from render_v2 import scout_views


def analyze(image, *, renders=False, known_mm=None):
    """Analyze an upright RGB image. No OCR or geometry guesses for clean renders."""
    row = dict(size=list(image.size), accepted=False, quality='review')
    if renders:
        row.update(viewport=[0, 0, *image.size], reason='Render sem referência métrica.')
        return row
    try:
        rect = row['viewport'] = viewport(image)
        if known_mm is None:
            try:
                readings = row['readings_mm'] = dimensions(image, rect)
            except (OSError, subprocess.SubprocessError):
                readings = {}
                row['ocr_error'] = 'Tesseract indisponível ou falha de leitura.'
            panel, footer = readings.get('panel'), readings.get('footer')
            row['dimension_conflict'] = bool(panel and footer and panel != footer)
            known_mm = panel or footer
            row['source'] = 'panel' if panel else ('footer' if footer else None)
        else:
            row['source'] = 'provided'
        row['dimensions_mm'] = known_mm
        points = row['corners'] = corners(image, rect)
        if not known_mm:
            raise ValueError('Não foi possível ler as dimensões do módulo.')
        if not all(rect[0] <= x < rect[2] and rect[1] <= y < rect[3] for x, y in points):
            raise ValueError('Quina fora da área 3D. Envie o módulo inteiro.')
        row.update(calibrate(image.size, rect, points, known_mm))
        if row.get('dimension_conflict'):
            other = calibrate(image.size, rect, points, footer)
            row['footer_validation_px'] = other['validation']['mean_px']
            if other['accepted']:
                row.update(accepted=False, quality='review',
                           reason='Medidas conflitantes compatíveis com a projeção. Confirme a escala.')
            elif row['accepted']:
                row['warning'] = 'Rodapé incompatível com a profundidade. Usadas as medidas do painel.'
        if row['source'] == 'footer':
            row.update(accepted=False, quality='review',
                       reason='Confirme a medida nominal do rodapé antes de usar a câmera.')
    except (ValueError, np.linalg.LinAlgError) as exc:
        row.update(accepted=False, quality='review', reason=str(exc))
    return row


def scout_export(rows, scene):
    """Caller supplies a Bob scene aligned to the same anchor cabinet in all views."""
    if scene.stat().st_size > 100*1024**2:
        raise ValueError('GLB exceeds 100 MiB')
    content = scene.read_bytes()
    parse_glb(content)
    sid = hashlib.sha256(content).hexdigest()[:24]
    shots = []
    for row in rows:
        if not row['accepted']:
            raise ValueError('Cannot export a camera under review')
        spec = row['camera_crop']
        x, y, r, b = row['viewport']
        aspect = (r-x)/(b-y)
        gate = min(1, aspect)
        shots.append(dict(name=row['name'], aspect=aspect, position=spec['eye'],
                          target=spec['target'], focal=spec['lens']*gate, near=.01,
                          shiftX=spec['shift'][0]*gate, shift=spec['shift'][1]*gate))
    data = dict(format='scout/1', sceneId=sid, frame=None, metersPerUnit=1, units='meters',
                up='Z', sensorFit='AUTO', sensorMM=36, far=500, shots=shots)
    list(scout_views(data, sid))
    return data


def _crop(row, image, folder, keypoints, multiple):
    if 'viewport' not in row:
        return
    crop = image.crop(row['viewport'])
    row['crop'] = row['name'] + '.png'
    crop.save(folder / row['crop'])
    if multiple:
        crop.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        row['matching_size'] = list(crop.size)
        keypoints[row['name']] = features(crop)


def _pairs(keypoints):
    pairs = []
    for a, b in combinations(sorted(keypoints), 2):
        metrics = overlap(keypoints[a], keypoints[b])
        metrics.pop('homography', None)
        pairs.append(dict(source=a, target=b, **metrics))
    return pairs


def inspect_set(images, folder, *, renders=False, known_mm=None, scene=None, reviewer=None):
    rows, keypoints = [], {}
    for i, path in enumerate(images, 1):
        name = f'CAM_REF_{i:02d}'
        with Image.open(path) as src:
            if max(src.size) > 8192 or src.width*src.height > 24_000_000 or min(src.size) < 128:
                raise ValueError('Unsupported image size')
            image = ImageOps.exif_transpose(src).convert('RGB')
        if not renders and max(image.size) > 2560:
            raise ValueError('Use screenshots up to 2560 pixels on the longer edge')
        row = analyze(image, renders=renders, known_mm=known_mm)
        row.update(name=name, file=path.name, sha256=hashlib.sha256(image.tobytes()).hexdigest())
        rows.append(row)
        _crop(row, image, folder, keypoints, len(images) > 1)
    pairs = _pairs(keypoints)
    visual = {}
    request = review_request(rows, renders)
    # Overlap is not a validated surface. Clean renders have no 3D check.
    unresolved = [pair for pair in pairs if not pair['overlap_candidate']]
    if request['cameras'] or unresolved or (renders and request['planes']):
        request['overlap'] = pairs
        visual['status'] = 'pending'
        (folder/'agent_request.json').write_text(json.dumps(request, indent=2, ensure_ascii=False))
        if reviewer is not None:
            try:
                reply = reviewer(json.loads(json.dumps(request)))
                rows, planes = apply_review(rows, request, reply, known_mm)
                visual.update(status='processed', planes=planes)
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                visual.update(status='review', reason=str(exc))
            changed = False
            for row, path in zip(rows, images):
                if row.get('fallback', {}).get('status') != 'accepted':
                    continue
                old = row['fallback']['automatic']
                if old.get('viewport') == row['viewport']:
                    for key in ('crop', 'matching_size'):
                        if key in old:
                            row[key] = old[key]
                    continue
                with Image.open(path) as src:
                    original = ImageOps.exif_transpose(src).convert('RGB')
                if list(original.size) != row['size'] or hashlib.sha256(original.tobytes()).hexdigest() != row['sha256']:
                    raise ValueError('Image changed during import')
                _crop(row, original, folder, keypoints, len(images) > 1)
                changed = True
            if changed:
                pairs = _pairs(keypoints)
    ready = all(row['accepted'] for row in rows)
    report = dict(views=rows, pairs=pairs, coordinate_frame='cabinet_front_center_m',
                  shared_pose_verified=False)
    if visual:
        report['visual_review'] = visual
    if ready:
        dims = np.array([row['dimensions_mm'] for row in rows])
        if np.any(np.ptp(dims, axis=0) > .5):
            ready = False
            report['warning'] = 'Os módulos têm medidas diferentes.'
    if ready and scene:
        data = scout_export(rows, scene)
        report['scout'] = 'scout.json'
        (folder/'scout.json').write_text(json.dumps(data, indent=2, allow_nan=False))
    report['all_cameras_accepted'] = ready
    (folder/'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False,
                                                 allow_nan=False)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('images', type=Path, nargs='+', help='Views of the same cabinet')
    parser.add_argument('--out', type=Path, required=True, help='New output directory')
    parser.add_argument('--renders', action='store_true', help='Clean renders, overlap and surface checks only')
    parser.add_argument('--mm', nargs=3, type=float, metavar=('WIDTH', 'HEIGHT', 'DEPTH'),
                        help='Confirmed dimensions instead of OCR')
    parser.add_argument('--scene', type=Path, help='Bob GLB already aligned to the cabinet frame')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--marks', type=Path, help='Local agent response for this exact batch')
    group.add_argument('--agent', type=Path, help='Trusted local visual agent executable (JSON stdin/stdout)')
    args = parser.parse_args()
    reviewer = None
    if args.agent:
        reviewer = local_reviewer(args.agent, args.images)
    elif args.marks:
        def reviewer(request):
            return json.loads(args.marks.read_text(encoding='utf8'))
    if args.renders and (args.mm or args.scene):
        parser.error('Clean renders only support overlap and surface checks')
    if args.mm and not all(0 < n <= 500000 for n in args.mm):
        parser.error('Invalid dimensions')
    if not 1 <= len(args.images) <= 12:
        parser.error('Choose 1 to 12 views')
    try:
        if args.out.exists():
            parser.error('Choose a new output directory')
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
            folder = Path(tmp)/'results'
            folder.mkdir()
            inspect_set(args.images, folder, renders=args.renders, known_mm=args.mm, scene=args.scene,
                        reviewer=reviewer)
            os.rename(folder, args.out)
        print(args.out/'report.json')
    except (OSError, ValueError, KeyError, Image.DecompressionBombError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
