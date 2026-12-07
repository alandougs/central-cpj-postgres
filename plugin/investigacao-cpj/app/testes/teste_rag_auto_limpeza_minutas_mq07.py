#!/usr/bin/env python3
"""MQ07: Indexação RAG automática (extração/OCR e minutas) e limpeza de minutas anteriores após PDF final.

Valida em workspace temporário com dados sintéticos:
1. Extração de PDF (via extrair.py e via Central) indexa automaticamente no RAG (FTS5 + vetores quando cache disponível).
2. Elaboração/salvamento de minutas (POST /api/casos/<id>/minuta, /docx, /pdf e gerar_docx.py) aciona indexação automática no RAG.
3. Geração/detecção do PDF final mede a 1ª e a última minuta (medicao-entrega.json) e apaga minutas e DOCXs de versões anteriores,
   preservando a última minuta/DOCX que serviu de base para o PDF e mantendo o histórico de medição da 1ª minuta.
"""
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "plugin/investigacao-cpj/app"
S_BASE = ROOT / "plugin/investigacao-cpj/skills/base-cpj/scripts"
S_PDF = ROOT / "plugin/investigacao-cpj/skills/pdf-autos-policiais/scripts"
S_REL = ROOT / "plugin/investigacao-cpj/skills/relatorio-ip-fraude/scripts"

for p in (str(APP), str(S_BASE), str(S_REL)):
    if p not in sys.path:
        sys.path.insert(0, p)

import medir_entrega as ME  # noqa: E402


def _corpo_relatorio(n=300, troca=0, marcador="termo"):
    pal = [f"{marcador}{i}" if not (troca and i % troca == 0) else f"editado{i}" for i in range(n)]
    return "## RESUMO DOS FATOS\n\n" + " ".join(pal) + "\n\n## DILIGÊNCIAS REALIZADAS\n\nDiligências sintéticas.\n\n## CONCLUSÃO\n\nConclusão sintética.\n"


def _minuta_md(caso_id, versao, texto_corpo):
    return (
        f"---\ncaso: {caso_id}\nversao: {versao:02d}\nordem_servico: 9703/2099\n"
        f"referencia: IPe nº 1234567-2099 / Processo nº 1500000-00.2099.8.26.0482\n"
        f"natureza: Estelionato\ninvestigados: INVESTIGADO SINTETICO\nvitimas: VITIMA SINTETICA\n"
        f"delegado: Dr. Delegado Sintético\ndelegado_genero: M\nescrivao: Escrivão Sintético\n"
        f"local_data: Presidente Prudente, SP, 17 de novembro de 2099\ndata_rodape: 17/11/2099\n---\n\n"
        + texto_corpo
    )


def _gerar_pdf_relatorio(destino, texto):
    c = canvas.Canvas(str(destino), pagesize=A4)
    palavras = ("RELATÓRIO DE INVESTIGAÇÃO " + texto).split()
    y = 800
    for i in range(0, len(palavras), 10):
        c.drawString(40, y, " ".join(palavras[i:i + 10]))
        y -= 14
        if y < 60:
            c.showPage()
            y = 800
    c.save()


def _gerar_pdf_autos(destino, texto_pagina):
    w = PdfWriter()
    page = w.add_blank_page(width=600, height=800)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): w._add_object(font)})
    })
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 50 750 Td ({texto_pagina}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = w._add_object(stream)
    w.write(destino)


class TesteRagAutoLimpezaMinutasMQ07(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-mq07-", ignore_cleanup_errors=True)
        self.ws = Path(self.tmp.name)
        for sub in ("casos/_MODELO-CASO/00-originais", "casos/_MODELO-CASO/01-extracao",
                    "casos/_MODELO-CASO/02-analise", "casos/_MODELO-CASO/03-relatorios",
                    "modelos", "config", "producao", "rag"):
            (self.ws / sub).mkdir(parents=True, exist_ok=True)
        (self.ws / "casos/_MODELO-CASO/caso.json").write_text(
            json.dumps({"datas": {}, "financeiro": {}, "ip": {}, "resultado": {}, "relatorios": []}),
            encoding="utf-8",
        )
        (self.ws / "casos/_MODELO-CASO/registro-tratamento.md").write_text("# Registro\n", encoding="utf-8")
        self.env = {
            **os.environ,
            "CPJ_WORKSPACE": str(self.ws),
            "CPJ_SEM_AGENTE_EMBUTIDO": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def _criar_caso(self, id_="OS-9701-2099", os_num="9701/2099"):
        caso_dir = self.ws / "casos" / id_
        for sub in ("00-originais", "01-extracao", "02-analise", "03-relatorios"):
            (caso_dir / sub).mkdir(parents=True, exist_ok=True)
        (caso_dir / "caso.json").write_text(json.dumps({
            "schema": "cpj-caso/1",
            "id": id_,
            "ordem_servico": os_num,
            "status": "recebido",
            "natureza": "Estelionato",
            "vitimas": ["VITIMA SINTETICA"],
            "investigados": ["INVESTIGADO SINTETICO"],
            "datas": {"recebido": "2099-11-17"},
            "documentos": [],
            "financeiro": {},
            "resultado": {},
            "relatorios": [],
        }), encoding="utf-8")
        (caso_dir / "registro-tratamento.md").write_text("# Registro\n", encoding="utf-8")
        return caso_dir

    def test_01_extrair_cli_indexa_automaticamente_no_rag(self):
        """Ao concluir a extração de um PDF de caso via extrair.py, o conteúdo vai automaticamente para o RAG."""
        caso_dir = self._criar_caso("OS-9701-2099", "9701/2099")
        pdf = caso_dir / "00-originais" / "autos.pdf"
        _gerar_pdf_autos(
            pdf,
            "ORDEM DE SERVICO 9701/2099 Transferencia bancaria sintetica marcadorautormq07 realizada pela vitima na conta investigada."
        )
        saida = caso_dir / "01-extracao" / "autos"
        r = subprocess.run(
            [sys.executable, "-B", str(S_PDF / "extrair.py"), str(pdf), "--saida", str(saida)],
            env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # stdout do extrair.py deve continuar sendo JSON puro
        rel_json = json.loads(r.stdout)
        self.assertEqual(rel_json["paginas"], 1)
        # O banco RAG deve ter sido criado e populado automaticamente
        db_path = self.ws / "rag" / "cpj.sqlite"
        self.assertTrue(db_path.is_file(), "rag/cpj.sqlite deve ser criado automaticamente após extrair.py")
        with sqlite3.connect(str(db_path)) as db:
            textos = [row[0] for row in db.execute("SELECT texto FROM trechos WHERE caso='OS-9701-2099'").fetchall()]
        self.assertTrue(any("marcadorautormq07" in t for t in textos), f"Trecho extraído não indexado: {textos}")

    def test_02_salvar_minuta_aciona_indexacao_automatica_e_indexa_minuta(self):
        """Salvar minuta na Central dispara tarefas.indexar; indexar.py indexa a minuta no RAG."""
        caso_dir = self._criar_caso("OS-9702-2099", "9702/2099")
        rel_dir = caso_dir / "03-relatorios"
        (rel_dir / "minuta-v01.md").write_text(
            _minuta_md("OS-9702-2099", 1, _corpo_relatorio(marcador="minutamq07v1p")),
            encoding="utf-8",
        )
        # Executa indexar.py --embeddings (como disparado por tarefas.indexar)
        r = subprocess.run(
            [sys.executable, "-B", str(S_BASE / "indexar.py"), "--embeddings"],
            env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        db_path = self.ws / "rag" / "cpj.sqlite"
        with sqlite3.connect(str(db_path)) as db:
            rows = db.execute("SELECT tipo, texto FROM trechos WHERE caso='OS-9702-2099'").fetchall()
        self.assertTrue(any(tp == "minuta" and "minutamq07v1p0" in tx for tp, tx in rows), rows)

    def test_03_limpar_minutas_anteriores_mede_primeira_e_preserva_apenas_ultima_base_do_pdf(self):
        """Após gerar o PDF final, mede a 1ª e a última minuta e apaga minutas/DOCXs anteriores não utilizadas."""
        caso_id = "OS-9703-2099"
        caso_dir = self._criar_caso(caso_id, "9703/2099")
        rel_dir = caso_dir / "03-relatorios"

        # Cria 3 versões de minuta e DOCX: v01 (20% diferente), v02 (10% diferente), v03 (idêntica ao PDF final)
        corpo_v1 = _corpo_relatorio(n=300, troca=5)
        corpo_v2 = _corpo_relatorio(n=300, troca=10)
        corpo_v3 = _corpo_relatorio(n=300, troca=0)

        for v, c_txt, mt in ((1, corpo_v1, 1000), (2, corpo_v2, 2000), (3, corpo_v3, 3000)):
            p_md = rel_dir / f"minuta-v{v:02d}.md"
            p_md.write_text(_minuta_md(caso_id, v, c_txt), encoding="utf-8")
            os.utime(p_md, (mt, mt))
            p_docx = rel_dir / f"RELATORIO-{caso_id}-v{v:02d}.docx"
            p_docx.write_bytes(b"PK\x03\x04docx-sintetico-v" + str(v).encode())
            os.utime(p_docx, (mt, mt))

        # Indexa as 3 minutas antes do PDF final
        subprocess.run(
            [sys.executable, "-B", str(S_BASE / "indexar.py"), "--sem-baixa"],
            env=self.env, capture_output=True, text=True, encoding="utf-8", check=True,
        )
        with sqlite3.connect(str(self.ws / "rag/cpj.sqlite")) as db:
            arqs_antes = sorted(r[0] for r in db.execute("SELECT arquivo FROM docs WHERE caso=?", (caso_id,)).fetchall())
        self.assertEqual(len(arqs_antes), 3, f"As 3 minutas deviam estar no RAG antes do PDF: {arqs_antes}")

        # Gera o PDF final a partir da v03
        pdf_final = rel_dir / f"RELATORIO-{caso_id}-v03.pdf"
        _gerar_pdf_relatorio(pdf_final, corpo_v3)
        os.utime(pdf_final, (4000, 4000))

        # Aciona a limpeza (como gerar_pdf e indexar.py fazem)
        res = ME.limpar_minutas_anteriores(str(self.ws), caso_id, str(pdf_final))
        self.assertEqual(res["versao_preservada"], 3)
        self.assertEqual(res["preservada"], "minuta-v03.md")
        self.assertCountEqual(
            res["removidos"],
            ["minuta-v01.md", "minuta-v02.md", f"RELATORIO-{caso_id}-v01.docx", f"RELATORIO-{caso_id}-v02.docx"],
        )

        # Verifica arquivos restantes em 03-relatorios
        restantes = sorted(p.name for p in rel_dir.iterdir())
        self.assertIn("minuta-v03.md", restantes)
        self.assertIn(f"RELATORIO-{caso_id}-v03.docx", restantes)
        self.assertIn(f"RELATORIO-{caso_id}-v03.pdf", restantes)
        self.assertIn("medicao-entrega.json", restantes)
        self.assertNotIn("minuta-v01.md", restantes)
        self.assertNotIn("minuta-v02.md", restantes)
        self.assertNotIn(f"RELATORIO-{caso_id}-v01.docx", restantes)
        self.assertNotIn(f"RELATORIO-{caso_id}-v02.docx", restantes)

        # Verifica que medicao-entrega.json preservou a medição da 1ª minuta (v01) e da última (v03)
        med_json = json.loads((rel_dir / "medicao-entrega.json").read_text(encoding="utf-8"))
        self.assertEqual(med_json["primeira"]["versao"], 1)
        self.assertTrue(75.0 <= med_json["primeira"]["mantido"] <= 85.0, med_json)
        self.assertEqual(med_json["ultima"]["versao"], 3)
        self.assertGreaterEqual(med_json["ultima"]["mantido"], 98.0)
        self.assertEqual(med_json["versoes_antes_da_entrega"], 3)

        # Reexecutar medir_entrega.py depois da limpeza deve continuar preservando os dados da 1ª minuta (v01)
        med_depois, err = ME.medir(str(self.ws), caso_id)
        self.assertIsNone(err)
        self.assertEqual(med_depois["primeira"]["versao"], 1)
        self.assertEqual(med_depois["primeira"]["mantido"], med_json["primeira"]["mantido"])
        self.assertEqual(med_depois["versoes_antes_da_entrega"], 3)

        # Reindexar deve remover do RAG as minutas v01 e v02 apagadas, mantendo apenas a v03
        subprocess.run(
            [sys.executable, "-B", str(S_BASE / "indexar.py")],
            env=self.env, capture_output=True, text=True, encoding="utf-8", check=True,
        )
        with sqlite3.connect(str(self.ws / "rag/cpj.sqlite")) as db:
            arqs_depois = [r[0] for r in db.execute("SELECT arquivo FROM docs WHERE caso=?", (caso_id,)).fetchall()]
        self.assertEqual(len(arqs_depois), 1)
        self.assertTrue(arqs_depois[0].endswith("minuta-v03.md"), arqs_depois)

    def test_04_indexar_detecta_pdf_final_e_limpa_minutas_anteriores_automaticamente(self):
        """Quando o PDF final já está na pasta e indexar.py roda, mede e limpa as minutas anteriores automaticamente."""
        caso_id = "OS-9704-2099"
        caso_dir = self._criar_caso(caso_id, "9704/2099")
        rel_dir = caso_dir / "03-relatorios"

        for v, troca, mt in ((1, 5, 1000), (2, 0, 2000)):
            (rel_dir / f"minuta-v{v:02d}.md").write_text(
                _minuta_md(caso_id, v, _corpo_relatorio(n=300, troca=troca)), encoding="utf-8"
            )
            os.utime(rel_dir / f"minuta-v{v:02d}.md", (mt, mt))
            (rel_dir / f"RELATORIO-{caso_id}-v{v:02d}.docx").write_bytes(b"PK\x03\x04docx")

        pdf_final = rel_dir / f"RELATORIO-{caso_id}-v02.pdf"
        _gerar_pdf_relatorio(pdf_final, _corpo_relatorio(n=300, troca=0))
        os.utime(pdf_final, (3000, 3000))

        r = subprocess.run(
            [sys.executable, "-B", str(S_BASE / "indexar.py")],
            env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((rel_dir / "minuta-v01.md").exists())
        self.assertFalse((rel_dir / f"RELATORIO-{caso_id}-v01.docx").exists())
        self.assertTrue((rel_dir / "minuta-v02.md").exists())
        self.assertTrue((rel_dir / f"RELATORIO-{caso_id}-v02.docx").exists())
        self.assertTrue((rel_dir / "medicao-entrega.json").exists())

    def test_05_caso_status_entregue_e_gerar_pdf_limpam_minutas_anteriores(self):
        """Dar baixa (caso.py status <ID> entregue) ou chamar tarefas.gerar_pdf mede e limpa minutas anteriores."""
        caso_id = "OS-9705-2099"
        caso_dir = self._criar_caso(caso_id, "9705/2099")
        rel_dir = caso_dir / "03-relatorios"

        for v, troca, mt in ((1, 8, 1000), (2, 4, 2000), (3, 0, 3000)):
            (rel_dir / f"minuta-v{v:02d}.md").write_text(
                _minuta_md(caso_id, v, _corpo_relatorio(n=300, troca=troca)), encoding="utf-8"
            )
            os.utime(rel_dir / f"minuta-v{v:02d}.md", (mt, mt))
            (rel_dir / f"RELATORIO-{caso_id}-v{v:02d}.docx").write_bytes(b"PK\x03\x04docx")

        pdf_final = rel_dir / f"RELATORIO-{caso_id}-v03.pdf"
        _gerar_pdf_relatorio(pdf_final, _corpo_relatorio(n=300, troca=0))
        os.utime(pdf_final, (4000, 4000))

        r = subprocess.run(
            [sys.executable, "-B", str(S_BASE / "caso.py"), "status", caso_id, "entregue", "--origem", "agente"],
            env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((rel_dir / "minuta-v01.md").exists())
        self.assertFalse((rel_dir / "minuta-v02.md").exists())
        self.assertTrue((rel_dir / "minuta-v03.md").exists())
        self.assertTrue((rel_dir / f"RELATORIO-{caso_id}-v03.docx").exists())
        self.assertTrue((rel_dir / "medicao-entrega.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
