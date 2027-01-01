# Opus Renderer · Módulo de panoramas 360°

Registro de produto e engenharia · 1º de janeiro de 2027 · Base de testes [test/clay-360](https://github.com/holive/opus-renderer/tree/237e23d1290d70df766a39d931b83d772cf1b1fc)

**Objetivo.** Receber várias imagens de um mesmo ambiente, reconstruir uma cena 3D reutilizável e entregar um panorama fotorrealista navegável. O primeiro caso de uso é apresentar móveis planejados no contexto do cômodo, preservando a disposição e os detalhes que o cliente aprovou.

**Decisão de produto.** O clay 360° faz parte do fluxo. A validação agora deve medir a cobertura das referências, a fidelidade do ambiente e a qualidade do resultado final. A comparação entre gerar com e sem clay fica fora do escopo.

**Estado atual.** O protótipo exporta panoramas a partir de cenas 3D. A cozinha de demonstração já existia em 3D. Ainda falta executar o fluxo completo com imagens de um projeto real, renderização fotorrealista externa e upscale. Este documento registra o desenho do produto e preserva as instruções atuais de [AGENTS.md](../AGENTS.md).

## 1. Experiência de entrada

O usuário cria um projeto, identifica o cômodo e envia referências da mesma revisão. A interface proposta apresenta quatro posições para um cômodo retangular. A frente é a parede principal escolhida pelo usuário. Esquerda e direita são definidas olhando para a frente a partir do interior. Fundo é a parede oposta. Um pequeno esquema em planta ajuda a evitar inversões.

| Entrada | Uso |
| --- | --- |
| Frente, esquerda, direita e fundo | Registrar uma vista geral de cada lado. Permitir fotos adicionais e vistas diagonais que mostrem os encontros entre paredes. |
| Vista superior ou planta | Conferir profundidades, circulação e posição relativa dos móveis. Uma planta cotada ou uma medida conhecida ajuda a fixar a escala. |
| Detalhes e acabamentos | Mostrar frentes, divisões, puxadores, ferragens e materiais sem contar essas fotos como novas vistas gerais. |
| Outras paredes e áreas integradas | Acrescentar posições conforme a geometria do ambiente, inclusive sala, cozinha e varanda. |

**Proposta para o MVP.** Exigir uma resposta para cada posição. Distinguir uma parede vazia fotografada de uma direção sem referência. Na primeira, preservar o espaço vazio. Na segunda, registrar a escolha do usuário sobre completar aquela região. A obrigatoriedade de uma vista superior ainda está em aberto. O repositório aceita uma única vista geral para iniciar a modelagem, mas isso não garante cobertura de toda a esfera.

| Escolha para uma região sem referência | Comportamento proposto |
| --- | --- |
| Fiel ao projeto | Solicitar o ângulo ou a medida que falta quando a lacuna comprometer a entrega. Manter a prévia marcada como incompleta até resolver a dúvida. |
| Completar criativamente | Permitir ambientação apenas na região autorizada. Registrar o que foi acrescentado e mostrar a prévia antes da renderização final. |

Manter fixos os módulos documentados, suas divisões, eletrodomésticos e aberturas. Se as fotos mostrarem projetos incompatíveis, pedir que o usuário selecione a versão correta. Quatro arquivos podem ser quatro recortes da mesma parede. A verificação deve considerar o conteúdo e a sobreposição entre vistas.

## 2. Responsabilidades do módulo

```mermaid
flowchart TD
    A[Interface ou sistema externo] --> B[Referências e permissões]
    B --> C{Cobertura suficiente ou autorizada?}
    C -->|Não| D[Solicitar vista específica]
    D --> B
    C -->|Sim| E[Reconstruir e calibrar câmeras]
    E --> F[GLB e metadados]
    F --> G[Clay 360°]
    G --> H[Renderização fotorrealista]
    B -->|Imagens originais| H
    H --> I[Conferir geometria e continuidade]
    I --> J[Upscale esférico]
    J --> K[Armazenamento e visualizador]
```

1. **Entrada.** Separar vistas gerais, plantas, detalhes e acabamentos. Guardar os originais e vincular cada arquivo à revisão do projeto e às regiões que ele documenta.
2. **Reconstrução.** Hoje o agente interpreta as imagens, inventaria a mobília, escreve o modelo Bob em `.pipe` e configura as câmeras em `project.json`. O [exportador](../geometry/export_glb.py) recebe esse projeto preparado e produz `scene.glb`. A transformação de uma pasta de fotos em projeto editável ainda precisa ser orquestrada pelo serviço.
3. **Câmera e clay.** Escolher um ponto interno livre, conferir altura e direção inicial e renderizar uma esfera completa de 360° × 180° em formato equiretangular 2:1. A primeira câmera de referência pode ficar fora do cômodo ou junto de um móvel. Prever ajuste manual pelo usuário.
4. **Acabamento.** Se o fornecedor aceitar imagens como entrada, enviar o clay como guia espacial e as originais como referências de materiais, iluminação e objetos. Nesse fluxo, o clay é a imagem intermediária necessária. Não é preciso produzir uma segunda imagem realista local antes de chamar a API. Um fornecedor que aceite GLB pode ter outro contrato.
5. **Upscale e entrega.** Conferir a esfera antes de ampliar, executar o upscale em etapa independente e verificar novamente a emenda, o teto e o piso. Entregar um arquivo e uma prévia navegável. Manter o GLB para novos ângulos, revisões, tours e vídeos.

O [guia de modelagem](../geometry/modeling.txt), a [documentação de geometria](../geometry/README.md) e o [Scout](../scout/README.md) descrevem o fluxo existente. O renderizador V2 com materiais é uma opção local separada. O protótipo panorâmico usa Blender/Cycles diretamente, em uma única projeção esférica. A alternativa de renderizar e unir seis faces não foi necessária neste teste.

## 3. Contrato proposto para integração

Um plugin do ChatGPT ou outro sistema pode abrir uma tarefa assíncrona. Exemplo ilustrativo de entrada para um ambiente em que o usuário autorizou completar o fundo.

```json
{
  "project_id": "opus-001",
  "revision": 1,
  "views": [
    {"side": "front", "asset_id": "img-01"},
    {"side": "left", "asset_id": "img-02"},
    {"side": "right", "asset_id": "img-03"},
    {"side": "back", "missing": true, "allow_completion": true}
  ],
  "plan_id": "planta-01",
  "details": ["acabamento-01"],
  "camera": {"height_m": 1.55, "look_at": "front"},
  "clay_width_px": 4096,
  "final_width_px": 8192
}
```

Devolver um identificador da tarefa e permitir consultar etapa, pendências, falhas e resultados. Separar a conclusão do módulo 3D da conclusão do panorama final. Exemplo de resposta intermediária proposta.

```json
{
  "job_id": "job-001",
  "project_id": "opus-001",
  "revision": 1,
  "status": "clay_ready",
  "artifacts": {
    "model": "scene.glb",
    "clay": "clay360.png",
    "metadata": "scene.json"
  },
  "projection": "equirectangular",
  "size_px": [4096, 2048],
  "inferred_regions": ["back"]
}
```

Registrar posição, orientação, unidades, referências, permissões e regiões inferidas junto ao resultado. Mapas de profundidade e normais são extensões possíveis se o fornecedor os utilizar. Os exemplos de API, o manifesto e os mapas adicionais ainda não estão implementados.

A troca de fornecedor ou uma falha no upscale deve permitir retomar o trabalho a partir do último resultado válido. Uma mudança de posição exige gerar outro panorama. Girar o enquadramento a partir do mesmo ponto pode ser feito no visualizador.

## 4. Plugin do ChatGPT, acesso e armazenamento

O plugin é uma das interfaces do módulo. A proposta é expor ferramentas por um servidor MCP para criar projetos, receber referências, iniciar tarefas, acompanhar o processamento e recuperar resultados. A interface pode organizar os ângulos, oferecer as opções de preenchimento e exibir a prévia.

- **Autenticação do usuário.** Usar OAuth 2.1 quando houver contas ou dados privados. Validar no servidor se a pessoa pode acessar o projeto e seus arquivos.
- **Credenciais dos fornecedores.** Manter chaves de renderização, upscale e armazenamento em um gerenciador de segredos do backend. Não incluí-las em prompts, no código da interface, no repositório ou nas respostas das ferramentas.
- **Arquivos.** Usar armazenamento privado, por exemplo S3, Cloudflare R2 ou Supabase Storage. Usar identificadores de arquivo e links temporários para transferências autorizadas. Definir retenção, exclusão e quais originais podem sair para cada serviço.
- **Processamento.** Executar Blender e os demais trabalhos demorados em processos separados da conversa. Guardar a etapa e evitar cobranças duplicadas em novas tentativas.

Referências técnicas da OpenAI · [Arquitetura de plugins](https://developers.openai.com/plugins/concepts/plugins/) · [Servidor MCP](https://developers.openai.com/plugins/concepts/mcp-server/) · [Autenticação](https://developers.openai.com/plugins/build/auth)

## 5. Resolução e qualidade

| Etapa | Referência de trabalho |
| --- | --- |
| Clay de teste | 2048 × 1024 ou 3072 × 1536, já renderizados na demonstração. |
| Clay para integração | 4096 × 2048 como configuração inicial proposta. |
| Render fotorrealista | Exemplo de 3840 × 1920, se aceito pelo modelo de edição escolhido. Conferir dimensões reais e projeção após a chamada. |
| Entrega ampliada | Meta de 8192 × 4096 para visualização 360°. Validar no dispositivo de destino. |

No chat, pode-se pedir uma imagem panorâmica em alta resolução. Para um serviço repetível, preferir uma API que permita configurar dimensões, qualidade e múltiplas referências. Na conversa foi considerado o exemplo `gpt-image-2.6-sunburst`, `size=3840x1920` e `quality=max`. É uma opção a conferir na [referência da API de edição](https://developers.openai.com/api/reference/resources/images/methods/edit), sem compromisso com um modelo específico. A proporção 2:1 por si só não garante continuidade esférica.

## 6. Evidências da branch de teste

A cozinha foi gerada pelo [script de referência](../geometry/fixtures/kitchen_reference.py). A imagem frontal é outra renderização da mesma geometria, não uma foto usada para reconstruí-la. O [script de ambientação](../geometry/fixtures/living.py) adicionou a parede posterior, uma ilha de 2,20 × 0,92 m com três pendentes, sofá de 2,46 m voltado para a TV de aproximadamente 75 polegadas, painel ripado, rack, soundbar, tapete e mesas. A passagem entre ilha e sofá ficou em cerca de 1,15 m. A parede posterior é um exemplo concreto de região completada por decisão de projeto.

| Resultado da sessão | O que demonstra |
| --- | --- |
| `Kitchen-Clay-360.png` · 2048 × 1024 | Primeiro panorama da cozinha, com abertura posterior visível. |
| `Sala-360.png` · 2048 × 1024 | Cozinha mobiliada e sala vistas da passagem lateral a 1,53 m de altura. |
| `Cozinha-Frontal.png` · 1920 × 1200 | Perspectiva frontal dos planejados, com a ilha em primeiro plano. |
| `Cozinha-360-Frontal.png` · 3072 × 1536 | Panorama a partir da posição da câmera frontal, a 1,54 m de altura. |

Os nomes identificam arquivos da sessão. As imagens não estão incluídas neste commit. Houve também um teste de importação de GLB simples com câmera nomeada. O teste mobiliado partiu de um arquivo Blender.

**Comparação de projeção.** No quadro 192, com a câmera em `(-0.19, -3.54, 1.54)` metros, a vista frontal apontou para +Y, com lente de 15,4 mm, sensor horizontal de 36 mm e deslocamento vertical de −0,045. A reprojeção da esfera para esse enquadramento foi comparada à frontal em 960 × 600. Dos 24.775 pixels de contorno forte da frontal, 96,3% tinham um contorno correspondente a até três pixels. A medição foi pontual e avalia a consistência entre duas projeções do mesmo modelo. Não mede a precisão da reconstrução de fotos reais, nem a qualidade de um gerador externo.

### Reproduzir os panoramas

Executar em Bash na raiz do repositório com Blender 4.3.2, versão usada no teste. A pasta temporária evita sobrescrever o modelo do usuário ou o cache da cozinha. O [exportador experimental](../geometry/clay360.py) usa oclusão ambiente e sombreamento direcional, nivela o horizonte e exige um nome de saída novo.

```bash
root="$PWD"
work="$(mktemp -d)"
echo "$work"
(
  cd "$work" || exit 1
  blender -b --factory-startup --python-exit-code 1 \
    -P "$root/geometry/fixtures/kitchen_reference.py"
)
blender -b "$work/Kitchen.blend" --python-exit-code 1 \
  -P geometry/fixtures/living.py -P geometry/clay360.py -- \
  - "$work/Sala-360.png" --camera Living --frame 192 --width 2048 --samples 24
blender -b "$work/Kitchen.blend" --python-exit-code 1 \
  -P geometry/fixtures/living.py -P geometry/clay360.py -- \
  - "$work/Cozinha-360-Frontal.png" --camera Living --frame 192 \
  --position -0.19 -3.54 1.54 --width 3072 --samples 16
```

Para outro projeto, usar um GLB preparado e escolher uma câmera interna adequada. A opção `--position` usa coordenadas do Blender, em metros e com Z para cima. O exemplo pressupõe que a câmera indicada exista no arquivo.

```bash
blender -b --factory-startup --python-exit-code 1 \
  -P geometry/clay360.py -- scene.glb clay360.png \
  --camera CAM_REF_01 --width 4096 --samples 32
```

## 7. Próxima validação e decisões pendentes

A avaliação independente com Astra 6.3 High destacou dois riscos principais. Uma área estimada pode parecer tão confiável quanto uma observada. Além disso, o serviço externo pode modificar a marcenaria mesmo recebendo geometria correta.

1. Selecionar um projeto real de Promob ou equivalente com modelo original disponível para conferência. Reservar esse modelo e um panorama verdadeiro do ponto escolhido fora das entradas de reconstrução.
2. Preparar quatro vistas identificadas e, quando possível, vistas diagonais sobrepostas, totalizando seis a oito referências. Repetir o teste omitindo uma parede para conferir os dois comportamentos de preenchimento.
3. Renderizar com o mesmo fornecedor e as mesmas referências, primeiro com clay do modelo conhecido e depois com clay da reconstrução. Usar o mesmo ponto físico e orientação nas duas cenas. Fazer três tentativas por condição antes do upscale.
4. Se o erro ocorrer com o modelo conhecido, examinar o gerador e a forma de enviar as referências. Se aparecer apenas na reconstrução, revisar cobertura, escala, câmeras e geometria.
5. Conferir o resultado em um visualizador esférico antes e depois de ampliar. Registrar tempo humano, duração de cada etapa, tentativas, custo por panorama aprovado e taxa de aprovação.

**Critérios iniciais propostos.** Nenhuma abertura ou módulo crítico documentado adicionado, omitido ou deslocado de forma incompatível. Pelo menos nove de dez marcos definidos antes do teste a até 2° da direção correta. Sem descontinuidade visível na emenda, no teto ou no piso. Inspecionar também vidro, reflexos, puxadores, gavetas e materiais. Esses limites ainda precisam de validação com projetos reais.

**Decisões em aberto.** Quando exigir planta ou vista superior, como aprovar a câmera e as inferências, quais serviços usar para renderização, armazenamento e upscale, qual custo e prazo aceitar e onde oferecer a navegação 360° entre plugin, Scout e visualizador externo. A integração ao Scout e os tours com múltiplos pontos permanecem opções futuras.
