#!/usr/bin/env python3
"""Registro de casos do workspace CPJ (fonte da verdade para estatística, calibração e RAG).
Pasta do caso = número da Ordem de Serviço (ex.: O.S. "123/2026" -> casos\\OS-123-2026).

Uso (CLI):
  caso.py novo --os 123/2026 [--bo TXT] [--ip TXT] [--processo TXT] [--natureza TXT] [--recebido AAAA-MM-DD] [--id ID]
  caso.py status <ID> <status> [--data AAAA-MM-DD]
  caso.py set <ID> chave=valor [chave.sub=valor ...]      (números viram número; a,b,c em listas)
  caso.py ip <ID> <relatorio_extracao.json>                 (registra documento extraído: páginas, hash, métodos)
  caso.py relatorio <ID> --arquivo NOME [--data AAAA-MM-DD] [--versoes N] [--paginas N]
  caso.py ver <ID>
  caso.py listar [--status S]

Status: recebido > extraido > em_analise > analisado > minuta > entregue  (ou devolvido / arquivado)
Baixa na produção (status entregue), com origem registrada em caso.json["baixa"]:
  - automatica-pasta: arquivo com "FINAL" no nome em 03-relatorios\\ (docx/pdf/md), detectado pelo indexar.py
  - central: botão "Dar baixa" na Central CPJ · agente: /entregar · manual: caso.py status <ID> entregue
"""
import argparse, contextlib, datetime, json, os, re, shutil, sys, threading, time, uuid

def ws_padrao():
    """Workspace CPJ: CPJ_WORKSPACE > 1ª pasta acima deste script com casos/ e modelos/ > cwd com casos/ > erro."""
    if os.environ.get("CPJ_WORKSPACE"):
        return os.environ["CPJ_WORKSPACE"]
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isdir(os.path.join(d, "casos")) and os.path.isdir(os.path.join(d, "modelos")):
            return d
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    if os.path.isdir(os.path.join(os.getcwd(), "casos")):
        return os.getcwd()
    raise SystemExit("Workspace CPJ não encontrado: defina CPJ_WORKSPACE ou execute a partir da pasta do workspace "
                     "(a que contém as pastas casos e modelos).")


WS = ws_padrao()
CASOS = os.path.join(WS, "casos")
MODELO = os.path.join(CASOS, "_MODELO-CASO")
STATUS = ["recebido", "extraido", "em_analise", "analisado", "minuta", "entregue", "devolvido", "arquivado"]
LISTAS = {"vitimas", "investigados"}


class ConcorrenciaErro(Exception):
    """Exceção levantada quando há conflito de gravação ou versão concorrente."""
    pass


class ConflitoRevisao(ConcorrenciaErro):
    """Conflito de versão ou revisão em caso.json."""
    pass


class CasoOcupado(ConcorrenciaErro):
    """Exceção levantada quando não foi possível adquirir o lock do caso a tempo."""
    pass


BloqueioTimeoutErro = CasoOcupado


_locks = {}
_locks_guard = threading.Lock()
_local = threading.local()


def _get_casos_ativos():
    if not hasattr(_local, "casos"):
        _local.casos = {}
    return _local.casos


class ReentrantFileLock:
    def __init__(self, id_, timeout=10.0):
        caminho(id_)  # valida o ID
        self.id_ = id_ = id_da_pasta(id_)
        self.pasta = None  # resolvida em __enter__: a pasta pode ter sido renomeada enquanto se esperava
        self.timeout = timeout
        self.lock_file = None
        with _locks_guard:
            if id_ not in _locks:
                _locks[id_] = threading.RLock()
            self.rlock = _locks[id_]

    def __enter__(self):
        t0 = time.monotonic()
        if not self.rlock.acquire(timeout=self.timeout):
            raise CasoOcupado(f"Timeout ao aguardar trava de thread para caso {self.id_}")
        casos = _get_casos_ativos()
        depth = casos.get(self.id_, 0)
        casos[self.id_] = depth + 1
        if depth > 0:
            return self
        tempo_restante = max(0.01, self.timeout - (time.monotonic() - t0))
        fim = time.monotonic() + tempo_restante
        try:
            self.pasta = caminho(self.id_)
            os.makedirs(self.pasta, exist_ok=True)
            lock_path = os.path.join(self.pasta, ".caso.lock")
            self.lock_file = open(lock_path, "a+b")
            bloqueado = False
            while time.monotonic() < fim:
                try:
                    if os.name == "nt":
                        import msvcrt
                        self.lock_file.seek(0)
                        msvcrt.locking(self.lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    bloqueado = True
                    break
                except (BlockingIOError, OSError, PermissionError):
                    time.sleep(0.02)
            if not bloqueado:
                raise CasoOcupado(f"Timeout ao aguardar trava de processo para caso {self.id_}")
            return self
        except BaseException:
            if self.lock_file is not None:
                with contextlib.suppress(OSError):
                    self.lock_file.close()
            self.lock_file = None
            casos.pop(self.id_, None)
            self.rlock.release()
            raise

    def __exit__(self, exc_type, exc_val, exc_tb):
        casos = _get_casos_ativos()
        depth = casos.get(self.id_, 1) - 1
        if depth <= 0:
            casos.pop(self.id_, None)
            if self.lock_file:
                try:
                    if os.name == "nt":
                        import msvcrt
                        self.lock_file.seek(0)
                        msvcrt.locking(self.lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_UN)
                except Exception:
                    pass
                finally:
                    self.lock_file.close()
                    self.lock_file = None
            # Renomeia a pasta (PE01) só com a trava do arquivo fechada e antes de liberar as threads.
            with _locks_guard:
                pendente = self.id_ in _pastas_pendentes
            if pendente:
                try:
                    res = _alinhar_pasta(self.id_)[0]
                except Exception:
                    res = "pendente"
                if res != "pendente":
                    with _locks_guard:
                        _pastas_pendentes.discard(self.id_)
        else:
            casos[self.id_] = depth
        self.rlock.release()


def trava(id_, timeout=10.0):
    """Context manager para trava exclusiva de leitura/alteração/escrita por caso (thread e processo)."""
    return ReentrantFileLock(id_, timeout=timeout)


trava_caso = trava


@contextlib.contextmanager
def transacao(id_, esperada=None, timeout=10.0):
    """Context manager para ler, alterar e gravar o caso sob trava com controle de revisão."""
    with trava(id_, timeout=timeout):
        c = carregar(id_)
        rev_disco = c.get("revisao", 1)
        if esperada is not None and rev_disco != esperada:
            raise ConflitoRevisao(
                f"Conflito de versão no caso {id_}: revisão no disco é {rev_disco}, esperava {esperada}."
            )
        yield c
        salvar(c, revisao_esperada=rev_disco)


@contextlib.contextmanager
def reservar_arquivo_versao(pasta, prefixo="minuta-v", ext=".md"):
    """Reserva de forma atômica o próximo arquivo de versão não existente na pasta."""
    os.makedirs(pasta, exist_ok=True)
    i = 1
    nome = None
    caminho_arq = None
    while True:
        nome = f"{prefixo}{i:02d}{ext}"
        caminho_arq = os.path.join(pasta, nome)
        try:
            flags = os.O_CREAT | os.O_EXCL | os.O_RDWR
            if hasattr(os, "O_BINARY"):
                flags |= os.O_BINARY
            fd = os.open(caminho_arq, flags)
            os.close(fd)
            break
        except FileExistsError:
            i += 1
    sucesso = False
    try:
        yield nome, caminho_arq
        sucesso = True
    finally:
        if not sucesso and caminho_arq and os.path.exists(caminho_arq):
            try:
                os.remove(caminho_arq)
            except Exception:
                pass


def hoje(): return datetime.date.today().isoformat()


def id_de_os(os_num):
    """'123/2026' -> 'OS-123-2026'. Sem O.S. -> 'SEMOS-AAAAMMDD-HHMMSS'."""
    s = re.sub(r"[^\w]+", "-", (os_num or "").strip(), flags=re.A).strip("-")
    return f"OS-{s}" if s else "SEMOS-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


SUFIXO_ENTREGUE = "-entregue"  # determinação do operador, 24/11/2026 (PE01)


def id_da_pasta(nome):
    """Nome da pasta do caso -> ID ('OS-1-2026-entregue' -> 'OS-1-2026')."""
    nome = nome or ""
    return nome[:-len(SUFIXO_ENTREGUE)] if nome.endswith(SUFIXO_ENTREGUE) else nome


def caminho(id_):
    """Pasta real do caso: casos\\<ID> ou, com baixa, casos\\<ID>-entregue. Sem pasta, casos\\<ID> (caso novo)."""
    if id_ in (".", "..") or not re.fullmatch(r"[\w.\-]+", id_ or "", flags=re.A):
        raise ValueError("ID inválido: use letras, números, ponto, hífen ou sublinhado.")
    id_ = id_da_pasta(id_)
    base = os.path.join(CASOS, id_)
    entregue = base + SUFIXO_ENTREGUE
    if not os.path.isdir(base) and os.path.isdir(entregue):
        return entregue
    return base


_pastas_pendentes = set()


def _pasta_desejada(id_, status_):
    base = os.path.join(CASOS, id_da_pasta(id_))
    return base + SUFIXO_ENTREGUE if status_ == "entregue" else base


def _marcar_pasta(id_, status_):
    """Marca o caso para renomear a pasta quando a trava mais externa for liberada."""
    if os.path.normcase(caminho(id_)) != os.path.normcase(_pasta_desejada(id_, status_)):
        with _locks_guard:
            _pastas_pendentes.add(id_da_pasta(id_))


def _alinhar_pasta(id_, simular=False):
    """Renomeia a pasta conforme o status em caso.json. Nunca levanta exceção.
    Resultado: 'ok' | 'simulada' | 'renomeada' | 'pendente' | 'conflito' | 'sem-caso'."""
    id_ = id_da_pasta(id_)
    atual = caminho(id_)
    try:
        with open(os.path.join(atual, "caso.json"), encoding="utf-8") as f:
            st = json.load(f).get("status")
    except (OSError, ValueError):
        return "sem-caso", atual, atual
    destino = _pasta_desejada(id_, st)
    if os.path.normcase(atual) == os.path.normcase(destino):
        return "ok", atual, destino
    if os.path.exists(destino):
        return "conflito", atual, destino
    if simular:
        return "simulada", atual, destino
    for tentativa in range(3):
        try:
            os.rename(atual, destino)
            return "renomeada", atual, destino
        except OSError:
            if tentativa < 2:
                time.sleep(0.05 * (tentativa + 1))
    return "pendente", atual, destino


def sincronizar_pastas(simular=False):
    """Alinha o nome de todas as pastas ao status (baixa = sufixo -entregue).
    Devolve só os casos divergentes: [{'id', 'de', 'para', 'resultado'}]."""
    out = []
    if not os.path.isdir(CASOS): return out
    vistos = set()
    for d in sorted(os.listdir(CASOS)):
        if d.startswith("_") or not os.path.exists(os.path.join(CASOS, d, "caso.json")): continue
        id_ = id_da_pasta(d)
        if id_ in vistos: continue
        vistos.add(id_)
        base, ent = os.path.join(CASOS, id_), os.path.join(CASOS, id_) + SUFIXO_ENTREGUE
        if os.path.isdir(base) and os.path.isdir(ent):
            out.append({"id": id_, "de": base, "para": ent, "resultado": "conflito"})
            continue
        res, de, para = _alinhar_pasta(id_, simular=True)
        if res == "ok" or res == "sem-caso": continue
        if not simular and res == "simulada":
            try:
                with trava(id_, timeout=2.0):
                    pass
            except ConcorrenciaErro:
                out.append({"id": id_, "de": de, "para": para, "resultado": "pendente"})
                continue
            res = _alinhar_pasta(id_)[0]  # a saída da trava pode já ter renomeado a pendente
            if res == "ok": res = "renomeada"
        out.append({"id": id_, "de": de, "para": para, "resultado": res})
        if res in ("renomeada", "ok"):
            with _locks_guard:
                _pastas_pendentes.discard(id_)
    return out


def existe(id_): return os.path.exists(os.path.join(caminho(id_), "caso.json"))


def carregar(id_):
    p = os.path.join(caminho(id_), "caso.json")
    if not os.path.exists(p): raise FileNotFoundError(f"Caso {id_} não existe.")
    with open(p, encoding="utf-8") as f:
        c = json.load(f)
    for k, v in (("bo", ""), ("inquerito", ""), ("processo", ""), ("documentos", []), ("prazo", None),
                 ("requisitante", ""), ("escrivao", ""), ("prioridade", "normal"), ("determinacao", ""), ("criado_por", ""),
                 ("responsavel", ""), ("visto", True), ("ip", {}), ("datas", {}), ("financeiro", {}),
                 ("resultado", {}), ("relatorios", []), ("vitimas", []), ("investigados", [])):
        c.setdefault(k, v)
    return c


def situacao_prazo(c, hoje_=None):
    """'vencido' | 'hoje' | 'proximo' (<=3 dias) | 'ok' | None (sem prazo ou já entregue)."""
    if not c.get("prazo") or c.get("status") in ("entregue", "arquivado"): return None
    try: d = (datetime.date.fromisoformat(c["prazo"]) - (hoje_ or datetime.date.today())).days
    except ValueError: return None
    return "vencido" if d < 0 else "hoje" if d == 0 else "proximo" if d <= 3 else "ok"


def salvar(c, revisao_esperada=None):
    with trava(c["id"]):
        p = os.path.join(caminho(c["id"]), "caso.json")
        rev_disco = 1
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                atual = json.load(f)
            rev_disco = atual.get("revisao", 1)
            if revisao_esperada is not None and rev_disco != revisao_esperada:
                raise ConflitoRevisao(
                    f"Conflito de versão no caso {c['id']}: revisão no disco é {rev_disco}, esperava {revisao_esperada}."
                )
            if revisao_esperada is None and "revisao" in c and c["revisao"] != rev_disco:
                raise ConflitoRevisao(
                    f"Conflito de versão no caso {c['id']}: revisão no disco é {rev_disco}, fornecida tinha revisão {c['revisao']}."
                )
        dados = dict(c, revisao=rev_disco + 1,
                     atualizado_em=datetime.datetime.now().isoformat(timespec="seconds"))
        tmp = os.path.join(caminho(c["id"]), f".caso.{os.getpid()}_{uuid.uuid4().hex}.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False, indent=2)
            for tentativa in range(3):
                try:
                    os.replace(tmp, p)
                    break
                except OSError as erro:
                    if (not isinstance(erro, PermissionError)
                            and getattr(erro, "winerror", None) not in (5, 32, 33)) or tentativa == 2:
                        raise
                    # Leitores Windows podem impedir temporariamente a troca do destino.
                    time.sleep(0.02 * (tentativa + 1))
        finally:
            with contextlib.suppress(OSError):
                os.remove(tmp)
        c.update(revisao=dados["revisao"], atualizado_em=dados["atualizado_em"])
        _marcar_pasta(c["id"], dados.get("status"))
        return c


def atualizar(id_, mutador_fn, revisao_esperada=None, timeout=10.0):
    with trava(id_, timeout=timeout):
        c = carregar(id_)
        if revisao_esperada is not None:
            rev_atual = c.get("revisao", 1)
            if rev_atual != revisao_esperada:
                raise ConflitoRevisao(
                    f"Conflito de versão no caso {id_}: revisão no disco é {rev_atual}, esperava {revisao_esperada}."
                )
        res = mutador_fn(c)
        if res is not None: c = res
        return salvar(c, revisao_esperada=revisao_esperada)


def listar():
    out = []
    if not os.path.isdir(CASOS): return out
    for d in sorted(os.listdir(CASOS)):
        if d.startswith("_") or not os.path.exists(os.path.join(CASOS, d, "caso.json")): continue
        if d.endswith(SUFIXO_ENTREGUE) and os.path.isdir(os.path.join(CASOS, id_da_pasta(d))): continue  # conflito
        try: out.append(carregar(id_da_pasta(d)))
        except Exception: pass
    return out


EXTRAS_NOVO = ("prazo", "requisitante", "escrivao", "prioridade", "determinacao", "criado_por", "responsavel", "visto")


def novo(os_num="", bo="", inquerito="", processo="", natureza="Estelionato", recebido=None, id_=None, extras=None):
    id_ = id_ or id_de_os(os_num)
    d = caminho(id_)
    if os.path.exists(d): raise FileExistsError(id_)
    shutil.copytree(MODELO, d)
    with open(os.path.join(d, "caso.json"), encoding="utf-8") as f:
        c = json.load(f)
    c.update(id=id_, ordem_servico=os_num, bo=bo, inquerito=inquerito, processo=processo, natureza=natureza,
             status="recebido", documentos=[], criado_em=datetime.datetime.now().isoformat(timespec="seconds"))
    c["referencia"] = " / ".join(x for x in (f"BO {bo}" if bo else "", f"IP {inquerito}" if inquerito else "",
                                             f"Processo {processo}" if processo else "") if x)
    c["datas"]["recebido"] = recebido or hoje()
    for k, v in (extras or {}).items():
        if k in EXTRAS_NOVO: c[k] = v
    return salvar(c)


ORIGENS_BAIXA = ("manual", "central", "agente", "automatica-pasta")


def status(id_, st, data=None, origem=None, arquivo=None, revisao_esperada=None):
    """Troca o status gravando a data. 'entregue' = baixa na produção, com origem registrada;
    sair de 'entregue' desfaz a baixa."""
    if st not in STATUS: raise ValueError(f"status inválido: {st}")
    def _mutar(c):
        anterior = c.get("status")
        c["status"] = st; c["datas"][st] = data or hoje()
        if st == "entregue":
            c["baixa"] = {"data": c["datas"]["entregue"], "origem": origem if origem in ORIGENS_BAIXA else "manual",
                          "arquivo": arquivo, "registrado_em": datetime.datetime.now().isoformat(timespec="seconds")}
        elif anterior == "entregue":
            c["baixa_ignorar"] = (c.get("baixa") or {}).get("arquivo")  # não refazer baixa automática pelo mesmo arquivo
            c["baixa"] = None; c["datas"]["entregue"] = None
        return c
    res = atualizar(id_, _mutar, revisao_esperada=revisao_esperada)
    if st == "entregue":
        try:
            s_rel = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../relatorio-ip-fraude/scripts"))
            if s_rel not in sys.path:
                sys.path.insert(0, s_rel)
            from medir_entrega import limpar_minutas_anteriores
            with trava(id_):
                limpar_minutas_anteriores(WS, id_)
        except Exception:
            pass
    return res


def finais(id_):
    """Relatórios finais presentes na pasta: 03-relatorios\\*FINAL*.docx|pdf|md (ignora temporários do Word)."""
    d = os.path.join(caminho(id_), "03-relatorios")
    if not os.path.isdir(d): return []
    return sorted((f for f in os.listdir(d) if "final" in f.lower() and not f.startswith("~$")
                   and os.path.splitext(f)[1].lower() in (".docx", ".pdf", ".md")),
                  key=lambda f: os.path.getmtime(os.path.join(d, f)))


def baixa_automatica(id_):
    """Se houver relatório FINAL na pasta e o caso ainda não tiver baixa, dá baixa com a data do arquivo."""
    with trava(id_):
        c = carregar(id_)
        if c.get("status") in ("entregue", "arquivado"): return False
        fs = finais(id_)
        if not fs or fs[-1] == c.get("baixa_ignorar"): return False
        arq = fs[-1]
        data = datetime.date.fromtimestamp(os.path.getmtime(os.path.join(caminho(id_), "03-relatorios", arq))).isoformat()
        c = status(id_, "entregue", data=data, origem="automatica-pasta", arquivo=arq)
        if not any(r.get("arquivo") == arq for r in c.get("relatorios", [])):
            registrar_relatorio(id_, arq, data=data)
        return True


def _valor(v):
    v = str(v).strip()
    if v.lower() in ("null", "none", ""): return None
    if v.lower() in ("true", "sim"): return True
    if v.lower() in ("false", "nao", "não"): return False
    if re.fullmatch(r"-?\d+", v): return int(v)
    if re.fullmatch(r"-?\d+[.,]\d+", v): return float(v.replace(",", "."))
    return v


def aplicar_campos(c, pares):
    for k, v in pares.items():
        alvo, partes = c, k.strip().split(".")
        for p in partes[:-1]: alvo = alvo.setdefault(p, {})
        ch = partes[-1]
        if ch in LISTAS:
            alvo[ch] = v if isinstance(v, list) else [x.strip() for x in str(v).split(",") if x.strip()]
        elif ch in ("ordem_servico", "bo", "inquerito", "processo", "referencia", "natureza", "observacoes"):
            alvo[ch] = str(v).strip()
        else:
            alvo[ch] = _valor(v)
    return c


def set_campos(id_, pares, revisao_esperada=None):
    """pares: dict {'financeiro.valor_rastreado': '100.5', 'vitimas': 'A, B'}"""
    return atualizar(id_, lambda c: aplicar_campos(c, pares), revisao_esperada=revisao_esperada)


def importar_ip(id_, rel_json=None, *, relatorio=None, pasta=None):
    def _mutar(c):
        if relatorio is None:
            with open(rel_json, encoding="utf-8") as f:
                r = json.load(f)
        else:
            r = relatorio
        pasta_documento = pasta
        if relatorio is None:
            pasta_documento = os.path.basename(os.path.dirname(rel_json))
            if pasta_documento == ".checkpoint" and "relatorio" in r:
                r = r["relatorio"]
                pasta_documento = os.path.basename(os.path.dirname(os.path.dirname(rel_json)))
        doc = {"arquivo": r.get("arquivo"), "paginas": r.get("paginas"), "sha256": r.get("sha256_original"),
               "metodos": r.get("metodos", {}), "pendentes": len(r.get("pendentes_transcricao_visual", [])),
               "conferir": len(r.get("conferir_visualmente", [])), "pasta": pasta_documento}
        c["documentos"] = [d for d in c.get("documentos", []) if d.get("arquivo") != doc["arquivo"]] + [doc]
        met = {}
        for d in c["documentos"]:
            for k, v in (d.get("metodos") or {}).items(): met[k] = met.get(k, 0) + v
        c.setdefault("ip", {})
        c["ip"].update(arquivo=", ".join(d["arquivo"] for d in c["documentos"]),
                       paginas=sum(d.get("paginas") or 0 for d in c["documentos"]),
                       sha256=doc["sha256"] if len(c["documentos"]) == 1 else "ver documentos",
                       metodos=met, pendentes=sum(d.get("pendentes", 0) for d in c["documentos"]),
                       conferir=sum(d.get("conferir", 0) for d in c["documentos"]))
        if c["status"] == "recebido": c["status"] = "extraido"
        c["datas"]["extraido"] = c["datas"].get("extraido") or hoje()
        return c
    return atualizar(id_, _mutar)


def registrar_relatorio(id_, arquivo, data=None, versoes=None, paginas=None):
    def _mutar(c):
        c["relatorios"].append({"arquivo": arquivo, "data": data or hoje(), "versoes": versoes, "paginas": paginas})
        return c
    return atualizar(id_, _mutar)


def reservar_proxima_minuta(id_, texto_formatador_fn, versao_base=None):
    """Reserva de forma atômica e exclusiva a próxima versão da minuta (minuta-vNN.md).
    texto_formatador_fn pode ser uma string com o texto ou uma função fn(versao_int, nome_arq) -> str.
    Se versao_base for informada e já houver uma versão maior no disco, lança ConflitoRevisao.
    Retorna dict com versao (int), arquivo (str) e caminho (str)."""
    with trava(id_):
        d = os.path.join(caminho(id_), "03-relatorios")
        os.makedirs(d, exist_ok=True)
        ms = [f for f in os.listdir(d) if re.match(r"minuta-v\d+\.md$", f, re.I)]
        num_versoes = [int(re.findall(r"\d+", f)[0]) for f in ms]
        ult_v = max(num_versoes) if num_versoes else 0
        if versao_base is not None and ult_v > int(versao_base):
            raise ConflitoRevisao(
                f"A minuta já foi atualizada para a versão v{ult_v:02d} por outro usuário ou processo "
                f"(sua base era v{int(versao_base):02d})."
            )
        prox_v = ult_v + 1
        nome = f"minuta-v{prox_v:02d}.md"
        p = os.path.join(d, nome)
        txt = texto_formatador_fn(prox_v, nome) if callable(texto_formatador_fn) else str(texto_formatador_fn)
        tmp = os.path.join(d, f".{nome}.{os.getpid()}_{uuid.uuid4().hex}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(txt)
        os.replace(tmp, p)
        return {"versao": prox_v, "arquivo": nome, "caminho": p, "ult_anterior": ult_v}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("novo"); s.add_argument("--os", default=""); s.add_argument("--bo", default="")
    s.add_argument("--ip", default=""); s.add_argument("--processo", default="")
    s.add_argument("--natureza", default="Estelionato"); s.add_argument("--recebido"); s.add_argument("--id")
    s = sub.add_parser("status"); s.add_argument("id"); s.add_argument("status", choices=STATUS); s.add_argument("--data")
    s.add_argument("--origem", choices=ORIGENS_BAIXA, default="manual"); s.add_argument("--arquivo")
    s = sub.add_parser("set"); s.add_argument("id"); s.add_argument("pares", nargs="+")
    s = sub.add_parser("ip"); s.add_argument("id"); s.add_argument("relatorio_extracao")
    s = sub.add_parser("relatorio"); s.add_argument("id"); s.add_argument("--arquivo", required=True)
    s.add_argument("--data"); s.add_argument("--versoes", type=int); s.add_argument("--paginas", type=int)
    s = sub.add_parser("ver"); s.add_argument("id")
    s = sub.add_parser("listar"); s.add_argument("--status")
    s = sub.add_parser("pasta", help="imprime a pasta real do caso (com ou sem -entregue)"); s.add_argument("id")
    s = sub.add_parser("sincronizar-pastas", help="alinha o sufixo -entregue das pastas ao status")
    s.add_argument("--simular", action="store_true")
    a = ap.parse_args()
    try:
        if a.cmd == "novo":
            c = novo(a.os, a.bo, a.ip, a.processo, a.natureza, a.recebido, a.id); print(f"Caso criado: {caminho(c['id'])}")
        elif a.cmd == "status":
            c = status(a.id, a.status, a.data, a.origem, a.arquivo)
            print(f"{a.id}: status={a.status} em {c['datas'][a.status]}" + (f" (baixa: {a.origem})" if a.status == "entregue" else ""))
        elif a.cmd == "set":
            pares = {}
            for p in a.pares:
                if "=" not in p: raise ValueError(f"Use chave=valor: {p}")
                k, v = p.split("=", 1); pares[k] = v
            set_campos(a.id, pares); print(f"{a.id}: atualizado")
        elif a.cmd == "ip":
            c = importar_ip(a.id, a.relatorio_extracao); print(f"{a.id}: {c['ip']['paginas']} págs. em {len(c['documentos'])} documento(s)")
        elif a.cmd == "relatorio":
            c = registrar_relatorio(a.id, a.arquivo, a.data, a.versoes, a.paginas); print(f"{a.id}: relatório registrado ({len(c['relatorios'])})")
        elif a.cmd == "ver":
            print(json.dumps(carregar(a.id), ensure_ascii=False, indent=2))
        elif a.cmd == "listar":
            for c in listar():
                if a.status and c.get("status") != a.status: continue
                print(f"{c['id']:<22} {c.get('status',''):<11} {c.get('modalidade') or '':<18} BO {c.get('bo','')}  IP {c.get('inquerito','')}")
        elif a.cmd == "pasta":
            print(caminho(a.id))
        elif a.cmd == "sincronizar-pastas":
            res = sincronizar_pastas(simular=a.simular)
            for r in res:
                print(f"{r['id']:<22} {r['resultado']:<10} {os.path.basename(r['de'])} -> {os.path.basename(r['para'])}")
            print(f"{len(res)} pasta(s) divergente(s)" + (" (simulação)" if a.simular else ""))
            if any(r["resultado"] in ("pendente", "conflito") for r in res): raise SystemExit(1)
    except (ValueError, FileNotFoundError, FileExistsError) as e:
        raise SystemExit(f"ERRO: {e}")
