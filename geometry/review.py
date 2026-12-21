"""Review a Bob project or an existing Blender project in clay."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TYPES = ('view', 'plan', 'detail', 'finish')


def migrate_project(data):
    """Read original project files without rewriting user paths or part names."""
    fields = {'ambiente': 'scene', 'detalhe': 'detail', 'referencias': 'references',
              'vidros': 'glass_parts', 'materiais_vidro': 'glass_materials'}
    types = {'vista': 'view', 'planta': 'plan', 'detalhe': 'detail', 'acabamento': 'finish'}
    cameras = {'CAM_FRENTE': 'CAM_FRONT', 'CAM_ESQUERDA': 'CAM_LEFT',
               'CAM_DIREITA': 'CAM_RIGHT', 'CAM_DETALHE': 'CAM_DETAIL'}

    def rename(name):
        return cameras.get(name, name.replace('CAM_PLANTA_', 'CAM_PLAN_', 1))

    project = {fields.get(k, k): v for k, v in data.items()}
    for ref in project['references']:
        ref['type'] = types[ref.pop('tipo')]
        ref['file'] = ref.pop('arquivo')
        if 'camera' in ref:
            ref['camera'] = rename(ref['camera'])
    if 'pipe' in project:
        project['cameras'] = {rename(k): v for k, v in project['cameras'].items()}
    else:
        project['camera_aliases'] = {v: k for k, v in cameras.items()}
    return project


def intake(source):
    data = json.loads(source.read_text(encoding='utf-8'))
    if 'referencias' in data:
        data = migrate_project(data)
    files, cameras, views, plans = set(), set(), [], []
    for item in data['references']:
        kind = item['type']
        if kind not in TYPES:
            raise ValueError(f'Unknown reference type: {kind}')
        path = (source.parent / item['file']).resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        if path in files:
            raise ValueError(f'Duplicate reference: {path.name}')
        files.add(path)
        if kind not in ('view', 'plan'):
            continue
        camera = item['camera']
        prefix = 'CAM_REF_' if kind == 'view' else 'CAM_PLAN_'
        if not camera.startswith(prefix) or camera in cameras:
            raise ValueError(f'Each {kind} needs a unique {prefix}* camera.')
        cameras.add(camera)
        entries, tag = (views, 'ref') if kind == 'view' else (plans, 'plan')
        entries.append(dict(camera=camera, path=str(path), key=f'{tag}_{len(entries)+1:02}'))
    if not views:
        raise ValueError('Include at least one overall view of the room.')
    if len(views) == 1:
        print('Only one overall view. Another angle would help check depth. '
              'Continuing with the available reference.', file=sys.stderr)
    common = dict(title=data['scene'], detail=data['detail'], views=views, plans=plans)
    if ('pipe' in data) == ('blend' in data):
        raise ValueError('Choose one model file, either pipe or blend.')
    if 'pipe' in data:
        if 'frame' in data or 'glass_materials' in data:
            raise ValueError('Bob projects require a static pose and glass panes listed by part name.')
        return dict(**common, pipe=str((source.parent / data['pipe']).resolve()),
                    calibration_pixels=data.get('calibration_pixels', {}),
                    cameras=data['cameras'], glass_materials=data.get('glass_parts', []))
    return dict(**common, blend=str((source.parent / data['blend']).resolve()),
                camera_aliases=data.get('camera_aliases', {}),
                glass_materials=data.get('glass_materials', []),
                **({'frame': int(data['frame'])} if 'frame' in data else {}))


def evidence(job, folder):
    """Bind each comparison to its source, camera assignment and exported model."""
    def digest(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    refs = {r['key']: dict(camera=r['camera'], source=digest(r['path']),
                           comparison=digest(folder/('comparison_'+r['key']+'.png')))
            for r in job['views'] + job['plans']}
    result = dict(references=refs, glb=digest(folder/'scene.glb'),
                  glass_parts=sorted(job['glass_materials']))
    if 'pipe' in job:
        result['calibration_pixels'] = job.get('calibration_pixels', {})
    return result


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('project', type=Path, nargs='?')
    mode.add_argument('--demo', action='store_true')
    parser.add_argument('--legacy', action='store_true', help='Use the original Blender demo')
    parser.add_argument('--save-blend', action='store_true', help='Also export a static Blender copy')
    parser.add_argument('--check', action='store_true', help='Check reference inventory only')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.demo:
        job = dict(demo=True, title='Kitchen 01', detail='Countertop and display cabinet',
                   views=[], plans=[], frame=360, glass_materials=['Reeded glass'])
        if not args.legacy:
            job.pop('frame')
            job.update(pipe=str(ROOT/'demo/kitchen.pipe'),
                       cameras=json.loads((ROOT/'demo/cameras.json').read_text()),
                       glass_materials=['Fluted_glass_982', 'Fluted_glass_987'])
        base = ROOT.parent / 'projects' / 'demo'
    else:
        job = intake(args.project.resolve())
        base = args.project.resolve().parent
        print(f"Overall views: {len(job['views'])}. Floor plans: {len(job['plans'])}.")
    bob = 'pipe' in job
    if args.legacy and not args.demo:
        parser.error('--legacy requires --demo')
    if args.save_blend and not bob:
        parser.error('--save-blend requires a Bob project')
    if args.check:
        return
    out = (args.out or base / 'review').resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use --out with a new directory to preserve the previous review.')
    out.mkdir(parents=True, exist_ok=True)
    blender = os.environ.get('BLENDER', 'blender')
    im = shutil.which('magick') or shutil.which('convert')
    if not im:
        raise RuntimeError('Install ImageMagick to assemble the board.')
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        if args.demo and not bob:
            run(blender, '-b', '--python-exit-code', '1', '-P', ROOT / 'fixtures/kitchen_reference.py', cwd=work)
            job['blend'] = str(work / 'Kitchen.blend')
        if not bob and not Path(job['blend']).is_file():
            raise FileNotFoundError(job['blend'])
        for ref in job['views'] + job['plans']:
            # Input views must be upright, still raster images, in square pixels.
            path = Path(ref['path'])
            if path.suffix.lower() not in {'.jpg','.jpeg','.png','.webp'}:
                raise ValueError(f'Export the view as PNG, JPEG or WebP: {path.name}')
            src = work / (ref['key'] + '-orig.png')
            run(im, str(path)+'[0]', '-auto-orient', '-resize', '1800x1800>', src)
            size = subprocess.check_output([im, src, '-format', '%w %h', 'info:'], text=True)
            ref['width'], ref['height'] = map(int, size.split())
        jobfile = work / 'job.json'
        jobfile.write_text(json.dumps(job), encoding='utf-8')
        if bob:
            import bob_review
            bob_review.build(job, work)
            if args.save_blend:
                run(blender, '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code',
                    '1', '-P', ROOT / 'save_blend.py', '--', jobfile, cwd=work)
        else:
            run(blender, '-b', '--disable-autoexec', job['blend'], '--python-exit-code', '1',
                '-P', ROOT / 'clay.py', '--', jobfile, cwd=work)
        for ref in job['views'] + job['plans']:
            key = ref['key']
            src, clay = work / (key+'-orig.png'), work / (key+'.png')
            run(im, src, clay, '(', src, clay, '-define', 'compose:args=50',
                '-compose', 'blend', '-composite', ')', '+append', work / ('comparison_'+key+'.png'))
        note = 'All four views use the same model.'
        if job['glass_materials']:
            note += ' Selected glass panes are hidden to show the interior.'
        run('bash', ROOT / 'board.sh', im, job['title'], job['detail'], note,
            'Bob + Embree' if bob else 'Blender Workbench', cwd=work)
        if bob:
            for name in ('scene.glb', 'scene.pipe', 'cameras.json', 'solids.json', 'scene.blend'):
                if (work / name).is_file():
                    shutil.copy2(work / name, out / name)
        for pattern in ['front.png', 'left.png', 'right.png', 'detail.png',
                        'board.png', 'comparison_*.png', 'ref_[0-9]*.png', 'plan_[0-9]*.png']:
            for result in work.glob(pattern):
                if not result.name.endswith('-orig.png'):
                    shutil.copy2(result, out / result.name)
    if bob:
        (out/'evidence.json').write_text(json.dumps(evidence(job, out), indent=2))
    print(out / 'board.png')


if __name__ == '__main__':
    main()
