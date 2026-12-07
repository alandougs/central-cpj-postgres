# Registrar a entrega (baixa na produção)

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

## Fonte: `plugin/investigacao-cpj/commands/entregar.md`

> Registra a entrega do relatório (versão final), atualiza produção, índice RAG e painel

> **Antes de executar:** leia `MEMORIA.md` na raiz do workspace — entrada comum de todos os agentes — e as fontes vivas ali indicadas, em especial `AGENTS.md` (regras obrigatórias e sigilo) e `calibracao/licoes-aprendidas.md`. As regras vigentes prevalecem sobre este procedimento.

Registre a entrega do caso: [ARGUMENTOS: informe o ID do caso (ex.: OS-123-2026) e observações]

A baixa também acontece sem este comando: arquivo com `FINAL` no nome em `03-relatorios\` (automática no `indexar.py`) ou botão *Dar baixa* na Central. Se `caso.json` já tiver `baixa`, não duplique: apenas confira e siga para o passo 4.

1. Identifique a versão final: o DOCX indicado ou o `RELATORIO-<ID>-vNN.docx` mais recente em `casos\<ID>\03-relatorios\` (o investigador pode tê-lo editado no Word).
2. Extraia o texto do DOCX final com python-docx para `03-relatorios\RELATORIO-<ID>-FINAL.md` (com o cabeçalho YAML da minuta: caso, versao, modalidade, data). Esse arquivo é o exemplo aprovado usado pelo RAG e pela calibração.
3. `caso.py relatorio <ID> --arquivo RELATORIO-<ID>-FINAL.md --versoes <nº de minutas> [--data ...]`, `caso.py status <ID> entregue --origem agente --arquivo RELATORIO-<ID>-FINAL.md [--data ...]` e, se ainda não preenchido, `caso.py set <ID> resultado.autoria=identificada|indicios|nao_identificada resultado.sugestoes_providencias=true|false`.
4. `indexar.py` e `gerar_painel.py` (scripts em `plugin\investigacao-cpj\skills\base-cpj\scripts\`).
5. Se o caso veio de uma O.S. da fila e ainda estiver reservado: `python ferramentas\fila-os.py concluir <nº> --agente <nome> --docx "<DOCX final>"`.
6. Responda: produção do dia e do mês × meta (de `producao\base.json`) e sugira `/calibrar <ID>` se o DOCX final difere da minuta.

## Fonte: `plugin/investigacao-cpj/skills/base-cpj/SKILL.md`

> Base de dados local do workspace CPJ - registro de casos (caso.json), estatística de produção, índice RAG (busca por trecho com página/fls.), cruzamento de CPF/chave Pix/conta/telefone entre IPs e painel de produção. Use quando o usuário pedir "cria o caso", "atualiza o status", "minha produção", "estatística do mês", "painel", "quantos relatórios", "pesquisa na base", "busca nos IPs", "essa chave Pix aparece em outro caso?", "cruza com outros inquéritos", "exemplos de relatórios anteriores", ou ao fim de cada etapa do pipeline.

## Base CPJ — casos, estatística, RAG e painel

> **Antes de executar:** leia `MEMORIA.md` na raiz do workspace — entrada comum de todos os agentes — e as fontes vivas ali indicadas, em especial `AGENTS.md` (regras obrigatórias e sigilo) e `calibracao/licoes-aprendidas.md`. As regras vigentes prevalecem sobre este procedimento.

Todo o conteúdo do workspace é a base de dados. **Fonte da verdade:** `casos\<ID>\caso.json` (um por caso) + os arquivos Markdown/CSV do caso. Tudo o mais é derivado e pode ser regenerado a qualquer momento.

**Pasta do caso com baixa (PE01, 24/11/2026):** com status `entregue`, a pasta passa a se chamar `casos\<ID>-entregue` (ex.: `OS-0000-2099-entregue`); a reabertura retira o sufixo. O ID em `caso.json` não muda. Onde este texto diz `casos\<ID>\`, use a pasta real: `python "$B\caso.py" pasta <ID>`. Renomeação que falhar (arquivo aberto no Word, por exemplo) é refeita por `python "$B\caso.py" sincronizar-pastas` (use `--simular` para só listar), pelo `indexar.py` e na partida da Central.

Scripts em `scripts\` (ao lado deste SKILL.md). Em PowerShell: `$B = "plugin\investigacao-cpj\skills\<skill>\scripts"`.

### 1. Registro de casos — `caso.py`

```powershell
python "$B\caso.py" novo --os "142/2026" --bo "AB1234/2026" --ip "1234/2026" --processo "1500123-45.2026.8.26.0482"   # -> casos\OS-142-2026
python "$B\caso.py" status OS-142-2026 em_analise            # grava a data de hoje na etapa
python "$B\caso.py" ip OS-142-2026 "casos\OS-142-2026\01-extracao\<documento>\relatorio_extracao.json"
python "$B\caso.py" set OS-142-2026 modalidade=falso-parente financeiro.valor_rastreado=15800.50 resultado.autoria=indicios
python "$B\caso.py" relatorio OS-142-2026 --arquivo RELATORIO-OS-142-2026-FINAL.md --versoes 2 --paginas 6
python "$B\caso.py" listar --status minuta
```

- **Baixa na produção** (= status `entregue`, com `caso.json["baixa"]` = data + origem): (1) **automática** quando existir arquivo com `FINAL` no nome em `03-relatorios\` (docx/pdf/md) — aplicada pelo `indexar.py`, com a data do arquivo; (2) **Central CPJ** → botão "Dar baixa"; (3) **agente** → `/entregar` (`--origem agente`). Desfazer a baixa volta o caso para `minuta` e ignora aquele arquivo FINAL até surgir outro.
- **Status (nessa ordem):** `recebido → extraido → em_analise → analisado → minuta → entregue` (+ `devolvido`, `arquivado`). Cada troca grava a data — é o que mede prazo e produção diária.
- **ID do caso = Ordem de Serviço** (`142/2026` → `OS-142-2026`). BO, IP e processo ficam em campos próprios e são pesquisáveis (Central CPJ → Casos).
- `modalidade`: códigos de `analise-ip-fraude\references\tipologia-golpes.md`.
- `resultado.autoria`: `identificada` | `indicios` | `nao_identificada`.
- `vitimas`/`investigados`: nomes como constam (listas separadas por vírgula no `set`). Não aparecem no painel.
- `horas_trabalho`: opcional, se o usuário quiser medir esforço.

### 2. Indexar — `indexar.py` (base + RAG)

```powershell
python "$B\indexar.py"          # incremental; --tudo para reconstruir
```

Gera `producao\base.json`/`base.csv` (uma linha por caso, abre no Excel) e atualiza `rag\cpj.sqlite` (trechos com caso, tipo, página, fls., modalidade; entidades para cruzamento). Rode após cada etapa concluída.

### 3. Buscar (RAG) — `rag.py`

```powershell
python "$B\rag.py" buscar "falsa central transferência" --tipo relatorio -n 5
python "$B\rag.py" buscar "chave aleatória" --caso OS-142-2026
python "$B\rag.py" entidade "123.456.789-00"
python "$B\rag.py" cruzar OS-142-2026          # conexões com outros IPs
python "$B\rag.py" exemplos falso-parente --autor "Alan Douglas Silva" -n 3   # FINAL + referências, por modalidade/autor/peso
python "$B\rag.py" pessoas --nome "maria souza" --mae "ana"   # pesquisa relacional (pessoas.csv dos casos + bases de consulta)
```

#### Pessoas, bases de consulta e referências

- **Pessoas dos autos:** `casos\<ID>\02-analise\pessoas.csv` (gerado pela análise; formato fixo na skill `analise-ip-fraude`) → tabela `pessoas` e grafo de vínculos no `indexar.py`.
- **Bases de consulta** (Muralha Paulista, fichas de sistemas — Excel, CSV, Word, PDF, TXT ou texto colado): `consulta.py importar <arquivo> --nome "<base>"`, `consulta.py listar`, `consulta.py remover <id>` (ou Central → Sistema). Antecedentes ficam com a situação classificada (`confirmado`, `indeterminado`, `historico`, `negado`) e o trecho original. **Somente pesquisa** — nunca fonte de análise ou relatório.
- **Relatórios de referência** (anteriores, do investigador ou de colegas): `referencias.py importar <arquivo> --autor "<Nome>" --modalidade <código> --peso 1-5`, `listar [--autor]`, `atualizar <REF_ID> --peso N`, `remover <REF_ID>`. Entram em `rag.py exemplos` e na calibração como **estilo/estrutura**, nunca como fatos.

#### Progresso de tarefas de IA

`python "$B\progresso.py" <ID> <0-100> "<etapa>"` grava `casos\<ID>\ia-progresso.json` (barra de progresso do executor automático). Agentes de plantão em chat usam `ferramentas\agente-plantao.py progresso <PEDIDO> ...` (ver `PROMPT-AGENTE-PLANTAO.md`).

Regras de uso do RAG:
- Resultado de busca é **ponteiro**, não fonte: abra o arquivo/página indicado e confira antes de afirmar qualquer coisa.
- Conexão entre casos (mesma chave Pix, conta, CPF, telefone) é **indício de vinculação a verificar**, nunca conclusão; cite os dois casos e páginas.
- Relatórios de outros casos servem de exemplo de **estilo/estrutura**; nunca transporte fatos de um caso para outro.
- Busca híbrida disponível: `rag.py buscar --modo auto|lexical|semantico|hibrido` (`auto` é o padrão e usa a híbrida quando a base tem vetor na maior parte dos trechos (90%), caindo para a textual abaixo disso); os vetores vêm de `indexar.py --embeddings` (`--reembeddings` regera) com modelo local, sem rede após o primeiro download, e a dependência é opcional — sem ela a busca textual continua inteira (detalhes em `rag/README.md`). Trecho achado só por proximidade de sentido não contém os termos pesquisados e não prova nada: a busca avisa quando isso ocorre e, como em qualquer resultado, confira o arquivo e a página antes de afirmar.

### 4. Central CPJ e painel

A **Central CPJ** (`Central CPJ.bat` → http://127.0.0.1:8765) é a interface única, com login e perfis (admin, delegado, investigador, escrivão): Início (pendências e prazos), Nova O.S. (upload e processamento automático), Casos (ficha, botões de IA atendidos pelos agentes de plantão, editor, DOCX/PDF, baixa), Pesquisa (RAG, pesquisa relacional e vínculos), Estatísticas (painel e KPIs) e Sistema (exportar/importar, bases de consulta, referências, agentes, usuários). Código em `plugin\investigacao-cpj\app\`. O painel também pode ser gerado avulso:

#### Painel avulso — `gerar_painel.py`

```powershell
python "$B\indexar.py"; python "$B\gerar_painel.py"; Start-Process "producao\painel.html"
```

Painel local (HTML único, sem internet): entregues no mês × meta (`producao\config.json`, padrão 40), entregues no ano, páginas analisadas, prazo mediano, casos em aberto por etapa, modalidades, % de autoria indicada, valor rastreado, entregas por dia e por mês, últimas entregas. **Não publicar** (deriva de dados de casos); é para abrir no navegador local.

### Indicadores — definições

| Indicador | Cálculo |
|---|---|
| Entregues (dia/mês/ano) | casos com `datas.entregue` no período |
| Prazo | dias entre `datas.recebido` e `datas.entregue` (mediana) |
| Páginas analisadas | soma de `ip.paginas` dos entregues |
| Em aberto | status ≠ entregue/arquivado, por etapa |
| Autoria indicada | `resultado.autoria` ∈ {identificada, indicios} ÷ entregues |
| Retrabalho | `versoes` do relatório final (média) |

#### Qualidade do fluxo — `metricas.py` (seção própria no painel; sem nomes de pessoas)

| Indicador | Cálculo |
|---|---|
| Versões até o FINAL | `versoes` registradas no `caso.json` ou, na falta, nº de `minuta-vNN.md` (mediana; % com 1 versão e com 3+) |
| Achados da 1ª revisão | linha `Resultado:` da primeira `revisao-vNN.md` legível de cada caso: sustentadas, parciais, não localizadas, contraditórias |
| Tempo por etapa | dias entre as datas de status do `caso.json` (etapa pulada mede desde a anterior registrada); mediana |
| Tarefas de IA | `config\plantao.sqlite`: espera na fila e execução (min), concluídas × erros, por ação |

`python "$B\metricas.py"` grava `producao\metricas.json` e mostra o resumo; o `gerar_painel.py` calcula as mesmas métricas ao gerar o painel.
