"""Controlled pose, focal length and metric plane recovery for joint.py."""
from copy import deepcopy
import importlib.util
import json
import unittest

import numpy as np

from calibrate import project
from joint import refine


def scene():
    truth = {
        'A': dict(eye=[.2, -5, 1.25], target=[0, .3, 1.1], lens=30, shift=[.04, -.03],
                  up=[.05, 0, 1]),
        'B': dict(eye=[3.7, -4, 1.9], target=[0, .3, 1.2], lens=27, shift=[-.02, .01]),
        'C': dict(eye=[-4.6, -2.8, 1.45], target=[0, .4, 1.1], lens=33),
        'plan': dict(eye=[0, 0, 4], target=[0, 0, 0], up=[1, 0, 0], ortho=5),
    }
    sizes = {'A': (1600, 1200), 'B': (1100, 950), 'C': (1400, 1080), 'plan': (900, 1024)}
    rng = np.random.default_rng(29)
    points = {}
    for z in (0., 2.4):
        for x in (-1., 0., 1.):
            for y in (-.6, 1.):
                xyz = [x, y, z]
                pixels = {}
                for name in truth:
                    if (name == 'C' and x == 0) or (name == 'plan' and z):
                        continue
                    uv, _ = project(truth[name], xyz, sizes[name])
                    pixels[name] = (uv + rng.normal(0., .35, 2)).tolist()
                point = dict(xyz=[x, 1.15 if y == 1 else y, 2.27 if z else z], pixels=pixels,
                             sigma=[0, .2 if y == 1 else 0, .2 if z else 0],
                             groups=[None, 'wall' if y == 1 else None, 'ceiling' if z else None])
                points[str(len(points))] = point
    guess = deepcopy(truth)
    for name in ('A', 'B'):
        guess[name]['eye'][0] += .11
        guess[name]['eye'][1] -= .13
        guess[name]['target'][2] += .06
        guess[name]['lens'] *= 1.08
        guess[name]['up'] = [0, 0, 1]
    guess['unused'] = guess['B']
    return truth, guess, sizes, points


@unittest.skipUnless(importlib.util.find_spec('scipy'), 'optional camera fitting')
class JointTests(unittest.TestCase):
    def test_noisy_shared_planes_and_held_out_projection(self):
        truth, guess, sizes, points = scene()
        original = deepcopy((guess, points))
        result = refine(guess, sizes, points, fixed=['C'], pixel_sigma=.5)
        self.assertEqual(original, (guess, points))
        json.dumps(result, allow_nan=False)
        self.assertEqual(result['parameters'], 16)
        self.assertEqual(result['observations'], 38)
        self.assertLess(result['median_px'], .6)
        self.assertGreater(result['initial_median_px'], 10.)
        self.assertNotIn('unused', result['views'])
        for name in ('unused', 'plan', 'C'):
            self.assertEqual(result['cameras'][name], guess[name])
        for name in ('A', 'B'):
            fitted = result['cameras'][name]
            self.assertEqual(fitted['shift'], truth[name]['shift'])
            self.assertAlmostEqual(fitted['lens'], truth[name]['lens'], delta=.5)
            self.assertGreater(result['views'][name]['lens_std_mm'], 0.)
            held = [[.25, .15, 1.3], [-.4, -.3, 1.9]]
            np.testing.assert_allclose(project(fitted, held, sizes[name])[0],
                                       project(truth[name], held, sizes[name])[0], atol=1.)
        for key, p in points.items():
            for axis, target in enumerate((None, 1., 2.4)):
                value = result['points'][key][axis]
                std = result['point_std_m'][key][axis]
                if p['sigma'][axis]:
                    self.assertAlmostEqual(value, target, delta=.01)
                    self.assertEqual(value, result['points']['11'][axis])
                    self.assertGreater(std, 0.)
                    self.assertLess(std, .01)
                else:
                    self.assertEqual(value, p['xyz'][axis])
                    self.assertEqual(std, 0.)

    def test_ortho_group_counts_one_prior(self):
        plan = dict(eye=[0, 0, 4], target=[0, 0, 0], ortho=8)
        points = {str(y): dict(xyz=[0, y, 0], sigma=[.01, 0, 0],
                               groups=['wall', None, None], pixels={'plan': [401, 300-100*y]})
                  for y in (-1, 1)}
        result = refine({'plan': plan}, {'plan': (800, 600)}, points, pixel_sigma=1.)
        self.assertEqual(result['parameters'], 1)
        # 100 px/m. One Gaussian prior and two equal soft-L1 observations.
        px = 100 * result['points']['1'][0]
        self.assertAlmostEqual(px + 2*(px-1)/np.hypot(1, px-1), 0., places=5)

    def test_gross_outlier_reported(self):
        _, guess, sizes, points = scene()
        points['2']['pixels']['B'][0] += 75
        result = refine(guess, sizes, points, fixed=['C'], pixel_sigma=.5)
        self.assertGreater(result['views']['B']['max_error_px'], 70)
        self.assertLess(result['median_px'], .65)
        self.assertAlmostEqual(result['points']['11'][2], 2.4, delta=.01)

    def test_focal_depth_ambiguity_and_lens_lock(self):
        cameras = {'a': dict(eye=[0, -4, 1], target=[0, 0, 1], lens=36)}
        points = {str(i): dict(xyz=[x, 0, z], pixels={'a': [400+200*x, 500-200*z]})
                  for i, (x, z) in enumerate([(-1, 0), (1, 0), (-1, 2), (1, 2)])}
        with self.assertRaisesRegex(ValueError, 'Degenerate'):
            refine(cameras, {'a': (800, 600)}, points)
        result = refine(cameras, {'a': (800, 600)}, points, lock_lens=True)
        self.assertEqual(result['cameras']['a']['lens'], 36)
        self.assertLess(result['max_error_px'], 1e-8)

    def test_metric_priors_cannot_hide_unobservable_geometry(self):
        truth, _, sizes, points = scene()
        for p in points.values():
            p['sigma'] = [.1, .1, .1]
            p.pop('groups')
            p['pixels'].pop('plan', None)
        with self.assertRaisesRegex(ValueError, 'Degenerate'):
            refine(truth, sizes, points, fixed=['C'])
        invisible = dict(xyz=[0, 0, 1], sigma=[0, 0, .1], pixels={'plan': [450, 512]})
        with self.assertRaisesRegex(ValueError, 'Degenerate'):
            refine(truth, sizes, {'p': invisible})

    def test_clipping_invalid_pixels_and_groups(self):
        _, guess, sizes, points = scene()
        for invalid in (dict(xyz=[0, -9, 0]), dict(sigma=[-1, 0, 0]),
                        dict(pixels={'B': [1100, 50]}), dict(pixels={'A': [0, np.nan]}),
                        dict(groups=[None, 'wall', None]), dict(pixels={'unknown': [0, 0]})):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                refine(guess, sizes, {**points, '0': {**points['0'], **invalid}})
        with self.assertRaisesRegex(ValueError, 'four distinct'):
            refine(guess, sizes, {'0': points['0']})
