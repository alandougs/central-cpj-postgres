# FP02 — controles e barra de progresso da fila

Pedido do operador em 30/10/2026: botões de controle e barra de progresso na fila, inclusive no cartão de processamento local concluído com transcrição pendente. Escopo: interface existente, preservando OS01, AZ01 e OC01; sem alterar API, estado persistido, extração, consentimento ou provedores.

A causa era a seleção de controles apenas para itens ativos, com erro ou cancelados, e da barra apenas para itens ativos/aguardando. O estado `concluido` com pendência ficava sem ambos.

Agora o cartão concluído oferece reprocessamento, seletor de OCR em PDFs e abertura da O.S., conforme as permissões existentes. Itens ativos podem ser cancelados; erros e cancelamentos continuam podendo ser reprocessados ou removidos da fila. O resumo oferece atualização manual e conta os itens com pendências. Não se oferece remoção de um item concluído, pois esse contrato não existe na API.

A barra apresenta o progresso publicado. Conclusão local recebe 100% explicitamente identificado como **local**, em amarelo quando há pendência; não se anuncia conclusão da transcrição. Sem percentual disponível, atividade em andamento usa indicação indeterminada. Erro/cancelamento preservam o último percentual conhecido. Barras encerradas não continuam animando. Etiquetas acessíveis informam valor e contexto; nomes de arquivo permanecem escapados.

Reprocessar um arquivo já concluído exige confirmação; os controles de alteração ficam bloqueados enquanto há um pedido em curso, inclusive após atualização automática da lista. Falhas reabilitam os controles e preservam o método escolhido. Abertura da O.S. e atualização continuam disponíveis conforme as permissões. Envio externo segue exclusivamente pelo fluxo de consentimento existente.

TDD: três testes iniciais falharam por ausência de barra acessível/controles; após a correção, **FP02 4/4 aprovados**, incluindo Edge com respostas sintéticas para reprocessamento RapidOCR, falha, cancelamento, atualização e navegação. Conferidos bloqueio de clique repetido, permissões, escape, barra indeterminada e viewport de 390px. Capturas fictícias: `%TEMP%/cpj-fp02-fila-desktop.png` e `%TEMP%/cpj-fp02-fila.png`.

Regressões dirigidas: **FP01 9/9, OS01 2/2, OC01 5/5 e AZ01 5/5**, todas pelo runner oficial em sandboxes. Total com FP02: **25 testes aprovados**. Sintaxe dos dois JavaScripts e do teste Python, além de `git diff --check` dos arquivos alterados, aprovados. Logs privados em `desenvolvimento-correcoes-as50/fp02-*.log`; cópia anterior e hashes em `fp02-antes/` nesse mesmo diretório ignorado.

A Central ativa entregou os dois JavaScripts e o CSS com HTTP 200 e hashes idênticos às fontes. Não foi necessário reiniciar o servidor ou acionar processamento de documentos reais. Atualizar a página carrega os novos controles.
