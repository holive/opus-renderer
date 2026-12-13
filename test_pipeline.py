"""Run from the repository root with a compiled renderer and shutter."""
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from PIL import Image
from compare import compare, read

ROOT = Path(__file__).resolve().parent


class Pipeline(unittest.TestCase):
    def test_identity(self):
        a = read(ROOT / "docs/kitchen.png")
        for report in compare(a, a).values():
            self.assertTrue(all(value == 0 for value in report.values()))

    def test_motion(self):
        with TemporaryDirectory() as tmp:
            wd = Path(tmp)
            (wd / "k.bin").symlink_to(ROOT / "k.bin")
            (wd / "frames").mkdir()
            (wd / "prints").mkdir()
            env = dict(os.environ, OMP_NUM_THREADS="6")
            env.pop("OPUS_NO_HISTORY", None)
            subprocess.run([ROOT / "render", "1080", "14", "172-178"],
                           cwd=wd, env=env, check=True)

            def run(mode, **extra):
                settings = dict(env, OPUS_DEVICE=mode, **extra)
                subprocess.run([ROOT / "shutter", "172", "178"],
                               cwd=wd, env=settings, check=True)
                return [(wd / f"prints/{i}.ppm").read_bytes() for i in range(172, 179)]

            cpu = run("cpu")
            fallback = run("target-test", OMP_TARGET_OFFLOAD="DISABLED")
            self.assertTrue(cpu == fallback, "OpenMP host path differs from CPU")
            control = run("cpu", OPUS_NO_HISTORY="1")
            self.assertTrue(control[0] == cpu[0], "History must start empty")
            def variation(frames):
                from io import BytesIO
                area = (275, 1205, 700, 1380)
                pixels = [np.asarray(Image.open(BytesIO(frame)).crop(area), float)
                          for frame in frames]
                return np.abs(np.diff(pixels, axis=0)).mean()

            self.assertLess(variation(cpu), variation(control))


if __name__ == "__main__":
    unittest.main()
