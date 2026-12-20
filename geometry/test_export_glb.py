"""GLB-only tests need Bob, NumPy and Pillow, without the clay toolchain."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from bob_review import ROOT, read_glb
from export_glb import export


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.project = self.base / 'project.json'
        self.out = self.base / 'new' / 'room.glb'
        self.data = json.loads((ROOT / 'example-bob.json').read_text())
        self.data['cameras'] = {ref['camera']: self.data['cameras'][ref['camera']]
                                for ref in self.data['references']}
        self.data['references'][0]['file'] = 'photo.jpg'
        self.project.write_text(json.dumps(self.data))
        shutil.copyfile(ROOT / 'example.pipe', self.base / 'example.pipe')
        exif = Image.Exif()
        exif[274] = 6
        Image.new('RGB', (1920, 1080)).save(self.base / 'photo.jpg', exif=exif)
        Image.new('RGB', (360, 240)).save(self.base / 'plan.png')

    def test_only_bob_runs_without_board_cameras(self):
        bob = shutil.which(os.getenv('BOB', 'bob'))
        self.assertIsNotNone(bob, 'Set BOB to the Bob executable')
        bob = str(Path(bob).resolve())
        with patch.dict(os.environ, PATH='', BOB=bob), \
                patch('subprocess.run', wraps=subprocess.run) as run:
            export(self.project, self.out)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][:2], [bob, 'eval'])
        self.assertEqual(list(self.out.parent.iterdir()), [self.out])
        doc, _ = read_glb(self.out)
        self.assertEqual([c['name'] for c in doc['cameras']], ['CAM_REF_01', 'CAM_PLAN_01'])
        self.assertEqual([(c['extras']['width'], c['extras']['height']) for c in doc['cameras']],
                         [(1013, 1800), (360, 240)])
        self.assertIn('Glazing', [node['name'] for node in doc['nodes']])

    def test_missing_reference_camera_and_invalid_glass(self):
        for changes, error in [({'cameras': {}}, 'CAM_REF_01'), ({'glass_parts': ['typo']}, 'panes')]:
            self.project.write_text(json.dumps({**self.data, **changes}))
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                export(self.project, self.out)
            self.assertEqual(list(self.out.parent.glob('*')), [])

    def test_preserve_existing_file_and_dangling_link(self):
        self.out.parent.mkdir()
        self.out.write_bytes(b'previous')
        with self.assertRaises(FileExistsError):
            export(self.project, self.out)
        self.assertEqual(self.out.read_bytes(), b'previous')
        link = self.out.with_name('link.glb')
        link.symlink_to('missing.glb')
        with self.assertRaises(FileExistsError):
            export(self.project, link)
        self.assertTrue(link.is_symlink())
        self.assertFalse(link.exists())

    def test_concurrent_writer_wins(self):
        def build(job, work, views):
            (work / 'scene.glb').write_bytes(b'new')
            self.out.write_bytes(b'other')

        with patch('export_glb.build_scene', side_effect=build), self.assertRaises(FileExistsError):
            export(self.project, self.out)
        self.assertEqual(self.out.read_bytes(), b'other')
        self.assertEqual(list(self.out.parent.iterdir()), [self.out])
