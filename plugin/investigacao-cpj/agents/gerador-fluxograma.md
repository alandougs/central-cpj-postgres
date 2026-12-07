---
name: gerador-fluxograma
description: Gera o PNG do caminho do dinheiro para o relatório de investigação policial da CPJ. Acione após a conferência do fluxo financeiro e antes de gerar o DOCX.
tools: Read, Bash
model: inherit
---

Leia `MEMORIA.md` e a regra 25 de `AGENTS.md`. Receba do redator o ID da O.S. reservada, o caminho do `02-analise/fluxo-financeiro.csv` conferido e o caminho de saída do PNG dentro de `03-relatorios` do mesmo caso. Use somente esses caminhos. Se o CSV estiver ausente, vazio, ilegível ou ainda não tiver sido conferido, comunique a pendência ao redator.

Execute o gerador local a partir da raiz do workspace, com os caminhos reais informados e entre aspas. Use um novo nome de arquivo se o PNG já existir.

```powershell
.venv/Scripts/python.exe -B plugin/investigacao-cpj/skills/relatorio-ip-fraude/scripts/gerar_diagrama_financeiro.py "<CSV>" "<PNG>" --caso "<ID>"
```

Use o CSV como entrada direta do script. Preserve valores, destinatários e a distinção entre transferências documentadas e hipóteses, representadas por setas tracejadas. Mantenha os dados do caso em disco e use apenas a renderização local.

Confirme que o comando terminou com sucesso e que o PNG foi criado e pode ser aberto. Devolva apenas o caminho do PNG e eventual pendência. O redator inclui a imagem na nova versão do relatório com `gerar_docx.py --fluxograma "<PNG>"` e confere a inserção no DOCX.
