"""PE01: pasta do caso com sufixo -entregue acompanha a baixa (dados fictícios)."""
from concurrent.futures import ThreadPoolExecutor
import errno
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[2] / "skills/base-cpj/scripts/caso.py"


def carregar_modulo(ws, nome="caso_pe01"):
    with mock.patch.dict(os.environ, {"CPJ_WORKSPACE": str(ws)}):
        spec = importlib.util.spec_from_file_location(nome, SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


def criar_caso(casos, pasta, id_, status="minuta"):
    d = Path(casos) / pasta
    for sub in ("00-originais", "01-extracao", "02-analise", "03-relatorios"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "caso.json").write_text(json.dumps({
        "id": id_, "status": status, "datas": {}, "relatorios": [], "revisao": 1,
    }, ensure_ascii=False), encoding="utf-8")
    return d


class PastaEntreguePE01(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cpj-pe01-")
        self.addCleanup(self.temp.cleanup)
        self.ws = Path(self.temp.name)
        (self.ws / "casos").mkdir()
        (self.ws / "modelos").mkdir()
        self.caso = carregar_modulo(self.ws)
        self.casos = Path(self.caso.CASOS)
        self.id = "OS-9001-2026"
        self.base = self.casos / self.id
        self.ent = self.casos / f"{self.id}-entregue"
        criar_caso(self.casos, self.id, self.id)

    # --- resolvedor -------------------------------------------------------
    def test_caminho_resolve_pasta_existente(self):
        self.assertEqual(Path(self.caso.caminho(self.id)), self.base)
        self.base.rename(self.ent)
        self.assertEqual(Path(self.caso.caminho(self.id)), self.ent)
        self.assertEqual(Path(self.caso.caminho(f"{self.id}-entregue")), self.ent)
        self.assertEqual(Path(self.caso.caminho("OS-NOVO-2026")), self.casos / "OS-NOVO-2026")

    def test_id_da_pasta_retira_sufixo(self):
        self.assertEqual(self.caso.id_da_pasta("OS-1-2026-entregue"), "OS-1-2026")
        self.assertEqual(self.caso.id_da_pasta("OS-1-2026"), "OS-1-2026")

    def test_caminho_continua_recusando_id_invalido(self):
        for ruim in ("..", "OS 1", "a/b", ""):
            with self.assertRaises(ValueError):
                self.caso.caminho(ruim)

    # --- baixa e reabertura -----------------------------------------------
    def test_baixa_renomeia_e_reabertura_desfaz(self):
        self.caso.status(self.id, "entregue", origem="agente", arquivo="RELATORIO-v01.pdf")
        self.assertTrue(self.ent.is_dir())
        self.assertFalse(self.base.exists())
        c = self.caso.carregar(self.id)
        self.assertEqual(c["id"], self.id)
        self.assertEqual(c["status"], "entregue")
        self.caso.status(self.id, "minuta")
        self.assertTrue(self.base.is_dir())
        self.assertFalse(self.ent.exists())
        self.assertIsNone(self.caso.carregar(self.id)["baixa"])

    def test_trava_aninhada_so_renomeia_na_saida_externa(self):
        with self.caso.trava(self.id):
            self.caso.status(self.id, "entregue")
            self.assertTrue(self.base.is_dir(), "não pode renomear com a trava aberta")
            self.caso.registrar_relatorio(self.id, "RELATORIO-v01.pdf")
        self.assertTrue(self.ent.is_dir())
        self.assertFalse(self.base.exists())
        self.assertEqual(len(self.caso.carregar(self.id)["relatorios"]), 1)

    def test_transacao_que_grava_entregue_direto_tambem_renomeia(self):
        with self.caso.transacao(self.id) as c:
            c["status"] = "entregue"
        self.assertTrue(self.ent.is_dir())

    def test_outra_thread_esperando_a_trava_usa_o_nome_novo(self):
        liberar = threading.Event()
        dentro = threading.Event()

        def baixa():
            with self.caso.trava(self.id):
                self.caso.status(self.id, "entregue")
                dentro.set()
                liberar.wait(2)

        def depois():
            dentro.wait(2)
            with self.caso.trava(self.id, timeout=3):
                return self.caso.carregar(self.id)["status"]

        with ThreadPoolExecutor(max_workers=2) as ex:
            f1 = ex.submit(baixa)
            f2 = ex.submit(depois)
            dentro.wait(2)
            liberar.set()
            f1.result(timeout=5)
            self.assertEqual(f2.result(timeout=5), "entregue")
        self.assertTrue(self.ent.is_dir())
        self.assertFalse(self.base.exists(), "a trava não pode recriar a pasta antiga")

    # --- falhas, sincronização e conflito ----------------------------------
    def test_falha_ao_renomear_mantem_baixa_e_sincronizacao_resolve(self):
        recusa = PermissionError(errno.EACCES, "arquivo aberto fictício")
        with mock.patch.object(self.caso.os, "rename", side_effect=recusa):
            self.caso.status(self.id, "entregue")
        self.assertTrue(self.base.is_dir())
        self.assertEqual(self.caso.carregar(self.id)["status"], "entregue")
        res = self.caso.sincronizar_pastas()
        self.assertEqual([(r["id"], r["resultado"]) for r in res], [(self.id, "renomeada")])
        self.assertTrue(self.ent.is_dir())

    def test_sincronizar_simulado_nao_renomeia(self):
        dados = json.loads((self.base / "caso.json").read_text(encoding="utf-8"))
        dados["status"] = "entregue"
        (self.base / "caso.json").write_text(json.dumps(dados), encoding="utf-8")
        res = self.caso.sincronizar_pastas(simular=True)
        self.assertEqual([(r["id"], r["resultado"]) for r in res], [(self.id, "simulada")])
        self.assertTrue(self.base.is_dir())
        self.assertFalse(self.ent.exists())

    def test_conflito_com_as_duas_pastas_nao_renomeia(self):
        criar_caso(self.casos, f"{self.id}-entregue", self.id, status="entregue")
        dados = json.loads((self.base / "caso.json").read_text(encoding="utf-8"))
        dados["status"] = "entregue"
        (self.base / "caso.json").write_text(json.dumps(dados), encoding="utf-8")
        res = self.caso.sincronizar_pastas()
        self.assertIn((self.id, "conflito"), [(r["id"], r["resultado"]) for r in res])
        self.assertTrue(self.base.is_dir())
        self.assertTrue(self.ent.is_dir())

    def test_sincronizar_sem_divergencia_nao_lista_nada(self):
        self.assertEqual(self.caso.sincronizar_pastas(), [])

    # --- listagem e CLI -----------------------------------------------------
    def test_listar_devolve_id_sem_sufixo(self):
        criar_caso(self.casos, "OS-9002-2026-entregue", "OS-9002-2026", status="entregue")
        ids = [c["id"] for c in self.caso.listar()]
        self.assertEqual(ids, ["OS-9001-2026", "OS-9002-2026"])
        self.assertEqual(self.caso.carregar("OS-9002-2026")["status"], "entregue")

    def test_novo_recusa_id_ja_existente_com_sufixo(self):
        criar_caso(self.casos, "OS-9003-2026-entregue", "OS-9003-2026", status="entregue")
        with self.assertRaises(FileExistsError):
            self.caso.novo(id_="OS-9003-2026")

    def test_cli_pasta_e_sincronizar(self):
        self.base.rename(self.ent)
        env = dict(os.environ, CPJ_WORKSPACE=str(self.ws), PYTHONUTF8="1")
        r = subprocess.run([sys.executable, str(SCRIPT), "pasta", self.id], env=env,
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(Path(r.stdout.strip()), self.ent)
        r = subprocess.run([sys.executable, str(SCRIPT), "sincronizar-pastas", "--simular"], env=env,
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(self.id, r.stdout)  # minuta numa pasta -entregue: deve voltar ao nome sem sufixo


RAIZ = Path(__file__).resolve().parents[4]
PLUGIN = Path(__file__).resolve().parents[2]


def rodar(args, env, cwd=None):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", **env}, cwd=cwd,
                          timeout=300)


class ConsumidoresPE01(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cpj-pe01c-")
        self.addCleanup(self.temp.cleanup)
        self.ws = Path(self.temp.name) / "ws"
        (self.ws / "modelos").mkdir(parents=True)
        self.casos = self.ws / "casos"
        self.casos.mkdir()

    def test_fila_os_ve_caso_entregue_e_nao_o_oferece(self):
        ordens = Path(self.temp.name) / "ordens"
        (ordens / "OS 9201-26 - entregue").mkdir(parents=True)
        d = criar_caso(self.casos, "OS-9201-2026-entregue", "OS-9201-2026", status="entregue")
        (d / "00-originais" / "autos.pdf").write_bytes(b"x")
        (d / "03-relatorios" / "RELATORIO-v01.docx").write_bytes(b"x")
        d2 = criar_caso(self.casos, "OS-9202-2026-entregue", "OS-9202-2026", status="entregue")  # só caso
        (d2 / "00-originais" / "autos.pdf").write_bytes(b"x")
        (d2 / "03-relatorios" / "RELATORIO-v01.docx").write_bytes(b"x")
        env = {"CPJ_PASTA_OS": str(ordens), "CPJ_WORKSPACES": str(self.ws)}
        r = rodar([RAIZ / "ferramentas" / "fila-os.py", "listar", "--json"], env)
        self.assertEqual(r.returncode, 0, r.stderr)
        itens = json.loads(r.stdout)
        self.assertEqual(set(itens), {"9201", "9202"})
        for num in ("9201", "9202"):
            self.assertEqual(len(itens[num]["casos"]), 1)
            self.assertTrue(itens[num]["casos"][0]["pasta"].endswith("-entregue"))
            self.assertEqual(itens[num]["situacao"], "com_relatorio")
        r = rodar([RAIZ / "ferramentas" / "fila-os.py", "proxima", "--agente", "PE01"], env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Nenhuma O.S. livre", r.stdout + r.stderr)

    def test_resolvedores_dos_scripts_seguem_o_mesmo_contrato(self):
        sys.path.insert(0, str(PLUGIN / "skills" / "relatorio-ip-fraude" / "scripts"))
        sys.path.insert(0, str(PLUGIN / "skills" / "pdf-autos-policiais" / "scripts"))
        self.addCleanup(sys.path.remove, str(PLUGIN / "skills" / "relatorio-ip-fraude" / "scripts"))
        self.addCleanup(sys.path.remove, str(PLUGIN / "skills" / "pdf-autos-policiais" / "scripts"))
        import conferir_minuta
        criar_caso(self.casos, "OS-9301-2026-entregue", "OS-9301-2026", status="entregue")
        criar_caso(self.casos, "OS-9302-2026", "OS-9302-2026")
        self.assertEqual(Path(conferir_minuta.pasta_caso(str(self.ws), "OS-9301-2026")),
                         self.casos / "OS-9301-2026-entregue")
        self.assertEqual(Path(conferir_minuta.pasta_caso(str(self.ws), "OS-9302-2026")), self.casos / "OS-9302-2026")
        r = rodar([PLUGIN / "skills" / "base-cpj" / "scripts" / "progresso.py", "OS-9301-2026", "50", "teste"],
                  {"CPJ_WORKSPACE": str(self.ws)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.casos / "OS-9301-2026-entregue" / "ia-progresso.json").is_file())
        self.assertFalse((self.casos / "OS-9301-2026").exists())

    def test_indexar_sincroniza_pastas_e_grava_id_no_rag(self):
        d = criar_caso(self.casos, "OS-9401-2026", "OS-9401-2026", status="entregue")  # baixa sem renomear
        (d / "01-extracao" / "doc").mkdir(parents=True)
        (d / "01-extracao" / "doc" / "transcricao.md").write_text("## Página 1\n\nTexto fictício.\n", encoding="utf-8")
        r = rodar([PLUGIN / "skills" / "base-cpj" / "scripts" / "indexar.py", "--sem-baixa"],
                  {"CPJ_WORKSPACE": str(self.ws)}, cwd=str(self.ws))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.casos / "OS-9401-2026-entregue").is_dir(), r.stdout)
        import sqlite3
        con = sqlite3.connect(self.ws / "rag" / "cpj.sqlite")
        self.addCleanup(con.close)
        casos_rag = {x for (x,) in con.execute("SELECT DISTINCT caso FROM docs WHERE caso IS NOT NULL")}
        self.assertEqual(casos_rag, {"OS-9401-2026"})
        base = json.loads((self.ws / "producao" / "base.json").read_text(encoding="utf-8"))
        self.assertIn("OS-9401-2026", json.dumps(base))


if __name__ == "__main__":
    unittest.main(verbosity=2)
