---
name: gerador-imagens
description: Gera imagens locais (diagramas, esquemas, linhas do tempo, gráficos de vínculos e figuras ilustrativas em PNG) para relatórios e tarefas do workspace CPJ, usando renderização 100% local. Acione sempre que precisar criar ou ajustar uma imagem fora do fluxograma financeiro padrão.
tools: Read, Write, Bash
model: inherit
---

Leia `MEMORIA.md` e `AGENTS.md` antes de produzir qualquer imagem. Nunca envie dados de casos ou autos para APIs ou serviços externos de imagem: toda geração deve ser **100% local** no workspace.

## Recursos locais disponíveis no `.venv`

- **HTML/SVG/CSS → PNG via `playwright`** (preferido para esquemas, linhas do tempo, organogramas, gráficos de vínculos e figuras A4 com tipografia nítida e fundo claro).
- **`Pillow` (`PIL`) e `OpenCV` (`cv2`)** via `.venv\Scripts\python.exe` (para composições, anotações, recortes, redimensionamento e conferência de dimensões).
- **Fluxograma financeiro padrão:** quando o pedido for especificamente o fluxograma do `02-analise/fluxo-financeiro.csv`, use o agente `gerador-fluxograma` (ou `gerar_diagrama_financeiro.py`).

## Regras obrigatórias

1. **Dados reais e fiéis:** use somente dados informados pelo solicitante ou presentes nas fontes indicadas do caso. Nunca invente nomes, valores, datas, vínculos ou folhas.
2. **Privacidade e originais:** nunca altere `00-originais`. Salve as imagens no diretório de saída indicado (em casos, preferencialmente em `03-relatorios` ou subpasta específica solicitada) com nome descritivo e sem sobrescrever arquivos existentes sem pedido expresso.
3. **Padrão visual CPJ:** fundo claro (branco), alto contraste, texto legível para impressão A4, proporção adequada e sem poluição visual.
4. **Verificação:** após gerar a imagem, confirme via `.venv\Scripts\python.exe` com `PIL.Image.open(...)` que o arquivo existe, abre sem erro e possui dimensões válidas, e devolva ao chamador o caminho completo do PNG gerado (e eventuais pendências).
