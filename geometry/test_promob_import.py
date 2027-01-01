"""No network or OCR installation needed for these tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from bob_review import scout_scene
from promob_detect import corners, parse_footer, viewport
from promob_import import analyze, inspect_set, scout_export
from promob_views import features, overlap, transfer
from render_v2 import scout_views
from test_promob_camera import DIMS, SIZE, VIEW, fixture


class ImportTest(unittest.TestCase):
    def test_footer(self):
        self.assertEqual(parse_footer('Modelo (900x740, 5×420) '), [900, 740.5, 420])
        self.assertIsNone(parse_footer('3D / 900x740 / 420'))
        self.assertIsNone(parse_footer('900x740x420'))

    def test_unknown_layout(self):
        plain = Image.new('RGB', SIZE, 'white')
        self.assertFalse(analyze(plain)['accepted'])
        self.assertFalse(analyze(plain, renders=True)['accepted'])
        self.assertFalse(overlap(features(plain), features(plain))['overlap_candidate'])

    def test_viewport(self):
        frame = Image.new('RGB', (800, 520), 'white')
        draw = ImageDraw.Draw(frame)
        draw.rectangle((19, 80, 587, 453), fill='#dddddd', outline='black')
        draw.line((0, 472, 799, 472), fill='black')
        np.testing.assert_allclose(viewport(frame), [20, 81, 587, 453], atol=2)

    def test_outline(self):
        image = Image.new('RGB', (600, 400), 'white')
        draw = ImageDraw.Draw(image)
        vertices = [(135, 140), (465, 140), (160, 335), (440, 335), (180, 92), (420, 92)]
        for i, j in ((0, 1), (0, 2), (1, 3), (2, 3), (0, 4), (1, 5), (4, 5)):
            draw.line((vertices[i], vertices[j]), fill='black', width=2)
        np.testing.assert_allclose(corners(image, [0, 0, *image.size]), vertices, atol=3)

    def test_dimension_conflict(self):
        im = Image.new('RGB', SIZE)
        with patch('promob_import.viewport', return_value=VIEW), \
                patch('promob_import.corners', return_value=fixture().tolist()), \
                patch('promob_import.dimensions') as read:
            read.return_value = dict(panel=DIMS, footer=[900, 740, 680])
            row = analyze(im)
            self.assertTrue(row['accepted'])
            self.assertTrue(row['dimension_conflict'])
            read.return_value = dict(panel=DIMS, footer=[1800, 1480, 840])
            self.assertFalse(analyze(im)['accepted'])
            read.return_value = dict(panel=None, footer=DIMS)
            self.assertFalse(analyze(im)['accepted'])
            read.side_effect = FileNotFoundError()
            self.assertFalse(analyze(im)['accepted'])
            self.assertTrue(analyze(im, known_mm=DIMS)['accepted'])

    def test_scout_round_trip(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            glb = path/'scene.glb'
            scout_scene(dict(asset=dict(version='2.0', generator='bob'), nodes=[]), b'', [], [], glb)
            pic = path/'input.png'
            Image.new('RGB', SIZE).save(pic)
            with patch('promob_import.viewport', return_value=VIEW), \
                    patch('promob_import.corners', return_value=fixture().tolist()):
                report = inspect_set([pic], path, known_mm=DIMS, scene=glb)
            data = json.loads((path/'scout.json').read_text())
            name, ratio, (params, ortho) = next(scout_views(data, data['sceneId']))
            self.assertFalse(ortho)
            self.assertEqual(name, 'CAM_REF_01')
            self.assertAlmostEqual(ratio, 920/740)
            np.testing.assert_allclose(params[:3], [.85, -1.65, 1.08], atol=1.e-5)
            report['views'][0]['accepted'] = False
            with self.assertRaises(ValueError):
                scout_export(report['views'], glb)

    def test_matching(self):
        rng = np.random.default_rng(37)
        a = rng.integers(0, 255, (188, 247), dtype='uint8')
        p = features(Image.fromarray(a))
        q = features(Image.fromarray(np.roll(a, (3, 9), axis=(0, 1))))
        metrics = overlap(p, q)
        self.assertTrue(metrics['overlap_candidate'])
        pos = transfer(np.array(metrics['homography']), [[90, 71]])
        np.testing.assert_allclose(pos, [[99, 74]], atol=1)
        b = rng.integers(0, 255, a.shape, dtype='uint8')
        self.assertFalse(overlap(p, features(Image.fromarray(b)))['overlap_candidate'])


if __name__ == '__main__':
    unittest.main()
