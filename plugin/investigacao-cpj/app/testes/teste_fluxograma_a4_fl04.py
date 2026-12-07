#!/usr/bin/env python3
"""FL04 — fluxograma do caminho do dinheiro vertical em A4 retrato (renderização local).

Confere: largura igual à de inserção no DOCX (6,2"), camadas de cima para baixo, altura dentro da página A4,
agrupamento de camada com mais de 4 contas sem perder valor, ordem cronológica, período, devolução e
fls. em cada seta. Somente dados fictícios, em memória ou em pasta temporária.
"""
import importlib.util
import io
import tempfile
import types
import unittest
from contextlib import redirect_stderr
from decimal import Decimal
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "plugin" / "investigacao-cpj" / "skills" / "relatorio-ip-fraude" / "scripts" / "gerar_diagrama_financeiro.py"


def modulo():
    spec = importlib.util.spec_from_file_location("diagrama_a4_fl04", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tx(o, d, valor, camada, data="10/03/2099", hora="", seq="", categoria="documentado", fls="10", meio="PIX",
       status="conferido"):
    # mesmo banco dos dois lados: a conta que recebe numa camada é a mesma que repassa na seguinte
    return {"origem_titular": o, "destino_titular": d, "origem_banco": "BANCO FICTICIO", "destino_banco": "BANCO FICTICIO",
            "origem_ag_conta": "", "destino_ag_conta": "", "valor": valor, "camada": camada, "categoria_vinculo": categoria,
            "fonte_pag": fls, "fls": fls, "data": data, "hora": hora, "seq": seq, "meio": meio,
            "status_conferencia": status, "_valor": Decimal(valor)}


def caso_simples():
    return [tx("VITIMA FICTICIA", "RECEBEDOR UM", "5000", "1", "10/03/2099", "09:15", "1", fls="12"),
            tx("RECEBEDOR UM", "RECEBEDOR DOIS", "3000", "2", "10/03/2099", "10:40", "2", fls="14"),
            tx("RECEBEDOR UM", "RECEBEDOR TRES", "2000", "2", "11/03/2099", "08:05", "3", fls="15"),
            tx("RECEBEDOR DOIS", "SAQUE EM ESPECIE", "1500", "3", "12/03/2099", "16:30", "4", fls="20", meio="SAQUE")]


def caso_pulverizado():
    """Vítima -> 1 recebedor -> 7 contas na 2ª camada (pulverização)."""
    txs = [tx("VITIMA FICTICIA", "RECEBEDOR CENTRAL", "7000", "1", "10/03/2099", "09:00", "1", fls="30")]
    for i in range(7):
        txs.append(tx("RECEBEDOR CENTRAL", f"CONTA PULVERIZADA {i + 1}", str(1000 - i * 10), "2", "10/03/2099",
                      f"10:{i:02d}", str(i + 2), fls=str(31 + i)))
    return txs


def caso_profundo(camadas):
    nomes = ["VITIMA FICTICIA"] + [f"CONTA CAMADA {i}" for i in range(1, camadas + 1)]
    return [tx(nomes[i], nomes[i + 1], str(1000 - i), str(i + 1), "10/03/2099", f"{8 + i // 6:02d}:{(i * 7) % 60:02d}",
               str(i + 1), fls=str(40 + i)) for i in range(camadas)]


def textos_desenhados(m, txs, **kw):
    """Desenha num PNG temporário gravando o texto de cada chamada de text() do ImageDraw."""
    textos = []

    class Gravador(ImageDraw.ImageDraw):
        def text(self, xy, texto, *a, **k):
            textos.append(texto)
            return super().text(xy, texto, *a, **k)

    falso = types.SimpleNamespace(Draw=lambda img: Gravador(img))
    with tempfile.TemporaryDirectory(prefix="cpj-fl04-") as tmp, mock.patch.object(m, "ImageDraw", falso):
        saida = Path(tmp) / "fluxo.png"
        m.desenhar_diagrama(txs, saida, dpi=kw.get("dpi", 150), caso_id=kw.get("caso_id", ""))
        with Image.open(saida) as img:
            img.load()
            tamanho = img.size
    return " | ".join(textos), tamanho


class TesteLayoutVertical(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_largura_igual_a_insercao_no_docx(self):
        for dpi in (100, 300):
            p = self.m.planejar(caso_simples(), dpi=dpi)
            self.assertEqual(p["largura"], round(6.2 * dpi))

    def test_camadas_descem_de_cima_para_baixo(self):
        p = self.m.planejar(caso_simples(), dpi=200)
        nos = p["nos"]
        for a in p["arestas"]:
            self.assertLess(nos[a["o"]]["y"] + nos[a["o"]]["h"], nos[a["d"]]["y"], "destino abaixo da origem")
        por_col = {}
        for n in nos.values():
            por_col.setdefault(n["col"], set()).add(n["y"])
        self.assertTrue(all(len(ys) == 1 for ys in por_col.values()), "uma linha de blocos por camada")
        nomes = [n["nome"] for n in nos.values()]
        self.assertEqual(len(nomes), len(set(nomes)), "a mesma conta não se repete na figura")

    def test_blocos_nao_se_sobrepoem_e_cabem_na_largura(self):
        p = self.m.planejar(caso_pulverizado(), dpi=200)
        por_col = {}
        for n in p["nos"].values():
            self.assertGreaterEqual(n["x"], 0)
            self.assertLessEqual(n["x"] + n["w"], p["largura"])
            por_col.setdefault(n["col"], []).append((n["x"], n["x"] + n["w"]))
        for faixa in por_col.values():
            faixa.sort()
            for (_, fim), (ini, _) in zip(faixa, faixa[1:]):
                self.assertLess(fim, ini)

    def test_altura_cabe_numa_pagina_a4(self):
        for txs in (caso_simples(), caso_pulverizado(), caso_profundo(6), caso_profundo(10)):
            p = self.m.planejar(txs, dpi=300)
            self.assertLessEqual(p["altura"] / p["largura"], self.m.ALTURA_MAX_POL / self.m.LARGURA_POL + 1e-6)

    def test_ate_5_camadas_o_texto_fica_legivel_sem_aviso(self):
        for txs in (caso_simples(), caso_pulverizado(), caso_profundo(5)):
            self.assertGreaterEqual(self.m.planejar(txs, dpi=300)["escala"], self.m.ESCALA_MIN)
            err = io.StringIO()
            with tempfile.TemporaryDirectory(prefix="cpj-fl04-") as tmp, redirect_stderr(err):
                self.m.desenhar_diagrama(txs, Path(tmp) / "f.png", dpi=100)
            self.assertEqual(err.getvalue(), "")

    def test_figura_alta_demais_avisa_em_vez_de_falhar(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory(prefix="cpj-fl04-") as tmp, redirect_stderr(err):
            self.m.desenhar_diagrama(caso_profundo(22), Path(tmp) / "f.png", dpi=100)
            self.assertTrue((Path(tmp) / "f.png").is_file())
        self.assertIn("página A4", err.getvalue())


class TesteAgrupamento(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_camada_com_mais_de_4_contas_vira_bloco_agrupado(self):
        p = self.m.planejar(caso_pulverizado(), dpi=200)
        camada2 = [n for n in p["nos"].values() if n["col"] == 2]
        self.assertLessEqual(len(camada2), 4)
        grupos = [n for n in camada2 if n["tipo"] == "agrupado"]
        self.assertEqual(len(grupos), 1)
        self.assertEqual(len(grupos[0]["membros"]), 4)

    def test_agrupamento_nao_perde_valor(self):
        txs = caso_pulverizado()
        p = self.m.planejar(txs, dpi=200)
        self.assertEqual(sum(sum(t["_valor"] for t in a["txs"]) for a in p["arestas"]), sum(t["_valor"] for t in txs))
        recebido = sum(n["entra"] for n in p["nos"].values() if n["col"] == 2)
        self.assertEqual(recebido, sum(t["_valor"] for t in txs if t["camada"] == "2"))

    def test_rotulo_agrupado_traz_soma_quantidade_e_fls(self):
        texto, _ = textos_desenhados(self.m, caso_pulverizado())
        soma = sum(Decimal(1000 - i * 10) for i in range(3, 7))
        self.assertIn(self.m._brl(soma) + " em 4 transações", texto)
        self.assertIn("fls. 34, 35, 36, 37", texto)


class TesteConteudo(unittest.TestCase):
    def setUp(self):
        self.m = modulo()

    def test_ordem_cronologica_por_data_hora_e_seq(self):
        txs = [tx("A", "B", "10", "1", "12/03/2099", "08:00", "1"),
               tx("A", "C", "10", "1", "10/03/2099", "23:00", "2"),
               tx("A", "D", "10", "1", "10/03/2099", "07:00", "3"),
               tx("A", "E", "10", "1", "", "", "4"),
               tx("A", "F", "10", "1", "2099-03-11", "", "5")]
        self.assertEqual(self.m.ordem_cronologica(txs), [4, 2, 1, 5, 3])

    def test_cada_seta_traz_valor_data_hora_meio_e_fls(self):
        texto, _ = textos_desenhados(self.m, caso_simples())
        for valor, quando, fls in (("R$ 5.000,00", "10/03/2099 09:15", "12"), ("R$ 3.000,00", "10/03/2099 10:40", "14"),
                                   ("R$ 2.000,00", "11/03/2099 08:05", "15"), ("R$ 1.500,00", "12/03/2099 16:30", "20")):
            self.assertIn(valor, texto)
            self.assertIn(quando, texto)
            self.assertIn(f"pág./fls. {fls}", texto)
        self.assertIn("SAQUE", texto)

    def test_cabecalho_traz_total_periodo_e_caso(self):
        texto, _ = textos_desenhados(self.m, caso_simples(), caso_id="OS-1-2099")
        self.assertIn("OS-1-2099", texto)
        self.assertIn("R$ 5.000,00", texto)
        self.assertIn("10/03/2099 a 12/03/2099", texto)

    def test_papeis_dos_atores_sem_atribuir_autoria(self):
        texto, _ = textos_desenhados(self.m, caso_simples())
        self.assertIn("VÍTIMA", texto)
        self.assertIn("CONTA DE PASSAGEM", texto)
        self.assertIn("ÚLTIMO DESTINO DOCUMENTADO", texto)
        for termo in ("AUTOR", "Autor", "autor", "SUSPEITO", "suspeito", "LARANJA", "laranja", "beneficiário final:"):
            self.assertNotIn(termo, texto)

    def test_devolucao_destacada_e_fora_do_total_da_vitima(self):
        txs = caso_simples() + [tx("RECEBEDOR TRES", "VITIMA FICTICIA", "800", "3", "13/03/2099", "11:00", "5",
                                   categoria="devolucao", fls="25")]
        texto, _ = textos_desenhados(self.m, txs)
        self.assertIn("R$ 800,00 (devolução)", texto)
        self.assertIn("DEVOLVIDO", texto)
        self.assertIn("RECEBEU DEVOLUÇÃO", texto)
        p = self.m.planejar(txs, dpi=150)
        self.assertEqual(p["total_vitima"], Decimal("5000"))

    def test_sem_devolucao_nao_menciona_devolucao(self):
        texto, _ = textos_desenhados(self.m, caso_simples())
        self.assertNotIn("DEVOL", texto.upper())


def caso_misto():
    """7 contas na 2ª camada (uma vira bloco agrupado) repassando a FINAL; as de índice ímpar por hipótese."""
    txs = [tx("VITIMA FICTICIA", "RECEBEDOR CENTRAL", "7000", "1", "10/03/2099", "09:00", "1", fls="30")]
    for i in range(7):
        txs.append(tx("RECEBEDOR CENTRAL", f"CONTA {i}", "1000", "2", "10/03/2099", f"10:{i:02d}", str(i + 2), fls=str(31 + i)))
    for i in range(7):
        txs.append(tx(f"CONTA {i}", "FINAL", "900", "3", "11/03/2099", f"11:{i:02d}", str(i + 9), fls=str(50 + i),
                      categoria="hipotese_compativel" if i % 2 else "documentado"))
    return txs


class TesteRevisaoIndependente(unittest.TestCase):
    """Defeitos apontados na revisão independente da FL04."""

    def setUp(self):
        self.m = modulo()

    def test_pix_paralelos_e_cadeia_longa_cabem_na_pagina(self):
        paralelos = [tx("VITIMA FICTICIA", "RECEBEDOR UM", "100", "1", "10/03/2099", f"{9 + i // 60:02d}:{i % 60:02d}",
                        str(i + 1), fls=str(10 + i)) for i in range(60)]
        for txs, dpi in ((paralelos, 300), (paralelos, 100), (caso_profundo(22), 300), (caso_profundo(30), 300)):
            p = self.m.planejar(txs, dpi=dpi)
            self.assertLessEqual(p["altura"], self.m.ALTURA_MAX_POL * dpi + 1)
        p = self.m.planejar(paralelos, dpi=300)
        self.assertEqual(len(p["arestas"]), 1, "60 transações paralelas viram uma seta com a soma")
        self.assertEqual(sum(t["_valor"] for t in p["arestas"][0]["txs"]), Decimal("6000"))

    def test_seta_somada_nunca_mistura_hipotese_documentado_ou_devolucao(self):
        p = self.m.planejar(caso_misto(), dpi=150)
        for a in p["arestas"]:
            cats = {self.m.conferir_fluxo.categoria(t) for t in a["txs"]}
            self.assertEqual(len(cats), 1, a["txs"])
        grupo_final = [a for a in p["arestas"] if a["o"][0] == "grupo"]
        self.assertTrue(any(a["hip"] for a in grupo_final), "hipóteses do grupo saem em seta tracejada própria")

    def test_hipotese_nao_e_somada_como_recebido(self):
        p = self.m.planejar(caso_misto(), dpi=150)
        final = next(n for n in p["nos"].values() if n["nome"] == "FINAL")
        self.assertEqual(final["rec_doc"], Decimal("3600"))
        self.assertEqual(final["rec_hip"], Decimal("2700"))
        texto, _ = textos_desenhados(self.m, caso_misto())
        self.assertIn("recebeu R$ 3.600,00 em 4 transações · por hipótese R$ 2.700,00", texto)
        self.assertIn("recebeu por hipótese R$ 2.700,00", texto)

    def test_rotulo_diz_a_origem_quando_o_bloco_tem_varias_entradas(self):
        texto, _ = textos_desenhados(self.m, caso_misto())
        self.assertIn("de CONTA 0", texto)
        self.assertIn("de CONTA 1", texto)

    def test_devolucao_lancada_na_camada_1_parte_do_recebedor(self):
        txs = [tx("VITIMA FICTICIA", "RECEBEDOR UM", "5000", "1", "10/03/2099", "09:00", "1", fls="12"),
               tx("RECEBEDOR UM", "VITIMA FICTICIA", "800", "1", "10/03/2099", "12:00", "2", categoria="devolucao", fls="13")]
        p = self.m.planejar(txs, dpi=150)
        vitimas = [n["nome"] for n in p["nos"].values() if n["tipo"] == "vitima"]
        self.assertEqual(vitimas, ["VITIMA FICTICIA"])
        self.assertEqual([n["nome"] for n in p["nos"].values()].count("RECEBEDOR UM"), 1)
        self.assertEqual(p["total_vitima"], Decimal("5000"))
        texto, _ = textos_desenhados(self.m, txs)
        self.assertIn("transferiu R$ 5.000,00", texto)
        self.assertNotIn("transferiu R$ 5.800,00", texto)
        self.assertIn("A seta de devolução parte do bloco", texto)
        self.assertEqual(txs[1]["camada"], "1", "a linha do CSV não é alterada")

    def test_devolucao_nao_e_repasse(self):
        txs = caso_simples() + [tx("RECEBEDOR TRES", "VITIMA FICTICIA", "800", "3", "13/03/2099", "11:00", "5",
                                   categoria="devolucao", fls="25")]
        p = self.m.planejar(txs, dpi=150)
        tres = next(n for n in p["nos"].values() if n["nome"] == "RECEBEDOR TRES")
        self.assertEqual(tres["tipo"], "destino")
        self.assertEqual(tres["devolveu"], Decimal("800"))
        texto, _ = textos_desenhados(self.m, txs)
        self.assertIn("devolveu R$ 800,00", texto)
        self.assertNotIn("repassou R$ 800,00", texto)

    def test_texto_longo_nao_transborda_nem_some_sem_reticencias(self):
        d = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        f = self.m._fonte(30)
        for ln in self.m._quebra_total(d, "EMPRESA_FICTICIA_COMERCIO_DE_PRODUTOS_DIVERSOS_LTDA_0", f, 200):
            self.assertLessEqual(d.textlength(ln, font=f), 200)
        n = {"nome": "X", "banco": "BANCO FICTICIO MULTIPLO COOPERATIVO DE CREDITO RURAL S.A.", "conta": "0001/1234567-X",
             "tipo": "destino", "rec_doc": Decimal(1)}
        linhas = [t for t, fonte, _ in self.m._linhas_no(d, n, {"tag": f, "nome": f, "det": f}, 300) if fonte == "det"]
        self.assertIn("0001/1234567-X", linhas, "a agência/conta nunca some")
        self.assertTrue(any(t.startswith("BANCO") and t.endswith("…") for t in linhas), "banco cortado mostra o corte")
        self.assertTrue(all(d.textlength(t, font=f) <= 300 for t in linhas))

    def test_rotulo_somado_separa_fls_e_pagina(self):
        a = {"txs": [dict(tx("A", "B", "10", "1", fls="34"), fonte_pag="134"),
                     dict(tx("A", "B", "10", "1", fls=""), fonte_pag="136")]}
        _, l2, _, _ = self.m._texto_aresta(a, [1, 2], {id(t): i for i, t in enumerate(a["txs"])})
        self.assertIn("fls. 34", l2)
        self.assertIn("pág. 136", l2)
        self.assertNotIn("fls. 34, 136", l2)

    def test_datas_com_ponto_e_ano_de_dois_digitos(self):
        self.assertEqual(self.m._data_hora({"data": "11.03.2099"})[0], (2099, 3, 11))
        self.assertIsNone(self.m._data_hora({"data": "10/03/99"})[0], "século não é suposto")
        texto, _ = textos_desenhados(self.m, [tx("A", "B", "10", "1", "10/03/99"), tx("B", "C", "10", "2", "11.03.2099")])
        self.assertIn("fora do padrão", texto)


class TesteRevisaoRodada2(unittest.TestCase):
    """Pendências da 2ª rodada da revisão independente."""

    def setUp(self):
        self.m = modulo()

    def test_quem_devolve_sem_conta_correspondente_nunca_e_vitima(self):
        for devolvente in ("BANCO FICTICIO (MED)", "RECEBEDOR UM"):
            txs = [tx("VITIMA FICTICIA", "RECEBEDOR UM", "5000", "1", "10/03/2099", "09:00", "1", fls="12"),
                   tx("VITIMA FICTICIA", "RECEBEDOR UM", "100", "1", "10/03/2099", "09:30", "2", fls="13"),
                   tx(devolvente, "VITIMA FICTICIA", "800", "1", "10/03/2099", "12:00", "3", categoria="devolucao", fls="14")]
            txs[0]["destino_ag_conta"], txs[1]["destino_ag_conta"] = "111", "222"  # duas contas: candidato ambíguo
            p = self.m.planejar(txs, dpi=150)
            vitimas = [n["nome"] for n in p["nos"].values() if n["tipo"] == "vitima"]
            self.assertEqual(vitimas, ["VITIMA FICTICIA"], devolvente)
            texto, _ = textos_desenhados(self.m, txs)
            self.assertIn("DEVOLVEU À VÍTIMA", texto)

    def test_kpi_camadas_e_o_maior_valor_do_csv(self):
        txs = [tx("VITIMA FICTICIA", "RECEBEDOR UM", "5000", "1", "10/03/2099", "09:00", "1", fls="12"),
               tx("RECEBEDOR UM", "VITIMA FICTICIA", "800", "1", "10/03/2099", "12:00", "2", categoria="devolucao", fls="13")]
        texto, _ = textos_desenhados(self.m, txs)
        self.assertIn("CAMADAS | 1", texto)

    def test_dia_com_transacao_sem_hora_ordena_pela_seq_e_avisa(self):
        txs = [tx("A", "B", "10", "1", "10/03/2099", "", "1"),
               tx("B", "C", "10", "2", "10/03/2099", "10:00", "2"),
               tx("C", "D", "10", "3", "10/03/2099", "10:01", "3")]
        self.assertEqual(self.m.ordem_cronologica(txs), [1, 2, 3])
        texto, _ = textos_desenhados(self.m, txs)
        self.assertIn("Há transação sem hora", texto)

    def test_linhas_nao_se_encavalam_em_escala_baixa(self):
        p = self.m.planejar(caso_profundo(45), dpi=300)
        lh, pt = p["lh"], p["pt"]
        for v in (5.6, 6.2, 6.3, 6.6, 6.8, 7.6):
            self.assertGreaterEqual(lh(v), pt(v))

    def test_homonimos_no_rotulo_trazem_a_conta(self):
        a = tx("FULANO FICTICIO", "DESTINO X", "100", "2", "10/03/2099", "10:00", "2", fls="20")
        b = tx("FULANO FICTICIO", "DESTINO X", "200", "2", "10/03/2099", "10:05", "3", fls="21")
        a["origem_ag_conta"], b["origem_ag_conta"] = "111", "222"
        v1 = tx("VITIMA FICTICIA", "FULANO FICTICIO", "100", "1", "10/03/2099", "09:00", "1", fls="10")
        v2 = tx("VITIMA FICTICIA", "FULANO FICTICIO", "200", "1", "10/03/2099", "09:01", "4", fls="11")
        v1["destino_ag_conta"], v2["destino_ag_conta"] = "111", "222"
        texto, _ = textos_desenhados(self.m, [v1, v2, a, b])
        self.assertIn("de FULANO FICTICIO (111)", texto)
        self.assertIn("de FULANO FICTICIO (222)", texto)


if __name__ == "__main__":
    unittest.main(verbosity=2)
