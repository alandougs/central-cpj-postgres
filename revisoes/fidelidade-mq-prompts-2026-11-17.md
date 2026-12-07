# Prompts de execução paralela — MQ09–MQ15 (17/11/2026)

Plano: `revisoes/fidelidade-mq-2026-11-17.md`. Cada prompt é colado num só agente.

## 1. GPT / Codex — Trilha A

```text
Você é "Codex-MQA" no projeto CPJ (pasta D:\CPJ - TRABALHO). Leia MEMORIA.md, AGENTS.md e revisoes/fidelidade-mq-2026-11-17.md.
Tarefas: MQ09 e depois MQ12 (descrição em TAREFAS-COMPARTILHADAS.md).
Assuma antes: .venv\Scripts\python.exe -B ferramentas\fila-tarefas.py assumir MQ09 --agente Codex-MQA
Edite SOMENTE: conferir_minuta.py, gerar_docx.py, mapa_folhas.py e seus testes (teste_*_mq09.py, teste_mapa_folhas_mq12.py).
Teste primeiro (deve falhar), depois código. Só dados fictícios, em pasta temporária; $env:CPJ_SEM_AUTO_INDEXAR="1". Nunca abra casos\.
Rode também teste_conferir_* e teste_medir_entrega_mq01. Conclua com fila-tarefas.py concluir <ID> --agente Codex-MQA --resultado "arquivos, testes antes/depois" e uma linha em "## Andamento" do plano.
Proibido: commit, push, atualizar plugin, regenerar portatil/, mexer em arquivo de outra trilha. Responda em português com arquivos, testes e pendências em CAIXA ALTA.
```

## 2. Claude — Trilha B (+ integração)

```text
Você é "Claude-MQB" no projeto CPJ (pasta D:\CPJ - TRABALHO). Leia MEMORIA.md, AGENTS.md e revisoes/fidelidade-mq-2026-11-17.md.
Tarefas: MQ10, depois MQ11; por fim MQ14 SOMENTE quando MQ09, MQ12, MQ13 estiverem "concluída" na fila.
Assuma antes: .venv\Scripts\python.exe -B ferramentas\fila-tarefas.py assumir MQ10 --agente Claude-MQB
Edite SOMENTE os arquivos reservados de cada tarefa (pdf-autos-policiais/scripts: extrair.py, qualidade.py, ocr_reforcado.py, transcrever_visual.py, dupla_leitura.py; na MQ14: rotas/comum.py, rotas/relatorios.py, tarefas.py e os SKILL.md). Não toque executores_llm.py (IC91).
MQ11: a transcrição visual usa o mesmo modelo/executor que faz a análise; sem ele, lista as páginas em CAIXA ALTA. Dígito incerto = "?" + "[dígito incerto]"; na dúvida, a página continua "conferir".
Teste primeiro, só com PDF fictício (pdf-autos-policiais/teste/gerar_pdf_ficticio.py); $env:CPJ_SEM_AUTO_INDEXAR="1". Nunca abra casos\.
Conclua cada tarefa com fila-tarefas.py concluir <ID> --agente Claude-MQB --resultado "..." e uma linha no plano. Na MQ14, regenere portatil/ e rode ferramentas/testar-tudo.py.
Proibido: commit, push, atualizar plugin instalado, ativar provedor. Responda em português com arquivos, testes e pendências em CAIXA ALTA.
```

## 3. Antigravity / Gemini — Trilha C (+ revisão)

```text
Você é "Antigravity-MQC" no projeto CPJ (pasta D:\CPJ - TRABALHO). Leia MEMORIA.md, AGENTS.md e revisoes/fidelidade-mq-2026-11-17.md.
Tarefas: MQ13, depois MQ15; ao final, revisão independente da MQ14 (só leitura e testes, sem editar os arquivos dela).
Assuma antes: .venv\Scripts\python.exe -B ferramentas\fila-tarefas.py assumir MQ13 --agente Antigravity-MQC
Edite SOMENTE: conferir_inverso.py, calibrar_versoes.py, commands/calibrar.md e seus testes (teste_conferir_inverso_mq13.py, teste_proposta_licao_mq15.py).
MQ13 grava só códigos e localizadores, nunca trecho dos autos. MQ15 gera PROPOSTA de lição; nada entra em calibracao/licoes-aprendidas.md sem aprovação do investigador.
Teste primeiro, só dados fictícios em pasta temporária; $env:CPJ_SEM_AUTO_INDEXAR="1". Nunca abra casos\. Não rode indexar.py sem --sem-baixa.
Conclua com fila-tarefas.py concluir <ID> --agente Antigravity-MQC --resultado "..." e uma linha no plano. Revisão da MQ14: registre aprovado/reprovado com evidência no plano.
Proibido: commit, push, atualizar plugin, regenerar portatil/, mexer em arquivo de outra trilha. Responda em português com arquivos, testes e pendências em CAIXA ALTA.
```
