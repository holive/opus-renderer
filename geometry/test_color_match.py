"""Run with python3 geometry/test_color_match.py."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from color_match import match
from render_v2 import FINISH, overrides


class ColorMatchTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        stripes = np.tile(np.array([60, 100], dtype='u1'), (8, 4))
        Image.fromarray(stripes).save(self.folder/'v.png')
        Image.fromarray(stripes.T).save(self.folder/'h.png')
        Image.new('RGB', (32, 32), 'white').save(self.folder/'white.png')

    def test_cli_and_renderer(self):
        img = Image.new('RGB', (8, 8), 'black')
        img.paste((12, 40, 71), (2, 2, 6, 6))
        img.putpixel((2, 2), (255, 255, 255))
        img.save(self.folder/'ref.png')
        obj = dict(finish='stone', specular=.2, samples=[
            dict(image='ref.png', box=[2, 2, 6, 6]),
            dict(image='white.png', box=[0, 0, 32, 32]),
            dict(image='ref.png', box=[0, 0, 2, 2])])
        config = self.folder/'config.json'
        config.write_text(json.dumps({'objects': {'Door*': obj}}))
        out, report = self.folder/'finishes.json', self.folder/'report.json'
        subprocess.run([sys.executable, Path(__file__).with_name('color_match.py'),
                        config, '--out', out, '--report', report], check=True)
        entry = json.loads(report.read_text())['objects']['Door*']
        self.assertEqual(entry['color'], '#0C2847')
        self.assertEqual(len(entry['samples']), 3)
        material = overrides(out, ['Door01'])['Door01']
        self.assertEqual(material[3:], (.2, FINISH['stone']))
        np.testing.assert_allclose(material[:3], (np.array([12, 40, 71])/255)**2.2)

    def test_grain_and_override(self):
        for image, requested, expected in [('h', 'auto_wood', 'wood_horizontal'),
                                           ('v', 'auto_wood', 'wood'),
                                           ('white', 'auto_wood', 'wood'),
                                           ('h', 'wood', 'wood')]:
            with self.subTest(image=image, finish=requested):
                obj = dict(finish=requested, samples=[
                    dict(image=image+'.png', box=[0, 0, 8, 8])])
                output, report = match({'objects': {'A': obj}}, self.folder)
                self.assertEqual(output['materials']['A']['finish'], expected)
                self.assertEqual('warning' in report['objects']['A'], image == 'white')

    def test_projection_respects_occlusion(self):
        from project_samples import patches
        labels = np.ones((100, 180), dtype=np.int32)
        labels[15:90, 35:100] = 2
        samples = patches(labels, ['PanelA', 'Door'], ['Panel*', 'Door'], 'a.png', (1,1))
        for name, index in [('Panel*', 1), ('Door', 2)]:
            x,y,u,v = samples[name]['box']
            self.assertTrue((labels[y:v, x:u] == index).all())
            self.assertGreater(u-x, 10)

    def test_native_projection(self):
        from project_samples import project
        from test_panorama_v2 import fixture
        from bob_review import scout_scene, camera, read_glb
        args = fixture(self.folder)
        doc, binary = read_glb(args.glb)
        views = []
        config = {'objects': {'panel': {'finish':'plain'}}, 'views': {}}
        for index, value in enumerate([30, 80, 250, 60]):
            name = f'view{index}'
            view = camera(dict(eye=(3+index*.08,4,1),target=(3,6,1),lens=22))
            views.append((name, name, 160, 90, view))
            config['views'][name] = name+'.png'
            img = Image.new('RGB',(160,90),'white')
            img.paste((value, 20, 10),(30,5,130,85))
            img.save(self.folder/(name+'.png'))
        scout_scene(doc, binary, set(), views, args.glb)
        project(config, self.folder, args.glb)
        output, report = match(config, self.folder)
        self.assertEqual(len(report['objects']['panel']['samples']),4)
        self.assertEqual(output['materials']['panel']['color'],'#46140A')

    def test_invalid_inputs(self):
        sample = dict(image='h.png', box=[0, 0, 8, 8])
        for obj in [dict(samples=[]), dict(samples=[sample], finish='bad'),
                    dict(samples=[sample], specular=2),
                    dict(samples=[dict(sample, box=[0, 0, 9, 8])]),
                    dict(samples=[dict(sample, box=[1, 0, 1, 2])])]:
            with self.assertRaises(ValueError):
                match({'objects': {'A': obj}}, self.folder)


if __name__ == '__main__':
    unittest.main()
