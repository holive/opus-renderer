"""Estimate V2 material overrides from projected or manual sRGB rectangles.

Example config (image paths relative to config, right and bottom exclusive):
{"objects":{"Door*":{"finish":"auto_wood","specular":0.03,
                     "samples":[{"image":"ref.png","box":[0,0,64,64]}]}}}
Grain is measured in image coordinates, without perspective or lighting correction.
"""
import argparse
import json
import re
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from render_v2 import FINISH, bounded


def hex_rgb(rgb):
    return '#' + bytes(np.rint(rgb).astype('u1')).hex().upper()


def grain(score):
    if score > .15:
        return 'vertical'
    if score < -.15:
        return 'horizontal'
    return 'uncertain'


def measure(folder, sample):
    box = sample['box']
    with Image.open(folder / sample['image']) as image:
        if (not isinstance(box, list) or len(box) != 4
                or any(type(v) is not int for v in box)
                or not 0 <= box[0] < box[2] <= image.width
                or not 0 <= box[1] < box[3] <= image.height):
            raise ValueError(f"Invalid box {box} for {sample['image']} {image.size}")
        pixels = np.asarray(image.crop(box).convert('RGB'))

    rgb = np.median(pixels.reshape(-1, 3), axis=0)
    score = 0.
    if min(pixels.shape[:2]) >= 2:
        # Vertical lines change intensity across columns. Regularize weak gradients.
        luma = pixels @ np.array([.299, .587, .114], dtype='f')
        dx = float(np.abs(np.diff(luma, axis=1)).mean())
        dy = float(np.abs(np.diff(luma, axis=0)).mean())
        score = (dx - dy) / (dx + dy + 2.)
    return rgb, score, dict(part=sample.get('part'), image=sample['image'], box=box, color=hex_rgb(rgb),
                            grain=grain(score), grain_score=round(score, 5))


def match(config, folder, *, selection=None):
    if not isinstance(config.get('objects'), dict) or not config['objects']:
        raise ValueError('Expected a nonempty objects mapping')
    materials, report = {}, {}
    parts = (selection['parts'] if selection is not None else
             {name: name for name in config['objects']})
    active = set(parts.values())
    for name, obj in config['objects'].items():
        if name not in active:
            continue
        finish = obj.get('finish', 'plain')
        if finish == 'mirror':
            # Image samples describe the reflected room, not the tint of the mirror.
            color = obj.get('color', '#FFFFFF')
            if not re.fullmatch('#[0-9a-fA-F]{6}', color) or 'specular' in obj:
                raise ValueError(f'Use #RRGGBB and reflectivity for mirror {name}')
            strength = bounded(obj.get('reflectivity', .92), 0, 1)
            materials[name] = dict(color=color, finish=finish, reflectivity=strength)
            report[name] = dict(**materials[name], samples=[], source='explicit')
            continue
        if finish != 'auto_wood' and finish not in FINISH:
            raise ValueError(f'Unknown finish for {name}: {finish}')
        specular = bounded(obj.get('specular', .03), 0, 1)
        if not isinstance(obj.get('samples'), list) or not obj['samples']:
            raise ValueError(f'Expected samples for {name}')
        colors, scores, samples = zip(*(measure(folder, s) for s in obj['samples']))
        # Equal weight per rectangle regardless of resolution or crop area.
        color = hex_rgb(np.median(colors, axis=0))
        direction = grain(np.median(scores))
        entry = dict(samples=samples, grain=direction, requested_finish=finish)
        if finish == 'auto_wood':
            finish = 'wood_horizontal' if direction == 'horizontal' else 'wood'
            if direction == 'uncertain':
                entry['warning'] = 'Uncertain image grain. Using vertical wood.'
        materials[name] = dict(color=color, finish=finish, specular=specular)
        report[name] = {**entry, **materials[name]}
    result = dict(objects=report)
    if selection is not None:
        result['preservedMaps'] = selection['preservedMaps']
    return dict(materials=materials, parts=parts), result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--glb', type=Path, help='Derive missing rectangles from calibrated views')
    parser.add_argument('--keep-maps', action='store_true',
                        help='Keep GLB base-color maps when generating the palette. Requires --glb.')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.keep_maps and not args.glb:
        parser.error('--keep-maps requires --glb')
    paths = [p.resolve() for p in vars(args).values() if isinstance(p, Path)]
    if len(set(paths)) != len(paths):
        parser.error('Config, output and report paths must be distinct')
    try:
        config = json.loads(args.config.read_text(encoding='utf8'))
        selection = None
        if args.glb:
            from project_samples import project
            selection = project(config, args.config.parent, args.glb, keep_maps=args.keep_maps)
        finishes, report = match(config, args.config.parent, selection=selection)
        if args.out.exists() or args.report.exists():
            raise ValueError('Choose new output paths')
        for path, data in [(args.out, finishes), (args.report, report)]:
            with path.open('x', encoding='utf8') as target:
                target.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    except (subprocess.CalledProcessError, ImportError, OSError, KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
