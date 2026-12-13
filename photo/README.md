# Opus V6 stills

Run in the photo directory on Linux with Blender 4.3.2, g++ with OpenMP and C++17, Embree 4, FFmpeg, Bash and Python 3 with NumPy and Pillow. Run jobs sequentially. Generated files are overwritten.

## Original Story

```sh
bash compare_story
```

The V1 Blender source in story_v1.py regenerates the 2,220 meshes and 225 motion groups. The script writes the Blender scene and full-resolution opening and closing PNGs under story/. Pass the absolute path of the original Story MP4 as an optional argument to extract V1 frames 0 and 359 as well. The supplied V1 comparisons use decoded video frames. V5 and V6 use the same camera poses and geometry and are uncompressed stills. The comparison includes changes to lighting, shading, sampling and encoding. These endpoints have not been validated in motion.

OPUS_STORY=1 selects 9:16 and the camera from the scene export. V5 uses a separate material table to translate wood flooring, lighting and transmission parameters to its photo conventions. The unbuilt opening has no display LED. V6 uses the original material IDs and the kitchen-specific lighting and reflection code from the animation renderer with V6 surface detail and diffuse sampling. The generic photo path keeps the calibrated 3:4 camera and the named finish table. The original video pipeline uses neither mode by default.

## Optional dome

For a reproducible comparison, the script creates a high dynamic range daylight sky with daylight.py. To supply your own 2:1 equirectangular HDR or EXR panorama, use absolute paths.

```sh
blender -b --python-exit-code 1 -P dome_convert.py -- /path/to/studio.exr /tmp/sky.pfm
SKY=/tmp/sky.pfm OPUS_DOME_GAIN=1.3 OPUS_DOME_YAW=45 bash compare_story
```

The standalone renderer accepts OPUS_DOME pointing at a linear little-endian RGB PFM. The centre looks along +X with +Z up. Yaw is in degrees. Zero gain disables the dome. Generic rooms sample the visible hemisphere, so open walls admit light. The original kitchen also uses its known window rectangle to direct diffuse samples toward the opening. Occlusion uses Embree and treats the distant sky surface as open. The dome supplements existing analytic lighting. It approximates rough reflections and does not include full path tracing or environment importance sampling. Small, bright sources may produce noise.

## Photo benchmark

```sh
bash bench blue /path/to/blue-kitchen.jpeg
bash bench oak /path/to/oak.webp
bash bench office /path/to/office.webp
python3 test_finishes.py
```

Omit the reference argument to render without scoring. Set OPUS_REPEAT for alternating repeated timings. To test the dome separately run the same commands with OPUS_DOME and OPUS_DOME_GAIN set. This replaces the generated results. Oak A is the default cut, and the oak run also writes Rift.png. The V6 tests cover a single diffuse bounce with visibility to sampled sources, short-range contact shadows, view-dependent coating highlights, sparse smudges and scratches, and glass transmission. The surface markings approximate handling wear. They use world coordinates on still meshes.

Three independent camera and lighting setups reconstruct approximate geometry. Do not use them for manufacture. The office was built after freezing the shader source, with camera, material colours and fixture positions estimated from the third image. Its curved seating, hardware and marble are approximate. No reference pixels are used as textures. The glass, metal and grain defaults were developed with the other two rooms.

| RGB MAE on 0–255 | V5 | V6 | V6 with generated dome |
| --- | ---: | ---: | ---: |
| Blue kitchen | 22.594 | 22.769 | 22.615 |
| Oak | 14.238 | 14.478 | 18.540 |
| Office | 29.291 | 29.996 | 25.257 |

[Recorded results](results/v6.json) include individual frame times in seconds. The photo scores use EXIF orientation and resize to 1080 × 1440 with no registration. Framing, geometry and exposure all affect this measure. V6 alone slightly increased average error in all three rooms. Leave the dome opt-in. It improved the office but overexposed the oak scene. Tests used nine OpenMP threads and 32 samples at twice Story resolution or 2160 × 2880 for the 3:4 photos. Timings cover the renderer including PPM output. Setup and resizing are excluded. Timing variation across runs can exceed the differences between versions.
