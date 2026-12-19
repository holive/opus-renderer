# Guia técnico de reconstrução e renderização

[Voltar ao projeto](../README.md)

## Como conferir o resultado

1. Abra `comparacao_ref_01.png`. Compare a foto, o clay e a sobreposição de 50%. Confira se as quinas, a bancada e os vãos coincidem.
2. Veja `prancha.png` para conferir a frente, os dois lados e um detalhe. Procure peças soltas, sobreposições e folgas inesperadas.
3. Abra `ambiente.glb` no [Scout Web](../scout/README.md#public-viewer) para mover a câmera e salvar novos enquadramentos.
4. Para revisar a geometria, edite `ambiente.pipe`. Guarde o `projeto.json` com as referências e o script que ele indica. O arquivo `solidos.json` reúne as verificações de cada peça.

## Como reproduzir localmente

O ChatGPT interpreta a foto, escreve o modelo em `.pipe` e configura as câmeras em `projeto.json`. O comando `review.py` recebe esses arquivos já preparados. Ele usa `bob eval` exclusivamente para gerar e verificar a geometria. O [passe em clay](../geometry/clay.cpp) traça raios com Embree e realça as arestas. A revisão dispensa Blender e GPU.

### Testar a instalação

Siga o [guia de instalação para Linux x86-64](../geometry/README.md#reproduzir-a-cozinha). O comando abaixo usa a cozinha de demonstração incluída no repositório, diferente do exemplo fotográfico acima. Execute-o uma vez na raiz do projeto.

```bash
python3 geometry/review.py --demo --out projects/demo/bob
```

### Revisar um ambiente novo

Siga o [guia de modelagem](../geometry/README.md#novo-ambiente). Salve `projeto.json`, o script `.pipe` e as fotos em `projects/cozinha/`. Use o [JSON de exemplo](../geometry/exemplo-bob.json) e o [script de exemplo](../geometry/exemplo.pipe) como referência. Se tiver apenas uma foto, mantenha só a entrada dessa vista em `referencias` e confira os caminhos dos arquivos.

```bash
python3 geometry/review.py projects/cozinha/projeto.json --check
python3 geometry/review.py projects/cozinha/projeto.json --out projects/cozinha/r01
```

O primeiro comando confere o inventário das referências. O segundo gera o GLB, as imagens e o relatório dos sólidos. Após fazer ajustes, troque `r01` por `r02` para preservar a primeira revisão.

## Depois da aprovação do clay

O **V2** é o único motor de renderização final. Ele também usa Embree e acrescenta materiais, luz do dia, sombras suaves, reflexos e refração. Veja o [exemplo com luz do dia](bob-daylight.jpg) e a [versão de estúdio](bob-v2.jpg).

- [Renderizar o GLB com materiais e câmeras do projeto](../geometry/README.md#imagens-com-o-v2)
- [Ajustar a câmera com prévias progressivas no Scout local](../scout/README.md#local-v2-preview)
- [Abrir um projeto do Blender no visualizador offline](../scout/README.md#build-another-environment) e [importar os enquadramentos](../scout/README.md#bring-shots-into-blender)
- [Medir o desempenho](../geometry/README.md#desempenho) e [executar os testes de regressão](../geometry/README.md#compatibilidade-e-testes)

## Filme da cozinha

**Kitchen 02** · Vertical · 1080 × 1920 · 24 fps · 15 segundos

<img src="kitchen.png" width="320" alt="Cozinha montada com armários iluminados, portas de vidro e revestimento verde">

O filme usa a animação da cozinha original e o cache `k.bin` da raiz. Os projetos estáticos em `projects/` ficam separados. O arquivo Blender contém a geometria, as câmeras e a animação. Para reproduzir a iluminação e os materiais do filme, use o V2 pelos comandos abaixo.

### Gerar o filme

Use Linux x86-64, g++, OpenMP, Embree 4 (`libembree4.so.4`), FFmpeg com libx264 e AAC, Python 3 e Pillow. Reserve cerca de 3 GB de espaço de trabalho. O repositório já inclui a cena binária e a trilha sonora.

```bash
bash start.sh v2
python3 encode.py
```

O primeiro comando compila o V2 e gera os quadros PPM com o passe de obturador. O segundo salva o vídeo em MP4 e uma imagem em PNG na raiz do projeto. A imagem corresponde ao momento anterior à aproximação final da câmera.

### Conferir um quadro

```bash
mkdir -p frames
bash compile
OMP_NUM_THREADS=9 ./render 1080 14 191
```

O resultado é `frames/191.ppm`, com 14 raios de oclusão por pixel elegível. Os quadros 1 a 192 do Blender correspondem aos índices 000 a 191 do V2. O passe de obturador usa o movimento da câmera e dos grupos em 1080 × 1920. Após a montagem, o V2 gera uma imagem de 2160 × 3840 para preservar os detalhes na aproximação final de 4,4%.

### Editar a cena do filme

**O comando abaixo sobrescreve o arquivo `.blend` da cozinha e o cache `k.bin` na raiz do projeto.** Guarde uma cópia de alterações manuais. Edições feitas na interface do Blender não atualizam automaticamente o cache do V2. Para alterar a cena, edite `scene.py` e regenere os arquivos com Blender 4.3.2.

```bash
blender -b -P scene.py
```

Algumas luzes, reflexos e máscaras do filme usam coordenadas específicas desta cozinha. Se mover os armários ou as janelas, reveja esses cálculos em `render.cpp`. Para recriar a trilha `Score.wav`, use `score.py` com NumPy e SciPy.
