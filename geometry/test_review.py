"""Offline inventory tests. Run python3 geometry/test_review.py."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from review import intake


class Inventory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.manifest = Path(tmp.name) / 'project.json'
        self.data = json.loads(Path(__file__).with_name('example.json').read_text(encoding='utf-8'))
        self.refs = self.data['references']
        for ref in self.refs:
            (self.manifest.parent / ref['file']).touch()
        self.messages = io.StringIO()

    def check(self):
        self.manifest.write_text(json.dumps(self.data), encoding='utf-8')
        with contextlib.redirect_stderr(self.messages):
            return intake(self.manifest)

    def test_two_views_and_plan(self):
        result = self.check()
        self.assertEqual([v['key'] for v in result['views']], ['ref_01', 'ref_02'])
        self.assertEqual(result['plans'][0]['camera'], 'CAM_PLAN_01')
        self.assertEqual(self.messages.getvalue(), '')

    def test_one_view_with_extras_is_nonblocking(self):
        self.refs[1]['type'] = 'detail'
        self.assertEqual(len(self.check()['views']), 1)
        self.assertIn('Continuing', self.messages.getvalue())

    def test_one_view_alone(self):
        del self.refs[1:]
        self.assertEqual(self.check()['plans'], [])
        self.assertIn('Continuing', self.messages.getvalue())

    def test_original_manifest_preserves_paths_and_part_names(self):
        self.data = dict(ambiente='Room', detalhe='Door', pipe='original.pipe', vidros=['pane'],
                         referencias=[dict(tipo='vista', arquivo='ref1.png', camera='CAM_REF_01'),
                                      dict(tipo='planta', arquivo='plan.png', camera='CAM_PLANTA_01')],
                         cameras={'CAM_FRENTE': {}, 'CAM_PLANTA_01': {}})
        job = self.check()
        self.assertEqual(job['glass_materials'], ['pane'])
        self.assertEqual(set(job['cameras']), {'CAM_FRONT', 'CAM_PLAN_01'})
        self.assertEqual(job['plans'][0]['camera'], 'CAM_PLAN_01')
        self.assertEqual(Path(job['pipe']).name, 'original.pipe')

    def test_duplicate_camera(self):
        self.refs[1]['camera'] = self.refs[0]['camera']
        with self.assertRaises(ValueError):
            self.check()

    def test_duplicate_file(self):
        self.refs[1]['file'] = self.refs[0]['file']
        with self.assertRaises(ValueError):
            self.check()

    def test_plan_is_not_a_view(self):
        del self.refs[:2]
        with self.assertRaisesRegex(ValueError, 'overall view'):
            self.check()


if __name__ == '__main__':
    unittest.main()
