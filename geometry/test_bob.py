"""Run with unittest discovery. CLAY_PARITY=1 also requires Blender and Scout dependencies."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageFilter

from bob_review import BOARD, ROOT, camera, read_glb, triangles


def review(dest, *args, blender=False):
    env = os.environ.copy()
    if not blender:
        env['BLENDER'] = 'blender-must-not-run'
    cmd = [sys.executable, ROOT/'review.py', *args, '--out', dest]
    result = subprocess.run(cmd, env=env, text=True, capture_output=True)
    if result.returncode:
        raise AssertionError((result.stdout + result.stderr)[-2000:])


def image(path):
    with Image.open(path) as im:
        return np.array(im.convert('RGB'))


class CameraTests(unittest.TestCase):
    def test_invalid_cameras(self):
        spec = dict(eye=[0,0,3], target=[0,0,0], ortho=4)
        for changes in (dict(ortho=0), dict(lens=24), dict(near=-1), dict(eye=[0,0,0]),
                        dict(eye=[1,0,3]), dict(up=[0,0,1]), dict(shift=[0,float('nan')])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                camera({**spec, **changes}, plan=True)

    def test_rotated_plan(self):
        values, ortho = camera(dict(eye=[0,0,4], target=[0,0,1], ortho=4, up=[1,0,0]), True)
        self.assertTrue(ortho)
        np.testing.assert_allclose(values[3:9], [0,-1,0,1,0,0])


class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name)
        cls.out = cls.base/'result'
        cls.manifest = cls.base/'project.json'
        cls.data = json.loads((ROOT/'example-bob.json').read_text())
        cls.manifest.write_text(json.dumps(cls.data))
        # Ceiling is above the plan cut. An embedded light must not break Scout.
        script = (ROOT/'example.pipe').read_text() + """
ceiling = box(4,4,0.1,at=(0,0,2.7))
light("area", at=(1,-2,2), look=(0,0,0), power=300, size=2)
"""
        (cls.base/'example.pipe').write_text(script)
        for name,size in [('ref1.png',(400,300)), ('plan.png',(360,240))]:
            Image.new('RGB',size,(30,90,120)).save(cls.base/name)
        review(cls.out, cls.manifest)

    def test_glb_only_matches_full_review(self):
        dest = self.base / 'export' / 'cabinet.glb'
        subprocess.run([sys.executable, ROOT/'export_glb.py', self.manifest, '--out', dest],
                       check=True, capture_output=True)
        self.assertEqual(list(dest.parent.iterdir()), [dest])
        self.assertEqual(dest.read_bytes(), (self.out/'scene.glb').read_bytes())

    def test_reference_and_plan_overlays(self):
        for key, original in [('ref_01','ref1'),('plan_01','plan')]:
            src = image(self.base/(original+'.png'))
            clay = image(self.out/(key+'.png'))
            panel = image(self.out/('comparison_'+key+'.png'))
            a,b,c = np.split(panel,3,axis=1)
            np.testing.assert_array_equal(a,src)
            np.testing.assert_array_equal(b,clay)
            np.testing.assert_allclose(c,(src.astype(float)+clay)/2,atol=1)

    def test_shift_and_orthographic_cut(self):
        # 400px / (2m - 0.283m), offset by 20px horizontally and 8px vertically.
        front = image(self.out/'ref_01.png')[:,:,0]
        xs = np.where(front[158] < 230)[0]
        np.testing.assert_allclose(xs[[0,-1]], [87,272], atol=2)
        ys = np.where(front[:,180] < 230)[0]
        np.testing.assert_allclose(ys[[0,-1]], [66,241], atol=3)
        # 840 mm countertop at 300px/m. The 4m ceiling would fill this entire row.
        plan = image(self.out/'plan_01.png')[:,:,0]
        xs = np.where(plan[120] < 230)[0]
        np.testing.assert_allclose(xs[[0,-1]], [54,305], atol=2)

    def test_glass_visible_only_in_reference(self):
        front = image(self.out/'front.png')[:,:,0]
        ref = image(self.out/'ref_01.png')[:,:,0]
        # Shelf occupies the cabinet centre. A pane hides it in the reference.
        self.assertTrue(np.all(front[501,960:1040] < 230))
        self.assertGreater(front[565,1002], 240)
        self.assertLess(ref[170,180], 230)
        doc,_ = read_glb(self.out/'scene.glb')
        glass, = [n for n in doc['nodes'] if n['name']=='Glazing']
        self.assertEqual([doc['nodes'][i]['name'] for i in glass['children']], ['pane'])
        self.assertNotIn('KHR_lights_punctual', str(doc))
        self.assertEqual(len(doc['cameras']),6)
        self.assertEqual(doc['cameras'][1]['type'],'orthographic')

    def test_wrong_glass_state_changes_reference(self):
        # Negative control: hide the pane in a copy of the actual reference shot.
        from bob_review import render
        temp = self.base/'negative'
        temp.mkdir()
        subprocess.run(['g++','-O3','-std=c++17','-fopenmp', ROOT/'clay.cpp',
                        '-l:libembree4.so.4','-o',temp/'clay'],check=True)
        meshes = dict(triangles(*read_glb(self.out/'scene.glb')))
        del meshes['pane']
        spec = self.data['cameras']['CAM_REF_01']
        render(temp,list(meshes.values()),[('CAM_REF_01','open',400,300,camera(spec))])
        self.assertGreater(image(temp/'open.png')[170,180,0],240)
        self.assertLess(image(self.out/'ref_01.png')[170,180,0],230)

    @unittest.skipUnless(os.getenv('CLAY_PARITY')=='1','optional editable export')
    def test_blend_reopens_with_calibrated_cameras(self):
        dest = self.base/'editable'
        review(dest,self.manifest,'--save-blend',blender=True)
        project = self.data.copy()
        for k in ['pipe','glass_parts','cameras']:
            del project[k]
        project.update(blend='editable/scene.blend',glass_materials=['Scout glass'])
        manifest = self.base/'reopen.json'
        manifest.write_text(json.dumps(project))
        check = self.base/'reopened'
        review(check,manifest,blender=True)
        for key in ['plan_01','ref_01','front']:
            a,b = (edges(d/(key+'.png')) for d in [check,dest])
            print('Reopened',key,round(coverage(a,b),4),round(coverage(b,a),4))
            self.assertGreater(coverage(a,b),.8)
            self.assertGreater(coverage(b,a),.8)

    def test_degenerate_geometry_reports_source_line(self):
        (self.base/'broken.pipe').write_text('bad = box(1,1,1) | scale(0,1,1)')
        manifest = self.base/'broken.json'
        manifest.write_text(json.dumps({**self.data,'pipe':'broken.pipe'}))
        with self.assertRaisesRegex(AssertionError,'line 1: scale'):
            review(self.base/'broken',manifest)
        self.assertFalse(any((self.base/'broken').iterdir()))

    def test_protect_previous_revision(self):
        with self.assertRaisesRegex(AssertionError,'preserve'):
            review(self.out, self.manifest)

    def test_bad_pane_and_missing_camera(self):
        for i,override in enumerate([dict(glass_parts=['typo']), dict(cameras={})]):
            manifest = self.base/'bad.json'
            manifest.write_text(json.dumps({**self.data, **override}))
            dest = self.base/f'bad{i}'
            with self.assertRaisesRegex(AssertionError,'panes|CAM_REF_01'):
                review(dest,manifest)
            self.assertFalse(any(dest.iterdir()))


def edges(path):
    with Image.open(path) as im:
        grey = im.convert('L').filter(ImageFilter.GaussianBlur(.85))
        dy,dx = np.gradient(np.array(grey,dtype=float))
        return np.hypot(dx,dy)>10


def coverage(a,b):
    # Fraction of strong edges in A within three pixels (Chebyshev) of an edge in B.
    nearby = Image.fromarray(b.astype('uint8')).filter(ImageFilter.MaxFilter(7))
    return np.asarray(nearby)[a].mean() if a.any() else 0.


def original_bounds(cache):
    # V1 stores rest meshes followed by 360 camera/group poses. Final visible poses are identity.
    with cache.open('rb') as f:
        nm,ng,nparts = struct.unpack('<3i', f.read(12))
        f.seek(20*nm,1)
        items = []
        for _ in range(nparts):
            group,_,nv,nt = struct.unpack('<4i',f.read(16))
            xyz = np.fromfile(f,'<f4',3*nv).reshape(-1,3)
            items.append((group,np.array([xyz.min(0),xyz.max(0)])))
            f.seek(48*nt,1)
        f.seek(359*(ng+1)*28+28,1)
        poses = np.fromfile(f,'<f4',ng*7).reshape(ng,7)
        visible = {}
        for i,(group,bounds) in enumerate(items):
            if poses[group,4] > 0:
                np.testing.assert_allclose(poses[group], [0,0,0,0,1,1,1], atol=1e-6)
                visible[i] = bounds
        return visible


def compare_boxes(actual, expected):
    np.testing.assert_allclose(actual,expected,rtol=0,atol=1e-5)


class KitchenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name)
        cls.out = cls.base/'bob'
        review(cls.out, '--demo')

    def test_v2_finishes(self):
        from render_v2 import overrides
        parts = set(json.loads((self.out/'solids.json').read_text()))
        styles = overrides(ROOT/'demo'/'finishes.json', parts)
        self.assertEqual(styles.keys(), parts)
        self.assertEqual(len(set(styles.values())), 46)

    def test_board(self):
        for key,w,h in BOARD+[('board',2116,1776)]:
            pixels = image(self.out/(key+'.png'))
            self.assertEqual(pixels.shape,(h,w,3))
            self.assertGreater(pixels.std(),10)

    def test_solids_and_glb(self):
        parts = json.loads((self.out/'solids.json').read_text())
        self.assertEqual(len(parts),2097)
        self.assertTrue(all(v['watertight'] and v['volume']>0 for v in parts.values()))
        meshes = dict(triangles(*read_glb(self.out/'scene.glb')))
        self.assertEqual(meshes.keys(),parts.keys())
        for name,vs in meshes.items():
            p = parts[name]
            compare_boxes([vs.min((0,1)),vs.max((0,1))],[p['bbox_min'],p['bbox_max']])

    @unittest.skipUnless(os.getenv('CLAY_PARITY')=='1','optional Blender baseline')
    def test_blender_parity(self):
        legacy = self.base/'legacy'
        review(legacy,'--demo','--legacy',blender=True)
        for key,_,_ in BOARD:
            a,b = (edges(d/(key+'.png')) for d in [legacy,self.out])
            print(key,round(coverage(a,b),4),round(coverage(b,a),4))
            self.assertGreater(coverage(a,b),.90)
            self.assertGreater(coverage(b,a),.85)
            self.assertLess(coverage(a,np.roll(b,12,axis=1)),.90)
        subprocess.run([os.environ.get('BLENDER','blender'),'-b','--python-exit-code','1',
                        '-P',ROOT/'fixtures/kitchen_reference.py'],cwd=self.base,check=True)
        original = original_bounds(self.base/'k.bin')
        meshes = dict(triangles(*read_glb(self.out/'scene.glb')))
        self.assertEqual({int(n.split('_')[-1]) for n in meshes},set(original))
        boxes = [line.split()[0] for line in (self.out/'scene.pipe').read_text().splitlines()
                 if ' = box(' in line]
        self.assertEqual(len(boxes),672)
        for name in boxes:
            xyz = meshes[name]
            bounds = original[int(name.split('_')[-1])]
            compare_boxes([xyz.min((0,1)),xyz.max((0,1))],bounds)
        changed = bounds.copy()
        changed[1,0] += .001
        with self.assertRaises(AssertionError):
            compare_boxes(changed,bounds)

    @unittest.skipUnless(os.getenv('CLAY_PARITY')=='1','optional Scout loader')
    def test_scout(self):
        subprocess.run(['node',ROOT/'test_scout.mjs',self.out/'scene.glb'],check=True)


if __name__ == '__main__':
    unittest.main()
