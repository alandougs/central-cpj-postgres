# FL01 — caminho do dinheiro da vítima, fluxograma obrigatório e qualificação a levantar (18/11/2026)

Origem: determinações expressas do investigador em 18/11/2026 (regras 25 e 26 do `AGENTS.md`). Coordenador: Claude-FL01, com executores em paralelo e duas revisões independentes. Sem dado de caso neste registro.

## Decisões do investigador

- Ponto de mistura: seguir a saída imediatamente posterior compatível, só pela parcela da vítima, como hipótese (seta tracejada).
- Fluxograma obrigatório, salvo justificativa (`fluxograma_dispensa:`, 20+ caracteres) quando os autos não trazem dado de movimentação.
- Vale daqui para frente; minutas já entregues não são refeitas.
- Qualificação a levantar: `[INSERIR QUALIFICAÇÃO: NOME]`, impresso em CAIXA ALTA, negrito e vermelho; o gate avisa e não bloqueia.
- Autorizado o ajuste das fixtures de testes antigos e o uso de vários agentes.

## Entregue

- `conferir_fluxo.py` (novo). Bloqueiam: `FLUXO_AUSENTE`, `FLUXO_ILEGIVEL`, `FLUXO_SEM_CAMADA`, `FLUXO_CATEGORIA_INVALIDA` (lista fechada: documentado, hipotese_compativel, devolucao), `FLUXO_SEM_ENCADEAMENTO`, `FLUXO_EXCEDE_PARCELA` (parcela acumulada recebida antes de cada repasse), `FLUXO_HIPOTESE_INVALIDA`. Avisam: `FLUXO_DISPENSADO`, `FLUXO_HIPOTESE`, `FLUXO_ORIGEM_NAO_VITIMA`.
- `conferir_minuta.py`: integra o módulo quando há ID ou `--fluxo` (CSV ao lado da minuta ou no caminho padrão do caso); `QUALIFICACAO_A_INSERIR` como REVISAR.
- `gerar_docx.py`: marcador de qualificação em vermelho/negrito/caixa alta; não gera DOCX sem figura quando o CSV traz movimentação ou está ilegível; PNG inexistente não deixa título órfão; figura própria "fluxo" embutida na minuta é aceita.
- `gerar_diagrama_financeiro.py`: categoria e valor lidos pelo `conferir_fluxo`; hipótese com seta tracejada, rótulo "(hipótese)", nó "(destino por hipótese)" e nota; separador pelo cabeçalho.
- Textos: `AGENTS.md` (regras 25 e 26, índice), lições aprendidas, `analista-financeiro.md`, `revisor-de-relatorio.md`.
- Fixtures ajustadas (dispensa justificada ou CSV fictício coerente): `teste_conferir_fls_mq02.py`, `teste_gate_conferencia_rv18.py`, `teste_gate_central_v05.py`, `teste_docx_opcoes_ts07.py`, `teste_core_e03.py`, `teste_fontes_os_rp33.py`.

## Evidências

- Testes novos: `teste_fluxo_vitima_fl01.py` 31/31, `teste_diagrama_hipotese_fl01.py` 14/14, `teste_docx_fluxograma_fl01.py` 8/8.
- RED: diagrama 12 de 14 falhavam antes da correção; DOCX 7 de 8. Sabotagens em cópia: 1ª revisão 19/22 pegas (lacunas cobertas depois); 2ª revisão todas as do FL01 pegas, salvo 3 lacunas, cobertas por 6 testes novos, cada um confirmado por sabotagem.
- 26 suítes que tocam gate, DOCX ou diagrama: verdes, salvo `teste_pipeline_fidelidade_mq14.py` (ver dependência).
- Figuras fictícias conferidas visualmente. Leitura (sem gravação) dos CSVs de três casos entregues em 17/11: seriam barrados por `FLUXO_SEM_CAMADA`.
- Falhas sem relação com a FL01 (sem menção aos códigos FL01 na saída; não comparadas com a versão anterior): `teste_astra_ast09_ui`, `teste_astra_ast17_e2e`, `teste_interface_astra_ag90`, `teste_rag_auto_limpeza_minutas_mq07`, `teste_fila_tarefas_rv14` (acentuação no console), `teste_concorrencia_claude` e `teste_consultas_claude` (impressão no console).

## Pendências (FL02)

- `teste_pipeline_fidelidade_mq14.py`, reservado à MQ14 (Claude-MQB, sessão inativa): 6 falhas por `FLUXO_AUSENTE`; `test_valor_que_nao_esta_nos_autos_bloqueia` passa pelo motivo errado. Correção: `fluxograma_dispensa:` na minuta fictícia e exigir `NAO_LOCALIZADO` nesse teste.
- Replicar as regras 25 e 26 em `skills/analise-ip-fraude/SKILL.md` e `skills/relatorio-ip-fraude/SKILL.md` e regenerar `portatil/` depois que a MQ14 liberar esses arquivos.
- Riscos residuais aceitos: homônimos são encadeados pelo nome do titular (o diagrama separa por banco/conta); crédito de terceiro na camada 1 só gera aviso; o diagrama desenha o que estiver no CSV, cabendo ao gate barrar categoria inválida; o DOCX sai sem figura quando o CSV está ausente (o gate barra na entrega).
- A cópia instalada do plugin só recebe a mudança com atualização expressamente pedida pelo operador. Nada foi commitado.
