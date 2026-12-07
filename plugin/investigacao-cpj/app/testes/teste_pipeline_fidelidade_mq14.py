"""MQ14: integração da fidelidade aos autos na Central e nos procedimentos.
- extração (rotas/comum.processar): segunda leitura local (MQ10) fora do modo rápido e mapa de folhas proposto (MQ12);
- prontidão (tarefas.avaliar_prontidao): gate em modo entrega + conferência inversa (MQ13) + O.S. + revisão + DOCX ->
  02-analise/prontidao.md/.json com PRONTO / PRONTO COM RESSALVAS / NÃO PRONTO, sem trecho dos autos;
- gerar_docx avalia a prontidão sem nunca falhar por causa dela; rota POST/GET /api/casos/<id>/prontidao;
- SKILL.md com a ordem completa (segunda leitura, dupla leitura, mapa, gate em até 3 voltas, conferência inversa, prontidão).
Somente dados fictícios em pastas temporárias; nunca abre casos\\ reais. Uso: python teste_pipeline_fidelidade_mq14.py"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1]
PLUGIN = APP.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "testes"))
os.environ["CPJ_SEM_AUTO_INDEXAR"] = "1"
import tarefas as T  # noqa: E402  (não carrega caso/servidor)
from astra_fixture import AstraFixture  # noqa: E402

CASO = "OS-914-2099"
SIGILO = "MARCADOR-SIGILOSO-DO-TESTE"

TRANSCRICAO = f"""# Transcrição — autos-ficticios.pdf

---
## Página 1
<!-- método: texto-nativo -->

BOLETIM DE OCORRÊNCIA FICTÍCIO
A vítima fictícia relata Pix de R$ 151,63 em 15/02/2026 à conta 0001234-5.
{SIGILO}

---
## Página 2
<!-- método: {{metodo2}} -->

RESPOSTA FICTÍCIA DA INSTITUIÇÃO FINANCEIRA
Transferência Pix de R$ 59,93 em 15/02/2026 para a conta 0009876-1.
"""

CABECALHO = f"""---
caso: {CASO}
versao: 01
ordem_servico: 914/2099
referencia: IPe nº 914001/2099 / Processo nº 0000914-01.2099.8.26.0000
delegado_genero: F
natureza: Estelionato (art. 171, CP)
investigados: Autoria não identificada
vitimas: BELTRANA FICTÍCIA
local: Rua Fictícia, 1, Cidade Fictícia/SP
data_fatos: 15/02/2026
local_data: Cidade Fictícia, SP, 17 de novembro de 2099
data_rodape: 17/11/2099
delegado: Dra. Delegada Fictícia
---
## RESUMO DOS FATOS

A vítima relata transferências a pessoa não identificada, em apuração (pág. 1 do PDF).

## DILIGÊNCIAS REALIZADAS

"""

PAG1 = "Consta Pix de R$ 151,63 em 15/02/2026 à conta 0001234-5 (pág. 1 do PDF)."
PAG2 = "Consta transferência Pix de R$ 59,93 em 15/02/2026 para a conta 0009876-1 (pág. 2 do PDF)."
CONCLUSAO = "\n\n## CONCLUSÃO\n\nA autoria não foi estabelecida, em tese, com os elementos analisados (pág. 2 do PDF).\n"

SOLICITACOES = """# Solicitações da Ordem de Serviço

| Item | Determinação | Fonte | Atendimento | Status |
|:---:|:---|:---|:---|:---:|
| 1 | Analisar as informações da instituição | O.S. p.1 | Diligências | {status} |
"""


class Prontidao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-mq14-")
        self.addCleanup(self.tmp.cleanup)
        self.ws = Path(self.tmp.name)
        self.base = self.ws / "casos" / CASO
        for sub in ("00-originais", "01-extracao/autos-ficticios", "02-analise", "03-relatorios"):
            (self.base / sub).mkdir(parents=True)
        (self.base / "caso.json").write_text(json.dumps({"id": CASO, "status": "minuta"}), encoding="utf-8")
        self.transcricao("texto-nativo")
        self.rel = self.base / "03-relatorios"

    def transcricao(self, metodo2):
        (self.base / "01-extracao/autos-ficticios/transcricao.md").write_text(TRANSCRICAO.replace("{metodo2}", metodo2), encoding="utf-8")

    def completo(self, corpo=PAG1 + " " + PAG2, status_os="ATENDIDA", revisao=True, docx=True):
        (self.rel / "minuta-v01.md").write_text(CABECALHO + corpo + CONCLUSAO, encoding="utf-8")
        (self.base / "02-analise/solicitacoes-os.md").write_text(SOLICITACOES.format(status=status_os), encoding="utf-8")
        if revisao:
            (self.rel / "revisao-v01.md").write_text("# Revisão independente fictícia\nResultado: aprovada.\n", encoding="utf-8")
        if docx:
            (self.rel / f"RELATORIO-{CASO}-v01.docx").write_bytes(b"docx ficticio")

    def avaliar(self):
        r = T.avaliar_prontidao(str(self.ws), CASO)
        md = (self.base / "02-analise/prontidao.md").read_text(encoding="utf-8")
        js = json.loads((self.base / "02-analise/prontidao.json").read_text(encoding="utf-8"))
        self.assertEqual(js["status"], r["status"])
        self.assertEqual(js["schema"], "cpj-prontidao/1")
        self.assertIn(r["status"], md.splitlines()[2])
        for proibido in (SIGILO, "151,63", "59,93", "0001234-5", "0009876-1"):     # só contagens, códigos e nomes de arquivo
            self.assertNotIn(proibido, md)
            self.assertNotIn(proibido, json.dumps(js, ensure_ascii=False))
        return r

    def test_tudo_conferido_e_pronto(self):
        self.completo()
        r = self.avaliar()
        self.assertEqual(r["status"], "PRONTO", r)
        self.assertEqual((r["bloqueios"], r["ressalvas"]), ([], []))
        self.assertEqual(r["verificado"]["gate"]["bloqueia"], 0)
        self.assertGreaterEqual(r["verificado"]["gate"]["confirmados"], 4)
        self.assertEqual(r["verificado"]["conferencia_inversa"]["omitidos"], 0)
        self.assertTrue((self.rel / "conferencia-v01.json").is_file())
        self.assertTrue((self.rel / "conferencia-inversa-v01.json").is_file())

    def test_sem_revisao_docx_e_solicitacoes_fica_pronto_com_ressalvas(self):
        self.completo(revisao=False, docx=False)
        (self.base / "02-analise/solicitacoes-os.md").unlink()
        r = self.avaliar()
        self.assertEqual(r["status"], "PRONTO COM RESSALVAS")
        texto = " ".join(r["ressalvas"])
        for termo in ("Revisão independente", "DOCX", "solicitacoes-os.md"):
            self.assertIn(termo, texto)

    def test_item_da_os_pendente_e_ressalva(self):
        self.completo(status_os="PENDENTE — falta extrato")
        r = self.avaliar()
        self.assertEqual(r["status"], "PRONTO COM RESSALVAS")
        self.assertTrue(any("O.S." in x for x in r["ressalvas"]))

    def test_dado_financeiro_dos_autos_ausente_da_minuta_e_ressalva(self):
        self.completo(corpo=PAG1)
        r = self.avaliar()
        self.assertEqual(r["status"], "PRONTO COM RESSALVAS", r)
        self.assertGreaterEqual(r["verificado"]["conferencia_inversa"]["omitidos"], 1)
        self.assertTrue(any("Conferência inversa" in x for x in r["ressalvas"]))

    def test_pagina_citada_ainda_a_conferir_e_ressalva(self):
        self.transcricao("ocr-tesseract | confiança OCR 50% | ⚠ CONFERIR")
        self.completo()
        r = self.avaliar()
        self.assertEqual(r["status"], "PRONTO COM RESSALVAS", r)
        self.assertTrue(any("a conferir" in x for x in r["ressalvas"]))

    def test_valor_que_nao_esta_nos_autos_bloqueia(self):
        self.completo(corpo=PAG1.replace("151,63", "999,99") + " " + PAG2)
        r = self.avaliar()
        self.assertEqual(r["status"], "NÃO PRONTO")
        self.assertTrue(any("Gate de entrega" in x for x in r["bloqueios"]))

    def test_sem_minuta_nao_pronto(self):
        r = self.avaliar()
        self.assertEqual(r["status"], "NÃO PRONTO")
        self.assertIsNone(r["minuta"])

    def test_caso_invalido_e_recusado(self):
        for ruim in ("../fora", "OS 1", "", "a/b"):
            with self.assertRaises(ValueError):
                T.avaliar_prontidao(str(self.ws), ruim)

    def test_cli_imprime_status_e_retorna_1_quando_nao_pronto(self):
        cmd = [sys.executable, "-B", "-X", "utf8", str(APP / "tarefas.py"), "prontidao", CASO, "--ws", str(self.ws)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("NÃO PRONTO", r.stdout)
        self.completo()
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PRONTO", r.stdout)


class DocxAvaliaProntidao(unittest.TestCase):
    def test_docx_traz_o_status_e_nunca_falha_por_causa_da_prontidao(self):
        with patch.object(T, "_gerar_docx_sem_prontidao", return_value={"docx": "RELATORIO-X-v01.docx", "pendentes": ""}):
            with patch.object(T, "avaliar_prontidao", return_value={"status": "PRONTO COM RESSALVAS"}) as av:
                out = T.gerar_docx("ws-ficticio", "OS-1-2099", "minuta-v01.md")
            av.assert_called_once_with("ws-ficticio", "OS-1-2099")
            self.assertEqual((out["docx"], out["prontidao"]), ("RELATORIO-X-v01.docx", "PRONTO COM RESSALVAS"))
            with patch.object(T, "avaliar_prontidao", side_effect=RuntimeError("falha fictícia")):
                out = T.gerar_docx("ws-ficticio", "OS-1-2099", "minuta-v01.md")
            self.assertEqual(out["docx"], "RELATORIO-X-v01.docx")
            self.assertIn("Prontidão não avaliada", out["prontidao_erro"])

    def test_erro_do_docx_continua_propagando(self):
        with patch.object(T, "_gerar_docx_sem_prontidao", side_effect=RuntimeError("Falha ao gerar")), \
                patch.object(T, "avaliar_prontidao") as av:
            with self.assertRaises(RuntimeError):
                T.gerar_docx("ws-ficticio", "OS-1-2099", "minuta-v01.md")
            av.assert_not_called()


class CentralFidelidade(AstraFixture, unittest.TestCase):
    def processar(self, modo):
        from rotas import comum
        doc, arq = f"doc-{modo}", f"doc-{modo}.pdf"
        (self.ws / "casos" / self.caso / "00-originais" / arq).write_bytes(b"%PDF-1.4 ficticio")
        chamadas = []

        def rodar(cmd, *a, **k):
            chamadas.append([str(c) for c in cmd])
            return '{"paginas": 1}' if str(cmd[1]).endswith("diagnostico.py") else ""
        with patch.object(comum, "rodar", side_effect=rodar):
            comum.processar({"caso": self.caso, "doc": doc, "arquivo": arq, "modo": modo, "usuario": "astra_ficticio"})
        return chamadas

    def test_extracao_inteligente_pede_segunda_leitura_e_mapa_de_folhas(self):
        ch = self.processar("inteligente")
        extrair = next(c for c in ch if c[1].endswith("extrair.py"))
        self.assertIn("--segunda-leitura", extrair)
        mapa = [c for c in ch if c[1].endswith("mapa_folhas.py")]
        self.assertEqual(len(mapa), 1)
        self.assertEqual(Path(mapa[0][mapa[0].index("--extracao") + 1]), self.ws / "casos" / self.caso / "01-extracao")

    def test_modo_rapido_nao_faz_segunda_leitura(self):
        extrair = next(c for c in self.processar("rapido") if c[1].endswith("extrair.py"))
        self.assertNotIn("--segunda-leitura", extrair)

    def test_mapa_proposto_real_substitui_a_proposta_anterior(self):
        from rotas import comum
        caso = "OS-902-2099"
        pasta = self.ws / "casos" / caso / "01-extracao" / "autos"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "transcricao.md").write_text("# T\n\n---\n## Página 1\n<!-- método: texto-nativo -->\n\nTexto fictício\nFls. 7\n\n---\n"
                                              "## Página 2\n<!-- método: texto-nativo -->\n\nOutro texto fictício\nFls. 8\n", encoding="utf-8")
        destino = self.ws / "casos" / caso / "02-analise" / "mapa-folhas-proposto.md"
        self.assertEqual(Path(comum.gerar_mapa_proposto(caso)), destino)
        self.assertTrue(destino.with_suffix(".json").is_file())
        primeiro = destino.read_text(encoding="utf-8")
        self.assertIn("| 7 |", primeiro)
        self.assertEqual(Path(comum.gerar_mapa_proposto(caso)), destino)      # reprocessamento substitui, sem erro
        self.assertEqual([p.name for p in destino.parent.glob(".mapa-folhas-*")], [])

    def test_rota_de_prontidao(self):
        r = self.post(f"/api/casos/{self.caso}/prontidao", {})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        self.assertEqual(r.json["status"], "NÃO PRONTO")
        g = self.client.get(f"/api/casos/{self.caso}/prontidao")
        self.assertEqual((g.status_code, g.json["status"]), (200, "NÃO PRONTO"))
        self.assertEqual(self.post("/api/casos/..%2Ffora/prontidao", {}).status_code in (400, 404), True)


class Procedimentos(unittest.TestCase):
    def ler(self, skill):
        return (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")

    def test_extracao_documenta_segunda_e_dupla_leitura(self):
        t = self.ler("pdf-autos-policiais")
        for termo in ("--segunda-leitura", "ocr_reforcado.py", "dupla_leitura.py", "[dígito incerto]", "CAIXA ALTA"):
            self.assertIn(termo, t)

    def test_analise_comeca_pelas_paginas_fracas_e_pelo_mapa(self):
        t = self.ler("analise-ip-fraude")
        for termo in ("dupla_leitura.py", "mapa_folhas.py", "mesmo executor"):
            self.assertIn(termo, t)

    def test_relatorio_tem_gate_em_ate_tres_voltas_inversa_e_prontidao(self):
        t = self.ler("relatorio-ip-fraude")
        for termo in ("3 voltas", "conferir_inverso.py", "prontidao", "PRONTO COM RESSALVAS", "NÃO PRONTO"):
            self.assertIn(termo, t)


if __name__ == "__main__":
    unittest.main(verbosity=2)
