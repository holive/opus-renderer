"""Synthetic checks. Run with python3 geometry/test_promob_camera.py."""
import json
import unittest

import numpy as np

from bob_review import camera
from promob_camera import calibrate


SIZE = [1260, 920]
VIEW = [57, 116, 977, 856]
DIMS = [900, 740, 420]
CORNERS = np.array([[-.45, 0, .37], [.45, 0, .37],
                    [-.45, 0, -.37], [.45, 0, -.37],
                    [-.45, .42, .37], [.45, .42, .37]])


def pixels(spec, size):
    """Reproject using the inverse of the V2 primary ray equations."""
    params, ortho = camera(spec)
    assert not ortho
    eye, right, up, forward = np.reshape(params[:12], (4, 3))
    span, sx, sy, _ = params[12:]
    width, height = size
    vectors = CORNERS-eye
    rays = vectors / (vectors @ forward)[:, None]
    return np.column_stack((width*(.5-sx + (rays @ right)/span),
                            height*.5 + width*(sy - (rays @ up)/span)))


def fixture(x=.85):
    spec = dict(eye=[x, -1.65, 1.08], target=[.04, .1, -.02], lens=31)
    return pixels(spec, [920, 740])+VIEW[:2]


class CameraTest(unittest.TestCase):
    def test_offset_and_crop(self):
        for x in [-.85, 0., .85]:
            with self.subTest(x=x):
                uv = fixture(x)
                report = calibrate(SIZE, VIEW, uv, DIMS)
                json.dumps(report, allow_nan=False)
                self.assertTrue(report['accepted'], report['reason'])
                self.assertLess(report['rms_px'], 1.e-6)
                self.assertLess(max(report['validation']['both_px']), 1.e-6)
                self.assertLess(max(report['validation']['single_px']), 1.e-6)
                full, crop = report['camera_full'], report['camera_crop']
                np.testing.assert_allclose(full['eye'], [x, -1.65, 1.08], atol=1.e-6)
                np.testing.assert_allclose(pixels(full, SIZE), uv, atol=1.e-6)
                np.testing.assert_allclose(pixels(crop, [920, 740]), uv-VIEW[:2], atol=1.e-6)
                self.assertAlmostEqual(crop['lens'], 31)
                self.assertEqual(crop['shift'], [0, 0])

    def test_independent_holdouts(self):
        uv = fixture()
        uv[4] += [18, -24]
        report = calibrate(SIZE, VIEW, uv, DIMS)
        self.assertFalse(report['accepted'])
        valid = report['validation']
        np.testing.assert_allclose(valid['both_px'], [30, 0], atol=1.e-6)
        self.assertAlmostEqual(valid['single_px'][0], 30, places=5)
        np.testing.assert_allclose(valid['predicted'], fixture(), atol=1.e-6)

    def test_wrong_depth_or_center(self):
        uv = fixture()
        report = calibrate(SIZE, VIEW, uv, [900, 740, 650])
        self.assertFalse(report['accepted'])
        self.assertLess(report['validation']['front_rms_px'], 1.e-6)
        self.assertGreater(report['validation']['mean_px'], 10)
        self.assertFalse(calibrate(SIZE, [0, 0, *SIZE], uv, DIMS)['accepted'])

    def test_scale_ambiguity(self):
        a = calibrate(SIZE, VIEW, fixture(), DIMS)
        b = calibrate(SIZE, VIEW, fixture(), np.multiply(DIMS, 2))
        self.assertTrue(b['ambiguities'])
        np.testing.assert_allclose(b['camera_full']['eye'], np.multiply(a['camera_full']['eye'], 2))
        self.assertAlmostEqual(a['focal_px'], b['focal_px'])

    def test_front_parallel(self):
        uv = pixels(dict(eye=[0, -2, .75], target=[0, 0, .75], lens=24),
                    [920, 740])+VIEW[:2]
        report = calibrate(SIZE, VIEW, uv, DIMS)
        self.assertFalse(report['accepted'])
        self.assertIn('focal', report['reason'])

    def test_bad_inputs(self):
        uv = fixture()
        for args in [([1, 2], VIEW, uv, DIMS), (SIZE, [-1, 0, *SIZE], uv, DIMS),
                     (SIZE, VIEW, uv[:5], DIMS), (SIZE, VIEW, uv[::-1], DIMS),
                     (SIZE, VIEW, uv+500, DIMS), (SIZE, VIEW, uv*np.nan, DIMS),
                     (SIZE, VIEW, uv, [80, 90, -20]), (SIZE, VIEW, uv, [1, 2, np.inf])]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                calibrate(*args)


if __name__ == '__main__':
    unittest.main()
