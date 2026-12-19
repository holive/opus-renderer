# Opus 3D · Geometria com Bob

Para começar, anexe as referências do mesmo ambiente e peça ao agente que leia [Opus-Geometria.txt](Opus-Geometria.txt) na branch de trabalho. O agente interpreta as imagens, modela as peças em Bob e calibra as câmeras. O programa confere sólidos e gera as vistas a partir desse modelo. Uma única foto permite começar, com incertezas explícitas sobre o que ela não mostra.

![Cozinha 01 em clay com Bob e Embree](cozinha-bob.jpg)

## Reproduzir a cozinha

Use Linux x86-64, Python 3.10 ou superior, NumPy, Pillow, GCC com OpenMP, Embree 4 (libembree4.so.4), ImageMagick, Bash e Fontconfig. A compilação do passe em clay acontece na pasta temporária. Não exige monitor, GPU ou Blender. Execute na raiz. Use a versão testada de [Bob](https://github.com/Bndrwe/bob/tree/4ce71b69ac513e14a93a383d2e23d03ce86464af) no PATH ou defina BOB.

```bash
mkdir -p projects/tools
curl -fsSL https://raw.githubusercontent.com/Bndrwe/bob/4ce71b69ac513e14a93a383d2e23d03ce86464af/dist/bob-linux-x86_64 -o projects/tools/bob
echo '314380055aa57f208f1f69f9098f605eff965af716105d1780739c238f95b9fc  projects/tools/bob' | sha256sum -c - && chmod +x projects/tools/bob
export BOB="$PWD/projects/tools/bob"
python3 geometry/review.py --demo --out projects/demo/bob
```

A [cena de teste](demo/cozinha.pipe) reproduz a pose final da V1. Cada sufixo numérico identifica a peça no cache original. Há 2.097 objetos visíveis, incluindo 672 caixas. Folhas, vasos, tubos e peças de revolução têm aproximações de forma ou fechamento. A prancha preserva os quatro [enquadramentos](demo/cameras.json) do [exemplo em Workbench](cozinha-clay.jpg). A iluminação do clay é própria do passe em Embree.

## Novo ambiente

1. Em `projects/<ambiente>/`, preserve os originais. Copie [exemplo-bob.json](exemplo-bob.json) como `projeto.json` e use [exemplo.pipe](exemplo.pipe) como ponto de partida. Os caminhos partem do JSON. O Git ignora a pasta de projetos.
2. Classifique cada arquivo como `vista`, `planta`, `detalhe` ou `acabamento`. Cada vista e cada planta precisa de uma câmera exclusiva. Detalhes e acabamentos ficam no inventário. Para a comparação, use PNG, JPEG ou WebP com pixels quadrados. Preserve o PDF original e exporte a área útil em PNG, incluindo as cotas.
3. Escreva um único script estático e autocontido em metros, com Z para cima. Consulte `"$BOB" spec`. Dê um nome único a cada sólido e prefixe auxiliares com `_`. Use nomes curtos de módulo e peça. Reserve `Glazing` para o Scout. Liste em `vidros` só os nomes das lâminas que devem desaparecer na prancha. As comparações mantêm todas as peças.
4. Defina as câmeras no JSON. `eye` e `target` usam coordenadas globais em metros. Escolha `lens` em mm com sensor horizontal de 36 mm ou `ortho` com a largura visível em metros. `shift` desloca o centro do recorte para a direita e para cima em frações da largura. `near` corta em metros ao longo do eixo óptico. Para uma planta, use ortográfica vertical de cima para baixo e ajuste `near` para atravessar o teto. O vetor `up` orienta o topo da imagem e permite girar a planta.
5. Prepare CAM_FRENTE (2004 × 1002), CAM_ESQUERDA, CAM_DIREITA e CAM_DETALHE (1000 × 752). Use CAM_REF_01, CAM_REF_02 etc. para as perspectivas de referência e CAM_PLANTA_01 etc. para as plantas. Cada comparação herda a proporção do original.
6. Execute o inventário e duas revisões em pastas distintas. Confira visualmente os alinhamentos, as medidas conhecidas e as áreas inferidas.

```bash
python3 geometry/review.py projects/sala/projeto.json --check
python3 geometry/review.py projects/sala/projeto.json --out projects/sala/r01
python3 geometry/review.py projects/sala/projeto.json --out projects/sala/r02
```

`--check` confere o inventário antes da modelagem. A revisão completa gera o script editável, `ambiente.glb`, `cameras.json`, `solidos.json`, quatro PNGs e `prancha.png`. Cada `comparacao_ref_*.png` ou `comparacao_planta_*.png` reúne original, clay e sobreposição de 50%. Preserve também o projeto.json e os anexos. A aprovação dos sólidos verifica fechamento e volume positivo. Ainda é necessário conferir interferências entre peças, folgas e medidas de fabricação.

O [Scout Web](../scout/README.md) abre o GLB localmente e reconhece o grupo de vidros. O formato glTF padrão não representa deslocamento de lente. O JSON mantém a calibração completa para o clay e para a exportação editável. O Scout ignora câmeras ortográficas e usa seus próprios valores iniciais de corte e deslocamento. A revisão usa somente a pose do quadro zero do Bob e ignora as luzes e a câmera do script.

## Compatibilidade e testes

Com Blender 4.3.2, acrescente `--save-blend` ao comando Bob para obter uma cópia estática editável com as câmeras e a primeira vista ativa. Os vidros selecionados recebem o material Vidro Scout. O script .pipe continua sendo a fonte para edições paramétricas. Usar [o inventário anterior](exemplo.json) com a chave `blend` mantém a revisão original, inclusive `frame` e `materiais_vidro`. Para reproduzir a cozinha anterior, use `--demo --legacy`. Workbench requer um contexto gráfico funcional.

```bash
python3 -m unittest discover -s geometry -v
# Comparação completa com Blender e com o carregador real do Scout (Node 22+)
(cd scout && npm ci)
OPUS_PARITY=1 python3 -m unittest discover -s geometry -v
```

A comparação completa recria a cena de referência de [fixtures](fixtures/kitchen_reference.py), confere os IDs visíveis e as seis extremidades das 672 caixas com tolerância de 0,01 mm. Para cada câmera, exige que mais de 90% das bordas fortes do Workbench tenham correspondência em até três pixels no clay e mais de 85% no sentido inverso. O teste desloca a imagem 12 pixels para verificar a sensibilidade. Os limites comparam contornos, sem exigir iluminação idêntica. A suíte também reabre a cópia .blend do armário, confere o recorte da planta e testa o vidro e as sobreposições.

O GLB é uma cena estática. A geração de k.bin, a animação e os materiais do filme usam o V2 na raiz. Executar `bash start.sh` produz a cozinha original.
