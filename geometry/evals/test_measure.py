"""Synthetic measurements with pixels computed independently of the projector."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

from bob_review import ROOT
from measure import measure


FRONT, SIDE, PLAN = 'CAM_REF_01', 'CAM_REF_02', 'CAM_PLAN_01'
CAMERAS = {
    FRONT: dict(eye=[0, -2, .5], target=[0, 0, .5], lens=36, shift=[.05, -.02]),
    SIDE: dict(eye=[2, 0, .5], target=[0, 0, .5], lens=31.5),
    PLAN: dict(eye=[0, 0, 3], target=[0, 0, 0], ortho=4, up=[1, 0, 0], shift=[-.05, .02]),
}
SIZES = {FRONT: (800, 600), SIDE: (1000, 700), PLAN: (800, 1000)}
XYZ = [.25, .5, .75]
# Front focal length 800 px at 2.5 m depth, side 875 px at 1.75 m.
# Rotated plan has 200 px/m with +X up and +Y left.
PIXELS = {FRONT: [440, 204], SIDE: [750, 225], PLAN: [340, 466]}


class MeasurementTests(unittest.TestCase):
    def test_triangulate_with_shifts_roll_and_mixed_projections(self):
        for names in [(FRONT, SIDE), (SIDE, PLAN), (FRONT, SIDE, PLAN)]:
            with self.subTest(names=names):
                result = measure(CAMERAS, SIZES, {n: PIXELS[n] for n in names})
                np.testing.assert_allclose(result['xyz'], XYZ, atol=1e-10)
                for name in names:
                    view = result['views'][name]
                    np.testing.assert_allclose(view['projected'], PIXELS[name])
                    self.assertLess(view['max_error_px'], 1e-9)

    def test_oblique_plane_and_plan(self):
        for name, plane in [(FRONT, [1, 2, -1, .5]), (PLAN, [0, 0, 2, 1.5])]:
            result = measure(CAMERAS, SIZES, {name: PIXELS[name]}, plane)
            np.testing.assert_allclose(result['xyz'], XYZ, atol=1e-10)

    def test_degenerate_baselines(self):
        for shift in (0, .001):
            cameras = {FRONT: CAMERAS[FRONT], SIDE: dict(CAMERAS[FRONT], eye=[shift, -2, .5])}
            with self.assertRaisesRegex(ValueError, 'Degenerate'):
                measure(cameras, {k: SIZES[FRONT] for k in cameras}, dict.fromkeys(cameras, [360, 284]))
        with self.assertRaisesRegex(ValueError, 'Degenerate'):
            cameras = {FRONT: CAMERAS[PLAN], SIDE: CAMERAS[PLAN]}
            measure(cameras, SIZES, {FRONT: [100, 200], SIDE: [300, 400]})

    def test_unusable_plane_and_clipping(self):
        for plane in ([0, 0, 0, 0], [1, 0, 0, 1], [1, 1e-5, 0, 0], [0, 1, 0, np.nan]):
            with self.assertRaises(ValueError):
                measure(CAMERAS, SIZES, {FRONT: [360, 284]}, plane)
        for y in (-3, -1.999, 499):
            with self.assertRaisesRegex(ValueError, 'clipped'):
                measure(CAMERAS, SIZES, {FRONT: [360, 284]}, [0, 1, 0, y])
        with self.assertRaisesRegex(ValueError, 'clipped'):
            measure({**CAMERAS, PLAN: dict(CAMERAS[PLAN], near=2.5)}, SIZES, PIXELS)

    def test_invalid_observations(self):
        for pixels in ({}, {FRONT: PIXELS[FRONT]}, {FRONT: [1, np.nan], SIDE: [10, 20]},
                       {FRONT: [800, 300], PLAN: [0, 0]}, {SIDE: [500], PLAN: [200, 300]}):
            with self.assertRaises(ValueError):
                measure(CAMERAS, SIZES, pixels)
        with self.assertRaises(ValueError):
            measure(CAMERAS, SIZES, PIXELS, [0, 0, 1, .75])

    def test_cli_upright_plan_and_reprojection_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            refs = []
            for name, size in SIZES.items():
                image = folder / (name + '.png')
                exif = Image.Exif()
                if name == PLAN:
                    size = size[::-1]
                    exif[274] = 6
                Image.new('RGB', size).save(image, exif=exif)
                refs.append(dict(camera=name, file=image.name, type='plan' if name == PLAN else 'view'))
            job = dict(scene='Synthetic', detail='Joint', pipe='future.pipe', cameras=CAMERAS, references=refs)
            (folder/'project.json').write_text(json.dumps(job))
            args = [sys.executable, ROOT/'measure.py', 'project.json', 'points.json', '--px', '2']
            for error, code in [(0, 0), (35, 1)]:
                pixels = {**PIXELS, SIDE: [750, 225+error]}
                points = {'joint': {'pixels': pixels}}
                (folder/'points.json').write_text(json.dumps(points))
                run = subprocess.run(args, cwd=folder, capture_output=True, text=True)
                self.assertEqual(run.returncode, code, run.stderr)
                result = json.loads(run.stdout)['joint']
                self.assertEqual(result['within_tolerance'], code == 0)
                for name, view in result['views'].items():
                    delta = np.abs(np.subtract(view['projected'], pixels[name]))
                    self.assertAlmostEqual(view['max_error_px'], max(delta))
                if not error:
                    np.testing.assert_allclose(result['xyz'], XYZ)
