"""Run a joint project through calibration, measurement and GLB export."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

from bob_review import ROOT, read_glb
from calibrate import project
from evals.test_joint import scene


@unittest.skipUnless(importlib.util.find_spec('scipy'), 'optional fitting tools')
class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        truth, guess, sizes, anchors = scene()
        self.names = dict(A='CAM_REF_01', B='CAM_REF_02', C='CAM_REF_03', plan='CAM_PLAN_01')
        refs = []
        for key, name in self.names.items():
            Image.new('RGB', sizes[key]).save(self.folder / (key + '.png'))
            refs.append(dict(file=key+'.png', camera=name, type='plan' if key=='plan' else 'view'))
        self.cams = {name: guess[k] for k, name in self.names.items()}
        for p in anchors.values():
            p['pixels'] = {self.names[k]: uv for k, uv in p['pixels'].items()}
        self.initial = dict(scene='Rig', detail='', pipe='box.pipe', references=refs,
                            cameras=self.cams, calibration_pixels={'CAM_REF_01': [[1, 2]]})
        self.write('input.json', self.initial)
        self.write('anchors.json', anchors)
        self.write('check.json', {label: dict(pixels={
            name: project(truth[k], [x, .15, .8], sizes[k])[0].tolist()
            for k, name in self.names.items() if k != 'plan'})
            for label, x in [('left', -.4), ('right', .4)]})
        self.write('pairs.json', {'width': ['left', 'right']})
        self.args = ['calibrate.py', 'input.json', 'anchors.json', '--joint',
                     '--fixed', 'CAM_REF_03', '--pixel-sigma', '.5', '--out', 'fit.json']

    def write(self, name, data):
        (self.folder/name).write_text(json.dumps(data))

    def command(self, tool, *args, expected=0):
        result = subprocess.run([sys.executable, ROOT/tool, *args], cwd=self.folder,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        return result.stdout

    def test_held_out_width_and_provenance(self):
        self.command(*self.args, '--max-px', '3')
        data = json.loads((self.folder/'fit.json').read_text())
        self.assertEqual(data['cameras']['CAM_REF_03'], self.cams['CAM_REF_03'])
        self.assertEqual(data['cameras']['CAM_PLAN_01'], self.cams['CAM_PLAN_01'])
        self.assertEqual(data['calibration_pixels']['CAM_REF_01'][0], [1, 2])
        self.assertEqual(sum(map(len, data['calibration_pixels'].values())),
                         data['joint_fit']['observations'] + 1)
        self.assertEqual(len(data['joint_fit']['worst_marks']), 10)
        self.assertAlmostEqual(data['joint_fit']['points']['11'][2], 2.4, delta=.01)
        report = json.loads(self.command('measure.py', 'fit.json', 'check.json',
                                         '--robust', '--px', '3', '--distances', 'pairs.json'))
        self.assertAlmostEqual(report['distances']['width']['mm'], 800., delta=2.)
        self.assertGreater(report['distances']['width']['sigma_mm'], 0.)
        self.command(*self.args, expected=2)
        self.assertEqual(data, json.loads((self.folder/'fit.json').read_text()))
        self.assertEqual(self.initial, json.loads((self.folder/'input.json').read_text()))

    @unittest.skipUnless(shutil.which(os.getenv('BOB', 'bob')), 'Bob binary required')
    def test_camera_export_without_review(self):
        self.command(*self.args)
        (self.folder/'box.pipe').write_text('front = box(.8,.02,.3,at=(0,.15,.8))\n')
        before = set(self.folder.iterdir())
        self.command('export_glb.py', 'fit.json', '--out', 'scene.glb')
        result = self.folder/'scene.glb'
        self.assertEqual(set(self.folder.iterdir()) - before, {result})
        glb, _ = read_glb(result)
        self.assertEqual({c['name'] for c in glb['cameras']}, set(self.names.values()))

    def test_no_project_on_failure(self):
        for extra in (['--max-px', '.01'], ['--level'], ['--fixed', 'CAM_MISSING']):
            self.command(*self.args, *extra, expected=2)
            self.assertFalse((self.folder/'fit.json').exists())
