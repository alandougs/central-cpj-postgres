#!/usr/bin/env python3
"""FL01 (regra 25) — repasse por hipótese no fluxograma: seta tracejada, rótulo "(hipótese)", nota e nó por hipótese.

Somente dados fictícios, em memória ou em pasta temporária. Nenhum caso real é lido ou escrito.
"""
import importlib.util
import tempfile
import types
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "plugin" / "investigacao-cpj" / "skills" / "relatorio-ip-fraude" / "scripts" / "gerar_diagrama_financeiro.py"


def modulo():
    spec = importlib.util.spec_from_file_location("diagrama_hipotese_fl01", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tx(o, d, valor, camada, categoria="documentado", pag="5"):
    return {"origem_titular": o, "destino_titular": d, "origem_banco": "BANCO A", "destino_banco": "BANCO B",
            "valor": valor, "camada": camada, "categoria_vinculo": categoria, "fonte_pag": pag, "fls": pag,
            "data": "01/01/2026", "_valor": Decimal(valor)}


def fluxo(categoria_hipotese="hipotese_compativel"):
    return [tx("VITIMA FICTICIA", "RECEBEDOR UM", "500", "1"),
            tx("RECEBEDOR UM", "RECEBEDOR DOIS", "499.99", "2"),
            tx("RECEBEDOR DOIS", "TERCEIRO FICTICIO", "499.99", "3", categoria_hipotese, "7")]


def desenhar_gravando(m, txs):
    """Desenha num PNG temporário registrando as chamadas de line() e text() do ImageDraw."""
    linhas, textos = [], []

    class Gravador(ImageDraw.ImageDraw):
        def line(self, xy, *a, **k):
            linhas.append(list(xy))
            return super().line(xy, *a, **k)

        def text(self, xy, texto, *a, **k):
            textos.append(texto)
            return super().text(xy, texto, *a, **k)

    falso = types.SimpleNamespace(Draw=lambda img: Gravador(img))
    with tempfile.TemporaryDirectory(prefix="cpj-fl01-hip-") as tmp, mock.patch.object(m, "ImageDraw", falso):
        saida = Path(tmp) / "fluxo.png"
        m.desenhar_diagrama(txs, saida, dpi=100)
        with Image.open(saida) as img:
            img.load()
    return linhas, " | ".join(textos)


class TesteSetaTracejada(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_seta_cheia_e_um_segmento_identico_ao_trajeto(self):
        self.assertEqual(self.m._segmentos((0, 0), (300, 0), False, 20), [((0, 0), (300, 0))])

    def test_seta_tracejada_tem_varios_segmentos_com_lacunas(self):
        seg = self.m._segmentos((0, 0), (300, 0), True, 20)
        self.assertGreater(len(seg), 3)
        coberto = sum(abs(b[0] - a[0]) for a, b in seg)
        self.assertLess(coberto, 300 * 0.75, "tracejado precisa deixar lacunas")
        self.assertEqual(seg[0][0], (0, 0))

    def test_figura_desenha_a_aresta_de_hipotese_tracejada(self):
        linhas_doc, _ = desenhar_gravando(self.m, fluxo("documentado"))
        self.assertEqual(len(linhas_doc), 3, "sem hipótese: uma linha por aresta")
        linhas_hip, _ = desenhar_gravando(self.m, fluxo())
        self.assertGreater(len(linhas_hip), 3 + 3, "a aresta de hipótese deve virar vários traços")


class TesteRotuloENota(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_rotulo_do_valor(self):
        t = fluxo()
        self.assertEqual(self.m._rotulo_valor(t[2]), "R$ 499,99 (hipótese)")
        self.assertEqual(self.m._rotulo_valor(t[1]), "R$ 499,99")

    def test_nota_explica_a_seta_tracejada_so_quando_ha_hipotese(self):
        self.assertIn("Seta tracejada = hipótese", self.m._nota(True, False))
        self.assertNotIn("tracejada", self.m._nota(False, False))

    def test_figura_traz_rotulo_nota_e_no_por_hipotese(self):
        _, texto = desenhar_gravando(self.m, fluxo())
        self.assertIn("R$ 499,99 (hipótese)", texto)
        self.assertIn("tracejada", texto)
        self.assertIn("hipótese:", texto)
        self.assertIn("(destino por hipótese)", texto)

    def test_figura_sem_hipotese_nao_fala_em_hipotese(self):
        _, texto = desenhar_gravando(self.m, fluxo("documentado"))
        self.assertNotIn("hipótese", texto)


class TesteNormalizacao(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_hipotese_com_acento_caixa_e_espaco(self):
        for cat in ("hipotese_compativel", "hipótese_compatível", "Hipótese compatível", " HIPOTESE-COMPATIVEL "):
            self.assertTrue(self.m._hipotese({"categoria_vinculo": cat}), cat)
        for cat in ("", "documentado", "devolucao", "hipotese"):
            self.assertFalse(self.m._hipotese({"categoria_vinculo": cat}), cat)

    def test_figura_com_categoria_acentuada_sai_tracejada_e_rotulada(self):
        linhas, texto = desenhar_gravando(self.m, fluxo("Hipótese compatível"))
        self.assertGreater(len(linhas), 6)
        self.assertIn("R$ 499,99 (hipótese)", texto)

    def test_valor_milhar_sem_centavos(self):
        self.assertEqual(self.m._valor("1.500"), Decimal("1500"))
        self.assertEqual(self.m._valor("12.345.678"), Decimal("12345678"))
        self.assertEqual(self.m._valor("1.234,56"), Decimal("1234.56"))
        self.assertEqual(self.m._valor("1500.00"), Decimal("1500.00"))
        self.assertEqual(self.m._valor("R$ 3593"), Decimal("3593"))
        self.assertIsNone(self.m._valor(""))
        self.assertIsNone(self.m._valor("0"))

    def test_csv_com_milhar_carrega_valor_inteiro(self):
        with tempfile.TemporaryDirectory(prefix="cpj-fl01-hip-") as tmp:
            p = Path(tmp) / "fluxo-financeiro.csv"
            p.write_text("valor;origem_titular;destino_titular;camada\n1.500;VITIMA FICTICIA;RECEBEDOR UM;1\n",
                         encoding="utf-8-sig")
            self.assertEqual(self.m.carregar_transacoes(p)[0]["_valor"], Decimal("1500"))


class TesteNoPorHipotese(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def nos(self, txs):
        return {n["nome"]: n for n in self.m.montar_grafo(txs)["nos"].values()}

    def test_destino_alcancado_so_por_hipotese_e_marcado(self):
        nos = self.nos(fluxo())
        self.assertTrue(nos["TERCEIRO FICTICIO"]["por_hipotese"])
        self.assertFalse(nos["RECEBEDOR DOIS"]["por_hipotese"])
        self.assertFalse(nos["RECEBEDOR UM"]["por_hipotese"])

    def test_destino_com_entrada_documentada_nao_e_marcado(self):
        txs = fluxo() + [tx("RECEBEDOR DOIS", "TERCEIRO FICTICIO", "0.01", "3", "documentado", "8")]
        self.assertFalse(self.nos(txs)["TERCEIRO FICTICIO"]["por_hipotese"])

    def test_destino_documentado_nao_e_marcado(self):
        self.assertFalse(self.nos(fluxo("documentado"))["TERCEIRO FICTICIO"]["por_hipotese"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
