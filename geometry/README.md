# Opus 3D · Geometria

## Para começar uma sessão

Anexe os renders do mesmo ambiente em ângulos diferentes. Fotos, prints, planta baixa e medidas conhecidas também ajudam. Cole esta instrução em uma sessão com acesso ao repositório privado.

> Abra holive/opus-renderer na branch master e execute geometry/Opus-Geometria.txt com estes anexos. Modele o ambiente no Blender e entregue o .blend, a prancha de quatro vistas em clay e as comparações. Pare antes dos materiais finais.

Se a sessão não tiver acesso ao GitHub, anexe o [prompt completo](Opus-Geometria.txt) junto das imagens. Uma perspectiva já permite começar. Quando faltar evidência de profundidade, o agente aponta qual vista ajudaria e prossegue com hipóteses explícitas.

![Prancha da cozinha V1. Frente, esquerda, direita e encontro da bancada com a cristaleira.](cozinha-clay.jpg)

O exemplo acima usa a cozinha V1 existente. O agente interpreta as imagens, constrói o modelo comum e calibra as câmeras no Blender. A ferramenta de revisão recebe o modelo pronto, gera as vistas e monta as comparações. A ferramenta sozinha não deduz a geometria a partir de pixels.

## Como reproduzir o exemplo

Use Linux, Blender 4.3.2, Python 3, Bash, ImageMagick e Fontconfig com uma fonte sem serifa, preferencialmente Inter. Workbench requer um contexto gráfico funcional. Execute na raiz.

```bash
python3 geometry/review.py --demo
```

O exemplo recompila a cena V1 em uma pasta temporária, usa o quadro 360 e grava a prancha e os quatro PNGs em `projects/demo/revisao/`. Não exige Embree nem renderiza o filme. A variável BLENDER permite indicar outro executável. Para repetir, use uma pasta livre com `--out projects/demo/revisao-02`.

## Para o agente que está modelando

1. Organize o trabalho em `projects/<ambiente>/`, ignorado pelo Git. Mantenha os originais. Prepare o [inventário](exemplo.json) e salve como `projeto.json`. Caminhos de entrada são relativos ao JSON. As fotos do cliente e as comparações ficam fora do código publicado.
2. Classifique os anexos. Só um ângulo geral independente conta como `vista`. Para a comparação automática use PNG, JPEG ou WebP com pixels quadrados. Se houver PDF, mantenha o original e exporte a área útil da planta em PNG preservando cotas e proporções. Registre medidas e conflitos na nota do projeto.
3. Construa uma única cena conforme o [prompt](Opus-Geometria.txt). Salve o .blend com as câmeras abaixo. O script usa a cena ativa no quadro salvo, ou no inteiro opcional `frame`. As comparações usam esse mesmo estado. Confira variações de abertura de portas em revisões separadas, se necessário.
4. Execute a conferência. Cada nova versão usa uma pasta de saída vazia. A opção `--check` confere o inventário e a existência dos anexos antes de modelar. A execução completa também valida as câmeras e exige o .blend pronto.
5. Abra os resultados, compare os alinhamentos e volte ao modelo para corrigir divergências. Refaça a prancha com o .blend de entrega. O script não altera o arquivo de origem.

| Tipo no JSON | Câmera no .blend | Conferência |
| --- | --- | --- |
| vista | CAM_REF_01, CAM_REF_02 etc. | Mesma perspectiva e proporção de cada render ou foto |
| planta | CAM_PLANTA_01 etc. | Ortográfica superior com o mesmo recorte e rotação da planta. Ajuste Clip Start para cortar o teto |
| detalhe | Dispensada | Conferência visual da peça, perfil ou junção pelo agente |
| acabamento | Dispensada | Material para uma etapa posterior |

Reserve CAM_FRENTE para o quadro superior 2:1 e CAM_ESQUERDA, CAM_DIREITA e CAM_DETALHE para as vistas inferiores próximas de 4:3. Escolha posições próprias do ambiente. As quatro câmeras são independentes das câmeras de referência. A prancha continua com quatro imagens para qualquer quantidade de anexos.

O campo `ambiente` é o título curto e `detalhe` nomeia o close. Omita `materiais_vidro` para manter todos os vidros visíveis. Para ocultar apenas os painéis durante a prancha, dê às lâminas um material exclusivo e liste seu nome exato. As comparações mantêm todas as peças. O modo sólido pode mostrar vidros como opacos.

```bash
python3 geometry/review.py projects/sala/projeto.json --check
python3 geometry/review.py projects/sala/projeto.json --out projects/sala/r01
python3 geometry/review.py projects/sala/projeto.json --out projects/sala/r02
```

`prancha.png` reúne as quatro vistas. Cada `comparacao_ref_*.png` ou `comparacao_planta_*.png` mostra, da esquerda para a direita, o original, o clay e uma sobreposição de 50%. Os números seguem a ordem do inventário dentro de cada tipo. A sobreposição serve para inspeção visual. A coincidência em uma câmera não comprova medidas ocultas.

## Depois da aprovação

Preserve o .blend e o script do ambiente. A cozinha V1 é o caminho rápido para o filme original. A integração de uma cena diferente exige exportar seus dados e ajustar os materiais e luzes do renderizador. Executar `bash start.sh` gera a cozinha V1, mesmo que exista outro .blend na pasta do projeto.
