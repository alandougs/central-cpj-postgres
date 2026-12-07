"""FL06: fluxograma do caminho do dinheiro, dados fictícios.

(1) Destino alcançado só por seta tracejada (hipótese) não pode sair como "ÚLTIMO DESTINO DOCUMENTADO": tem papel,
    cor e item de legenda próprios. O destino documentado continua com o rótulo de antes.
(2) Repasses da mesma conta que descem para a mesma camada não podem correr no mesmo corredor horizontal: cada seta
    tem a sua altura, sem trecho horizontal sobreposto a outra.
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
    spec = importlib.util.spec_from_file_location("diagrama_hipotese_fl06", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tx(o, d, valor, camada, categoria="documentado", hora="10:00:00", banco_d="BANCO B", conta_d="", origem=None):
    # repasse (camada > 1) sai, salvo indicação, da conta de passagem fictícia BANCO B / 111
    banco_o, conta_o = origem or (("BANCO A", "000") if camada == "1" else ("BANCO B", "111"))
    return {"origem_titular": o, "destino_titular": d, "origem_banco": banco_o, "destino_banco": banco_d,
            "origem_ag_conta": conta_o, "destino_ag_conta": conta_d, "valor": valor, "camada": camada, "categoria_vinculo": categoria,
            "fonte_pag": "9", "fls": "9", "data": "01/01/2099", "hora": hora, "_valor": Decimal(valor)}


def mistura_com_tres_saidas():
    """Vítima -> conta de passagem; dela saem, por hipótese, um Pix a um terceiro e dois a outra conta do mesmo
    titular fictício (mesma origem, mesmo destino) — a forma que sobrepunha as setas."""
    return [tx("VITIMA FICTICIA", "PASSAGEM FICTICIA", "900", "1", hora="10:00:00", conta_d="111"),
            tx("PASSAGEM FICTICIA", "TERCEIRO FICTICIO", "500", "2", "hipotese_compativel", "10:05:00", "BANCO C", "222"),
            tx("PASSAGEM FICTICIA", "PASSAGEM FICTICIA", "300", "2", "hipotese_compativel", "10:10:00", "BANCO D", "333"),
            tx("PASSAGEM FICTICIA", "PASSAGEM FICTICIA", "100", "2", "hipotese_compativel", "10:15:00", "BANCO D", "333")]


def documentado_simples():
    return [tx("VITIMA FICTICIA", "PASSAGEM FICTICIA", "900", "1", conta_d="111"),
            tx("PASSAGEM FICTICIA", "TERCEIRO FICTICIO", "900", "2", hora="10:05:00", banco_d="BANCO C", conta_d="222")]


def duas_origens_com_duas_saidas():
    """Duas contas de passagem na 1ª camada, cada uma com duas saídas por hipótese para a 2ª camada."""
    h = "hipotese_compativel"
    return [tx("VITIMA FICTICIA", "PASSAGEM UM", "800", "1", hora="09:00:00", conta_d="111"),
            tx("VITIMA FICTICIA", "PASSAGEM DOIS", "800", "1", hora="09:01:00", banco_d="BANCO E", conta_d="444"),
            tx("PASSAGEM UM", "DESTINO A", "400", "2", h, "09:10:00", "BANCO C", "201"),
            tx("PASSAGEM UM", "DESTINO B", "400", "2", h, "09:11:00", "BANCO C", "202"),
            tx("PASSAGEM DOIS", "DESTINO C", "400", "2", h, "09:12:00", "BANCO C", "203", ("BANCO E", "444")),
            tx("PASSAGEM DOIS", "DESTINO D", "400", "2", h, "09:13:00", "BANCO C", "204", ("BANCO E", "444"))]


def verticais(a):
    """Trechos verticais (x, y_min, y_max) do trajeto de uma seta."""
    out = []
    for (x1, y1), (x2, y2) in zip(a["pontos"], a["pontos"][1:]):
        if x1 == x2 and y1 != y2:
            out.append((x1, min(y1, y2), max(y1, y2)))
    return out


def sobreposicoes_horizontais(p):
    trechos = [(i, h) for i, a in enumerate(p["arestas"]) for h in horizontais(a)]
    achados = []
    for n, (ai, (y1, a1, b1)) in enumerate(trechos):
        for aj, (y2, a2, b2) in trechos[n + 1:]:
            if ai != aj and abs(y1 - y2) < 1 and min(b1, b2) - max(a1, a2) > 1:
                achados.append((ai, aj, y1))
    return achados


def textos_desenhados(m, txs):
    textos = []

    class Gravador(ImageDraw.ImageDraw):
        def text(self, xy, texto, *a, **k):
            textos.append(texto)
            return super().text(xy, texto, *a, **k)

    falso = types.SimpleNamespace(Draw=lambda img: Gravador(img))
    with tempfile.TemporaryDirectory(prefix="cpj-fl06-") as tmp, mock.patch.object(m, "ImageDraw", falso):
        saida = Path(tmp) / "fluxo.png"
        m.desenhar_diagrama(txs, saida, dpi=100)
        with Image.open(saida) as img:
            img.load()
    return " | ".join(textos)


def horizontais(a):
    """Trechos horizontais (y, x_min, x_max) do trajeto de uma seta."""
    out = []
    for (x1, y1), (x2, y2) in zip(a["pontos"], a["pontos"][1:]):
        if y1 == y2 and x1 != x2:
            out.append((y1, min(x1, x2), max(x1, x2)))
    return out


class TestePapelDoDestinoPorHipotese(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_destino_so_por_hipotese_nao_e_rotulado_documentado(self):
        texto = textos_desenhados(self.m, mistura_com_tres_saidas())
        self.assertNotIn("ÚLTIMO DESTINO DOCUMENTADO", texto)
        self.assertIn("DESTINO NÃO DOCUMENTADO", texto)
        self.assertIn("(destino por hipótese)", texto)  # contrato FL01 preservado

    def test_legenda_tem_item_proprio_e_nao_o_do_documentado(self):
        texto = textos_desenhados(self.m, mistura_com_tres_saidas())
        self.assertIn("destino por hipótese (não documentado)", texto)
        self.assertNotIn("último destino documentado |", texto + " |")

    def test_nota_so_explica_ultimo_destino_documentado_quando_ele_aparece(self):
        self.assertNotIn("Último destino documentado", textos_desenhados(self.m, mistura_com_tres_saidas()))
        self.assertIn("Último destino documentado", textos_desenhados(self.m, documentado_simples()))

    def test_cor_propria_diferente_do_destino_documentado(self):
        self.assertIn("destino_hip", self.m.COR_NO)
        self.assertNotEqual(self.m.COR_NO["destino_hip"], self.m.COR_NO["destino"])

    def test_tipos_no_planejamento(self):
        p = self.m.planejar(mistura_com_tres_saidas(), dpi=100)
        tipos = {n["nome"] + "|" + n["banco"]: n["tipo"] for n in p["nos"].values()}
        self.assertEqual(tipos["TERCEIRO FICTICIO|BANCO C"], "destino_hip")
        self.assertEqual(tipos["PASSAGEM FICTICIA|BANCO D"], "destino_hip")
        self.assertEqual(tipos["PASSAGEM FICTICIA|BANCO B"], "passagem")

    def test_destino_documentado_mantem_rotulo(self):
        texto = textos_desenhados(self.m, documentado_simples())
        self.assertIn("ÚLTIMO DESTINO DOCUMENTADO", texto)
        self.assertNotIn("DESTINO NÃO DOCUMENTADO", texto)
        self.assertNotIn("hipótese", texto)

    def test_destino_que_recebe_documentado_e_hipotese_continua_documentado(self):
        txs = documentado_simples() + [tx("PASSAGEM FICTICIA", "TERCEIRO FICTICIO", "50", "2", "hipotese_compativel",
                                          "10:09:00", "BANCO C", "222")]
        txs[0]["valor"], txs[0]["_valor"] = "950", Decimal("950")
        p = self.m.planejar(txs, dpi=100)
        terceiro = [n for n in p["nos"].values() if n["nome"] == "TERCEIRO FICTICIO"]
        self.assertEqual([n["tipo"] for n in terceiro], ["destino"])


class TesteSetasSemSobreposicao(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_corredores_horizontais_nao_se_sobrepoem(self):
        p = self.m.planejar(mistura_com_tres_saidas(), dpi=100)
        trechos = [(i, h) for i, a in enumerate(p["arestas"]) for h in horizontais(a)]
        for i, (ai, (y1, a1, b1)) in enumerate(trechos):
            for aj, (y2, a2, b2) in trechos[i + 1:]:
                if ai == aj:
                    continue
                mesma_altura = abs(y1 - y2) < 1
                cruzam = min(b1, b2) - max(a1, a2) > 1
                self.assertFalse(mesma_altura and cruzam,
                                 f"setas {ai} e {aj} correm juntas na altura {y1:.0f} ({a1:.0f}-{b1:.0f} x {a2:.0f}-{b2:.0f})")

    def test_duas_origens_na_mesma_camada_nao_compartilham_corredor(self):
        p = self.m.planejar(duas_origens_com_duas_saidas(), dpi=100)
        self.assertEqual(sobreposicoes_horizontais(p), [])
        alturas = [a["lane_y"] for a in p["arestas"] if "lane_y" in a and a["txs"][0]["camada"] == "2"]
        self.assertEqual(len(alturas), len(set(alturas)), "cada seta da camada tem corredor próprio")

    def test_descida_nao_atravessa_corredor_de_seta_irma(self):
        for txs in (mistura_com_tres_saidas(), duas_origens_com_duas_saidas()):
            p = self.m.planejar(txs, dpi=100)
            arestas = p["arestas"]
            for i, a in enumerate(arestas):
                for j, b in enumerate(arestas):
                    if i == j or a["o"] != b["o"]:
                        continue
                    for x, y0, y1 in verticais(a):
                        for y, x0, x1 in horizontais(b):
                            self.assertFalse(x0 + 1 < x < x1 - 1 and y0 + 1 < y < y1 - 1,
                                             f"descida da seta {i} cruza o corredor da seta {j}")

    def test_corredores_ficam_entre_o_cabecalho_da_faixa_e_os_rotulos(self):
        p = self.m.planejar(mistura_com_tres_saidas(), dpi=100)
        faixa2 = [f for f in p["faixas"] if f["col"] == 2][0]
        topo_rotulos = min(r["y"] for r in p["rotulos"] if r["a"]["d"] in
                           {k for k, n in p["nos"].items() if n.get("col") == 2})
        for a in p["arestas"]:
            for y, _, _ in horizontais(a):
                if faixa2["top"] < y < faixa2["bottom"]:
                    self.assertLess(y, topo_rotulos)

    def test_png_real_gerado(self):
        m = self.m
        with tempfile.TemporaryDirectory(prefix="cpj-fl06-png-") as tmp:
            saida = Path(tmp) / "fluxo.png"
            m.desenhar_diagrama(mistura_com_tres_saidas(), saida, dpi=150)
            with Image.open(saida) as img:
                img.verify()


if __name__ == "__main__":
    unittest.main(verbosity=2)
