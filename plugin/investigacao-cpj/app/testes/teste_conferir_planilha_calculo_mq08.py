#!/usr/bin/env python3
"""MQ08 — gate da minuta: valor em notação de planilha na página e cálculo demonstrado na própria frase.

1. Na página, número com ponto seguido de 1 ou 2 dígitos e nada encostado depois (299.8, 151.63, 0.5) é
   decimal e equivale ao valor monetário (R$ 299,80, R$ 151,63). Não vale para milhar brasileiro (1.299),
   3+ casas (12.345), datas, horas e identificadores (10.123.456, 2026-02-15T17:15:47).
2. "R$ a + R$ b (+ ...) = R$ c" ou "R$ a - R$ b = R$ c" na mesma frase, com a aritmética exata, as parcelas
   confirmadas na página citada e c ausente de todas as páginas -> CALCULO_CONFERIDO (OK, em conferidos).
   Qualquer condição falha -> comportamento atual (CALCULO, OUTRA_PAGINA, NAO_LOCALIZADO...).

Pasta temporária com transcrição e minuta fictícias, gate rodado por --minuta/--extracao (sem ID de caso).
Nunca lê casos reais do workspace.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

AQUI = Path(__file__).resolve().parent
SCRIPT = AQUI.parents[1] / "skills" / "relatorio-ip-fraude" / "scripts" / "conferir_minuta.py"
DOC = "planilha-ficticia"

TRANSCRICAO_A = """# Transcrição — planilha-ficticia.pdf

---
## Página 1
<!-- método: texto-nativo -->

RESPOSTA DE INSTITUIÇÃO FICTÍCIA — EXTRATO EM PLANILHA
data;hora;valor;descricao
2026-02-15;17:15:47;299.8;compra
2026-02-16;09:00:01;151.63;pix recebido
2026-02-17;10:30:00;59.93;pix recebido
2026-02-18;11:00:00;0.5;tarifa

---
## Página 2
<!-- método: texto-nativo -->

REGISTRO FICTÍCIO 10.123.456
Quantidade: 1.299 unidades
Índice: 12.345
Carimbo: 2026-02-15T17:15:47
Data: 15.11.2026 e 2026.11.15
Hora precisa: 17:15:47.12
Taxa: 12.5% ao mês
Versão do sistema v1.2

---
## Página 3
<!-- método: texto-nativo -->

OUTRA PLANILHA FICTÍCIA
valor;88.4
"""

TRANSCRICAO_B = """# Transcrição — planilha-ficticia.pdf

---
## Página 1
<!-- método: texto-nativo -->

data;valor;descricao
2026-03-01;221.63;saldo inicial
2026-03-02;70.00;saque
"""

CABECALHO = """---
caso: OS-908-2026
versao: 01
ordem_servico: 908/2026
referencia: IPe nº 908001/2026 / Processo nº 0000908-01.2026.8.26.0000
delegado_genero: F
natureza: Estelionato (art. 171, CP)
investigados: FULANO FICTÍCIO
vitimas: BELTRANA FICTÍCIA
local: Rua Fictícia, 1, Cidade Fictícia/SP
data_fatos: 15/02/2026
local_data: Cidade Fictícia, SP, 17 de novembro de 2026
data_rodape: 17/11/2026
delegado: Dra. Delegada Fictícia
---
## RESUMO DOS FATOS

A vítima relata transferências a pessoa não identificada, em apuração (pág. 1 do PDF).

## DILIGÊNCIAS REALIZADAS

{corpo}

## CONCLUSÃO

Há indícios a apurar, sem elementos, até o momento, para afirmar a autoria (pág. 1 do PDF).
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class TesteConferirPlanilhaCalculoMQ08(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="cpj-gate-mq08-")
        cls.base = Path(cls.temp.name)
        cls.env = {**os.environ, "PYTHONUTF8": "1"}
        cls.env.pop("CPJ_WORKSPACE", None)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def rodar(self, versao, corpo, transcricao=TRANSCRICAO_A, modo="entrega"):
        """Grava transcrição e minuta fictícias, roda o gate e devolve (código de saída, json)."""
        pasta = self.base / f"v{versao}"
        doc = pasta / "01-extracao" / DOC
        doc.mkdir(parents=True)
        (doc / "transcricao.md").write_text(transcricao, encoding="utf-8")
        rel = pasta / "03-relatorios"
        rel.mkdir()
        minuta = rel / f"minuta-v{versao}.md"
        minuta.write_text(CABECALHO.replace("{corpo}", corpo), encoding="utf-8")
        antes = sha(minuta)
        r = subprocess.run([sys.executable, "-B", str(SCRIPT), "--minuta", str(minuta), "--extracao",
                            str(pasta / "01-extracao"), "--modo", modo], capture_output=True, text=True,
                           encoding="utf-8", env=self.env, cwd=str(pasta), timeout=60)
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        self.assertEqual(antes, sha(minuta), "a minuta foi alterada pelo gate")
        res = json.loads((rel / f"conferencia-v{versao}.json").read_text(encoding="utf-8"))
        self.assertEqual(res["schema"], "cpj-conferencia/1")
        chaves = {"nivel", "codigo", "linha", "secao", "tipo", "dado", "citado", "paginas_citadas", "localizado_em",
                  "detalhe", "trecho"}
        for a in res["achados"] + res["conferidos"]:
            self.assertEqual(set(a), chaves)
        return r.returncode, res

    @staticmethod
    def dump(res):
        return json.dumps(res["achados"] + res["conferidos"], ensure_ascii=False, indent=1)

    @staticmethod
    def do_dado(res, dado):
        return [a for a in res["achados"] + res["conferidos"] if a["dado"] == dado]

    def ok(self, res, dado):
        """Códigos OK (nível OK, na lista conferidos) do dado."""
        return {c["codigo"] for c in res["conferidos"] if c["dado"] == dado}

    def assert_nao_ok(self, res, *dados):
        for dado in dados:
            regs = self.do_dado(res, dado)
            self.assertTrue(regs, f"{dado} não avaliado\n" + self.dump(res))
            self.assertFalse(self.ok(res, dado), f"{dado} não podia ser OK\n" + self.dump(res))
            self.assertTrue(all(a["nivel"] != "OK" for a in regs), self.dump(res))

    # ---------- 1. notação de planilha ----------

    def test_a_ponto_decimal_uma_casa_confirma(self):
        cod, res = self.rodar("01", "A planilha registra compra de R$ 299,80 (pág. 1 do PDF).")
        self.assertEqual(self.ok(res, "R$ 299,80"), {"CONFIRMADO"}, self.dump(res))
        conf = [c for c in res["conferidos"] if c["dado"] == "R$ 299,80"][0]
        self.assertEqual(conf["localizado_em"], [f"{DOC} p. 1"])
        self.assertEqual(cod, 0, self.dump(res))

    def test_b_ponto_decimal_duas_casas_confirma(self):
        cod, res = self.rodar("02", "Houve Pix recebido de R$ 151,63 e tarifa de R$ 0,50 (pág. 1 do PDF).")
        self.assertEqual(self.ok(res, "R$ 151,63"), {"CONFIRMADO"}, self.dump(res))
        self.assertEqual(self.ok(res, "R$ 0,50"), {"CONFIRMADO"}, self.dump(res))
        self.assertEqual(cod, 0, self.dump(res))

    def test_c_milhar_brasileiro_nao_e_decimal(self):
        cod, res = self.rodar("03", "Na quantidade não constam R$ 1,30, R$ 1.299,00 nem R$ 12,99 (pág. 2 do PDF).")
        self.assert_nao_ok(res, "R$ 1,30", "R$ 1.299,00", "R$ 12,99")
        self.assertEqual(cod, 1, self.dump(res))

    def test_d_tres_casas_nao_e_decimal(self):
        cod, res = self.rodar("04", "No índice não constam R$ 12,35 nem R$ 12,34 (pág. 2 do PDF).")
        self.assert_nao_ok(res, "R$ 12,35", "R$ 12,34")
        self.assertEqual(cod, 1)

    def test_e_datas_horas_e_identificadores_nao_geram_valor(self):
        dados = ["R$ 15,17", "R$ 17,15", "R$ 15,47", "R$ 10,12", "R$ 123,45", "R$ 23,45", "R$ 15,11",
                 "R$ 11,20", "R$ 2.026,11", "R$ 11,15", "R$ 47,12", "R$ 12,50", "R$ 1,20"]
        cod, res = self.rodar("05", "Na página de registro não constam " + ", ".join(dados) + " (pág. 2 do PDF).")
        self.assert_nao_ok(res, *dados)
        self.assertEqual(res["conferidos"], [], self.dump(res))
        self.assertEqual(cod, 1)

    def test_f_valor_de_planilha_so_em_outra_pagina(self):
        cod, res = self.rodar("06", "Consta lançamento de R$ 88,40 (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 88,40")
        outra = [a for a in res["achados"] if a["dado"] == "R$ 88,40" and a["codigo"] == "OUTRA_PAGINA"]
        self.assertTrue(outra, self.dump(res))
        self.assertEqual(outra[0]["nivel"], "BLOQUEIA")
        self.assertEqual(outra[0]["localizado_em"], [f"{DOC} p. 3"])
        self.assertEqual(cod, 1)

    # ---------- 2. cálculo demonstrado ----------

    def test_g_soma_explicita_conferida(self):
        cod, res = self.rodar("07", "As duas transferências somam R$ 151,63 + R$ 59,93 = R$ 211,56 (pág. 1 do PDF).")
        self.assertEqual(self.ok(res, "R$ 211,56"), {"CALCULO_CONFERIDO"}, self.dump(res))
        calc = [c for c in res["conferidos"] if c["dado"] == "R$ 211,56"][0]
        self.assertEqual(calc["nivel"], "OK")
        self.assertEqual(calc["tipo"], "valor")
        self.assertIn("151,63 + 59,93 = 211,56", calc["detalhe"])
        self.assertIn("conferido em código", calc["detalhe"])
        self.assertEqual(self.ok(res, "R$ 151,63"), {"CONFIRMADO"})
        self.assertEqual(self.ok(res, "R$ 59,93"), {"CONFIRMADO"})
        self.assertFalse([a for a in res["achados"] if a["dado"] == "R$ 211,56"], self.dump(res))
        self.assertEqual(cod, 0, self.dump(res))

    def test_h_conta_errada_nao_confere(self):
        _, res = self.rodar("08", "As duas transferências somam R$ 151,63 + R$ 59,93 = R$ 211,57 (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 211,57")

    def test_i_parcela_ausente_da_pagina_citada(self):
        _, res = self.rodar("09", "Somam R$ 151,63 + R$ 60,00 = R$ 211,63 (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 211,63", "R$ 60,00")
        # parcela que existe, mas em outra página (88.4 está só na pág. 3)
        _, res = self.rodar("10", "Somam R$ 151,63 + R$ 88,40 = R$ 240,03 (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 240,03", "R$ 88,40")

    def test_j_total_sem_expressao_continua_calculo(self):
        _, res = self.rodar("11", "As transferências de R$ 151,63 e R$ 59,93, totalizando R$ 211,56 (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 211,56")
        calc = [a for a in res["achados"] if a["dado"] == "R$ 211,56"]
        self.assertEqual([(a["nivel"], a["codigo"]) for a in calc], [("REVISAR", "CALCULO")], self.dump(res))

    def test_k_subtracao_explicita_conferida(self):
        for versao, sinal in (("12", "-"), ("13", "−")):
            with self.subTest(sinal=sinal):
                cod, res = self.rodar(versao, f"Após o saque restaram R$ 221,63 {sinal} R$ 70,00 = R$ 151,63 "
                                      "(pág. 1 do PDF).", transcricao=TRANSCRICAO_B)
                self.assertEqual(self.ok(res, "R$ 151,63"), {"CALCULO_CONFERIDO"}, self.dump(res))
                self.assertEqual(self.ok(res, "R$ 221,63"), {"CONFIRMADO"})
                self.assertEqual(self.ok(res, "R$ 70,00"), {"CONFIRMADO"})
                self.assertEqual(cod, 0, self.dump(res))
        # ordem invertida (resultado negativo) não confere
        _, res = self.rodar("14", "Restaram R$ 70,00 - R$ 221,63 = R$ 151,63 (pág. 1 do PDF).",
                            transcricao=TRANSCRICAO_B)
        self.assert_nao_ok(res, "R$ 151,63")

    def test_l_digito_incerto_nunca_entra_em_calculo(self):
        _, res = self.rodar("15", "Somam R$ 151,63 + R$ 59,9? = R$ 211,56 [dígito incerto] (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 211,56")
        _, res = self.rodar("16", "Somam R$ 151,63 + R$ 59,93 = R$ 211,5? [dígito incerto] (pág. 1 do PDF).")
        self.assert_nao_ok(res, "R$ 211,5?")

    def test_m_entrega_aprova_confirmados_e_calculo_conferido(self):
        corpo = ("A planilha registra compra de R$ 299,80 (pág. 1 do PDF).\n\n"
                 "Houve dois Pix recebidos, R$ 151,63 + R$ 59,93 = R$ 211,56 (pág. 1 do PDF).")
        cod, res = self.rodar("17", corpo)
        self.assertEqual(cod, 0, self.dump(res))
        self.assertTrue(res["aprovado"])
        self.assertEqual(res["resumo"]["BLOQUEIA"], 0, self.dump(res))
        self.assertEqual(res["resumo"]["REVISAR"], 0, self.dump(res))
        self.assertEqual(res["resumo"]["confirmados"], 4, self.dump(res))
        self.assertEqual(sorted(c["codigo"] for c in res["conferidos"]),
                         ["CALCULO_CONFERIDO", "CONFIRMADO", "CONFIRMADO", "CONFIRMADO"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
