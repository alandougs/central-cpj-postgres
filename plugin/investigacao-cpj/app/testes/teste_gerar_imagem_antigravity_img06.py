#!/usr/bin/env python
"""Testes sintéticos da ponte local Claude -> Antigravity de geração de imagens (IMG06)."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from PIL import Image


RAIZ = Path(__file__).resolve().parents[4]
SCRIPT = RAIZ / "ferramentas" / "gerar-imagem-antigravity.py"
AGENTE_CLAUDE = RAIZ / ".claude" / "agents" / "gerador-imagens-antigravity.md"
PYTHON = sys.executable


def criar_png_sintetico(caminho: Path, tamanho=(64, 48)) -> Path:
    img = Image.new("RGB", tamanho, color=(235, 240, 245))
    img.save(caminho, format="PNG")
    return caminho


class TesteGerarImagemAntigravity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-img06-")
        self.base = Path(self.tmp.name)
        self.fila = self.base / "fila"

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, *args, timeout=15):
        return subprocess.run(
            [PYTHON, "-B", str(SCRIPT), "--fila", str(self.fila), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
        )

    def test_definicao_subagente_claude(self):
        self.assertTrue(AGENTE_CLAUDE.is_file())
        texto = AGENTE_CLAUDE.read_text(encoding="utf-8")
        self.assertIn("name: gerador-imagens-antigravity", texto)
        self.assertIn("gerar-imagem-antigravity.py pedir", texto)
        self.assertIn("AGENTS.md", texto)

    def test_falha_rapida_quando_offline(self):
        st = self.rodar("status")
        self.assertEqual(st.returncode, 1)
        self.assertIn("OFFLINE", st.stdout)

        r = self.rodar("pedir", "--", "Ilustração fictícia de teste")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Nenhum agente Antigravity de plantão", r.stderr)

    def test_fluxo_completo_com_saida_nova(self):
        origem_png = criar_png_sintetico(self.base / "gerada.png", (96, 64))
        destino_png = self.base / "saida-final.png"

        aguardar = subprocess.Popen(
            [PYTHON, "-B", str(SCRIPT), "--fila", str(self.fila), "aguardar", "--minutos", "1"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            # Aguarda o sinal de plantão ficar online
            for _ in range(40):
                if (self.fila / "plantao.json").is_file():
                    break
                time.sleep(0.1)
            self.assertEqual(self.rodar("status").returncode, 0)

            pedir = subprocess.Popen(
                [
                    PYTHON, "-B", str(SCRIPT), "--fila", str(self.fila),
                    "pedir", "--saida", str(destino_png), "--timeout", "15",
                    "--", "Uma pera verde fictícia em fundo branco",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            out_ag, err_ag = aguardar.communicate(timeout=10)
            self.assertEqual(aguardar.returncode, 0, err_ag)

            linhas = dict(linha.split(": ", 1) for linha in out_ag.strip().splitlines() if ": " in linha)
            pedido_id = linhas["PEDIDO_ID"]
            self.assertEqual(json.loads(linhas["DESCRICAO_JSON"]), "Uma pera verde fictícia em fundo branco")

            # Enquanto o pedido está em andamento, o status segue online (ocupado)
            st_ocupado = self.rodar("status")
            self.assertEqual(st_ocupado.returncode, 0)
            self.assertIn("estado=ocupado", st_ocupado.stdout)

            resp = self.rodar("responder", pedido_id, "--png", str(origem_png))
            self.assertEqual(resp.returncode, 0, resp.stderr)

            out_pd, err_pd = pedir.communicate(timeout=10)
            self.assertEqual(pedir.returncode, 0, err_pd)
            self.assertEqual(out_pd.strip(), f"PNG: {destino_png.resolve()}")
            self.assertTrue(destino_png.is_file())
            with Image.open(destino_png) as img:
                self.assertEqual(img.format, "PNG")
                self.assertEqual(img.size, (96, 64))
        finally:
            if aguardar.poll() is None:
                aguardar.terminate()
                aguardar.wait(timeout=5)

    def test_propagacao_de_erro_do_agente(self):
        aguardar = subprocess.Popen(
            [PYTHON, "-B", str(SCRIPT), "--fila", str(self.fila), "aguardar", "--minutos", "1"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            for _ in range(40):
                if (self.fila / "plantao.json").is_file():
                    break
                time.sleep(0.1)

            pedir = subprocess.Popen(
                [PYTHON, "-B", str(SCRIPT), "--fila", str(self.fila), "pedir", "--timeout", "15", "--", "Teste erro"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            out_ag, _ = aguardar.communicate(timeout=10)
            pedido_id = out_ag.strip().splitlines()[0].split(": ", 1)[1]

            resp = self.rodar("responder", pedido_id, "--erro", "Cota esgotada no teste sintético")
            self.assertEqual(resp.returncode, 0)

            _, err_pd = pedir.communicate(timeout=10)
            self.assertEqual(pedir.returncode, 1)
            self.assertIn("Cota esgotada no teste sintético", err_pd)
        finally:
            if aguardar.poll() is None:
                aguardar.terminate()
                aguardar.wait(timeout=5)

    def test_guardas_de_seguranca(self):
        # Destino dentro de 00-originais é proibido
        orig = self.base / "00-originais"
        orig.mkdir()
        r1 = self.rodar("pedir", "--saida", str(orig / "x.png"), "--", "Teste")
        self.assertEqual(r1.returncode, 1)
        self.assertIn("00-originais", r1.stderr)

        # Não sobrescrever arquivo existente
        ja_existe = criar_png_sintetico(self.base / "existente.png")
        r2 = self.rodar("pedir", "--saida", str(ja_existe), "--", "Teste")
        self.assertEqual(r2.returncode, 1)
        self.assertIn("já existe", r2.stderr)

        # Extensão não PNG
        r3 = self.rodar("pedir", "--saida", str(self.base / "x.jpg"), "--", "Teste")
        self.assertEqual(r3.returncode, 1)
        self.assertIn(".png", r3.stderr)

        # Responder com arquivo inválido (não PNG)
        falso = self.base / "falso.png"
        falso.write_text("nao-e-png", encoding="utf-8")
        r4 = self.rodar("responder", "20261201-000000-abcd1234", "--png", str(falso))
        self.assertEqual(r4.returncode, 1)

        # Rejeita path traversal no pedido_id
        r5 = self.rodar("responder", "../invalido", "--erro", "x")
        self.assertEqual(r5.returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
