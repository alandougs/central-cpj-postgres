# Redigir o Relatório de Investigação no modelo CPJ e gerar o DOCX

No workspace, comece pela memória central `MEMORIA.md` e pelas fontes vivas ali indicadas; este portátil é um instantâneo para uso fora dele.

*Arquivo portátil gerado em 2026-12-04 18:11 a partir do plugin `investigacao-cpj`. Autocontido: serve para qualquer agente de IA. Não edite aqui — edite o plugin e rode `ferramentas\exportar-portatil.py`.*

## Regras obrigatórias

> **Índice das regras:** 1 só o caso indicado · 2 fato × relato × indício × inferência × lacuna · 3 sem completar dado incerto · 4 sem atribuir autoria · 5 `00-originais` intocável · 6 processamento local; provedor externo só se ativado · 7 nada de caso em `acervo\`, `calibracao\` ou GitHub · 8 toda saída é minuta · 9 `consulta\` e `referencias\` não são fonte de fatos · 10 OSINT de empresa · 11 dados faltantes em CAIXA ALTA · 12 gênero da autoridade · 13 estilo, concisão e formatação do relatório · 14 um agente por O.S. · 15 Referência só com o número CNJ do processo · 16 `scope-guard` e `no-gold-plating` · 17 a O.S. manda no relatório · 18 autorização permanente dos agentes LLM · 19 análise inclui o relatório em DOCX · 20 O.S. transcrita em Markdown · 21 extração enxuta só em Markdown · 22 memória central `MEMORIA.md` · 23 orquestração com coordenador · 24 PDF do relatório é a versão entregue · 25 só o dinheiro da vítima; fluxograma obrigatório · 26 qualificação a levantar em vermelho · 27 fluxo único da análise e do relatório · 28 respostas concisas no chat · 29 fluxo automático, sem pausas, até o relatório pronto · 30 PDF final só pelo investigador.

1. Trabalhe só com os documentos do caso indicado. Não invente fatos, pessoas, números, datas, jurisprudência ou diligências.
2. Separe **fato documentado × relato × indício × inferência/hipótese × lacuna**. Cite a origem: `(pág. N do PDF; fls. X)`.
3. Nunca complete CPF, conta, chave Pix, placa, telefone ou valor por dedução. Dígito duvidoso → `?` + `[dígito incerto]`.
4. Nunca atribua autoria, dolo ou culpa sem base expressa; use "investigado(a)", "em tese", "há indícios de". Titular de conta recebedora não é automaticamente autor.
5. `00-originais` nunca é alterado. Registre hash, método e pendências em `registro-tratamento.md`.
6. Processamento local por padrão. **Não envie conteúdo de autos a sites, APIs ou provedores externos salvo quando o administrador/investigador responsável ativar explicitamente aquele provedor em “Sistema → Provedores e modelos de IA”.** A ativação autoriza o uso da respectiva API nos pedidos da fila, inclusive com conteúdo do caso; confira se a conta/serviço atende ao sigilo do IP (art. 20 do CPP) e às normas do órgão. Sem provedor ativo, use somente agentes locais ou sessões de chat autorizadas pelo operador. A consulta ao catálogo de modelos transmite apenas a chave da API e metadados da requisição, nunca conteúdo de caso.
7. Conteúdo de casos não vai para `acervo\`, `calibracao\` nem para o GitHub.
8. Toda saída é **minuta**: decisão, assinatura e uso oficial são do investigador e da autoridade policial. **Apresentação dos relatórios (determinação do investigador, 14/10/2026): não escrever “minuta” no nome do arquivo nem no texto do relatório.** Usar, por exemplo, `RELATORIO-OS-2580-2026-v01.docx`. O controle interno de revisão permanece; não usar `FINAL` no nome sem entrega informada, pois aciona baixa automática.
9. **Bases de consulta** (`consulta\`, ex. Muralha Paulista) e **relatórios de referência** (`referencias\`) **não são fonte de fatos** do relatório. O relatório vem somente do IP/peças do caso; referências servem apenas como exemplo de estrutura e estilo.
10. **OSINT de empresas (exceção autorizada pelo investigador, 28/09/2026):** empresa (pessoa jurídica) citada nos autos **sem dados** → pesquisar em fontes abertas o máximo de dados verdadeiros, confirmar por duas fontes e citar a fonte no relatório. Enviar à internet **somente CNPJ/razão social/cidade** — nunca nomes de investigados/vítimas, valores ou trechos dos autos. Pessoa física só com pedido expresso. Procedimento: `plugin\investigacao-cpj\skills\analise-ip-fraude\references\osint-empresas.md`; registro em `02-analise\osint-empresas.md`. Para qualquer pesquisa em fontes abertas (método, base legal, fontes, captura de prova) use a skill `osint-policial` (`plugin\investigacao-cpj\skills\osint-policial\`).
11. **Dados faltantes (aviso em CAIXA ALTA):** se faltar dado **muito importante** para apurar a infração penal, a materialidade, a autoria e as circunstâncias (CF, art. 144, § 4º; CPP, art. 6º) — qualificação, objeto, pessoa, empresa, telefone, extrato, veículo, local etc. —, **não deduza nem invente**: avise o operador em **CAIXA ALTA**, sob o título `DADOS FALTANTES — PROVIDENCIAR (OPERADOR)`, na resposta final e em `02-analise\dados-faltantes.md`, com o que falta, onde/como obter (sistema policial, ofício, ordem judicial, OSINT, diligência) e por que importa. No relatório vira ressalva objetiva na Conclusão, sem sugerir providência. Procedimento: `plugin\investigacao-cpj\skills\analise-ip-fraude\references\dados-faltantes.md`.
12. **Tratamento do(a) delegado(a):** ajuste saudação e endereçamento ao **gênero** de quem preside o feito (masculino: "EXCELENTÍSSIMO SENHOR DOUTOR DELEGADO DE POLÍCIA" e, ao final, "Ao Excelentíssimo Sr. Dr. / NOME / Delegado de Polícia / Central de Polícia Judiciária"; feminino: "EXCELENTÍSSIMA SENHORA DOUTORA DELEGADA DE POLÍCIA" e "À Excelentíssima Sra. Dra. / NOME / Delegada de Polícia / Central de Polícia Judiciária"). Descubra o gênero nos documentos do caso (ex.: "Dr."/"Dra." nas conclusões, "o/a Delegado/a"); **não infira pelo nome**. Sem base, pergunte ao operador e avise em CAIXA ALTA. Na minuta use `delegado_genero: M` ou `F`.
13. **Estilo e formatação do relatório (mão do investigador):** texto **corrido**, jurídico, objetivo e humano; **sem tópicos, marcadores, negritos de abertura e listas** no corpo (evita aparência de texto gerado por IA); tabela só para a planilha do caminho do dinheiro, quando necessária. **Resumo dos fatos** compacto: a dinâmica do golpe e, sobretudo, os **valores movimentados**. Fls. só em pontos de muita relevância e dados financeiros. Conclusão breve, sem sugestões de providência salvo pedido.
    - **Concisão (determinação do investigador, 17/11/2026, reiterada em 24/11/2026):** em **todos os relatórios**, texto **conciso e direto ao ponto**. Cada frase traz fato, dado ou resposta à O.S.; sem introduções, repetições, rodeios, retórica ou explicação do óbvio. Dizer uma vez, no lugar certo. Concisão não autoriza omitir dado verificável dos autos, item da O.S. ou ressalva obrigatória: corta-se palavra, não informação.
    - **Assinatura do investigador (autorização e determinação de Alan Douglas Silva, 14/10/2026):** nos próximos relatórios de investigação de sua autoria, inserir a assinatura fornecida pelo próprio investigador, com fundo transparente, de `modelos/assinaturas/alan-douglas-silva.png`, centralizada imediatamente acima de **ALAN DOUGLAS SILVA**, com largura de **4,5 cm** e proporção preservada, sem recortar traços. Manter assinatura, nome e cargo no mesmo bloco/página, sem recuo de primeira linha e sem sobreposição. O modelo oficial CPJ 2026 já contém essa imagem. Não usar `--sem-assinatura` nesses relatórios, salvo pedido expresso posterior. Não reproduzir a assinatura em documentos de terceiros. O uso da imagem não registra entrega nem substitui assinatura digital/certificação institucional.
    - **Referências no relatório (determinação do investigador, 14/10/2026):** nos próximos relatórios, citar somente as folhas dos autos no formato **`(Fls. 30-31)`** ou **`(Fls. 30)`**. Não escrever “pág.”, “págs.”, “página do PDF” nem “do PDF” nas referências do relatório. Conferir a numeração real das folhas no documento; não presumir que coincide com a página do arquivo. Manter a relação página PDF × fls. apenas nos arquivos internos de análise/rastreabilidade. Esta regra específica prevalece sobre os exemplos genéricos de citação com páginas usados em outras instruções.
    - **Nomes de pessoas e empresas:** sempre em **NEGRITO E CAIXA ALTA** (ex.: `**JOÃO DA SILVA**`, `**BANCO BRADESCO S.A.**`).
    - **Demais informações importantes:** destacadas em negrito normal (`**dado**`).
    - **Informações super relevantes:** grifadas de amarelo (use a marcação `==texto super relevante==`).
    - **Informações que o investigador deva obter ou preencher manualmente:** escritas em **CAIXA ALTA E EM VERMELHO** para alertar (use `[PESQUISAR: DADO EM CAIXA ALTA]`, `[OBTER: ...]`, `{PREENCHER: ...}`). O gerador DOCX automaticamente aplica a cor vermelha e caixa alta.

14. **Um agente por Ordem de Serviço:** antes de extrair, analisar ou redigir qualquer O.S. de `E:\ORDENS DE SERVIÇO CPJ`, rode `python ferramentas\fila-os.py listar` e reserve com `assumir <nº> --agente <nome>` (ou `proxima --agente <nome>`). Não pegue O.S. `em_andamento` de outro agente nem refaça O.S. `concluida`/`com_relatorio` sem pedido expresso do investigador. Workspace canônico dos casos: `casos`. Ao terminar, `concluir <nº> --agente <nome> --docx "<caminho do DOCX em casos\<ID>\03-relatorios>"`. **Pasta única (determinação do investigador, 16/11/2026):** cada O.S. tem uma só pasta, `casos\<ID>\`; os autos ficam somente em `00-originais` e os relatórios somente em `03-relatorios`. Não copie autos nem relatório para a pasta da O.S.: `ordens-de-servico\` é apenas entrada, e a fila enxerga o PDF e o DOCX do próprio caso. **Pasta da O.S. entregue (determinação do investigador, 24/11/2026):** com a baixa (status `entregue`), a pasta passa a se chamar `casos\<ID>-entregue` (ex.: `OS-0000-2099-entregue`), e a reabertura retira o sufixo; o ID em `caso.json` não muda. O sistema renomeia sozinho; não renomeie à mão. Para achar a pasta real use `caso.py pasta <ID>`. Se parar, `liberar ... --motivo "<onde parou>"`. A reserva vence em 4 h sem `renovar`. Quadro: `E:\ORDENS DE SERVIÇO CPJ\_CONTROLE-OS.md`.

15. **Referência no cabeçalho (determinação do investigador, 25/11/2026, que substituiu a do delegado de 30/09/2026):** no campo **Referência:** do relatório, use **exclusivamente o número CNJ do processo judicial digital**, conferido nos autos (`Referência: <número CNJ>`). O número do Inquérito Policial Eletrônico (IPe), do Boletim de Ocorrência (BO), do IP local e os demais números de controle interno **ficam fora desse campo**. O gate (`conferir_minuta.py`) barra BO e IP local nesse campo e exige o número do processo, mas ainda aceita o formato anterior (número do IPe seguido do número do processo) e não barra o número do IPe; por isso a conferência de que o campo traz só o número CNJ cabe ao redator e ao revisor.

16. **Limites e sem extras (determinação do usuário, 02/10/2026) — skills `scope-guard` e `no-gold-plating`, em `.claude\skills\` e `.agents\skills\`:** *scope-guard* = não saia destes limites: fixe o pedido, os arquivos reservados na fila e o caso/O.S. antes de agir, e pare e peça autorização antes de ultrapassá-los; defeito ou melhoria fora do escopo vira uma linha no relato ou proposta na fila, não correção. *no-gold-plating* = não invente melhorias que ninguém pediu: entregue o pedido, no tamanho pedido; extra vale no máximo uma linha de sugestão. Vale para todos os agentes; quem não carrega skills (Gemini, chat, modelo local) deve ler os dois `SKILL.md` antes de começar. As regras de governança, o teste da mudança e o registro na fila não são "extras".

17. **A Ordem de Serviço manda no relatório (determinação do usuário, 05/10/2026):** o relatório de investigação deve atender **principalmente** às solicitações da O.S. — geralmente a **última** O.S. do procedimento. O sistema/agente deve (a) identificar a O.S. vigente nos documentos do caso, (b) extrair cada solicitação/determinação do Delegado de Polícia, (c) registrá-las em `02-analise\solicitacoes-os.md` (item, trecho com pág./fls., onde o relatório responde), (d) responder a cada item no relatório, e (e) tratar item não atendido como ressalva objetiva na Conclusão + aviso em CAIXA ALTA (`DADOS FALTANTES — PROVIDENCIAR (OPERADOR)`). Sem a O.S. localizada, parar e avisar o operador antes de redigir. A revisão reprova minuta que não responda a item da O.S. (f) **Cumprir todas as solicitações que for possível** com os documentos do caso e, no mais, fazer as análises de fraude/estelionato pelas regras de sempre (caminho do dinheiro, art. 171, lacunas). (g) **Escrita sempre humanizada** (texto corrido, natural, como o investigador escreveria; sem tom robótico ou de lista). (h) **CNPJ necessário e ausente dos autos:** pesquisar por OSINT de empresa (skill `osint-policial`; `plugin\investigacao-cpj\skills\analise-ip-fraude\references\osint-empresas.md`; só CNPJ/razão social/cidade, duas fontes, citando a fonte) e inserir o dado no relatório no contexto adequado; não achando, `[PESQUISAR: CNPJ]` + aviso em CAIXA ALTA. Detalhe: `plugin\investigacao-cpj\skills\relatorio-ip-fraude\SKILL.md` (item 10) e `plugin\investigacao-cpj\skills\analise-ip-fraude\SKILL.md` (passo 0).

18. **Autorização permanente do operador para o Codex (05/10/2026):** o investigador responsável autorizou expressamente nesta sessão: "Autorizo sempre, gravar regra. (Codex vai revisar e corrigir)". O Codex está autorizado a ler autos, imagens, extrações e minutas deste projeto nas sessões de chat em que o operador solicitar análise, revisão ou correção, e a produzir/corrigir as minutas correspondentes. Não pedir novamente confirmação de uso desta sessão/modelo para esses pedidos. Esta autorização expressa prevalece sobre as restrições genéricas de inferência externa nos adaptadores de skills e na seção 5 abaixo. Não autoriza publicação, envio a outros serviços/provedores, pesquisa de pessoas físicas ou alteração dos originais; as demais regras de sigilo, fontes, reserva e revisão humana permanecem aplicáveis. **Ampliação (19/11/2026):** o investigador determinou "Nova regra: as LLM podem sim processar os arquivos". A autorização acima vale, nos mesmos termos e limites, para os agentes LLM em nuvem que ele operar neste workspace (Claude, Codex/GPT, Antigravity/Gemini), inclusive nas sessões de plantão e no pedido do fluxograma (`agente-plantao.py pedir`). Esses agentes podem ler e processar autos, extrações, CSV, minutas e figuras do caso indicado. Ordem do fluxograma: Codex, depois Antigravity, depois o subagente do Claude e, por fim, o gerador local.

19. **Análise inclui relatório (determinação do investigador, 14/10/2026):** quando o operador pedir análise de um caso/O.S., a entrega inclui análise, redação, revisão e geração da **minuta do relatório de investigação policial em DOCX**. Não encerrar a demanda apenas com arquivos de análise, salvo pedido expresso de análise técnica isolada. Preservar os contratos exclusivos das etapas intermediárias: cada analista de bloco continua fazendo apenas sua etapa; a fila encadeia a redação e a revisão, sem duplicar o relatório em cada bloco.

20. **O.S. transcrita em Markdown (determinação do investigador, 14/10/2026):** ao extrair/importar os autos, localizar e transcrever fielmente as Ordens de Serviço em `01-extracao\<documento>\ordens-de-servico\`, com origem, páginas e índice rastreável. Procurar especialmente nas páginas finais, sem presumir que posição equivale à ordem mais recente. Conferir vigência pela data e pelo conteúdo, preservar as anteriores pertinentes e verificar continuações no PDF. Antes de redigir, ler a O.S. transcrita e registrar cada solicitação em `02-analise\solicitacoes-os.md`; a minuta responde cada item, e a revisão confere seu atendimento. Sem O.S. localizada ou com extração incompleta, não inventar seu conteúdo: registrar a lacuna e avisar o operador antes da redação.

21. **Extração enxuta (determinação de 27/10/2026):** novos PDFs geram somente Markdown como extração documental, sem tabelas/entidades CSV ou consolidação JSON derivados. Preservar PDFs originais, rastreabilidade por página, O.S. em Markdown e metadados/checkpoints essenciais consolidados. Não apagar por extensão: a limpeza autorizada remove somente derivados reconhecidos após arquivo de recuperação verificado e conferência de integridade; preservar dados incompletos/divergentes, relatórios, análises e estado necessário.

22. **Memória central (determinação de 27/10/2026):** iniciar pelo `MEMORIA.md` da raiz, ponto de entrada compartilhado de todos os agentes para as fontes canônicas. Regras em `AGENTS.md`; arquitetura/estado em `PRD.md` e documentos canônicos; tarefa/reserva na fila; lições genéricas aprovadas em `calibracao/licoes-aprendidas.md`. Não criar memórias concorrentes por agente/pasta nem duplicar regras. Fatos e contexto de cada O.S. ficam no próprio caso. Consolidar somente aprendizado genérico revisado com origem/data/evidência; nunca transferir autos ou dados pessoais para memória global. Registros históricos não prevalecem sobre determinação posterior explícita.

23. **Orquestração de agentes (determinação de 27/10/2026):** sempre há um coordenador responsável por delimitar escopo, atribuir/reservar tarefas, integrar, validar e comunicar o resultado. Ele pode criar executores de igual hierarquia/capacidade ou menor conforme necessário. A preferência vale por nível de capacidade em cada cliente, e não por nome de modelo (determinação de 04/12/2026): o mais capaz coordena, redige e revisa; o intermediário e o leve executam o que for compatível com sua capacidade. Na linha GPT a ordem é Astra, Sol, Terra e Luna; no Claude e no Gemini aplica-se a hierarquia equivalente, conferida no início da sessão, porque os nomes mudam. A tabela de níveis está na seção "Esquema de agentes" de `plugin\investigacao-cpj\commands\fluxo-ip.md` (`portatil\10-fluxo-completo.md`). Selecionar o menor custo de tokens que preserve eficiência e acerto; tarefas com incerteza ou maior risco sobem ao coordenador/modelo mais capaz. Auditoria independente da redação; nenhum agente aprova por mera confiança outro resultado sem evidência. Delegar instruções focadas e contexto mínimo, evitar trabalho e chamadas repetidos, respeitar reservas e persistir até concluir o escopo autorizado. Essa política não autoriza ativar provedores, trocar executor/modelo padrão ou realizar chamadas externas sem os consentimentos existentes; não criar projeto de orquestração concorrente. Não ultrapassar os limites do projeto ou acrescentar melhorias alheias ao pedido.

24. **Versão entregue e medição da confiabilidade (determinação do investigador, 16/11/2026):** o relatório convertido em **PDF** é a versão entregue. Calibração e medição usam esse PDF como gabarito; arquivo `FINAL` gerado sem edição do investigador não serve de gabarito. A cada entrega, medir quanto da primeira e da última minuta foi mantido (`plugin\investigacao-cpj\skills\relatorio-ip-fraude\scripts\medir_entrega.py <ID> --gravar`) e registrar somente os percentuais no próprio caso e no histórico de calibração. Meta: 80% ou mais da primeira minuta mantida. A medição imprime e grava apenas números, nunca trecho do relatório.

25. **Caminho do dinheiro da vítima e fluxograma obrigatório (determinação do investigador, 18/11/2026):** o relatório segue o valor que saiu da vítima, da conta remetente até o último destinatário perceptível. Em cada camada entra **só a parcela da vítima**; saldo preexistente, créditos de terceiros (inclusive de **outras vítimas** e outras entradas) e movimentações sem ligação com esse valor **não são alvo** e ficam fora do `02-analise\fluxo-financeiro.csv`, do texto e da figura. No **ponto de mistura** (conta que já tinha saldo ou recebeu outros créditos), pode-se seguir a saída imediatamente posterior com valor e horário compatíveis, lançando apenas a parcela da vítima como **hipótese** (`categoria_vinculo` = `hipotese_compativel`, seta tracejada, compatibilidade e lacuna de conciliação explicadas em `observacoes`); sem saída compatível, a conta da mistura é o último destino identificável. `camada` é obrigatória em todas as linhas. O **fluxograma é obrigatório** no relatório: só se dispensa quando os autos não trazem nenhum dado de movimentação, com a justificativa (20 caracteres ou mais) no campo `fluxograma_dispensa:` do cabeçalho da minuta. `categoria_vinculo` aceita só `documentado`, `hipotese_compativel` e `devolucao`. O gate da entrega (`conferir_minuta.py`, códigos `FLUXO_*`) barra o descumprimento; o `gerar_docx.py` não gera o DOCX sem o fluxograma quando o CSV do caso traz movimentação (ou está ilegível).

26. **Qualificação a levantar (determinação do investigador, 18/11/2026):** quando pessoa física ou jurídica citada no relatório não tiver qualificação nos autos (CPF/CNPJ, RG, filiação, nascimento, endereço) e ela precisar ser levantada, escreva logo após o nome o marcador `[INSERIR QUALIFICAÇÃO: NOME]`. O `gerar_docx.py` o imprime em **CAIXA ALTA, negrito e vermelho**, para o investigador localizar e preencher; o gate o mostra como `QUALIFICACAO_A_INSERIR` (revisar, não bloqueia). Não complete qualificação por dedução (regra 3); a OSINT de empresa da regra 10 continua valendo antes do marcador.

27. **Fluxo único da análise e do relatório (determinação do investigador, 18/11/2026):** qualquer agente (Claude, Codex/GPT, Gemini/Antigravity, Cline, modelo local) segue a mesma linha, nesta ordem, para ganhar velocidade sem perder qualidade. (a) **Preparar uma vez:** a extração em Markdown por página e a O.S. transcrita (regras 20 e 21) existem antes da análise; havendo extração, nenhum modelo relê o PDF inteiro, só a página que precisar conferir. (b) **Extrair em paralelo:** dividir a transcrição em blocos de páginas e entregar cada bloco a um executor de menor custo (regra 23; agentes `analista-documental` e `analista-financeiro`), que devolve somente fatos com origem (fato, valor, data, pessoa, conta, pág./fls.) nos arquivos de `02-analise\`; executor de bloco não redige relatório (regra 19). Em autos de até cerca de 100 páginas o coordenador lê a transcrição direto, sem blocos; a escala pelo tamanho, o nível de modelo de cada agente, o briefing e o retorno dos executores estão na seção "Esquema de agentes" de `plugin\investigacao-cpj\commands\fluxo-ip.md` (`portatil\10-fluxo-completo.md`). (c) **Redator único:** um só agente, o mais capaz disponível, redige a minuta inteira a partir dos arquivos de `02-analise\`, voltando à transcrição apenas para conferir; a redação nunca é repartida entre agentes, para preservar coesão e estilo (regra 13). (d) **Conferir por script:** o que os scripts conferem não se confia à leitura do modelo; sobre a minuta, rodar o gate (`conferir_minuta.py`, que inclui a conferência do caminho do dinheiro, códigos `FLUXO_*`), com até 3 voltas de correção e nova versão, e depois a conferência inversa (`conferir_inverso.py`). (e) **Revisão independente com limite:** outro agente (procedimento `revisar-relatorio`; agente `revisor-de-relatorio`) confronta a minuta com a O.S., os autos e as lições aprendidas e devolve só defeitos com evidência; o redator corrige. No máximo 2 rodadas de revisão; defeito que persistir vira ressalva e aviso ao operador, sem novo ciclo. **Sem subagentes**, o mesmo agente executa as etapas em sequência (seção 4) e faz a revisão como passagem nova, pela lista de `revisar-relatorio`, sem reaproveitar o raciocínio da redação. Esta regra não ativa provedor, não altera o encadeamento da Central nem dispensa O.S., gate ou revisão humana.

28. **Respostas concisas no chat (determinação do investigador, 20/11/2026):** as perguntas do operador a qualquer agente neste projeto, **fora de OCR, análise e elaboração de relatórios**, recebem sempre resposta concisa. A regra não alcança o conteúdo de OCR, análise e relatórios, que seguem suas regras próprias (13, 19 e 27), nem dispensa os avisos obrigatórios (regra 11) e as ressalvas de sigilo.

29. **Fluxo automático até o relatório pronto (determinação do investigador, 20/11/2026):** o fluxo completo do IP (`/fluxo-ip`, `portatil\10-fluxo-completo.md`, `cpj-fluxo-completo`) corre do processamento à baixa na fila (`fila-os.py concluir`) **sem pausas para confirmação**: diagnóstico do OCR, transcrição visual, análise, redação, gate, revisão independente, correções, fluxograma e DOCX seguem em sequência. Os dados do cabeçalho saem dos autos; o que faltar vai em vermelho no relatório (regras 11 e 26) e em `DADOS FALTANTES`, e as diligências próprias do investigador entram na revisão dele no Word. Interrompe-se só nos impedimentos das regras (O.S. de outro agente ou já com relatório, autos ausentes, sigilo/provedor), com `liberar --motivo` e aviso. A regra não dispensa O.S., gate, revisão independente nem a revisão e assinatura do investigador; `/entregar` e `/calibrar` continuam depois da entrega do PDF assinado (regra 24).

30. **PDF final só pelo investigador (determinação do investigador, 24/11/2026):** em todos os casos, o agente entrega o relatório em **DOCX**, e o PDF final é gerado somente pelo investigador, depois de revisar o DOCX no Word. A renderização que o agente faz para conferir a diagramação fica dentro de uma subpasta de conferência (`03-relatorios\conferencia-render-vNN\`), com o sufixo `-conferencia` no nome do PDF; na raiz de `03-relatorios` só entra o PDF do investigador, porque `medir_entrega.py` e `/entregar` tomam qualquer PDF dali como a versão entregue (regra 24).

Governança completa: `acervo\repo-ia-alandougs\governanca\seguranca-e-dados.md`.

## Como usar fora do Claude Code

- Onde estiver `/comando`, siga o texto daquele comando abaixo. Onde disser "skill X" ou "agente X", as instruções estão neste arquivo ou em `portatil\`.
- Scripts Python ficam em `plugin\investigacao-cpj\skills\<skill>\scripts\` (PowerShell, `python`). Sem execução de comandos, peça ao usuário para rodá-los.
- Sem subagentes: execute as etapas em sequência.

## Fonte: `plugin/investigacao-cpj/commands/relatorio-ip.md`

> Redige a minuta do Relatório de Investigação no modelo CPJ, revisa contra as fontes e gera o DOCX com timbre e assinatura

> **Antes de executar:** leia `MEMORIA.md` na raiz do workspace — entrada comum de todos os agentes — e as fontes vivas ali indicadas, em especial `AGENTS.md` (regras obrigatórias e sigilo) e `calibracao/licoes-aprendidas.md`. As regras vigentes prevalecem sobre este procedimento.

Elabore o relatório do caso: [ARGUMENTOS: informe o ID do caso (ex.: OS-123-2026) e observações]

Use a skill `relatorio-ip-fraude`.

1. Leia `calibracao\licoes-aprendidas.md`, `modelos\dados-padrao.json`, a análise do caso (`02-analise\`) e exemplos da mesma modalidade por autor e peso (`rag.py exemplos <modalidade> --autor "<investigador>" -n 3` — FINAL do sistema + referências importadas; só estilo/estrutura, nunca fatos). Fatos: somente os documentos do caso; bases de consulta não são fonte.
2. Se o investigador informou diligências próprias (consultas a sistemas, oitivas, campana), inclua **somente** o que ele informou. Se faltar dado do cabeçalho (O.S., delegado destinatário), use `{...}` e liste. No cabeçalho, o campo `referencia` leva **somente o número CNJ do processo judicial digital**, conferido nos autos (determinação do investigador de 25/11/2026; regra 15 de `AGENTS.md`); o número do IPe, do BO e do IP local fica fora desse campo. Defina `delegado_genero: M|F` pelos documentos do caso (Dr./Dra., "o/a Delegado/a"); não infira pelo nome; sem base, pergunte. Redija em **texto corrido**, sem tópicos; Resumo dos fatos compacto, com a dinâmica e os valores movimentados (AGENTS.md §1.12-1.13, §1.15).
2b. **A O.S. manda (AGENTS.md regra 17):** antes de redigir, identifique a O.S. vigente (geralmente a última) nos documentos do caso, extraia cada solicitação do Delegado para `02-analise\solicitacoes-os.md` e faça a minuta responder a todas. Sem O.S. localizada: pare e avise o operador em CAIXA ALTA. Cumpra todas as solicitações possíveis, escreva sempre de forma humanizada (texto corrido) e, se faltar CNPJ nos autos, obtenha-o por OSINT de empresa (`osint-empresas.md`) e use-o no contexto adequado.
2a. **Dados faltantes:** se faltar dado muito importante para autoria, materialidade ou circunstâncias, grave `02-analise\dados-faltantes.md` e avise o operador **em CAIXA ALTA** na resposta final (`DADOS FALTANTES — PROVIDENCIAR (OPERADOR)`), conforme `skills\analise-ip-fraude\references\dados-faltantes.md`. Não deduza; no relatório, só ressalva objetiva na Conclusão.
3. Grave `03-relatorios\minuta-vNN.md` e `rastreabilidade-vNN.md`; `caso.py status <ID> minuta`.
3b. **Gate de entrega:** rode `python "plugin\investigacao-cpj\skills\relatorio-ip-fraude\scripts\conferir_minuta.py" <ID> --modo entrega`. Para cada `BLOQUEIA`, volte à fonte e corrija a minuta em nova versão; nunca apague o dado só para passar, nunca invente referência nem complete dado. Repita até zero `BLOQUEIA`, no máximo 3 rodadas. Todo dado verificável (CPF, CNPJ, Pix, conta, telefone, placa, ID, R$) leva `(Fls. N)` na própria frase ou linha de tabela. Se restar bloqueio, não apresente a minuta como pronta: informe-o ao operador em CAIXA ALTA, com o que falta; liste os `REVISAR` para conferência humana.
4. execute as instruções do agente `revisor-de-relatorio` (seção neste arquivo ou em portatil\) → `revisao-vNN.md`. Corrija erros objetivos na minuta (mesma versão), rode o gate de novo (3b) se a minuta mudou e liste o que depende de decisão.
5. (Pasta real do caso: `casos\<ID>` ou, se já tiver baixa, `casos\<ID>-entregue`; confira com `caso.py pasta <ID>`.) Havendo movimentação financeira no caso (`02-analise\fluxo-financeiro.csv` conferido), acione o agente `gerador-fluxograma` passando o ID da O.S., o caminho do CSV e um novo caminho de PNG em `casos\<ID>\03-relatorios\`, e depois gere o DOCX (rascunho): `python "plugin\investigacao-cpj\skills\relatorio-ip-fraude\scripts\gerar_docx.py" "<minuta>" --fluxograma "<PNG>" --saida "casos\<ID>\03-relatorios\RELATORIO-<ID>-vNN.docx"` (sem `--fluxograma` apenas se `fluxograma_dispensa:` estiver preenchido na minuta, conforme AGENTS.md regra 25).
6. Apresente: caminho do DOCX, resumo da revisão, campos pendentes, dados críticos não conferidos e, **em CAIXA ALTA, os DADOS FALTANTES para o operador providenciar**. Diga que, após revisar/editar no Word e entregar, basta rodar `/entregar <ID>`.

## Fonte: `plugin/investigacao-cpj/agents/gerador-fluxograma.md`

> Gera o PNG do caminho do dinheiro para o relatório de investigação policial da CPJ. Acione após a conferência do fluxo financeiro e antes de gerar o DOCX.

Leia `MEMORIA.md` e a regra 25 de `AGENTS.md`. Receba do redator o ID da O.S. reservada, o caminho do `02-analise/fluxo-financeiro.csv` conferido e o caminho de saída do PNG dentro de `03-relatorios` do mesmo caso. Use somente esses caminhos. Se o CSV estiver ausente, vazio, ilegível ou ainda não tiver sido conferido, comunique a pendência ao redator.

Execute o gerador local a partir da raiz do workspace, com os caminhos reais informados e entre aspas. Use um novo nome de arquivo se o PNG já existir.

```powershell
.venv/Scripts/python.exe -B plugin/investigacao-cpj/skills/relatorio-ip-fraude/scripts/gerar_diagrama_financeiro.py "<CSV>" "<PNG>" --caso "<ID>"
```

Use o CSV como entrada direta do script. Preserve valores, destinatários e a distinção entre transferências documentadas e hipóteses, representadas por setas tracejadas. Mantenha os dados do caso em disco e use apenas a renderização local.

Confirme que o comando terminou com sucesso e que o PNG foi criado e pode ser aberto. Devolva apenas o caminho do PNG e eventual pendência. O redator inclui a imagem na nova versão do relatório com `gerar_docx.py --fluxograma "<PNG>"` e confere a inserção no DOCX.

## Fonte: `plugin/investigacao-cpj/skills/relatorio-ip-fraude/SKILL.md`

> Redige o Relatório de Investigação no modelo oficial da CPJ (timbre SSP/PCSP, DEINTER 8, Seccional de Presidente Prudente) para inquéritos de fraude e estelionato, a partir da análise rastreável do caso - minuta Markdown com rastreabilidade por página, revisão, e geração do DOCX com timbre, dados do procedimento e assinatura. Use quando o usuário pedir "faz o relatório", "relatório de investigação do IP", "minuta do relatório", "gera o docx", "relatório para o delegado" em caso de estelionato, golpe, fraude eletrônica ou Pix.

## Relatório de Investigação — IP de fraude/estelionato (modelo CPJ)

> **Antes de executar:** leia `MEMORIA.md` na raiz do workspace — entrada comum de todos os agentes — e as fontes vivas ali indicadas, em especial `AGENTS.md` (regras obrigatórias e sigilo) e `calibracao/licoes-aprendidas.md`. As regras vigentes prevalecem sobre este procedimento.

Produz a minuta do relatório **sobre a análise já feita** (`02-analise\`), nunca direto do PDF bruto. Estilo e estrutura seguem o **modelo DOCX do investigador** (`modelos\MODELO RELATORIO DE INVESTIGACAO - CPJ 2026.docx`) e o "Modelo Alan" da skill `relatorio-investigacao-policial` (método PTCFREE). Onde divergirem, **prevalece o modelo DOCX**.

### Antes de redigir (obrigatório)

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

### Esquio PTCFREE (interno, não exibir)

- **P:** Investigador de Polícia Alan Douglas Silva, CPJ Presidente Prudente, atuando por Ordem de Serviço do Delegado.
- **T:** Relatório de investigação do IP/BO indicado.
- **C:** fraude/estelionato; modalidade; diligências e análises efetivamente realizadas (consultas, análise dos autos, extratos, comprovantes).
- **F:** modelo CPJ (abaixo).
- **R:** sem invenção; sem atribuição de culpa; fato × relato × indício × conclusão; placeholders `{...}` para o que faltar.
- **E:** relatórios `-FINAL` anteriores e referências importadas (por autor e peso) + lições de calibração.
- **S:** objetivo, direto, institucional, primeira pessoa discreta ("venho apresentar", "foi realizada análise"), sem retórica.

### Estrutura da minuta (`03-relatorios\minuta-vNN.md`)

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

### RESUMO DOS FATOS
### DILIGÊNCIAS REALIZADAS
### CONCLUSÃO
```

Os campos do cabeçalho e as três seções são exatamente os lidos pelo `scripts\gerar_docx.py`. O título, saudação, fecho, assinatura e destinatário já estão no modelo DOCX — **não repita** no corpo.

#### Conteúdo das seções (regras do modelo CPJ)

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

#### Estilo (mão do investigador) e tratamento

- **Texto corrido**, voz do investigador (primeira pessoa discreta, direta, jurídica e humana). Sem tópicos, listas, negritos de abertura ("**Claudia (Inter).**") ou frases paralelas em série, para que o texto não pareça gerado por IA. Frases variadas, sem jargão desnecessário, sem adjetivação.
- **Delegado(a):** o modelo DOCX traz "(A)" nas flexões; `gerar_docx.py` corrige saudação e endereçamento final pelo campo `delegado_genero` (M: "EXCELENTÍSSIMO SENHOR DOUTOR DELEGADO DE POLÍCIA," e "Ao Excelentíssimo Sr. Dr. / NOME / Delegado de Polícia / Central de Polícia Judiciária"; F: "EXCELENTÍSSIMA SENHORA DOUTORA DELEGADA DE POLÍCIA," e "À Excelentíssima Sra. Dra. / NOME / Delegada de Polícia / Central de Polícia Judiciária"). Descubra o gênero nos documentos do caso; não infira pelo nome.
- **Formatação de texto no DOCX (Regra mandatória do investigador):**
  - **Nomes de pessoas e empresas:** sempre em **NEGRITO E CAIXA ALTA** (ex.: `**JOÃO DA SILVA**`, `**BANCO BRADESCO S.A.**`).
  - **Demais informações importantes:** destacadas em negrito normal (`**dado**`).
  - **Informações super relevantes:** grifadas de amarelo (use a marcação `==texto super relevante==`).
  - **Informações que o investigador deva obter ou preencher manualmente:** escritas em **CAIXA ALTA E EM VERMELHO** para alertar (use a marcação `[PESQUISAR: QUALIFICAÇÃO COMPLETA]`, `[OBTER: COMPROVANTE]`, `{PREENCHER: DADO EM FALTA}`).

#### Citações

- No texto do relatório, cite **fls. dos autos** só em pontos de muita relevância e nos dados financeiros: `(fls. 45)`. Sem fls., use `(pág. 45 do arquivo)` e marque a pendência. A rastreabilidade completa fica em `rastreabilidade-vNN.md`, não no texto.
- Gere junto `03-relatorios\rastreabilidade-vNN.md`: `| trecho do relatório | fonte (pág./fls.) | natureza | conferido? |` para cada afirmação material.

- **Dado verificável sempre leva citação:** toda frase ou linha de tabela que contenha CPF, CNPJ, chave Pix, agência/conta, telefone, placa, ID de transação ou valor em R$ termina com as folhas no formato da regra 13 do `AGENTS.md`: `(Fls. 30)` ou `(Fls. 30-31)`. Isso não contraria "fls. só em pontos de muita relevância e dados financeiros": dado verificável é sempre ponto relevante. No texto do relatório não se usa "pág."; nesse ponto, esta regra prevalece sobre o parágrafo anterior.
- **Mapa de folhas (o gate depende dele):** ao final de `rastreabilidade-vNN.md`, acrescente a seção `## Mapa de folhas` com a tabela `| Fls. | Pág. do PDF | Documento |`, uma linha para cada folha citada na minuta (ex.: `| 30 | 32 | ip-principal |`; verso: `| 30v | 33 | ip-principal |`). Documento = nome da pasta em `01-extracao` (pode ficar vazio se houver um só documento). Confira cada folha na imagem ou no carimbo da página; nunca presuma que folha = página. Folha sem linha no mapa não é conferida pelo gate (`CITA_SO_FLS`).

### Fluxo

1. Minuta `minuta-vNN.md` + `rastreabilidade-vNN.md` (NN = próxima versão livre). `caso.py status <ID> minuta`.
1b. **Gate de entrega (obrigatório antes da revisão, do DOCX e de apresentar a minuta ao operador).** Rode:

```powershell
python "plugin\investigacao-cpj\skills\<skill>\scripts\conferir_minuta.py" <ID> --modo entrega
```

O script grava `conferencia-vNN.md/.json` ao lado da minuta e sai com código 1 se houver `BLOQUEIA`. Para cada `BLOQUEIA`, volte à fonte (`01-extracao\<documento>\transcricao.md`), corrija a minuta gravando nova versão (NN = próxima versão livre) e rode o gate de novo. **Nunca** apague o dado só para passar no gate, **nunca** invente referência, nunca complete dado. Repita até zero `BLOQUEIA`, no máximo 3 rodadas. Se restar bloqueio, a minuta **não é apresentada como pronta**: leve ao operador os bloqueios restantes em CAIXA ALTA, com o que falta. Os itens `REVISAR` não bloqueiam; liste-os para conferência humana.
1c. **Conferência inversa e prontidão (MQ13 e MQ14).** Com o gate fechado (até 3 voltas: corrigir → nova versão → gate), confira o sentido inverso — dado financeiro das folhas dos autos que ficou fora da minuta:

```powershell
python "plugin\investigacao-cpj\skills\<skill>\scripts\conferir_inverso.py" <ID>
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
python "plugin\investigacao-cpj\skills\<skill>\scripts\gerar_docx.py" "casos\<ID>\03-relatorios\minuta-vNN.md" --saida "casos\<ID>\03-relatorios\RELATORIO-<ID>-vNN.docx"
## rascunho sem assinatura: acrescente --sem-assinatura
```

O script preserva timbre, rodapé (paginação automática) e assinatura do modelo, atualiza a data do rodapé e lista campos que ficaram com texto-guia.
5. Quando o usuário disser que o relatório foi entregue/finalizado: copie a versão final para `RELATORIO-<ID>-FINAL.md` (e, se ele editou o DOCX, extraia o texto do DOCX final para esse `.md`), rode `caso.py relatorio <ID> ...` e `caso.py status <ID> entregue` (skill `base-cpj`) e sugira `/calibrar <ID>`.

### Nunca

- Inventar fatos, fls., qualificação, diligências, consultas, números de procedimento ou dispositivos legais.
- "Criminoso", "autor comprovado", "golpista", "culpado". Use "investigado(a)", "titular da conta destinatária", "suposto autor".
- Afirmar quebra de sigilo, medida cautelar ou consulta que não conste como realizada/autorizada.
- Levar dado crítico não conferido à conclusão sem marcá-lo.
- Usar base de consulta (`consulta\`) ou relatório de referência/exemplo como fonte de fato, qualificação ou antecedente.






### O.S. transcrita em Markdown — determinação de 14/10/2026

Antes da consolidação, redação ou revisão, leia `01-extracao/<documento>/ordens-de-servico/indice.json` e os Markdown ali indicados. Se a extração for anterior a esse recurso, gere-os localmente com `python plugin/investigacao-cpj/skills/pdf-autos-policiais/scripts/ordens_servico.py "casos/<ID>/01-extracao/<documento>"`. A rotina preserva os trechos e as páginas, começando a busca no fim dos autos; não confunde a posição com a data de vigência. Confira a O.S. principal pela data e pelo conteúdo, eventuais ordens anteriores pertinentes e continuações no PDF. A transcrição automática é candidata e precisa de conferência documental.

Registre cada solicitação, trecho e página/fls. em `02-analise/solicitacoes-os.md`. A redação responde cada solicitação e indica onde foi atendida; a revisão confere todos os itens contra a própria O.S. e reprova omissões. Sem localizar a ordem, não redija por inferência: registre DADOS FALTANTES — PROVIDENCIAR (OPERADOR). Pedidos de análise do operador incluem o relatório DOCX; essa regra não amplia a tarefa exclusiva de cada analista de bloco.

## Fonte: `plugin/investigacao-cpj/skills/relatorio-ip-fraude/references/modelo-cpj.md`

## Modelo CPJ 2026 — estrutura extraída do DOCX do investigador

Fonte: `modelos\MODELO RELATORIO DE INVESTIGACAO - CPJ 2026.docx` (A4, margens 2 cm, Arial 12, justificado).

### Cabeçalho (timbre — preservado pelo gerador)

Brasão + tabela: SECRETARIA DA SEGURANÇA PÚBLICA / POLÍCIA CIVIL DO ESTADO DE SÃO PAULO / Departamento de Polícia Judiciária de São Paulo Interior 8 – DEINTER 8 / Delegacia Seccional de Polícia de Presidente Prudente / Central de Polícia Judiciária.

### Rodapé (preservado)

Endereço e telefones da CPJ; data (texto fixo, atualizado por `data_rodape`); "Página X de Y" (campos automáticos).

### Corpo

| Ordem | Elemento | Formato | Campo da minuta |
|---|---|---|---|
| 1 | RELATÓRIO DE INVESTIGAÇÃO | centralizado, negrito, 16 pt | — |
| 2 | Ordem de Serviço: … | negrito | `ordem_servico` |
| 3 | Referência: <número CNJ do processo judicial digital> (determinação do investigador, 25/11/2026: só o número CNJ, conferido nos autos; IPe, BO e IP local ficam fora) | negrito | `referencia` |
| 4 | Natureza: {tipificação que constar nos autos} | negrito | `natureza` |
| 5 | Investigado (s): … | negrito | `investigados` |
| 6 | Vítima(s): … | negrito | `vitimas` |
| 7 | Local: {endereço dos fatos} | negrito | `local` |
| 8 | Data dos Fatos: … | negrito | `data_fatos` |
| 9 | EXCELENTÍSSIMO (A) SENHOR (A) DOUTOR (A) DELEGADO (A) DE POLÍCIA, — ajustado pelo gênero: **M** "EXCELENTÍSSIMO SENHOR DOUTOR DELEGADO DE POLÍCIA,"; **F** "EXCELENTÍSSIMA SENHORA DOUTORA DELEGADA DE POLÍCIA," | negrito | `delegado_genero` |
| 10 | Cumprimento respeitosamente Vossa Excelência e venho apresentar este relatório de investigação, conforme segue: | — | — |
| 11 | **RESUMO DOS FATOS** | negrito | `## RESUMO DOS FATOS` |
| 12 | **DILIGÊNCIAS REALIZADAS** | negrito | `## DILIGÊNCIAS REALIZADAS` |
| 13 | **CONCLUSÃO** | negrito | `## CONCLUSÃO` |
| 14 | Portanto, submeto o presente relatório… / Era o que me cumpria informar. É o relatório. | — | — |
| 15 | [local, Estado], {data} | à direita | `local_data` |
| 16 | Assinatura (imagem) / Alan Douglas Silva / Investigador de Polícia | centralizado | — |
| 17 | Endereçamento final por gênero — **M** "Ao Excelentíssimo Sr. Dr. / NOME / Delegado de Polícia / Central de Polícia Judiciária"; **F** "À Excelentíssima Sra. Dra. / NOME / Delegada de Polícia / Central de Polícia Judiciária" | negrito | `delegado`, `delegado_genero` |

### Instruções do próprio modelo (normativas para a redação)

- **Resumo dos fatos:** resumir os fatos investigados (BO, autos, IP, quebras de sigilo bancário/fiscal etc.) em **brevíssima síntese**; se declarado, descrever o que foi solicitado na Ordem de Serviço pela autoridade policial.
- **Diligências realizadas:** elencar e descrever as diligências, dados analisados e obtidos; qualificação (nome, RG, CPF, filiação, naturalidade, endereços, telefone); **cruzar dados**; **percorrer o caminho do dinheiro (vítima, conta de passagem, até chegar ao destinatário)**, identificando supostos autores; **elaborar planilha** se necessário à demonstração da dinâmica financeira; analisar e descrever fotos ou vídeos.
- **Conclusão:** breve descrição do resultado. Sugestão de providências **delimitada ao objetivo da Ordem de Serviço e ao escopo da investigação** (ex.: em caso especial e cabível, representação por quebra de sigilo bancário/fiscal do investigado; busca e apreensão domiciliar quando preenchidos os requisitos) — **sempre ponderar; preferível não sugerir, deixando o delegado atuar em sua discricionariedade.**

Nos pontos que alteram, prevalecem sobre estas instruções as lições de 02/12/2026 e 04/12/2026 em `calibracao\licoes-aprendidas.md`: a vítima não é qualificada e a qualificação que já consta dos autos não se repete; a Conclusão não diz que a qualificação não foi obtida quando ela consta do relatório; o texto é humanizado, conciso, direto, objetivo e claro, sem informação redundante ou dispensável.

## Fonte: `plugin/investigacao-cpj/skills/analise-ip-fraude/references/dados-faltantes.md`

## Dados faltantes: como identificar e avisar o operador

**Regra do investigador (28/09/2026), vale para qualquer agente ou LLM** ao analisar, pesquisar ou redigir relatório: se faltar dado **muito importante** para apurar a infração penal, sua **materialidade, autoria e circunstâncias** (CF, art. 144, § 4º; CPP, art. 6º), o agente **não completa, não deduz e não inventa**: **avisa o operador em CAIXA ALTA**, para que ele providencie em sistemas policiais e/ou fora deles (qualificações, objetos, pessoas, empresas, telefones etc.).

### Quando é "muito importante"
Só o que muda a resposta da O.S. ou o rumo da investigação, por exemplo:
- **Autoria:** quem está por trás de conta, telefone, perfil, chave Pix, empresa ou veículo; destinatário final do dinheiro sem qualificação nos autos; nome que aparece em mais de uma cadeia.
- **Materialidade:** comprovante/extrato/imagem/laudo que sustenta o fato e não está nos autos; período do extrato que não cobre o fato; valor divergente sem explicação.
- **Circunstâncias:** local, data/hora, meio (telefone/IP/aparelho), vínculo entre investigados, existência de outros inquéritos ou vítimas.
- **Identificação:** CPF/RG/filiação/endereço/telefone de investigado ou destinatário; homônimo a afastar.
Não avisar por detalhe irrelevante, formalidade sem efeito ou curiosidade.

### Como avisar (formato)
No final da resposta ao operador **e** em `02-analise\dados-faltantes.md`, sob o título exato **DADOS FALTANTES — PROVIDENCIAR (OPERADOR)**, tudo em **CAIXA ALTA**, ordenado por importância, cada item com: **O QUE FALTA — ONDE/COMO OBTER — POR QUE IMPORTA (uma linha)**. Máximo de itens úteis (em regra até 8); sem sugerir medida que é do delegado decidir: indique a **via** (consulta em sistema, ofício, ordem judicial) apenas para orientar o operador.

Exemplo do formato (fictício):
```
DADOS FALTANTES — PROVIDENCIAR (OPERADOR)
1. QUALIFICAÇÃO COMPLETA E ANTECEDENTES DE <NOME/CPF COMO CONSTA> — CONSULTA EM SISTEMAS POLICIAIS — DESTINATÁRIO FINAL DE R$ X SEM QUALIFICAÇÃO NOS AUTOS.
2. EXTRATO DA CONTA <BANCO/AGÊNCIA/CONTA> NO PERÍODO <...> — ORDEM JUDICIAL DE QUEBRA DE SIGILO (NÃO CONSTA DOS AUTOS) — FECHA O CAMINHO DO DINHEIRO.
```

### Onde costuma estar o dado (para orientar o operador)
- **Sistemas policiais/estatais (consulta pelo operador):** antecedentes, mandados, qualificação e endereços de pessoas; titularidade e restrições de veículo; RG/IIRGD; registros de ocorrências/inquéritos; cadastros locais (ex.: Muralha Paulista, INFOSEG/SINESP, Detran/RENAVAM) — **confirmar quais o operador acessa**.
- **Ofício (sem ordem judicial), quando a lei permitir:** dados cadastrais de titular (qualificação, filiação, endereço) a banco, operadora, provedor — Lei 12.850/2013, art. 15 (ver `osint-policial\references\base-legal-e-limites.md`).
- **Ordem judicial (representação):** extratos e movimentação bancária, registros de conexão/acesso e conteúdo, localização/ERB, quebra de sigilo telemático, busca e apreensão.
- **Requerimento cautelar de guarda de registros** ao provedor (Marco Civil, arts. 13, § 2º, e 15, § 2º), com pedido judicial em seguida.
- **Fontes abertas (OSINT):** empresa, sócios, endereço, presença digital, processos públicos, domínio, anúncio (ver skill `osint-policial`).
- **Diligência de campo/oitiva:** local, câmeras, testemunha, comprovantes em posse da vítima, aparelho, prints e conversas originais.
- **Perícia:** exame do aparelho, laudo de imagem/áudio, extração de dados.

### Onde o aviso aparece
1. **Sempre** na resposta final ao operador (em CAIXA ALTA).
2. Em `02-analise\dados-faltantes.md` (mesmo texto).
3. No relatório: **não** vira lista nem sugestão de providência; a lacuna aparece como **ressalva objetiva** na Conclusão ("os autos não trazem…"), em texto corrido. Se o dado faltar no cabeçalho ou em qualificação essencial, use `{...}` e avise em CAIXA ALTA. A ressalva de qualificação vale só para quem continua sem ela ao fechar a minuta: obtida a qualificação, retire-a da Conclusão. A vítima não é qualificada no relatório, e a falta da qualificação dela não é dado faltante (lições de 02/12 e 04/12/2026 em `calibracao\licoes-aprendidas.md`).

## Instantâneo de `calibracao/licoes-aprendidas.md` (versão viva: o próprio arquivo no workspace)

## Lições aprendidas — relatórios de investigação (fraude/estelionato)

Este documento é lido **obrigatoriamente antes** de qualquer análise documental ou redação de minuta de relatório policial.
Contém unicamente **regras genéricas e acionáveis** derivadas da prática cotidiana e das calibragens do investigador de polícia — **sem nomes, números, chaves Pix, contas bancárias ou dados pessoais de casos**.

---

### 1. Ciclo Contínuo de Calibração Fática (Word → Lições Aprendidas)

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

### 2. Convenções do Ambiente e Metas

- **2026-09-27 · investigador · Padrão de ID de caso:** Padrão canônico `OS-<nº>-<ano>` (ex.: `OS-123-2026`).
- **2026-09-27 · investigador · Meta de produção:** 30 a 50 relatórios/mês (meta de referência 40 em `producao/config.json`); inquéritos policiais típicos de 100 a 300 páginas.
- **2026-09-29 · investigador · Fila de O.S. (1 agente por O.S.):** Reserva obrigatória via `fila-os.py` com expiração de 4 horas; quadro em `_CONTROLE-OS.md`.

---

### 3. Estrutura e Modelo Oficial CPJ 2026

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

### 4. Estilo, Redação e Apresentação Visual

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

### 5. Análise Financeira e Reconstituição de Contas

- **2026-09-27 · acervo · Diferenciação entre autoria e conta de passagem:** O titular da conta bancária recebedora do Pix/TED não é automaticamente o autor do crime; deve ser qualificado como "titular da conta destinatária" ou "possível conta de passagem (laranja)".
- **2026-09-28 · investigador · Proibição absoluta de dedução de dados bancários:** Nunca completar dígitos incertos ou incompletos de CPF, agência, conta ou chave Pix por dedução lógica. Indicar o dígito ilegível com `?` e alertar em caixa alta para ofício à instituição financeira.
- **2026-09-29 · investigador · Reconciliação de valores:** O prejuízo alegado pela vítima deve ser sempre confrontado com o prejuízo documentado nos comprovantes de transferência anexados aos autos.
- **2026-11-18 · investigador · Só o dinheiro da vítima (regra 25):** O alvo é o valor que saiu da vítima, camada a camada, até o último destinatário perceptível. Saldo que já estava na conta de passagem, créditos de outras origens e repasses maiores que a parcela recebida da vítima não entram no fluxo, no texto nem no fluxograma. No ponto de mistura, só a saída imediatamente posterior com valor e horário compatíveis, pela parcela da vítima e marcada como hipótese (seta tracejada). O fluxograma é obrigatório.
- **2026-11-24 · investigador · Reiteração: só o dinheiro da vítima e texto conciso:** Valores de outras vítimas e outras entradas são acessórios e ficam fora do rastreio, do texto e do fluxograma; persegue-se só o dinheiro da vítima, da origem ao destino final detectado. Todos os relatórios em texto conciso. Imagens preferencialmente em PNG/JPG; SVG só quando o modelo não gera imagem nativamente (caso do Claude).

---

### 6. Pesquisa em Fontes Abertas (OSINT Policial)

- **2026-09-28 · investigador · OSINT estrita de Pessoas Jurídicas (Regra 10):** Empresas citadas nos autos sem qualificação completa podem ser pesquisadas em fontes abertas oficiais (Receita Federal / Jucesp / Sintegra) para confirmação de CNPJ, quadro societário e endereço, confirmando por no mínimo duas fontes e citando a origem.
- **2026-09-28 · governança · Sigilo de Pessoas Físicas:** É categoricamente proibido enviar à internet nomes, CPFs ou dados de pessoas físicas citadas nos autos. Pessoas físicas só podem ser pesquisadas com autorização e requisição expressa e fundamentada da autoridade policial.

---

### 7. Erros Recorrentes da IA a Evitar

- Não fundir homônimos: nomes semelhantes sem o mesmo CPF ou filiação documental não podem ser associados no relatório.
- Não ignorar carimbos digitais ao calcular densidade textual de páginas de inquérito escaneadas.
- Não presumir a conclusão do inquérito: toda saída é minuta técnica submetida à decisão da Autoridade Policial.
- Não deixar resíduos de formatação ou marcadores do modelo de redação (como `(A)`, `A(o)`, `{...}`, `[nº...]`) no texto submetido ao Investigador.
