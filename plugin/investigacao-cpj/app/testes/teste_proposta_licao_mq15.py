#!/usr/bin/env python3
"""Testes da proposta automática de lições a partir de PDF entregue (MQ15)."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS_DIR = ROOT / "plugin" / "investigacao-cpj" / "skills" / "relatorio-ip-fraude" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _escrever_pdf_simples(caminho: Path, linhas: list[str]) -> None:
    """Gera um PDF válido mínimo em Python puro legível pelo pypdf."""
    ops = ["BT", "/F1 11 Tf", "50 750 Td", "14 TL"]
    for idx, ln in enumerate(linhas):
        safe = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            ops.append(f"({safe}) Tj")
        else:
            ops.append(f"T* ({safe}) Tj")
    ops.append("ET")
    stream = ("\n".join(ops) + "\n").encode("latin-1", errors="replace")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
        + stream
        + b"endstream\nendobj\n",
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offs = [0]
    for obj in objs:
        offs.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offs[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    caminho.write_bytes(bytes(buf))


def _criar_ws_sintetico(tmp: Path, cid: str = "OS-9915-2026"):
    ws = tmp / "ws"
    cal = ws / "calibracao"
    rel = ws / "casos" / cid / "03-relatorios"
    cal.mkdir(parents=True, exist_ok=True)
    rel.mkdir(parents=True, exist_ok=True)

    licoes_ini = "# Lições Aprendidas\n\n## 8. Lições aprovadas pelo comparativo minuta × FINAL\n"
    hist_ini = "| Data | Caso | Comparativo | Aprovadas | Observação | Extras |\n|---|---|---|---|---|---|\n"
    (cal / "licoes-aprendidas.md").write_text(licoes_ini, encoding="utf-8")
    (cal / "historico-calibracao.md").write_text(hist_ini, encoding="utf-8")

    # Minuta longa com topicos e campo pendente, e PDF entregue enxuto em texto corrido com cautela
    minuta_txt = (
        "---\n"
        f"caso: {cid}\n"
        "---\n\n"
        "# RELATÓRIO DE INVESTIGAÇÃO\n\n"
        "## RESUMO DOS FATOS\n\n"
        "- Item repetido 1 com FULANO FICTICIO e valor R$ 999,00 no banco ficticio.\n"
        "- Item repetido 2 com narrativa extensa e redundante sem cautela.\n"
        "- Item repetido 3 com [PENDENTE: conferir dado] e mais preenchimento longo.\n"
        + ("Texto repetitivo adicional da minuta apenas para aumentar volume lexical. " * 25)
    )
    (rel / "minuta-v01.md").write_text(minuta_txt, encoding="utf-8")

    pdf_linhas = [
        "RELATORIO DE INVESTIGACAO",
        "RESUMO DOS FATOS",
        "Em tese ha indicios envolvendo o investigado CICLANO EXEMPLAR em transferencia de R$ 999,00.",
        "DILIGENCIAS REALIZADAS",
        "Foram analisados os extratos bancarios encaminhados ao feito.",
        "CONCLUSAO",
        "Foram reunidos elementos indicativos de estelionato em tese.",
    ]
    _escrever_pdf_simples(rel / f"RELATORIO-{cid}.pdf", pdf_linhas)
    return ws, cid, rel, cal


class PropostaLicaoMQ15Test(unittest.TestCase):
    def test_01_detecta_pdf_entregue_e_gera_proposta_sem_gravar_licoes(self):
        import calibrar_versoes as CV

        with tempfile.TemporaryDirectory() as td:
            ws, cid, rel, cal = _criar_ws_sintetico(Path(td))
            antes_licoes = (cal / "licoes-aprendidas.md").read_text(encoding="utf-8")
            antes_hist = (cal / "historico-calibracao.md").read_text(encoding="utf-8")

            res = CV.propor_caso(ws, cid, gravar_proposta=True)

            self.assertEqual(res["schema"], "cpj-proposta-calibracao/1")
            self.assertEqual(res["caso"], cid)
            self.assertEqual(res["minuta"], "minuta-v01.md")
            self.assertEqual(res["pdf_entregue"], f"RELATORIO-{cid}.pdf")
            self.assertTrue(res["aguardando_aprovacao"])
            self.assertFalse(res["gravado_em_licoes"])
            self.assertGreater(len(res["licoes_propostas"]), 0)

            # Cada lição proposta deve ser exatamente do CATALOGO (sem dado de caso)
            for item in res["licoes_propostas"]:
                self.assertIn(item["id"], CV.CATALOGO)
                self.assertEqual(item["texto"], CV.CATALOGO[item["id"]])

            # Nada pode ter sido gravado em calibracao/ sem aprovação expressa
            self.assertEqual((cal / "licoes-aprendidas.md").read_text(encoding="utf-8"), antes_licoes)
            self.assertEqual((cal / "historico-calibracao.md").read_text(encoding="utf-8"), antes_hist)

            # Proposta gravada somente na pasta do caso e livre de trechos/nomes/valores do caso
            prop_json = rel / "proposta-calibracao.json"
            prop_md = rel / "proposta-calibracao.md"
            self.assertTrue(prop_json.is_file())
            self.assertTrue(prop_md.is_file())
            conteudo = prop_json.read_text(encoding="utf-8") + prop_md.read_text(encoding="utf-8")
            for proibido in ("FULANO FICTICIO", "CICLANO EXEMPLAR", "999,00"):
                self.assertNotIn(proibido, conteudo)

    def test_02_so_entra_em_licoes_aprendidas_apos_aprovacao(self):
        import calibrar_versoes as CV

        with tempfile.TemporaryDirectory() as td:
            ws, cid, _, cal = _criar_ws_sintetico(Path(td))
            res = CV.propor_caso(ws, cid, gravar_proposta=False)
            ids = [x["id"] for x in res["licoes_propostas"]]
            self.assertTrue(ids)

            # Ainda nao gravou antes da aprovacao
            self.assertNotIn(CV.CATALOGO[ids[0]], (cal / "licoes-aprendidas.md").read_text(encoding="utf-8"))

            # Aprovacao explicita grava apenas as licoes aprovadas, sem ID de caso
            novas, _ = CV.registrar(str(ws), [ids[0]], data="2026-11-17")
            self.assertEqual(novas, [ids[0]])
            lic_txt = (cal / "licoes-aprendidas.md").read_text(encoding="utf-8")
            hist_txt = (cal / "historico-calibracao.md").read_text(encoding="utf-8")
            self.assertIn(CV.CATALOGO[ids[0]], lic_txt)
            self.assertNotIn(cid, lic_txt)
            self.assertNotIn(cid, hist_txt)

    def test_03_cli_propor_retorna_json_sem_tocar_calibracao(self):
        import calibrar_versoes as CV
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as td:
            ws, cid, _, cal = _criar_ws_sintetico(Path(td))
            antes = (cal / "licoes-aprendidas.md").read_text(encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = CV.main(["--propor", cid, "--ws", str(ws)])
            self.assertEqual(rc, 0)
            out = json.loads(buf.getvalue())
            self.assertFalse(out["gravado_em_licoes"])
            self.assertTrue(out["aguardando_aprovacao"])
            self.assertEqual((cal / "licoes-aprendidas.md").read_text(encoding="utf-8"), antes)


if __name__ == "__main__":
    os.environ["CPJ_SEM_AUTO_INDEXAR"] = "1"
    unittest.main()
