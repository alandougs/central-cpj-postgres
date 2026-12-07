---
description: Executa o pipeline completo do IP - caso, processamento, análise, relatório e DOCX - de forma automática, sem paradas para aprovação
argument-hint: <ID do caso> [caminho do PDF/MD] [observações]
---

> **Antes de executar:** leia `MEMORIA.md` na raiz do workspace — entrada comum de todos os agentes — e as fontes vivas ali indicadas, em especial `AGENTS.md` (regras obrigatórias e sigilo) e `calibracao/licoes-aprendidas.md`. As regras vigentes prevalecem sobre este procedimento.

Execute o pipeline completo para: $ARGUMENTS

Sequência **automática até o relatório pronto e a baixa na fila** (regra 29 de AGENTS.md, determinação do investigador de 20/11/2026): não pare para pedir confirmação entre as etapas. Só interrompa nos impedimentos das regras: O.S. reservada a outro agente ou já com relatório, autos ausentes, ou bloqueio de sigilo/provedor; nesses casos, `liberar ... --motivo` e avise.
0. Reserve a O.S.: `python ferramentas\fila-os.py listar` e `python ferramentas\fila-os.py assumir <nº> --agente <nome-da-sessão>`. Se a O.S. estiver `em_andamento` com outro agente ou já tiver relatório (`concluida`/`com_relatorio`), pare e avise; só refaça com pedido expresso (`--forcar`). Em trabalhos longos, `renovar` a cada etapa.
1. `/novo-caso` (se o caso não existir) e cópia do arquivo para `00-originais`.
2. `/processar-ip` → registre o diagnóstico e siga; faça a transcrição visual das páginas sem OCR ou com confiança baixa sem pedir confirmação.
3. `/analisar-ip` → registre o resumo (modalidade, caminho do dinheiro, lacunas) em `02-analise\` e siga. Tire os dados do cabeçalho (O.S., número CNJ do processo, delegado e gênero, escrivão) dos autos; o que faltar vai no relatório como marcador em vermelho (`[PESQUISAR: ...]`, `[INSERIR QUALIFICAÇÃO: ...]`) e em `DADOS FALTANTES — PROVIDENCIAR (OPERADOR)`. Diligências próprias do investigador entram na revisão dele no Word.
4. `/relatorio-ip` → gate `conferir_minuta.py --modo entrega` (zero `BLOQUEIA`), revisão e DOCX.
5. Rode `fila-os.py concluir <nº> --agente <nome> --docx "<caminho do DOCX em casos\<ID>\03-relatorios>"`. **Pasta única:** não copie o DOCX nem os autos para a pasta da O.S.; o relatório fica só em `03-relatorios` (se parar antes, `liberar ... --motivo`).
6. Lembre: após revisar no Word e entregar, `/entregar <ID>` e `/calibrar <ID>`.

## Esquema de agentes

Detalha as regras 23 e 27 de `AGENTS.md` para qualquer cliente (Claude, Codex/GPT, Gemini/Antigravity, Cline). Quem recebe o pedido é o **coordenador** e também o **redator único**: delimita, distribui, confere o que volta, redige e responde pela entrega. Sem subagentes, as mesmas etapas correm em sequência no mesmo agente (seção 4 de `AGENTS.md`).

**Níveis de modelo, por função.** Vale a posição do modelo na linha do fornecedor, e não o nome comercial, que muda. No início da sessão, confira no seletor do cliente os modelos disponíveis e encaixe cada um no nível.

| Nível | Função no fluxo | Claude | Codex/GPT | Gemini/Antigravity |
|---|---|---|---|---|
| 1, o mais capaz | coordenação, redação, revisão independente, leitura visual de página | Fable ou Opus | Astra | o mais capaz disponível |
| 2, intermediário | extração por bloco | Sonnet | Sol | o intermediário disponível |
| 3, leve | tarefa mecânica, sem leitura de autos | Haiku | Terra ou Luna | o mais leve disponível |

Na linha GPT, a ordem de capacidade informada pelo operador em 04/12/2026 é Astra, Sol, Terra e Luna.

Dado crítico ilegível, dúvida de interpretação ou resultado inconsistente sobem de nível. O `analista-financeiro` não fixa modelo no contrato: o coordenador indica o nível 2 ao dispará-lo. As linhas de hipótese do ponto de mistura (regra 25) e os extratos de leitura difícil são conferidos pelo próprio coordenador, no nível 1, porque erro no caminho do dinheiro contamina o texto, o CSV e o fluxograma de uma vez. A tabela orienta a escolha quando o cliente permite escolher; não troca o modelo padrão, não ativa provedor nem autoriza chamada paga (regra 23).

**Escala pelo tamanho dos autos** (soma das páginas das transcrições do caso). Toda a transcrição é lida em qualquer faixa; o que muda é quem lê.

- **Até 100 páginas:** o coordenador lê a transcrição e faz a extração documental direto, sem blocos; é o mesmo piso do procedimento de análise, que só manda dividir acima de cerca de 100 páginas, e o custo de delegar não compensa. Havendo extrato, comprovante ou quebra, o `analista-financeiro` continua valendo. Gate e revisão independente continuam.
- **Acima de 100 e até 600 páginas:** blocos do tamanho previsto no procedimento de análise, com o corte na fronteira de uma peça, um `analista-documental` por bloco, todos disparados de uma vez. As páginas de extrato, comprovante e quebra vão também a um `analista-financeiro`.
- **Acima de 600 páginas:** a mesma divisão, com os blocos disparados em lotes. Cada lote é consolidado em arquivo próprio de `02-analise\` antes da consolidação final, para o coordenador não carregar todos os blocos de uma vez. Bloco que falhar é refeito; faixa que ainda assim ficar sem leitura entra no inventário como não lida e vai ao operador.

**Contexto de cada agente.** Contexto cheio custa mais e erra mais citação; por isso cada agente recebe só o que usa.

- Havendo blocos, o coordenador não carrega a transcrição inteira: lê a O.S. transcrita, os arquivos de `02-analise\` e as páginas que precisar conferir (`Grep` na transcrição ou `rag.py buscar --caso <ID>`).
- O briefing de cada executor é autossuficiente e mínimo: caso, arquivo e faixa de páginas, arquivo de saída e o que devolver. O executor segue a memória central, as lições aprendidas e o contrato do seu agente; não recebe procedimento de redação ou de revisão nem histórico da conversa.
- O executor grava os achados no arquivo e devolve ao coordenador só o caminho, até cinco linhas de síntese e as páginas pendentes. O detalhe fica no arquivo.
- O estado fica nos arquivos do caso, e não na conversa: ao fim de cada etapa, o que foi apurado está em `02-analise\` ou `03-relatorios\`, para outra sessão retomar dali.

**Leitura visual independente.** A dupla leitura das páginas a conferir ou pendentes (`dupla_leitura.py`) pede duas chamadas sem contexto compartilhado; a segunda leitura feita na mesma conversa tende a repetir a primeira. Quando o cliente tem subagentes, cada leitura vai a um subagente diferente, **no mesmo modelo de quem faz a análise** (determinação de 17/11/2026: mesmo modelo e executor, nunca outro provedor nem modelo menor). O primeiro leitor recebe o PNG da página e o segundo, a versão legível gerada por `dupla_leitura.py preparar` (`paginas_visao\_2a-leitura\`). Cada leitor grava só o seu arquivo de leitura, fora de `transcricoes_visuais\`, e não abre o do outro; quem grava a transcrição da página é o `dupla_leitura.py comparar`, com os dois arquivos em `--leitura-a` e `--leitura-b`.

**Folhas resolvidas antes da redação.** Citação de folha errada ou ausente é a causa mais comum de volta no gate. O extrator registra a página e a folha de cada dado da cronologia e dos dados críticos; para a qualificação das pessoas, a folha sai do mapa, pela página. Antes de redigir, o coordenador lê `02-analise\mapa-folhas-proposto.md` e os avisos que ele traz (página fora do mapa por folha ambígua, sem carimbo ou a conferir), e a seção `Mapa de folhas` da rastreabilidade sai dele. Na minuta, cada `(Fls. N)` vem do mapa conferido; se a folha anotada pelo extrator divergir do mapa, ou não estiver em nenhum dos dois, o coordenador olha o carimbo na imagem da página antes de citar. Folha nunca é calculada pela página.

**Laços e limites** (regra 27; aqui só o que ela não detalha):

- Antes de redigir, o coordenador confere na transcrição uma amostra dos dados críticos de cada bloco (valor, chave Pix, conta, CPF, CNPJ) e todas as linhas de hipótese do `fluxo-financeiro.csv`. A amostra mede a qualidade do extrator: bloco com erro é refeito em nível acima. Ela não substitui a conferência visual, na imagem, do dado crítico usado na conclusão, que o procedimento de análise exige.
- Cada volta do gate corrige todos os `BLOQUEIA` daquela rodada em uma só versão nova.
- O revisor recebe a minuta com o gate já sem `BLOQUEIA`. A segunda rodada volta ao mesmo revisor, retomado com o contexto da primeira quando o cliente permitir (senão, nova instância que lê a `revisao-vNN.md` anterior), e trata dos defeitos apontados na primeira e dos trechos que a correção alterou.

> **Esteira Completa 1-Clique (Central CPJ):** Na ficha do caso na Central, o botão **⚡ Esteira Completa 1-Clique** (ou endpoint `/api/casos/<id>/esteira`) dispara automaticamente as etapas 2 a 5 sequenciadas em background (OCR $\rightarrow$ RAG $\rightarrow$ Analista Documental $\rightarrow$ Analista Financeiro $\rightarrow$ Redação DOCX $\rightarrow$ Revisor Gauntlet) com checkpoints de retomada e barra de progresso.

Um lembrete por conversa: conferir se o uso desta conta é compatível com o sigilo do procedimento (art. 20 do CPP) e com as normas internas.