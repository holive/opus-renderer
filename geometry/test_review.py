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
        self.manifest = Path(tmp.name) / 'projeto.json'
        self.data = json.loads(Path(__file__).with_name('exemplo.json').read_text(encoding='utf-8'))
        self.refs = self.data['referencias']
        for ref in self.refs:
            (self.manifest.parent / ref['arquivo']).touch()
        self.messages = io.StringIO()

    def check(self):
        self.manifest.write_text(json.dumps(self.data), encoding='utf-8')
        with contextlib.redirect_stderr(self.messages):
            return intake(self.manifest)

    def test_two_views_and_plan(self):
        result = self.check()
        self.assertEqual([v['key'] for v in result['views']], ['ref_01', 'ref_02'])
        self.assertEqual(result['plans'][0]['camera'], 'CAM_PLANTA_01')
        self.assertEqual(self.messages.getvalue(), '')

    def test_one_view_with_extras_is_nonblocking(self):
        self.refs[1]['tipo'] = 'detalhe'
        self.assertEqual(len(self.check()['views']), 1)
        self.assertIn('Vou seguir', self.messages.getvalue())

    def test_one_view_alone(self):
        del self.refs[1:]
        self.assertEqual(self.check()['plans'], [])
        self.assertIn('Vou seguir', self.messages.getvalue())

    def test_duplicate_camera(self):
        self.refs[1]['camera'] = self.refs[0]['camera']
        with self.assertRaises(ValueError):
            self.check()

    def test_duplicate_file(self):
        self.refs[1]['arquivo'] = self.refs[0]['arquivo']
        with self.assertRaises(ValueError):
            self.check()

    def test_plan_is_not_a_view(self):
        del self.refs[:2]
        with self.assertRaisesRegex(ValueError, 'vista geral'):
            self.check()


if __name__ == '__main__':
    unittest.main()
