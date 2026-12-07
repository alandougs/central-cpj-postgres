# Claude — adaptador do workspace CPJ

Leia primeiro [MEMORIA.md](MEMORIA.md), entrada comum a todos os agentes, e siga as fontes vivas ali indicadas. As regras operacionais estão em [AGENTS.md](AGENTS.md); desenvolvimento também exige PRD.md, docs/ESPINHA-DORSAL.md e a reserva atual na fila. Este adaptador não replica regras, datas, fatos de casos ou reservas de conversas anteriores.

Use os procedimentos vivos do plugin `investigacao-cpj` ou os equivalentes de `portatil/`: `/processar-ip`, `/analisar-ip`, `/relatorio-ip`, `/revisar-relatorio`, `/entregar`, `/calibrar`, `/buscar`, `/painel` e `/fluxo-ip`. Não interpretar a lista de comandos como autorização de executar tarefas fora do pedido. Antes de analisar ou redigir, leia também `calibracao/licoes-aprendidas.md` conforme a memória central.

Para reservar desenvolvimento: `python ferramentas/fila-tarefas.py assumir <ID> --agente <nome-da-sessao>`. Confira a reserva pelo resultado do comando; registre testes e conclusão/liberação na mesma fila. Para O.S., siga a reserva e o fluxo definidos em AGENTS.md. Use PowerShell e `python` no Windows; comandos de backup, publicação ou instalação seguem seus contratos e a autorização do operador.

Coordenação: aplique a regra comum de MEMORIA.md; há sempre um coordenador, no modelo mais capaz do cliente, e executores em modelo intermediário ou leve conforme capacidade, custo e acerto. Os níveis por cliente e o esquema de agentes do fluxo estão em `plugin/investigacao-cpj/commands/fluxo-ip.md`. A revisão independente permanece exigida. Esta preferência não autoriza trocar o runtime, ativar provedor ou fazer chamada paga.

Ao elaborar relatório de investigação com movimentação financeira, depois de conferir o CSV do caso, peça o PNG do fluxograma às sessões Codex/Antigravity de plantão (Codex primeiro; Antigravity se o Codex não reservar), com o ID da O.S. reservada, o CSV e um novo caminho de PNG em `03-relatorios`:
`.venv\Scripts\python.exe -B ferramentas\agente-plantao.py pedir --caso "<ID>" --csv "<CSV>" --png "<PNG>"` (timeout de 10 min no comando). Código 0 traz a linha `PNG: <caminho>`. Código 1 (sem agente livre, fora do expediente, falha ou tempo esgotado): delegue ao subagente `gerador-fluxograma`, com um novo nome de PNG; se ele falhar ou não houver subagentes, rode você mesmo o gerador local da regra 25 de AGENTS.md. Código 4: corrija o CSV/PNG apontado no erro. Confira o PNG antes de usá-lo e inclua-o com a opção `--fluxograma` do gerador de DOCX.

Para outras imagens, diagramas, linhas do tempo ou esquemas visuais locais (fora do fluxograma financeiro padrão), delegue ao subagente local `gerador-imagens`.
