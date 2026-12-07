#!/usr/bin/env python3
"""PQ01: todo campo da aba Pesquisa (pessoas) devolve o que consta dos autos indexados.

Antes, o modo Pessoas só lia a tabela `pessoas` (pessoas.csv e bases de consulta); nome que só
aparecia em extrato, depoimento ou BO voltava "Nenhum resultado". Dados exclusivamente fictícios.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / "plugin/investigacao-cpj/skills/base-cpj/scripts"
APP = ROOT / "plugin/investigacao-cpj/app"

TRANSCRICAO = """## Página 3
Fls. 21
08/01/2099 23:00 CREDITO - PIX-BRENDA FICTICIA SOARES - CPF 000.000.001-91 valor 50,00

## Página 7
Fls. 25
Termo de declarações de JOANA FICTÍCIA DE ALMEIDA, filha de MARIA ACÁCIA FICTÍCIA e de PEDRO FICTÍCIO,
residente na Rua das Acácias Fictícias, 100, telefone (18) 99777-1122, RG 11.222.333-4,
sócia da empresa PADARIA FICTÍCIA LTDA, CNPJ 11.222.333/0001-81, veículo placa ABC1D23 e placa antiga XYZ-9876.
Processo 1500000-11.2099.8.26.0482, BO AB1234/2099. Objeto: celular furtado na Praça Fictícia.

## Página 9
Fls. 27
Certidão de JOSE DA ROCHA FICTÍCIO. Veículo de placa def 5g67 e outro de placa ghi1j23 apreendidos. Empresa de CNPJ 11.222.333/0001-81 citada.
Endereço da testemunha: Rua Fictícia, nº 1234.
"""

# campo do formulário -> valor digitado pelo operador (formas diferentes das gravadas nos autos)
CAMPOS = {
    "nome": "brenda",                       # só existe no extrato, sem pessoas.csv
    "mae": "maria acacia",                  # sem acento
    "pai": "pedro ficticio",
    "endereco": "rua das acacias",
    "empresa": "padaria ficticia",
    "texto": "celular furtado",
    "objeto": "celular",
    "local": "praca ficticia",
    "data": "08/01/2099",
    "processo": "1500000-11.2099.8.26.0482",
    "bo": "AB1234/2099",
    "placa": "abc-1d23",
    "cpf": "00000000191",                   # sem pontuação; nos autos está formatado
    "telefone": "18997771122",              # sem máscara
    "cnpj": "11222333000181",
    "rg": "11.222.333-4",
}


def _indexar(ws):
    env = dict(os.environ, CPJ_WORKSPACE=str(ws), CPJ_SEM_AGENTE_EMBUTIDO="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-B", str(BASE / "indexar.py"), "--sem-baixa"], cwd=ws, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)


class PesquisaCamposPQ01(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="cpj-pq01-")
        cls.ws = Path(cls.temp.name)
        cls.env_antigo = {k: os.environ.get(k) for k in ("CPJ_WORKSPACE", "CPJ_SEM_AGENTE_EMBUTIDO", "CPJ_WORKSPACES")}
        os.environ.update(CPJ_WORKSPACE=str(cls.ws), CPJ_SEM_AGENTE_EMBUTIDO="1")
        os.environ.pop("CPJ_WORKSPACES", None)
        (cls.ws / "modelos").mkdir()
        caso = cls.ws / "casos" / "OS-9901-2099"
        doc = caso / "01-extracao" / "autos-ficticios"
        doc.mkdir(parents=True)
        for sub in ("00-originais", "02-analise", "03-relatorios"):
            (caso / sub).mkdir()
        (doc / "transcricao.md").write_text(TRANSCRICAO, encoding="utf-8")
        (caso / "caso.json").write_text(json.dumps({"id": caso.name, "ordem_servico": "9901/2099", "status": "analisado",
                                                    "datas": {}, "ip": {}, "relatorios": []}), encoding="utf-8")
        _indexar(cls.ws)
        sys.path.insert(0, str(BASE))
        sys.path.insert(0, str(APP))
        import servidor
        cls.s = servidor
        assert Path(servidor.WS).resolve() == cls.ws.resolve(), "Teste requer processo isolado"
        servidor.app.config.update(TESTING=True)
        servidor.auth.salvar_usuario("pq01_ficticio", "Operador fictício", "investigador", "Ficticia123")
        cls.R = servidor.R

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
        for k, v in cls.env_antigo.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def setUp(self):
        self.client = self.s.app.test_client()
        r = self.client.post("/api/entrar", json={"login": "pq01_ficticio", "senha": "Ficticia123"}, headers={"X-CPJ": "1"})
        self.assertEqual(r.status_code, 200)

    def pesquisar(self, **campos):
        r = self.client.get("/api/pesquisa/pessoas", query_string=campos, headers={"X-CPJ": "1"})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()

    def test_pre_condicao_sem_registro_qualificado(self):
        ps, _ = self.R.pesquisa_relacional({"nome": "brenda"})
        self.assertEqual(ps, [], "o cenário exige nome ausente de pessoas.csv")

    def test_todo_campo_devolve_o_que_consta_dos_autos(self):
        for campo, valor in CAMPOS.items():
            with self.subTest(campo=campo):
                j = self.pesquisar(**{campo: valor})
                achados = j.get("trechos", []) + j.get("ocorrencias", [])
                self.assertTrue(achados, f"{campo}={valor!r} devolveu vazio: {j}")
                self.assertTrue(all(a["caso"] == "OS-9901-2099" for a in achados))
                self.assertNotEqual(j.get("aviso"), "Nenhum resultado.")

    def test_trecho_traz_localizador_e_marcacao(self):
        j = self.pesquisar(nome="brenda")
        t = j["trechos"][0]
        self.assertEqual((t["caso"], t["pagina"], t["fls"]), ("OS-9901-2099", 3, "21"))
        self.assertIn("BRENDA", t["trecho"])
        i, f = t["marcas"][0]
        self.assertEqual(t["trecho"][i:f].lower(), "brenda")

    def test_campos_combinados_restringem_ao_mesmo_trecho(self):
        j = self.pesquisar(nome="joana", mae="maria acacia")
        self.assertEqual([t["pagina"] for t in j["trechos"]], [7])

    def test_identificador_por_entidade(self):
        j = self.pesquisar(cpf="000.000.001-91")
        self.assertTrue(any(o["tipo"] == "CPF" and o["pagina"] == 3 for o in j["ocorrencias"]), j)
        j = self.pesquisar(placa="ABC1D23")
        self.assertTrue(any(o["tipo"] == "PLACA" for o in j["ocorrencias"]), j)
        for placa in ("XYZ9876", "xyz-9876"):  # gravada com hífen nos autos; o FTS a lê em dois tokens
            with self.subTest(placa=placa):
                j = self.pesquisar(placa=placa)
                self.assertTrue(any(o["tipo"] == "PLACA" for o in j["ocorrencias"]), j)

    def test_origem_so_consulta_nao_mistura_autos(self):
        j = self.pesquisar(nome="brenda", origem="consulta")
        self.assertEqual((j["pessoas"], j["trechos"], j["ocorrencias"]), ([], [], []))
        self.assertEqual(j["aviso"], "Nenhum resultado.")

    def test_termo_inexistente_continua_sem_resultado(self):
        j = self.pesquisar(nome="xyzinexistente")
        self.assertEqual((j["pessoas"], j["trechos"], j["ocorrencias"]), ([], [], []))
        self.assertEqual(j["aviso"], "Nenhum resultado.")

    def test_caracteres_de_fts_nao_quebram(self):
        for valor in ('"', "brenda OR", "a*", "(", "-", "NEAR(", "brenda:"):
            with self.subTest(valor=valor):
                self.pesquisar(nome=valor)

    def test_situacao_de_mandado_isolada_nao_consulta_autos(self):
        j = self.pesquisar(mandado_estado="confirmado")
        self.assertEqual(j["trechos"], [])

    # ---- revisão independente do PQ01: sem recuo para OR, filtros respeitados, grafias variantes
    def assertSemTrechos(self, **campos):
        j = self.pesquisar(**campos)
        self.assertEqual(j["trechos"], [], f"{campos} trouxe trechos indevidos: {[t['pagina'] for t in j['trechos']]}")
        return j

    def assertPaginas(self, paginas, **campos):
        j = self.pesquisar(**campos)
        self.assertEqual(sorted({t["pagina"] for t in j["trechos"]}), paginas, f"{campos}: {j}")
        return j

    def test_termo_ausente_nao_recua_para_ou(self):
        self.assertSemTrechos(nome="joana xyzinexistente")
        self.assertSemTrechos(nome="joana", mae="xyzinexistente")
        self.assertSemTrechos(nome="jose da xyzinexistente")
        j = self.pesquisar(nome="joana xyzinexistente")
        self.assertEqual(j["aviso"], "Nenhum resultado.")

    def test_identificador_combinado_restringe_trechos(self):
        self.assertPaginas([7], nome="joana", cpf="")  # controle
        self.assertSemTrechos(nome="joana", cpf="00000000191")       # CPF é de outra pessoa (pág. 3)
        self.assertPaginas([3], nome="brenda", cpf="00000000191")
        self.assertPaginas([7], nome="joana", telefone="18997771122")
        self.assertPaginas([7], nome="joana", cnpj="11222333000181")
        self.assertPaginas([7, 9], cnpj="11222333000181")
        self.assertPaginas([7], nome="joana", placa="xyz9876")

    def test_situacao_de_mandado_combinada_suprime_trechos_com_aviso(self):
        j = self.assertSemTrechos(nome="joana", mandado="1")
        self.assertIn("mandado", (j.get("aviso_trechos") or "").lower())

    def test_grafias_variantes_dos_identificadores(self):
        self.assertPaginas([7], rg="112223334")
        self.assertPaginas([7], processo="15000001120998260482")
        self.assertPaginas([3], cpf="00000000191")
        self.assertPaginas([7], telefone="(18) 99777-1122")
        self.assertPaginas([7], telefone="997771122")
        self.assertPaginas([7], placa="XYZ9876")
        self.assertPaginas([9], placa="DEF5G67")
        self.assertPaginas([9], placa="GHI-1J23")
        self.assertPaginas([3], data="8/1/2099")

    def test_palavra_parcial_do_nome(self):
        self.assertPaginas([3], nome="bren")
        self.assertPaginas([7], nome="joana fict")      # prefixo só na palavra em digitação (a última)
        self.assertSemTrechos(nome="joan ficticia")     # palavra já completa casa exata
        self.assertPaginas([7], nome="joana _")         # "_" é separador no FTS: não pode anular a busca

    def test_texto_frase_curta_com_formato_de_placa(self):
        j = self.buscar_texto("Rua 1234")
        self.assertIn(9, [t["pagina"] for t in j["trechos"]], j)

    def test_origem_consulta_nao_traz_ocorrencias_dos_autos(self):
        for campo, valor in (("cpf", "00000000191"), ("placa", "ABC1D23")):
            with self.subTest(campo=campo):
                j = self.pesquisar(**{campo: valor, "origem": "consulta"})
                self.assertEqual((j["pessoas"], j["trechos"], j["ocorrencias"]), ([], [], []))

    # ---- modo "Texto nos documentos" (/api/busca), auditoria do PQ01
    def buscar_texto(self, q, **extra):
        r = self.client.get("/api/busca", query_string={"q": q, **extra}, headers={"X-CPJ": "1"})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()

    def test_texto_identificador_em_qualquer_grafia(self):
        for q, pagina in (("00000000191", 3), ("000.000.001-91", 3), ("18997771122", 7), ("(18) 99777-1122", 7),
                          ("11222333000181", 7), ("xyz9876", 7), ("XYZ-9876", 7), ("GHI-1J23", 9)):
            with self.subTest(q=q):
                j = self.buscar_texto(q)
                self.assertIn(pagina, [t["pagina"] for t in j["trechos"]], j)

    def test_texto_placa_localiza_entidade(self):
        for q in ("XYZ9876", "xyz-9876", "abc1d23"):
            with self.subTest(q=q):
                self.assertTrue(any(e["tipo"] == "PLACA" for e in self.buscar_texto(q)["entidades"]), q)

    def test_texto_entidades_limitadas_com_aviso(self):
        from unittest.mock import patch
        import rotas.consulta as rc
        with patch.object(rc, "LIMITE_ENTIDADES_BUSCA", 1):
            j = self.buscar_texto("11222333000181")
        self.assertEqual(len(j["entidades"]), 1)
        self.assertTrue(j["entidades_truncado"])
        self.assertFalse(self.buscar_texto("11222333000181")["entidades_truncado"])

    def test_falha_do_indice_textual_preserva_registros(self):
        from unittest.mock import patch
        with patch.object(self.R, "trechos_pesquisa", side_effect=ValueError("Consulta inválida: teste")):
            j = self.pesquisar(nome="brenda")
        self.assertEqual(j["trechos"], [])
        self.assertIn("indisponível", j.get("aviso_trechos") or "")


if __name__ == "__main__":
    unittest.main()
