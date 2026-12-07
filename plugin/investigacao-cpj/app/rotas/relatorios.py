#!/usr/bin/env python3
"""Rotas de geração e gestão de relatórios: minuta, DOCX, PDF e relatório FINAL."""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from flask import Blueprint, abort, jsonify, request
from rotas.comum import (
    C,
    RF,
    WS,
    auditar,
    auth,
    gerar_docx,
    gerar_pdf,
    pasta_usuario,
    requer,
    tarefas,
)

bp_relatorios = Blueprint("relatorios", __name__)

CAMPOS_MINUTA = [
    "caso", "versao", "ordem_servico", "referencia", "natureza", "investigados", "vitimas", "local",
    "data_fatos", "local_data", "data_rodape", "delegado", "delegado_genero", "escrivao"
]


def _remover_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def ler_minuta(txt):
    meta, corpo = {}, txt
    m = re.match(r"\s*---\s*\n(.*?)\n---\s*\n(.*)", txt, flags=re.S)
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                meta[k.strip()] = v.strip()
        corpo = m.group(2)
    secoes, atual = {"RESUMO DOS FATOS": [], "DILIGÊNCIAS REALIZADAS": [], "CONCLUSÃO": []}, None
    for ln in corpo.splitlines():
        t = re.match(r"^(#{2,3})\s+(.+?)\s*$", ln)
        if t:
            nivel_hashes, titulo_bruto = t.group(1), t.group(2).strip()
            norm = _remover_acentos(titulo_bruto).upper()
            s_match = None
            for s in secoes:
                s_norm = _remover_acentos(s).upper()
                if s_norm in norm or norm in s_norm:
                    s_match = s
                    break
            if s_match:
                atual = s_match
                continue
            elif nivel_hashes == "##":
                atual = None
                continue
        if atual:
            secoes[atual].append(ln)
    return meta, {k: "\n".join(v).strip() for k, v in secoes.items()}


def ultima_minuta(id_):
    d = os.path.join(C.caminho(id_), "03-relatorios")
    ms = (
        sorted(
            (f for f in os.listdir(d) if re.match(r"minuta-v\d+\.md$", f)),
            key=lambda f: int(re.findall(r"\d+", f)[0]),
        )
        if os.path.isdir(d)
        else []
    )
    return ms[-1] if ms else None


@bp_relatorios.get("/api/casos/<id_>/minuta")
@requer("trabalho")
def api_minuta(id_):
    ult = ultima_minuta(id_)
    nome = request.args.get("arquivo") or ult
    if not nome:
        c = C.carregar(id_)
        dp = {}
        pp = os.path.join(WS, "modelos", "dados-padrao.json")
        if os.path.exists(pp):
            dp = json.load(open(pp, encoding="utf-8"))
        hoje = datetime.date.today()
        meses = [
            "janeiro", "fevereiro", "março", "abril", "maio", "junho",
            "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"
        ]
        proc = str(c.get("processo") or "").strip()
        num_proc = re.sub(
            r"^(?:processo\s*judicial|processo)\s*(?:n[º°o.]*\s*)?",
            "",
            proc,
            flags=re.I,
        ).strip()

        # Determinação de 25/11/2026 (regra 15 de AGENTS.md): a Referência traz só o número CNJ do processo.
        # Os seis grupos do número, com ou sem a pontuação e com espaço só entre os grupos; nenhum dígito colado
        # antes ou depois, para não cortar número maior nem fundir dois números soltos.
        cnj = list(dict.fromkeys(re.findall(
            r"(?<!\d)(\d{7})\s*-?\s*(\d{2})\s*\.?\s*(\d{4})\s*\.?\s*(\d)\s*\.?\s*(\d{2})\s*\.?\s*(\d{4})(?!\d)", num_proc)))
        if len(cnj) == 1:
            referencia_montada = "{}-{}.{}.{}.{}.{}".format(*cnj[0])
        else:
            # sem número CNJ, ou com mais de um: fica como consta, para o redator e o gate decidirem
            referencia_montada = num_proc or "[PENDENTE]"

        gen = str(c.get("delegado_genero") or "").strip().upper()[:1]
        del_nome = dp.get("delegado_padrao") or c.get("requisitante") or c.get("delegado") or ""
        if gen not in ("M", "F"):
            if re.search(r"\b(?:dra\.?|doutora)\b", del_nome, re.I):
                gen = "F"
            elif re.search(r"\b(?:dr\.?|doutor)\b", del_nome, re.I):
                gen = "M"
            else:
                gen = ""

        meta = {
            "caso": id_,
            "versao": "01",
            "ordem_servico": c.get("ordem_servico") or "",
            "referencia": referencia_montada,
            "natureza": c.get("natureza") or "",
            "investigados": ", ".join(c.get("investigados") or []),
            "vitimas": ", ".join(c.get("vitimas") or []),
            "local": "",
            "data_fatos": "",
            "delegado": del_nome,
            "delegado_genero": gen,
            "escrivao": c.get("escrivao") or "",
            "local_data": f"{dp.get('cidade_uf', 'Presidente Prudente, SP')}, {hoje.day} de {meses[hoje.month - 1]} de {hoje.year}",
            "data_rodape": hoje.strftime("%d/%m/%Y"),
        }
        return jsonify({
            "arquivo": None,
            "versao_num": 0,
            "meta": meta,
            "secoes": {"RESUMO DOS FATOS": "", "DILIGÊNCIAS REALIZADAS": "", "CONCLUSÃO": ""},
            "ultima": None,
        })
    p = os.path.join(C.caminho(id_), "03-relatorios", os.path.basename(nome))
    if not os.path.exists(p):
        abort(404)
    c = C.carregar(id_)
    meta, sec = ler_minuta(open(p, encoding="utf-8").read())
    meta.setdefault("delegado_genero", c.get("delegado_genero") or "")
    meta.setdefault("escrivao", c.get("escrivao") or "")
    m_v = re.findall(r"\d+", os.path.basename(nome))
    versao_num = int(m_v[0]) if m_v else 1
    return jsonify({
        "arquivo": os.path.basename(nome),
        "versao_num": versao_num,
        "meta": meta,
        "secoes": sec,
        "ultima": ult,
    })


@bp_relatorios.post("/api/casos/<id_>/minuta")
@requer("trabalho")
def api_minuta_salvar(id_):
    d = request.get_json(force=True) or {}
    ultima_vista = d.get("ultima_vista")
    versao_base = d.get("versao_base")
    forcar = d.get("forcar", False)
    if versao_base is not None:
        if isinstance(versao_base, bool) or not re.fullmatch(r"\d+", str(versao_base)):
            return jsonify({"erro": "versao_base deve ser um inteiro não negativo."}), 400
        versao_base = int(versao_base)

    meta_in = {k: str((d.get("meta") or {}).get(k) or "").replace("\n", " ").strip() for k in CAMPOS_MINUTA}
    sec = d.get("secoes") or {}

    def _formatar(v, nome_arq):
        meta = dict(meta_in)
        meta.update(caso=id_, versao=f"{v:02d}", gerado_em=C.hoje(), editado_por=request.usuario["login"])
        return (
            "---\n"
            + "\n".join(f"{k}: {val}" for k, val in meta.items())
            + "\n---\n\n"
            + "\n\n".join(
                f"## {s}\n\n{(sec.get(s) or '').strip()}"
                for s in ("RESUMO DOS FATOS", "DILIGÊNCIAS REALIZADAS", "CONCLUSÃO")
            )
            + "\n"
        )

    try:
        # A leitura da base e a publicação da nova versão formam uma única operação.
        with C.trava(id_):
            ult = ultima_minuta(id_)
            v_atual = int(re.search(r"minuta-v(\d+)", ult).group(1)) if ult else 0
            if not forcar:
                if versao_base is not None and v_atual > versao_base:
                    return jsonify({
                        "conflito": True, "erro": "conflito_concorrencia", "ultima": ult,
                        "versao_atual": v_atual, "versao_base": versao_base,
                        "mensagem": f"Conflito de concorrência: a minuta já está na versão {v_atual} (base era {versao_base}).",
                    }), 409
                if ultima_vista and ult != ultima_vista:
                    return jsonify({
                        "conflito": True, "erro": "minuta_atualizada", "ultima": ult,
                        "mensagem": f"A minuta foi atualizada para {ult} por outro usuário ou processo.",
                    }), 409
            res = C.reservar_proxima_minuta(id_, _formatar, versao_base=None if forcar else versao_base)
            nome, v = res["arquivo"], res["versao"]
    except C.ConcorrenciaErro as e:
        return jsonify({"conflito": True, "erro": "conflito_concorrencia", "mensagem": str(e)}), 409

    try:
        c = C.carregar(id_)
        if c["status"] in ("recebido", "extraido", "em_analise", "analisado"):
            C.status(id_, "minuta")
    except Exception:
        pass
    out = {"arquivo": nome, "versao": v}
    if d.get("gerar_docx", True):
        try:
            out |= gerar_docx(WS, id_, nome)
        except RuntimeError as e:
            out["erro_docx"] = str(e)
    auditar("minuta_salva", f"{id_}/{nome}")
    threading.Thread(target=tarefas.indexar, daemon=True).start()
    return jsonify(out)


@bp_relatorios.post("/api/casos/<id_>/docx")
@requer("trabalho")
def api_docx(id_):
    nome = (request.get_json(silent=True) or {}).get("minuta") or ultima_minuta(id_)
    if not nome:
        return jsonify({"erro": "Não há minuta."}), 400
    try:
        out = gerar_docx(WS, id_, os.path.basename(nome))
    except RuntimeError as e:
        return jsonify({"erro": str(e)}), 400
    auditar("docx_gerado", f"{id_}/{out['docx']}")
    threading.Thread(target=tarefas.indexar, daemon=True).start()
    return jsonify(out)


@bp_relatorios.post("/api/casos/<id_>/pdf")
@requer("trabalho")
def api_pdf(id_):
    nome = os.path.basename((request.get_json(silent=True) or {}).get("docx") or "")
    if not nome.endswith(".docx"):
        return jsonify({"erro": "Informe o DOCX."}), 400
    try:
        out = gerar_pdf(WS, id_, nome)
    except RuntimeError as e:
        return jsonify({"erro": str(e)}), 400
    auditar("pdf_gerado", f"{id_}/{out['pdf']}")
    threading.Thread(target=tarefas.indexar, daemon=True).start()
    return jsonify(out)


@bp_relatorios.post("/api/casos/<id_>/prontidao")
@requer("trabalho")
def api_prontidao_avaliar(id_):
    """MQ14: reavalia a prontidão (gate em modo entrega, conferência inversa, O.S., revisão e DOCX) e grava 02-analise/prontidao.md."""
    from tarefas import avaliar_prontidao
    try:
        r = avaliar_prontidao(WS, id_)
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        return jsonify({"erro": str(e)[:300]}), 400
    auditar("prontidao_avaliada", f"{id_}/{r['status']}")
    return jsonify(r)


@bp_relatorios.get("/api/casos/<id_>/prontidao")
@requer("casos")
def api_prontidao(id_):
    """Última prontidão gravada (sem reavaliar); 404 se ainda não avaliada."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}", id_ or ""):
        return jsonify({"erro": "Caso inválido."}), 400
    p = os.path.join(C.caminho(id_), "02-analise", "prontidao.json")
    try:
        with open(p, encoding="utf-8") as f:
            return jsonify(json.load(f))
    except FileNotFoundError:
        return jsonify({"status": None, "erro": "Prontidão ainda não avaliada."}), 404
    except (OSError, ValueError):
        return jsonify({"erro": "Prontidão ilegível; reavalie."}), 400


def conferir_minuta_gate(id_, minuta_nome):
    """Executa conferir_minuta.py em modo entrega para o caso e minuta indicados."""
    with C.trava(id_):
        try:
            return _conferir_minuta_gate(id_, minuta_nome)
        except (OSError, subprocess.TimeoutExpired):
            return _erro_conferencia("Não foi possível executar a conferência da minuta. Tente novamente.")


def _erro_conferencia(detalhe):
    return {
        "aprovado": False,
        "resumo": {"BLOQUEIA": 1, "REVISAR": 0},
        "achados": [{"nivel": "BLOQUEIA", "codigo": "ERRO_EXECUCAO", "linha": 1,
                     "dado": "", "detalhe": detalhe}],
        "conferidos": [],
    }


def _conferir_minuta_gate(id_, minuta_nome):
    caminho_caso = C.caminho(id_)
    d_rel = os.path.join(caminho_caso, "03-relatorios")
    caminho_minuta = os.path.join(d_rel, minuta_nome)
    d_ext = os.path.join(caminho_caso, "01-extracao")
    d_ana = os.path.join(caminho_caso, "02-analise")
    caminho_fluxo = os.path.join(d_ana, "fluxo-financeiro.csv")

    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    plugin_dir = os.path.dirname(app_dir)
    s_rel = os.path.join(plugin_dir, "skills", "relatorio-ip-fraude", "scripts")
    script_conf = os.path.join(s_rel, "conferir_minuta.py")

    cmd = [
        sys.executable,
        script_conf,
        id_,
        "--minuta", caminho_minuta,
        "--extracao", d_ext,
        "--modo", "entrega",
    ]
    if os.path.isfile(caminho_fluxo):
        cmd.extend(["--fluxo", caminho_fluxo])

    env = dict(os.environ, CPJ_WORKSPACE=getattr(C, "WS", WS), PYTHONIOENCODING="utf-8")
    sem_janela = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    m_v = re.search(r"minuta-v(\d+)", minuta_nome)
    versao = m_v.group(1) if m_v else None
    nome_json = f"conferencia-v{versao}.json" if versao else f"conferencia-{os.path.splitext(minuta_nome)[0]}.json"
    caminho_json = os.path.join(d_rel, nome_json)
    # Um arquivo de uma execução anterior nunca pode aprovar uma execução que falhou.
    inicio = time.time() - 2  # tolerância à granularidade do sistema de arquivos
    if os.path.exists(caminho_json):
        os.remove(caminho_json)
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=sem_janela, env=env, timeout=180,
    )

    def bloqueio(codigo, detalhe):
        return {
            "aprovado": False,
            "resumo": {"BLOQUEIA": 1, "REVISAR": 0},
            "achados": [{"nivel": "BLOQUEIA", "codigo": codigo, "linha": 1, "dado": "", "detalhe": detalhe}],
            "conferidos": [],
        }

    # Falha fechado: só vale resultado gerado NESTA execução, em modo entrega, da minuta como está agora.
    if proc.returncode not in (0, 1):
        return bloqueio("ERRO_EXECUCAO", (proc.stderr or proc.stdout).strip() or "Erro na execução da conferência da minuta.")
    if not os.path.isfile(caminho_json) or os.path.getmtime(caminho_json) < inicio:
        return bloqueio("CONFERENCIA_DESATUALIZADA", "A conferência não gerou resultado novo para esta minuta; rode de novo.")
    try:
        with open(caminho_json, "r", encoding="utf-8") as f:
            conf = json.load(f)
    except (OSError, ValueError):
        return bloqueio("ERRO_EXECUCAO", "O resultado da conferência está ilegível; rode de novo.")
    if not isinstance(conf, dict):
        return bloqueio("ERRO_EXECUCAO", "O resultado da conferência está ilegível; rode de novo.")
    try:
        with open(caminho_minuta, "rb") as f:
            sha_atual = hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return bloqueio("ERRO_EXECUCAO", "Não foi possível reler a minuta conferida.")
    if (conf.get("schema") != "cpj-conferencia/1" or conf.get("modo") != "entrega"
            or conf.get("minuta") != minuta_nome or conf.get("sha256_minuta") != sha_atual):
        return bloqueio("CONFERENCIA_DESATUALIZADA", "A conferência não corresponde à versão atual da minuta em modo entrega; rode de novo.")
    achados = conf.get("achados") if isinstance(conf.get("achados"), list) else []
    bloqueios = sum(1 for a in achados if isinstance(a, dict) and a.get("nivel") == "BLOQUEIA")
    conf["sha256_minuta"] = sha_atual
    conf["aprovado"] = proc.returncode == 0 and bloqueios == 0 and conf.get("aprovado") is True
    return conf


@bp_relatorios.post("/api/casos/<id_>/final")
@requer("trabalho")
def api_final(id_):
    with C.trava(id_):
        return _api_final(id_)


def _api_final(id_):
    """Define um DOCX como relatório FINAL (gera também o .md para calibração/RAG) e dá baixa."""
    dados = request.get_json(silent=True) or {}
    nome = os.path.basename(dados.get("docx") or "")
    d = os.path.join(C.caminho(id_), "03-relatorios")
    p = os.path.join(d, nome)
    if not nome.endswith(".docx") or not os.path.exists(p):
        return jsonify({"erro": "DOCX não encontrado."}), 400

    forcar = dados.get("forcar", False)
    if type(forcar) is not bool:
        return jsonify({"erro": "forcar deve ser verdadeiro ou falso."}), 400
    justificativa = str(dados.get("justificativa") or "").strip()
    if forcar and len(justificativa) < 15:
        return jsonify({"erro": "Justificativa obrigatória (mínimo 15 caracteres) para forçar entrega com ressalva."}), 400

    minuta_req = os.path.basename(dados.get("minuta") or "")
    minuta_nome = None
    sha_minuta = ""
    m_docx = re.search(r"-v(\d+)\.docx$", nome, re.IGNORECASE)
    if minuta_req:
        m_minuta = re.fullmatch(r"minuta-v(\d+)\.md", minuta_req)
        if not m_minuta or not os.path.isfile(os.path.join(d, minuta_req)):
            return jsonify({"erro": "Minuta informada não encontrada ou inválida."}), 400
        if m_docx and int(m_docx.group(1)) != int(m_minuta.group(1)):
            return jsonify({"erro": "A minuta informada não corresponde à versão do DOCX."}), 400
        minuta_nome = minuta_req
    else:
        if m_docx:
            v_num = int(m_docx.group(1))
            for f in (os.listdir(d) if os.path.isdir(d) else []):
                if re.match(rf"minuta-v0*{v_num}\.md$", f):
                    minuta_nome = f
                    break
        else:
            minuta_nome = ultima_minuta(id_)

    try:
        from tarefas import _confinado
        _confinado(WS, p)
        with open(p, "rb") as f:
            snapshot_docx = f.read()
        sha_docx = hashlib.sha256(snapshot_docx).hexdigest()
        caminho_minuta = os.path.join(d, minuta_nome) if minuta_nome else None
        sha_minuta_inicial = ""
        if caminho_minuta:
            _confinado(WS, caminho_minuta)
            with open(caminho_minuta, "rb") as f:
                sha_minuta_inicial = hashlib.sha256(f.read()).hexdigest()
        vinculos = C.carregar(id_).get("vinculos_docx", [])
        from vinculos_docx import verificar
        vinculado = isinstance(vinculos, list) and any(isinstance(v, dict) and v.get("minuta") == minuta_nome
            and v.get("docx") == nome and v.get("sha256_minuta") == sha_minuta_inicial
            and v.get("sha256_docx") == sha_docx and verificar(WS, v, id_) for v in vinculos)
    except (OSError, ValueError):
        return jsonify({"erro": "Não foi possível identificar os arquivos do relatório."}), 400

    def bloquear_artefato(codigo, detalhe):
        achado = {"nivel": "BLOQUEIA", "codigo": codigo, "linha": 1, "dado": "", "detalhe": detalhe}
        return jsonify(ok=False, bloqueado=True, bloqueios=1, achados=[achado], conferencia=[achado],
                       mensagem=detalhe, artefato={"docx": nome, "sha256_docx": sha_docx,
                                                  "exige_aceite_docx": codigo == "DOCX_SEM_VINCULO"}), 409

    # Um aceite genérico da minuta não comprova a revisão dos bytes editados no Word.
    aceite_docx = forcar and dados.get("confirmar_docx_sha256") == sha_docx
    if not vinculado and not aceite_docx:
        return bloquear_artefato("DOCX_SEM_VINCULO", "O DOCX não corresponde à minuta gerada ou não possui vínculo verificável. Gere o DOCX novamente ou confira este arquivo e confirme sua entrega com ressalva específica.")

    if not minuta_nome:
        if not forcar:
            achado_ausente = {
                "nivel": "BLOQUEIA",
                "codigo": "MINUTA_AUSENTE",
                "linha": 1,
                "dado": "",
                "detalhe": "Nenhuma minuta encontrada para conferência do relatório.",
            }
            return jsonify({
                "ok": False,
                "bloqueado": True,
                "bloqueios": 1,
                "conferencia": [achado_ausente],
                "achados": [achado_ausente],
                "mensagem": "Nenhuma minuta encontrada para conferência do relatório.",
            }), 409
    else:
        conf = conferir_minuta_gate(id_, minuta_nome)
        sha_minuta = str(conf.get("sha256_minuta") or "")
        achados = conf.get("achados", [])
        bloqueios = sum(1 for a in achados if a.get("nivel") == "BLOQUEIA")
        if (bloqueios > 0 or not conf.get("aprovado", True)) and not forcar:
            return jsonify({
                "ok": False,
                "bloqueado": True,
                "bloqueios": bloqueios or 1,
                "conferencia": achados,
                "achados": achados,
                "mensagem": f"Conferência reprovada: {bloqueios or 1} item(ns) bloqueante(s).",
            }), 409

    final = os.path.join(d, f"RELATORIO-{id_}-FINAL.docx")
    temporario = None
    try:
        # A trava protege escritores CPJ; os hashes detectam edições externas do Word.
        with open(p, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != sha_docx:
                raise ValueError("DOCX alterado.")
        if caminho_minuta:
            with open(caminho_minuta, "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != sha_minuta_inicial or sha_minuta != sha_minuta_inicial:
                    raise ValueError("Minuta alterada.")
        _confinado(WS, final)
        with tempfile.NamedTemporaryFile(mode="wb", dir=d, prefix=".final-", suffix=".tmp", delete=False) as f:
            temporario = f.name
            f.write(snapshot_docx)
            f.flush()
            os.fsync(f.fileno())
        # Publica os bytes já identificados, sem reler o DOCX mutável para copiar.
        os.replace(temporario, final)
        temporario = None
    except (OSError, ValueError):
        return bloquear_artefato("VERSAO_ALTERADA", "Minuta ou DOCX mudou durante a conferência; confira novamente.")
    finally:
        if temporario is not None:
            try: os.unlink(temporario)
            except OSError: pass
    try:
        texto = RF.extrair_texto(final)
        c = C.carregar(id_)
        with open(os.path.join(d, f"RELATORIO-{id_}-FINAL.md"), "w", encoding="utf-8") as f:
            f.write(
                f"---\ncaso: {id_}\ntipo: relatorio-final\nmodalidade: {c.get('modalidade') or ''}\norigem_docx: {nome}\n---\n\n{texto}"
            )
    except Exception:
        pass
    c = C.status(id_, "entregue", origem="central", arquivo=os.path.basename(final))
    def _identificar_baixa(caso_dict):
        caso_dict["baixa"].update(sha256_docx=sha_docx, sha256_minuta=sha_minuta_inicial,
                                  docx_vinculado=vinculado)
        if forcar and justificativa:
            caso_dict["baixa"]["ressalva"] = justificativa
            if not vinculado:
                caso_dict["baixa"]["aceite_docx_sha256"] = sha_docx
    c = C.atualizar(id_, _identificar_baixa)
    if forcar and justificativa:
        auditar("relatorio_final_ressalva", f"{id_}/{nome}: {justificativa}" + (f" [minuta sha256 {sha_minuta[:16]}]" if sha_minuta else ""))
    else:
        auditar("relatorio_final", f"{id_}/{nome}" + (f" [minuta sha256 {sha_minuta[:16]}]" if sha_minuta else ""))

    versoes = len([f for f in os.listdir(d) if re.match(r"minuta-v\d+\.md$", f)])
    C.registrar_relatorio(id_, os.path.basename(final), data=c["datas"]["entregue"], versoes=versoes or None)
    criador = c.get("criado_por")
    if criador and auth.obter(criador):
        shutil.copyfile(final, os.path.join(pasta_usuario(criador), "relatorios", f"RELATORIO-{id_}-FINAL.docx"))
    try:
        app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        s_rel = os.path.join(os.path.dirname(app_dir), "skills", "relatorio-ip-fraude", "scripts")
        if s_rel not in sys.path:
            sys.path.insert(0, s_rel)
        from medir_entrega import limpar_minutas_anteriores
        limpar_minutas_anteriores(WS, id_)
    except Exception:
        pass
    threading.Thread(target=tarefas.indexar, daemon=True).start()
    resp = {"ok": True, "final": os.path.basename(final)}
    if forcar and justificativa:
        resp["ressalva"] = justificativa
    return jsonify(resp)
