#!/usr/bin/env python3
"""Testes da conferencia inversa financeira MQ13 em dados ficticios (TEMP)."""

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


def _criar_caso_sintetico(tmp: Path, cid: str = "OS-9913-2026"):
    ws = tmp / "ws"
    caso = ws / "casos" / cid
    ext = caso / "01-extracao" / "doc-extrato"
    rel = caso / "03-relatorios"
    ext.mkdir(parents=True, exist_ok=True)
    rel.mkdir(parents=True, exist_ok=True)

    # Pagina 1 nao financeira (boletim narrativo) - nao deve entrar como folha financeira
    # Pagina 2 e 3 financeiras com fls. 14 e fls. 15
    transcricao = (
        "# doc-extrato\n\n"
        "## Página 1\n"
        "fls. 10\n"
        "O comunicante FULANO FICTICIO compareceu a delegacia as 09:15 para relatar fraude em compra online.\n"
        "Trecho narrativo confidencial nao financeiro sobre abordagem comercial.\n\n"
        "## Página 2\n"
        "fls. 14\n"
        "COMPROVANTE DE TRANSFERENCIA PIX BANCO FICTICIO\n"
        "Valor transferido: R$ 1.500,00 em 10/10/2026 as 14:32:10\n"
        "ID Transacao: E1234567820261010143200000000001\n"
        "Recebedor CPF 111.222.333-44 Agencia 0001 Conta 12345-6\n"
        "Chave Pix: pix.ficticio@exemplo.invalid\n"
        "Observacao secreta dos autos: motorista disse que recebeu ordem telefonica suspeita.\n\n"
        "## Página 3\n"
        "fls. 15\n"
        "EXTRATO BANCARIO COMPLEMENTAR\n"
        "Repasse subsequente R$ 980,50 as 16:05\n"
        "Destino CNPJ 12.345.678/0001-99 Agencia 0420 Conta 98765-4\n"
        "Chave Pix: 11999998888\n"
        "ID Transacao: E8765432120261010160500000000002\n"
        "Narrativa interna da quebra: titular alegou desconhecimento do repasse.\n"
    )
    (ext / "transcricao.md").write_text(transcricao, encoding="utf-8")

    # Minuta inclui apenas os itens da pagina 2 (fls. 14), omitindo os itens da pagina 3 (fls. 15)
    minuta = (
        "---\n"
        "caso: OS-9913-2026\n"
        "versao: 1\n"
        "---\n\n"
        "# RELATÓRIO DE INVESTIGAÇÃO\n\n"
        "Em 10/10/2026 às **14:32:10**, houve transferência no valor de **R$ 1.500,00** "
        "(ID **E1234567820261010143200000000001**), direcionada ao CPF **111.222.333-44**, "
        "agência **0001**, conta **12345-6**, chave Pix **pix.ficticio@exemplo.invalid** (Fls. 14).\n\n"
        "## Mapa de folhas\n"
        "| Folha | Documento | Páginas PDF |\n"
        "|---|---|---|\n"
        "| 14 | doc-extrato | 2 |\n"
        "| 15 | doc-extrato | 3 |\n"
    )
    minuta_path = rel / "minuta-v01.md"
    minuta_path.write_text(minuta, encoding="utf-8")
    return ws, caso, minuta_path


class ConferirInversoMQ13Test(unittest.TestCase):
    def test_01_detecta_itens_financeiros_omitidos_com_localizadores(self):
        import conferir_inverso as CI

        with tempfile.TemporaryDirectory() as td:
            ws, caso, minuta_path = _criar_caso_sintetico(Path(td))
            res = CI.conferir_inverso(caso, minuta_path=minuta_path, gravar=True)

            self.assertEqual(res["schema"], "cpj-conferencia-inversa/1")
            self.assertEqual(res["versao_minuta"], "v01")
            self.assertGreaterEqual(res["folhas_financeiras_analisadas"], 2)

            omitidos = res["omitidos"]
            dados_omitidos = {item["dado"] for item in omitidos}
            tipos_omitidos = {(item["tipo"], item["dado"]) for item in omitidos}

            # Itens presentes na minuta (pg 2) nao devem constar como omitidos
            self.assertNotIn("1.500,00", dados_omitidos)
            self.assertNotIn("E1234567820261010143200000000001", dados_omitidos)
            self.assertNotIn("111.222.333-44", dados_omitidos)
            self.assertNotIn("pix.ficticio@exemplo.invalid", dados_omitidos)
            self.assertNotIn("14:32:10", dados_omitidos)

            # Horario nao financeiro da pg 1 (09:15) nao deve aparecer
            self.assertNotIn("09:15", dados_omitidos)

            # Itens financeiros da pg 3 ausentes da minuta devem aparecer com localizadores
            self.assertIn(("valor", "R$ 980,50"), tipos_omitidos)
            self.assertIn(("horario", "16:05"), tipos_omitidos)
            self.assertIn(("cnpj", "12.345.678/0001-99"), tipos_omitidos)
            self.assertIn(("agencia", "0420"), tipos_omitidos)
            self.assertIn(("conta", "98765-4"), tipos_omitidos)
            self.assertIn(("chave_pix", "11999998888"), tipos_omitidos)
            self.assertIn(("id_transacao", "E8765432120261010160500000000002"), tipos_omitidos)

            for item in omitidos:
                self.assertTrue(item["codigo"].startswith("OMITIDO_"))
                self.assertEqual(item["doc"], "doc-extrato")
                self.assertEqual(item["pagina"], 3)
                self.assertEqual(item["fls"], "15")

            # Arquivos gerados existem em 03-relatorios/
            out_json = caso / "03-relatorios" / "conferencia-inversa-v01.json"
            out_md = caso / "03-relatorios" / "conferencia-inversa-v01.md"
            self.assertTrue(out_json.is_file())
            self.assertTrue(out_md.is_file())

    def test_02_contencao_nunca_grava_trecho_dos_autos(self):
        import conferir_inverso as CI

        with tempfile.TemporaryDirectory() as td:
            ws, caso, minuta_path = _criar_caso_sintetico(Path(td))
            CI.conferir_inverso(caso, minuta_path=minuta_path, gravar=True)

            json_txt = (caso / "03-relatorios" / "conferencia-inversa-v01.json").read_text(encoding="utf-8")
            md_txt = (caso / "03-relatorios" / "conferencia-inversa-v01.md").read_text(encoding="utf-8")
            dados = json.loads(json_txt)

            # Nenhuma chave de trecho ou contexto narrativo no JSON
            for item in dados["omitidos"]:
                self.assertNotIn("trecho", item)
                self.assertNotIn("contexto", item)
                self.assertNotIn("texto", item)
                self.assertEqual(
                    set(item.keys()),
                    {"codigo", "tipo", "dado", "doc", "pagina", "fls"},
                )

            # Nenhum trecho dos autos nas saidas MD ou JSON
            proibidos = [
                "FULANO FICTICIO",
                "abordagem comercial",
                "motorista disse que recebeu ordem telefonica suspeita",
                "titular alegou desconhecimento do repasse",
                "COMPROVANTE DE TRANSFERENCIA",
                "EXTRATO BANCARIO COMPLEMENTAR",
            ]
            for termo in proibidos:
                self.assertNotIn(termo, json_txt)
                self.assertNotIn(termo, md_txt)

    def test_03_normalizacao_evita_falso_positivo_de_horario_e_cpf(self):
        import conferir_inverso as CI

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            caso = ws / "casos" / "OS-9914-2026"
            ext = caso / "01-extracao" / "doc-a"
            rel = caso / "03-relatorios"
            ext.mkdir(parents=True, exist_ok=True)
            rel.mkdir(parents=True, exist_ok=True)

            (ext / "transcricao.md").write_text(
                "## Página 1\n"
                "fls. 5\n"
                "Pix enviado R$ 200,00 as 08:04:00 para CPF 222.333.444-55.\n",
                encoding="utf-8",
            )
            # Minuta escreve horario sem segundos (08:04) e valor R$ 200,00 e CPF sem pontuacao
            minuta = rel / "minuta-v02.md"
            minuta.write_text(
                "Transferência de R$ 200,00 às 08:04 para o CPF 22233344455 (Fls. 5).\n",
                encoding="utf-8",
            )
            res = CI.conferir_inverso(caso, minuta_path=minuta, gravar=True)
            self.assertEqual(res["omitidos"], [])
            self.assertTrue((rel / "conferencia-inversa-v02.json").is_file())
            self.assertTrue((rel / "conferencia-inversa-v02.md").is_file())

    def test_04_cli_estrito_e_caso_ausente(self):
        import conferir_inverso as CI

        with tempfile.TemporaryDirectory() as td:
            ws, caso, _ = _criar_caso_sintetico(Path(td))
            self.assertEqual(CI.main(["OS-9913-2026", "--ws", str(ws)]), 0)
            self.assertEqual(CI.main(["OS-9913-2026", "--ws", str(ws), "--estrito"]), 1)
            self.assertEqual(CI.main(["OS-0000-2026", "--ws", str(ws)]), 2)


if __name__ == "__main__":
    os.environ["CPJ_SEM_AUTO_INDEXAR"] = "1"
    unittest.main()
