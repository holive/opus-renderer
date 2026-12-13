"""Compare matching camera views. No feature alignment or colour correction."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

SIZE = (1080, 1920)
# x, y, width, height in the completed kitchen view
AREAS = {
    "full": (0, 0, *SIZE),
    "shelf": (218, 493, 331, 360),
    "tile": (220, 910, 835, 98),
    "counter": (558, 1116, 124, 11),
    "oven": (867, 1110, 118, 174),
    "base": (480, 1166, 210, 196),
    "floor": (2, 1750, 1076, 168),
}


def read(path):
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src).convert("RGB")
        if abs(im.width / im.height / (9 / 16) - 1) > 0.015:
            raise ValueError(f"Expected a registered 9x16 view for {path}")
        return np.asarray(im.resize(SIZE, Image.Resampling.LANCZOS), dtype=np.float32)


def measure(a, b):
    # Mean channel error and RMSE in display RGB. Gradient error is
    # measured on horizontal and vertical luma differences in pixel units.
    d = a - b
    y = d[:, :, 0] * .2126 + d[:, :, 1] * .7152 + d[:, :, 2] * .0722
    gradient = sum(np.abs(np.diff(y, axis=k)).mean() for k in (0, 1)) / 2
    return dict(mae=round(float(np.abs(d).mean()), 3),
                rmse=round(float(np.sqrt(np.mean(d*d))), 3),
                gradient_error=round(float(gradient), 3))


def compare(ref, image):
    return {key: measure(ref[y:y+h, x:x+w], image[y:y+h, x:x+w])
            for key, (x, y, w, h) in AREAS.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("candidate", type=Path)
    ap.add_argument("--baseline", type=Path, default=Path("docs/kitchen.png"))
    ap.add_argument("--output", type=Path, default=Path("metrics.json"))
    args = ap.parse_args()
    ref = read(args.reference)
    results = {key: compare(ref, read(path))
               for key, path in [("baseline", args.baseline), ("candidate", args.candidate)]}
    print("Region           RGB MAE        RGB RMSE       Gradient error")
    for k in AREAS:
        a, b = results["baseline"][k], results["candidate"][k]
        print(f"{k:12s}", *(f"{a[m]:6.2f} → {b[m]:5.2f}" for m in a))
    args.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
