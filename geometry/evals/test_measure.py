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
from measure import distances, measure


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


class RobustMeasurementTests(unittest.TestCase):
    def test_noise_scaling_and_oblique_plane(self):
        plain = measure(CAMERAS, SIZES, PIXELS)
        self.assertEqual(set(plain), {'xyz', 'views'})
        clean = measure(CAMERAS, SIZES, PIXELS, robust=True)
        self.assertEqual(clean['status'], 'ok')
        np.testing.assert_allclose(clean['xyz'], XYZ, atol=1e-12)
        self.assertTrue(np.all(np.array(clean['sigma_mm']) > 0))
        other = measure(CAMERAS, SIZES, PIXELS, robust=True, pixel_sigma=4)
        np.testing.assert_allclose(other['sigma_mm'], np.multiply(2, clean['sigma_mm']))
        # Independent finite differences of the exact plane intersection.
        plane = [1, 2, -1, .5]
        result = measure(CAMERAS, SIZES, {FRONT: PIXELS[FRONT]}, plane, robust=True)
        self.assertEqual(result['status'], 'plane')
        np.testing.assert_allclose(result['xyz'], XYZ)

        def exact(offset):
            return np.array(measure(CAMERAS, SIZES, {FRONT: PIXELS[FRONT]+offset}, plane)['xyz'])

        gain = np.stack([(exact(d)-exact(-d))/.002 for d in .001*np.eye(2)], axis=1)
        np.testing.assert_allclose(result['covariance_mm2'], 4e6*gain@gain.T, atol=1e-8)

    def test_four_views_with_bad_mark_and_small_noise(self):
        # Fourth camera faces -Y. Its 800 px lens sees the point at 2.5 m.
        cameras = dict(CAMERAS, back=dict(eye=[0, 3, .5], target=[0, 0, .5], lens=36))
        sizes = dict(SIZES, back=(800, 600))
        marks = {FRONT: [441, 204], PLAN: [339, 466], 'back': [320, 219]}
        clean = measure(cameras, sizes, marks, robust=True)
        for bad in ([570, 125], [970, 650]):
            result = measure(cameras, sizes, {SIDE: bad, **marks}, robust=True)
            self.assertEqual(result['status'], 'rejected')
            self.assertEqual(result['rejected'], [SIDE])
            np.testing.assert_allclose(result['xyz'], XYZ, atol=.005)
            np.testing.assert_allclose(result['xyz'], clean['xyz'])
            np.testing.assert_allclose(result['sigma_mm'], clean['sigma_mm'])
            self.assertEqual(set(result['views']), set(cameras))
            self.assertFalse(result['views'][SIDE]['inlier'])
            self.assertGreater(result['views'][SIDE]['max_error_px'], 100)
            for name in marks:
                self.assertTrue(result['views'][name]['inlier'])
                self.assertLess(result['views'][name]['max_error_px'], 2)

    def test_clipped_observation_cannot_vote(self):
        cameras = {**CAMERAS, PLAN: dict(CAMERAS[PLAN], near=2.5)}
        result = measure(cameras, SIZES, PIXELS, robust=True)
        self.assertEqual(result['rejected'], [PLAN])
        self.assertFalse(result['views'][PLAN]['visible'])
        np.testing.assert_allclose(result['xyz'], XYZ)

    def test_propagate_off_diagonal_covariance(self):
        a = measure(CAMERAS, SIZES, PIXELS, robust=True)
        b = measure(CAMERAS, SIZES, {PLAN: [390, 516]}, [0, 0, 1, .75], robust=True)
        # Segment direction (1,1,0) / sqrt(2). The plan contributes 100 mm².
        cov = np.array(a['covariance_mm2'])
        expected = (cov[0, 0] + cov[1, 1] + 2*cov[0, 1])/2 + 100
        segment = distances({'a': a, 'b': b}, {'diag': ['a', 'b']})['diag']
        self.assertAlmostEqual(segment['sigma_mm'], np.sqrt(expected))
        self.assertAlmostEqual(segment['mm'], np.sqrt(2)*250)

    def test_ambiguity_and_two_view_limits(self):
        pair = {FRONT: PIXELS[FRONT], SIDE: PIXELS[SIDE]}
        clean = measure(CAMERAS, SIZES, pair, robust=True)
        self.assertEqual(clean['status'], 'two_view')
        # One vertical mismatch. The plan cannot distinguish two heights.
        for pixels in (pair, PIXELS):
            result = measure(CAMERAS, SIZES, {**pixels, SIDE: [750, 260]}, robust=True)
            self.assertEqual(result['status'], 'ambiguous')
            self.assertEqual(set(result['views']), set(pixels))
            self.assertEqual(result['rejected'], [])
            self.assertTrue(all(v['inlier'] is None for v in result['views'].values()))
            output = distances({'a': clean, 'b': result}, {'length': ['a', 'b']})
            self.assertEqual(output['length'], dict(mm=None, sigma_mm=None))

    def test_invalid_inputs_and_weak_baseline(self):
        for sigma in [0, -1, np.inf, np.nan, True, None, 'bad']:
            with self.assertRaises(ValueError):
                measure(CAMERAS, SIZES, PIXELS, robust=True, pixel_sigma=sigma)
        for marks in [{}, {FRONT: [1, 4]}, {**PIXELS, PLAN: [1, np.nan]}]:
            with self.assertRaises(ValueError):
                measure(CAMERAS, SIZES, marks, robust=True)
        for pairs in [{}, [], {'d': 'ab'}, {'d': ['a', 'b']}, {'d': ['a', 'a']}]:
            with self.assertRaises(ValueError):
                distances({'a': {}}, pairs)
        for shift in (0, .001):
            cameras = {FRONT: CAMERAS[FRONT], SIDE: dict(CAMERAS[FRONT], eye=[shift, -2, .5])}
            with self.assertRaisesRegex(ValueError, 'Degenerate'):
                measure(cameras, dict.fromkeys(cameras, SIZES[FRONT]),
                        dict.fromkeys(cameras, [360, 284]), robust=True)
        with self.assertRaisesRegex(ValueError, 'clipped'):
            measure(CAMERAS, SIZES, {FRONT: [360, 284]}, [0, 1, 0, -3], robust=True)

    def test_cli_distance_and_all_view_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            refs = []
            for name, size in SIZES.items():
                path = folder / (name+'.png')
                Image.new('RGB', size).save(path)
                refs.append(dict(camera=name, file=path.name, type='plan' if name == PLAN else 'view'))
            job = dict(scene='Synthetic', detail='Joint', pipe='future.pipe', cameras=CAMERAS, references=refs)
            (folder/'project.json').write_text(json.dumps(job))
            (folder/'pairs.json').write_text(json.dumps({'width': ['a', 'b']}))
            points = {k: dict(pixels={PLAN: [340, v]}, plane=[0, 0, 1, .75])
                      for k, v in [('a', 466), ('b', 416)]}
            args = [sys.executable, ROOT/'measure.py', 'project.json', 'points.json', '--px', '100',
                    '--distances', 'pairs.json', '--pixel-sigma', '1']
            (folder/'points.json').write_text(json.dumps(points))
            run = subprocess.run(args, cwd=folder, capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            for code in (0, 1):
                if code:
                    points['bad'] = dict(pixels={**PIXELS, SIDE: [790, 260]})
                (folder/'points.json').write_text(json.dumps(points))
                run = subprocess.run(args+['--robust'], cwd=folder, capture_output=True, text=True)
                self.assertEqual(run.returncode, code, run.stderr)
                result = json.loads(run.stdout)
                # Orthographic plan has 5 mm per pixel on X and Y.
                np.testing.assert_allclose(result['points']['a']['sigma_mm'], [5, 5, 0])
                self.assertAlmostEqual(result['distances']['width']['mm'], 250)
                self.assertAlmostEqual(result['distances']['width']['sigma_mm'], np.sqrt(50))
                if code:
                    self.assertFalse(result['points']['bad']['within_tolerance'])
                    self.assertEqual(result['points']['bad']['rejected'], [SIDE])
