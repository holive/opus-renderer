"""Review a Bob project or an existing Blender project in clay."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TYPES = ('vista', 'planta', 'detalhe', 'acabamento')


def intake(source):
    data = json.loads(source.read_text(encoding='utf-8'))
    files, cameras, views, plans = set(), set(), [], []
    for item in data['referencias']:
        kind = item['tipo']
        if kind not in TYPES:
            raise ValueError(f'Tipo desconhecido: {kind}')
        path = (source.parent / item['arquivo']).resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        if path in files:
            raise ValueError(f'Referência duplicada: {path.name}')
        files.add(path)
        if kind not in ('vista', 'planta'):
            continue
        camera = item['camera']
        prefix = 'CAM_REF_' if kind == 'vista' else 'CAM_PLANTA_'
        if not camera.startswith(prefix) or camera in cameras:
            raise ValueError(f'Cada {kind} precisa de uma câmera {prefix}* exclusiva.')
        cameras.add(camera)
        entries, tag = (views, 'ref') if kind == 'vista' else (plans, 'planta')
        entries.append(dict(camera=camera, path=str(path), key=f'{tag}_{len(entries)+1:02}'))
    if not views:
        raise ValueError('Inclua ao menos uma vista geral do ambiente.')
    if len(views) == 1:
        print('Recebi uma vista geral. Se tiver outro ângulo, ele ajudará a conferir '
              'as profundidades. Vou seguir com a referência disponível.', file=sys.stderr)
    common = dict(title=data['ambiente'], detail=data['detalhe'], views=views, plans=plans)
    if ('pipe' in data) == ('blend' in data):
        raise ValueError('Use exatamente um modelo, pipe ou blend.')
    if 'pipe' in data:
        if 'frame' in data or 'materiais_vidro' in data:
            raise ValueError('Use uma pose estática e vidros por nome de peça em projetos Bob.')
        return dict(**common, pipe=str((source.parent / data['pipe']).resolve()),
                    cameras=data['cameras'], glass_materials=data.get('vidros', []))
    return dict(**common, blend=str((source.parent / data['blend']).resolve()),
                glass_materials=data.get('materiais_vidro', []),
                **({'frame': int(data['frame'])} if 'frame' in data else {}))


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
        job = dict(demo=True, title='Cozinha 01', detail='Bancada e cristaleira',
                   views=[], plans=[], frame=360, glass_materials=['Reeded glass'])
        if not args.legacy:
            job.pop('frame')
            job.update(pipe=str(ROOT/'demo/cozinha.pipe'),
                       cameras=json.loads((ROOT/'demo/cameras.json').read_text()),
                       glass_materials=['Fluted_glass_982', 'Fluted_glass_987'])
        base = ROOT.parent / 'projects' / 'demo'
    else:
        job = intake(args.project.resolve())
        base = args.project.resolve().parent
        print(f"Vistas gerais: {len(job['views'])}. Plantas: {len(job['plans'])}.")
    bob = 'pipe' in job
    if args.legacy and not args.demo:
        parser.error('--legacy requires --demo')
    if args.save_blend and not bob:
        parser.error('--save-blend requires a Bob project')
    if args.check:
        return
    out = (args.out or base / 'revisao').resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use --out com um diretório novo para preservar a revisão anterior.')
    out.mkdir(parents=True, exist_ok=True)
    blender = os.environ.get('BLENDER', 'blender')
    im = shutil.which('magick') or shutil.which('convert')
    if not im:
        raise RuntimeError('Instale o ImageMagick para montar a prancha.')
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        if args.demo and not bob:
            run(blender, '-b', '--python-exit-code', '1', '-P', ROOT / 'fixtures/kitchen_reference.py', cwd=work)
            job['blend'] = str(work / 'Opus-Kitchen.blend')
        if not bob and not Path(job['blend']).is_file():
            raise FileNotFoundError(job['blend'])
        for ref in job['views'] + job['plans']:
            # Input views must be upright, still raster images, in square pixels.
            path = Path(ref['path'])
            if path.suffix.lower() not in {'.jpg','.jpeg','.png','.webp'}:
                raise ValueError(f'Exporte a vista em PNG, JPEG ou WebP: {path.name}')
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
                '-compose', 'blend', '-composite', ')', '+append', work / ('comparacao_'+key+'.png'))
        note = 'Mesmo modelo 3D nas quatro vistas.'
        if job['glass_materials']:
            note += ' Vidros selecionados ocultos para conferir o interior.'
        run('bash', ROOT / 'board.sh', im, job['title'], job['detail'], note,
            'Bob + Embree' if bob else 'Blender Workbench', cwd=work)
        if bob:
            for name in ('ambiente.glb', 'ambiente.pipe', 'cameras.json', 'solidos.json', 'ambiente.blend'):
                if (work / name).is_file():
                    shutil.copy2(work / name, out / name)
        for pattern in ['frente.png', 'esquerda.png', 'direita.png', 'detalhe.png',
                        'prancha.png', 'comparacao_*.png', 'ref_[0-9]*.png', 'planta_[0-9]*.png']:
            for result in work.glob(pattern):
                if not result.name.endswith('-orig.png'):
                    shutil.copy2(result, out / result.name)
    print(out / 'prancha.png')


if __name__ == '__main__':
    main()
