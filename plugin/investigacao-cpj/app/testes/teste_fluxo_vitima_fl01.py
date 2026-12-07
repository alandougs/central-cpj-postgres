"""FL01 — regra 25 (caminho do dinheiro da vítima, fluxograma obrigatório) e regra 26 (qualificação a levantar).

Somente dados fictícios, em pastas temporárias. Nenhum caso real é lido ou escrito.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document
from docx.shared import RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = ROOT / "plugin/investigacao-cpj/skills/relatorio-ip-fraude/scripts"
GERADOR = SCRIPTS / "gerar_docx.py"
CONFERIDOR = SCRIPTS / "conferir_minuta.py"
sys.path.insert(0, str(SCRIPTS))
import conferir_fluxo  # noqa: E402

CAB = "seq;data;hora;valor;origem_titular;destino_titular;origem_banco;destino_banco;camada;categoria_vinculo;fonte_pag;fls;observacoes\n"
# Formato de um caso real com valores colaterais, mas com nomes e números fictícios.
COLATERAL = CAB + (
    "1;01/01/2026;10:00;500.00;VITIMA FICTICIA;RECEBEDOR UM;BANCO A;BANCO B;1;documentado;5;5;\n"
    "2;01/01/2026;10:10;499.99;RECEBEDOR UM;RECEBEDOR DOIS;BANCO B;BANCO C;2;documentado;6;6;\n"
    "3;01/01/2026;13:00;900.00;RECEBEDOR DOIS;TERCEIRO FICTICIO;BANCO C;BANCO D;3;movimentacao_posterior_sem_individualizacao;7;7;Mistura de créditos.\n"
    "4;05/01/2026;09:00;2000.00;RECEBEDOR DOIS;TERCEIRO FICTICIO;BANCO C;BANCO D;3;movimentacao_posterior_sem_individualizacao;7;7;Mistura de créditos.\n"
)
EXCEDE = CAB + (
    "1;01/01/2026;10:00;500.00;VITIMA FICTICIA;RECEBEDOR UM;BANCO A;BANCO B;1;documentado;5;5;\n"
    "2;01/01/2026;10:10;499.99;RECEBEDOR UM;RECEBEDOR DOIS;BANCO B;BANCO C;2;documentado;6;6;\n"
    "3;01/01/2026;13:00;900.00;RECEBEDOR DOIS;TERCEIRO FICTICIO;BANCO C;BANCO D;3;documentado;7;7;\n"
)
CORRIGIDO = CAB + (
    "1;01/01/2026;10:00;500.00;VITIMA FICTICIA;RECEBEDOR UM;BANCO A;BANCO B;1;documentado;5;5;\n"
    "2;01/01/2026;10:10;499.99;RECEBEDOR UM;RECEBEDOR DOIS;BANCO B;BANCO C;2;documentado;6;6;\n"
    "3;01/01/2026;10:30;499.99;RECEBEDOR DOIS;TERCEIRO FICTICIO;BANCO C;BANCO D;3;hipotese_compativel;7;7;"
    "Saída de 900,00 logo após o crédito; só a parcela da vítima; conciliação de saldo pendente.\n"
)


def codigos(achados, nivel=None):
    return {a["codigo"] for a in achados if nivel is None or a["nivel"] == nivel}


class TesteRegraFluxo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-fl01-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def csv(self, texto):
        p = self.dir / "fluxo-financeiro.csv"
        p.write_text(texto, encoding="utf-8-sig")
        return str(p)

    def test_colateral_bloqueia(self):
        self.assertIn("FLUXO_CATEGORIA_INVALIDA", codigos(conferir_fluxo.verificar(self.csv(COLATERAL), {}), "BLOQUEIA"))

    def test_saida_maior_que_parcela_bloqueia_mesmo_sem_categoria(self):
        self.assertIn("FLUXO_EXCEDE_PARCELA", codigos(conferir_fluxo.verificar(self.csv(EXCEDE), {}), "BLOQUEIA"))

    def test_hipotese_com_parcela_da_vitima_passa_como_revisar(self):
        ach = conferir_fluxo.verificar(self.csv(CORRIGIDO), {})
        self.assertEqual(codigos(ach, "BLOQUEIA"), set())
        self.assertIn("FLUXO_HIPOTESE", codigos(ach, "REVISAR"))

    def test_sem_camada_bloqueia(self):
        sem = "\n".join(";".join(c for i, c in enumerate(l.split(";")) if i != 8) for l in EXCEDE.strip().split("\n")) + "\n"
        self.assertIn("FLUXO_SEM_CAMADA", codigos(conferir_fluxo.verificar(self.csv(sem), {}), "BLOQUEIA"))

    def test_repasse_sem_encadeamento_bloqueia(self):
        orfao = CAB + "1;01/01/2026;;100.00;VITIMA FICTICIA;RECEBEDOR UM;A;B;1;documentado;5;5;\n" \
                      "2;01/01/2026;;100.00;OUTRA PESSOA;RECEBEDOR DOIS;C;D;2;documentado;6;6;\n"
        self.assertIn("FLUXO_SEM_ENCADEAMENTO", codigos(conferir_fluxo.verificar(self.csv(orfao), {}), "BLOQUEIA"))

    def test_hipotese_mal_formada_bloqueia(self):
        na_camada1 = CAB + "1;01/01/2026;;100.00;VITIMA FICTICIA;RECEBEDOR UM;A;B;1;hipotese_compativel;5;5;obs\n"
        sem_obs = CORRIGIDO.replace("Saída de 900,00 logo após o crédito; só a parcela da vítima; conciliação de saldo pendente.", "")
        self.assertNotEqual(sem_obs, CORRIGIDO)
        self.assertIn("FLUXO_HIPOTESE_INVALIDA", codigos(conferir_fluxo.verificar(self.csv(na_camada1), {}), "BLOQUEIA"))
        self.assertIn("FLUXO_HIPOTESE_INVALIDA", codigos(conferir_fluxo.verificar(self.csv(sem_obs), {}), "BLOQUEIA"))

    def test_sem_csv_exige_justificativa(self):
        self.assertIn("FLUXO_AUSENTE", codigos(conferir_fluxo.verificar(None, {}), "BLOQUEIA"))
        self.assertIn("FLUXO_AUSENTE", codigos(conferir_fluxo.verificar(None, {"fluxograma_dispensa": "curta"}), "BLOQUEIA"))
        ach = conferir_fluxo.verificar(None, {"fluxograma_dispensa": "autos sem nenhum dado bancário ou de pagamento"})
        self.assertEqual(codigos(ach, "BLOQUEIA"), set())
        self.assertIn("FLUXO_DISPENSADO", codigos(ach, "REVISAR"))

    # --- achados da revisão independente (M1–M6, B5) ---
    C2 = "seq;valor;origem_titular;destino_titular;camada;categoria_vinculo;observacoes\n"

    def v(self, corpo, meta=None, enc="utf-8-sig"):
        p = self.dir / "f.csv"
        p.write_text(self.C2 + corpo, encoding=enc)
        return conferir_fluxo.verificar(str(p), meta or {})

    def test_categoria_fora_da_lista_bloqueia(self):
        for cat in ("contexto", "tentativa_rejeitada", "saldo_preexistente", "sem individualização", "não_vinculado"):
            with self.subTest(cat=cat):
                ach = self.v(f"1;100;VITIMA;A;1;documentado;\n2;50;A;B;2;{cat};\n")
                self.assertIn("FLUXO_CATEGORIA_INVALIDA", codigos(ach, "BLOQUEIA"))

    def test_categorias_aceitas(self):
        ach = self.v("1;100;VITIMA;A;1;Documentado;\n2;0.01;A;VITIMA;2;devolução;\n3;99.99;A;B;2;;\n")
        self.assertEqual(codigos(ach, "BLOQUEIA"), set())

    def test_hipotese_com_acento_e_reconhecida(self):
        ach = self.v("1;100;VITIMA;A;1;documentado;\n2;50;A;B;2;Hipótese compatível;valor e horário compatíveis\n")
        self.assertIn("FLUXO_HIPOTESE", codigos(ach, "REVISAR"))
        self.assertEqual(codigos(ach, "BLOQUEIA"), set())

    def test_origem_da_camada1_que_nao_e_vitima_e_apontada(self):
        corpo = "1;500;VITIMA FICTICIA;MULA A;1;;\n2;400;TERCEIRO QUALQUER;MULA A;1;;\n3;900;MULA A;MULA B;2;;\n"
        ach = self.v(corpo, {"vitimas": "VÍTIMA FICTÍCIA"})
        alvo = [a for a in ach if a["codigo"] == "FLUXO_ORIGEM_NAO_VITIMA"]
        self.assertEqual([a["dado"] for a in alvo], ["TERCEIRO QUALQUER"])

    def test_convergencia_da_vitima_na_mesma_conta_nao_bloqueia(self):
        ach = self.v("1;100;VITIMA;X;1;;\n2;200;VITIMA;A;1;;\n3;200;A;X;2;;\n4;300;X;Z;3;;\n")
        self.assertEqual(codigos(ach, "BLOQUEIA"), set())

    def test_excede_parcela_acumulada_bloqueia(self):
        ach = self.v("1;100;VITIMA;X;1;;\n2;200;VITIMA;A;1;;\n3;200;A;X;2;;\n4;350;X;Z;3;;\n")
        self.assertIn("FLUXO_EXCEDE_PARCELA", codigos(ach, "BLOQUEIA"))

    def test_pontuacao_nao_quebra_e_titular_vazio_bloqueia(self):
        self.assertEqual(codigos(self.v("1;100;VITIMA;EMPRESA LTDA.;1;;\n2;100;EMPRESA LTDA;B;2;;\n"), "BLOQUEIA"), set())
        self.assertIn("FLUXO_SEM_ENCADEAMENTO", codigos(self.v("1;100;VITIMA;;1;;\n2;100;;B;2;;\n"), "BLOQUEIA"))

    def test_milhar_sem_centavos(self):
        self.assertEqual(codigos(self.v("1;1.500;VITIMA;A;1;;\n2;1.500,00;A;B;2;;\n"), "BLOQUEIA"), set())

    def test_csv_do_excel_em_ansi_e_ilegivel_e_nao_ausente(self):
        ach = self.v("1;100;VÍTIMA;A;1;;\n", enc="cp1252")
        self.assertEqual(codigos(ach, "BLOQUEIA"), {"FLUXO_ILEGIVEL"})
        self.assertEqual(conferir_fluxo.estado_csv(str(self.dir / "f.csv")), "ilegivel")

    # --- achados da segunda revisão independente ---
    def test_vitimas_separadas_por_E_maiusculo(self):
        corpo = "1;100;MARIA SILVA;A;1;;\n2;100;JOAO SOUZA;A;1;;\n"
        ach = self.v(corpo, {"vitimas": "MARIA SILVA E JOAO SOUZA"})
        self.assertNotIn("FLUXO_ORIGEM_NAO_VITIMA", codigos(ach))

    def test_sem_vitimas_no_cabecalho_avisa(self):
        self.assertIn("FLUXO_ORIGEM_NAO_VITIMA", codigos(self.v("1;100;VITIMA;A;1;;\n"), "REVISAR"))

    def test_separador_decidido_pelo_cabecalho(self):
        obs = "obs, com, muitas, virgulas, a, b, c, d, e, f, g"
        ach = self.v(f"1;100;VITIMA;A;1;;{obs}\n2;100;A;B;2;;{obs}\n")
        self.assertNotIn("FLUXO_AUSENTE", codigos(ach))
        self.assertEqual(codigos(ach, "BLOQUEIA"), set())

    def test_parcela_so_conta_o_recebido_antes_do_repasse(self):
        # X recebe 100 na camada 1, repassa 300 na camada 2 e só recebe mais 200 na camada 4: excede na camada 2.
        corpo = ("1;100;VITIMA;X;1;;\n2;300;X;Y;2;;\n3;200;VITIMA;P;1;;\n4;200;P;Q;2;;\n"
                 "5;200;Q;R;3;;\n6;200;R;X;4;;\n")
        self.assertIn("FLUXO_EXCEDE_PARCELA", codigos(self.v(corpo), "BLOQUEIA"))

    def test_formato_americano_de_valor(self):
        self.assertEqual(codigos(self.v('1;"1,500.00";VITIMA;A;1;;\n2;1500;A;B;2;;\n'), "BLOQUEIA"), set())

    def test_categoria_invalida_em_linha_sem_valor_valido_bloqueia(self):
        ach = self.v("1;100;VITIMA;A;1;;\n2;900,00 D;A;B;2;colateral;\n")
        self.assertIn("FLUXO_CATEGORIA_INVALIDA", codigos(ach, "BLOQUEIA"))


class TesteIntegracao(unittest.TestCase):
    """gerar_docx.py e conferir_minuta.py em workspace temporário."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-fl01-ws-")
        self.addCleanup(self.tmp.cleanup)
        self.ws = Path(self.tmp.name)
        self.caso = self.ws / "casos/OS-FAKE-2026"
        self.rel = self.caso / "03-relatorios"
        self.rel.mkdir(parents=True)
        (self.caso / "02-analise").mkdir()
        self.csv = self.caso / "02-analise/fluxo-financeiro.csv"
        ext = self.caso / "01-extracao/doc"
        ext.mkdir(parents=True)
        (ext / "transcricao.md").write_text("## Página 1\nTexto fictício.\n", encoding="utf-8")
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
        self.env = {**os.environ, "CPJ_WORKSPACE": str(self.ws), "PYTHONUTF8": "1", "CPJ_SEM_AUTO_INDEXAR": "1"}
        self.env.pop("CPJ_WORKSPACES", None)

    def minuta(self, extra_cab="", corpo="Relato fictício."):
        p = self.rel / "minuta-v01.md"
        p.write_text("---\nordem_servico: FAKE/2026\nreferencia: IPe nº 1 / Processo nº 2\n" + extra_cab +
                     "---\n## RESUMO DOS FATOS\n" + corpo + "\n## DILIGÊNCIAS REALIZADAS\nAnálise fictícia.\n"
                     "## CONCLUSÃO\nConclusão fictícia.\n", encoding="utf-8")
        return p

    def gerar(self, minuta, *opcoes):
        saida = self.rel / "saida.docx"
        p = subprocess.run([sys.executable, str(GERADOR), str(minuta), "--saida", str(saida), "--modelo", str(self.modelo), *opcoes],
                           cwd=self.ws, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        return p, saida

    def test_docx_sem_fluxograma_e_sem_justificativa_nao_sai(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta(), "--sem-fluxograma")
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertIn("FLUXOGRAMA AUSENTE", p.stderr)
        self.assertFalse(saida.exists())

    def test_docx_sem_fluxograma_com_justificativa_sai(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta("fluxograma_dispensa: figura entregue em anexo separado pelo investigador\n"), "--sem-fluxograma")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(saida.exists())

    def test_docx_padrao_insere_fluxograma_com_hipotese(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta())
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("Fluxograma do Caminho do Dinheiro", "\n".join(x.text for x in Document(saida).paragraphs))
        self.assertTrue((self.rel / "FLUXO-FINANCEIRO-OS-FAKE-2026.png").exists())

    def test_qualificacao_sai_em_caixa_alta_negrito_vermelho(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta(corpo="A empresa EMPRESA FICTICIA LTDA [inserir qualificação: Empresa Ficticia Ltda] recebeu o valor."))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        runs = [r for par in Document(saida).paragraphs for r in par.runs if "QUALIFICA" in r.text.upper()]
        self.assertTrue(runs, "marcador não chegou ao DOCX")
        r = runs[0]
        self.assertEqual(r.text, "[INSERIR QUALIFICAÇÃO: EMPRESA FICTICIA LTDA]")
        self.assertTrue(r.bold)
        self.assertEqual(r.font.color.rgb, RGBColor(255, 0, 0))

    def conferir(self, minuta):
        p = subprocess.run([sys.executable, str(CONFERIDOR), "OS-FAKE-2026", "--minuta", str(minuta),
                            "--extracao", str(self.caso / "01-extracao"), "--modo", "entrega"],
                           cwd=self.ws, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        res = json.loads((self.rel / "conferencia-v01.json").read_text(encoding="utf-8"))
        return p, res

    def test_gate_bloqueia_colateral_e_falta_de_csv(self):
        self.csv.write_text(COLATERAL, encoding="utf-8-sig")
        p, res = self.conferir(self.minuta())
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("FLUXO_CATEGORIA_INVALIDA", codigos(res["achados"], "BLOQUEIA"))
        self.csv.unlink()  # como na Central: sem CSV, --fluxo não é passado; o gate procura o caminho padrão do caso
        p, res = self.conferir(self.minuta())
        self.assertIn("FLUXO_AUSENTE", codigos(res["achados"], "BLOQUEIA"))

    def test_gate_qualificacao_e_aviso_nao_bloqueio(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, res = self.conferir(self.minuta(corpo="A empresa EMPRESA FICTICIA LTDA [INSERIR QUALIFICAÇÃO: EMPRESA FICTICIA LTDA] recebeu o valor."))
        self.assertIn("QUALIFICACAO_A_INSERIR", codigos(res["achados"], "REVISAR"))
        self.assertNotIn("PENDENTE", codigos(res["achados"], "BLOQUEIA"))

    def test_gate_marcador_sem_dois_pontos_tambem_avisa(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, res = self.conferir(self.minuta(corpo="A empresa EMPRESA FICTICIA LTDA [INSERIR QUALIFICAÇÃO] recebeu o valor."))
        self.assertIn("QUALIFICACAO_A_INSERIR", codigos(res["achados"], "REVISAR"))

    def test_gate_procura_csv_ao_lado_da_minuta(self):
        self.csv.write_text(COLATERAL, encoding="utf-8-sig")
        outro = Path(tempfile.mkdtemp(prefix="cpj-fl01-outro-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(outro, ignore_errors=True))
        (outro / "casos").mkdir()
        self.env["CPJ_WORKSPACE"] = str(outro)  # workspace sem este caso: o CSV deve vir da pasta da minuta
        p, res = self.conferir(self.minuta())
        self.assertIn("FLUXO_CATEGORIA_INVALIDA", codigos(res["achados"], "BLOQUEIA"))
        self.assertNotIn("FLUXO_AUSENTE", codigos(res["achados"]))

    def test_marcador_em_negrito_sai_em_caixa_alta(self):
        self.csv.write_text(CORRIGIDO, encoding="utf-8-sig")
        p, saida = self.gerar(self.minuta(corpo="A empresa **[inserir qualificação: empresa ficticia]** recebeu o valor."))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        runs = [r for par in Document(saida).paragraphs for r in par.runs if "QUALIFICA" in r.text.upper()]
        self.assertEqual([r.text for r in runs], ["[INSERIR QUALIFICAÇÃO: EMPRESA FICTICIA]"])
        self.assertTrue(runs[0].bold)
        self.assertEqual(runs[0].font.color.rgb, RGBColor(255, 0, 0))


if __name__ == "__main__":
    unittest.main()
