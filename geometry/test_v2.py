"""Black-box checks for the Bob GLB → V2 path. Run with unittest discovery."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent


def pixels(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGB'), dtype=float)


def write_json(path, data):
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


class BobV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        cls.env = dict(os.environ, BLENDER='blender-must-not-run')
        if 'BOB' in cls.env and os.sep in cls.env['BOB']:
            cls.env['BOB'] = str(Path(cls.env['BOB']).resolve())
        project = cls.base / 'project.json'
        spec = json.loads((HERE / 'example-bob.json').read_text())
        spec['cameras']['CAM_PLAN_01']['near'] = 2.10
        write_json(project, spec)
        # A small red fiducial in front of the glass and a green one above the
        # countertop. The latter is visible only with the plan cut set correctly.
        script = (HERE / 'example.pipe').read_text() + """
front_mark = box(0.10,0.02,0.08,at=(0.152,-0.32,0.64)) | mat(color=(1,0.001,0.001))
top_mark = box(0.10,0.10,0.01,at=(-0.15,0.12,0.86)) | mat(color=(0.001,1,0.001))
ceiling = box(4,4,0.1,at=(0,0,2.7))
"""
        (cls.base / 'example.pipe').write_text(script)
        for name, size in [('ref1.png', (400, 300)), ('plan.png', (360, 240))]:
            Image.new('RGB', size, 'white').save(cls.base / name)
        review = cls.base / 'review'
        result = subprocess.run([sys.executable, HERE / 'review.py', project, '--out', review],
                                env=cls.env, cwd=cls.base, text=True, capture_output=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        cls.glb = review / 'scene.glb'
        cls.scene_id = hashlib.sha256(cls.glb.read_bytes()).hexdigest()[:24]
        shot = dict(name='Portrait', position=[0, -2, 0.46], target=[0, 0, 0.46], focal=36,
                    aspect=9/16, shiftX=0.08, shift=0.11, near=0.02, glass=False)
        cls.scout = dict(format='scout/1', sceneId=cls.scene_id, frame=None, scene='Cabinet',
                         metersPerUnit=1, units='meters', up='Z', sensorFit='AUTO', sensorMM=36,
                         far=500, secondsPerShot=2,
                         shots=[shot, dict(shot, name='Glazing', glass=True)])

    def run_cli(self, out, *args, glb=None, reject=False):
        cmd = [sys.executable, HERE / 'render_v2.py', glb or self.glb, '--out', out,
               '--size', '320', '--samples', '4', *args]
        result = subprocess.run(cmd, cwd=self.base, env=self.env, text=True, capture_output=True)
        if reject:
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((out / 'manifest.json').exists())
            self.assertFalse(list(out.glob('*.png')))
            return
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr.count('static scene ready'), 1)
        manifest = json.loads((out / 'manifest.json').read_text())
        self.assertEqual(manifest['sceneId'], self.scene_id)
        self.assertEqual(manifest['parts'], 9)  # Six cabinet parts, two marks and a ceiling.
        self.assertGreater(manifest['triangles'], 0)
        for s in manifest['shots']:
            self.assertEqual(s['file'], f"{s['index']:03}.png")
            self.assertEqual(pixels(out / s['file']).shape[:2], (s['height'], s['width']))
        return manifest['shots']

    def check_mark(self, path, channel, expected):
        image = pixels(path)
        # Isolate the mark by hue, independently of V2 exposure and ambient light.
        other = np.delete(image, channel, axis=2).max(axis=2)
        y, x = np.where(image[:, :, channel] > other + 55)
        self.assertGreater(len(x), 30)
        np.testing.assert_allclose([np.median(x) + .5, np.median(y) + .5], expected, atol=2)

    def test_embedded_views_and_plan_cut(self):
        out = self.base / 'embedded'
        shots = self.run_cli(out)
        self.assertEqual([s['name'] for s in shots],
                         ['CAM_REF_01', 'CAM_PLAN_01', 'CAM_FRONT',
                          'CAM_LEFT', 'CAM_RIGHT', 'CAM_DETAIL'])
        self.assertEqual([s['index'] for s in shots], list(range(1, 7)))
        self.assertEqual(pixels(out / '001.png').shape, (240, 320, 3))
        # HORIZONTAL sensor fit, 36mm lens. The front surface is 1.67m from the eye.
        self.check_mark(out / '001.png', 0, (160 + 320*(.152/1.67 - .05),
                                              120 + 320*(.02 - .18/1.67)))
        # Orthographic width 1.2m, plus Y goes toward the top of the image.
        h, w, _ = pixels(out / '002.png').shape
        self.assertEqual(w, 320)
        self.check_mark(out / '002.png', 1, (w/2 - w*.15/1.2, h/2 - w*.12/1.2))

    def test_camera_format_compatibility(self):
        from render_v2 import scout_views
        for fmt in ('scout/1', 'legacy-scout/1'):
            self.assertTrue(list(scout_views(dict(self.scout, format=fmt), self.scene_id)))
        for fmt in ('scout/2', 'other/1', ''):
            with self.assertRaises(ValueError):
                list(scout_views(dict(self.scout, format=fmt), self.scene_id))

    def test_scout_portrait_and_glass_preview(self):
        out = self.base / 'portrait'
        cameras = write_json(self.base / 'scout.json', self.scout)
        shots = self.run_cli(out, '--scout', cameras)
        self.assertEqual([s['name'] for s in shots], ['Portrait', 'Glazing'])
        self.assertEqual(pixels(out / '001.png').shape, (320, 180, 3))
        # Scout AUTO always shifts along the longer gate, even for portrait images.
        self.check_mark(out / '001.png', 0, (90 + 320*(.152/1.67 - .08),
                                              160 + 320*(.11 - .18/1.67)))
        # The glass checkbox only changes the preview. V2 keeps the complete scene.
        diff = np.abs(pixels(out / '001.png') - pixels(out / '002.png'))
        self.assertLess(diff.mean(), 2.0)

    def test_shot_number_and_material_override(self):
        out = self.base / 'override'
        palette = write_json(self.base / 'materials.json', {
            'materials': {'blue': {'color': '#0000ff', 'specular': 0, 'finish': 'plain'}},
            'parts': {'front_mark': 'blue'}})
        shots = self.run_cli(out, '--shot', '3', '--materials', palette)
        self.assertEqual([s['index'] for s in shots], [3])
        self.assertEqual([p.name for p in out.glob('*.png')], ['003.png'])
        self.check_mark(out / '003.png', 2, (160 + 320*.152/1.67, 80 - 320*.18/1.67))

    def test_wrong_glb_rejected_even_when_cameras_are_valid(self):
        # The same mesh and camera positions, but a different GLB byte identity.
        other = self.base / 'different.glb'
        data = self.glb.read_bytes()
        self.assertIn(b'CAM_REF_01', data)
        other.write_bytes(data.replace(b'CAM_REF_01', b'CAM_REF_09'))
        cameras = write_json(self.base / 'original.json', self.scout)
        self.run_cli(self.base / 'mismatch', '--scout', cameras, glb=other, reject=True)

    def test_invalid_input(self):
        broken = self.base / 'broken.glb'
        broken.write_bytes(self.glb.read_bytes()[:-12])
        self.run_cli(self.base / 'truncated', glb=broken, reject=True)
        self.run_cli(self.base / 'invalid-index', '--shot', '7', reject=True)
        for target in ([0, -2, .46], [0, -1.9999, .46], [0, -2, 2]):
            bad = dict(self.scout, shots=[dict(self.scout['shots'][0], target=target)])
            cameras = write_json(self.base / 'bad.json', bad)
            self.run_cli(self.base / 'bad-camera', '--scout', cameras, reject=True)

    def test_rejects_duplicate_mesh_and_reflected_camera(self):
        data = self.glb.read_bytes()
        end = 20 + struct.unpack_from('<I', data, 12)[0]
        for error in ('duplicate', 'reflection'):
            doc = json.loads(data[20:end])
            if error == 'duplicate':
                doc['nodes'][1]['mesh'] = doc['nodes'][0]['mesh']
            else:
                matrix = next(n['matrix'] for n in doc['nodes'] if 'camera' in n)
                matrix[:3] = [-x for x in matrix[:3]]
            header = json.dumps(doc).encode()
            header += b' ' * (-len(header) % 4)
            corrupted = self.base / (error + '.glb')
            size = 20 + len(header) + len(data) - end
            corrupted.write_bytes(data[:8] + struct.pack('<2I', size, len(header)) +
                                  b'JSON' + header + data[end:])
            self.run_cli(self.base / error, glb=corrupted, reject=True)

    def test_unmatched_material_and_wrong_camera_units(self):
        palette = write_json(self.base / 'typo.json', {
            'materials': {'oak': {'color': '#926246', 'finish': 'wood'}},
            'parts': {'missing_part': 'oak'}})
        self.run_cli(self.base / 'unmatched', '--materials', palette, reject=True)
        cameras = write_json(self.base / 'wrong-units.json', dict(self.scout, units='mm'))
        self.run_cli(self.base / 'units', '--scout', cameras, reject=True)

    def test_adaptive_sampling_and_stable_batch(self):
        draft, full = self.base/'adaptive', self.base/'uniform'
        args = ['--samples', '16']
        self.run_cli(draft, *args)
        self.run_cli(full, *args, '--uniform', '--shot', '3')
        a, b = (pixels(path/'003.png') for path in (draft, full))
        self.assertGreater(np.abs(a-b).mean(), 0)
        self.assertLess(np.abs(a-b).mean(), 4)
        solo = self.base/'solo'
        self.run_cli(solo, *args, '--shot', '3')
        np.testing.assert_array_equal(a, pixels(solo/'003.png'))
        self.run_cli(self.base/'dark', '--daylight','0','0','0', reject=True)

    def test_preserves_existing_folder(self):
        out = self.base / 'existing'
        out.mkdir()
        note = out / 'prior.txt'
        note.write_text('keep')
        self.run_cli(out, reject=True)
        self.assertEqual(note.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
