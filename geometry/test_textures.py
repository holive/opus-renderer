"""Bob base-color regression fixture. Requires only the export dependencies."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

from bob_review import read_glb, triangles
from export_glb import export
from glb_textures import mappings, project_uv
from render_v2 import write_cache


def control(base):
    """Two fronts share the same striped map, an untextured drawer, and a pane."""
    (base/'doors.pipe').write_text('''left = box(0.6,0.04,0.9,at=(-0.31,0,0.75)) | mat("white",color=(1,1,1))
right = box(0.6,0.04,0.9,at=(0.31,0,0.75)) | mat("white",color=(1,1,1))
drawer = box(1.22,0.04,0.24,at=(0,0,0.16)) | mat("blue",color=(0.07,0.26,0.45))
pane = box(1.22,0.01,0.12,at=(0,0,1.28)) | mat("glass")
''')
    texture = Image.new('RGB', (96, 96), (232, 176, 114))
    draw = ImageDraw.Draw(texture)
    for x, width in ((6, 15), (28, 3), (61, 7), (74, 2)):
        draw.rectangle((x, 0, x+width-1, 95), fill=(95, 42, 18))
    texture.save(base/'stripes.png')
    Image.new('RGB', (640, 480)).save(base/'ref.png')
    project = dict(scene='Door control', detail='', pipe='doors.pipe', glass_parts=['pane'],
                   references=[dict(type='view', file='ref.png', camera='CAM_REF_01')],
                   cameras=dict(CAM_REF_01=dict(eye=[0, -2, .69], target=[0, 0, .69], lens=36)))
    path = base/'project.json'
    path.write_text(json.dumps(project))
    export(path, base/'plain.glb')
    project['base_color_maps'] = dict(
        left=dict(file='stripes.png', size_m=[.3, .3]),
        right=dict(file='stripes.png', size_m=[.3, .3], rotation_deg=90))
    path.write_text(json.dumps(project))
    export(path, base/'textured.glb')


class TextureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        control(cls.base)
        cls.plain = read_glb(cls.base/'plain.glb')
        cls.mapped = read_glb(cls.base/'textured.glb')

    def test_embedded_once_and_orientation(self):
        doc, data = self.mapped
        self.assertNotIn('uri', doc['buffers'][0])
        self.assertEqual(doc['buffers'][0]['byteLength'], len(data))
        self.assertTrue(all(v['byteOffset'] % 4 == 0 for v in doc['bufferViews']))
        img, = doc['images']
        self.assertEqual(set(img), {'bufferView', 'mimeType'})
        self.assertEqual(img['mimeType'], 'image/png')
        self.assertEqual(doc['textures'], [dict(source=0)])
        v = doc['bufferViews'][img['bufferView']]
        start = v['byteOffset']
        with Image.open(BytesIO(data[start:start+v['byteLength']])) as embedded, \
                Image.open(self.base/'stripes.png') as src:
            np.testing.assert_array_equal(np.array(embedded), np.array(src))
        for name, pts, normals, prim in triangles(doc, data, normals=True):
            pbr = doc['materials'][prim['material']]['pbrMetallicRoughness']
            if name not in ('left', 'right'):
                self.assertNotIn('TEXCOORD_0', prim['attributes'])
                self.assertNotIn('baseColorTexture', pbr)
                continue
            self.assertEqual(pbr['baseColorTexture'], {'index': 0})
            def values(a, dtype, n):
                accessor = doc['accessors'][a]
                offset = doc['bufferViews'][accessor['bufferView']]['byteOffset']
                return np.frombuffer(data, dtype, accessor['count'] * n, offset)
            uv = values(prim['attributes']['TEXCOORD_0'], '<f4', 2).reshape(-1, 2)
            indices = values(prim['indices'], '<u4', 1)
            front = normals[:, 0, 1] < -.99
            x, _, z = pts[front].reshape(-1, 3).T
            u, v = uv[indices].reshape(-1, 3, 2)[front].reshape(-1, 2).T
            dx, dy = (x - x.min())/.3, (z.max() - z)/.3
            expected = (dx, dy) if name == 'left' else (dy, -dx)
            np.testing.assert_allclose([u, v], expected, atol=1e-6)

    def test_geometry_glass_cameras_clay_and_v2(self):
        before, raw = self.plain
        after, mapped = self.mapped
        self.assertNotIn('images', before)
        self.assertEqual(raw, mapped[:len(raw)])
        for key in ('nodes', 'cameras', 'scenes'):
            self.assertEqual(before[key], after[key])
        self.assertIn('Glazing', [n['name'] for n in after['nodes']])
        for (name, a), (other, b) in zip(triangles(*self.plain), triangles(*self.mapped)):
            self.assertEqual(name, other)
            np.testing.assert_array_equal(a, b)
        for label, glb in [('a', self.plain), ('b', self.mapped)]:
            folder = self.base/label
            folder.mkdir()
            write_cache(folder, *glb, None)
        self.assertEqual((self.base/'a/k.bin').read_bytes(), (self.base/'b/k.bin').read_bytes())

    def test_errors_leave_no_output(self):
        path = self.base/'invalid.json'
        out = self.base/'invalid.glb'
        project = json.loads((self.base/'project.json').read_text())
        for part in ['typo', 'pane']:
            project['base_color_maps'] = {part: dict(file='stripes.png', size_m=[1, 1])}
            path.write_text(json.dumps(project))
            with self.subTest(part=part), self.assertRaisesRegex(ValueError, 'non-glass'):
                export(path, out)
            self.assertFalse(out.exists())


class MappingTests(unittest.TestCase):
    def test_invalid_paths_and_parameters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root/'input'
            base.mkdir()
            (base/'map.png').touch()
            (root/'other.png').touch()
            (base/'link.png').symlink_to(root/'other.png')
            good = dict(file='map.png', size_m=[.4, .8])
            for change in [dict(file='link.png'), dict(file='../other.png'), dict(file='https://example.com/map.png'),
                           dict(file=str(base/'map.png')), dict(rotation_deg=float('nan')),
                           dict(size_m=[1]), dict(size_m=[0, .2]), dict(size_m=[True, .1]), dict(wrong=1)]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    mappings(dict(door={**good, **change}), base)

    def test_scale_and_rotation(self):
        face = np.array([[[0., 0., 1.], [1., 0., 1.], [0., 0., 3.]]])
        uv = project_uv(face, [.5, 2], 0)
        np.testing.assert_allclose(uv, [[0, 1], [2, 1], [0, 0]])
        uv = project_uv(face, [.5, 2], -90)
        np.testing.assert_allclose(uv, [[-4, 0], [-4, .5], [0, 0]], atol=1e-6)


if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == '--control':
        base = Path(sys.argv[2])
        base.mkdir(parents=True)
        control(base)
        for name in ('plain.glb', 'textured.glb'):
            print(name, (base/name).stat().st_size, 'bytes')
    else:
        unittest.main()
