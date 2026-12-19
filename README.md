# Opus 3D

O Opus transforma referências de interiores em um modelo editável, uma prancha para conferir a geometria e imagens com materiais e iluminação. **O V2 é o único motor de renderização final do projeto.** Ele usa o Embree para traçar raios na CPU.

| Etapa | Ferramenta | Resultado |
| --- | --- | --- |
| Modelagem | [Bob](geometry/README.md) | O comando `bob eval` avalia o script `.pipe`, verifica os sólidos e gera a geometria do GLB. |
| Conferência | [Passe em clay com Embree](geometry/clay.cpp) | Vistas neutras com oclusão de contato e realce de arestas para conferir portas, frestas e alinhamentos. |
| Enquadramento opcional | [Opus Scout](scout/README.md) | Escolha de câmeras no navegador e exportação em JSON. |
| Imagem final | [Opus Renderer V2](geometry/README.md#imagens-com-o-v2) | PNGs com materiais, sombras suaves, reflexos, refração no vidro e luz rebatida aproximada. |

**Use o Bob exclusivamente para geometria.** O fluxo do Opus não usa `bob render` nem `bob eval --render`. As imagens estáticas de projetos novos dispensam o Blender. O [filme da cozinha](#filme-da-cozinha) tem cena e animação próprias.

## Teste rápido com a cozinha

Configure o [Bob e as dependências para Linux x86-64](geometry/README.md#reproduzir-a-cozinha). Execute na raiz do repositório, com pastas de saída novas. Se já gerou a prancha ao seguir o guia de instalação, execute apenas o segundo comando.

```bash
python3 geometry/review.py --demo --out projects/demo/bob
python3 geometry/render_v2.py projects/demo/bob/ambiente.glb --materials geometry/demo/finishes.json --out projects/demo/v2
```

O primeiro comando gera o modelo e a prancha em `projects/demo/bob/prancha.png`. O segundo usa as quatro câmeras do GLB e salva os PNGs e o `manifest.json` em `projects/demo/v2/`.

| Conferência em clay com Embree | Imagem final com V2 |
| --- | --- |
| [![Prancha com quatro vistas da cozinha](geometry/cozinha-bob.jpg)](geometry/cozinha-bob.jpg) | [![Vista lateral da cozinha com luz do dia](docs/bob-daylight.jpg)](docs/bob-daylight.jpg) |

## Novo ambiente

Comece com fotos ou renders do mesmo ambiente e, se houver, a planta baixa. Uma única vista também serve. Registre as medidas e partes ocultas que precisaram ser estimadas.

[Guia de modelagem](geometry/README.md#novo-ambiente) · [Instruções para uma sessão nova](geometry/Opus-Geometria.txt)

> Leia geometry/Opus-Geometria.txt no repositório holive/opus-renderer e reconstrua o ambiente dos anexos. Use Bob para a geometria e Embree para a revisão em clay. Entregue o .pipe editável, o projeto.json, o GLB, a prancha e as comparações com as referências.

A prancha mostra frente, dois lados e um detalhe construtivo. Depois de aprovar a geometria, renderize o `ambiente.glb` da revisão. Por exemplo, para a segunda revisão de uma sala, execute

```bash
python3 geometry/render_v2.py projects/sala/r02/ambiente.glb --out projects/sala/v2
```

- Sem `--materials`, o V2 usa os materiais do GLB. Para personalizá-los, crie uma [paleta do ambiente](geometry/README.md#acabamentos). A paleta da demonstração depende dos nomes das peças daquela cozinha.
- O modo padrão `realistic` simula luz do dia. Ajuste a direção com `--daylight X Y Z` ou use `--quality studio` para reproduzir a [iluminação de estúdio](docs/bob-v2.jpg).
- Para testar uma câmera rapidamente, acrescente `--shot 2 --size 640 --samples 4`. Para usar as câmeras escolhidas no Scout, acrescente `--scout Opus-Cameras.json` e use o mesmo GLB que gerou esse JSON.

## Escolha de câmeras no Scout

O [Scout Web](scout/README.md#public-viewer) abre um GLB localmente e permite exportar os enquadramentos. Para ver os materiais enquanto ajusta a câmera, use o [Scout local com V2](scout/README.md#local-v2-preview). Depois do teste rápido, execute

```bash
(cd scout && npm ci && node web/pack.mjs)
python3 geometry/preview_v2.py projects/demo/bob/ambiente.glb --materials geometry/demo/finishes.json
```

Abra o endereço impresso no terminal no mesmo computador. Ao mover a câmera, você vê o modelo em clay no navegador. Quando a câmera para, o V2 mostra uma prévia de 440 px e depois uma imagem de 1280 px no lado maior. Use Ctrl+C para encerrar.

Para projetos existentes em Blender, o Scout também gera um [HTML autônomo](scout/README.md#build-another-environment) e [importa as câmeras em uma cópia do projeto](scout/README.md#bring-shots-into-blender).

## Desempenho e testes

O Opus reutiliza os executáveis de clay e V2. O V2 prepara a geometria uma vez por lote de câmeras ou sessão local do Scout. Veja como [medir o desempenho](geometry/README.md#desempenho) e [executar os testes de regressão](geometry/README.md#compatibilidade-e-testes).

## Filme da cozinha

**Kitchen 02** · Vertical · 1080 × 1920 · 24 fps · 15 segundos

<img src="docs/kitchen.png" width="320" alt="Cozinha montada com armários iluminados, portas de vidro e revestimento verde">

O filme usa a animação da cozinha original e o cache `k.bin` da raiz. Os projetos estáticos em `projects/` ficam separados. O arquivo Blender contém a geometria, as câmeras e a animação. Para reproduzir a iluminação e os materiais do filme, use o V2 pelos comandos abaixo.

### Gerar o filme

Use Linux x86-64, g++, OpenMP, Embree 4 (`libembree4.so.4`), FFmpeg com libx264 e AAC, Python 3 e Pillow. Reserve cerca de 3 GB de espaço de trabalho. O repositório já inclui a cena binária e a trilha sonora.

```bash
bash start.sh v2
python3 encode.py
```

O primeiro comando compila o V2 e gera os quadros PPM com o passe de obturador. O segundo produz `Opus-Kitchen-V2.mp4` e `Opus-Kitchen-V2.png`. A imagem corresponde ao momento anterior à aproximação final da câmera.

### Conferir um quadro

```bash
mkdir -p frames
bash compile
OMP_NUM_THREADS=9 ./render 1080 14 191
```

O resultado é `frames/191.ppm`, com 14 raios de oclusão por pixel elegível. Os quadros 1 a 192 do Blender correspondem aos índices 000 a 191 do V2. O passe de obturador usa o movimento da câmera e dos grupos em 1080 × 1920. Após a montagem, o V2 gera uma imagem de 2160 × 3840 para preservar os detalhes na aproximação final de 4,4%.

### Editar a cena do filme

**O comando abaixo sobrescreve `Opus-Kitchen.blend` e `k.bin`.** Guarde uma cópia de alterações manuais. Edições feitas na interface do Blender não atualizam automaticamente o cache do V2. Para alterar a cena, edite `scene.py` e regenere os arquivos com Blender 4.3.2.

```bash
blender -b -P scene.py
```

Algumas luzes, reflexos e máscaras do filme usam coordenadas específicas desta cozinha. Se mover os armários ou as janelas, reveja esses cálculos em `render.cpp`. Para recriar a trilha `Score.wav`, use `score.py` com NumPy e SciPy.
