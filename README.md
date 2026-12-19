# Opus 3D

## 1 · Geometria com Bob

[Instruções e exemplo](geometry/README.md) · [Prompt para uma sessão nova](geometry/Opus-Geometria.txt)

> Use o módulo de geometria do repositório holive/opus-renderer, na branch de trabalho. Leia geometry/Opus-Geometria.txt e reconstrua o ambiente destes anexos. Entregue o .pipe editável, o GLB e a revisão em clay.

O ponto de partida são renders ou fotos de vários ângulos do mesmo ambiente, com planta baixa opcional. Uma vista também é aceita. Cada perspectiva recebe uma câmera de conferência. A prancha de apresentação sempre mostra a frente, os dois lados e um detalhe construtivo.

[![Exemplo da cozinha em clay](geometry/cozinha-bob.jpg)](geometry/README.md)

## 2 · Opus Scout

[Escolha de ângulos pelo navegador](scout/README.md) · [Prévia](scout/preview.jpg)

Abra o ambiente.glb da revisão Bob no Scout Web. Para o fluxo Blender, execute `bash scout/build.sh --kitchen` para gerar a cozinha em um HTML offline. Para outra cena, use `bash scout/build.sh projects/sala/ambiente.blend "Sala"`. O cliente pode devolver as câmeras em JSON. O importador cria uma cena vinculada no Blender para cada enquadramento.

## 3 · Opus Renderer V2

Para renderizar imagens da [cozinha de exemplo](geometry/README.md) com Bob e V2, configure o Bob e execute na raiz do repositório.

```bash
python3 geometry/review.py --demo --out projects/demo/bob
python3 geometry/render_v2.py projects/demo/bob/ambiente.glb --materials geometry/demo/finishes.json --out projects/demo/v2
```

[![Vista da cozinha Bob com materiais e iluminação do V2](docs/bob-daylight.jpg)](docs/bob-daylight.jpg)

O V2 usa Embree para traçar os raios. Por padrão, a imagem recebe luz direcional, sombras suaves, reflexos e uma aproximação de luz rebatida. Para reproduzir a [iluminação de estúdio anterior](docs/bob-v2.jpg), acrescente `--quality studio`. Para ajustar a câmera vendo o resultado com materiais, abra o [Scout local](scout/README.md#local-v2-preview).

Para outro ambiente, use o GLB da revisão e retire a paleta da cozinha. O V2 usa as câmeras do GLB ou as selecionadas com `--scout Opus-Cameras.json`. Veja [enquadramentos e acabamentos](geometry/README.md#imagens-com-o-v2). O fluxo de imagens estáticas funciona sem Blender e mantém o cache do filme intacto.

## V2 · Kitchen 02

Vertical Story   •   1080 × 1920   •   24 fps   •   15 seconds

The Blender project contains the geometry, camera and animation. The finished
film uses a separate C++17 CPU renderer. Blender's Render Animation command
uses its internal renderer and will give different materials and lighting.

<img src="docs/kitchen.png" width="320" alt="Completed kitchen with illuminated oak cabinetry, glass doors and sage backsplash">

### Render the V2 film
Use a Linux x86-64 machine with g++, OpenMP, Embree 4 (libembree4.so.4),
FFmpeg with libx264 and AAC, and Python 3 with Pillow. Allow about 3 GB
of working disk space. From the repository root run

    bash start.sh v2
    python3 encode.py

The first command builds the renderer and shutter pass and creates PPMs.
The second writes Opus-Kitchen-V2.mp4 and the matching Opus-Kitchen-V2.png
before the closing push-in. The WAV and binary scene are included. No
photographs or network assets are needed to render the film.

### Edit the V2 scene
scene.py generates the scene, animation and renderer cache. To change the
project, edit that script and run the following before rebuilding the film

    blender -b -P scene.py

Tested with Blender 4.3.2. This overwrites both Opus-Kitchen.blend and k.bin.
Keep a copy of any hand edits. Edits made directly in the Blender UI do not
automatically update the custom renderer cache. The optional score.py uses
NumPy and SciPy to rebuild Score.wav.

### V2 rendering notes
Material responses, daylight and warm light falloff are tuned to this room.
The shader combines Embree ray intersections, contact shadows and secondary
rays with approximate window and strip-light reflections. Some light shapes
and surface masks use this kitchen's coordinates. Adjust those in render.cpp
if you move the cabinetry or windows.

The direct cut ends the assembly with the display doors closed. Blender
frames 1–192 map to render indices 000–191. The shutter pass uses the motion
of the camera and individual groups. After the assembly settles, a 2160 ×
3840 render from the same camera resolves the fine edges. The edit holds
that image, then eases into a 4.4% crop for the finish. The reference image
was used only to judge the result.

### Check a single V2 frame

    mkdir -p frames
    bash compile
    OMP_NUM_THREADS=9 ./render 1080 14 191

This produces frames/191.ppm with 14 ambient visibility rays per eligible
pixel. For other frame numbers, use the zero-based index. The shutter pass
is configured for 1080 × 1920.
