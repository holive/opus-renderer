"""Export a static Bob project as a single Scout GLB without rendering."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from PIL import Image

from bob_review import build_scene, shots
from review import intake


def reference_size(path):
    """Match review.py's auto-orient and 1800x1800> resize using image metadata."""
    if path.suffix.lower() not in {'.jpg', '.jpeg', '.png', '.webp'}:
        raise ValueError(f'Export the view as PNG, JPEG or WebP: {path.name}')
    with Image.open(path) as image:
        w, h = image.size
        if image.getexif().get(274) in (5, 6, 7, 8):
            w, h = h, w
    scale = min(1, 1800 / max(w, h))
    return max(1, int(w * scale + .5)), max(1, int(h * scale + .5))


def export(project, out):
    if out.suffix.lower() != '.glb':
        raise ValueError('Use --out with a .glb filename.')
    if os.path.lexists(out):
        raise FileExistsError(f'Use a new filename to preserve {out}.')
    job = intake(project.resolve())
    if 'pipe' not in job:
        raise ValueError('Expected a Bob project. Use review.py for Blender projects.')
    for ref in job['views'] + job['plans']:
        ref['width'], ref['height'] = reference_size(Path(ref['path']))
    views = list(shots(job, require_board=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        build_scene(job, work, views)
        # Publish only a complete GLB, without replacing even a concurrent export.
        out.hardlink_to(work / 'scene.glb')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('--out', required=True, type=Path)
    args = cli.parse_args()
    try:
        export(args.project, args.out)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))
    print(args.out)


if __name__ == '__main__':
    main()
