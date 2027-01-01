"""Render a 4K equirectangular panorama with the native Bob clay pass.

python3 geometry/clay360.py scene.glb room.webp --camera CAM_REF_01
python3 geometry/clay360.py scene.glb room.jpg --position 0 -3 1.55 --yaw 90

An explicit position without a camera looks along +Y unless yaw is set.
"""
import argparse
import math
from pathlib import Path
import struct
import subprocess
import tempfile

from PIL import Image

from bob_review import EQUIRECTANGULAR, camera, read_glb, render, triangles
from native_build import build_native
from render_v2 import embedded


def panorama(doc, name=None, position=None, yaw=None):
    """Level a Bob view. Zero yaw looks along +Y, 90 degrees along +X."""
    eye, heading = position, (0, 1)
    if name is not None or position is None:
        for key, _, (params, ortho) in embedded(doc):
            if (name is None and ortho) or (name is not None and key != name):
                continue
            if ortho:
                raise ValueError('Choose a perspective camera')
            if eye is None:
                eye = params[:3]
            heading = params[9:11]
            break
        else:
            raise ValueError('Perspective camera not found. Choose --camera or --position.')
    if yaw is not None:
        angle = math.radians(yaw)
        heading = (math.sin(angle), math.cos(angle))
    if math.hypot(*heading) < 1e-6:
        raise ValueError('Vertical camera needs an explicit --yaw')
    if not all(math.isfinite(x) and abs(x) <= 1e6 for x in eye):
        raise ValueError('Invalid position')
    x, y, z = eye
    params, _ = camera(dict(eye=eye, target=(x+heading[0], y+heading[1], z), lens=36))
    return params, EQUIRECTANGULAR


def export(meshes, view, output, width=4096):
    if not 64 <= width <= 8192 or width % 2:
        raise ValueError('Width must be even and between 64 and 8192')
    fmt = {'.webp': 'WEBP', '.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG'}.get(output.suffix.lower())
    if not fmt or output.exists():
        raise ValueError('Choose a new .webp, .jpg or .png path')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        work = Path(folder)
        build_native('clay', work)
        render(work, meshes, [('panorama', 'sphere', width, width//2, view)])
        result = work/'sphere.png'
        if fmt != 'PNG':
            with Image.open(result) as im:
                result = work/'encoded'
                im.save(result, format=fmt, quality=90)
        output.hardlink_to(result)
    print(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, help='GLB from geometry/export_glb.py')
    cli.add_argument('output', type=Path, help='WebP or JPEG at quality 90, or PNG')
    cli.add_argument('--width', type=int, default=4096, help='Even width 64–8192 (default 4096)')
    cli.add_argument('--camera', help='Embedded perspective camera, default first')
    cli.add_argument('--position', type=float, nargs=3, help='Override eye in metres, Z up')
    cli.add_argument('--yaw', type=float, help='Degrees clockwise from +Y')
    args = cli.parse_args()
    try:
        if args.source.stat().st_size > 100*1024**2:
            raise ValueError('Source exceeds 100 MiB')
        doc, binary = read_glb(args.source)
        view = panorama(doc, args.camera, args.position, args.yaw)
        meshes = [mesh for _, mesh in triangles(doc, binary)]
        export(meshes, view, args.output, args.width)
    except (OSError, ValueError, KeyError, IndexError, TypeError, ArithmeticError,
            struct.error, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))


if __name__ == '__main__':
    main()
