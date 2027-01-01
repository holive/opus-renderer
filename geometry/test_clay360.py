"""Run with python3 geometry/test_clay360.py on the native clay toolchain."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from bob_review import panorama_rgb
from clay360 import export, panorama


class Clay360Test(unittest.TestCase):
    def test_tint_matches_all_input_values(self):
        grey = np.arange(256, dtype='u1').reshape(16, 16)
        original = np.stack([grey, grey*.99, grey*.96], axis=2).astype('u1')
        np.testing.assert_array_equal(panorama_rgb(grey), original)

    def test_projection(self):
        # A vertical square at +Y, seen head on, to the left and across the seam.
        points = np.array([[-1, 2, -1], [1, 2, -1], [1, 2, 1], [-1, 2, 1]], dtype='f')
        meshes = [points[[[0, 1, 2], [0, 2, 3]]]]
        with TemporaryDirectory() as folder:
            for yaw, hits in [(0, {128}), (90, {64}), (180, {0, 255})]:
                with self.subTest(yaw=yaw):
                    view = panorama({}, position=(0, 0, 0), yaw=yaw)
                    path = Path(folder)/f'{yaw}.png'
                    export(meshes, view, path, 256)
                    with Image.open(path) as image:
                        self.assertEqual(image.size, (256, 128))
                        red = np.array(image)[:, :, 0]
                    for x in [0, 64, 128, 192, 255]:
                        self.assertEqual(bool(red[64, x] < 230), x in hits)
                    self.assertTrue((red[[0, -1]] == 246).all())


if __name__ == '__main__':
    unittest.main()
