import sys
import tempfile
import unittest
from pathlib import Path

from render_v2 import incremental, render
from test_panorama_v2 import fixture


class IncrementalTests(unittest.TestCase):
    def test_same_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = fixture(root)
            args.quality = 'realistic'
            args.out = root/'ref'
            render(args)
            args.incremental = True
            args.out = root/'out'
            render(args)
            self.assertTrue((args.out/'manifest.json').is_file())
            for i in range(1,4):
                name = f'{i:03d}.png'
                self.assertEqual((args.out/name).read_bytes(), (root/'ref'/name).read_bytes())

    def test_failure_preserves_complete_png(self):
        from subprocess import CalledProcessError
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            out = work/'out'
            script = """with open("1.ppm","wb") as f: f.write(b"P6 1 1 255 abc")
print(1,flush=True)
raise SystemExit(6)"""
            shots = [dict(file=f'{i:03d}.png', width=1, height=1) for i in [1,2]]
            with self.assertRaises(CalledProcessError):
                incremental([sys.executable,'-c',script], b'test', work, out, dict(shots=shots))
            self.assertTrue((out/'001.png').is_file())
            self.assertFalse((out/'002.png').exists())
            self.assertFalse((out/'manifest.json').exists())


if __name__ == '__main__':
    unittest.main()
