"""Optional screenshot preparation. No Tesseract or external data required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from promob_reference import parse_footer, prepare, viewport


class ReferenceTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name)/'source.png'
        self.out = Path(folder.name)/'out'
        frame = Image.new('RGB', (800, 520), 'white')
        draw = ImageDraw.Draw(frame)
        draw.rectangle((19, 80, 587, 453), fill='#dddddd', outline='black')
        draw.line((0, 472, 799, 472), fill='black')
        frame.save(self.source)

    def test_footer(self):
        self.assertEqual(parse_footer('Modelo (900x740, 5×420) '), [900, 740.5, 420])
        self.assertIsNone(parse_footer('3D / 900x740 / 420'))
        self.assertIsNone(parse_footer('900x740x420'))

    def test_crop_only(self):
        original = self.source.read_bytes()
        with patch('promob_reference.dimensions') as read:
            report = prepare(self.source, self.out)
            read.assert_not_called()
        self.assertEqual(set(report), {'viewport'})
        x, y, r, b = report['viewport']
        np.testing.assert_allclose(report['viewport'], [20, 81, 587, 453], atol=2)
        with Image.open(self.out/'viewport.png') as crop:
            self.assertEqual(crop.size, (r-x, b-y))
        with self.assertRaises(FileExistsError):
            prepare(self.source, self.out)
        self.assertEqual(original, self.source.read_bytes())

    def test_unrecognized(self):
        with self.assertRaises(ValueError):
            viewport(Image.new('RGB', (800, 520), 'white'))

    def test_conflicting_dimensions_stay_separate(self):
        readings = dict(panel=[1100, 926, 550], footer=[800, 700, 550])
        with patch('promob_reference.dimensions', return_value=readings):
            prepare(self.source, self.out, ocr=True)
        report = json.loads((self.out/'reference.json').read_text())
        self.assertTrue(report['dimension_conflict'])
        self.assertEqual(report['dimensions_mm'], readings)
        self.assertEqual({p.name for p in self.out.iterdir()}, {'viewport.png', 'reference.json'})


if __name__ == '__main__':
    unittest.main()
