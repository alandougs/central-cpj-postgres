---
name: relatorio-ip-fraude
description: Redige o Relatório de Investigação no modelo oficial da CPJ (timbre SSP/PCSP, DEINTER 8, Seccional de Presidente Prudente) para inquéritos de fraude e estelionato, a partir da análise rastreável do caso - minuta Markdown com rastreabilidade por página, revisão, e geração do DOCX com timbre, dados do procedimento e assinatura. Use quando o usuário pedir "faz o relatório", "relatório de investigação do IP", "minuta do relatório", "gera o docx", "relatório para o delegado" em caso de estelionato, golpe, fraude eletrônica ou Pix.
---

# Relatório de Investigação — IP de fraude/estelionato (modelo CPJ)

> **Antes de executar:** leia `MEMORIA.md` na raiz do workspace — entrada comum de todos os agentes — e as fontes vivas ali indicadas, em especial `AGENTS.md` (regras obrigatórias e sigilo) e `calibracao/licoes-aprendidas.md`. As regras vigentes prevalecem sobre este procedimento.

Produz a minuta do relatório **sobre a análise já feita** (`02-analise\`), nunca direto do PDF bruto. Estilo e estrutura seguem o **modelo DOCX do investigador** (`modelos\MODELO RELATORIO DE INVESTIGACAO - CPJ 2026.docx`) e o "Modelo Alan" da skill `relatorio-investigacao-policial` (método PTCFREE). Onde divergirem, **prevalece o modelo DOCX**.

## Antes de redigir (obrigatório)

1. Leia `calibracao\licoes-aprendidas.md` e aplique cada lição.
2. Leia `references\modelo-cpj.md` (estrutura e regras extraídas do modelo DOCX).
3. **Exemplos (estilo e estrutura, nunca fatos):** `python "<scripts da base-cpj>\rag.py" exemplos <modalidade> --autor "<investigador de dados-padrao.json>" -n 3`. A lista junta relatórios `-FINAL` do sistema e **referências importadas** (`referencias\`, relatórios anteriores do investigador ou de colegas), ordenadas por mesma modalidade → autor preferido → **peso** (5 = modelo exemplar … 1 = usar com reservas). Use 1–2, preferindo peso ≥ 4 e o próprio autor; com peso ≤ 2, aproveite só a estrutura. Se o índice estiver vazio, procure `casos\*\03-relatorios\*-FINAL.md` da mesma `modalidade`. Nunca transporte nomes, números, datas ou conclusões de um exemplo para a minuta.
4. Confirme que existem `02-analise\ficha-caso.md`, `cronologia.md`, `fluxo-financeiro.md/.csv`, `matriz-achados.md`. Se faltarem, rode antes a skill `analise-ip-fraude` (ou avise e produza com ressalvas, se o usuário quiser).
5. Leia a Ordem de Serviço / determinação (escopo). O relatório responde ao que foi pedido.
6. Carregue `modelos\dados-padrao.json` (investigador, unidade, cidade, delegado padrão).
7. **Fonte dos fatos = somente os documentos do próprio caso** (IP e peças enviadas, via `02-analise\`). Bases de consulta (`consulta\`, ex.: Muralha Paulista) servem apenas para o investigador pesquisar; o que vier delas só entra no relatório se o investigador informar que fez a consulta (sistema, data, resultado) — e então como diligência dele, citada assim.
8. **Dados do procedimento:** Sempre insira o nome do escrivão/escrivã e do Delegado de Polícia nos dados do procedimento/cabeçalho ou no início do relatório, conforme orientação do investigador.
9. **Referência no cabeçalho (determinação do investigador, 25/11/2026, que substituiu a de 30/09/2026):** preencha o campo `referencia` **exclusivamente com o número CNJ do processo judicial digital**, conferido nos autos; no DOCX sai `Referência: <número CNJ>`. O número do IPe, do Boletim de Ocorrência, do IP local e os demais números de controle interno ficam fora desse campo (regra 15 de `AGENTS.md`).
10. **A Ordem de Serviço manda (determinação do usuário, 05/10/2026):** o relatório é feito **principalmente** para atender às solicitações da O.S. — geralmente a **última** O.S. do procedimento. Antes de redigir: (a) identifique nos documentos do caso qual é a O.S. vigente (a mais recente; havendo várias, liste as datas e use a última como principal, sem ignorar as anteriores ainda não cumpridas); (b) extraia **cada solicitação/determinação do Delegado de Polícia**, item por item; (c) grave essa lista em `02-analise\solicitacoes-os.md` (item, trecho da O.S. com página/fls., onde o relatório responde); (d) faça o relatório **responder a cada item**, na ordem em que a O.S. pede, com o que foi feito e achado; (e) item não atendido por falta de dado/diligência → ressalva objetiva na Conclusão e aviso em CAIXA ALTA (`DADOS FALTANTES — PROVIDENCIAR (OPERADOR)`), nunca omitir em silêncio. Se não localizar a O.S. nos documentos, **pare e avise o operador em CAIXA ALTA** antes de redigir. A revisão (`revisor-de-relatorio`) deve reprovar minuta que deixe de responder a item da O.S. (f) Cumpra todas as solicitações que for possível e, no mais, faça as análises de fraude/estelionato pelas regras; (g) **escrita sempre humanizada**, em texto corrido e natural; (h) se for necessário um CNPJ que não consta dos autos, obtenha-o por OSINT de empresa (skill `osint-policial` e `analise-ip-fraude\references\osint-empresas.md`: só CNPJ/razão social/cidade, duas fontes, citando a fonte) e use-o no contexto adequado do relatório; sem confirmação, `[PESQUISAR: CNPJ]` em CAIXA ALTA.

**Progresso:** se o pedido veio de botão da Central CPJ, informe os marcos (análise e exemplos lidos, minuta, rastreabilidade, revisão, DOCX) com `agente-plantao.py progresso` (agente de plantão em chat; parar se responder CANCELADO) ou `progresso.py <ID> <N> "<etapa>"` (executor automático). Em uso interativo, não é necessário.

## Esquio PTCFREE (interno, não exibir)

- **P:** Investigador de Polícia Alan Douglas Silva, CPJ Presidente Prudente, atuando por Ordem de Serviço do Delegado.
- **T:** Relatório de investigação do IP/BO indicado.
- **C:** fraude/estelionato; modalidade; diligências e análises efetivamente realizadas (consultas, análise dos autos, extratos, comprovantes).
- **F:** modelo CPJ (abaixo).
- **R:** sem invenção; sem atribuição de culpa; fato × relato × indício × conclusão; placeholders `{...}` para o que faltar.
- **E:** relatórios `-FINAL` anteriores e referências importadas (por autor e peso) + lições de calibração.
- **S:** objetivo, direto, institucional, primeira pessoa discreta ("venho apresentar", "foi realizada análise"), sem retórica.

## Estrutura da minuta (`03-relatorios\minuta-vNN.md`)

```markdown
---
caso: <ID>
versao: NN
gerado_em: AAAA-MM-DD
ordem_servico: ...
referencia: <número CNJ do processo>
natureza: Estelionato ...      # como consta nos autos
investigados: ...              # nomes como constam; "não identificado(s)" se for o caso
vitimas: ...
local: ...
data_fatos: DD/MM/AAAA
local_data: Presidente Prudente, SP, <data por extenso>
data_rodape: DD/MM/AAAA
delegado: <NOME do(a) delegado(a) destinatário(a), sem "Dr.">
delegado_genero: M             # M ou F, conforme os documentos do caso (Dr./Dra.); NÃO inferir pelo nome; sem base, perguntar ao operador
---

## RESUMO DOS FATOS
## DILIGÊNCIAS REALIZADAS
## CONCLUSÃO
```

Os campos do cabeçalho e as três seções são exatamente os lidos pelo `scripts\gerar_docx.py`. O título, saudação, fecho, assinatura e destinatário já estão no modelo DOCX — **não repita** no corpo.

### Conteúdo das seções (regras do modelo CPJ)

- **RESUMO DOS FATOS:** compacto, enxuto, objetivo e lógico: a **dinâmica dos fatos** (como a vítima foi induzida, por qual meio, para quem pagou) e, sobretudo, os **valores movimentados** (quanto, quando, para onde seguiu, quanto chegou ao destino), em linguagem cautelosa ("consta do boletim de ocorrência que...", "em tese"); em seguida, o que a Ordem de Serviço determinou. 1–2 parágrafos, **texto corrido**.
- **DILIGÊNCIAS REALIZADAS** (**texto corrido**, sem tópicos, marcadores nem negritos de abertura; tabela só para a planilha do caminho do dinheiro): o que foi feito e o que se obteve, em ordem lógica/cronológica. Inclua, conforme o caso:
  - análise dos autos e documentos (quais, com fls.);
  - qualificação das pessoas relevantes (nome, RG, CPF, filiação, naturalidade, endereços, telefones) **somente como constam nos autos/consultas realizadas**;
  - **caminho do dinheiro**: vítima → conta(s) de passagem → destinatário, com datas, valores, bancos, chaves Pix e IDs de transação, citando fls.;
  - **planilha** (tabela Markdown) quando necessária para demonstrar a dinâmica financeira — ela vira tabela no DOCX;
  - cruzamento de dados (mesmo telefone/conta/endereço entre pessoas) e identificação de **supostos** autores, com base indicada;
  - descrição objetiva de fotos/vídeos/prints, se houver.
  Não inclua diligência que não foi realizada. Consultas a sistemas só se o usuário informar que as fez (sistema, data, resultado).
- **CONCLUSÃO:** breve descrição do resultado (o que foi apurado, o que não foi possível e por quê; indícios de autoria/materialidade em linguagem condicional). **Sugestões de providências: por padrão, NÃO sugerir** — o modelo determina ponderar e preferir deixar à discricionariedade do delegado. Só inclua sugestão se o usuário pedir ou se for claramente cabível e delimitada à Ordem de Serviço; nesse caso, uma frase, sinalizando quando depende de autorização judicial (ex.: afastamento de sigilo bancário/fiscal, busca e apreensão).

### Estilo (mão do investigador) e tratamento

- **Texto corrido**, voz do investigador (primeira pessoa discreta, direta, jurídica e humana). Sem tópicos, listas, negritos de abertura ("**Claudia (Inter).**") ou frases paralelas em série, para que o texto não pareça gerado por IA. Frases variadas, sem jargão desnecessário, sem adjetivação.
- **Delegado(a):** o modelo DOCX traz "(A)" nas flexões; `gerar_docx.py` corrige saudação e endereçamento final pelo campo `delegado_genero` (M: "EXCELENTÍSSIMO SENHOR DOUTOR DELEGADO DE POLÍCIA," e "Ao Excelentíssimo Sr. Dr. / NOME / Delegado de Polícia / Central de Polícia Judiciária"; F: "EXCELENTÍSSIMA SENHORA DOUTORA DELEGADA DE POLÍCIA," e "À Excelentíssima Sra. Dra. / NOME / Delegada de Polícia / Central de Polícia Judiciária"). Descubra o gênero nos documentos do caso; não infira pelo nome.
- **Formatação de texto no DOCX (Regra mandatória do investigador):**
  - **Nomes de pessoas e empresas:** sempre em **NEGRITO E CAIXA ALTA** (ex.: `**JOÃO DA SILVA**`, `**BANCO BRADESCO S.A.**`).
  - **Demais informações importantes:** destacadas em negrito normal (`**dado**`).
  - **Informações super relevantes:** grifadas de amarelo (use a marcação `==texto super relevante==`).
  - **Informações que o investigador deva obter ou preencher manualmente:** escritas em **CAIXA ALTA E EM VERMELHO** para alertar (use a marcação `[PESQUISAR: QUALIFICAÇÃO COMPLETA]`, `[OBTER: COMPROVANTE]`, `{PREENCHER: DADO EM FALTA}`).

### Citações

- No texto do relatório, cite **fls. dos autos** só em pontos de muita relevância e nos dados financeiros: `(fls. 45)`. Sem fls., use `(pág. 45 do arquivo)` e marque a pendência. A rastreabilidade completa fica em `rastreabilidade-vNN.md`, não no texto.
- Gere junto `03-relatorios\rastreabilidade-vNN.md`: `| trecho do relatório | fonte (pág./fls.) | natureza | conferido? |` para cada afirmação material.

- **Dado verificável sempre leva citação:** toda frase ou linha de tabela que contenha CPF, CNPJ, chave Pix, agência/conta, telefone, placa, ID de transação ou valor em R$ termina com as folhas no formato da regra 13 do `AGENTS.md`: `(Fls. 30)` ou `(Fls. 30-31)`. Isso não contraria "fls. só em pontos de muita relevância e dados financeiros": dado verificável é sempre ponto relevante. No texto do relatório não se usa "pág."; nesse ponto, esta regra prevalece sobre o parágrafo anterior.
- **Mapa de folhas (o gate depende dele):** ao final de `rastreabilidade-vNN.md`, acrescente a seção `## Mapa de folhas` com a tabela `| Fls. | Pág. do PDF | Documento |`, uma linha para cada folha citada na minuta (ex.: `| 30 | 32 | ip-principal |`; verso: `| 30v | 33 | ip-principal |`). Documento = nome da pasta em `01-extracao` (pode ficar vazio se houver um só documento). Confira cada folha na imagem ou no carimbo da página; nunca presuma que folha = página. Folha sem linha no mapa não é conferida pelo gate (`CITA_SO_FLS`).

## Fluxo

1. Minuta `minuta-vNN.md` + `rastreabilidade-vNN.md` (NN = próxima versão livre). `caso.py status <ID> minuta`.
1b. **Gate de entrega (obrigatório antes da revisão, do DOCX e de apresentar a minuta ao operador).** Rode:

```powershell
python "<base da skill>\scripts\conferir_minuta.py" <ID> --modo entrega
```

O script grava `conferencia-vNN.md/.json` ao lado da minuta e sai com código 1 se houver `BLOQUEIA`. Para cada `BLOQUEIA`, volte à fonte (`01-extracao\<documento>\transcricao.md`), corrija a minuta gravando nova versão (NN = próxima versão livre) e rode o gate de novo. **Nunca** apague o dado só para passar no gate, **nunca** invente referência, nunca complete dado. Repita até zero `BLOQUEIA`, no máximo 3 rodadas. Se restar bloqueio, a minuta **não é apresentada como pronta**: leve ao operador os bloqueios restantes em CAIXA ALTA, com o que falta. Os itens `REVISAR` não bloqueiam; liste-os para conferência humana.
1c. **Conferência inversa e prontidão (MQ13 e MQ14).** Com o gate fechado (até 3 voltas: corrigir → nova versão → gate), confira o sentido inverso — dado financeiro das folhas dos autos que ficou fora da minuta:

```powershell
python "<base da skill>\scripts\conferir_inverso.py" <ID>
```

Grava `conferencia-inversa-vNN.md/.json` só com códigos e localizadores. Cada omissão é incluída na minuta (nova versão + gate) ou justificada na rastreabilidade. Depois do DOCX e de novo depois da revisão, registre a prontidão:

```powershell
python "<plugin investigacao-cpj>\app\tarefas.py" prontidao <ID>
```

Grava `02-analise\prontidao.md/.json`: **PRONTO** (gate sem bloqueio nem ponto a revisar, nada omitido, O.S. atendida, revisão e DOCX da mesma versão), **PRONTO COM RESSALVAS** (lista o que falta) ou **NÃO PRONTO** (bloqueio do gate ou sem minuta). A Central faz isso sozinha ao gerar o DOCX e pela rota `POST /api/casos/<ID>/prontidao`. Nunca apresente como pronto o que a prontidão não aprovou; ressalva vai ao operador.
2. Revisão pelo agente `revisor-de-relatorio` → `revisao-vNN.md` (sustentada/parcial/não localizada/contraditória). Corrija o que for erro objetivo; leve ao usuário o que depender de decisão.
3. Mostre ao usuário: resumo, pendências (`{...}`), dados críticos não conferidos.
4. Com a aprovação do usuário, gere o DOCX:

```powershell
python "<base da skill>\scripts\gerar_docx.py" "casos\<ID>\03-relatorios\minuta-vNN.md" --saida "casos\<ID>\03-relatorios\RELATORIO-<ID>-vNN.docx"
# rascunho sem assinatura: acrescente --sem-assinatura
```

O script preserva timbre, rodapé (paginação automática) e assinatura do modelo, atualiza a data do rodapé e lista campos que ficaram com texto-guia.
5. Quando o usuário disser que o relatório foi entregue/finalizado: copie a versão final para `RELATORIO-<ID>-FINAL.md` (e, se ele editou o DOCX, extraia o texto do DOCX final para esse `.md`), rode `caso.py relatorio <ID> ...` e `caso.py status <ID> entregue` (skill `base-cpj`) e sugira `/calibrar <ID>`.

## Nunca

- Inventar fatos, fls., qualificação, diligências, consultas, números de procedimento ou dispositivos legais.
- "Criminoso", "autor comprovado", "golpista", "culpado". Use "investigado(a)", "titular da conta destinatária", "suposto autor".
- Afirmar quebra de sigilo, medida cautelar ou consulta que não conste como realizada/autorizada.
- Levar dado crítico não conferido à conclusão sem marcá-lo.
- Usar base de consulta (`consulta\`) ou relatório de referência/exemplo como fonte de fato, qualificação ou antecedente.






## O.S. transcrita em Markdown — determinação de 14/10/2026

Antes da consolidação, redação ou revisão, leia `01-extracao/<documento>/ordens-de-servico/indice.json` e os Markdown ali indicados. Se a extração for anterior a esse recurso, gere-os localmente com `python plugin/investigacao-cpj/skills/pdf-autos-policiais/scripts/ordens_servico.py "casos/<ID>/01-extracao/<documento>"`. A rotina preserva os trechos e as páginas, começando a busca no fim dos autos; não confunde a posição com a data de vigência. Confira a O.S. principal pela data e pelo conteúdo, eventuais ordens anteriores pertinentes e continuações no PDF. A transcrição automática é candidata e precisa de conferência documental.

Registre cada solicitação, trecho e página/fls. em `02-analise/solicitacoes-os.md`. A redação responde cada solicitação e indica onde foi atendida; a revisão confere todos os itens contra a própria O.S. e reprova omissões. Sem localizar a ordem, não redija por inferência: registre DADOS FALTANTES — PROVIDENCIAR (OPERADOR). Pedidos de análise do operador incluem o relatório DOCX; essa regra não amplia a tarefa exclusiva de cada analista de bloco.
