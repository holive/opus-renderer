"""Check reference crops and palette ownership on small Bob-format meshes."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

from bob_review import read_glb, scout_scene, triangles
from color_match import match
from glb_textures import embed, mappings, opaque_png
from project_samples import project
from render_v2 import embedded, render
from test_mirrors import fixture


class MaterialPrepTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.sample = dict(file='ref.png', box=[4, 2, 20, 10], size_m=[4, 4])
        image = Image.new('RGB', (24, 12), 'blue')
        image.paste('#BD8754', (4, 2, 12, 10))
        image.paste('#633523', (12, 2, 20, 10))
        image.save(self.root/'ref.png')

    def test_crop_identity_and_reuse(self):
        args = fixture(self.root, backing='mirror', glass=True)
        doc, data = read_glb(args.glb)
        for node, name in zip(doc['nodes'], ('MDF01', 'MDF02', 'Stone')):
            node['name'] = name
        maps = mappings(dict(MDF01=self.sample, MDF02=dict(self.sample, rotation_deg=90),
                             Stone=dict(self.sample, box=[0, 0, 4, 4])), self.root)
        raw = embed(doc, data, dict(triangles(doc, data)), set(), maps)
        self.assertEqual(len(doc['images']), 2)
        self.assertNotIn('ref.png', json.dumps(doc))
        for index, box in enumerate(([4, 2, 20, 10], [0, 0, 4, 4])):
            view = doc['bufferViews'][doc['images'][index]['bufferView']]
            start = view['byteOffset']
            with Image.open(BytesIO(raw[start:start+view['byteLength']])) as crop, \
                    Image.open(self.root/'ref.png') as original:
                np.testing.assert_array_equal(np.asarray(crop), np.asarray(original.crop(box)))

    def test_box_is_upright_and_bounded(self):
        for box in (None, [], [True, 0, 4, 4], [-1, 0, 4, 4], [4, 0, 4, 4]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                mappings({'MDF': dict(self.sample, box=box)}, self.root)
        path = self.root/'rotated.png'
        exif = Image.Exif()
        exif[274] = 6
        Image.new('RGB', (9, 4), 'green').save(path, exif=exif)
        with Image.open(BytesIO(opaque_png(path, [0, 4, 4, 9]))) as result:
            self.assertEqual(result.size, (4, 5))
            self.assertFalse(result.getexif())
        with self.assertRaises(ValueError):
            opaque_png(path, [0, 0, 5, 4])

    def test_reference_to_viewport(self):
        args = fixture(self.root, backing='mirror')
        doc, data = read_glb(args.glb)
        doc['nodes'][0]['name'], doc['nodes'][1]['name'] = 'MDF01', 'MDF02'
        # The mapped panel fills the frame. A smaller blue front covers the right edge.
        raw = bytearray(data)
        i = doc['meshes'][1]['primitives'][0]['attributes']['POSITION']
        pos = doc['bufferViews'][doc['accessors'][i]['bufferView']]['byteOffset']
        points = np.frombuffer(raw, '<f4', 12, pos).reshape(-1, 3)
        points[:, 0] = [.25, .5, .5, .25]
        points[:, 2] = -1
        maps = mappings({'MDF01': self.sample}, self.root)
        raw = embed(doc, raw, dict(triangles(doc, raw)), set(), maps)
        views = [(name, name, 192, 128, view) for name, _, view in embedded(doc)]
        scout_scene(doc, raw, set(), views, args.glb)
        ref = Image.new('RGB', (192, 128), 'red')
        ref.paste('#2064A8', (144, 0, 192, 128))
        ref.save(self.root/'front.png')
        config = self.root/'config.json'
        config.write_text(json.dumps(dict(views=dict(center='front.png'), objects={'MDF*': {}})))
        report = self.root/'report.json'
        args.materials = self.root/'finishes.json'
        subprocess.run([sys.executable, Path(__file__).with_name('color_match.py'), config,
                        '--glb', args.glb, '--keep-maps', '--out', args.materials,
                        '--report', report], check=True)
        result = json.loads(report.read_text())
        self.assertEqual(result['preservedMaps'], ['MDF01'])
        self.assertEqual(result['objects']['MDF*']['samples'][0]['part'], 'MDF02')
        self.assertEqual(json.loads(args.materials.read_text())['parts'], {'MDF02': 'MDF*'})
        # Compare RGB without contour ink or face shading from the fixture's tilted normals.
        args.edge_width = args.face_contrast = 0
        args.shot, args.out = 1, self.root/'viewport'
        render(args)
        with Image.open(args.out/'001.png') as image:
            for x, rgb in [(48, (189,135,84)), (120, (99,53,35)), (168, (32,100,168))]:
                np.testing.assert_allclose(image.getpixel((x, 64)), rgb, atol=1)

    def test_mapped_only_and_default_overrides(self):
        args = fixture(self.root)
        config = dict(objects={'marker': {}})
        selection = project(config, self.root, args.glb, keep_maps=True)
        palette, report = match(config, self.root, selection=selection)
        self.assertEqual(palette, dict(materials={}, parts={}))
        self.assertEqual(report['preservedMaps'], ['marker'])
        config['objects']['marker']['samples'] = [dict(image='ref.png', box=[0, 0, 4, 4])]
        selection = project(config, self.root, args.glb)
        palette, report = match(config, self.root, selection=selection)
        self.assertEqual(palette['parts'], {'marker': 'marker'})
        self.assertNotIn('preservedMaps', report)

    def test_explicit_mirror_still_wins(self):
        args = fixture(self.root)
        config = dict(objects={'*': {}, 'marker': dict(finish='mirror', color='#EFCDAB'),
                               'mirror': dict(finish='mirror')})
        selection = project(config, self.root, args.glb, keep_maps=True)
        palette, report = match(config, self.root, selection=selection)
        self.assertEqual(report['preservedMaps'], [])
        self.assertEqual(palette['materials']['marker']['color'], '#EFCDAB')
        self.assertEqual(palette['parts'], dict(marker='marker', mirror='mirror'))


if __name__ == '__main__':
    unittest.main()
