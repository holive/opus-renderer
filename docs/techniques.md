# Kitchen V3 rendering notes

## What changed

- The renderer uses a GGX specular highlight with Smith masking for a broad window light. Glass uses angle-dependent Fresnel reflectance and an approximation of absorption along a thin optical path. Metal reflects a filtered environment around the mirror direction. The original room-specific lighting terms remain.
- The existing cosine-weighted visibility rays now gather nearby surface colours. The shader estimates one diffuse bounce with a distance falloff and an approximate sky contribution, filtered by depth and normals. This adds a little reflected colour without recursive path tracing.
- The camera pass combines tight and broad light scatter with brightness-dependent grain. Exposure integrates motion at each pixel using the Blender transforms, with the original 0.46-frame duration and 21-pixel cap.
- Temporal antialiasing uses an eight-position subpixel sequence. It maps each visible point to its previous position and excludes history when depth, object group or material changes. It bounds old colour by the current 3×3 neighbourhood and lowers history weight during rapid motion or changes in brightness. The last view switches to a supersampled still. Process the frames in order. A new shutter invocation starts with empty history.
- The shader still contains artistic approximations. Window masks, shelf dimensions, ambient colours and material indices assume the supplied kitchen. Moving those surfaces requires retuning. Thin and transparent surfaces can retain some shimmer.

## Source review

The design draws on [Peter Gostev's C++ 3D Styles](https://github.com/petergpt/cpp-3d-styles/tree/839fc738a85513fc7bd14fb36076029e3d6ac89f) at revision 839fc73. The implementation here uses the Opus scene and Embree API. The upstream Metal kernels and film assets are not dependencies.

| Source inspected | Technique applied here |
| --- | --- |
| [Shells transport](https://github.com/petergpt/cpp-3d-styles/blob/839fc738a85513fc7bd14fb36076029e3d6ac89f/films/twelve-steps-from-the-sea/shells/transport.metal) | Cosine-weighted colour gathering with reduced diffuse energy on reflective materials. Opus takes one local bounce. |
| [Watch reflections](https://github.com/petergpt/cpp-3d-styles/blob/839fc738a85513fc7bd14fb36076029e3d6ac89f/films/twelve-steps-from-the-sea/watch/reflection.metal) | Stable sampling around a reflection direction. Opus filters the environment alongside a single central ray. |
| [Bakery glass](https://github.com/petergpt/cpp-3d-styles/blob/839fc738a85513fc7bd14fb36076029e3d6ac89f/films/night-shift/film11/bakery/wineglass.h) and [lighting](https://github.com/petergpt/cpp-3d-styles/blob/839fc738a85513fc7bd14fb36076029e3d6ac89f/films/night-shift/film11/bakery/lumen.h) | Angle-dependent transmission and directional window highlights. |
| [Night Shift print](https://github.com/petergpt/cpp-3d-styles/blob/839fc738a85513fc7bd14fb36076029e3d6ac89f/films/night-shift/common/print.cpp) | Two halo sizes and luminance-dependent grain. |

The temporal reprojection, GGX window response, OpenMP implementation and reference tests are local additions. See the [upstream film license](../third_party/petergpt-films-LICENSE).

## Measured results

The 1080 × 1920 stills in this folder use the same view at index 191. [Reference metrics](reference-metrics.json) compare each with the supplied post-processed image resized to that raster. The reference was used for tuning. These numbers measure agreement with one view and cannot predict realism in other scenes.

| Metric | V2 | V3 |
| --- | ---: | ---: |
| Mean absolute RGB error, 0–255 | 10.984 | 10.304 |
| Root mean square RGB error | 20.151 | 18.788 |
| Mean absolute luma gradient error | 3.111 | 3.030 |
| Mean CPU seconds per 1080 × 1920 frame | 0.712 | 0.790 |

The counter and oven improved in RGB error. The near floor changed from 4.89 to 5.10, and oven gradient error increased. The CPU benchmark used 9 OpenMP threads and 14 visibility samples for indices 112, 139, 176, 120, 157 and 191, twice each in V2/V3/V3/V2 order per index. Times include the renderer's scene build and frame write. They exclude compilation, temporal processing, the supersampled still and video encoding.

The test suite compares seven frames (172–178) with and without history. In the lower cabinet crop, mean absolute pixel change between adjacent frames fell from 0.79 to 0.24 in V3. This is a stability check on a nearly stationary region. It can also respond to blur, so check moving edges in the film.

## Experimental device support

The default uses CPU throughout. The optional OpenMP target kernels cover temporal reconstruction and shutter integration. Embree tracing, motion-vector calculation and video encoding stay on CPU. The device path transfers frame and history data for each frame, which can outweigh any acceleration. No hardware speedup has been measured.

With an appropriate GCC offload toolchain, driver and NVIDIA GPU, build and run with

    OPUS_OFFLOAD=nvptx-none OPUS_DEVICE=gpu bash start.sh

For an AMD offload toolchain, use amdgcn-amdhsa as the OPUS_OFFLOAD value. To test the shutter separately after a build, run

    OPUS_DEVICE=gpu ./shutter 0 191

The gpu setting exits with code 2 when no offload device executes the probe. The auto setting permits CPU fallback. Inspect shutter.log for the selected device when using start.sh. The target kernels passed a host-only parity check on this Linux machine. Neither GPU compilation nor execution was verified on hardware.
