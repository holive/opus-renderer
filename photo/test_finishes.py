"""Run after bash bench oak. Only generated geometry is required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import unittest
from PIL import Image

root = Path(__file__).resolve().parent


class PhotoTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.wd = Path(tmp.name)
        (self.wd / 'frames').mkdir()
        for filename in ('k.bin', 'rig.txt', 'lens.txt'):
            (self.wd / filename).symlink_to(root / 'oak' / filename)
        self.tags = (root / 'oak/finishes.txt').read_text()

    def render(self, mode, tags=None, threads=1, **settings):
        if tags is not None:
            (self.wd / 'finishes.txt').write_text(tags)
        env = dict(os.environ, OPUS_PHOTO=str(mode), OMP_NUM_THREADS=str(threads))
        for k in ("OPUS_DOME", "OPUS_DOME_GAIN", "OPUS_DOME_YAW", "OPUS_STORY"):
            env.pop(k, None)
        env.update(settings)
        subprocess.run([root / 'studio', '288', '8', '191'], check=True,
                       env=env, cwd=self.wd, capture_output=True)
        with Image.open(self.wd / 'frames/191.ppm') as frame:
            self.assertEqual(frame.size, (288, 384))
            return frame.tobytes()

    def test_legacy_modes_need_no_finish_table(self):
        self.assertNotEqual(self.render(3), self.render(4))

    def test_scheduling_and_veneer_cut(self):
        self.assertEqual(self.tags.splitlines().count('oak'), 1)
        plain = self.render(5, self.tags)
        self.assertEqual(plain, self.render(5, self.tags, threads=4))
        self.assertNotEqual(plain, self.render(5, self.tags.replace('oak', 'rift-oak')))
        self.assertNotEqual(plain, self.render(4))



    def test_dome_and_rotation(self):
        from daylight import sky
        path = self.wd / "sky.pfm"
        sky(path, 128)
        opts = dict(OPUS_DOME=str(path))
        original = self.render(6, self.tags)
        self.assertEqual(original, self.render(6, self.tags, OPUS_DOME_GAIN="0", **opts))
        dome = self.render(6, self.tags, **opts)
        self.assertNotEqual(dome, original)
        self.assertEqual(dome, self.render(6, self.tags, threads=3, **opts))
        self.assertNotEqual(dome, self.render(6, self.tags, OPUS_DOME_YAW="180", **opts))
        with self.assertRaises(subprocess.CalledProcessError):
            self.render(6, self.tags, OPUS_DOME="invalid.pfm")

if __name__ == '__main__':
    unittest.main()
