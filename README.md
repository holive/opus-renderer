# De uma foto a uma cena 3D em clay com o ChatGPT

Você pede ao ChatGPT para mostrar a cozinha de outro ângulo. Na nova imagem, a bancada ficou mais larga e uma gaveta sumiu. Como mudar só a câmera?

A ideia é **reconstruir o ambiente uma vez e usar a mesma cena 3D como referência para cada nova imagem**. Com os móveis modelados, você pode mover a câmera ou testar outro acabamento sem alterar as proporções e a posição das peças.

## Uma cozinha, dois ângulos

O ChatGPT reconstruiu esta cozinha a partir de [uma única foto](https://assets.rentsync.com/bleury1124_serra/panels/building-images/files/768/1727368042987_826_gorini_BB.jpg). Repare no nicho com o cesto ao lado do forno. A vista pela esquerda revela a profundidade do nicho e mantém o alinhamento das gavetas.

| Enquadramento da foto | Vista pela esquerda |
| --- | --- |
| [![Cozinha em clay no ângulo da foto, com a geladeira parcialmente visível](docs/clay-referencia.png)](docs/clay-referencia.png) | [![Vista lateral da mesma cozinha, com a geladeira inteira e a profundidade dos armários](docs/clay-lateral.png)](docs/clay-lateral.png) |

O acabamento neutro, chamado *clay*, facilita a conferência das formas. Como a geladeira aparece cortada na foto, a largura dela é uma estimativa. Confirme as medidas antes de fabricar.

## Como usar a cena para gerar imagens

Escolha o ângulo no [Scout](scout/README.md#public-viewer) e salve a vista em clay. Anexe essa vista ao ChatGPT como referência de geometria e a foto original como referência de materiais e iluminação.

> Gere uma imagem realista desta cozinha no ângulo da vista em clay. Mantenha a posição dos eletros, o nicho e as divisões das portas e gavetas. Troque apenas o acabamento dos armários superiores por carvalho claro.

Para uma imagem vertical, ajuste o enquadramento para 9:16 antes de salvar a vista. Para alargar o nicho, edite o modelo uma vez e gere os ângulos novamente. Assim, a alteração aparece em todas as vistas.

A imagem gerada pelo ChatGPT ainda pode variar. Compare-a com o clay. Quando precisar seguir a geometria diretamente, [renderize a própria cena com o V2](geometry/README.md#imagens-com-o-v2).

## Teste com sua foto

Em uma sessão do ChatGPT com acesso ao repositório e às [dependências instaladas](geometry/README.md#reproduzir-a-cozinha), anexe uma foto e envie este pedido.

> Leia o AGENTS.md e o guia de geometria. Reconstrua o ambiente da foto em uma cena 3D editável. Use Bob para a geometria e Embree para as vistas em clay. Confira o enquadramento por sobreposição e indique o que foi estimado. Entregue o GLB, o arquivo .pipe, o projeto.json, a comparação com a foto e uma prancha com quatro vistas.

[Guia técnico e comandos](docs/guia-tecnico.md) · [Conferência do modelo](docs/guia-tecnico.md#como-conferir-o-resultado) · [Materiais e iluminação](geometry/README.md#luz-e-qualidade)
