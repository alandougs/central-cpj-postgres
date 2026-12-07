---
tipo: calibracao
atualizado: 2026-12-04
---

# Lições aprendidas — relatórios de investigação (fraude/estelionato)

Este documento é lido **obrigatoriamente antes** de qualquer análise documental ou redação de minuta de relatório policial.
Contém unicamente **regras genéricas e acionáveis** derivadas da prática cotidiana e das calibragens do investigador de polícia — **sem nomes, números, chaves Pix, contas bancárias ou dados pessoais de casos**.

---

## 1. Ciclo Contínuo de Calibração Fática (Word → Lições Aprendidas)

A governança do sistema estabelece um ciclo fechado de retroalimentação fática contínua:

```mermaid
graph LR
    MINUTA["Minuta Preliminar<br/>(minuta-v01.md)"] --> WORD["Edição e Assinatura no Word<br/>(RELATORIO-FINAL.docx)"]
    WORD --> COMPARA["Comparativo Fático<br/>(comando /calibrar)"]
    COMPARA --> DEPURACAO["Destilação de Lição Genérica<br/>(Sem dados pessoais/PII)"]
    DEPURACAO --> LICOES["licoes-aprendidas.md<br/>(Atualização Contínua)"]
    LICOES --> NOVO_CASO["Próxima Investigação<br/>(Injeção de Contexto no Redator)"]
```

1. **Geração da Minuta:** O redator oficial gera a minuta inicial no padrão institucional CPJ 2026.
2. **Refinamento Humano:** O Investigador de Polícia revisa, ajusta termos, calibra ênfases fáticas e finaliza o documento no Microsoft Word (`RELATORIO-<ID>-FINAL.docx`).
3. **Extração de Lições:** Pelo comando `/calibrar`, o sistema compara a minuta original gerada pela IA com o documento final assinado pelo investigador, identificando:
   - Supressões de texto prolixo ou excessivo.
   - Ajustes de estilo, terminologia jurídica ou enquadramento.
   - Formatações visuais que necessitaram de correção manual.
4. **Generalização Segura:** O agente ou operador sintetiza o aprendizado em regra genérica e institucional, submete ao crivo do investigador e registra neste arquivo.

---

## 2. Convenções do Ambiente e Metas

- **2026-09-27 · investigador · Padrão de ID de caso:** Padrão canônico `OS-<nº>-<ano>` (ex.: `OS-123-2026`).
- **2026-09-27 · investigador · Meta de produção:** 30 a 50 relatórios/mês (meta de referência 40 em `producao/config.json`); inquéritos policiais típicos de 100 a 300 páginas.
- **2026-09-29 · investigador · Fila de O.S. (1 agente por O.S.):** Reserva obrigatória via `fila-os.py` com expiração de 4 horas; quadro em `_CONTROLE-OS.md`.

---

## 3. Estrutura e Modelo Oficial CPJ 2026

- **2026-09-27 · modelo · Seções obrigatórias:** Cabeçalho formal (O.S., Referência, Natureza, Investigado(s), Vítima(s), Local, Data dos Fatos) + `RESUMO DOS FATOS` + `DILIGÊNCIAS REALIZADAS` + `CONCLUSÃO`. Não criar seções estranhas como "Resultados obtidos" ou "Metodologia"; o desfecho probatório pertence à Conclusão.
- **2026-09-27 · modelo · Resumo dos fatos conciso:** Síntese compacta da dinâmica do golpe e dos **valores totais movimentados**, mencionando expressamente a determinação da Ordem de Serviço, se declarada.
- **2026-09-27 · modelo · Caminho do dinheiro:** Nas diligências, percorrer metodicamente a cadeia financeira (vítima $\rightarrow$ contas de passagem $\rightarrow$ destinatário final), inserindo tabela quando houver múltiplos repasses para facilitar a visualização pela Autoridade Policial e pelo Ministério Público.
- **2026-09-27 · modelo · Conclusão breve e sem juízo de valor invasivo:** Preferir **não sugerir providências cautelares ou representações judiciais** por iniciativa própria; sugerir apenas se expressamente determinado na O.S. ou estritamente delimitado aos elementos colhidos.
- **2026-09-29 · investigador · Dados do procedimento no DOCX:** Sempre identificar expressamente o nome do escrivão/escrivã do feito e a Autoridade Policial (Delegado/Delegada) que preside os autos.
- **2026-09-28 · investigador · Concordância de gênero da autoridade:** Verificar no despacho se a autoridade policial é Delegado ("Dr.") ou Delegada ("Dra."). Ajustar rigorosamente o vocativo e fecho:
  - Masculino: `"EXCELENTÍSSIMO SENHOR DOUTOR DELEGADO DE POLÍCIA"` e `"Ao Excelentíssimo Sr. Dr. ... Delegado de Polícia"`.
  - Feminino: `"EXCELENTÍSSIMA SENHORA DOUTORA DELEGADA DE POLÍCIA"` e `"À Excelentíssima Sra. Dra. ... Delegada de Polícia"`.
  - Nunca presumir pelo prenome: havendo dúvida, consultar a peça inaugural do inquérito.
- **2026-11-25 · determinação do investigador · Referência:** Nos próximos relatórios, preencha o campo `referencia` exclusivamente com o número CNJ do processo judicial digital, conferido nos autos. Formato no DOCX: `Referência: <número CNJ>`. IPe, BO, IP local e demais números de controle interno ficam fora desse campo. Esta orientação substitui o padrão de 30/09/2026.

---

## 4. Estilo, Redação e Apresentação Visual

- **2026-09-27 · investigador · Redação jurídica humana (mão do investigador):** Texto **corrido**, fluído, formal e sóbrio. **Proibido o uso de marcadores, listas com tópicos, hífens ou negritos de abertura no corpo do texto** — isso evita aparência artificial de texto gerado por IA.
- **2026-09-29 · investigador · Padrão de destaque visual no DOCX (REGRA OBRIGATÓRIA):**
  - **Nomes de pessoas e empresas:** Sempre em **NEGRITO E CAIXA ALTA** (ex.: `**JOÃO DA SILVA**`, `**BANCO BRADESCO S.A.**`).
  - **Informações importantes:** Destacadas em **negrito normal** (`**dado**`).
  - **Informações super relevantes:** Grifadas de amarelo (marca-texto institucional: `==texto super relevante==`).
  - **Dados pendentes que o investigador deva obter ou conferir manualmente:** Escritos em **CAIXA ALTA E EM VERMELHO** (ex.: `[PESQUISAR: QUALIFICAÇÃO DO TITULAR]`, `[OBTER: COMPROVANTE DA AGÊNCIA]`, `{PREENCHER: DATA EXATA}`). O gerador DOCX formata automaticamente em vermelho e maiúsculas.
  - **2026-11-18 · investigador · Qualificação a levantar (regra 26):** pessoa física ou jurídica sem qualificação nos autos recebe, logo após o nome, `[INSERIR QUALIFICAÇÃO: NOME]`, que sai em **CAIXA ALTA, negrito e vermelho** no DOCX e passa pelo gate como aviso. Para qualificação, use este marcador, e não `[PESQUISAR: ...]`, que o gate trata como pendência e bloqueia.
- **2026-11-30 · determinação do investigador · CPF parcialmente oculto:** Quando os autos trouxerem CPF com dígitos ocultos (ex.: `•••.000.000-••`, `***.000.000-**`), reproduza-o no relatório exatamente como consta, logo após o nome e com a folha, inclusive quando a pessoa receber o marcador `[INSERIR QUALIFICAÇÃO: NOME]`. O fragmento permite ao investigador pesquisar a pessoa nos sistemas por nome e parte do CPF. Não complete os dígitos ocultos (regra 3 de `AGENTS.md`).
- **2026-11-25 · determinação do investigador · Apresentação das qualificações:** Apresente a qualificação, de preferência, em parágrafo apartado do texto corrido, como uma citação de ementa. No DOCX, use recuo esquerdo de 4 cm em todo o bloco, a partir da margem do texto, sem recuo adicional na primeira linha. Quando houver mais de uma qualificação no mesmo trecho, pode usar um item por pessoa, com letras (`a.`, `b.`) ou números (`1.`, `2.`). Se houver marcador de qualificação a levantar, mantenha-o logo após o nome no respectivo bloco.
- **2026-12-02 · determinação do investigador · Qualificações que já constam dos autos:** Em todos os casos do sistema, não qualifique a vítima no relatório, pois ela já está qualificada nos autos: basta o nome. Também não repita a qualificação de suspeito, investigado, averiguado ou pessoa em situação congênere, física ou jurídica, que já conste dos autos: cite o nome e, se útil, a folha da qualificação. CPF, conta ou chave Pix que sejam o próprio dado examinado (titularidade, chave de destino) continuam no texto, com a folha. Pessoa sem qualificação nos autos continua com o marcador da regra 26. Pessoa jurídica com CNPJ pode ser pesquisada em fontes abertas, com o método de investigador sênior em OSINT (skill `osint-policial`), para obter CNPJ e dados elementares de qualificação (razão social, situação cadastral, atividade, endereço, sócios ou administradores e outros dados pertinentes disponíveis), mesmo que os autos já tragam parte deles; esses dados entram no bloco de qualificação da lição de 25/11/2026, com a fonte e a data da consulta. Valem o sigilo e o método da regra 10 (só CNPJ, razão social ou cidade vão à internet; duas fontes; registro em `02-analise\osint-empresas.md`). Enquanto o conferidor da minuta não reconhecer esse registro como fonte, dado de OSINT que ele acusar como `NAO_LOCALIZADO` fica em `osint-empresas.md` e é informado ao operador na resposta final, para inserção na revisão humana. Esta lição prevalece sobre a lição de 25/11/2026 e sobre as regras 10 e 26 de `AGENTS.md` nos pontos que alteram.
- **2026-12-04 · determinação do investigador · Conclusão coerente com a qualificação obtida:** Nos próximos processamentos, obtida a qualificação de pessoa física ou jurídica (nos autos, por OSINT de empresa ou por consulta informada pelo investigador), a Conclusão não diz que ela não foi possível. Antes de fechar a minuta, confronte a Conclusão com as qualificações do corpo: a ressalva de qualificação não obtida fica só para quem ainda traz o marcador `[INSERIR QUALIFICAÇÃO: NOME]`. A vítima, que não se qualifica no relatório (lição de 02/12/2026), não gera ressalva nem dado faltante de qualificação.
- **2026-12-04 · determinação do investigador · Texto humanizado e conciso:** Como regra, o relatório é humanizado, conciso, direto, objetivo e claro. Cada informação entra uma só vez, no ponto em que serve; fica fora o que é redundante ou dispensável, como repetir na Conclusão o que as Diligências já narraram, explicar o óbvio ou trazer dado que não responde à O.S. nem serve à materialidade, à autoria ou às circunstâncias.
- **2026-11-25 · determinação do investigador · Telefones brasileiros:** No texto corrido e nas qualificações, escreva o DDD entre parênteses, seguido de um espaço e do número, com hífen antes dos quatro últimos algarismos. Use `(DD) 9XXXX-XXXX` para celular, mantendo os cinco primeiros algarismos juntos, e `(DD) XXXX-XXXX` para telefone fixo. Em transcrição literal, preserve a grafia da fonte. Se faltar o DDD ou algum algarismo, aplique a regra 3 de `AGENTS.md` e preserve a lacuna. Fontes: [Manual de Comunicação do Senado Federal](https://www12.senado.leg.br/manualdecomunicacao/estilos/telefone) e [Anatel, cartilha do nono dígito](https://www.anatel.gov.br/Portal/verificaDocumentos/documento.asp?numeroPublicacao=328353).
- **2026-09-27 · redação · Sobriedade probatória:** Tratar as pessoas como "investigado(a)", "vítima", "titular da conta recebedora"; usar "em tese", "há indícios", "conforme consta às fls.". Jamais empregar adjetivações como "golpista", "criminoso", "culpado" ou "estelionatário confesso" sem sentença condenatória transitada em julgado.

---

## 5. Análise Financeira e Reconstituição de Contas

- **2026-09-27 · acervo · Diferenciação entre autoria e conta de passagem:** O titular da conta bancária recebedora do Pix/TED não é automaticamente o autor do crime; deve ser qualificado como "titular da conta destinatária" ou "possível conta de passagem (laranja)".
- **2026-09-28 · investigador · Proibição absoluta de dedução de dados bancários:** Nunca completar dígitos incertos ou incompletos de CPF, agência, conta ou chave Pix por dedução lógica. Indicar o dígito ilegível com `?` e alertar em caixa alta para ofício à instituição financeira.
- **2026-09-29 · investigador · Reconciliação de valores:** O prejuízo alegado pela vítima deve ser sempre confrontado com o prejuízo documentado nos comprovantes de transferência anexados aos autos.
- **2026-11-18 · investigador · Só o dinheiro da vítima (regra 25):** O alvo é o valor que saiu da vítima, camada a camada, até o último destinatário perceptível. Saldo que já estava na conta de passagem, créditos de outras origens e repasses maiores que a parcela recebida da vítima não entram no fluxo, no texto nem no fluxograma. No ponto de mistura, só a saída imediatamente posterior com valor e horário compatíveis, pela parcela da vítima e marcada como hipótese (seta tracejada). O fluxograma é obrigatório.
- **2026-11-24 · investigador · Reiteração: só o dinheiro da vítima e texto conciso:** Valores de outras vítimas e outras entradas são acessórios e ficam fora do rastreio, do texto e do fluxograma; persegue-se só o dinheiro da vítima, da origem ao destino final detectado. Todos os relatórios em texto conciso. Imagens preferencialmente em PNG/JPG; SVG só quando o modelo não gera imagem nativamente (caso do Claude).

---

## 6. Pesquisa em Fontes Abertas (OSINT Policial)

- **2026-09-28 · investigador · OSINT estrita de Pessoas Jurídicas (Regra 10):** Empresas citadas nos autos sem qualificação completa podem ser pesquisadas em fontes abertas oficiais (Receita Federal / Jucesp / Sintegra) para confirmação de CNPJ, quadro societário e endereço, confirmando por no mínimo duas fontes e citando a origem.
- **2026-09-28 · governança · Sigilo de Pessoas Físicas:** É categoricamente proibido enviar à internet nomes, CPFs ou dados de pessoas físicas citadas nos autos. Pessoas físicas só podem ser pesquisadas com autorização e requisição expressa e fundamentada da autoridade policial.

---

## 7. Erros Recorrentes da IA a Evitar

- Não fundir homônimos: nomes semelhantes sem o mesmo CPF ou filiação documental não podem ser associados no relatório.
- Não ignorar carimbos digitais ao calcular densidade textual de páginas de inquérito escaneadas.
- Não presumir a conclusão do inquérito: toda saída é minuta técnica submetida à decisão da Autoridade Policial.
- Não deixar resíduos de formatação ou marcadores do modelo de redação (como `(A)`, `A(o)`, `{...}`, `[nº...]`) no texto submetido ao Investigador.
