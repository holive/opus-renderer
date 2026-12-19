# De uma foto a uma cena 3D em clay com o ChatGPT

Anexe uma foto de um ambiente e peça ao ChatGPT que reconstrua a cena em 3D. Você recebe um **modelo editável** que pode explorar de outros ângulos. O acabamento *clay* usa um tom neutro para destacar volumes, juntas e profundidades.

## Uma foto, dois ângulos

A partir de [uma única fotografia de cozinha](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg), o ChatGPT modelou os armários, os eletrodomésticos e os objetos de bancada. As duas imagens abaixo mostram a mesma cena de 804 sólidos. Só a câmera mudou.

| Enquadramento da foto | Vista pela esquerda |
| --- | --- |
| [![Cozinha em clay no ângulo da foto, com a geladeira parcialmente visível](docs/clay-referencia.png)](docs/clay-referencia.png) | [![Vista lateral da mesma cozinha, com a geladeira inteira e a profundidade dos armários](docs/clay-lateral.png)](docs/clay-lateral.png) |

A foto mostra apenas parte da geladeira. Na vista lateral, a largura completa e a profundidade são estimativas. Uma segunda foto ou uma medida conhecida ajuda a conferir essas proporções. **Valide as medidas no local antes de usar o modelo para fabricação.**

## Como testar com sua foto

Use uma sessão do ChatGPT com acesso a este repositório e a um ambiente que possa executar os [programas necessários](geometry/README.md#reproduzir-a-cozinha). Anexe a foto, inclua as medidas que souber e envie este pedido.

> Leia o AGENTS.md e o guia de geometria deste repositório. Reconstrua o ambiente da foto em uma única cena 3D editável. Use Bob para modelar e Embree para gerar as vistas em clay. Ajuste a câmera ao enquadramento da foto, compare as duas imagens por sobreposição e corrija os desalinhamentos. Entregue o GLB, o arquivo .pipe, o projeto.json, a comparação e uma prancha com frente, esquerda, direita e um detalhe. Indique quais medidas e partes ocultas você estimou.

Para começar, uma vista geral basta. Se tiver mais referências do mesmo ambiente, envie também as outras fotos ou a planta. Para cada vista, o ChatGPT ajusta uma câmera no mesmo modelo.

## Como conferir o resultado

1. Abra `comparacao_ref_01.png`. Compare a foto, o clay e a sobreposição de 50%. Confira se as quinas, a bancada e os vãos coincidem.
2. Veja `prancha.png` para conferir a frente, os dois lados e um detalhe. Procure peças soltas, sobreposições e folgas inesperadas.
3. Abra `ambiente.glb` no [Scout Web](scout/README.md#public-viewer) para mover a câmera e salvar novos enquadramentos.
4. Para revisar a geometria, edite `ambiente.pipe`. Guarde o `projeto.json` com as referências e o script que ele indica. O arquivo `solidos.json` reúne as verificações de cada peça.

## Como reproduzir localmente

O ChatGPT interpreta a foto, escreve o modelo em `.pipe` e configura as câmeras em `projeto.json`. O comando `review.py` recebe esses arquivos já preparados. Ele usa `bob eval` exclusivamente para gerar e verificar a geometria. O [passe em clay](geometry/clay.cpp) traça raios com Embree e realça as arestas. A revisão dispensa Blender e GPU.

### Testar a instalação

Siga o [guia de instalação para Linux x86-64](geometry/README.md#reproduzir-a-cozinha). O comando abaixo usa a cozinha de demonstração incluída no repositório, diferente do exemplo fotográfico acima. Execute-o uma vez na raiz do projeto.

```bash
python3 geometry/review.py --demo --out projects/demo/bob
```

### Revisar um ambiente novo

Siga o [guia de modelagem](geometry/README.md#novo-ambiente). Salve `projeto.json`, o script `.pipe` e as fotos em `projects/cozinha/`. Use o [JSON de exemplo](geometry/exemplo-bob.json) e o [script de exemplo](geometry/exemplo.pipe) como referência. Se tiver apenas uma foto, mantenha só a entrada dessa vista em `referencias` e confira os caminhos dos arquivos.

```bash
python3 geometry/review.py projects/cozinha/projeto.json --check
python3 geometry/review.py projects/cozinha/projeto.json --out projects/cozinha/r01
```

O primeiro comando confere o inventário das referências. O segundo gera o GLB, as imagens e o relatório dos sólidos. Após fazer ajustes, troque `r01` por `r02` para preservar a primeira revisão.

## Depois da aprovação do clay

O **V2** é o único motor de renderização final. Ele também usa Embree e acrescenta materiais, luz do dia, sombras suaves, reflexos e refração. Veja o [exemplo com luz do dia](docs/bob-daylight.jpg) e a [versão de estúdio](docs/bob-v2.jpg).

- [Renderizar o GLB com materiais e câmeras do projeto](geometry/README.md#imagens-com-o-v2)
- [Ajustar a câmera com prévias progressivas no Scout local](scout/README.md#local-v2-preview)
- [Abrir um projeto do Blender no visualizador offline](scout/README.md#build-another-environment) e [importar os enquadramentos](scout/README.md#bring-shots-into-blender)
- [Medir o desempenho](geometry/README.md#desempenho) e [executar os testes de regressão](geometry/README.md#compatibilidade-e-testes)

## Filme da cozinha

<details>
<summary>Reproduzir ou editar a animação de demonstração do V2</summary>

**Kitchen 02** · Vertical · 1080 × 1920 · 24 fps · 15 segundos

<img src="docs/kitchen.png" width="320" alt="Cozinha montada com armários iluminados, portas de vidro e revestimento verde">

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

</details>
