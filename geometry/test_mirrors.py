"""Native V2 tests for mirror geometry, coverage and material selection."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from bob_review import camera, scout_scene
from render_v2 import overrides, render


def fixture(folder, backing='marker', glass=False):
    doc = dict(asset=dict(generator='bob', version='2.0'), nodes=[], meshes=[],
               bufferViews=[], accessors=[], materials=[])
    data = bytearray()

    def buffer(blob):
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=len(blob)))
        data.extend(blob)
        data.extend(bytes(-len(data) % 4))
        return len(doc['bufferViews']) - 1

    def array(values, kind):
        code = 5125 if kind == 'SCALAR' else 5126
        raw = np.array(values, '<u4' if code == 5125 else '<f4')
        doc['accessors'].append(dict(bufferView=buffer(raw.tobytes()), type=kind,
                                     componentType=code, count=len(raw)))
        return len(doc['accessors']) - 1

    def plane(name, y, x=0, radius=2, mapped=False):
        pos = [(x+dx*radius, 1+dz*radius, -y) for dx,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        # Deliberately tilted vertex normals must not warp a planar mirror.
        attrs = dict(POSITION=array(pos, 'VEC3'), NORMAL=array([[.6,0,.8]]*4, 'VEC3'))
        pbr = dict(baseColorFactor=[1]*4, roughnessFactor=1, metallicFactor=0)
        if mapped:
            image = BytesIO()
            Image.new('RGB', (2,2), 'red').save(image, 'PNG')
            doc['images'] = [dict(bufferView=buffer(image.getvalue()), mimeType='image/png')]
            doc['textures'] = [dict(source=0)]
            pbr['baseColorTexture'] = dict(index=0)
            attrs['TEXCOORD_0'] = array([(0,1),(1,1),(1,0),(0,0)], 'VEC2')
        i = len(doc['meshes'])
        doc['materials'].append(dict(pbrMetallicRoughness=pbr))
        doc['nodes'].append(dict(name=name, mesh=i))
        prim = dict(attributes=attrs, indices=array([0,1,2,0,2,3], 'SCALAR'), material=i)
        doc['meshes'].append(dict(primitives=[prim]))

    plane('mirror', 2)
    styles = {'mirror': 'silver'}
    if backing == 'marker':
        plane('marker', -2, .75, .25, mapped=True)
    elif backing == 'mirror':
        plane('second', -2, radius=10)
        styles['second'] = 'silver'
    if glass:
        plane('pane', 1)
        styles['pane'] = 'glass'
    doc['buffers'] = [dict(byteLength=len(data))]
    views = []
    for name, x in [('center',0), ('shift',.5)]:
        params = camera(dict(eye=[x,0,1], target=[x,2,1], lens=36))
        views.append((name, name, 192, 128, params))
    scout_scene(doc, bytes(data), set(), views, folder/'test.glb')
    palette = dict(silver=dict(color='#ffffff', finish='mirror', reflectivity=1),
                   glass=dict(color='#ffffff', finish='glass'))
    (folder/'palette.json').write_text(json.dumps(dict(materials=palette, parts=styles)))
    return argparse.Namespace(glb=folder/'test.glb', materials=folder/'palette.json',
                              size=192, quality='viewport', samples=4, shot=None, scout=None,
                              panorama=False, uniform=True, daylight=[.72,-.49,.24])


class MirrorTest(unittest.TestCase):
    def test_virtual_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = fixture(root)
            for mode in ['viewport','studio','realistic']:
                args.quality, args.out = mode, root/mode
                render(args)
                # y=-2 seen via y=2 is a virtual point at y=6.
                for i, x in enumerate([0,.5], 1):
                    with self.subTest(mode=mode, camera=i):
                        with Image.open(args.out/f'{i:03}.png') as im:
                            r,g,b = np.asarray(im, dtype=int).transpose(2,0,1)
                        yy,xx = np.where((r-g>60) & (r-b>60))
                        self.assertGreater(xx.size, 12)
                        self.assertAlmostEqual(xx.mean()+.5, 96+192*(.75-x)/6, delta=1)
                        self.assertAlmostEqual(yy.mean()+.5, 64, delta=1)

    def test_glass_and_panorama(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = fixture(root, glass=True)
            args.panorama, args.incremental, args.out = True, True, root/'pano'
            render(args)
            with Image.open(args.out/'001.png') as im:
                red, green, blue = im.getpixel((100,48))
                self.assertGreater(red, green+35)
                self.assertGreater(green, 100)
            report = json.loads((args.out/'manifest.json').read_text())
            self.assertEqual(report['mirrorParts'], ['mirror'])
            self.assertEqual(report['texturedParts'], ['marker'])

    def test_incomplete_scene_and_opposing_mirrors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for back, key in [('empty','background'),('mirror','bounceLimit')]:
                args = fixture(root, back)
                args.out, args.shot = root/back, 1
                render(args)
                report = json.loads((args.out/'manifest.json').read_text())
                stats = report['shots'][0]['mirrorSamples']
                self.assertGreater(stats['total'], 0)
                self.assertGreater(stats[key], 0)
                if back == 'empty':
                    self.assertEqual(stats[key], stats['total'])

    def test_mirror_is_not_sampled_from_reference(self):
        from color_match import match
        from project_samples import project
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = fixture(root)
            config = dict(objects={'mirror': dict(finish='mirror', color='#efdac6')})
            project(config, root, args.glb)
            palette, report = match(config, root)
            self.assertEqual(report['objects']['mirror']['samples'], [])
            args.materials.write_text(json.dumps(palette))
            self.assertEqual(overrides(args.materials, {'mirror'})['mirror'][3:], (.92, 13))

    def test_wildcard_does_not_sample_a_larger_mirror(self):
        from project_samples import patches
        labels = np.ones((64, 100), dtype=np.int32)
        labels[:, :72] = 2
        rules = {'*': {}, 'Door*': {'finish': 'mirror'}}
        samples = patches(labels, ['Panel', 'Door01'], rules, 'ref.png', (1, 1))
        self.assertEqual(samples['*']['part'], 'Panel')

    def test_metal_stays_opaque(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = fixture(root)
            args.out, args.shot = root/'metal', 1
            palette = json.loads(args.materials.read_text())
            palette['materials']['silver'] = dict(finish='metal', color='#bbbbbb', specular=1)
            args.materials.write_text(json.dumps(palette))
            render(args)
            with Image.open(args.out/'001.png') as im:
                r,g,b = im.getpixel((120,64))
                self.assertEqual(r, g)
                self.assertEqual(g, b)

    def test_texture_budget_and_emission(self):
        from bob_review import read_glb
        from render_v2 import surface_maps
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc, data = read_glb(fixture(root).glb)
            # Two independent 4K maps exceed the combined 32 MP budget.
            image = BytesIO()
            Image.new('RGB', (4096,4096), 'red').save(image, 'PNG')
            doc['bufferViews'][doc['images'][0]['bufferView']] = dict(buffer=0, byteOffset=len(data), byteLength=image.tell())
            data = bytes(data) + image.getvalue()
            doc['images'] *= 2
            doc['textures'].append(dict(source=1))
            doc['meshes'][0]['primitives'][0]['attributes']['TEXCOORD_0'] = 5
            doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture'] = dict(index=1)
            report = dict(quality='studio')
            self.assertEqual(surface_maps(root, doc, data, {}, report), ['mirror'])
            self.assertEqual(report['textureBudgetFallback'], ['marker'])
            doc['materials'][0]['emissiveFactor'] = [1,1,1]
            self.assertEqual(surface_maps(root, doc, data, {}, dict(quality='realistic')), ['marker'])

    def test_reflectivity_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'invalid.json'
            for finish, strength in [('mirror',1.1),('mirror',-1),('metal',.9)]:
                m = dict(color='#ffffff', finish=finish, reflectivity=strength)
                p.write_text(json.dumps(dict(materials=dict(m=m), parts={'panel':'m'})))
                with self.assertRaises(ValueError):
                    overrides(p, {'panel'})


if __name__ == '__main__':
    unittest.main()
