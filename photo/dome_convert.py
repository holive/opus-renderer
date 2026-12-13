"""blender -b -t 4 --python-exit-code 1 -P dome_convert.py -- input.hdr output.pfm"""
import bpy
import numpy as np
import sys

def convert(src, dst):
    image = bpy.data.images.load(src, check_existing=False)
    w, h = image.size
    if w != 2*h or h < 2 or w > 16384 or image.channels != 4:
        raise ValueError("Use a 2:1 HDRI with width between 4 and 16384")
    pixels = np.empty(w*h*4, np.float32)
    image.pixels.foreach_get(pixels)
    rgb = pixels.reshape(h,w,4)[:,:,:3]
    if not np.isfinite(rgb).all():
        raise ValueError("Non-finite pixel in HDRI")
    # Blender pixel arrays and PFM both start at the lower left.
    with open(dst, "wb") as out:
        out.write(f"PF\n{w} {h}\n-1\n".encode())
        np.maximum(rgb,0).astype("<f4").tofile(out)

if __name__ == "__main__":
    convert(*sys.argv[sys.argv.index("--")+1:])
