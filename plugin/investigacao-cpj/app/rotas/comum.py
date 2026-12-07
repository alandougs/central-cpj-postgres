#!/usr/bin/env python3
"""Utilitários compartilhados, autenticação, controle de fila e painel da Central CPJ."""
import datetime
import functools
import hashlib
import ipaddress
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from flask import abort, jsonify, request, session

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.dirname(AQUI)
S_PDF = os.path.join(PLUGIN, "skills", "pdf-autos-policiais", "scripts")
S_BASE = os.path.join(PLUGIN, "skills", "base-cpj", "scripts")
sys.path.insert(0, S_BASE)
sys.path.insert(0, AQUI)

import caso as C  # noqa: E402
import consulta as Q  # noqa: E402
import dados_os as D_OS  # noqa: E402
import rag as R  # noqa: E402
import referencias as RF  # noqa: E402
from auth import Auth, DESCRICAO, PERFIS, TODAS  # noqa: E402
from tarefas import SEM_JANELA, Tarefas, gerar_docx, gerar_pdf, soffice  # noqa: E402
from fluxo_execucao import Fluxos, dono_extracao_local  # noqa: E402

WS = C.WS
PY = sys.executable
def _achar_tesseract():
    """Pasta do OCR: configuração explícita, projeto portátil, instalações ou PATH."""
    raiz = os.path.dirname(os.path.dirname(PLUGIN))
    candidatos = [os.environ.get("CPJ_TESSERACT", ""),
                  os.path.join(WS, "ferramentas", "tesseract"),
                  os.path.join(raiz, "ferramentas", "tesseract"),
                  r"C:\Program Files\Tesseract-OCR", r"C:\Program Files\PDF24\tesseract"]
    for d in candidatos:
        exe = d if d.lower().endswith("tesseract.exe") else os.path.join(d, "tesseract.exe")
        if d and os.path.isfile(exe):
            return os.path.dirname(exe)
    exe = shutil.which("tesseract")
    return os.path.dirname(exe) if exe else r"C:\Program Files\Tesseract-OCR"


TESS_DIR = _achar_tesseract()
TESSDATA_LOCAL = next(
    (d for d in (os.path.join(WS, "ferramentas", "tessdata"), os.path.join(os.path.dirname(os.path.dirname(PLUGIN)), "ferramentas", "tessdata"))
     if os.path.exists(os.path.join(d, "por.traineddata"))),
    os.path.join(WS, "ferramentas", "tessdata"),
)
EXT_OK = {".pdf", ".md", ".csv"}

_auth_inst = Auth(WS)


class _AuthProxy:
    def __getattr__(self, name):
        return getattr(_auth_inst, name)

    def __setattr__(self, name, value):
        if name == "_inst":
            globals()["_auth_inst"] = value
        else:
            setattr(_auth_inst, name, value)

    def __repr__(self):
        return repr(_auth_inst)

    def __bool__(self):
        return bool(_auth_inst)


auth = _AuthProxy()
_tarefas_inst = Tarefas(WS, C, auth)


class _TarefasProxy:
    def __getattr__(self, name):
        return getattr(_tarefas_inst, name)

    def __setattr__(self, name, value):
        if name == "_inst":
            globals()["_tarefas_inst"] = value
        else:
            setattr(_tarefas_inst, name, value)

    def __repr__(self):
        return repr(_tarefas_inst)

    def __bool__(self):
        return bool(_tarefas_inst)


tarefas = _TarefasProxy()
fila = queue.Queue()
trava = threading.Lock()
REDE_ARQ = os.path.join(WS, "config", "rede.json")

_ocr_trava = threading.Lock()
_ocr_cache = {"chave": None, "idioma": None, "expira": 0}
_painel_trava = threading.Lock()
_painel_cache = {"chave": None, "gerando": False, "erro": False, "retentar_apos": 0}


# ================================================================== utilidades básicas
def agora():
    return datetime.datetime.now().isoformat(timespec="seconds")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def nome_seguro(n):
    base, ext = os.path.splitext(os.path.basename(n or "arquivo"))
    base = re.sub(r"[^\w\-. ]+", "_", base, flags=re.U).strip(" ._") or "arquivo"
    return base[:80], ext.lower()


def rede_cfg():
    d = {"compartilhar": False, "porta": 8765, "https": True}
    if os.path.exists(REDE_ARQ):
        d.update(json.load(open(REDE_ARQ, encoding="utf-8")))
    return d


def ips_locais():
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(i for i in ips if not i.startswith("127."))


def eh_local():
    remoto = request.remote_addr or ""
    if remoto in ("127.0.0.1", "::1"):
        return True
    if os.environ.get("CPJ_DOCKER") == "1":
        try:
            return ipaddress.ip_address(remoto).is_private
        except ValueError:
            return False
    return False


def pasta_usuario(login):
    d = os.path.join(WS, "usuarios", login)
    for s in ("", "relatorios", "documentos"):
        os.makedirs(os.path.join(d, s), exist_ok=True)
    return d


def ambiente_ocr():
    env = dict(os.environ, CPJ_WORKSPACE=WS, PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    if os.path.isdir(TESS_DIR):
        escolhido = os.path.normcase(os.path.abspath(TESS_DIR))
        outros = [p for p in env.get("PATH", "").split(os.pathsep)
                  if os.path.normcase(os.path.abspath(p)) != escolhido]
        env["PATH"] = os.pathsep.join([TESS_DIR, *outros])
    if os.path.exists(os.path.join(TESSDATA_LOCAL, "por.traineddata")):
        env["TESSDATA_PREFIX"] = TESSDATA_LOCAL
    return env


def assinatura_arquivo(p):
    try:
        st = os.stat(p)
        return st.st_mtime_ns, st.st_size
    except FileNotFoundError:
        return None


def idioma_ocr(env):
    exe = shutil.which("tesseract", path=env.get("PATH")) or os.path.join(TESS_DIR, "tesseract.exe")
    tessdata = env.get("TESSDATA_PREFIX") or os.path.join(TESS_DIR, "tessdata")
    chave = (
        exe,
        assinatura_arquivo(exe),
        env.get("PATH"),
        tessdata,
        assinatura_arquivo(os.path.join(tessdata, "por.traineddata")),
        assinatura_arquivo(os.path.join(tessdata, "eng.traineddata")),
    )
    with _ocr_trava:
        if _ocr_cache["chave"] == chave and time.monotonic() < _ocr_cache["expira"]:
            return _ocr_cache["idioma"]
        idioma = None
        try:
            r = subprocess.run(
                [exe, "--list-langs"],
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=SEM_JANELA,
            )
            langs = r.stdout.split() if r.returncode == 0 else []
            idioma = "por" if "por" in langs else ("eng" if "eng" in langs else None)
        except (OSError, subprocess.SubprocessError):
            pass
        _ocr_cache.update(
            chave=chave, idioma=idioma, expira=time.monotonic() + (300 if idioma else 30)
        )
        return idioma


# ================================================================== autenticação e permissões
def usuario_solo_local():
    """Entrada direta só em loopback/Host local, pelo admin definido em config\\solo.json."""
    if (request.remote_addr not in ("127.0.0.1", "::1")
            or request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost", "[::1]")):
        return None
    try:
        with open(os.path.join(WS, "config", "solo.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        if not cfg.get("ativo"):
            return None
        if "usuario" in cfg and not isinstance(cfg["usuario"], str):
            return None
        return auth.usuario_solo(cfg.get("usuario"))
    except (OSError, ValueError, AttributeError):
        return None


def usuario():
    u = session.get("u")
    atual = auth.obter_sessao(u, session.get("v")) if u else None
    if u and atual is None:
        session.clear()
    if atual is None:
        atual = usuario_solo_local()
    return atual


def vincular_sessao(u):
    session.clear()
    session.permanent = True
    session["u"] = u["login"]
    session["v"] = u["_sessao_id"]


def requer(*perms):
    def deco(fn):
        @functools.wraps(fn)
        def w(*a, **k):
            u = usuario()
            if not u:
                return jsonify({"erro": "Sessão expirada. Entre novamente.", "login": True}), 401
            if u.get("trocar_senha") and request.endpoint not in ("usuarios.api_minha_senha", "api_minha_senha"):
                return jsonify({"erro": "Troque a senha temporária para continuar.", "trocar_senha": True}), 428
            if perms and not any(auth.pode(u["perfil"], p) for p in perms):
                return jsonify({"erro": "Sem permissão."}), 403
            request.usuario = u
            return fn(*a, **k)
        return w
    return deco


def auditar(acao, alvo=""):
    u = getattr(request, "usuario", None) or usuario() or {}
    auth.auditar(u.get("login", "-"), request.remote_addr, acao, alvo)


# ================================================================== processamento de documentos
def proc_path(id_):
    return os.path.join(C.caminho(id_), "processamento.json")


def ler_proc(id_):
    with trava:
        p = proc_path(id_)
        if not os.path.exists(p):
            return {"trabalhos": []}
        with open(p, encoding="utf-8") as f:
            return json.load(f)


def gravar_proc(id_, dados):
    with trava:
        p = proc_path(id_)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        for tentativa in range(3):
            try:
                os.replace(tmp, p)
                break
            except OSError as erro:
                if not isinstance(erro, PermissionError) and getattr(erro, "winerror", None) != 5:
                    raise
                if tentativa == 2:
                    raise
                time.sleep(0.02 * (tentativa + 1))


def alterar_proc(id_, mutador_fn):
    with C.trava(id_):
        proc = ler_proc(id_)
        res = mutador_fn(proc)
        if res is not None:
            proc = res
        gravar_proc(id_, proc)
        return proc


def atualizar_trabalho(id_, doc, **campos):
    def _mutar(d):
        trabs = d.setdefault("trabalhos", [])
        for t in trabs:
            if t.get("doc") == doc:
                t.update(campos)
                break
        else:
            novo = {"doc": doc, "status": "processando", "progresso": 0}
            novo.update(campos)
            trabs.append(novo)
        return d
    return alterar_proc(id_, _mutar)


def registrar_tratamento(id_, linhas):
    with open(os.path.join(C.caminho(id_), "registro-tratamento.md"), "a", encoding="utf-8") as f:
        f.write("\n" + "\n".join(linhas) + "\n")


class Cancelado(Exception):
    """Processamento interrompido a pedido do operador."""


_execucoes = {}                            # (caso, doc) -> processo local em execução
_execucoes_trava = threading.Lock()
ETAPAS_SCRIPT = {"extrair.py": "Extração/OCR", "diagnostico.py": "Diagnóstico do PDF", "tabelas.py": "Tabelas (CSV)",
                 "entidades.py": "Dados críticos", "dados_json.py": "Consolidação", "indexar.py": "Indexação"}


def motivo_falha(saida, script):
    """Causa legível a partir da saída do script; o log mantém o rastreamento completo."""
    linhas = [l.strip() for l in saida.splitlines() if l.strip()]
    ultima = next((l for l in reversed(linhas) if re.match(r"^[A-Za-z_.]*(?:Error|Exception|Exit)\b|^\w+Error:", l)), linhas[-1] if linhas else "")
    texto = " ".join(linhas[-3:])
    if re.search(r"PermissionError|WinError (?:5|32)\b|Acesso negado|being used by another process", texto, re.I):
        causa = "o Windows bloqueou o acesso a um arquivo (em uso por outro programa, como antivírus ou indexação)"
    elif "MemoryError" in texto:
        causa = "memória insuficiente para este documento; feche outros programas"
    elif re.search(r"No space left|WinError 112\b", texto, re.I):
        causa = "disco cheio"
    else:
        causa = re.sub(r"^\w+(?:Error|Exception|Exit):\s*", "", ultima)[:200] or "erro sem mensagem"
    etapa = ETAPAS_SCRIPT.get(script, script)
    return f"{etapa}: {causa}. Reprocesse o documento; páginas já extraídas são aproveitadas. Detalhes em processamento.log."


def cancelamento_pedido(chave):
    return bool(chave) and bool(ler_proc_item(*chave).get("cancelar_pedido"))


def _encerrar(p):
    """Encerra o script e os filhos (Tesseract etc.)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=SEM_JANELA)
    else:
        p.kill()


def rodar(cmd, env, log, progresso=None, chave=None):
    if cancelamento_pedido(chave):
        raise Cancelado()
    with open(log, "a", encoding="utf-8") as lg:
        lg.write(f"\n[{agora()}] $ {' '.join(cmd)}\n")
        lg.flush()
        p = subprocess.Popen(
            cmd,
            env=dict(env, PYTHONIOENCODING="utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=SEM_JANELA,
        )
        if chave:
            with _execucoes_trava:
                _execucoes[chave] = p
        try:
            saida = []
            for ln in p.stdout:
                m = re.match(r"progresso (\d+)/(\d+)", ln)
                if m and progresso:
                    progresso(int(m.group(1)), int(m.group(2)))
                    continue
                saida.append(ln)
                lg.write(ln)
            p.wait()
        finally:
            if chave:
                with _execucoes_trava:
                    _execucoes.pop(chave, None)
            p.stdout.close()
        if p.returncode != 0:
            if cancelamento_pedido(chave):
                raise Cancelado()
            raise RuntimeError(motivo_falha("".join(saida), os.path.basename(cmd[1])))
        return "".join(saida)


def cancelar_trabalho(id_, doc, enfileirado):
    """Cancela item na fila ou interrompe o processamento local em curso. Devolve o novo estado."""
    resultado = {}

    def _mutar(d):
        t = next((t for t in d.get("trabalhos", []) if t.get("doc") == doc), None)
        if not t or t.get("enfileirado") != enfileirado:
            raise LookupError("Processamento não encontrado ou já substituído.")
        if t.get("status") == "na_fila":
            t.update(status="cancelado", etapa="cancelado antes de iniciar", fim=agora(), cancelar_pedido=True)
        elif t.get("status") == "processando":
            t.update(cancelar_pedido=True, etapa="cancelando…")
        else:
            raise ValueError("Só é possível cancelar o que está na fila ou em processamento.")
        resultado["status"] = t["status"]
        return d
    alterar_proc(id_, _mutar)
    with _execucoes_trava:
        p = _execucoes.get((id_, doc))
    if p and p.poll() is None:
        _encerrar(p)
    return resultado["status"]


def modulo_visual():
    import importlib.util
    spec = importlib.util.spec_from_file_location("transcrever_visual_cpj", os.path.join(S_PDF, "transcrever_visual.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def plano_transcricao_visual(id_, todas=False, documentos=None):
    """Seleciona páginas pelo diagnóstico local, nunca por parâmetros do cliente."""
    from pathlib import Path
    raiz = Path(C.caminho(id_)).resolve()
    extracao = raiz / "01-extracao"
    m = modulo_visual()
    plano = []
    if not extracao.exists(): return plano
    for pasta in sorted(extracao.iterdir()):
        if not pasta.is_dir(): continue
        if documentos is not None and pasta.name not in documentos: continue
        if not pasta.resolve().is_relative_to(raiz): raise ValueError("Extração fora do caso.")
        rel = m.ler_json(pasta, "relatorio_extracao.json")
        if not rel: continue
        arquivo = rel.get("arquivo", "")
        if not isinstance(arquivo, str) or os.path.basename(arquivo) != arquivo or not arquivo.lower().endswith(".pdf"):
            continue
        original = (raiz / "00-originais" / arquivo).resolve()
        if not original.is_relative_to(raiz / "00-originais"): raise ValueError("Original fora do caso.")
        if not m.ler_json(pasta, "qualidade.json") and original.is_file():
            rodar([PY, os.path.join(S_PDF, "qualidade.py"), str(pasta), "--pdf", str(original)], ambiente_ocr(), str(pasta / "qualidade.log"))
        paginas = list(range(1, rel.get("paginas", 0) + 1)) if todas else m.paginas_pendentes(pasta)
        if paginas: plano.append({"doc": pasta.name, "paginas": paginas, "arquivo": arquivo})
    return plano


def transcricao_visual(tid, id_, plano, consentimento):
    from pathlib import Path
    import executores_llm as EL
    raiz = Path(C.caminho(id_)).resolve()
    m = modulo_visual()
    job = {"id": tid, "solicitante": consentimento["usuario"], "consentimento": consentimento,
           "grupo": (tarefas.obter(tid) or {}).get("grupo_ia")}
    destinos = EL.validar_consentimento(job, escopo="transcricao_visual")
    class Uso:
        def pedido(self, pedido):
            t = tarefas.obter(pedido) or {}
            return {"cancelar": t.get("status") == "cancelada"}
        def registrar_uso_ia(self, pedido, limites, uso): tarefas.at(pedido, orcamento=limites, uso_ia=uso)
    orcamento = EL.OrcamentoIA(WS, job, Uso())
    total = sum(len(d["paginas"]) for d in plano)
    feitas = 0
    resultados = []
    for d in plano:
        pasta = (raiz / "01-extracao" / d["doc"]).resolve()
        original = (raiz / "00-originais" / d["arquivo"]).resolve()
        if not pasta.is_relative_to(raiz / "01-extracao") or not original.is_relative_to(raiz / "00-originais"):
            raise ValueError("Documento fora do caso.")
        meta = m.validar_replay(pasta, original, ambiente=ambiente_ocr())
        assinatura = m.assinatura_checkpoints(pasta)
        def progresso(i, n, pagina):
            if Uso().pedido(tid)["cancelar"]: raise RuntimeError("Cancelado pela Central.")
            tarefas.at(tid, etapa=f"transcrição visual · {d['doc']} · página {pagina}", progresso=int(80 * (feitas + i) / max(1, total)))
        def executor(png):
            return EL.rotear(WS, capacidades=["vision"], destinos_aceitos=destinos,
                executor=lambda prov, cfg: EL.transcrever_png(WS, job, prov, cfg, png, orcamento))
        if Uso().pedido(tid)["cancelar"]: return {"cancelada": True}
        try: r = m.transcrever(pasta, executor, original, progresso, paginas=d["paginas"])
        except RuntimeError:
            if Uso().pedido(tid)["cancelar"]: return {"cancelada": True}
            raise
        if Uso().pedido(tid)["cancelar"]: return {"cancelada": True}
        feitas += len(d["paginas"])
        if m.assinatura_checkpoints(pasta) != assinatura:
            raise RuntimeError("Checkpoint mudou durante a chamada visual; replay bloqueado. Retome após concluir o processamento local.")
        m.validar_replay(pasta, original, ambiente=ambiente_ocr())
        # O replay também incorpora arquivos de uma execução interrompida.
        cmd = [PY, os.path.join(S_PDF, "extrair.py"), str(original), "--saida", str(pasta), "--sem-reaproveitar"]
        for campo, flag in (("lang", "--lang"), ("dpi", "--dpi"), ("min_chars", "--min-chars"), ("conf_min", "--conf-min"), ("ocr", "--ocr"), ("texto_misto", "--texto-misto")):
            if campo in meta: cmd += [flag, str(meta[campo])]
        log = str(pasta / f"transcricao-visual-{tid}.log")
        rodar(cmd, ambiente_ocr(), log)
        rodar([PY, os.path.join(S_PDF, "qualidade.py"), str(pasta), "--pdf", str(original)], ambiente_ocr(), log)
        C.importar_ip(id_, relatorio=m.ler_json(pasta, "relatorio_extracao.json"), pasta=d["doc"])
        registrar_tratamento(id_, [f"- Transcrição visual por API: {d['doc']}, páginas {d['paginas']}; origem registrada em cada arquivo; CONFERIR. Originais preservados; replay dos checkpoints."])
        resultados.append({"doc": d["doc"], **r})
    tarefas.indexar()
    return {"documentos": resultados, "paginas": total}


MODOS_PROCESSAMENTO = {"rapido", "inteligente", "ia_completa"}


def preparar_modo(modo, usuario, pdfs, consentimento=None):
    """Prévia local de páginas; nenhum pedido combinado sem confirmação positiva."""
    import executores_llm as EL
    if modo not in MODOS_PROCESSAMENTO: raise ValueError("Modo de processamento inválido.")
    if modo == "rapido" or not pdfs: return None, None, None
    destinos = [p for p, _ in EL.provedores_api_configurados(WS) if "vision" in EL.CAPACIDADES_PROVEDOR.get(p, set())]
    if not destinos or not auth.pode(usuario["perfil"], "ia"):
        if modo == "ia_completa": raise ValueError("IA Completa exige permissão de IA e provedor ativo com modelo de visão.")
        return None, "Inteligente: apenas processamento local; API de visão indisponível ou sem permissão de IA.", None
    import pypdfium2 as pdfium
    from contextlib import closing
    total = 0
    for pdf in pdfs:
        with closing(pdfium.PdfDocument(str(pdf))) as doc: total += len(doc)
    if consentimento is None:
        return None, None, {"requer_consentimento": True, "escopo": "transcricao_visual", "destinos": destinos, "paginas": total, "modo": modo,
                            "aviso": "IA Completa: todas as páginas serão enviadas." if modo == "ia_completa" else "Inteligente: somente páginas reprovadas pelo diagnóstico local serão enviadas, até o total indicado."}
    if not isinstance(consentimento, dict) or any(k in consentimento and not isinstance(consentimento[k], bool) for k in ("aceito", "recusado")):
        raise ValueError("Consentimento inválido.")
    if consentimento.get("recusado") is True or consentimento.get("aceito") is False:
        return None, None, {"ok": True, "recusado": True, "mensagem": "Envio recusado; processamento combinado não iniciado."}
    aceitos = consentimento.get("destinos")
    if (consentimento.get("aceito") is not True or consentimento.get("escopo", "transcricao_visual") != "transcricao_visual" or
        not isinstance(aceitos, list) or not aceitos or not all(isinstance(p, str) and p in destinos for p in aceitos)):
        raise ValueError("Confirme o envio externo e os destinos apresentados.")
    return EL.criar_consentimento(usuario["login"], aceitos, escopo="transcricao_visual"), None, None


def limitacao_ocr(rel):
    """Alerta quando a extração rodou sem OCR e deixou páginas sem texto; None se não houver ou se o relatório for inválido."""
    if not isinstance(rel, dict) or not isinstance(rel.get("ferramentas"), dict):
        return None
    pendentes = rel.get("pendentes_transcricao_visual") or []
    if rel["ferramentas"].get("ocr") != "indisponível" or not pendentes:
        return None
    return (f"OCR indisponível (Tesseract ou idioma português não encontrado): {len(pendentes)} página(s) sem texto "
            "ficaram pendentes. Verifique o Tesseract e o pacote de idioma e reprocesse o documento.")


def gerar_mapa_proposto(id_, log=None, chave=None):
    """MQ12 na extração: proposta do mapa de folhas de todos os documentos do caso em 02-analise/mapa-folhas-proposto.md/.json
    (o redator a copia, conferida, para a seção '## Mapa de folhas' da rastreabilidade). Substitui a proposta anterior.
    Retorna o caminho ou None (sem transcrição por página ou falha; nunca interrompe a extração, exceto cancelamento)."""
    import uuid
    base = C.caminho(id_)
    ext, ana = os.path.join(base, "01-extracao"), os.path.join(base, "02-analise")
    if not os.path.isdir(ext):
        return None
    os.makedirs(ana, exist_ok=True)
    tmp = os.path.join(ana, f".mapa-folhas-{uuid.uuid4().hex[:10]}.md")
    final = os.path.join(ana, "mapa-folhas-proposto.md")
    try:
        rodar([PY, os.path.join(PLUGIN, "skills", "relatorio-ip-fraude", "scripts", "mapa_folhas.py"), "--extracao", ext, "--saida", tmp],
              ambiente_ocr(), log or os.path.join(ana, "mapa-folhas.log"), chave=chave)
        if not os.path.isfile(tmp):
            return None
        os.replace(tmp[:-3] + ".json", final[:-3] + ".json")
        os.replace(tmp, final)
        return final
    except Cancelado:
        raise
    except Exception:
        return None
    finally:
        for p in (tmp, tmp[:-3] + ".json"):
            if os.path.exists(p):
                os.remove(p)


def processar(trab, app_logger=None):
    id_, doc, arq = trab["caso"], trab["doc"], trab["arquivo"]
    base = C.caminho(id_)
    orig = os.path.join(base, "00-originais", arq)
    dest = os.path.join(base, "01-extracao", doc)
    os.makedirs(dest, exist_ok=True)
    log = os.path.join(dest, "processamento.log")
    env = ambiente_ocr()
    ext = os.path.splitext(arq)[1].lower()
    chave = (id_, doc)

    def etapa(nome, **x):
        if cancelamento_pedido(chave):
            raise Cancelado()
        atualizar_trabalho(id_, doc, etapa=nome, **x)
    iniciar = {}

    def _iniciar(d):
        t = next((t for t in d.get("trabalhos", []) if t.get("doc") == doc), None)
        if t and (t.get("status") == "cancelado" or t.get("cancelar_pedido")):
            return d                       # cancelado enquanto aguardava: não inicia
        if t and trab.get("enfileirado") and t.get("enfileirado") != trab["enfileirado"]:
            return d                       # pedido antigo, substituído por novo reprocessamento
        iniciar["ok"] = True
        if t is None:
            t = {"doc": doc}
            d.setdefault("trabalhos", []).append(t)
        t.update(status="processando", inicio=agora(), erro=None, progresso=0)
        return d
    alterar_proc(id_, _iniciar)
    if not iniciar:
        return
    try:
        etapa("dados da O.S. (texto original)", progresso=1)
        try:
            D_OS.aplicar(C, id_, D_OS.ler_original(orig), arq)
        except Exception:
            if app_logger:
                app_logger.exception("Falha no preenchimento inicial da O.S. %s", id_)
        if ext == ".pdf":
            etapa("diagnóstico", progresso=2)
            saida_diag = rodar([PY, os.path.join(S_PDF, "diagnostico.py"), orig], env, log, chave=chave)
            json_str = saida_diag[saida_diag.find("{") : saida_diag.rfind("}") + 1]
            diag = json.loads(json_str)
            if "erro" in diag:
                raise RuntimeError(diag["erro"])
            lang = idioma_ocr(env) or "por"
            etapa("extração/OCR", paginas=diag["paginas"], pagina_atual=0, idioma_ocr=lang, progresso=5)
            ultimo = [0.0]

            def prog(i, n):
                if time.time() - ultimo[0] > 1.2 or i == n:
                    ultimo[0] = time.time()
                    atualizar_trabalho(id_, doc, pagina_atual=i, paginas=n, progresso=5 + int(85 * i / n))

            motor = ["--ocr", trab["ocr"]] if trab.get("ocr") in MOTORES_OCR else []
            # MQ10: segunda leitura local (dois motores, dígito a dígito) das páginas fracas ou com dado crítico; fora do modo rápido
            segunda = ["--segunda-leitura"] if trab.get("modo", "inteligente") != "rapido" else []
            rodar([PY, os.path.join(S_PDF, "extrair.py"), orig, "--saida", dest, "--lang", lang, *segunda, *motor],
                  dict(env, CPJ_AUTO_INDEXAR_PELO_CHAMADOR="1"), log, prog, chave=chave)
        elif ext == ".md":
            etapa("importação do Markdown", progresso=30)
            shutil.copyfile(orig, os.path.join(dest, "transcricao.md"))
            etapa("tabelas (CSV)", progresso=60)
            rodar([PY, os.path.join(S_PDF, "tabelas.py"), os.path.join(dest, "transcricao.md"), "--saida", dest], env, log, chave=chave)
        elif ext == ".csv":
            etapa("importação do CSV", progresso=50)
            os.makedirs(os.path.join(dest, "tabelas"), exist_ok=True)
            shutil.copyfile(orig, os.path.join(dest, "tabelas", arq))
        if ext != ".pdf" and os.path.exists(os.path.join(dest, "transcricao.md")):
            etapa("dados críticos", progresso=94)
            rodar([PY, os.path.join(S_PDF, "entidades.py"), os.path.join(dest, "transcricao.md")], env, log, chave=chave)
        if ext != ".pdf":
            etapa("consolidação JSON", progresso=95)
            rodar([PY, os.path.join(S_PDF, "dados_json.py"), dest], env, log, chave=chave)
        etapa("registro", progresso=96)
        sem_ocr = None
        r = modulo_visual().ler_json(dest, "relatorio_extracao.json")
        if r:
            C.importar_ip(id_, relatorio=r, pasta=doc)
            sem_ocr = limitacao_ocr(r)
            registrar_tratamento(
                id_,
                [
                    f"### {agora()} — {arq} (Central CPJ)",
                    f"- SHA-256: `{r.get('sha256_original')}` · páginas: {r.get('paginas')}",
                    f"- Métodos: {r.get('metodos')} · OCR: {r.get('ferramentas', {}).get('ocr')}",
                    f"- Pendentes de transcrição visual: {len(r.get('pendentes_transcricao_visual', []))} · a conferir: {len(r.get('conferir_visualmente', []))}",
                    f"- Saída: `01-extracao\\{doc}\\`",
                ] + ([f"- ATENÇÃO: {sem_ocr}"] if sem_ocr else []),
            )
            if sem_ocr:
                atualizar_trabalho(id_, doc, limitacao=" ".join(filter(None, [trab.get("limitacao"), sem_ocr])))
        else:
            c = C.carregar(id_)
            c["documentos"] = [d for d in c.get("documentos", []) if d.get("arquivo") != arq] + [{"arquivo": arq, "pasta": doc, "tipo": ext.lstrip(".")}]
            if c["status"] == "recebido":
                c["status"] = "extraido"
                c["datas"]["extraido"] = C.hoje()
            C.salvar(c)
            registrar_tratamento(id_, [f"### {agora()} — {arq} (importado pela Central CPJ, SHA-256 `{sha256(orig)}`)"])
        transcricao = os.path.join(dest, "transcricao.md")
        if os.path.isfile(transcricao):
            etapa("dados da O.S. após OCR / IA local", progresso=97)
            try:                           # O.S. vigente: campos do caso e determinacao-autoridade.md
                D_OS.aplicar_ordem(C, id_, dest, arq)
            except Exception:
                if app_logger:
                    app_logger.exception("Falha na leitura da O.S. vigente %s", id_)
            with open(transcricao, encoding="utf-8") as f:
                D_OS.aplicar(C, id_, f.read(), arq, usar_ia=True)
        etapa("mapa de folhas (proposta)", progresso=97)
        gerar_mapa_proposto(id_, log, chave)        # MQ12; falha não interrompe a extração
        etapa("indexação", progresso=98)
        rodar([PY, os.path.join(S_BASE, "indexar.py"), "--embeddings"], env, log, chave=chave)
        modo = trab.get("modo", "inteligente")
        if ext == ".pdf" and modo != "rapido":
            plano = plano_transcricao_visual(id_, todas=modo == "ia_completa", documentos=[doc])
            cons = trab.get("consentimento")
            if plano and cons:
                etapa("transcrição visual por IA", progresso=99)
                tid = tarefas.nova("ia", f"PDF {modo}: {arq}", trab["usuario"], caso=id_, consentimento=cons, grupo_ia=trab.get("grupo_ia"))
                tarefas.at(tid, status="executando")
                try:
                    resultado = transcricao_visual(tid, id_, plano, cons)
                    if (tarefas.obter(tid) or {}).get("status") != "cancelada":
                        tarefas.at(tid, status="concluida", progresso=100, etapa="concluído", fim=agora(), resultado=resultado)
                    else:
                        atualizar_trabalho(id_, doc, status="cancelado", etapa="transcrição visual cancelada", fim=agora())
                        return
                except Exception as e:
                    tarefas.at(tid, status="erro", erro=str(e), fim=agora())
                    raise
            elif plano:
                sys.path.insert(0, S_PDF)
                import dupla_leitura                   # MQ11: sem executor de visão, as páginas vão ao operador em CAIXA ALTA
                paginas_fracas = sorted({p for d in plano for p in d["paginas"]})
                limitacao = ("Inteligente concluído apenas localmente: transcrição visual pendente, sem API ativa/aceite. "
                             + dupla_leitura.aviso_operador(paginas_fracas, "sem executor de visão autorizado"))
                atualizar_trabalho(id_, doc, limitacao=" ".join(filter(None, [trab.get("limitacao"), sem_ocr, limitacao])))
                registrar_tratamento(id_, [f"- {arq}: {limitacao}"])
        atualizar_trabalho(id_, doc, status="concluido", etapa="concluído", fim=agora(), progresso=100)
    except Cancelado:
        atualizar_trabalho(id_, doc, status="cancelado", etapa="cancelado pelo operador", erro=None, fim=agora())
        with open(log, "a", encoding="utf-8") as lg:
            lg.write(f"\n[{agora()}] CANCELADO pelo operador; checkpoints preservados para reprocessar.\n")
    except Exception as e:
        atualizar_trabalho(id_, doc, status="erro", erro=str(e)[:400], fim=agora())
        with open(log, "a", encoding="utf-8") as lg:
            lg.write(f"\n[{agora()}] ERRO: {e}\n")


_fluxos_cache = {}


def fluxos():
    """Registro durável de fluxos do workspace (migração aplicada uma vez por processo)."""
    if WS not in _fluxos_cache:
        fx = Fluxos(WS)
        fx.migrar()
        _fluxos_cache[WS] = fx
    return _fluxos_cache[WS]


def _processar_coordenado(trab):
    """Extração com reserva durável: uma única execução efetiva por etapa. Sem registro/reserva, não há despacho."""
    etapa_id = trab.get("etapa_id")
    if not etapa_id:                       # item sem correlação (chamada direta antiga): comportamento original
        processar(trab)
        return
    id_, doc = trab["caso"], trab["doc"]
    # Outros modos podem enviar páginas à API; não recebem retomada antecipada por morte local.
    dono = dono_extracao_local() if trab.get("modo") == "rapido" else f"extrator-{os.getpid()}-{threading.get_ident()}"
    try:
        fx = fluxos()
        etapa = fx.reservar(etapa_id, dono, 12 * 3600)
    except Exception as erro:
        atualizar_trabalho(id_, doc, status="erro", erro=f"Coordenação de fluxos indisponível; extração não iniciada: {erro}"[:300], fim=agora())
        return
    if etapa is None:                      # outro executor já detém (ou concluiu) esta tentativa
        return
    processar(trab)
    final = next((t for t in ler_proc(id_).get("trabalhos", []) if t.get("doc") == doc), {})
    estado = {"concluido": "concluida", "cancelado": "cancelada"}.get(final.get("status"), "falhou")
    try:
        fx.atualizar_reservado(etapa_id, dono, etapa["versao"], estado, 100 if estado == "concluida" else None, final.get("erro") or "")
    except Exception as erro:              # o checkpoint em processamento.json segue válido; o registro é realinhado depois
        import logging
        logging.getLogger("cpj.fluxos").warning("registro de extração desatualizado (%s/%s): %s", id_, doc, erro)


def trabalhador():
    while True:
        trab = fila.get()
        try:
            _processar_coordenado(trab)
        finally:
            fila.task_done()


# Motor de OCR forçado no reprocessamento; sem escolha, o extrator usa o padrão (Tesseract).
MOTORES_OCR = {"tesseract", "rapidocr"}


def enfileirar(id_, doc, arquivo, modo="inteligente", usuario="", consentimento=None, grupo_ia=None, limitacao=None, ocr=None):
    if modo not in MODOS_PROCESSAMENTO: raise ValueError("Modo de processamento inválido.")
    if ocr not in MOTORES_OCR | {None, ""}: raise ValueError("Motor de OCR inválido.")
    if modo == "rapido": consentimento = None
    dados = {"modo": modo, "usuario": usuario, "consentimento": consentimento, "grupo_ia": grupo_ia, "limitacao": limitacao, "ocr": ocr or None}
    def _mutar(d):
        trabs = d.setdefault("trabalhos", [])
        d["trabalhos"] = [t for t in trabs if t.get("doc") != doc]
        d["trabalhos"].append({
            "doc": doc, "arquivo": arquivo, "status": "na_fila", "etapa": "na fila", "enfileirado": agora(), "progresso": 0, **dados
        })
        return d
    alterar_proc(id_, _mutar)
    registrar_tratamento(id_, [f"- Processamento {modo}" + (f" (OCR forçado: {ocr})" if ocr else "") + f": {arquivo}; usuário {usuario or 'local'}." + (f" {limitacao}" if limitacao else "")])
    try:
        etapa = fluxos().registrar_extracao(id_, usuario, doc, arquivo, ler_proc_item(id_, doc).get("enfileirado", ""))
    except Exception as erro:              # sem registro durável não há despacho; o motivo fica visível no próprio trabalho
        atualizar_trabalho(id_, doc, status="erro", erro=f"Coordenação de fluxos indisponível; extração não despachada: {erro}"[:300], fim=agora())
        return
    fila.put({"caso": id_, "doc": doc, "arquivo": arquivo, "etapa_id": etapa["id"],
              "enfileirado": ler_proc_item(id_, doc).get("enfileirado"), **dados})


def ler_proc_item(id_, doc):
    return next((t for t in ler_proc(id_).get("trabalhos", []) if t.get("doc") == doc), {})


def retomar_pendentes():
    try:                                   # correlaciona o legado e reconcilia execuções interrompidas (nada é executado aqui)
        fx = fluxos()
        fx.importar_legado()
        fx.reconciliar_inicializacao()
    except Exception as erro:
        import logging
        logging.getLogger("cpj.fluxos").warning("reconciliação de inicialização incompleta: %s", erro)
        return  # sem saber a titularidade, não sobrescrever processamento.json
    for c in C.listar():
        for t in ler_proc(c["id"]).get("trabalhos", []):
            if t.get("status") in ("na_fila", "processando"):
                etapa = fx.ultima_extracao(c["id"], t["arquivo"])
                if etapa is None or etapa["estado"] != "na_fila":
                    continue  # preservar executor vivo/incerto, cancelamento e resultados já registrados
                # Retomada reutiliza o item/etapa persistidos, sem criar nova solicitação ou zerar
                # progresso. Outro servidor pode reservar após a consulta: o worker conferirá a
                # reserva atômica antes de tocar no checkpoint.
                fila.put({"caso": c["id"], "doc": t["doc"], "arquivo": t["arquivo"], "etapa_id": etapa["id"],
                          "enfileirado": t.get("enfileirado"),
                          "modo": t.get("modo", "inteligente"),
                          **{k: t.get(k) for k in ("usuario", "consentimento", "grupo_ia", "limitacao", "ocr")}})


# ================================================================== casos helpers
TEXTO_BUSCA = (
    "id", "ordem_servico", "bo", "inquerito", "processo", "referencia", "natureza", "modalidade", "status",
    "observacoes", "requisitante", "escrivao", "determinacao"
)


def dispensado(t):
    """Falha ou cancelamento retirado da fila pelo operador: `dispensa` é um objeto não vazio (mesmo critério do casos.js)."""
    d = t.get("dispensa")
    return isinstance(d, dict) and bool(d)


def resumo(c):
    proc = ler_proc(c["id"]).get("trabalhos", [])
    pend = [t for t in proc if t.get("status") in ("na_fila", "processando")]
    datas = c.get("datas") or {}
    return {
        k: c.get(k)
        for k in (
            "id", "ordem_servico", "bo", "inquerito", "processo", "natureza", "modalidade", "status",
            "prazo", "requisitante", "escrivao", "prioridade", "criado_por", "responsavel", "visto"
        )
    } | {
        "vitimas": c.get("vitimas") or [],
        "investigados": c.get("investigados") or [],
        "paginas": (c.get("ip") or {}).get("paginas"),
        "recebido": datas.get("recebido"),
        "entregue": datas.get("entregue"),
        "documentos": len(c.get("documentos") or []),
        "prejuizo_declarado": (c.get("financeiro") or {}).get("prejuizo_declarado"),
        "valor_rastreado": (c.get("financeiro") or {}).get("valor_rastreado"),
        "situacao_prazo": C.situacao_prazo(c),
        "processando": bool(pend),
        "progresso_proc": min([t.get("progresso", 0) for t in pend]) if pend else None,
        "etapa_proc": pend[0].get("etapa") if pend else None,
        "erro": any(t.get("status") == "erro" and not dispensado(t) for t in proc),
        "tem_final": bool(C.finais(c["id"])),
        "revisao": c.get("revisao", 1),
    }


def visiveis(u):
    """Delegado e escrivão veem todas as O.S. da unidade na lista (apenas dados de gestão)."""
    return C.listar()


def arvore(base):
    out = []
    for raiz, dirs, arqs in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in ("paginas_visao", "ia-logs", ".checkpoint"))
        for a in sorted(arqs):
            if a.endswith(".tmp") or a.startswith("~$") or a == ".caso.lock":
                continue
            p = os.path.join(raiz, a)
            out.append({"caminho": os.path.relpath(p, base).replace("\\", "/"), "tamanho": os.path.getsize(p)})
    return out


def arquivos_relatorio(id_):
    d = os.path.join(C.caminho(id_), "03-relatorios")
    if not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d), key=lambda f: os.path.getmtime(os.path.join(d, f)), reverse=True):
        if f.startswith("~$"):
            continue
        tipo = (
            "final" if "final" in f.lower() else "minuta" if f.startswith("minuta-") else "revisao" if f.startswith("revisao-")
            else "rastreabilidade" if f.startswith("rastreabilidade-") else "docx" if f.endswith(".docx") else "pdf" if f.endswith(".pdf") else "outro"
        )
        out.append({
            "arquivo": f,
            "tipo": tipo,
            "modificado": datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(d, f))).isoformat(timespec="minutes"),
        })
    return out


EDITAVEIS = {
    "ordem_servico", "bo", "inquerito", "processo", "natureza", "modalidade", "vitimas", "investigados", "observacoes",
    "prazo", "requisitante", "escrivao", "prioridade", "determinacao", "responsavel", "financeiro.prejuizo_declarado",
    "financeiro.prejuizo_documentado", "financeiro.valor_rastreado", "resultado.autoria", "horas_trabalho"
}
EDITAVEIS_GESTAO = {
    "ordem_servico", "prazo", "requisitante", "escrivao", "prioridade", "determinacao", "observacoes", "bo", "inquerito", "processo"
}


def pode_alterar_os(u, c):
    return (
        auth.pode(u["perfil"], "trabalho")
        or c.get("criado_por") == u["login"]
        or u["perfil"] == "delegado"
    )


def salvar_upload(campo, exts):
    a = request.files.get(campo)
    if not a or not a.filename:
        raise ValueError("Envie um arquivo.")
    base, ext = nome_seguro(a.filename)
    if ext not in exts:
        raise ValueError(f"Formato não aceito ({', '.join(exts)}).")
    d = os.path.join(WS, "exportacoes", "_recebidos")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{time.time_ns()}-{base}{ext}")
    a.save(p)
    return p, a.filename


# ================================================================== painel helpers
def assinatura_painel():
    arquivos = [
        os.path.join(WS, "producao", "config.json"),
        os.path.join(S_BASE, "indexar.py"),
        os.path.join(S_BASE, "gerar_painel.py"),
    ]
    plantao_db = os.path.join(WS, "config", "plantao.sqlite")
    if os.path.isfile(plantao_db):
        arquivos.append(plantao_db)
    if os.path.isdir(C.CASOS):
        for nome in sorted(os.listdir(C.CASOS)):
            if nome.startswith("_"):
                continue
            caso = os.path.join(C.CASOS, nome, "caso.json")
            if not os.path.isfile(caso):
                continue
            arquivos.append(caso)
            rels = os.path.join(C.CASOS, nome, "03-relatorios")
            if os.path.isdir(rels):
                arquivos.extend(
                    os.path.join(rels, f)
                    for f in sorted(os.listdir(rels))
                    if not f.startswith("~$")
                    and (
                        "final" in f.lower()
                        or f.lower().startswith("minuta-")
                        or f.lower().startswith("revisao-")
                    )
                    and f.lower().endswith((".md", ".pdf", ".docx"))
                )
    return (
        WS,
        datetime.date.today().isoformat(),
        tuple((p, assinatura_arquivo(p)) for p in arquivos),
    )


def atualizar_painel(chave, app_logger=None):
    if app_logger is None:
        try:
            import servidor
            app_logger = servidor.app.logger
        except Exception:
            pass
    try:
        env = ambiente_ocr()
        subprocess.run(
            [PY, os.path.join(S_BASE, "indexar.py"), "--so-base"],
            env=env,
            capture_output=True,
            check=True,
            timeout=300,
            creationflags=SEM_JANELA,
        )
        prod = os.path.join(WS, "producao")
        os.makedirs(prod, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".painel-", dir=prod) as stage:
            out = os.path.join(stage, "producao")
            os.makedirs(out)
            shutil.copyfile(os.path.join(prod, "base.json"), os.path.join(out, "base.json"))
            cfg = os.path.join(prod, "config.json")
            if os.path.isfile(cfg):
                shutil.copyfile(cfg, os.path.join(out, "config.json"))
            subprocess.run(
                [PY, os.path.join(S_BASE, "gerar_painel.py")],
                env=dict(env, CPJ_WORKSPACE=stage, CPJ_WORKSPACE_DADOS=WS),
                capture_output=True,
                check=True,
                timeout=90,
                creationflags=SEM_JANELA,
            )
            os.replace(os.path.join(out, "painel.html"), os.path.join(prod, "painel.html"))
        with _painel_trava:
            _painel_cache.update(chave=chave, erro=False, retentar_apos=0)
    except Exception:
        if app_logger:
            app_logger.exception("Falha ao atualizar painel de produção")
        with _painel_trava:
            _painel_cache.update(erro=True, retentar_apos=time.monotonic() + 30)
    finally:
        with _painel_trava:
            _painel_cache["gerando"] = False
