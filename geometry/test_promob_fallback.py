"""Offline regression checks for optional visual review."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from bob_review import scout_scene
from promob_fallback import check_plane
from promob_import import inspect_set
from test_promob_camera import DIMS, SIZE, VIEW, fixture


def plane():
    pts = [(10, 10), (170, 10), (10, 130), (170, 130), (45, 32), (132, 86)]
    pairs = [[[x, y], [x+7, y+4]] for x, y in pts]
    return dict(label='drawer', source='CAM_REF_01', target='CAM_REF_02',
                anchors=pairs[:4], checks=pairs[4:])


class FallbackTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.img = self.folder/'screen.png'
        Image.new('RGB', SIZE).save(self.img)
        self.scene = self.folder/'scene.glb'
        scout_scene(dict(asset=dict(version='2.0', generator='bob'), nodes=[]), b'', [], [], self.scene)
        self.mark = dict(viewport=VIEW, corners=fixture().tolist(), dimensions_mm=DIMS)

    def review(self, request):
        return dict(batch=request['batch'], cameras={'CAM_REF_01': self.mark})

    def test_auto_success_skips_agent(self):
        agent = Mock(side_effect=AssertionError)
        with patch('promob_import.viewport', return_value=VIEW), \
                patch('promob_import.corners', return_value=fixture().tolist()):
            report = inspect_set([self.img], self.folder, known_mm=DIMS, reviewer=agent)
        self.assertTrue(report['all_cameras_accepted'])
        self.assertNotIn('visual_review', report)
        agent.assert_not_called()

    def test_failed_detection_recovers_and_exports(self):
        report = inspect_set([self.img], self.folder, reviewer=self.review, scene=self.scene)
        view = report['views'][0]
        self.assertFalse(view['fallback']['automatic']['accepted'])
        self.assertTrue(view['accepted'])
        with Image.open(self.folder/view['crop']) as im:
            self.assertEqual(im.size, (920, 740))
        self.assertTrue((self.folder/'scout.json').is_file())
        self.assertFalse(report['shared_pose_verified'])

    def test_existing_crop_and_dimensions(self):
        self.mark = dict(corners=fixture().tolist())
        with patch('promob_import.viewport', return_value=VIEW), \
                patch('promob_import.corners', side_effect=ValueError('clipped')):
            report = inspect_set([self.img], self.folder, reviewer=self.review, known_mm=DIMS)
        self.assertTrue(report['all_cameras_accepted'])
        self.assertTrue((self.folder/report['views'][0]['crop']).exists())

    def test_rejected_marks_cannot_force_export(self):
        self.mark['corners'][4][0] += 30
        self.mark['accepted'] = True
        report = inspect_set([self.img], self.folder, reviewer=self.review, scene=self.scene)
        self.assertFalse(report['all_cameras_accepted'])
        self.assertFalse((self.folder/'scout.json').exists())
        self.assertEqual(report['views'][0]['fallback']['status'], 'review')

    def test_unavailable_or_stale(self):
        first = inspect_set([self.img], self.folder)
        self.assertEqual(first['visual_review']['status'], 'pending')
        old = json.loads((self.folder/'agent_request.json').read_text())
        Image.new('RGB', SIZE, 'blue').save(self.img)
        for agent in (lambda _: self.review(old), Mock(side_effect=OSError('offline'))):
            report = inspect_set([self.img], self.folder, reviewer=agent)
            self.assertFalse(report['all_cameras_accepted'])
            self.assertEqual(report['visual_review']['status'], 'review')

    def test_cannot_change_confirmed_dimensions(self):
        report = inspect_set([self.img], self.folder, reviewer=self.review, known_mm=[900, 740, 600])
        self.assertFalse(report['all_cameras_accepted'])

    def test_mixed_batch_does_not_override_valid_camera(self):
        def review(req):
            self.assertEqual(req['cameras'], ['CAM_REF_02'])
            return dict(batch=req['batch'], cameras={'CAM_REF_01': {}, 'CAM_REF_02': self.mark})
        with patch('promob_import.viewport', side_effect=[VIEW, ValueError('missing')]), \
                patch('promob_import.corners', return_value=fixture().tolist()):
            report = inspect_set([self.img, self.img], self.folder, known_mm=DIMS, reviewer=review)
        self.assertTrue(report['all_cameras_accepted'])
        self.assertNotIn('fallback', report['views'][0])
        self.assertEqual(len(report['pairs']), 1)

    def test_plane_check_is_separate_from_pose(self):
        bad = plane()
        bad['checks'][1][1][0] += 14
        def review(req):
            return dict(batch=req['batch'], cameras={'CAM_REF_01': self.mark},
                        planes=[plane(), bad, {}])
        report = inspect_set([self.img, self.img], self.folder, renders=True, reviewer=review)
        ok, wrong, invalid = report['visual_review']['planes']
        self.assertTrue(ok['accepted'])
        self.assertLess(ok['max_px'], 1.e-6)
        self.assertIn('homography', ok)
        self.assertFalse(wrong['accepted'])
        self.assertAlmostEqual(wrong['max_px'], 14.)
        self.assertNotIn('homography', wrong)
        self.assertFalse(invalid['accepted'])
        self.assertFalse(report['all_cameras_accepted'])
        self.assertFalse(report['shared_pose_verified'])

    def test_independent_checks_required(self):
        sizes = dict(CAM_REF_01=SIZE, CAM_REF_02=SIZE)
        a = plane()
        for checks in ([], a['checks'][:1], a['anchors'][:2], a['checks'][:1]*2):
            with self.assertRaises(ValueError):
                check_plane(dict(a, checks=checks), sizes)
        a['anchors'][2][0] = [80, 10]
        with self.assertRaises(ValueError):
            check_plane(a, sizes)


if __name__ == '__main__':
    unittest.main()
