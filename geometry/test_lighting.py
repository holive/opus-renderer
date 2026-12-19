"""V2 daylight checks in a controlled Bob scene away from the demo kitchen."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

from bob_review import ROOT, camera, read_glb, scout_scene


class DaylightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        bob = Path(shutil.which(os.environ.get('BOB', 'bob'))).resolve()
        (cls.base/'probe.pipe').write_text("""
ground = box(3,3,0.1,at=(0,0,-0.05))
divider = box(0.04,1.2,0.50,at=(0,0,0.25))
marker = box(0.12,0.12,0.02,at=(0,0.8,0.01)) | mat(color=(0.001,1,0.001))
pane = box(0.6,0.3,0.04,at=(0,0.8,0.1)) | mat("glass")
""")
        subprocess.run([bob, 'eval', '--json', '--scene', '--out', 'raw.glb', 'probe.pipe'],
                       cwd=cls.base, check=True, stdout=subprocess.PIPE)
        shot = camera(dict(eye=[0,0,2], target=[0,0,0], ortho=2))
        angled = camera(dict(eye=[2.078,0.8,1.2], target=[0,0.8,0], up=[0,1,0], ortho=.6))
        views = [('Top','top',256,256,shot), ('Angled','angled',256,256,angled)]
        scout_scene(*read_glb(cls.base/'raw.glb'), ['pane'], views, cls.base/'probe.glb')

    def render(self, name, x, color='#ff0000', quality='realistic', shot=1):
        dest = self.base/name
        palette = self.base/(name+'.json')
        palette.write_text(json.dumps({
            'materials': {'matte': {'color': '#808080', 'specular': 0},
                          'panel': {'color': color, 'specular': 0}},
            'parts': {'ground': 'matte', 'divider': 'panel'}}))
        subprocess.run([sys.executable, ROOT/'render_v2.py', self.base/'probe.glb',
                        '--out', dest, '--size', '256', '--samples', '24',
                        '--materials', palette, '--daylight', str(x), '0', '1',
                        '--quality', quality, '--shot', str(shot)],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with Image.open(dest/f'{shot:03d}.png') as image:
            return np.asarray(image, dtype=float)

    def test_direction_and_glass(self):
        left = self.render('left', -1)
        right = self.render('right', 1)
        # The half-metre panel casts its shadow on the opposite side.
        self.assertGreater((left-right)[90:166,84:110].mean(), 15)
        self.assertGreater((right-left)[90:166,146:172].mean(), 15)
        # The green marker remains visible behind a two-interface pane.
        red, green, blue = left[22:30,124:132].mean((0,1))
        self.assertGreater(green-max(red,blue), 70)

    def test_glass_refraction(self):
        # At 60° incidence the first interface must transmit. Reversing the
        # winding test would incorrectly cause total internal reflection.
        image = self.render('angled', 1, shot=2)
        marker = image[110:146,90:166]
        green = marker[:,:,1] - marker[:,:,[0,2]].max(axis=2)
        self.assertGreater(np.count_nonzero(green > 60), 300)

    def test_bounce_on_ground(self):
        # Only the panel color changes. Inspect a separate patch of floor.
        red = self.render('red', 1)
        blue = self.render('blue', 1, '#0000ff')
        difference = (red-blue)[94:162,107:119].mean((0,1))
        self.assertGreater(difference[0], 1)
        self.assertLess(difference[2], -1)

    def test_studio_ignores_daylight(self):
        a = self.render('studio-a', 1, quality='studio')
        b = self.render('studio-b', -1, quality='studio')
        np.testing.assert_array_equal(a,b)
