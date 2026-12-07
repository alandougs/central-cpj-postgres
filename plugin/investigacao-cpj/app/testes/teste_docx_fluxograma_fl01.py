"""FL01 (regra 25) — lacunas do bloqueio de fluxograma no gerar_docx.py apontadas na revisão independente.

M6a: --fluxograma apontando para PNG inexistente não pode virar "injetado" (título órfão, DOCX sem figura).
M6b: CSV gravado em cp1252 (Excel ANSI) não pode passar em silêncio: pede UTF-8.
B1:  figura própria de fluxo embutida na minuta conta como fluxograma, mesmo com --sem-fluxograma.

Somente dados fictícios, em pastas temporárias. Nenhum caso real é lido ou escrito.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
GERADOR = ROOT / "plugin/investigacao-cpj/skills/relatorio-ip-fraude/scripts/gerar_docx.py"

CSV_OK = (
    "seq;data;hora;valor;origem_titular;destino_titular;origem_banco;destino_banco;camada;categoria_vinculo;fonte_pag;fls;observacoes\n"
    "1;01/01/2026;10:00;500.00;VÍTIMA FICTÍCIA;RECEBEDOR UM;BANCO A;BANCO B;1;documentado;5;5;Saída por PIX.\n"
    "2;01/01/2026;10:10;499.99;RECEBEDOR UM;RECEBEDOR DOIS;BANCO B;BANCO C;2;documentado;6;6;Repasse da parcela da vítima.\n"
)
TITULO_AUTO = "Fluxograma do Caminho do Dinheiro"
DISPENSA = "fluxograma_dispensa: figura entregue em anexo separado pelo investigador\n"


def imagens(docx_path):
    """Bytes de todas as imagens do corpo do DOCX."""
    d = Document(docx_path)
    return [r.target_part.blob for r in d.part.rels.values() if r.reltype.endswith("/image")]


class TesteIntegracao(unittest.TestCase):
    """gerar_docx.py em workspace temporário."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-fl01-docx-")
        self.addCleanup(self.tmp.cleanup)
        self.ws = Path(self.tmp.name)
        self.caso = self.ws / "casos/OS-FAKE-2026"
        self.rel = self.caso / "03-relatorios"
        self.rel.mkdir(parents=True)
        (self.caso / "02-analise").mkdir()
        self.csv = self.caso / "02-analise/fluxo-financeiro.csv"
        self.modelo = self.ws / "modelos/MODELO RELATORIO DE INVESTIGACAO - CPJ 2026.docx"
        self.modelo.parent.mkdir()
        assinatura = self.ws / "assinatura.png"
        Image.new("RGB", (60, 20), "red").save(assinatura)
        d = Document()
        for s, g in (("RESUMO DOS FATOS", "{Resumir}"), ("DILIGÊNCIAS REALIZADAS", "{Elencar}"), ("CONCLUSÃO", "{breve descrição}")):
            d.add_paragraph(s)
            d.add_paragraph(g)
        d.add_picture(str(assinatura))
        d.save(self.modelo)
        self.env = {**os.environ, "CPJ_WORKSPACE": str(self.ws), "PYTHONUTF8": "1", "CPJ_SEM_AUTO_INDEXAR": "1",
                    "PYTHONDONTWRITEBYTECODE": "1"}
        self.env.pop("CPJ_WORKSPACES", None)

    def minuta(self, extra_cab="", diligencias="Análise fictícia."):
        p = self.rel / "minuta-v01.md"
        p.write_text("---\nordem_servico: FAKE/2026\nreferencia: IPe nº 1 / Processo nº 2\n" + extra_cab +
                     "---\n## RESUMO DOS FATOS\nRelato fictício.\n## DILIGÊNCIAS REALIZADAS\n" + diligencias +
                     "\n## CONCLUSÃO\nConclusão fictícia.\n", encoding="utf-8")
        return p

    def gerar(self, minuta, *opcoes):
        saida = self.rel / "saida.docx"
        p = subprocess.run([sys.executable, str(GERADOR), str(minuta), "--saida", str(saida), "--modelo", str(self.modelo), *opcoes],
                           cwd=self.ws, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        return p, saida

    def png(self, nome, cor="blue"):
        caminho = self.rel / nome
        Image.new("RGB", (240, 120), cor).save(caminho)
        return caminho

    # M6a ------------------------------------------------------------------------------------------------
    def test_png_inexistente_com_csv_ok_nao_gera_docx(self):
        self.csv.write_text(CSV_OK, encoding="utf-8-sig")
        inexistente = self.ws / "nao-existe-fluxo.png"
        p, saida = self.gerar(self.minuta(), "--fluxograma", str(inexistente))
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("FLUXOGRAMA AUSENTE", p.stderr)
        self.assertIn("nao-existe-fluxo.png", p.stderr)
        self.assertIn("não existe", p.stderr)
        self.assertFalse(saida.exists())

    def test_png_inexistente_com_dispensa_nao_deixa_titulo_orfao(self):
        self.csv.write_text(CSV_OK, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta(DISPENSA), "--fluxograma", str(self.ws / "nao-existe-fluxo.png"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        texto = "\n".join(x.text for x in Document(saida).paragraphs)
        self.assertNotIn(TITULO_AUTO, texto)

    # M6b ------------------------------------------------------------------------------------------------
    def test_csv_cp1252_nao_gera_docx_e_pede_utf8(self):
        self.csv.write_bytes(CSV_OK.encode("cp1252"))
        p, saida = self.gerar(self.minuta())
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("ilegível", p.stderr)
        self.assertIn("UTF-8", p.stderr)
        self.assertFalse(saida.exists())

    def test_csv_cp1252_com_dispensa_gera_docx(self):
        self.csv.write_bytes(CSV_OK.encode("cp1252"))
        p, saida = self.gerar(self.minuta(DISPENSA))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(saida.exists())

    # B1 -------------------------------------------------------------------------------------------------
    def test_figura_propria_de_fluxo_na_minuta_com_sem_fluxograma_gera_docx(self):
        self.csv.write_text(CSV_OK, encoding="utf-8-sig")
        for legenda, arquivo in (("Figura 2 — FLUXOGRAMA do dinheiro", "figura-caso.png"),
                                 ("Figura 2 — Caminho dos valores", "Diagrama-Fluxo.png")):
            with self.subTest(legenda=legenda, arquivo=arquivo):
                png = self.png(arquivo)
                p, saida = self.gerar(self.minuta(diligencias=f"Análise fictícia.\n\n![{legenda}]({arquivo})"),
                                      "--sem-fluxograma")
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertIn(png.read_bytes(), imagens(saida))
                saida.unlink()
                png.unlink()

    def test_figura_de_fluxo_que_nao_entrou_continua_barrada(self):
        self.csv.write_text(CSV_OK, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta(diligencias="Análise fictícia.\n\n![Fluxograma do caso](sumiu-fluxo.png)"),
                              "--sem-fluxograma")
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("FLUXOGRAMA AUSENTE", p.stderr)
        self.assertIn("--fluxograma <png>", p.stderr)
        self.assertFalse(saida.exists())

    def test_mensagem_de_ausencia_traz_dica_do_png(self):
        self.csv.write_text(CSV_OK, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta(), "--sem-fluxograma")
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("FLUXOGRAMA AUSENTE", p.stderr)
        self.assertIn("--fluxograma <png>", p.stderr)
        self.assertFalse(saida.exists())

    # Controle -------------------------------------------------------------------------------------------
    def test_controle_csv_ok_padrao_gera_docx_com_figura(self):
        self.csv.write_text(CSV_OK, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta())
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("Aviso ao gerar fluxograma", p.stderr)
        self.assertIn(TITULO_AUTO, "\n".join(x.text for x in Document(saida).paragraphs))
        png = self.rel / "FLUXO-FINANCEIRO-OS-FAKE-2026.png"
        self.assertTrue(png.exists())
        self.assertIn(png.read_bytes(), imagens(saida))


if __name__ == "__main__":
    unittest.main()
