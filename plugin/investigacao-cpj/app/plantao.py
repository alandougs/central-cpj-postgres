"""Plantão de agentes da Central CPJ.

Pedidos de IA acionados na Central (Analisar, Gerar relatório, Análise + relatório, Revisar) entram numa fila
persistente (config/plantao.sqlite). Agentes de plantão — sessões de chat (Codex, Claude, Antigravity) guiadas pelo
PROMPT-AGENTE-PLANTAO.md ou executores automáticos (Claude Code / Codex CLI) — ficam de alerta, enviam sinal de vida e
o primeiro OCIOSO e APROVADO reserva o próximo pedido (reserva atômica: dois agentes nunca pegam o mesmo).

Regras de segurança: agente novo entra como "aguardando aprovação" (aprovar no PC da Central); um pedido ativo por caso;
agente que para de responder devolve o pedido à fila (até 2 tentativas); cancelamento pela Central é respeitado.
"""
import datetime, json, logging, os, re, signal, socket, sqlite3, subprocess, sys, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from fluxo_execucao import Fluxos, ResultadoIncerto  # noqa: F401

LOG = logging.getLogger("cpj.plantao")

AQUI = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(AQUI)
S_BASE = os.path.join(PLUGIN, "skills", "base-cpj", "scripts")
S_PDF = os.path.join(PLUGIN, "skills", "pdf-autos-policiais", "scripts")
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TIPOS = ("claude", "codex", "gemini", "antigravity", "gpt", "copilot", "deepseek", "outro", "simulado",
         "openai-api", "anthropic-api", "gemini-api", "deepseek-api", "xai-api", "openrouter-api", "groq-api", "nvidia-api")
TIPOS_API = {"openai-api": "openai", "anthropic-api": "anthropic", "gemini-api": "gemini",
             "deepseek-api": "deepseek", "xai-api": "xai", "openrouter-api": "openrouter",
             "groq-api": "groq", "nvidia-api": "nvidia"}
TIPOS_CLI_AUTO = ("claude", "codex", "gemini", "copilot")
MODOS = ("chat", "auto")
SILENCIO_MAX = {"auto": 45, "chat": 20 * 60}   # segundos sem sinal de vida até considerar o agente fora do ar
TENTATIVAS_MAX = 2


def agora(): return datetime.datetime.now().isoformat(timespec="seconds")


def _pasta_caso(ws, id_):
    """PE01 (mesmo contrato de caso.caminho): casos\\<ID> ou, com baixa, casos\\<ID>-entregue."""
    base = os.path.join(ws, "casos", id_)
    entregue = base + "-entregue"
    return entregue if not os.path.isdir(base) and os.path.isdir(entregue) else base


# ------------------------------------------------------------------ expediente (economia: IA automática só no horário de trabalho)
DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
EXPEDIENTE_PADRAO = {"ativo": True, "dias": [0, 1, 2, 3, 4], "inicio": "09:00", "fim": "18:00", "feriados": []}


def expediente(ws):
    """config/plantao.json → {"expediente": {"ativo", "dias" (0=seg … 6=dom), "inicio", "fim", "feriados": ["AAAA-MM-DD"]}}.
    Fora do expediente nenhum agente reserva pedido sozinho; o pedido espera na fila e o usuário aciona pelo chat."""
    cfg = dict(EXPEDIENTE_PADRAO)
    try:
        j = json.load(open(os.path.join(ws, "config", "plantao.json"), encoding="utf-8"))
        cfg.update({k: v for k, v in (j.get("expediente") or {}).items() if k in EXPEDIENTE_PADRAO})
    except (OSError, ValueError, AttributeError):
        pass
    return cfg


def _hm(s):
    h, m = str(s).split(":"); return datetime.time(int(h), int(m))


def em_expediente(ws, quando=None):
    e = expediente(ws)
    if not e["ativo"]: return True
    q = quando or datetime.datetime.now()
    if q.weekday() not in e["dias"] or q.date().isoformat() in e["feriados"]: return False
    return _hm(e["inicio"]) <= q.time() < _hm(e["fim"])


def proximo_expediente(ws, quando=None):
    """Início do próximo período de expediente (None se o controle estiver desligado ou não houver dias úteis)."""
    e = expediente(ws)
    if not e["ativo"] or not e["dias"]: return None
    q = quando or datetime.datetime.now()
    for n in range(0, 400):
        d = q.date() + datetime.timedelta(days=n)
        ini = datetime.datetime.combine(d, _hm(e["inicio"]))
        if d.weekday() in e["dias"] and d.isoformat() not in e["feriados"] and ini > q: return ini
    return None


def descricao_expediente(ws):
    e = expediente(ws)
    if not e["ativo"]: return "sem restrição de horário"
    dias = sorted(e["dias"])
    txt = (f"{DIAS_SEMANA[dias[0]]}–{DIAS_SEMANA[dias[-1]]}" if dias == list(range(dias[0], dias[-1] + 1)) and len(dias) > 1
           else ", ".join(DIAS_SEMANA[d] for d in dias))
    return f"{txt}, {e['inicio']}–{e['fim']}"


def aviso_fora_expediente(ws, quando=None):
    p = proximo_expediente(ws, quando)
    volta = f"{DIAS_SEMANA[p.weekday()]} {p:%d/%m %H:%M}" if p else "—"
    return (f"fora do expediente ({descricao_expediente(ws)}): os agentes retomam {volta} — "
            "ou acione pelo chat se precisar agora")


def _ts(s):
    try: return datetime.datetime.fromisoformat(s).timestamp()
    except (TypeError, ValueError): return 0


# ------------------------------------------------------------------ o que cada botão pede ao agente
ACOES = {
    "analisar": ("Análise do IP (IA)",
                 "Use a skill investigacao-cpj:analisar-ip para o caso {id} (fora do Claude: siga portatil\\02-analisar-ip.md). "
                 "Gere também 02-analise\\pessoas.csv (colunas nome;mae;pai;cpf;rg;nascimento;telefones;enderecos;empresas;cnpj;"
                 "emails;placas;condicao;paginas;documento — somente dados como constam nos autos, múltiplos valores separados por ' | ').",
                 "5 'iniciando'; 10 'inventário concluído'; de 15 a 60 um marco por bloco de páginas analisado; 70 'fluxo financeiro'; "
                 "80 'elementos do tipo e lacunas'; 90 'pessoas.csv e caso.json atualizados'; 100 'concluído'"),
    "relatorio": ("Relatório de investigação (IA)",
                  "Use a skill investigacao-cpj:relatorio-ip para o caso {id} (fora do Claude: siga portatil\\04-relatorio-ip.md). "
                  "Se 02-analise\\ficha-caso.md não existir, faça antes a análise (investigacao-cpj:analisar-ip / "
                  "portatil\\02-analisar-ip.md). Considere a determinação da O.S. registrada em caso.json. NÃO revise a própria minuta; a revisão independente é outro pedido.",
                  "5 'iniciando'; 20 'análise e exemplos lidos'; 45 'minuta redigida'; 60 'rastreabilidade'; 75 'minuta pronta para revisão independente'; "
                  "90 'DOCX gerado'; 100 'concluído'"),
    "completo": ("Análise + relatório (IA)",
                 "Para o caso {id}: 1) análise (skill investigacao-cpj:analisar-ip ou portatil\\02-analisar-ip.md), gerando também "
                 "02-analise\\pessoas.csv com as colunas nome;mae;pai;cpf;rg;nascimento;telefones;enderecos;empresas;cnpj;emails;placas;"
                 "condicao;paginas;documento; 2) relatório (skill investigacao-cpj:relatorio-ip ou portatil\\04-relatorio-ip.md). "
                 "Considere a determinação da O.S. em caso.json.",
                 "5 'iniciando'; de 10 a 45 marcos da análise (um por bloco); 50 'análise concluída'; 65 'minuta redigida'; "
                 "75 'rastreabilidade'; 85 'revisão'; 95 'DOCX gerado'; 100 'concluído'"),
    "revisar": ("Revisão do relatório (IA)",
                "Revise a minuta mais recente em 03-relatorios da pasta do caso com as instruções do agente revisor-de-relatorio "
                "(skill investigacao-cpj:revisar-relatorio ou portatil\\05-revisar-relatorio.md) e grave revisao-vNN.md. Não altere a minuta.",
                "10 'iniciando'; 40 'afirmações conferidas até a metade'; 80 'conferência concluída'; 100 'concluído'"),
    "financeiro": ("Caminho do dinheiro (IA)", "Use a skill investigacao-cpj:analista-financeiro para o caso {id} (ou portatil\\03-analista-financeiro.md). Gere fluxo-financeiro.csv e fluxo-financeiro.md apenas com dados documentados, citando páginas; registre lacunas.", "10 'iniciando'; 50 'transações normalizadas'; 90 'fluxo e lacunas gravados'; 100 'concluído'"),
    "esteira": ("Esteira Completa 1-Clique (IA)",
                "Para o caso {id}: execute a esteira completa ponta a ponta: "
                "1) Verifique extração/OCR e RAG; "
                "2) Análise documental (pessoas.csv, cronologia e ficha do caso); "
                "3) Analista financeiro (fluxo-financeiro.csv e caminho do dinheiro); "
                "4) Redator oficial (minuta no modelo oficial CPJ 2026); "
                "5) Revisor gauntlet independente (auditoria contra as folhas em revisao-vNN.md); "
                "6) Geração do relatório oficial DOCX.",
                "5 'iniciando esteira'; 15 'OCR e RAG verificados'; 35 'análise documental concluída'; "
                "55 'caminho do dinheiro mapeado'; 75 'minuta redigida'; 90 'revisão independente aprovada'; "
                "100 'DOCX oficial gerado e esteira concluída'"),
    # FL05: pedido do redator (não é botão da Central). Só o agente direcionado reserva; convive com o pedido de relatório.
    "fluxograma": ("Fluxograma do caminho do dinheiro (IA)",
                   "Gere SOMENTE o PNG do caminho do dinheiro do caso {id}; não redija, revise nem altere minuta, CSV ou outro arquivo. "
                   "A partir da raiz do workspace, execute: .venv\\Scripts\\python.exe -B "
                   "plugin\\investigacao-cpj\\skills\\relatorio-ip-fraude\\scripts\\gerar_diagrama_financeiro.py \"{csv}\" \"{png}\" --caso \"{id}\" "
                   "(regra 25 de AGENTS.md: hipótese em seta tracejada, só a parcela da vítima). Confirme que o PNG foi criado e abre; "
                   "abra-o e confira se valores e destinatários batem com o CSV. Se o script falhar, use 'falhar' com a mensagem dele.",
                   "10 'iniciando'; 60 'PNG gerado'; 90 'PNG conferido'; 100 'concluído'"),
}


def params_fluxograma(ws, caso, observacoes):
    """CSV e PNG do pedido de fluxograma, validados: CSV existente em 02-analise do caso; PNG novo em 03-relatorios."""
    try:
        d = json.loads(observacoes or "")
        csv, png = os.path.abspath(d["csv"]), os.path.abspath(d["png"])
    except (ValueError, KeyError, TypeError):
        raise ValueError("Pedido de fluxograma exige observacoes em JSON com 'csv' e 'png'.")
    if not re.fullmatch(r"[A-Za-z0-9][\w.\- ]{0,79}", caso or "") or not os.path.isdir(_pasta_caso(ws, caso)):
        raise ValueError(f"Caso inexistente ou identificador inválido: {caso}")
    base = os.path.normcase(os.path.abspath(_pasta_caso(ws, caso)))
    dentro = lambda p, sub: os.path.normcase(os.path.dirname(p)) == os.path.join(base, sub)
    if not (dentro(csv, "02-analise") and csv.lower().endswith(".csv") and os.path.isfile(csv)):
        raise ValueError(f"CSV do fluxograma inexistente ou fora de casos\\{caso}\\02-analise: {csv}")
    if not (dentro(png, "03-relatorios") and png.lower().endswith(".png")):
        raise ValueError(f"PNG do fluxograma deve ficar em casos\\{caso}\\03-relatorios: {png}")
    return {"csv": csv, "png": png}


def montar_prompt(job, ws, modo="auto", agente=None):
    """Instrução completa do pedido. modo 'chat': o progresso é informado pelo comando agente-plantao.py."""
    titulo, tarefa, marcos = ACOES[job["acao"]]
    id_ = job["caso"]
    if modo == "chat":
        cli = os.path.join(os.path.dirname(os.path.dirname(PLUGIN)), "ferramentas", "agente-plantao.py")
        prog = f'python "{cli}" progresso {job["id"]} --agente "{agente}" --pct <percentual> --etapa "<etapa>"'
        fim = (f'Ao terminar: python "{cli}" concluir {job["id"]} --agente "{agente}" --resumo "<até 6 linhas: o que foi feito, '
               f'arquivos gerados, pendências>". Se não for possível concluir: python "{cli}" falhar {job["id"]} --agente "{agente}" '
               '--erro "<motivo>". Se o comando de progresso responder CANCELADO, pare imediatamente e não conclua.')
    else:
        if modo == "api":
            prog = "A Central atualiza o progresso enquanto você usa as ferramentas disponíveis."
            fim = "Ao final, responda com um resumo de até 6 linhas do que foi feito, dos arquivos gerados e das pendências."
        else:
            prog = f'python "{os.path.join(S_BASE, "progresso.py")}" {id_} <percentual> "<etapa>"'
            fim = ("Ao final, atualize caso.json com caso.py quando a skill indicar e responda com um resumo de até 6 linhas: o que foi "
                   "feito, arquivos gerados e pendências para o investigador conferir.")
    return (
        f"PEDIDO {job['id']} — {titulo} — acionado na Central CPJ por '{job['solicitante']}'. Resolva decisões rotineiras sem perguntas "
        "pelas recomendações dos procedimentos; os bloqueios de AGENTS.md prevalecem. Sem O.S. vigente localizada ou com "
        "extração incompleta, não redija o relatório: registre a lacuna e avise o operador antes da redação. Para outros dados "
        "faltantes, use placeholders {...} e liste as pendências, sem contornar bloqueios.\n"
        f"Workspace: {ws}. Caso: {id_} (pasta {os.path.relpath(_pasta_caso(ws, id_), ws)}). Leia primeiro MEMORIA.md, ponto de entrada comum deste workspace, e as fontes vigentes AGENTS.md e calibracao/licoes-aprendidas.md antes dos procedimentos. Regras vigentes prevalecem sobre cópias antigas em skills/portáteis; fatos permanecem somente neste caso.\n"
        "Fonte dos fatos: SOMENTE os documentos do próprio caso (IP e peças enviadas). Bases de consulta (consulta\\, Muralha "
        "Paulista) e relatórios de referência (referencias\\) NÃO são fonte de fatos; referências servem só como exemplo de "
        "estrutura e estilo. Não acesse a internet. Não altere 00-originais.\n"
        "Determinação do investigador (25/11/2026): no campo Referência do cabeçalho do relatório, use SOMENTE o número CNJ do "
        "processo judicial digital, conferido nos autos. O número do IPe, do BO e do IP local fica fora desse campo.\n"
        + (f"{prog}\n" if modo == "api" else f"Progresso: registre cada marco executando  {prog}  nos marcos: {marcos}.\n")
        + (f"Observações do investigador: {job['observacoes']}\n" if job.get("observacoes") and job["acao"] != "fluxograma" else "")
        + f"Tarefa: {tarefa.format(id=id_, **(params_fluxograma(ws, id_, job.get('observacoes')) if job['acao'] == 'fluxograma' else {}))}\n" + fim
        + ("\n" + prompt_etapa(job, ws, job["_etapa"]) if job.get("_etapa") else "")
    )


SAIDAS_CONSOLIDACAO = ("02-analise/ficha-caso.md", "02-analise/pessoas.csv",
                      "02-analise/solicitacoes-os.md", "02-analise/dados-faltantes.md")


def plano_etapas(ws, job):
    """Etapas internas; completo/esteira preservam a cadeia de pedidos EC01."""
    base = _pasta_caso(ws, job["caso"])
    plano = []
    def add(id_, tipo, titulo, saidas, **arg):
        plano.append(dict(id=id_, tipo=tipo, etapa=titulo, saidas=saidas, arg=arg, estado="pendente"))
    acao = job["acao"]
    analise_completa = all(os.path.isfile(os.path.join(base, s)) and os.path.getsize(os.path.join(base, s))
                          for s in SAIDAS_CONSOLIDACAO)
    analisar = acao == "analisar" or (acao == "relatorio" and not analise_completa)
    if analisar:
        extr = os.path.join(base, "01-extracao")
        docs = []
        if os.path.isdir(extr):
            for doc in sorted(os.listdir(extr)):
                p = os.path.join(extr, doc, "transcricao.md")
                if os.path.isfile(p):
                    with open(p, encoding="utf-8") as f:
                        paginas = [int(n) for n in re.findall(r"^## Página (\d+)", f.read(), re.M)]
                    if paginas: docs.append((doc, max(paginas)))
        if not docs: raise RuntimeError("Análise indisponível: transcrição por página ausente.")
        if sum(n for _, n in docs) > 90:
            for doc, n in docs:
                for ini in range(1, n + 1, 90):
                    num = len(plano) + 1
                    add(f"blocos-{num:02d}", "blocos", f"Análise do bloco {num}", [f"02-analise/blocos/bloco-{num:02d}.md"], n=num, doc=doc, ini=ini, fim=min(n, ini+89))
    if analisar or acao == "financeiro":
        add("financeiro", "financeiro", "Analista financeiro", ["02-analise/fluxo-financeiro.md", "02-analise/fluxo-financeiro.csv"])
    if analisar:
        add("consolidacao", "consolidacao", "Consolidação da análise", list(SAIDAS_CONSOLIDACAO))
    rel = os.path.join(base, "03-relatorios")
    vs = [int(m.group(1)) for f in os.listdir(rel) if (m := re.fullmatch(r"minuta-v(\d+)\.md", f))] if os.path.isdir(rel) else []
    versao = max(vs, default=0)
    if acao == "relatorio":
        versao += 1
        add("redacao", "redacao", "Redação da minuta", [f"03-relatorios/minuta-v{versao:02d}.md", f"03-relatorios/rastreabilidade-v{versao:02d}.md"], proxima=versao)
    if acao in ("relatorio", "revisar"):
        if not versao: raise RuntimeError("Revisão indisponível: minuta ausente.")
        add("revisao", "revisao", "Revisão independente", [f"03-relatorios/revisao-v{versao:02d}.md"], versao=versao)
    if acao == "relatorio":
        add("ajuste", "ajuste", "Ajuste conforme revisão", [f"03-relatorios/minuta-v{versao:02d}.md", f"03-relatorios/rastreabilidade-v{versao:02d}.md"], versao=versao)
    return plano


def prompt_etapa(job, ws, etapa):
    tipo, arg = etapa["tipo"], etapa["arg"]
    tarefa = {
        "blocos": f"Analise somente o documento {arg.get('doc')}, páginas {arg.get('ini')} a {arg.get('fim')}. Grave achados com origem por página. Não altere arquivos dos outros blocos.",
        "financeiro": "Analista financeiro: siga portatil/03-analista-financeiro.md. Registre ausência de transações e lacunas sem inventar dados.",
        "consolidacao": "Consolidação: siga portatil/02-analisar-ip.md. Leia os blocos e o fluxo financeiro, confira os autos e responda às solicitações da O.S. Produza ficha-caso.md e pessoas.csv. Grave solicitacoes-os.md com a O.S. vigente, cada item, trecho, página/fls. e onde a análise responde ou registra limite. Grave dados-faltantes.md com DADOS FALTANTES — PROVIDENCIAR (OPERADOR), fonte, onde/como obter e por que importa. Se não houver lacunas relevantes, registre expressamente a conferência; não invente dados ou diligências.",
        "redacao": f"REDATOR: siga portatil/04-relatorio-ip.md. Grave minuta-v{arg.get('proxima', 0):02d}.md e rastreabilidade-v{arg.get('proxima', 0):02d}.md, com cada afirmação material, sua fonte documental (página do PDF/fls.) e classificação de fato, relato, inferência ou lacuna. Responda cada item de solicitacoes-os.md e preserve limites de dados-faltantes.md. NÃO revise a própria minuta.",
        "revisao": f"REVISOR INDEPENDENTE: siga portatil/05-revisar-relatorio.md. Confira minuta-v{arg.get('versao', 0):02d}.md e rastreabilidade-v{arg.get('versao', 0):02d}.md contra os autos e as solicitações da O.S.; o mapa não substitui a fonte documental. Não altere a minuta. Termine com 'Resultado: N sustentadas · N parciais · N não localizadas · N contraditórias'.",
        "ajuste": f"Ajuste somente os achados sustentados pela revisão independente na minuta-v{arg.get('versao', 0):02d}.md e atualize rastreabilidade-v{arg.get('versao', 0):02d}.md para o conteúdo corrigido da mesma versão. Não remova lacunas nem atribua autoria sem base.",
    }[tipo]
    contexto_os = ""
    if tipo in ("consolidacao", "redacao", "revisao", "ajuste"):
        if S_PDF not in sys.path: sys.path.insert(0, S_PDF)
        from ordens_servico import contexto_caso
        contexto_os = contexto_caso(_pasta_caso(ws, job["caso"]))
    return (f"ETAPA EXCLUSIVA: {etapa['etapa']}. Execute SOMENTE esta etapa; a Central orquestra as demais.\n"
            + tarefa + "\nSaídas obrigatórias: " + ", ".join(etapa["saidas"]) +
            "\nNesta execução, confira e grave novamente TODAS as saídas obrigatórias, mesmo que já existam. "
            "Se estiverem corretas, regenere o conteúdo conferido sem alterar os fatos. Não basta declarar reutilização "
            "ou apenas mudar timestamps; a Central exige produtos atualizados nesta sessão." +
            "\nBases de consulta e referências NÃO são fonte de fatos. Use somente os autos do caso. Não altere 00-originais." + contexto_os)


# ------------------------------------------------------------------ fila persistente
class Plantao:
    def __init__(self, ws):
        self.ws = ws
        self._ult_esp = {}
        os.makedirs(os.path.join(ws, "config"), exist_ok=True)
        self.db = os.path.join(ws, "config", "plantao.sqlite")
        with self._c() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS agentes(nome TEXT PRIMARY KEY, tipo TEXT, modo TEXT, aprovado INTEGER DEFAULT 0,
              estado TEXT, detalhe TEXT, job TEXT, host TEXT, pid INTEGER, registrado_em TEXT, visto_em TEXT);
            CREATE TABLE IF NOT EXISTS pedidos(id TEXT PRIMARY KEY, caso TEXT, acao TEXT, observacoes TEXT, solicitante TEXT,
              preferido TEXT, estado TEXT, agente TEXT, tentativas INTEGER DEFAULT 0, cancelar INTEGER DEFAULT 0,
              progresso INTEGER DEFAULT 0, etapa TEXT, detalhe TEXT, resultado TEXT, erro TEXT,
              criado_em TEXT, iniciado_em TEXT, fim TEXT);
            CREATE INDEX IF NOT EXISTS ix_ped_estado ON pedidos(estado, criado_em);
            """)
            for coluna in ("grupo TEXT", "ordem INTEGER", "depende_de TEXT", "consentimento TEXT", "orcamento TEXT", "uso_ia TEXT"):
                try: c.execute("ALTER TABLE pedidos ADD COLUMN " + coluna)
                except sqlite3.OperationalError: pass
            c.execute("CREATE TABLE IF NOT EXISTS etapas_pedido (pedido TEXT PRIMARY KEY, plano TEXT NOT NULL)")
        # Registro durável de fluxos (UN13): migração aditiva e idempotente; falha aparece, não é engolida.
        Fluxos(ws).migrar()

    # ------------------------------------------------ registro durável de fluxos (UN14)
    def _espelhar(self, pid, grupo=True):
        """Alinha o registro de fluxos ao pedido (e ao seu grupo). Falha aparece no log e se corrige no próximo alinhamento
        ou na reconciliação de inicialização; nunca altera o pedido."""
        try:
            with self._c() as c:
                ids = ([r["id"] for r in c.execute("SELECT id FROM pedidos WHERE id=? OR (grupo IS NOT NULL AND grupo="
                                                   "(SELECT grupo FROM pedidos WHERE id=?)) ORDER BY ordem", (pid, pid))]
                       if grupo else [pid])
            fx = Fluxos(self.ws)
            for i in ids:
                fx.espelhar_pedido(i)
        except Exception as erro:
            LOG.warning("registro de fluxos desatualizado para %s: %s", pid, erro)

    def _abortar_grupo(self, ids, grupo, erro):
        """Sem registro durável do fluxo não há despacho: os pedidos recém-criados são cancelados."""
        with self._c() as c:
            c.execute("UPDATE pedidos SET cancelar=1, estado='cancelada', etapa='coordenação indisponível', erro=?, fim=? "
                      "WHERE grupo=? AND estado='pendente'", ("coordenação indisponível: " + str(erro)[:300], agora(), grupo))
        for i in ids:
            self._espelhar(i, grupo=False)

    def _devolver(self, pid, nome, erro):
        """A reserva do pedido não pôde ser registrada: devolve à fila sem despachar e deixa o motivo visível."""
        LOG.warning("despacho de %s adiado: coordenação indisponível: %s", pid, erro)
        with self._c() as c:
            c.execute("UPDATE pedidos SET estado='pendente', agente=NULL, tentativas=MAX(tentativas-1,0), iniciado_em=NULL, "
                      "progresso=0, etapa='aguardando agente de plantão', detalhe=? WHERE id=? AND estado='executando' AND agente=?",
                      ("coordenação indisponível; despacho adiado: " + str(erro)[:200], pid, nome))
            c.execute("UPDATE agentes SET estado='ocioso', job=NULL WHERE nome=? AND job=?", (nome, pid))

    def execucao_id(self, pid):
        try:
            with self._c() as c:
                r = c.execute("SELECT execucao_id FROM fluxos_etapas WHERE origem='plantao' AND (origem_id=? OR origem_id LIKE ?) "
                              "ORDER BY tentativa DESC, seq DESC LIMIT 1", (pid, pid + "#t%")).fetchone()
            return r["execucao_id"] if r else None
        except sqlite3.Error:
            return None

    def etapas(self, pid):
        with self._c() as c:
            r = c.execute("SELECT plano FROM etapas_pedido WHERE pedido=?", (pid,)).fetchone()
        return json.loads(r["plano"]) if r else []

    def gravar_etapas(self, pid, plano):
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO etapas_pedido VALUES (?,?)", (pid, json.dumps(plano, ensure_ascii=False)))

    def registrar_uso_ia(self, pid, limites, uso):
        with self._c() as c:
            c.execute("UPDATE pedidos SET orcamento=?, uso_ia=? WHERE id=? OR grupo=(SELECT grupo FROM pedidos WHERE id=?)",
                      (json.dumps(limites), json.dumps(uso), pid, pid))

    @contextmanager
    def _c(self):
        """Conexão curta, SEMPRE fechada ao sair (no Windows, conexão aberta prende o arquivo)."""
        c = sqlite3.connect(self.db, timeout=30, isolation_level=None)
        try:
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA busy_timeout=30000")
            yield c
        finally:
            c.close()

    # ---------------------------------------------------------------- agentes
    def registrar(self, nome, tipo, modo, aprovado=None):
        if not re.fullmatch(r"[\w.\- ]{1,60}", nome or ""): raise ValueError("Nome de agente inválido.")
        if tipo not in TIPOS or modo not in MODOS: raise ValueError("Tipo ou modo de agente inválido.")
        with self._c() as c:
            c.execute("INSERT OR IGNORE INTO agentes(nome,tipo,modo,aprovado,estado,registrado_em,visto_em,host,pid) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", (nome, tipo, modo, 1 if aprovado else 0, "ocioso", agora(), agora(),
                                                    socket.gethostname(), os.getpid()))
            c.execute("UPDATE agentes SET tipo=?, modo=?, visto_em=?, host=?, pid=? WHERE nome=?",
                      (tipo, modo, agora(), socket.gethostname(), os.getpid(), nome))
            if aprovado: c.execute("UPDATE agentes SET aprovado=1 WHERE nome=?", (nome,))
            return dict(c.execute("SELECT * FROM agentes WHERE nome=?", (nome,)).fetchone())

    def sinal(self, nome, estado, detalhe="", job=None):
        with self._c() as c:
            c.execute("UPDATE agentes SET estado=?, detalhe=?, job=?, visto_em=? WHERE nome=?", (estado, detalhe[:300], job, agora(), nome))

    def aprovar(self, nome, sim=True):
        with self._c() as c:
            n = c.execute("UPDATE agentes SET aprovado=? WHERE nome=?", (1 if sim else 0, nome)).rowcount
        if not n: raise ValueError(f"Agente não registrado: {nome}")

    def agentes(self):
        out = []
        with self._c() as c:
            for a in c.execute("SELECT * FROM agentes ORDER BY nome"):
                a = dict(a); silencio = time.time() - _ts(a["visto_em"])
                if silencio > SILENCIO_MAX.get(a["modo"], 60): a["estado"] = "fora do ar"
                elif not a["aprovado"]: a["estado"] = "aguardando aprovação"
                a["silencio_s"] = int(silencio); out.append(a)
        return out

    # ---------------------------------------------------------------- pedidos
    def enfileirar(self, caso, acao, solicitante, observacoes="", preferido=None, consentimento=None, orcamento=None):
        if acao not in ACOES: raise ValueError("Ação de IA inválida.")
        if acao == "fluxograma":
            png = params_fluxograma(self.ws, caso, observacoes)["png"]
            if os.path.exists(png): raise ValueError(f"O PNG já existe; informe um novo nome: {png}")
            alvo = [x for x in self.agentes() if x["nome"] == preferido]
            if not (alvo and alvo[0]["aprovado"] and alvo[0]["modo"] == "chat"):
                raise ValueError("Pedido de fluxograma exige, como destino, uma sessão de chat aprovada de plantão.")
        if orcamento is not None:
            import executores_llm as EL
            if not isinstance(orcamento, dict) or any(k not in ("segundos", "tokens", "custo_usd") or
                (v is not None and (not EL._numero(v) or v <= 0 or (k == "tokens" and not isinstance(v, int))))
                for k, v in orcamento.items()): raise ValueError("Limites de orçamento inválidos.")
        with self._c() as c:
            c.execute("BEGIN IMMEDIATE")
            self._encerrar_orfaos(c)
            # o fluxograma é pedido auxiliar do redator: o novo pedido substitui o anterior do mesmo caso
            # (o redator que o fez já desistiu ou foi interrompido) e não disputa vaga com as demais ações
            if acao == "fluxograma":
                c.execute("UPDATE pedidos SET cancelar=1, estado=CASE WHEN estado='pendente' THEN 'cancelada' ELSE estado END, "
                          "etapa='substituído por novo pedido', fim=CASE WHEN estado='pendente' THEN ? ELSE fim END "
                          "WHERE caso=? AND acao='fluxograma' AND estado IN ('pendente','executando')", (agora(), caso))
            if c.execute("SELECT 1 FROM pedidos WHERE caso=? AND estado IN ('pendente','executando') AND "
                         + ("acao='fluxograma' AND cancelar=0" if acao == "fluxograma" else "acao<>'fluxograma'"), (caso,)).fetchone():
                c.execute("ROLLBACK"); raise ValueError("Já existe uma tarefa de IA em andamento para este caso.")
            etapas = ("analisar", "financeiro", "relatorio", "revisar") if acao in ("completo", "esteira") else (acao,)
            grupo, anterior, pid, ids = "fluxo-" + uuid.uuid4().hex[:10], None, None, []
            for ordem, etapa in enumerate(etapas, 1):
                atual = "ia-" + uuid.uuid4().hex[:10]
                ids.append(atual)
                c.execute("INSERT INTO pedidos(id,caso,acao,observacoes,solicitante,preferido,estado,etapa,criado_em,grupo,ordem,depende_de,consentimento,orcamento) "
                          "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (atual, caso, etapa, (observacoes or "")[:2000], solicitante, preferido or None,
                          "pendente", "aguardando etapa anterior" if anterior else "aguardando agente de plantão", agora(), grupo, ordem, anterior, consentimento,
                          json.dumps(orcamento) if orcamento is not None else None))
                pid, anterior = pid or atual, atual
            c.execute("COMMIT")
        try:
            fx = Fluxos(self.ws)
            for i in ids:
                fx.espelhar_pedido(i)
        except Exception as erro:
            self._abortar_grupo(ids, grupo, erro)
            raise RuntimeError("Coordenação de fluxos indisponível; nenhum pedido foi despachado: " + str(erro)[:200]) from erro
        return pid

    def _encerrar_orfaos(self, c):
        """Etapas pendentes de um fluxo cuja etapa anterior terminou em erro ou foi cancelada nunca rodariam
        (e bloqueariam novo pedido para o caso): são canceladas, em cascata até o fim do fluxo."""
        while c.execute("UPDATE pedidos SET cancelar=1, estado='cancelada', etapa='cancelada: etapa anterior não concluída', "
                        "fim=? WHERE estado='pendente' AND depende_de IS NOT NULL AND EXISTS (SELECT 1 FROM pedidos d "
                        "WHERE d.id=pedidos.depende_de AND d.estado IN ('erro','cancelada'))", (agora(),)).rowcount:
            pass

    def _recolher_abandonados(self, c):
        """Pedidos em execução cujo agente parou de responder voltam à fila (ou falham após TENTATIVAS_MAX).
        Pedido com chamada externa sem resultado registrado nunca volta à fila: vai para o operador conferir.
        Retorna os pedidos alterados, para o registro de fluxos ser alinhado depois do commit."""
        tocados = []
        # FL05: fluxograma pendente há mais de 15 min não é mais aguardado pelo redator (o 'pedir' dura no máximo ~9 min)
        limite = (datetime.datetime.now() - datetime.timedelta(minutes=15)).isoformat(timespec="seconds")
        for r in c.execute("SELECT id FROM pedidos WHERE acao='fluxograma' AND estado='pendente' AND criado_em < ?", (limite,)).fetchall():
            c.execute("UPDATE pedidos SET cancelar=1, estado='cancelada', etapa='expirado: o redator não aguarda mais', fim=? "
                      "WHERE id=?", (agora(), r["id"]))
            tocados.append(r["id"])
        for p in c.execute("SELECT p.id, p.acao, p.tentativas, p.cancelar, a.modo, a.visto_em FROM pedidos p LEFT JOIN agentes a ON a.nome=p.agente "
                           "WHERE p.estado='executando'").fetchall():
            if time.time() - _ts(p["visto_em"]) <= SILENCIO_MAX.get(p["modo"] or "auto", 60): continue
            tocados.append(p["id"])
            incerta = c.execute("SELECT 1 FROM fluxos_intencoes i JOIN fluxos_etapas e ON e.id=i.etapa_id WHERE e.origem='plantao' "
                                "AND (e.origem_id=? OR e.origem_id LIKE ?) AND i.resultado IS NULL", (p["id"], p["id"] + "#t%")).fetchone()
            if incerta:
                c.execute("UPDATE pedidos SET estado='erro', erro=?, fim=? WHERE id=?",
                          ("O agente parou de responder depois de iniciar uma chamada externa sem resultado registrado "
                           "(resultado incerto): conferir no provedor antes de repetir.", agora(), p["id"]))
            elif p["cancelar"]:
                c.execute("UPDATE pedidos SET estado='cancelada', etapa='cancelada após interrupção do agente', fim=? WHERE id=?",
                          (agora(), p["id"]))
            elif p["tentativas"] >= TENTATIVAS_MAX:
                c.execute("UPDATE pedidos SET estado='erro', erro='O agente parou de responder (tentativas esgotadas).', fim=? "
                          "WHERE id=?", (agora(), p["id"]))
            elif p["acao"] == "fluxograma":
                # sem fila livre para o fluxograma: o redator que pediu segue para a alternativa (subagente ou gerador local)
                c.execute("UPDATE pedidos SET estado='erro', erro='O agente parou de responder durante o fluxograma.', fim=? "
                          "WHERE id=?", (agora(), p["id"]))
            else:
                # volta à fila liberado para qualquer agente (inclusive se estava direcionado ao que parou)
                c.execute("UPDATE pedidos SET estado='pendente', agente=NULL, preferido=NULL, "
                          "etapa='devolvido à fila: agente parou de responder' WHERE id=?", (p["id"],))
        self._encerrar_orfaos(c)
        return tocados

    def reivindicar(self, nome):
        """O agente ocioso e aprovado reserva o pedido pendente mais antigo (ou o que foi direcionado a ele).
        A reserva só vale se o registro durável do fluxo também a aceitar; senão o pedido volta à fila."""
        recolhidos = []
        pid = self._reivindicar_tx(nome, recolhidos)
        for r in recolhidos:
            self._espelhar(r)
        if not pid:
            return None
        try:
            Fluxos(self.ws).espelhar_pedido(pid)
        except Exception as erro:
            self._devolver(pid, nome, erro)
            return None
        return self.pedido(pid)

    def _reivindicar_tx(self, nome, recolhidos):
        with self._c() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                recolhidos.extend(self._recolher_abandonados(c))
                # quem volta a pedir trabalho abandonou o pedido que a Central cancelou: encerra-o para o agente não ficar preso
                for r in c.execute("SELECT id FROM pedidos WHERE agente=? AND estado='executando' AND cancelar=1", (nome,)).fetchall():
                    c.execute("UPDATE pedidos SET estado='cancelada', etapa='cancelado; agente voltou ao plantão', fim=? WHERE id=?",
                              (agora(), r["id"]))
                    recolhidos.append(r["id"])
                a = c.execute("SELECT aprovado FROM agentes WHERE nome=?", (nome,)).fetchone()
                ocupado = c.execute("SELECT 1 FROM pedidos WHERE estado='executando' AND agente=?", (nome,)).fetchone()
                if not a or not a["aprovado"] or ocupado: c.execute("COMMIT"); return None
                p = c.execute("SELECT * FROM pedidos WHERE estado='pendente' AND cancelar=0 AND (depende_de IS NULL OR EXISTS (SELECT 1 FROM pedidos d WHERE d.id=pedidos.depende_de AND d.estado='concluida')) AND ((preferido IS NULL AND acao<>'fluxograma') OR preferido=?) "
                              "ORDER BY (preferido IS NULL), criado_em LIMIT 1", (nome,)).fetchone()
                if not p: c.execute("COMMIT"); return None
                c.execute("UPDATE pedidos SET estado='executando', agente=?, tentativas=tentativas+1, iniciado_em=?, progresso=1, "
                          "etapa='iniciando', detalhe=? WHERE id=? AND estado='pendente'", (nome, agora(), f"agente {nome}", p["id"]))
                c.execute("UPDATE agentes SET estado='ocupado', job=?, visto_em=? WHERE nome=?", (p["id"], agora(), nome))
                c.execute("COMMIT")
                return p["id"]
            except Exception:
                c.execute("ROLLBACK"); raise

    def pedido(self, pid):
        with self._c() as c:
            r = c.execute("SELECT * FROM pedidos WHERE id=?", (pid,)).fetchone()
        return dict(r) if r else None

    def _do_agente(self, pid, nome):
        p = self.pedido(pid)
        if not p: raise ValueError(f"Pedido inexistente: {pid}")
        if p["agente"] != nome: raise ValueError(f"O pedido {pid} está com {p['agente'] or 'ninguém'}, não com {nome}.")
        return p

    def progresso(self, pid, nome, pct=None, etapa=None, detalhe=None):
        """Atualiza o pedido e o sinal de vida. Retorna False se a Central pediu cancelamento."""
        p = self._do_agente(pid, nome)
        if p["cancelar"] or p["estado"] != "executando": return False
        with self._c() as c:
            c.execute("UPDATE pedidos SET progresso=?, etapa=COALESCE(?,etapa), detalhe=COALESCE(?,detalhe) WHERE id=?",
                      (max(p["progresso"] or 0, min(99, int(pct if pct is not None else p["progresso"] or 0))), etapa, detalhe, pid))
            c.execute("UPDATE agentes SET estado='ocupado', job=?, visto_em=? WHERE nome=?", (pid, agora(), nome))
        if time.time() - self._ult_esp.get(pid, 0) > 30:     # renova a reserva e o progresso no registro de fluxos
            self._ult_esp[pid] = time.time()
            self._espelhar(pid, grupo=False)
        return True

    def concluir(self, pid, nome, resultado):
        p = self._do_agente(pid, nome)
        if p["estado"] != "executando": raise ValueError(f"Pedido {pid} está '{p['estado']}'.")
        with self._c() as c:
            atualizado = c.execute("UPDATE pedidos SET estado='concluida', progresso=100, etapa='concluído', resultado=?, fim=? "
                                   "WHERE id=? AND agente=? AND estado='executando' AND cancelar=0",
                                   (json.dumps(resultado, ensure_ascii=False), agora(), pid, nome)).rowcount
            if not atualizado: raise ValueError("Pedido cancelado ou reserva não pertence mais ao agente.")
            c.execute("UPDATE agentes SET estado='ocioso', job=NULL, visto_em=? WHERE nome=?", (agora(), nome))
        self._espelhar(pid, grupo=False)

    def falhar(self, pid, nome, erro):
        self._do_agente(pid, nome)
        with self._c() as c:
            atualizado = c.execute("UPDATE pedidos SET estado=CASE WHEN cancelar=1 THEN 'cancelada' ELSE 'erro' END, erro=?, fim=? "
                                   "WHERE id=? AND agente=? AND estado='executando'",
                                   (str(erro)[:1000], agora(), pid, nome)).rowcount
            if not atualizado: raise ValueError("Reserva não pertence mais ao agente ou pedido já encerrado.")
            self._encerrar_orfaos(c)
            c.execute("UPDATE agentes SET estado='ocioso', job=NULL, visto_em=? WHERE nome=?", (agora(), nome))
        self._espelhar(pid)

    def cancelar(self, pid):
        with self._c() as c:
            p = c.execute("SELECT estado,grupo FROM pedidos WHERE id=?", (pid,)).fetchone()
            if not p or p["estado"] not in ("pendente", "executando"): return False
            c.execute("UPDATE pedidos SET cancelar=1, estado=CASE WHEN estado='pendente' THEN 'cancelada' ELSE estado END, "
                      "etapa='cancelamento solicitado', fim=CASE WHEN estado='pendente' THEN ? ELSE fim END WHERE id=?", (agora(), pid))
            if p["grupo"]:
                c.execute("UPDATE pedidos SET cancelar=1, estado='cancelada', etapa='cancelado com o fluxo', fim=? "
                          "WHERE grupo=? AND estado='pendente'", (agora(), p["grupo"]))
        self._espelhar(pid)
        return True

    def redirecionar(self, pid, nome):
        """Pedido ainda pendente passa a ser direcionado a outro agente (FL05: Codex não pegou → Antigravity)."""
        with self._c() as c:
            return bool(c.execute("UPDATE pedidos SET preferido=?, etapa=? WHERE id=? AND estado='pendente' AND cancelar=0",
                                  (nome, f"direcionado a {nome}", pid)).rowcount)

    def pedidos(self, horas=24):
        limite = (datetime.datetime.now() - datetime.timedelta(hours=horas)).isoformat()
        with self._c() as c:
            recolhidos = self._recolher_abandonados(c)
            lista = [dict(r) for r in c.execute("SELECT * FROM pedidos WHERE estado IN ('pendente','executando') OR criado_em >= ? "
                                                "ORDER BY criado_em DESC", (limite,))]
        for r in recolhidos:
            self._espelhar(r)
        return lista

    def como_tarefa(self, p):
        """Formato das tarefas da Central (a interface atual mostra os pedidos sem alteração)."""
        estado = {"pendente": "na_fila", "executando": "executando"}.get(p["estado"], p["estado"])
        etapa = p["etapa"] or ""
        if p["estado"] == "pendente":
            livres = [a["nome"] for a in self.agentes() if a["estado"] == "ocioso"]
            etapa = ("na fila — " + aviso_fora_expediente(self.ws) if not em_expediente(self.ws)
                     else f"aguardando agente de plantão ({len(livres)} ocioso(s))" if livres
                     else "aguardando agente de plantão — nenhum agente ativo no momento")
        res = json.loads(p["resultado"]) if p.get("resultado") else None
        return {"id": p["id"], "tipo": "ia", "titulo": f"{ACOES[p['acao']][0]} — {p['caso']}", "usuario": p["solicitante"],
                "caso": p["caso"], "acao": p["acao"], "status": estado, "progresso": p["progresso"] or 0, "etapa": etapa,
                "detalhe": ((f"agente {p['agente']} · " if p["agente"] else "") + (p["detalhe"] or "")).strip(" ·"),
                "inicio": p["iniciado_em"] or p["criado_em"], "fim": p["fim"], "erro": p["erro"], "resultado": res,
                "observacoes": p["observacoes"], "agente": p["agente"], "etapas": self.etapas(p["id"]),
                "orcamento": json.loads(p["orcamento"]) if p.get("orcamento") else None,
                "uso_ia": json.loads(p["uso_ia"]) if p.get("uso_ia") else None,
                "execucao_id": self.execucao_id(p["id"])}


# ------------------------------------------------------------------ executores automáticos
def claude_exe():
    import shutil
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        base = os.path.join(appdata, "Claude", "claude-code")
        try:
            vs = sorted((d for d in os.listdir(base) if os.path.exists(os.path.join(base, d, "claude.exe"))),
                        key=lambda v: [int(x) for x in re.findall(r"\d+", v)])
            if vs:
                return os.path.join(base, vs[-1], "claude.exe")
        except OSError:
            pass
        npm_bin = os.path.join(appdata, "npm", "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
        if os.path.isfile(npm_bin):
            return npm_bin
    # binário nativo que acompanha a extensão Claude Code do VS Code (não vai para o PATH)
    ext = os.path.join(os.environ.get("USERPROFILE", ""), ".vscode", "extensions")
    try:
        cands = []
        for d in os.listdir(ext):
            m = re.match(r"anthropic\.claude-code-(\d+(?:\.\d+)*)-win32", d)
            exe = os.path.join(ext, d, "resources", "native-binary", "claude.exe")
            if m and os.path.isfile(exe):
                cands.append(([int(x) for x in m.group(1).split(".")], exe))
        if cands:
            return max(cands)[1]
    except OSError:
        pass
    # Instalador nativo: processos abertos antes da instalação mantêm PATH antigo.
    perfil = os.environ.get("USERPROFILE", "")
    if perfil:
        nativo = os.path.join(perfil, ".local", "bin", "claude.exe")
        if os.path.isfile(nativo):
            return nativo
    w = shutil.which("claude.exe")
    if w and w.lower().endswith(".exe") and os.path.isfile(w):
        return w
    return None


def codex_exe():
    for p in (os.path.join(os.environ.get("USERPROFILE", ""), ".codex", ".sandbox-bin", "codex.exe"),):
        if os.path.exists(p): return p
    from shutil import which
    return which("codex")


def executaveis_locais():
    """Inventário seguro dos CLIs; não lê conversas, credenciais ou arquivos dos casos."""
    import shutil
    saida = []
    for tipo, caminho in (("claude", claude_exe()), ("codex", codex_exe()),
                          ("gemini", shutil.which("gemini")), ("copilot", shutil.which("copilot"))):
        if caminho:
            saida.append({"tipo": tipo, "executavel": caminho})
    return saida


def provedores_api_ativos(ws):
    import executores_llm as EL
    out = []
    for tipo, prov in TIPOS_API.items():
        if EL.configuracao(ws, prov):
            out.append((tipo, prov))
    return out


def destinos_externos(ws, pl, preferido=None):
    """Identifica provedores pelo tipo registrado, sem depender do nome do agente."""
    import executores_llm as EL
    agentes = [a for a in pl.agentes() if a["aprovado"] and (not preferido or a["nome"] == preferido)]
    if preferido:
        tipo = agentes[0]["tipo"] if agentes else None
        api_padrao = any(preferido == "Central-" + p.capitalize() + " API" for p in EL.PROVEDORES_API)
        if tipo in TIPOS_API or api_padrao:
            return [p for p, _ in EL.provedores_api_configurados(ws)]
        return ["cli:" + tipo] if agentes and agentes[0]["modo"] == "auto" and tipo in TIPOS_CLI_AUTO else []
    destinos = [p for p, _ in EL.provedores_api_configurados(ws)]
    destinos.extend("cli:" + a["tipo"] for a in agentes if a["modo"] == "auto" and a["tipo"] in TIPOS_CLI_AUTO)
    return list(dict.fromkeys(destinos))


def provedor_pronto(tipo, ws=None):
    """(pronto, motivo). Só reserva pedido quem está instalado e logado."""
    try:
        if tipo == "simulado":
            return (os.environ.get("CPJ_PLANTAO_SIMULADO") == "1", "somente em teste")
        if tipo == "claude":
            exe = claude_exe()
            if not exe: return False, "Claude Code não instalado"
            j = json.loads(subprocess.run([exe, "auth", "status", "--json"], capture_output=True, text=True, timeout=30,
                                          creationflags=SEM_JANELA).stdout or "{}")
            return (True, "") if j.get("loggedIn") else (False, "Claude sem login (Sistema → Entrar no Claude)")
        if tipo == "codex":
            exe = codex_exe()
            if not exe: return False, "Codex CLI não encontrado"
            r = subprocess.run([exe, "login", "status"], capture_output=True, text=True, timeout=30, creationflags=SEM_JANELA)
            return (True, "") if "logged in" in (r.stdout + r.stderr).lower() else (False, "Codex sem login")
        if tipo in ("gemini", "copilot"):
            import shutil
            exe = shutil.which(tipo)
            if not exe: return False, f"{tipo} CLI não encontrado"
            r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20, creationflags=SEM_JANELA)
            return (True, "") if r.returncode == 0 else (False, f"{tipo} CLI indisponível")
        if tipo in TIPOS_API:
            if not ws: return False, "Workspace da Central indisponível"
            import executores_llm as EL
            prov = TIPOS_API[tipo]
            return (True, "") if EL.configuracao(ws, prov) else (False, f"{prov}: habilite o provedor e selecione chave e modelo")
    except Exception as e:
        return False, f"verificação falhou: {e}"
    return False, f"tipo {tipo} não tem modo automático (use o modo chat)"


def _matar(p):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=SEM_JANELA)
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    # Recolher o filho impede deixar um zumbi após cancelamento.
    p.wait(timeout=10)


def executar_pedido(pl, job, nome, tipo):
    """Sessões independentes, checkpoints persistentes e verificação de cada saída."""
    plano = pl.etapas(job["id"]) or plano_etapas(pl.ws, job)
    if job["acao"] == "relatorio" and not any(e["tipo"] == "consolidacao" for e in plano):
        base = _pasta_caso(pl.ws, job["caso"])
        if not all(os.path.isfile(os.path.join(base, s)) and os.path.getsize(os.path.join(base, s))
                   for s in SAIDAS_CONSOLIDACAO):
            plano = plano_etapas(pl.ws, dict(job, acao="analisar")) + plano
    # Checkpoints anteriores ao contrato também devem entregar seus registros,
    # mantendo a versão já reservada e a validação normal de cada saída.
    for e in plano:
        extras = list(SAIDAS_CONSOLIDACAO) if e["tipo"] == "consolidacao" else []
        if e["tipo"] in ("redacao", "ajuste"):
            v = e["arg"].get("proxima", e["arg"].get("versao"))
            extras.append(f"03-relatorios/rastreabilidade-v{v:02d}.md")
        e["saidas"].extend(s for s in extras if s not in e["saidas"])
    pl.gravar_etapas(job["id"], plano)
    trava = threading.Lock()
    def arquivos(e):
        return [os.path.join(_pasta_caso(pl.ws, job["caso"]), s) for s in e["saidas"]]
    def metadata(p):
        if not os.path.isfile(p): return None
        s = os.stat(p)
        return s.st_mtime_ns, s.st_size
    def rodar(e):
        if e["estado"] == "concluida" and all(os.path.isfile(p) and os.path.getsize(p) for p in arquivos(e)): return
        if not pl.progresso(job["id"], nome, etapa=e["etapa"]): raise RuntimeError("Cancelado pela Central.")
        if e["tipo"] == "ajuste":
            rev = os.path.join(_pasta_caso(pl.ws, job["caso"]), "03-relatorios", f"revisao-v{e['arg']['versao']:02d}.md")
            with open(rev, encoding="utf-8") as f: texto = f.read()
            m = re.search(r"Resultado:\s*\d+ sustentadas\s*·\s*(\d+) parciais\s*·\s*(\d+) não localizadas\s*·\s*(\d+) contraditórias", texto)
            if m and all(int(n) == 0 for n in m.groups()):
                e.update(estado="dispensada", inicio=agora(), fim=agora(), resumo="Revisão sem pendências")
                with trava: pl.gravar_etapas(job["id"], plano)
                return
        antes = {p: metadata(p) for p in arquivos(e)}
        e.update(estado="executando", inicio=agora(), fim=None)
        with trava: pl.gravar_etapas(job["id"], plano)
        try:
            res, reaproveitado = _chamar_sessao(pl, job, e, nome, tipo)
            e.update(**res)  # Preserva sessão consumida mesmo se o gate de saída falhar.
            for p in arquivos(e):
                meta = metadata(p)
                if not meta or not meta[1]: raise RuntimeError(f"{e['etapa']}: saída ausente ou vazia: {os.path.basename(p)}")
                if meta == antes[p] and not reaproveitado:
                    raise RuntimeError(f"{e['etapa']}: arquivo não atualizado: {os.path.basename(p)}")
            e.update(estado="concluida", fim=agora())
        except Exception as exc:
            e.update(estado="erro", fim=agora(), erro=str(exc))
            raise
        finally:
            with trava: pl.gravar_etapas(job["id"], plano)
    blocos = [e for e in plano if e["tipo"] == "blocos"]
    if blocos:
        with ThreadPoolExecutor(max_workers=min(3, len(blocos))) as pool:
            futuros = [pool.submit(rodar, e) for e in blocos]
            for f in futuros: f.result()
    for e in plano:
        if e["tipo"] != "blocos": rodar(e)
    return {"resumo": "; ".join(f"{e['etapa']}: {e['estado']} {e.get('resumo', '')}" for e in plano)[:1500],
            "log": next((e.get("log") for e in reversed(plano) if e.get("log")), "")}


def _chamar_sessao(pl, job, e, nome, tipo):
    """Sessão da etapa. Provedor de API (externo, com custo) grava a intenção ANTES e o resultado logo depois: se a
    execução cair no meio, a chamada nunca é repetida automaticamente (ResultadoIncerto -> operador).
    Retorna (resultado, reaproveitado)."""
    if tipo not in TIPOS_API:
        return _executar_sessao(pl, dict(job, _etapa=e), nome, tipo), False
    fx = Fluxos(pl.ws)
    et = fx.etapa_do_pedido(job["id"])
    if et is None:
        raise RuntimeError("Coordenação: etapa do pedido não registrada; a chamada externa não foi iniciada.")
    chave = f"{job['id']}:{e['id']}:{tipo}"
    reg = fx.registrar_intencao(et["id"], nome, chave)
    if not reg["nova"]:
        return reg["resultado"], True
    res = _executar_sessao(pl, dict(job, _etapa=e), nome, tipo)
    fx.registrar_resultado(et["id"], nome, chave, res)
    return res, False


def _executar_sessao(pl, job, nome, tipo):
    """Executa um pedido com o CLI do agente (modo automático). Lança exceção em falha."""
    ws, id_, acao = pl.ws, job["caso"], job["acao"]
    if tipo in TIPOS_API:
        import executores_llm as EL
        dest = EL.validar_consentimento(job)
        EL.OrcamentoIA(ws, job, pl)  # início antes de consultas de saúde e fallback
        prov = TIPOS_API[tipo]
        def tentar(provedor, cfg):
            if provedor != prov:
                pl.progresso(job["id"], nome, detalhe=f"{prov} indisponível; tentando {provedor}")
            return EL.executar(ws, job, nome, provedor, cfg, pl)
        return EL.executar_com_fallback(ws, prov, tentar, dest)
    import executores_llm as EL
    if tipo in TIPOS_CLI_AUTO: EL.validar_consentimento(job, "cli:" + tipo)
    from execucao_isolada import validar_executor
    validar_executor(tipo)
    if tipo == "claude":
        from execucao_isolada import executar_claude
        return executar_claude(pl, job, nome)
    orcamento = EL.OrcamentoIA(ws, job, pl)
    orcamento.verificar_cli(inicio=True)
    prompt = montar_prompt(job, ws, "auto")
    dlog = os.path.join(_pasta_caso(ws, id_), "ia-logs"); os.makedirs(dlog, exist_ok=True)
    log = os.path.join(dlog, f"{datetime.datetime.now():%Y%m%d-%H%M%S-%f}-{job['id']}-{acao}-{tipo}.jsonl")
    ultima = os.path.join(dlog, f"{os.path.basename(log)}.resposta.txt")
    pfile = os.path.join(_pasta_caso(ws, id_), "ia-progresso.json")
    if job.get("_etapa", {}).get("tipo") == "blocos":
        pfile = os.path.join(_pasta_caso(ws, id_), "ia-progresso-" + job["_etapa"]["id"] + ".json")
    if os.path.exists(pfile): os.remove(pfile)
    if tipo == "simulado":   # somente testes automatizados (CPJ_PLANTAO_SIMULADO=1)
        cmd = [sys.executable, "-c", os.environ.get("CPJ_PLANTAO_SIMULADO_CMD", "import time; time.sleep(2); print('{\"type\": \"result\", \"subtype\": \"success\", \"result\": \"ok\"}')")]
    else:
        raise RuntimeError(f"Tipo {tipo} sem modo automático.")
    env = dict(os.environ, CPJ_WORKSPACE=ws, CPJ_CASO=id_, CPJ_ACAO=acao, PYTHONIOENCODING="utf-8")
    if job.get("_etapa"):
        env.update(CPJ_ETAPA=job["_etapa"]["tipo"], CPJ_ETAPA_ARG=json.dumps(job["_etapa"]["arg"]))
    inicio = time.time()
    p = subprocess.Popen(cmd, cwd=ws, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", creationflags=SEM_JANELA, start_new_session=os.name != "nt")
    acoes, ultimo, resultado, cancelado, saida_cli = 0, "", None, [False], []
    erro_orcamento = []

    def vigia():   # sinal de vida + cancelamento mesmo quando o CLI fica em silêncio
        while p.poll() is None:
            try: orcamento.verificar_cli()
            except EL.OrcamentoExcedido as exc:
                erro_orcamento.append(exc); _matar(p); return
            pct, etapa = None, None
            if os.path.exists(pfile):
                try: pj = json.load(open(pfile, encoding="utf-8")); pct, etapa = int(pj["pct"]), pj["etapa"]
                except Exception: pass
            det = f"{acoes} ações · {int(time.time() - inicio) // 60} min" + (f" · última: {ultimo}" if ultimo else "")
            try:
                ativo = pl.progresso(job["id"], nome, pct, etapa, det)
            except sqlite3.OperationalError:
                # Uma disputa temporária pelo SQLite não desliga o vigia de cancelamento.
                time.sleep(1)
                continue
            except ValueError:
                ativo = False  # reserva transferida: a sessão antiga deve parar
            if not ativo:
                cancelado[0] = True; _matar(p); return
            time.sleep(4)
    threading.Thread(target=vigia, daemon=True).start()
    with open(log, "w", encoding="utf-8") as lg:
        for ln in p.stdout:
            lg.write(ln)
            if tipo not in ("claude", "codex", "simulado"):
                saida_cli.append(ln)
            try: ev = json.loads(ln)
            except ValueError: continue
            msg = ev.get("msg") if isinstance(ev.get("msg"), dict) else {}
            t = str(ev.get("type") or msg.get("type") or "")
            if ev.get("type") == "assistant":
                for c in ev.get("message", {}).get("content", []):
                    if c.get("type") == "tool_use":
                        acoes += 1; inp = c.get("input") or {}
                        alvo = inp.get("file_path") or inp.get("command") or inp.get("skill") or inp.get("description") or ""
                        ultimo = f"{c.get('name')}: {str(alvo)[:70]}"
            elif ev.get("type") == "result":
                resultado = ev
            elif re.search(r"command|exec|tool|patch|file", t or "", re.I):
                acoes += 1; ultimo = (t or "")[:60]
    p.wait()
    p.stdout.close()
    if erro_orcamento: raise erro_orcamento[0]
    orcamento.verificar_cli()
    if cancelado[0] or (pl.pedido(job["id"]) or {}).get("cancelar"): raise RuntimeError("Cancelado pela Central.")
    if tipo in ("claude", "simulado"):
        if p.returncode != 0 or not resultado or resultado.get("is_error") or resultado.get("subtype") != "success":
            raise RuntimeError(f"Agente não concluiu: {str((resultado or {}).get('result') or p.returncode)[:300]} "
                               f"(log: {os.path.relpath(log, ws)})")
        resumo = resultado.get("result") or ""
    elif tipo == "codex":
        if p.returncode != 0: raise RuntimeError(f"Codex terminou com código {p.returncode} (log: {os.path.relpath(log, ws)})")
        resumo = open(ultima, encoding="utf-8", errors="replace").read() if os.path.exists(ultima) else ""
    else:
        if p.returncode != 0: raise RuntimeError(f"{tipo} terminou com código {p.returncode} (log: {os.path.relpath(log, ws)})")
        resumo = "".join(saida_cli)
    return {"resumo": resumo[:1500], "log": os.path.relpath(log, ws)}


def snapshot_entregas(ws, id_):
    """Metadados dos derivados antes de executar: arquivos antigos não provam uma entrega nova."""
    base = _pasta_caso(ws, id_)
    anteriores = {}
    for pasta in ("02-analise", "03-relatorios"):
        d = os.path.join(base, pasta)
        if not os.path.isdir(d): continue
        for nome in os.listdir(d):
            p = os.path.join(d, nome)
            if os.path.isfile(p):
                st = os.stat(p)
                anteriores[os.path.join(pasta, nome)] = (st.st_mtime_ns, st.st_size)
    return anteriores


def pos_processar(ws, id_, acao, anteriores=None, pedido=None):
    """Garantia: DOCX da minuta mais recente e reindexação — não depende do agente."""
    extra = {}
    if acao == "fluxograma":     # FL05: só confere o PNG; o DOCX é do redator, que pediu a figura
        png = params_fluxograma(ws, id_, (pedido or {}).get("observacoes"))["png"]
        try:
            from PIL import Image
            with Image.open(png) as im:
                formato = im.format; im.load()          # load() decodifica tudo: arquivo truncado ou corrompido falha aqui
        except Exception: formato = None
        if formato != "PNG":
            raise ValueError(f"Fluxograma não entregue: PNG ausente ou inválido em {png}")
        return {"png": png}
    if acao in ("relatorio", "completo", "esteira"):
        sys.path.insert(0, AQUI)
        from tarefas import gerar_docx
        d = os.path.join(_pasta_caso(ws, id_), "03-relatorios")
        mins = sorted((f for f in os.listdir(d) if re.match(r"minuta-v\d+\.md$", f)), key=lambda f: int(re.findall(r"\d+", f)[0])) \
            if os.path.isdir(d) else []
        if mins:
            m = mins[-1]; v = re.findall(r"\d+", m)[0]; docx = os.path.join(d, f"RELATORIO-{id_}-v{v}.docx")
            # A entrega final usa o modelo oficial, inclusive sua assinatura;
            # um DOCX recente criado pelo agente pode não seguir esse modelo.
            gerar_docx(ws, id_, m)
            extra = {"minuta": m, "docx": os.path.basename(docx)}
        else:
            raise RuntimeError("Relatório não entregue: nenhuma minuta encontrada em 03-relatorios.")
    base = _pasta_caso(ws, id_)
    esperados = {"analisar": ["02-analise/ficha-caso.md", "02-analise/pessoas.csv"],
                 "financeiro": ["02-analise/fluxo-financeiro.md", "02-analise/fluxo-financeiro.csv"]}.get(acao, [])
    if acao in ("relatorio", "completo", "esteira"):
        esperados = ["03-relatorios/" + m]
    if acao == "revisar":
        d = os.path.join(base, "03-relatorios")
        mins = [f for f in os.listdir(d) if re.fullmatch(r"minuta-v\d+\.md", f)] if os.path.isdir(d) else []
        if not mins: raise RuntimeError("Revisão exige uma minuta existente.")
        m = max(mins, key=lambda f: int(re.findall(r"\d+", f)[0]))
        esperados = ["03-relatorios/" + m.replace("minuta-", "revisao-")]
    for arquivo in esperados:
        p = os.path.join(base, arquivo)
        if not os.path.isfile(p) or not os.path.getsize(p):
            raise RuntimeError(f"Etapa {acao} não entregou o arquivo esperado: {arquivo}")
        st = os.stat(p)
        if anteriores is not None and anteriores.get(os.path.normpath(arquivo)) == (st.st_mtime_ns, st.st_size):
            raise RuntimeError(f"Etapa {acao} não atualizou o arquivo esperado: {arquivo}")
    r = subprocess.run([sys.executable, os.path.join(S_BASE, "indexar.py")], env=dict(os.environ, CPJ_WORKSPACE=ws, PYTHONIOENCODING="utf-8"),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=SEM_JANELA)
    if r.returncode:
        raise RuntimeError(f"Indexação falhou após {acao}: {(r.stderr or r.stdout)[-1000:]}")
    return extra


def trabalhar(ws, nome, tipo, parar=None, aprovado=None, intervalo=3):
    """Laço do agente automático: sinal de vida, reserva quando ocioso e pronto, executa, devolve o resultado."""
    pl = Plantao(ws)
    pl.registrar(nome, tipo, "auto", aprovado=aprovado)
    ultimo_teste, pronto, motivo = 0, False, ""
    while not (parar and parar.is_set()):
        if not em_expediente(ws):   # não reserva nada fora do horário (um pedido já iniciado termina normalmente)
            pl.sinal(nome, "fora do expediente", aviso_fora_expediente(ws))
            (parar.wait(max(intervalo, 30)) if parar else time.sleep(max(intervalo, 30)))
            continue
        if time.time() - ultimo_teste > 60:
            pronto, motivo = provedor_pronto(tipo, ws); ultimo_teste = time.time()
        job = None
        if pronto:
            pl.sinal(nome, "ocioso", "")
            job = pl.reivindicar(nome)
        else:
            pl.sinal(nome, "indisponível", motivo)
        if job:
            try:
                anteriores = snapshot_entregas(ws, job["caso"])
                res = executar_pedido(pl, job, nome, tipo)
                res.update(pos_processar(ws, job["caso"], job["acao"], anteriores))
                pl.concluir(job["id"], nome, res)
            except Exception as e:
                try:
                    pl.falhar(job["id"], nome, str(e))
                except ValueError:
                    # Outra sessão já encerrou ou assumiu o pedido; não sobrescrever nem parar o worker.
                    pass
            continue
        (parar.wait(intervalo) if parar else time.sleep(intervalo))
