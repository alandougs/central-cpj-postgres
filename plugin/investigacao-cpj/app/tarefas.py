"""Tarefas em segundo plano da Central CPJ com progresso real:
exportação/importação do banco de dados, importação de bases de consulta e referências, e agentes de IA.
"""
import datetime, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, threading, time, uuid, zipfile, queue
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(AQUI)
S_BASE = os.path.join(PLUGIN, "skills", "base-cpj", "scripts")
S_REL = os.path.join(PLUGIN, "skills", "relatorio-ip-fraude", "scripts")
PY = sys.executable
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
EXPORT_SCHEMA = "cpj-export/1"
SEM_COMPRESSAO = (".pdf", ".png", ".jpg", ".jpeg", ".docx", ".xlsx", ".zip", ".sqlite")
MAX_IMPORT_ARQUIVOS = 10_000
MAX_IMPORT_BYTES = 2 * 1024 * 1024 * 1024
MAX_IMPORT_VINCULOS_BYTES = 64 * 1024 * 1024


def agora(): return datetime.datetime.now().isoformat(timespec="seconds")


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def _apagar(p):
    """Remove arquivo temporário sem derrubar a tarefa (o Windows pode reter o arquivo por instantes)."""
    for _ in range(5):
        try: os.remove(p); return
        except FileNotFoundError: return
        except PermissionError: time.sleep(0.4)


def _confinado(ws, caminho):
    """Bloqueia links/junções estáticos; a conta/volume continua fronteira de confiança."""
    raiz, alvo = Path(ws).absolute(), Path(caminho).absolute()
    try: relativos = alvo.relative_to(raiz).parts
    except ValueError: raise ValueError("Caminho fora do confinamento do workspace.") from None
    atual = raiz
    for parte in (None, *relativos):
        if parte is not None: atual /= parte
        if atual.is_symlink() or getattr(atual, "is_junction", lambda: False)():
            raise ValueError("Caminho contém link ou junção não permitida.")
    if not alvo.resolve().is_relative_to(raiz.resolve()): raise ValueError("Caminho fora do confinamento do workspace.")


class ImportacaoCancelada(ValueError):
    def __init__(self, msg="Tarefa cancelada"):
        super().__init__(msg)


def _caminho_importavel(caminho):
    """Aceita apenas caminhos que a exportação oficial pode produzir."""
    if not isinstance(caminho, str) or not caminho or "\\" in caminho:
        return False
    partes = caminho.split("/")
    # ":" bloqueia unidade de disco ("D:") e fluxo alternativo NTFS ("a.txt:x") em qualquer componente
    if any(not p or p in (".", "..") or ":" in p for p in partes): return False
    reservado = [p.rstrip(" .").casefold() for p in partes[:2]] == ["consulta", "_grafo-manual"]
    if reservado and (len(partes) == 2 or partes[:2] != ["consulta", "_grafo-manual"]):
        return False
    raiz = partes[0]
    if len(partes) >= 2 and raiz == 'consulta' and partes[1].rstrip(' .').casefold() == '_grafo-manual':
        if len(partes) != 4 or partes[1] != '_grafo-manual': return False
        if partes[2] == 'legados': return bool(re.fullmatch(r'[0-9a-f]{64}\.json',partes[3]))
        return partes[2] in ('eventos','conferencias') and bool(re.fullmatch(
            r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.json', partes[3]))
    if raiz == "casos": return len(partes) >= 3 and partes[1] != "_MODELO-CASO"
    if raiz in ("calibracao", "consulta", "referencias"): return len(partes) >= 2
    return caminho in ("producao/config.json", "producao/base.csv", "producao/base.json", "modelos/dados-padrao.json") or (
        raiz == "modelos" and len(partes) == 2 and caminho.lower().endswith(".docx"))


sys.path.insert(0, AQUI)
import plantao as PL  # noqa: E402  (fila de pedidos de IA e agentes de plantão)
import pacote_seguro as PS
sys.path.insert(0, S_BASE)
import vinculos_manuais as VM  # noqa: E402
import conferencias_grafo as CG  # noqa: E402


def plantao_config(ws):
    """config/plantao.json: {"agente_embutido": true, "tipo_embutido": "claude"}. O agente embutido é a própria Central
    atuando como um agente de plantão (aprovado automaticamente); pode ser desligado quando houver outros agentes."""
    cfg = {"agente_embutido": True, "tipo_embutido": "auto"}
    p = os.path.join(ws, "config", "plantao.json")
    if os.path.exists(p):
        try: cfg.update(json.load(open(p, encoding="utf-8")))
        except ValueError: pass
    return cfg


class Tarefas:
    def __init__(self, ws, caso_mod, auth, iniciar_agente=True):
        self.ws, self.C, self.auth = ws, caso_mod, auth
        PS.limpar_preparacao_orfa(ws)
        self.t, self.trava, self.procs = {}, threading.Lock(), {}
        self._trava_indexar = threading.Lock()
        self.plantao = PL.Plantao(ws)
        self.parar_agente = threading.Event()
        self._paradas_provedores, self._threads_provedores, self._travas_provedores = {}, {}, threading.Lock()
        cfg = plantao_config(ws)
        if iniciar_agente and cfg.get("agente_embutido") and os.environ.get("CPJ_SEM_AGENTE_EMBUTIDO") != "1":
            tipo = cfg.get("tipo_embutido", "auto")
            # "claude" era o padrão legado. Trate-o como auto para que uma
            # configuração antiga não esconda outros agentes locais instalados.
            tipos = ([x["tipo"] for x in PL.executaveis_locais() if x["tipo"] in PL.TIPOS_CLI_AUTO]
                     if tipo in ("auto", "claude") else [tipo])
            for local_tipo in tipos:
                if local_tipo in PL.TIPOS_CLI_AUTO:
                    threading.Thread(target=PL.trabalhar,
                                     args=(ws, "Central-" + local_tipo.capitalize(), local_tipo),
                                     kwargs={"parar": self.parar_agente, "aprovado": True}, daemon=True).start()
        if iniciar_agente and os.environ.get("CPJ_SEM_AGENTE_EMBUTIDO") != "1":
            for tipo, prov in PL.provedores_api_ativos(ws):
                self._iniciar_provedor(prov, tipo)

    def _iniciar_provedor(self, prov, tipo=None):
        tipo = tipo or (prov + "-api")
        with self._travas_provedores:
            atual = self._paradas_provedores.get(prov)
            thread = self._threads_provedores.get(prov)
            if thread and thread.is_alive():
                if atual and not atual.is_set(): return
                thread.join(timeout=0.25)
                if thread.is_alive(): return
            parar = threading.Event()
            self._paradas_provedores[prov] = parar
            thread = threading.Thread(target=PL.trabalhar, args=(self.ws, "Central-" + prov.capitalize() + " API", tipo),
                                      kwargs={"parar": parar, "aprovado": True}, daemon=True)
            self._threads_provedores[prov] = thread
            thread.start()

    def sincronizar_provedor(self, prov):
        """Aplica a ativação/desativação da API sem reiniciar o servidor."""
        ativos = {p for _, p in PL.provedores_api_ativos(self.ws)}
        if prov in ativos:
            self._iniciar_provedor(prov)

    # ------------------------------------------------------------ registro
    def nova(self, tipo, titulo, usuario, caso=None, **extra):
        tid = uuid.uuid4().hex[:12]
        with self.trava:
            self.t[tid] = {"id": tid, "tipo": tipo, "titulo": titulo, "usuario": usuario, "caso": caso, "status": "na_fila",
                           "progresso": 0, "etapa": "na fila", "detalhe": "", "inicio": agora(), "fim": None, "erro": None,
                           "resultado": None, **extra}
        return tid

    def at(self, tid, **kw):
        with self.trava:
            if tid in self.t: self.t[tid].update(kw)

    def listar(self, usuario=None, todas=False):
        limite = (datetime.datetime.now() - datetime.timedelta(hours=24)).isoformat()
        with self.trava:
            out = [dict(v) for v in self.t.values() if (todas or v["usuario"] == usuario)
                   and (v["status"] in ("na_fila", "executando") or (v["fim"] or "") >= limite)]
        out += [self.plantao.como_tarefa(p) for p in self.plantao.pedidos() if todas or p["solicitante"] == usuario]
        return sorted(out, key=lambda v: v["inicio"] or "", reverse=True)

    def obter(self, tid):
        if str(tid).startswith("ia-"):
            p = self.plantao.pedido(tid)
            return self.plantao.como_tarefa(p) if p else None
        with self.trava: return dict(self.t[tid]) if tid in self.t else None

    def rodar(self, tid, fn, *args):
        def alvo():
            self.at(tid, status="executando", etapa="iniciando")
            try:
                res = fn(tid, *args)
                if self.obter(tid)["status"] != "cancelada":
                    self.at(tid, status="concluida", progresso=100, etapa="concluído", fim=agora(), resultado=res)
            except Exception as e:
                self.at(tid, status="erro", erro=str(e), fim=agora())
        threading.Thread(target=alvo, daemon=True).start()
        return tid

    def indexar(self):
        with self._trava_indexar:
            env = dict(os.environ, CPJ_WORKSPACE=self.ws, PYTHONIOENCODING="utf-8")
            r = subprocess.run([PY, os.path.join(S_BASE, "indexar.py"), "--embeddings"], env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", creationflags=SEM_JANELA)
            if r.returncode:
                detalhe = (r.stderr or r.stdout or "sem detalhe do processo").strip().replace("\x00", " ")
                raise RuntimeError(f"Falha ao indexar a base (código {r.returncode}): {detalhe[-600:]}")

    # ------------------------------------------------------------ exportação
    def _lista_export(self, modo, incluir_modelo):
        W = self.ws; itens = []
        def add_dir(rel, filtro=None):
            base = os.path.join(W, rel)
            _confinado(W, base)
            for raiz, dirs, arqs in os.walk(base):
                dirs[:] = [d for d in dirs if d not in ("__pycache__",)]
                for d in dirs: _confinado(W, os.path.join(raiz, d))
                for a in arqs:
                    p = os.path.join(raiz, a); r = os.path.relpath(p, W).replace("\\", "/")
                    if a.endswith(".tmp") or a.startswith("~$"): continue
                    if r.startswith('consulta/_grafo-manual/') and not _caminho_importavel(r): continue
                    if filtro and not filtro(r): continue
                    _confinado(W, p)
                    itens.append((p, r))
        leve = lambda r: not (re.search(r"/00-originais/|/paginas_visao/", r))
        sem_modelo = lambda r: not r.startswith("casos/_MODELO-CASO/")
        add_dir("casos", (lambda r: leve(r) and sem_modelo(r)) if modo == "dados" else sem_modelo)
        for d in ("calibracao", "consulta", "referencias"): add_dir(d)
        for f in ("producao/config.json", "producao/base.csv", "producao/base.json", "modelos/dados-padrao.json"):
            _confinado(W, os.path.join(W, f))
            if os.path.exists(os.path.join(W, f)): itens.append((os.path.join(W, f), f))
        if incluir_modelo:
            add_dir("modelos", lambda r: r.lower().endswith(".docx"))
        return itens

    def exportar(self, tid, modo, incluir_modelo, senha=None):
        PS.validar_senha(senha)
        if modo not in ("dados", "completo"): raise ValueError("Modo de exportação inválido.")
        self.at(tid, etapa="atualizando a base"); self.indexar()
        prefixo = 'consulta/_grafo-manual/eventos/'
        eventos = {prefixo+n: b for n,b in VM.exportar_eventos(self.ws).items()}
        eventos.update({'consulta/_grafo-manual/legados/'+n:b for n,b in VM.exportar_legados(self.ws).items()})
        eventos.update({'consulta/_grafo-manual/conferencias/'+n:b for n,b in CG.exportar(self.ws).items()})
        itens = [(p,r) for p,r in self._lista_export(modo, incluir_modelo)
                 if not r.casefold().startswith('consulta/_grafo-manual/')]
        itens.extend((None,r) for r in eventos)
        total = sum(len(eventos[r]) if r in eventos else os.path.getsize(p) for p,r in itens) or 1
        if total > MAX_IMPORT_BYTES or len(itens) > MAX_IMPORT_ARQUIVOS:
            raise ValueError("Exportação excede o limite de 2 GiB ou 10000 arquivos.")
        os.makedirs(os.path.join(self.ws, "exportacoes"), exist_ok=True)
        nome = f"CPJ-export-{modo}-{datetime.datetime.now():%Y%m%d-%H%M%S}-{tid}.cpjenc"
        destino = os.path.join(self.ws, "exportacoes", nome); tmp = destino + ".parcial"
        def cancelar():
            if self.obter(tid)["status"] == "cancelada": raise ImportacaoCancelada()
        try:
            return self._exportar_cifrado(tid, itens, total, nome, destino, tmp, modo, incluir_modelo, senha, cancelar, eventos)
        except ImportacaoCancelada:
            return None
        finally:
            _apagar(tmp)

    def _exportar_cifrado(self, tid, itens, total, nome, destino, tmp, modo, incluir_modelo, senha, cancelar, eventos=None):
        with open(tmp, "xb") as saida:
            fluxo = PS.Escritor(saida, senha, cancelar)
            with zipfile.ZipFile(fluxo, "w", allowZip64=True) as z:
                self._escrever_exportacao(z, tid, itens, total, modo, incluir_modelo, cancelar, eventos)
            fluxo.finalizar()
            os.fsync(saida.fileno())
        cancelar()
        os.replace(tmp, destino)
        casos = {r.split("/")[1] for _, r in itens if r.startswith("casos/")}
        return {"arquivo": nome, "url": f"/exportacoes/{nome}", "casos": len(casos), "mb": round(os.path.getsize(destino) / 1048576, 1)}

    def _escrever_exportacao(self, z, tid, itens, total, modo, incluir_modelo, cancelar, eventos=None):
        eventos = eventos or {}
        feito, manifesto = 0, []
        for i, (p, r) in enumerate(itens, 1):
            cancelar()
            if r not in eventos:
                _confinado(self.ws, p)
                antes = os.stat(p)
                if os.path.islink(p): raise ValueError("Exportação não aceita links simbólicos.")
            comp = zipfile.ZIP_STORED if r.lower().endswith(SEM_COMPRESSAO) else zipfile.ZIP_DEFLATED
            h = hashlib.sha256()
            zi = zipfile.ZipInfo("dados/"+r) if r in eventos else zipfile.ZipInfo.from_file(p, "dados/" + r); zi.compress_type = comp
            with (io.BytesIO(eventos[r]) if r in eventos else open(p, "rb")) as f, z.open(zi, "w", force_zip64=True) as w:
                for b in iter(lambda: f.read(1 << 20), b""):
                    cancelar()
                    w.write(b); h.update(b); feito += len(b)
                    self.at(tid, progresso=min(99, int(98 * feito / total)), etapa=f"compactando {i}/{len(itens)} arquivos",
                            detalhe=f"{feito / 1048576:.1f} de {total / 1048576:.1f} MB")
            tamanho = len(eventos[r]) if r in eventos else os.stat(p).st_size
            if r not in eventos:
                depois = os.stat(p)
                if (antes.st_size, antes.st_mtime_ns) != (depois.st_size, depois.st_mtime_ns):
                    raise ValueError("Arquivo mudou durante a exportação; tente novamente com o caso parado.")
            manifesto.append({"caminho": r, "tamanho": tamanho, "sha256": h.hexdigest()})
        casos = sorted({m["caminho"].split("/")[1] for m in manifesto if m["caminho"].startswith("casos/")} - {"_MODELO-CASO"})
        z.writestr("manifest.json", json.dumps({"schema": EXPORT_SCHEMA, "gerado_em": agora(), "modo": modo,
                   "inclui_modelo_docx": incluir_modelo, "casos": casos, "arquivos": manifesto}, ensure_ascii=False, indent=1))

    # ------------------------------------------------------------ importação
    def importar(self, tid, zip_path, senha=None, permitir_legado=False):
        W = self.ws
        temporaria = os.path.join(W, "exportacoes", "_importando", str(os.getpid()) + "-" + tid)
        def cancelar():
            if self.obter(tid)["status"] == "cancelada": raise ImportacaoCancelada()
        try:
            with open(zip_path, "rb") as pacote:
                cifrado = pacote.read(8) == PS.MAGIC
                pacote.seek(0)
                if not cifrado and permitir_legado is not True:
                    raise ValueError("Pacote ZIP legado sem cifra: confirme expressamente o risco para importar.")
                fluxo = PS.Leitor(pacote, senha, cancelar) if cifrado else PS.LeituraLimitada(pacote)
                return self._importar_zip(tid, fluxo, temporaria, cancelar)
        except ImportacaoCancelada:
            return None
        finally:
            shutil.rmtree(temporaria, ignore_errors=True); _apagar(zip_path)

    def _importar_zip(self, tid, fluxo, temporaria, cancelar):
        W = self.ws
        novos, pulados, copiados = set(), set(), 0
        with zipfile.ZipFile(fluxo) as z:
            if len(z.infolist()) > MAX_IMPORT_ARQUIVOS + 1: raise ValueError("Pacote grande demais: muitos arquivos.")
            try:
                if z.getinfo("manifest.json").file_size > 8 * 1024**2: raise ValueError("Manifesto grande demais.")
                man = json.loads(z.read("manifest.json"))
            except KeyError: raise ValueError("Pacote inválido: manifest.json ausente (use um arquivo exportado pela Central CPJ).")
            if man.get("schema") != EXPORT_SCHEMA: raise ValueError(f"Versão de pacote não suportada: {man.get('schema')}")
            arqs = man.get("arquivos")
            if not isinstance(arqs, list) or not arqs: raise ValueError("Pacote inválido: lista de arquivos ausente ou vazia.")
            if len(arqs) > MAX_IMPORT_ARQUIVOS: raise ValueError("Pacote grande demais: muitos arquivos.")
            vistos, total = set(), 0
            vinculos, total_vinculos = {"eventos": {}, "legados": {}, "conferencias": {}}, 0
            arquivos_zip = [i for i in z.infolist() if not i.is_dir()]
            infos = {i.filename: i for i in arquivos_zip}
            if len(infos) != len(arquivos_zip): raise ValueError("Pacote contém nomes de arquivo duplicados.")
            for a in arqs:
                if not isinstance(a, dict) or not _caminho_importavel(a.get("caminho")):
                    raise ValueError(f"Pacote com caminho não permitido: {a.get('caminho') if isinstance(a, dict) else a}")
                r, tamanho, h = a["caminho"], a.get("tamanho"), a.get("sha256")
                _confinado(W, os.path.join(W, *r.split("/")))
                nome_zip = "dados/" + r
                if r in vistos or not isinstance(tamanho, int) or tamanho < 0 or not re.fullmatch(r"[0-9a-f]{64}", str(h)):
                    raise ValueError(f"Manifesto inválido para: {r}")
                if nome_zip not in infos or infos[nome_zip].file_size != tamanho:
                    raise ValueError(f"Arquivo ausente ou com tamanho divergente: {r}")
                if r.startswith("consulta/_grafo-manual/"):
                    partes = r.split("/")
                    if r != "consulta/_grafo-manual/.vinculos.lock":
                        if len(partes) != 4 or partes[2] not in vinculos or not partes[3].endswith(".json"):
                            raise ValueError("Caminho inválido na fonte dos vínculos manuais.")
                        total_vinculos += tamanho
                        if total_vinculos > MAX_IMPORT_VINCULOS_BYTES:
                            raise ValueError("Histórico de vínculos do pacote excede o limite de 64 MiB.")
                vistos.add(r); total += tamanho
            if total > MAX_IMPORT_BYTES: raise ValueError("Pacote descompactado excede o limite permitido.")
            esperados = {"manifest.json"} | {"dados/" + r for r in vistos}
            if set(infos) - esperados: raise ValueError("Pacote contém arquivos fora do manifesto.")
            # 1) verificar tudo antes de criar qualquer arquivo do pacote.
            feito = 0
            for i, a in enumerate(arqs, 1):
                h = hashlib.sha256()
                with z.open("dados/" + a["caminho"]) as f:
                    for b in iter(lambda: f.read(1 << 20), b""):
                        cancelar(); h.update(b); feito += len(b)
                        self.at(tid, progresso=int(45 * feito / (total or 1)), etapa=f"verificando integridade {i}/{len(arqs)}")
                if h.hexdigest() != a["sha256"]: raise ValueError(f"Arquivo corrompido no pacote: {a['caminho']}")
            # 2) preparar fora das pastas operacionais. Cada caso só aparece ao final, por os.replace().
            PS.proteger_preparacao(os.path.dirname(temporaria))
            PS.proteger_preparacao(temporaria)
            existentes = set(os.listdir(os.path.join(W, "casos"))) if os.path.isdir(os.path.join(W, "casos")) else set()
            casos_pacote = {a["caminho"].split("/")[1] for a in arqs if a["caminho"].startswith("casos/")}
            pulados = casos_pacote & existentes; novos = casos_pacote - existentes
            for i, a in enumerate(arqs, 1):
                cancelar(); r = a["caminho"]; partes = r.split("/")
                if partes[0] == "casos" and partes[1] in pulados: continue
                destino = os.path.join(temporaria, *partes)
                base = os.path.normcase(os.path.abspath(temporaria))
                if os.path.commonpath([base, os.path.normcase(os.path.abspath(destino))]) != base:
                    raise ValueError(f"Caminho fora da pasta de importação: {r}")
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                with z.open("dados/" + r) as f, open(destino, "wb") as w:
                    for b in iter(lambda: f.read(1 << 20), b""):
                        cancelar(); w.write(b)
                copiados += 1
                self.at(tid, progresso=45 + int(40 * i / len(arqs)), etapa=f"preparando {i}/{len(arqs)}")
            for a in arqs:
                partes = a["caminho"].split("/")
                if len(partes) == 4 and partes[:2] == ["consulta", "_grafo-manual"]:
                    vinculos[partes[2]][partes[3]] = Path(temporaria, *partes).read_bytes()
            from metadados_importacao import validar_casos_preparados
            validar_casos_preparados(Path(temporaria) / "casos", novos)
        # 3) confirmar. A partir daqui a operação é curta e não cancelável: cada caso
        # entra inteiro por renomeação atômica, nunca como uma pasta parcialmente copiada.
        cancelar(); self.at(tid, etapa="confirmando importação")
        if any(vinculos.values()):
            # A união é validada sob trava antes de publicar casos ou outros
            # arquivos; IDs divergentes nunca são ignorados como extras comuns.
            sys.path.insert(0, S_BASE)
            import vinculos_manuais as VM
            VM.importar_eventos(W, vinculos["eventos"], vinculos["legados"], vinculos["conferencias"])
        for caso in sorted(novos):
            origem, destino = os.path.join(temporaria, "casos", caso), os.path.join(W, "casos", caso)
            _confinado(W, origem); _confinado(W, destino)
            if os.path.isdir(origem) and not os.path.exists(destino):
                os.makedirs(os.path.dirname(destino), exist_ok=True); os.replace(origem, destino)
            else: pulados.add(caso); novos.discard(caso)
        for raiz, _, arquivos in os.walk(temporaria):
            for nome in arquivos:
                origem = os.path.join(raiz, nome); rel = os.path.relpath(origem, temporaria)
                if rel.split(os.sep)[0] == "casos": continue
                if rel.replace(os.sep, "/").startswith("consulta/_grafo-manual/"): continue
                destino = os.path.join(W, rel)
                _confinado(W, origem); _confinado(W, destino)
                if os.path.exists(destino): continue
                os.makedirs(os.path.dirname(destino), exist_ok=True); os.replace(origem, destino)
        self.at(tid, progresso=92, etapa="reindexando a base")
        try: self.indexar()
        except Exception as e: raise RuntimeError(f"Importação confirmada, mas a indexação falhou: {e}") from e
        return {"casos_novos": sorted(novos), "casos_ja_existentes": sorted(pulados), "arquivos": copiados}

    # ------------------------------------------------------------ bases de consulta e referências
    def importar_consulta(self, tid, arquivo, nome):
        sys.path.insert(0, S_BASE); import consulta as Q
        Q.WS, Q.BASES = self.ws, os.path.join(self.ws, "consulta")
        meta = Q.importar(arquivo, nome, lambda p, e: self.at(tid, progresso=int(p * 0.8), etapa=e))
        self.at(tid, progresso=85, etapa="indexando para pesquisa"); self.indexar(); _apagar(arquivo)
        return {"base": meta["id"], "registros": meta["registros"], "mapeamento": meta["mapeamento"]}

    def importar_referencia(self, tid, arquivo, dados):
        sys.path.insert(0, S_BASE); import referencias as RF
        RF.WS, RF.REFS = self.ws, os.path.join(self.ws, "referencias")
        self.at(tid, progresso=20, etapa="extraindo texto")
        meta = RF.importar(arquivo, dados.get("autor"), dados.get("modalidade") or None, dados.get("natureza") or "Estelionato",
                           dados.get("peso") or 3, dados.get("obs") or "", dados.get("enviado_por") or "")
        self.at(tid, progresso=70, etapa="indexando"); self.indexar(); _apagar(arquivo)
        return {"referencia": meta["id"], "autor": meta["autor"]}

    # ------------------------------------------------------------ agentes de IA (plantão: app/plantao.py)
    ACOES = PL.ACOES

    @staticmethod
    def claude_exe(): return PL.claude_exe()

    def claude_status(self):
        exe = self.claude_exe()
        if not exe: return {"instalado": False, "logado": False}
        try:
            r = subprocess.run([exe, "auth", "status", "--json"], capture_output=True, text=True, timeout=30, creationflags=SEM_JANELA)
            j = json.loads(r.stdout or "{}")
            return {"instalado": True, "logado": bool(j.get("loggedIn")), "metodo": j.get("authMethod"), "email": j.get("email")}
        except Exception as e:
            return {"instalado": True, "logado": False, "erro": str(e)}

    def claude_login(self):
        exe = self.claude_exe()
        if not exe: raise ValueError("Claude Code não encontrado neste computador.")
        subprocess.Popen(["cmd", "/c", "start", "Entrar no Claude", "cmd", "/k", exe, "auth", "login"], cwd=self.ws)

    def enfileirar_ia(self, id_, acao, usuario, observacoes="", preferido=None, consentimento=None):
        """O botão da Central cria um pedido na fila do plantão; o primeiro agente ocioso e aprovado executa."""
        if acao == "analisar":
            acao = "completo"
        if not preferido:
            import executores_llm as EL
            preferido = EL.agente_padrao(self.ws)  # modo padrão "api" (Sistema → Configurações)
        return self.plantao.enfileirar(id_, acao, usuario, observacoes, preferido, consentimento=consentimento)

    def cancelar(self, tid):
        if str(tid).startswith("ia-"): return self.plantao.cancelar(tid)
        t = self.obter(tid)
        if not t or t["status"] not in ("na_fila", "executando"): return False
        if t["tipo"] == "importacao" and t["etapa"] == "confirmando importação": return False
        self.at(tid, status="cancelada", etapa="cancelada", fim=agora())
        p = self.procs.get(tid)
        if p: subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=SEM_JANELA)
        return True


# ------------------------------------------------------------ relatório: DOCX / PDF
def gerar_docx(ws, id_, minuta_nome, sem_assinatura=False):
    """DOCX no modelo oficial e, em seguida, a prontidão do relatório (MQ14). A prontidão nunca impede o DOCX."""
    out = _gerar_docx_sem_prontidao(ws, id_, minuta_nome, sem_assinatura)
    try:
        out["prontidao"] = avaliar_prontidao(ws, id_)["status"]
    except Exception as e:
        out["prontidao_erro"] = ("Prontidão não avaliada: " + str(e))[:300]
    return out


def _gerar_docx_sem_prontidao(ws, id_, minuta_nome, sem_assinatura=False):
    import caso as C
    if Path(C.WS).resolve() != Path(ws).resolve() or not re.fullmatch(r"minuta-v\d+\.md", minuta_nome):
        raise RuntimeError("Workspace ou minuta inválidos para geração do DOCX.")
    d = os.path.join(ws, "casos", id_, "03-relatorios")
    v = re.findall(r"\d+", minuta_nome)[0]
    saida = os.path.join(d, f"RELATORIO-{id_}-v{v}.docx")
    minuta = os.path.join(d, minuta_nome)
    temporario = os.path.join(d, ".docx-geracao-" + uuid.uuid4().hex + ".docx")
    fonte_snapshot = None
    copia_anterior = None
    with C.trava(id_):
        try:
            _confinado(ws, minuta)
            _confinado(ws, saida)
            with open(minuta, "rb") as f:
                conteudo_minuta = f.read()
            sha_minuta = hashlib.sha256(conteudo_minuta).hexdigest()
            # Mesmo diretório preserva imagens relativas e descoberta do fluxo do caso.
            with tempfile.NamedTemporaryFile(mode="wb", dir=d, prefix=".minuta-fonte-", suffix=".md.tmp", delete=False) as f:
                fonte_snapshot = f.name
                f.write(conteudo_minuta)
                f.flush()
                os.fsync(f.fileno())
            cmd = [PY, os.path.join(S_REL, "gerar_docx.py"), fonte_snapshot, "--saida", temporario]
            if sem_assinatura: cmd.append("--sem-assinatura")
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=SEM_JANELA,
                               env=dict(os.environ, CPJ_WORKSPACE=str(ws), PYTHONIOENCODING="utf-8"), timeout=180)
            if r.returncode != 0: raise RuntimeError((r.stderr or r.stdout)[-400:])
            if _sha(minuta) != sha_minuta:
                raise RuntimeError("Minuta alterada durante a geração; DOCX não publicado.")
            from docx import Document
            try:
                Document(temporario)
            except Exception as e:
                raise RuntimeError("A geração não produziu um DOCX válido; arquivo anterior preservado.") from e
            sha_docx = _sha(temporario)
            if os.path.exists(saida):
                historico = os.path.join(d, "historico-docx")
                _confinado(ws, historico)
                os.makedirs(historico, exist_ok=True)
                sha_antigo = _sha(saida)
                copia = os.path.join(historico, sha_antigo + "-" + os.path.basename(saida))
                _confinado(ws, copia)
                if not os.path.exists(copia):
                    with open(saida, "rb") as origem, open(copia, "xb") as destino:
                        shutil.copyfileobj(origem, destino)
                if _sha(copia) != sha_antigo or _sha(saida) != sha_antigo:
                    raise RuntimeError("Não foi possível preservar o DOCX anterior.")
                copia_anterior = copia
            from vinculos_docx import emitir
            vinculo = emitir(ws, id_, minuta_nome, os.path.basename(saida), sha_minuta, sha_docx, agora())
            os.replace(temporario, saida)
            def registrar(c):
                itens = c.setdefault("vinculos_docx", [])
                if not isinstance(itens, list): raise ValueError("Histórico de DOCX inválido.")
                itens.append(vinculo)
            try:
                C.atualizar(id_, registrar)
            except (OSError, ValueError):
                # Se o vínculo não puder ser persistido, restaura a versão anterior.
                if copia_anterior:
                    shutil.copyfile(copia_anterior, temporario)
                    os.replace(temporario, saida)
                else:
                    os.remove(saida)
                raise
            pend = re.search(r"preencher\):\s*(.+)", r.stdout)
            return {"docx": os.path.basename(saida), "pendentes": pend.group(1).strip() if pend else ""}
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            raise RuntimeError("Falha ao gerar ou vincular o DOCX; confira os arquivos preservados.") from e
        finally:
            if os.path.isfile(temporario): _apagar(temporario)
            if fonte_snapshot is not None: _apagar(fonte_snapshot)


# ------------------------------------------------------------ prontidão do relatório (MQ14)
PRONTIDAO_SCHEMA = "cpj-prontidao/1"
STATUS_PRONTIDAO = ("PRONTO", "PRONTO COM RESSALVAS", "NÃO PRONTO")
_ID_CASO = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}")
_OS_SEM_ATENDIMENTO = re.compile(r"\s*\**\s*(?:pendente|n[ãa]o\s+atendid|parcial)", re.I)


def _ultima_minuta(d_rel):
    mins = [f for f in os.listdir(d_rel) if re.fullmatch(r"minuta-v\d+\.md", f)] if os.path.isdir(d_rel) else []
    return max(mins, key=lambda f: int(re.findall(r"\d+", f)[0])) if mins else None


def _rodar_script(ws, cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=SEM_JANELA,
                          env=dict(os.environ, CPJ_WORKSPACE=str(ws), PYTHONIOENCODING="utf-8", CPJ_SEM_AUTO_INDEXAR="1"), timeout=timeout)


def _gate_entrega(ws, base, minuta_nome):
    """Mesmo critério de rotas/relatorios._conferir_minuta_gate (falha fechada): só vale resultado gerado agora,
    em modo entrega, da minuta como está. None = conferência não executada ou desatualizada."""
    d_rel = os.path.join(base, "03-relatorios")
    minuta = os.path.join(d_rel, minuta_nome)
    v = re.findall(r"\d+", minuta_nome)[0]
    js = os.path.join(d_rel, f"conferencia-v{v}.json")
    cmd = [PY, os.path.join(S_REL, "conferir_minuta.py"), os.path.basename(base), "--minuta", minuta,
           "--extracao", os.path.join(base, "01-extracao"), "--modo", "entrega"]
    fluxo = os.path.join(base, "02-analise", "fluxo-financeiro.csv")
    if os.path.isfile(fluxo):
        cmd += ["--fluxo", fluxo]
    inicio = time.time() - 2
    if os.path.exists(js):
        os.remove(js)
    r = _rodar_script(ws, cmd)
    if r.returncode not in (0, 1) or not os.path.isfile(js) or os.path.getmtime(js) < inicio:
        return None
    try:
        with open(js, encoding="utf-8") as f:
            conf = json.load(f)
    except (OSError, ValueError):
        return None
    if (not isinstance(conf, dict) or conf.get("schema") != "cpj-conferencia/1" or conf.get("modo") != "entrega"
            or conf.get("minuta") != minuta_nome or conf.get("sha256_minuta") != _sha(minuta)):
        return None
    return conf


def _conferencia_inversa(ws, base, minuta_nome):
    """MQ13: dados financeiros das folhas dos autos ausentes da minuta. None = não executada."""
    d_rel = os.path.join(base, "03-relatorios")
    v = re.findall(r"\d+", minuta_nome)[0]
    js, md = (os.path.join(d_rel, f"conferencia-inversa-v{v}.{ext}") for ext in ("json", "md"))
    r = _rodar_script(ws, [PY, os.path.join(S_REL, "conferir_inverso.py"), base, "--minuta", os.path.join(d_rel, minuta_nome),
                           "--saida-json", js, "--saida-md", md])
    if r.returncode != 0 or not os.path.isfile(js):
        return None
    try:
        with open(js, encoding="utf-8") as f:
            inv = json.load(f)
    except (OSError, ValueError):
        return None
    return inv if isinstance(inv, dict) and inv.get("schema") == "cpj-conferencia-inversa/1" else None


def _itens_os_sem_atendimento(caminho):
    """Linhas da tabela de solicitações cuja última coluna (status) começa com pendente / não atendida / parcial."""
    n = 0
    with open(caminho, encoding="utf-8", errors="replace") as f:
        for ln in f:
            if not ln.lstrip().startswith("|") or re.fullmatch(r"[\s|:\-]+", ln.strip()):
                continue
            celulas = [c for c in ln.strip().strip("|").split("|")]
            if celulas and _OS_SEM_ATENDIMENTO.match(celulas[-1]):
                n += 1
    return n


def avaliar_prontidao(ws, id_):
    """Prontidão do relatório para revisão, impressão e entrega (MQ14). Reúne: gate em modo entrega da minuta mais recente,
    páginas citadas ainda a conferir, folhas sem mapa, conferência inversa (MQ13), solicitações da O.S., revisão independente
    e DOCX da mesma versão. Grava 02-analise/prontidao.md e .json SÓ com contagens, códigos e nomes de arquivo (sem trecho
    dos autos). PRONTO / PRONTO COM RESSALVAS / NÃO PRONTO. Não registra entrega nem substitui a leitura do investigador."""
    from collections import Counter
    if not isinstance(id_, str) or not _ID_CASO.fullmatch(id_):
        raise ValueError("Caso inválido.")
    base = os.path.join(ws, "casos", id_)
    _confinado(ws, base)                        # levanta ValueError se sair do workspace ou passar por link/junção
    if not os.path.isdir(base):
        raise ValueError("Caso inexistente.")
    d_rel, d_ana = os.path.join(base, "03-relatorios"), os.path.join(base, "02-analise")
    bloqueios, ressalvas, verificado = [], [], {}
    m = _ultima_minuta(d_rel)
    if not m:
        bloqueios.append("Nenhuma minuta em 03-relatorios.")
    else:
        v = re.findall(r"\d+", m)[0]
        conf = _gate_entrega(ws, base, m)
        if conf is None:
            bloqueios.append(f"Gate de entrega não executado ou desatualizado para {m}: rode a conferência da minuta.")
        else:
            achados = [a for a in conf.get("achados") or [] if isinstance(a, dict)]
            cod = Counter(a.get("codigo") for a in achados)
            n_bloq = sum(1 for a in achados if a.get("nivel") == "BLOQUEIA")
            n_rev = sum(1 for a in achados if a.get("nivel") == "REVISAR")
            verificado["gate"] = {"bloqueia": n_bloq, "revisar": n_rev, "confirmados": len(conf.get("conferidos") or []),
                                  "codigos": dict(sorted((k, n) for k, n in cod.items() if k))}
            if n_bloq or conf.get("aprovado") is not True:
                codigos_bloq = sorted({a.get("codigo") for a in achados if a.get("nivel") == "BLOQUEIA"} - {None})
                bloqueios.append(f"Gate de entrega: {n_bloq} bloqueio(s) ({', '.join(codigos_bloq) or 'reprovado'}). Ver conferencia-v{v}.md.")
            pags = cod.get("PAGINA_CONFERIR", 0) + cod.get("PAGINA_PENDENTE", 0)
            if pags:
                ressalvas.append(f"{pags} citação(ões) em página ainda a conferir ou pendente de transcrição visual "
                                 "(segunda leitura e dupla leitura não confirmaram; conferir na imagem).")
            if cod.get("CITA_SO_FLS"):
                ressalvas.append(f"{cod['CITA_SO_FLS']} dado(s) citado(s) só por folha sem mapa de folhas: completar o '## Mapa de folhas' "
                                 "da rastreabilidade (proposta em 02-analise/mapa-folhas-proposto.md).")
            outros = n_rev - pags - cod.get("CITA_SO_FLS", 0)
            if outros > 0:
                ressalvas.append(f"Gate: {outros} outro(s) ponto(s) a revisar. Ver conferencia-v{v}.md.")
        inv = _conferencia_inversa(ws, base, m)
        if inv is None:
            ressalvas.append("Conferência inversa (dados financeiros dos autos x minuta) não executada.")
        else:
            verificado["conferencia_inversa"] = {"folhas_financeiras": inv.get("folhas_financeiras_analisadas", 0),
                                                 "itens": inv.get("total_itens_financeiros", 0), "omitidos": inv.get("total_omitidos", 0)}
            if inv.get("total_omitidos"):
                ressalvas.append(f"Conferência inversa: {inv['total_omitidos']} dado(s) financeiro(s) dos autos ausente(s) da minuta "
                                 f"(incluir ou justificar). Ver conferencia-inversa-v{v}.md.")
        rev = os.path.join(d_rel, f"revisao-v{v}.md")
        verificado["revisao"] = os.path.isfile(rev)
        if not os.path.isfile(rev):
            ressalvas.append(f"Revisão independente da versão {v} pendente (revisao-v{v}.md).")
        else:
            with open(rev, encoding="utf-8", errors="replace") as f:
                if re.search(r"DEVOLVER|REPROVAD|N[ÃA]O\s+APROVAD", f.read(), re.I):
                    ressalvas.append(f"Revisão independente da versão {v} pede correção (revisao-v{v}.md).")
        verificado["docx"] = os.path.isfile(os.path.join(d_rel, f"RELATORIO-{id_}-v{v}.docx"))
        if not verificado["docx"]:
            ressalvas.append(f"DOCX da versão {v} não gerado.")
    sol = os.path.join(d_ana, "solicitacoes-os.md")
    if not os.path.isfile(sol):
        ressalvas.append("Solicitações da O.S. não registradas em 02-analise/solicitacoes-os.md (regra 17).")
    else:
        n = _itens_os_sem_atendimento(sol)
        verificado["os_itens_sem_atendimento"] = n
        if n:
            ressalvas.append(f"{n} item(ns) da O.S. sem atendimento integral (ver 02-analise/solicitacoes-os.md).")
    status = "NÃO PRONTO" if bloqueios else "PRONTO COM RESSALVAS" if ressalvas else "PRONTO"
    res = {"schema": PRONTIDAO_SCHEMA, "caso": id_, "minuta": m, "status": status, "bloqueios": bloqueios, "ressalvas": ressalvas,
           "verificado": verificado, "gerado_em": agora()}
    g, ci = verificado.get("gate"), verificado.get("conferencia_inversa")
    linhas = [f"# Prontidão do relatório — {id_}", "", f"**{status}** · minuta `{m or '—'}` · {res['gerado_em']}", ""]
    for titulo, itens in (("Bloqueios", bloqueios), ("Ressalvas", ressalvas)):
        if itens:
            linhas += [f"## {titulo}", ""] + [f"- {x}" for x in itens] + [""]
    linhas += ["## Verificado", ""]
    if g:
        linhas.append(f"- Gate de entrega: {g['confirmados']} dado(s) confirmado(s), {g['revisar']} a revisar, {g['bloqueia']} bloqueio(s).")
    if ci:
        linhas.append(f"- Conferência inversa: {ci['itens']} item(ns) financeiro(s) em {ci['folhas_financeiras']} folha(s), {ci['omitidos']} ausente(s) da minuta.")
    if m:
        linhas.append(f"- Revisão independente: {'presente' if verificado.get('revisao') else 'pendente'} · DOCX: {'gerado' if verificado.get('docx') else 'pendente'}.")
    linhas += ["", "Gerado automaticamente a partir dos arquivos do caso; não substitui a leitura do investigador nem registra entrega.", ""]
    os.makedirs(d_ana, exist_ok=True)
    for nome, conteudo in (("prontidao.json", json.dumps(res, ensure_ascii=False, indent=2) + "\n"), ("prontidao.md", "\n".join(linhas))):
        destino = os.path.join(d_ana, nome)
        fd, tmp = tempfile.mkstemp(dir=d_ana, prefix=".prontidao-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(conteudo)
            os.replace(tmp, destino)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    return res


def soffice():
    for p in (r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if os.path.exists(p): return p
    return None


def gerar_pdf(ws, id_, docx_nome):
    exe = soffice()
    if not exe:
        raise RuntimeError("Conversão automática para PDF requer o LibreOffice (gratuito). Alternativa: Abrir no Word → "
                           "Imprimir → impressora 'Microsoft Print to PDF'.")
    d = os.path.join(ws, "casos", id_, "03-relatorios")
    if os.path.basename(docx_nome) != docx_nome or not docx_nome.lower().endswith(".docx"):
        raise RuntimeError("Informe um DOCX do caso.")
    origem = os.path.join(d, docx_nome)
    pdf = os.path.splitext(docx_nome)[0] + ".pdf"
    destino = os.path.join(d, pdf)
    try:
        _confinado(ws, origem)
        _confinado(ws, destino)
        # O conversor recebe uma cópia estável e só publica uma saída desta execução.
        with tempfile.TemporaryDirectory(prefix=".pdf-", dir=d) as tmp:
            copia = os.path.join(tmp, docx_nome)
            shutil.copyfile(origem, copia)
            r = subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", tmp, copia],
                               capture_output=True, text=True, timeout=180, creationflags=SEM_JANELA)
            novo = os.path.join(tmp, pdf)
            _confinado(ws, novo)
            if r.returncode != 0 or not os.path.isfile(novo):
                raise RuntimeError("Falha na conversão: " + (r.stderr or r.stdout)[-300:])
            with open(novo, "rb") as f:
                if f.read(5) != b"%PDF-":
                    raise RuntimeError("O conversor não gerou um PDF válido.")
            _confinado(ws, destino)
            os.replace(novo, destino)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        raise RuntimeError("Falha na conversão; PDF anterior preservado.") from e
    out = {"pdf": pdf}
    try:
        import caso as C
        if S_REL not in sys.path:
            sys.path.insert(0, S_REL)
        from medir_entrega import limpar_minutas_anteriores
        with C.trava(id_):
            limp = limpar_minutas_anteriores(ws, id_, destino)
            if limp.get("removidos"):
                out["minutas_anteriores_removidas"] = limp["removidos"]
    except Exception:
        pass
    return out


if __name__ == "__main__":
    # Linha de comando (MQ14): python app\tarefas.py prontidao <ID> [--ws <workspace>]  -> 0 = PRONTO/COM RESSALVAS, 1 = NÃO PRONTO
    import argparse
    for _fluxo in (sys.stdout, sys.stderr):
        if hasattr(_fluxo, "reconfigure"): _fluxo.reconfigure(encoding="utf-8")
    _ap = argparse.ArgumentParser(description="Prontidão do relatório para revisão, impressão e entrega (MQ14).")
    _ap.add_argument("acao", choices=["prontidao"])
    _ap.add_argument("caso")
    _ap.add_argument("--ws", default=os.environ.get("CPJ_WORKSPACE") or os.path.dirname(os.path.dirname(PLUGIN)))
    _a = _ap.parse_args()
    try:
        _r = avaliar_prontidao(_a.ws, _a.caso)
    except ValueError as _e:
        print(f"ERRO: {_e}", file=sys.stderr)
        sys.exit(2)
    print(f"{_r['status']} — {_a.caso} · minuta {_r['minuta'] or '—'} · {len(_r['bloqueios'])} bloqueio(s), {len(_r['ressalvas'])} ressalva(s)")
    for _x in _r["bloqueios"] + _r["ressalvas"]:
        print("  - " + _x)
    print("Detalhe: casos\\" + _a.caso + "\\02-analise\\prontidao.md")
    sys.exit(1 if _r["status"] == "NÃO PRONTO" else 0)
