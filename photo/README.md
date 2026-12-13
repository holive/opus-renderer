# Opus V5 material benchmark

Blender builds the static meshes and calibrated off-axis cameras. The PNGs use the standalone C++ renderer. Blender's own render will look different. Both rooms are approximate single-view reconstructions with independent lighting rigs. The camera height assumed for the blue kitchen was 1.39 m. Do not use the models for manufacture.

## Run

Use Linux with Blender 4.3.2, g++ with C++17 and OpenMP, Embree 4 (libembree4.so.4), Bash and FFmpeg. Optional scoring and tests need Python 3, NumPy and Pillow with WebP support. From the repository root, run sequentially because the jobs share intermediate files.

```sh
cd photo
bash bench blue
bash bench oak
python3 test_finishes.py
```

The scripts overwrite Blue-Kitchen.blend and Oak-Panel.blend. Save hand edits separately. The directories blue and oak receive V4.png, V5.png, logs and exported scene data. The oak job also writes Rift.png. Original photographs are private and used only for scoring. To include reference scores and repeat the timing experiment, supply the original 3:4 portraits as the optional second arguments.

```sh
OPUS_REPEAT=3 bash bench blue /path/to/kitchen.jpeg
OPUS_REPEAT=3 bash bench oak /path/to/oak.webp
```

The default pipeline still renders the 9:16 animation. OPUS_PHOTO=3 and 4 retain the previous static modes. OPUS_PHOTO=5 reads finishes.txt in material index order alongside the unchanged mesh, lens and light files. Each .rig lists key, ceiling and strip endpoint positions in metres, strip and fill RGB, key power, strip power and sky rotation.

## What changed

* The Blender exporter associates named finishes with materials. Each entry corresponds to one index in k.bin. Unknown names or a mismatched table length are errors.
* The wood model samples growth rings along a tapered log with offsets, pores, flecks and distance filtering. Oak includes a view-dependent cool reflection. The default cut (A) shows arching grain. The alternate rift cut (B) moves further from the pith. Change the oak entry to rift-oak to select B. The benchmark generates both.
* Satin metal uses a procedural room reflection with separate horizontal and vertical blur widths, fine surface perturbations and local reflection rays. Black appliance glass combines reflected geometry and a window highlight. A visibility ray reduces LED spill on wood and plaster.
* The reflection environment is an approximation suited to these interiors. Its window shape and room colours are tuned, and grain uses world coordinates on static objects. This mode has not been validated on moving geometry.

## Evaluation

Each run uses nine OpenMP threads, a 2160 × 2880 frame and 32 ambient occlusion samples. Renderer logs cover the C++ frame including the acceleration structure build and PPM output. They exclude Blender export, compilation and Lanczos resizing to 1440 × 1920. Trial order alternates. The extra rift variant is excluded from the timings.

The evaluator applies EXIF orientation and resizes to 1080 × 1440 without registration. Mean absolute error and root mean square error use encoded RGB on a 0–255 scale. The new results file records both versions by name and includes individual timings. The earlier blue.json and oak.json are historical V3 and V4 scores in that order.

Both rooms guided V5 development. These measurements describe agreement with these photographs, including geometry and exposure errors. The second scene is no longer an independent test. Small score differences, particularly between different grain patterns, do not establish perceptual preference.

### Results for this revision

The [full results](results/v5.json) include regional errors. Both jobs used the same mesh, camera and rig exports as the V4 checkout. The V4 baseline in the new build was identical on oak. On the kitchen three pixels differed by one code value each, leaving the reported errors unchanged.

| Scene | V4 RGB MAE | V5 RGB MAE | V4 median | V5 median |
| --- | ---: | ---: | ---: | ---: |
| Kitchen | 23.992 | 22.594 | 5.55 s | 5.34 s |
| Oak | 21.730 | 14.238 | 3.33 s | 3.63 s |

The lower refrigerator region improved from 18.219 to 7.724 and the microwave from 46.758 to 41.338. The upper steel patch was close to unchanged (14.130 to 14.210). Display case error rose from 18.870 to 19.532. Oak B scored 14.439. Timing ranges overlapped for both rooms.
