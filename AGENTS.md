# Opus 3D

Quando a tarefa for criar ou revisar geometria a partir de fotos, renders, prints ou planta, leia [geometry/Opus-Geometria.txt](geometry/Opus-Geometria.txt) e [geometry/README.md](geometry/README.md). Aplique o fluxo ao conjunto de anexos da sessão. Prepare o inventário, o .pipe e as câmeras no projeto.json para novos ambientes com Bob. Preserve o fluxo .blend para projetos antigos. O usuário pode enviar uma única imagem. Nesse caso, sinalize a limitação e siga em frente.

A entrega padrão dessa etapa inclui a fonte editável e o GLB com a prancha em clay e as comparações. Trate as referências do cliente como arquivos de projeto locais em `projects/`. O exemplo de cozinha V1 serve para testar a prancha. Use-o como geometria apenas quando a tarefa pedir essa cozinha.

Para o filme da cozinha, preserve V1 como padrão e V7 como opção para imagens estáticas. Os renderizadores têm dados específicos dessa cena. Não rode o gerador da cozinha sobre uma reconstrução nova.

Para seleção de câmeras no navegador, consulte [scout/README.md](scout/README.md). Use o GLB do Bob no Scout Web ou entregue o HTML autônomo gerado com o .blend correto. Ao receber o JSON do Scout, use o modelo de origem correspondente e importe as câmeras em uma cópia nova. Para imagens estáticas da cozinha original, use o modo V1 do Scout.
