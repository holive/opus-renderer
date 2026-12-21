"""Offline controls with known geometry. Run with unittest discover -s geometry."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

from calibrate import fit, project
from fidelity import evaluate, inventory, prop_counts, recess_mm, run, separation
from bob_review import ROOT, read_glb, triangles


CAM = 'CAM_REF_01'
VIEW = dict(eye=[0, -2, .5], target=[0, 0, .5], lens=36)
SIZE = (800, 600)


class PoseTests(unittest.TestCase):
    def test_principal_point_and_shift(self):
        uv, depth = project(dict(VIEW, shift=[.05, -.02]), [0, 0, .5], SIZE)
        np.testing.assert_allclose(uv, [360, 284])
        self.assertEqual(depth, 2)

    def test_rotated_plan(self):
        shot = dict(eye=[0, 0, 3], target=[0, 0, 0], ortho=4, up=[1, 0, 0])
        uv, _ = project(shot, [[.5, 0, 0], [0, .5, 0]], SIZE)
        np.testing.assert_allclose(uv, [[400, 200], [300, 300]])

    @unittest.skipUnless(importlib.util.find_spec('scipy'), 'optional camera fitting')
    def test_fit_then_predict_unseen_points(self):
        xyz = np.array([[x, y, z] for x in (-.65, .65) for y in (0, .55) for z in (0, 1)])
        # Exact pinhole projection from VIEW, independent of calibrate.project.
        observed = [[x, y, z, 400+800*x/(y+2), 300-800*(z-.5)/(y+2)] for x, y, z in xyz]
        start = dict(VIEW, eye=[.1, -2.25, .6], lens=41)
        for level in (False, True):
            fitted, errors = fit(start, observed, SIZE, level)
            self.assertLess(max(errors), .001)
            uv, _ = project(fitted, [[.25, .5, .25], [-.5, 0, .75]], SIZE)
            np.testing.assert_allclose(uv, [[480, 380], [200, 200]], atol=.001)
        with self.assertRaises(ValueError):
            fit(start, [observed[0]]*6, SIZE)

    def test_invalid_inventory(self):
        data = dict(id='../item', counts={'*': 1}, crops={CAM: [0, 0, 400, 300]},
                    features=['test'], checks=[], unknown=['hidden'])
        with self.assertRaises(ValueError):
            inventory({'items': [data]}, {CAM: SIZE})
        data['id'] = 'test'
        with self.assertRaises(ValueError):
            inventory({'items': [data, data]}, {CAM: SIZE})


def front(y=0.):
    return np.array([[[-.5, y, 0], [.5, y, 0], [.5, y, 1]],
                     [[-.5, y, 0], [.5, y, 1], [-.5, y, 1]]])


class LocalChecks(unittest.TestCase):
    def setUp(self):
        self.item = dict(id='cabinet', features=['three fronts'], counts={'drawer_*': 3}, primary=['drawer_*'],
                         checks=[dict(camera=CAM, part='drawer_1', at=[.5, 0, .5],
                                      uv=[400, 300], px=2)])
        self.parts = {'drawer_'+str(n): front() for n in range(1, 4)}

    def score(self):
        return evaluate(self.item, self.parts, {CAM: VIEW}, {CAM: SIZE})['status']

    def individual(self, fitted=None):
        return evaluate(self.item, self.parts, {CAM: VIEW}, {CAM: SIZE}, fitted, per_part=True)

    def test_one_point_cannot_cover_three_fronts(self):
        for name in ('drawer_2', 'drawer_3'):
            self.parts[name] += [5, 0, 0]
        self.assertEqual(self.score(), 'measured')  # original group mode
        result = self.individual()
        self.assertEqual(result['status'], 'unverified')
        self.assertEqual(result['unmeasured_primary'], ['drawer_*'])
        self.assertEqual(result['unmeasured_parts'], ['drawer_2', 'drawer_3'])
        self.assertEqual(result['parts']['drawer_1']['status'], 'measured')
        self.item['checks'].append(dict(self.item['checks'][0], part='drawer_2'))
        result = self.individual()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['parts']['drawer_2']['status'], 'failed')
        self.assertEqual(result['parts']['drawer_3']['status'], 'unverified')

    def test_each_primary_point_and_calibration_reuse(self):
        for n, x in [(2, -.25), (3, .25)]:
            part = f'drawer_{n}'
            self.parts[part] += [x, 0, 0]
            self.item['checks'].append(dict(self.item['checks'][0], part=part,
                                            uv=[400+400*x, 300]))
        self.assertEqual(self.individual()['status'], 'measured')
        result = self.individual({CAM: [[500.5, 299.5]]})
        self.assertEqual(result['status'], 'unverified')
        self.assertEqual(result['unmeasured_parts'], ['drawer_3'])
        self.assertEqual(result['parts']['drawer_3']['calibration_checks'], 1)
        self.assertEqual(result['parts']['drawer_3']['independent_checks'], 0)
        for invalid in ({'typo': [[400, 300]]}, {CAM: [[400]]}, {CAM: [[float('nan'), 300]]}):
            with self.assertRaises(ValueError):
                self.individual(invalid)

    def test_missing_count_and_missing_named_part(self):
        del self.parts['drawer_3']
        result = self.individual()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['counts']['drawer_*']['missing_count'], 1)
        self.assertNotIn('drawer_3', result['parts'])  # wildcard cannot identify a missing name
        self.item['counts']['drawer_3'] = 1
        self.assertFalse(self.individual()['parts']['drawer_3']['present'])

    def test_section_and_declarations_do_not_prove_position(self):
        self.item['sections'] = [dict(part='drawer_2', face='y-', sample=[.4, .9], mm=[0, 1])]
        axis = dict(source='measured', basis='Dimension on plan', uncertainty_mm=2)
        self.item['provenance'] = dict(drawer_2=dict(x=axis))
        result = self.individual()
        part = result['parts']['drawer_2']
        self.assertEqual(part['status'], 'unverified')
        self.assertEqual(part['section_checks'], 1)
        self.assertEqual(part['provenance'], dict(x=axis))
        self.assertEqual(result['parts']['drawer_1']['provenance'], {})
        self.item['sections'][0]['mm'] = [1, 2]
        self.assertEqual(self.individual()['parts']['drawer_2']['status'], 'failed')
        for invalid in (dict(source='certain'), dict(uncertainty_mm=-1), dict(basis=' ')):
            self.item['provenance']['drawer_2']['x'] = dict(axis, **invalid)
            with self.assertRaises(ValueError):
                self.individual()

    def test_per_part_requires_a_review(self):
        with self.assertRaisesRegex(ValueError, 'requires a review'):
            run(Path('project.json'), crops=Path('crops'), per_part=True)

    def test_missing_front_fails_despite_matching_outline(self):
        self.assertEqual(self.score(), 'measured')
        del self.parts['drawer_3']
        self.assertEqual(self.score(), 'failed')

    def test_decor_cannot_validate_a_cabinet(self):
        self.parts['art'] = front()
        self.item['counts']['art'] = 1
        self.item['checks'][0]['part'] = 'art'
        self.assertEqual(self.score(), 'unverified')
        del self.item['primary']
        self.assertEqual(self.score(), 'unverified')

    def test_anchor_is_not_independent(self):
        result = evaluate(self.item, self.parts, {CAM: VIEW}, {CAM: SIZE}, {CAM: [[400, 300]]})
        self.assertEqual(result['status'], 'unverified')
        self.assertEqual(result['unmeasured_primary'], ['drawer_*'])

    def test_props_do_not_change_furniture_result(self):
        self.parts.update({f'plant_leaf_{i}': front() for i in range(50)})
        counts = prop_counts({'plant_*': 3, 'rug': 1}, self.parts)
        self.assertEqual(counts['plant_*']['count'], 50)
        self.assertTrue(counts['plant_*']['over_limit'])
        self.assertFalse(counts['rug']['over_limit'])
        self.assertEqual(self.score(), 'measured')

    def test_no_check_is_unverified(self):
        self.item['checks'] = []
        self.assertEqual(self.score(), 'unverified')

    def test_shift_and_clipping_fail(self):
        self.parts['drawer_1'] += [0, 0, .1]
        self.assertEqual(self.score(), 'failed')
        self.parts['drawer_1'] = front(-3)
        self.assertEqual(self.score(), 'failed')

    def test_signed_faces(self):
        planes = np.concatenate((front(), front(.02)))
        for face in ('y+', 'y-'):
            self.assertAlmostEqual(recess_mm(planes, face, [.4, .9]), 0)
        self.assertIsNone(recess_mm(planes, 'x-', [.4, .9]))

    def test_door_inside_solid_wall(self):
        pair = dict(parts=['door', 'wall'], min_mm=1)
        meshes = dict(door=np.concatenate([front(.025), front(.075)]),
                      wall=np.concatenate([front(), front(.1)]))
        self.assertFalse(separation(pair, meshes)['passed'])
        meshes['wall'] += [1.002, 0, 0]
        gap = separation(pair, meshes)
        self.assertTrue(gap['passed'])
        self.assertAlmostEqual(gap['gap_mm'], 2.)
        del meshes['door']
        self.assertFalse(separation(pair, meshes)['passed'])

    def test_separate_handle_does_not_create_recess(self):
        self.item['sections'] = [dict(part='drawer_1', face='y-', sample=[.4, .9], mm=[1, 20])]
        self.parts['handle'] = front(-.01)
        self.assertEqual(self.score(), 'failed')


@unittest.skipUnless(shutil.which(os.getenv('BOB', 'bob')), 'Bob binary required')
class BobControls(unittest.TestCase):
    def test_cut_versus_flat_same_bounds(self):
        code = (ROOT/'furniture.md').read_text().split('```text\n')[1].split('```')[0]
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)/'test.glb'
            subprocess.run([os.getenv('BOB', 'bob'), 'eval', '--scene', '--out', dest, '-'],
                           input=code+'\nplain = _blank | move(0,0,0)\n', text=True,
                           stdout=subprocess.PIPE, check=True)
            parts = dict(triangles(*read_glb(dest)))
        a, b = parts['unit_drawer_1'], parts['plain']
        for bound in (np.min, np.max):
            np.testing.assert_allclose(bound(a, axis=(0, 1)), bound(b, axis=(0, 1)))
        self.assertAlmostEqual(recess_mm(a, 'y-', [.3, .95]), 12, places=4)
        self.assertAlmostEqual(recess_mm(a, 'y-', [.9, .95]), 0, places=4)
        self.assertAlmostEqual(recess_mm(b, 'y-', [.3, .95]), 0, places=4)

    def test_actual_review_and_native_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'project.json'
            data = json.loads((ROOT/'example-bob.json').read_text())
            data['calibration_pixels'] = {CAM: [[901, 740]]}
            source.write_text(json.dumps(data))
            shutil.copy(ROOT/'example.pipe', root/'example.pipe')
            Image.new('RGB', (2000, 1400), 'red').save(root/'ref1.png')
            Image.new('RGB', (360, 240)).save(root/'plan.png')
            item = dict(id='cabinet', counts={'*_panel': 2, 'shelf': 1}, primary=['shelf'], features=['paired sides'],
                        crops={CAM: [800, 600, 1000, 800]},
                        checks=[dict(camera=CAM, part='shelf', at=[.5, .5, .5], uv=[900, 740], px=1)])
            (root/'furniture.json').write_text(json.dumps(dict(items=[item])))
            run(source, crops=root/'crops')
            out = root/'review'
            subprocess.run([sys.executable, ROOT/'review.py', source, '--out', out], check=True)
            self.assertEqual(run(source, out), 0)
            with Image.open(out/'fidelity/cabinet-ref_01.png') as crop:
                self.assertEqual(crop.size, (540, 180))
            with self.assertRaises(ValueError):
                run(source, out)
            shutil.rmtree(out/'fidelity')
            command = [sys.executable, ROOT/'fidelity.py', source, out, '--per-part']
            subprocess.run(command, check=True)
            shutil.rmtree(out/'fidelity')
            item['primary'].append('*_panel')
            (root/'furniture.json').write_text(json.dumps(dict(items=[item])))
            self.assertEqual(subprocess.run(command).returncode, 1)
            report = json.loads((out/'fidelity/report.json').read_text())
            self.assertTrue(report['per_part'])
            self.assertFalse(report['all_listed_checks_passed'])
            self.assertEqual(len(report['items'][0]['unmeasured_parts']), 2)
            shutil.rmtree(out/'fidelity')
            source.write_text(json.dumps(dict(data, calibration_pixels={})))
            stale = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(stale.returncode, 2)
            self.assertIn('Stale', stale.stderr)
            self.assertFalse((out/'fidelity').exists())
            source.write_text(json.dumps(data))
            manifest = out/'evidence.json'
            recorded = json.loads(manifest.read_text())
            self.assertEqual(recorded.pop('calibration_pixels'), data['calibration_pixels'])
            manifest.write_text(json.dumps(recorded))
            with self.assertRaisesRegex(ValueError, 'Stale'):
                run(source, out, per_part=True)
            item['primary'] = ['shelf']
            (root/'furniture.json').write_text(json.dumps(dict(items=[item])))
            self.assertEqual(run(source, out), 0)  # legacy group comparison remains usable
            shutil.rmtree(out/'fidelity')
            ref = root/'ref1.png'
            saved = ref.read_bytes()
            Image.new('RGB', (1800, 1400), 'blue').save(ref)
            with self.assertRaisesRegex(ValueError, 'Stale'):
                run(source, out)
            ref.write_bytes(saved)
            data['cameras'][CAM]['lens'] += 2
            source.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'Stale'):
                run(source, out)
