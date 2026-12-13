# V7 · Kitchen light study

This experimental C++17 renderer targets the original vertical Story. It uses the V6 Embree 4 mesh loader and dome sampler with a separate light transport integrator. The standard video pipeline is unchanged.

## Run

On Linux install Blender 4.3.2, GCC with OpenMP, the Embree 4 runtime, FFmpeg, Bash and Python 3. NumPy, Pillow and SciPy in system Python are only needed to build the optional wood map. Run from the repository root. The script overwrites generated files under lab/. Keep the source photograph outside the repository.

```bash
# Preview using procedural wood
WIDTH=360 SPP=8 bash v7/run

# Final settings with the original oak photograph
HDRI=/usr/share/blender/datafiles/studiolights/world/courtyard.exr \
  bash v7/run /absolute/path/to/IMG_2262.webp

# Smoke checks and optional exact camera check after photo/compare_story
(cd lab && python3 ../v7/check.py ../photo/story/unmodified.bin)
```

Omit the last argument to check.py to skip the V1 camera comparison. The HDRI defaults to the path above. Blender credits the CC0 courtyard panorama to Greg Zaal of Poly Haven. Another 2:1 HDR or EXR can be supplied with HDRI. The photograph is private. The crop in material.py assumes the specific oak panel in that image. Luminance variation drives a seamless texture, with estimated relief and roughness. The wood color is set in the shader.

The output files are Kitchen-V7.png, Opening-V7.png and Opus-V7.blend. The Blender scene holds geometry and animation. Rendering directly in Blender gives different lighting and materials. The C++ program reads k.bin, env.pfm and, when present, oak.bin in its working directory. Set OPUS_NO_WOOD=1 to ignore the texture.

## Integrator

From lab/ the closing preset is

```bash
OMP_NUM_THREADS=9 ./pt 2160 21 359 result.ppm 1.42 4.05 1.10 3 10 0.95
```

The arguments are width (multiple of 9), diffuse samples per primary hit, zero-based frame, output PPM, then optional exposure multiplier, window gain, LED gain, diffuse bounce count, dome yaw in degrees and sun gain. Use 1620 40 0 for the opening preset. The script downsamples to 1080 × 1920 with Lanczos. Wall times in logs include scene setup, tracing, filtering and PPM output, excluding Blender export, compilation and PNG conversion.

- The HDRI is sampled through two window openings. A broad sun component, a shaded rear window and line emitters shape direct light. Cosine-weighted paths sample up to three diffuse bounces.
- GGX microfacets, Schlick Fresnel, traced glossy rays and thin glass provide view-dependent highlights. Reflected radiance uses a limited secondary evaluation. Glass deflection, LED highlights and the diffuse tail are approximations. Bright samples are clamped.
- Separate depth, normal and material guided filters smooth diffuse and glossy contributions. The finish applies a shoulder curve, a small amount of bloom, vignetting and grain.
- The generator extends photo/story_v1.py in memory. It preserves all 360 camera samples. The rear cabinetry, window and island are inferred geometry to give reflected rays a room to hit. They do not document an actual floor plan.

This is a still-frame experiment. Spatial filtering, changing sample counts and subpixel highlights have not been tested for flicker over the film. V1 is a decoded video frame. V6 and V7 are standalone stills with different sampling, materials and lighting. V7 also changes the geometry. The comparison cannot isolate the effect of the HDRI alone.
