# Opus V4 still benchmark

Blender generates the geometry, material IDs and an off-axis camera from an approximate single-view reconstruction. The final PNGs use the standalone C++ renderer. Blender's own render will look different. The two rooms are static, with estimated dimensions and a separate lighting rig for each room. The camera height assumed for the kitchen was 1.39 m. Do not use these models for manufacture.

## Run

Use Linux with Blender 4.3.2, g++ with C++17 and OpenMP, Embree 4 (libembree4.so.4), Bash and FFmpeg. Optional scoring needs Python 3, NumPy and Pillow with WebP support. From the repository root run these commands sequentially.

```sh
cd photo
bash bench blue
bash bench oak
```

This overwrites Blue-Kitchen.blend and Oak-Panel.blend respectively. Save a copy before making hand edits. Each room directory contains V3.png, V4.png, logs and exported scene data. Both jobs share temporary files. To score during generation, pass the corresponding original portrait photograph as a second argument to bench. You can also score existing outputs directly.

```sh
python3 evaluate.py blue /path/to/kitchen.jpeg blue/V3.png blue/V4.png
mv scores.json blue/
python3 evaluate.py oak /path/to/oak.webp oak/V3.png oak/V4.png
mv scores.json oak/
```

Reference photographs are private and only needed for scoring. No photo pixels are used as render inputs. The .rig files give key, ceiling and strip endpoint positions in metres, followed by strip colour, fill colour and three scalar controls for power, strip power and sky rotation.

## Comparison

OPUS_PHOTO=3 uses V3 lighting developed for the original animated kitchen. OPUS_PHOTO=4 adds configurable lights, local visibility and bounce estimates, material reflection changes and a new tone curve. Both use identical geometry, a 3:4 calibrated camera and no temporal jitter. With OPUS_PHOTO unset the original 9:16 pipeline remains active.

| Room | V3 RGB MAE | V4 RGB MAE | V3 seconds | V4 seconds |
| --- | ---: | ---: | ---: | ---: |
| Blue kitchen | 52.954 | 23.992 | 4.91 | 4.97 |
| Oak panels | 29.852 | 21.730 | 3.24 | 3.01 |

Single CPU timings cover the C++ frame including scene build and PPM output, with 9 OpenMP threads, 2160 × 2880 and 32 occlusion samples. Blender export, compilation and Lanczos resizing to 1440 × 1920 are excluded. The JSON files under results list V3 first, then V4. They use absolute and RMS differences in encoded 8-bit RGB at 1080 × 1440 after EXIF orientation, with no alignment.

The blue kitchen guided development. The shader code stayed fixed for the oak test, with camera, materials and light placement fitted to that second room. These scores measure agreement with specific images, including framing, exposure and modelling differences. They cannot establish general photorealism or isolate the effect of any single shader. The lower refrigerator door regressed and the microwave changed little. The oak still lacks the warmer hue and lateral lighting variation in the photograph.
