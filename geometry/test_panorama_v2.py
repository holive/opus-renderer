"""Run with python3 geometry/test_panorama_v2.py on the native V2 toolchain."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from bob_review import camera, scout_scene
from render_v2 import panorama_camera, render


def fixture(folder):
    # One square at +Y relative to the translated eye, in glTF coordinates.
    points = np.array([[2, 0, -6], [4, 0, -6], [4, 2, -6], [2, 2, -6]], dtype='<f4')
    binary = (points.tobytes() + np.array([[0, 0, 1]]*4, dtype='<f4').tobytes()
              + np.array([0, 1, 2, 0, 2, 3], dtype='<u4').tobytes())
    doc = dict(asset=dict(generator='bob', version='2.0'), nodes=[dict(mesh=0, name='panel')],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1), indices=2)])],
               buffers=[dict(byteLength=len(binary))],
               bufferViews=[dict(buffer=0, byteOffset=i, byteLength=n)
                            for i,n in [(0,48),(48,48),(96,24)]],
               accessors=[dict(bufferView=i, componentType=code, count=n, type=t)
                          for i,code,n,t in [(0,5126,4,'VEC3'),(1,5126,4,'VEC3'),(2,5125,6,'SCALAR')]])
    views = []
    for name, target in [('front',(3,5,2)), ('right',(4,4,1)), ('back',(3,3,1))]:
        view = camera(dict(eye=(3,4,1),target=target,lens=32,shift=(.4,.3)))
        views.append((name, name, 160, 90, view))
    views.append(('plan','plan',160,90,camera(dict(eye=(3,4,8),target=(3,4,0),ortho=6))))
    scout_scene(doc, binary, set(), views, folder/'scene.glb')
    (folder/'materials.json').write_text(json.dumps(dict(
        materials=dict(red=dict(color='#FF0000',finish='light')), parts=dict(panel='red'))))
    return argparse.Namespace(glb=folder/'scene.glb', materials=folder/'materials.json',
                              scout=None, shot=None, size=256, samples=8, uniform=False,
                              daylight=[.72,-.49,.24], panorama=True)


class PanoramaV2Test(unittest.TestCase):
    def test_render(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            args = fixture(folder)
            for mode in ['studio', 'realistic']:
                args.quality, args.out = mode, folder/mode
                render(args)
                report = json.loads((args.out/'manifest.json').read_text())
                self.assertEqual(report['projection'], 'equirectangular')
                self.assertEqual([s['index'] for s in report['shots']], [1,2,3])
                for shot, hits in zip(report['shots'], [{128}, {64}, {0,255}]):
                    with self.subTest(mode=mode, view=shot['name']):
                        with Image.open(args.out/shot['file']) as image:
                            self.assertEqual(image.size, (256,128))
                            r,g,b = np.array(image).transpose(2,0,1)
                            red = (r>220) & (g<40) & (b<40)
                        for x in [0,64,128,192,255]:
                            self.assertEqual(bool(red[64,x]), x in hits)
                        self.assertFalse(red[[0,-1]].any())

    def test_invalid_camera_and_width(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            args = fixture(folder)
            args.out, args.shot = folder/'out', 4
            with self.assertRaisesRegex(ValueError, 'perspective'):
                render(args)
            args.size = 255
            with self.assertRaisesRegex(ValueError, 'even'):
                render(args)
            with self.assertRaisesRegex(ValueError, 'heading'):
                panorama_camera(camera(dict(eye=(0,0,0),target=(0,0,1),lens=36))[0])


if __name__ == '__main__':
    unittest.main()
