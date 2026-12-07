"""MQ11: transcrição visual com dupla leitura independente, pelo mesmo executor da análise; números comparados por script.
Somente executores falsos (nenhuma chamada paga), PDFs e PNGs fictícios em pasta temporária; nunca abre casos\\.
Uso: python teste_dupla_leitura_mq11.py"""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1]
SCRIPTS = APP.parent / "skills/pdf-autos-policiais/scripts"
EXTRAIR = SCRIPTS / "extrair.py"
DUPLA = SCRIPTS / "dupla_leitura.py"
sys.path.insert(0, str(SCRIPTS))
os.environ["CPJ_SEM_AUTO_INDEXAR"] = "1"
import dupla_leitura as D  # noqa: E402
import ocr_reforcado as R  # noqa: E402


def visual():
    spec = importlib.util.spec_from_file_location("visual_mq11", SCRIPTS / "transcrever_visual.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def png(cor=(255, 255, 255), tam=(300, 400)):
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", tam, cor).save(b, "PNG"); return b.getvalue()


A = ("Pagamento 146413687714\n| Total pago | BRL 59,93 |\n| Cupom | BRL 70,00 |\nCPF 123.456.789-09\n"
     "Data 15/02/2026 às 16:52:38\nConta 48684109219\nDocumento fictício sem dados reais do inquérito")


def executor_falso(*respostas, provedor="openai", modelo="ficticio"):
    chamadas = []

    def ex(dados):
        chamadas.append(dados)
        r = respostas[len(chamadas) - 1]
        if isinstance(r, Exception):
            raise r
        return {"texto": r, "provedor": provedor, "modelo": modelo}
    ex.chamadas = chamadas
    return ex


# ------------------------------------------------------------------------------------------ comparação por script
class ComparacaoDasLeituras(unittest.TestCase):
    def test_mesmos_numeros_em_formatos_diferentes_confirmam(self):
        b = A.replace("BRL 70,00", "BRL 70.00").replace("BRL 59,93", "R$ 59.93").replace("123.456.789-09", "12345678909")
        r = D.comparar_leituras(A, b)
        self.assertEqual(r["decisao"], "confirmada")
        self.assertEqual(r["texto"], A)
        self.assertEqual((r["numeros"]["divergentes"], r["numeros"]["so_a"], r["numeros"]["so_b"]), (0, 0, 0))

    def test_divergencia_vira_interrogacao_com_marca_e_nenhum_palpite_e_apresentado(self):
        b = A.replace("59,93", "59,98")
        r = D.comparar_leituras(A, b)
        self.assertEqual(r["decisao"], "divergente")
        self.assertIn("59,9? [dígito incerto]", r["texto"])
        for palpite in ("59,93", "59,98"):
            self.assertNotIn(palpite, r["texto"])
        self.assertEqual(r["numeros"]["divergentes"], 1)

    def test_numero_so_numa_leitura_nao_confirma(self):
        r = D.comparar_leituras(A, A.replace("Conta 48684109219\n", ""))
        self.assertEqual((r["decisao"], r["numeros"]["so_a"]), ("sem_confirmacao", 1))
        r2 = D.comparar_leituras(A.replace("Conta 48684109219\n", ""), A)
        self.assertEqual((r2["decisao"], r2["numeros"]["so_b"]), ("sem_confirmacao", 1))
        self.assertNotIn("48684109219", r2["texto"])        # número visto só pela 2ª leitura não entra no texto

    def test_incerteza_declarada_por_uma_das_leituras_nunca_confirma(self):
        com_incerto = A.replace("59,93", "59,9? [dígito incerto]")
        self.assertEqual(D.comparar_leituras(com_incerto, com_incerto)["decisao"], "sem_confirmacao")
        self.assertEqual(D.comparar_leituras(A + " [ilegível]", A)["decisao"], "sem_confirmacao")

    def test_textos_muito_diferentes_nao_confirmam(self):
        self.assertEqual(D.comparar_leituras(A, "Outro conteúdo qualquer sem relação com a página anterior de nenhum modo")["decisao"], "sem_confirmacao")

    def test_pagina_sem_numero_critico_confirma_por_texto_igual(self):
        t = "Termo de declarações fictício sem dados numéricos relevantes para a apuração"
        self.assertEqual(D.comparar_leituras(t, t)["decisao"], "confirmada")


# ------------------------------------------------------------------------------------------ duas chamadas independentes
class DuasChamadas(unittest.TestCase):
    def test_segunda_chamada_usa_outra_versao_da_imagem_do_mesmo_executor(self):
        ex = executor_falso(A, A)
        original = png(tam=(500, 700))
        r = D.ler_dupla(original, ex)
        self.assertEqual(len(ex.chamadas), 2)
        self.assertEqual(ex.chamadas[0], original)
        self.assertNotEqual(ex.chamadas[1], original)
        self.assertTrue(ex.chamadas[1].startswith(b"\x89PNG\r\n\x1a\n"))        # o executor exige PNG
        self.assertEqual((r["provedor"], r["modelo"], r["dupla"]["decisao"]), ("openai", "ficticio", "confirmada"))
        self.assertFalse(r["dupla"]["mesma_imagem"])

    def test_falha_na_segunda_chamada_propaga_e_nada_e_publicado_pela_primeira(self):
        ex = executor_falso(A, RuntimeError("Cancelado pela Central."))
        with self.assertRaisesRegex(RuntimeError, "Cancelado"):
            D.ler_dupla(png(), ex)
        self.assertEqual(len(ex.chamadas), 2)

    def test_executores_diferentes_entre_as_leituras_nao_confirmam(self):
        n = {"i": 0}

        def ex(dados):
            n["i"] += 1
            return {"texto": A, "provedor": "openai" if n["i"] == 1 else "anthropic", "modelo": "x"}
        r = D.ler_dupla(png(), ex)
        self.assertEqual(r["dupla"]["decisao"], "sem_confirmacao")
        self.assertTrue(r["dupla"]["executores_diferentes"])

    def test_resposta_vazia_e_recusada_como_no_fluxo_simples(self):
        with self.assertRaisesRegex(RuntimeError, "transcrição"):
            D.ler_dupla(png(), executor_falso("   ", A))


class MesmoExecutorDaAnalise(unittest.TestCase):
    PROVEDORES = {"openai": {"modelo": "m-o", "capacidades": {"text", "vision"}},
                  "deepseek": {"modelo": "m-d", "capacidades": {"text"}},
                  "anthropic": {"modelo": "m-a", "capacidades": {"text", "vision"}}}

    def test_devolve_o_executor_da_analise_se_ele_enxerga(self):
        self.assertEqual(D.escolher_executor({"provedor": "anthropic"}, self.PROVEDORES), ("anthropic", "m-a"))

    def test_nunca_troca_por_outro_provedor_quando_o_da_analise_nao_enxerga(self):
        self.assertIsNone(D.escolher_executor({"provedor": "deepseek"}, self.PROVEDORES))
        self.assertIsNone(D.escolher_executor({"provedor": "desconhecido"}, self.PROVEDORES))
        self.assertIsNone(D.escolher_executor(None, self.PROVEDORES))
        self.assertIsNone(D.escolher_executor({"provedor": "openai"}, {}))

    def test_modelo_da_analise_prevalece_se_informado(self):
        self.assertEqual(D.escolher_executor({"provedor": "openai", "modelo": "m-analise"}, self.PROVEDORES), ("openai", "m-analise"))


class AvisoAoOperador(unittest.TestCase):
    def test_lista_em_caixa_alta_sem_inventar_conteudo(self):
        t = D.aviso_operador([105, 106, 107, 109, 110], "sem executor de visão")
        self.assertEqual(t, t.upper())
        self.assertIn("105-107", t); self.assertIn("109-110", t)
        self.assertIn("SEM EXECUTOR DE VISÃO", t)
        self.assertIn("NENHUM DADO FOI COMPLETADO", t)
        self.assertEqual(D.aviso_operador([], "x"), "")

    def test_faixas(self):
        self.assertEqual(D.faixas([1, 2, 3, 5, 7, 8]), "1-3, 5, 7-8")


# ------------------------------------------------------------------------------------------ com extração e reincorporação
class Fluxo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-mq11-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        from PIL import Image
        self.pdf = self.base / "ficticio.pdf"
        imgs = [Image.new("RGB", (300, 400), "white") for _ in range(3)]
        imgs[0].save(self.pdf, save_all=True, append_images=imgs[1:])
        self.pasta = self.base / "casos/OS-777-2099/01-extracao/doc"
        self.args = [str(EXTRAIR), str(self.pdf), "--saida", str(self.pasta), "--ocr", "visao", "--sem-reaproveitar"]
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", *self.args], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])

    def estado(self):
        return json.loads((self.pasta / ".checkpoint" / "estado.json").read_text(encoding="utf-8"))

    def reincorporar(self):
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", *self.args], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout[r.stdout.find("{"):])

    def test_dupla_leitura_grava_confirmada_e_divergente_e_o_extrator_mantem_conferir_so_no_que_nao_confirmou(self):
        m = visual()
        self.assertEqual(D.paginas_fracas(self.pasta), [1, 2, 3])
        b_div = A.replace("59,93", "59,98")
        ex = executor_falso(A, A,            # página 1: confirmada
                            A, b_div,        # página 2: divergente
                            A, A.replace("Conta 48684109219\n", ""))   # página 3: número só numa leitura
        r = m.transcrever(self.pasta, ex, self.pdf, dupla=True)
        self.assertEqual(r["gravadas"], [1, 2, 3])
        self.assertEqual((r["dupla"]["confirmadas"], r["dupla"]["divergentes"], r["dupla"]["sem_confirmacao"]), ([1], [2], [3]))
        self.assertEqual(len(ex.chamadas), 6)
        t = self.pasta / "transcricoes_visuais"
        self.assertIn("dupla leitura: confirmada", (t / "p0001.md").read_text(encoding="utf-8"))
        self.assertIn("59,9? [dígito incerto]", (t / "p0002.md").read_text(encoding="utf-8"))
        # retomada: nada é reenviado (nenhuma chamada paga repetida)
        self.assertEqual(m.transcrever(self.pasta, executor_falso(), self.pdf, dupla=True)["gravadas"], [])
        rel = self.reincorporar()
        self.assertEqual(rel["pendentes_transcricao_visual"], [])
        self.assertEqual(rel["conferir_visualmente"], [2, 3])                       # só o que a dupla leitura não confirmou
        md = (self.pasta / "transcricao.md").read_text(encoding="utf-8")
        blocos = {int(n): b for n, b in zip(*[iter(__import__("re").split(r"(?m)^## Página (\d+)\s*$", md)[1:])] * 2)}
        self.assertNotIn("⚠ CONFERIR", blocos[1].split("-->")[0])
        for n in (2, 3):
            self.assertIn("⚠ CONFERIR", blocos[n].split("-->")[0])
        self.assertIn("59,9? [dígito incerto]", blocos[2])
        # e a marca sobrevive a uma nova passada pelo checkpoint
        self.assertEqual(self.reincorporar()["conferir_visualmente"], [2, 3])
        self.assertEqual(D.paginas_fracas(self.pasta), [2, 3])                       # confirmada sai da lista de páginas fracas

    def test_leitura_simples_continua_igual_e_sem_marca_de_dupla(self):
        m = visual()
        ex = executor_falso(A, A, A)
        r = m.transcrever(self.pasta, ex, self.pdf)
        self.assertEqual((r["gravadas"], len(ex.chamadas), "dupla" in r), ([1, 2, 3], 3, False))
        self.assertNotIn("dupla leitura", (self.pasta / "transcricoes_visuais/p0001.md").read_text(encoding="utf-8"))
        self.assertEqual(self.reincorporar()["conferir_visualmente"], [])           # comportamento anterior preservado

    def test_listar_em_caixa_alta_pelo_cli(self):
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(DUPLA), "listar", str(self.pasta), "--motivo", "sem executor de visão"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1-3", r.stdout); self.assertEqual(r.stdout, r.stdout.upper())
        self.assertIn("SEM EXECUTOR DE VISÃO", r.stdout)

    def test_cli_comparar_para_agente_de_sessao_grava_sem_sobrescrever(self):
        a, b = self.base / "a.md", self.base / "b.md"
        a.write_text(A, encoding="utf-8"); b.write_text(A.replace("59,93", "59,98"), encoding="utf-8")
        cmd = [sys.executable, "-B", "-X", "utf8", str(DUPLA), "comparar", str(self.pasta), "--pagina", "2", "--leitura-a", str(a),
               "--leitura-b", str(b), "--origem", "agente de analise (sessao)"]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("divergente", r.stdout)
        arq = self.pasta / "transcricoes_visuais/p0002.md"
        txt = arq.read_text(encoding="utf-8")
        self.assertIn("59,9? [dígito incerto]", txt); self.assertIn("dupla leitura: divergente", txt)
        self.assertIn("agente de analise (sessao)", txt)
        r2 = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(r2.returncode, 0)                                       # não sobrescreve transcrição existente
        self.assertEqual(arq.read_text(encoding="utf-8"), txt)
        self.assertEqual(subprocess.run(cmd[:7] + ["--pagina", "9"] + cmd[9:], capture_output=True, text=True, encoding="utf-8").returncode, 2)

    def test_cli_preparar_gera_versao_legivel_da_pagina(self):
        (self.pasta / "paginas_visao").mkdir(exist_ok=True)
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(DUPLA), "preparar", str(self.pasta), "--paginas", "1-2"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        for n in (1, 2):
            p = self.pasta / "paginas_visao" / "_2a-leitura" / f"p{n:04d}.png"
            self.assertTrue(p.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))


class VersaoLegivel(unittest.TestCase):
    def test_versao_legivel_e_png_valido_ampliado_e_diferente(self):
        from PIL import Image
        original = png(tam=(400, 250))
        nova = D.versao_legivel(original)
        a, b = Image.open(io.BytesIO(original)), Image.open(io.BytesIO(nova))
        self.assertNotEqual(nova, original)
        self.assertGreaterEqual(max(b.size), max(a.size))

    def test_numero_com_ponto_decimal_de_planilha_e_critico(self):
        self.assertEqual([n["tipo"] for n in R.numeros_criticos("VALOR 299.8 e 151.63 em 2026-02-15T17:15:47")], ["valor_ponto", "valor_ponto", "data"])
        tipos = [n["tipo"] for n in R.numeros_criticos("IP 192.0.2.10, versão 1.2.3, milhar 1.299, 12.5% e 05.10.2026")]
        self.assertNotIn("valor_ponto", tipos)
        self.assertEqual(tipos, ["ip", "data"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
