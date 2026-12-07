"""MQ10: segunda leitura local (OpenCV + Tesseract + RapidOCR) com conferência dígito a dígito.
Somente dados e PDFs fictícios em pasta temporária; nunca abre casos\\. Uso: python teste_ocr_reforcado_mq10.py"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1]
SCRIPTS = APP.parent / "skills/pdf-autos-policiais/scripts"
EXTRAIR = SCRIPTS / "extrair.py"
REFORCADO = SCRIPTS / "ocr_reforcado.py"
GERADOR = APP.parent / "skills/pdf-autos-policiais/teste/gerar_pdf_ficticio.py"
sys.path.insert(0, str(SCRIPTS))
import ocr_reforcado as R  # noqa: E402
import qualidade  # noqa: E402

try:
    import rapidocr  # noqa: F401
    TEM_RAPIDOCR = True
except ImportError:
    TEM_RAPIDOCR = False
os.environ["CPJ_SEM_AUTO_INDEXAR"] = "1"
CPF, VALOR, DATA = "123.456.489-09", "1.234,56", "05/10/2026"   # sem o dígito 7: o Tesseract por vezes o lê como "/"
LINHA_1, LINHA_2, LINHA_3 = f"Transferência Pix de R$ {VALOR} em {DATA}", f"CPF {CPF} conta 00012345-6", "Documento fictício sem dados reais"


# ---------------------------------------------------------------------------------------------- fixtures
def _fonte(tam=52):
    from PIL import ImageFont
    try:
        return ImageFont.truetype("C:/Windows/Fonts/arial.ttf", tam)
    except OSError:
        return ImageFont.load_default(size=tam)


def imagem_pagina(linha2=None):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1700, 700), "white")
    d = ImageDraw.Draw(img)
    for i, linha in enumerate((LINHA_1, linha2 or LINHA_2, LINHA_3)):
        d.text((60, 80 + 200 * i), linha, fill="black", font=_fonte())
    return img


def pdf_escaneado(caminho, degradacao=None, linha2=None):
    """degradacao: None (nítida), "iluminacao" (gradiente forte, como foto de tela sob sombra) ou "180" (de cabeça para baixo).
    As duas últimas fazem a leitura comum falhar (confiança ~0-30%) e são recuperáveis pelo reforço."""
    import numpy as np
    from PIL import Image
    img = imagem_pagina(linha2)
    if degradacao:
        a = np.asarray(img).astype("float")
        if degradacao == "iluminacao":
            a = a * np.linspace(0.28, 1.0, a.shape[1])[None, :, None]
        a = np.clip(a * (0.85 if degradacao == "180" else 1.0) + (20 if degradacao == "180" else 0)
                    + np.random.RandomState(7).normal(0, 6, a.shape), 0, 255).astype("uint8")
        img = Image.fromarray(a)
        if degradacao == "180":
            img = img.rotate(180)
    img.save(caminho, "PDF", resolution=200)


def pdf_misto(caminho):
    """Página 1 com texto nativo (CPF e valor), página 2 só imagem."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from pypdf import PdfReader, PdfWriter
    import io
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4); c.setFont("Helvetica", 12)
    c.drawString(72, 800, "TERMO DE DECLARACOES FICTICIO. CPF 000.000.000-00. Valor R$ 999,99 em 01/02/2026.")
    c.drawString(72, 780, "Texto nativo exato: nada aqui pode ser substituido pelo OCR.")
    c.showPage(); c.save()
    tmp = Path(caminho).with_suffix(".img.pdf"); pdf_escaneado(tmp)
    w = PdfWriter()
    for r in (PdfReader(io.BytesIO(buf.getvalue())), PdfReader(str(tmp))):
        for p in r.pages:
            w.add_page(p)
    with open(caminho, "wb") as f:
        w.write(f)


def extrair(pdf, saida, *extra):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(EXTRAIR), str(pdf), "--saida", str(saida), "--sem-reaproveitar", *extra],
                          capture_output=True, text=True, encoding="utf-8", env=dict(os.environ), timeout=900)


def relatorio(r):
    return json.loads(r.stdout[r.stdout.find("{"):])


def estado(saida):
    return json.loads((Path(saida) / ".checkpoint" / "estado.json").read_text(encoding="utf-8"))


def L(texto_t, texto_r="=", conf=92.0, rapid=True):
    """Leitura falsa dos dois motores (`texto_r="="` repete o do Tesseract)."""
    return {"tesseract": {"conf": conf, "texto": texto_t, "palavras": 40, "placar": 3000.0},
            "rapidocr": {"texto": texto_t if texto_r == "=" else texto_r} if rapid else None, "orientacao": 0, "giro": 0.0, "variante": "clahe/psm3"}


def reg(texto, metodo="ocr-tesseract", conf=40.0, n=1):
    r = {"pagina": n, "metodo": metodo, "texto": texto}
    if metodo.startswith("ocr-"):
        r["confianca_media"] = conf
    return r


BASE = "Pix de R$ 1.234,56 em 05/10/2026 para CPF 123.456.789-09, conta corrente aberta conforme os autos do inquérito"


# ---------------------------------------------------------------------------------------------- lógica pura
class NumerosCriticos(unittest.TestCase):
    def test_extrai_tipos_sem_dupla_contagem(self):
        n = R.numeros_criticos("Valor R$ 1.234,56, CPF 123.456.789-09, CNPJ 12.345.678/0001-95, conta 00012345-6, "
                               "às 14:52:38 de 15/02/2026, protocolo 0000000-00.2099.8.26.0000, E12345678202602151234abcdefghijk")
        tipos = [x["tipo"] for x in n]
        for t in ("valor", "cpf", "cnpj", "conta", "hora", "data", "numero", "pix_id"):
            self.assertIn(t, tipos)
        self.assertEqual(tipos.count("cpf"), 1)
        self.assertNotIn("numero", [x["tipo"] for x in R.numeros_criticos("CPF 123.456.789-09")])

    def test_texto_sem_numero_critico(self):
        self.assertEqual(R.numeros_criticos("Documento sem dados, página 3 de 10, 2026"), [])
        self.assertFalse(R.tem_dado_critico("Documento sem dados"))
        self.assertTrue(R.tem_dado_critico("Valor R$ 10,00"))

    def test_comparacao_igual_divergente_e_orfao(self):
        a = R.numeros_criticos("R$ 1.234,56 e CPF 123.456.789-09 e R$ 99,00")
        b = R.numeros_criticos("R$ 1.284,56 e CPF 12345678909")
        c = R.comparar_numeros(a, b)
        self.assertEqual([x["tipo"] for x in c["confirmados"]], ["cpf"])          # separador diferente, mesmos dígitos
        self.assertEqual(len(c["divergentes"]), 1)                                  # 1.234,56 x 1.284,56
        self.assertEqual([x["texto"] for x in c["so_a"]], ["99,00"])
        self.assertEqual(c["so_b"], [])

    def test_mascara_digito_a_digito(self):
        self.assertEqual(R.mascarar_divergente("1.234,56", "1.284,56"), "1.2?4,56")
        self.assertEqual(R.mascarar_divergente("123.456.789-09", "123.456.789-19"), "123.456.789-?9")
        self.assertIn("?", R.mascarar_divergente("1.234,56", "1.2334,56"))           # dígito a mais no outro motor
        self.assertEqual(R.mascarar_divergente("1.234,56", "1.2?4,56").count("?"), 1)

    def test_aplicar_marcas_uma_vez(self):
        x, y = R.numeros_criticos("1.234,56")[0], R.numeros_criticos("1.284,56")[0]
        texto, n = R.aplicar_marcas("Pix de R$ 1.234,56 hoje", [(x, y)])
        self.assertEqual(n, 1)
        self.assertIn("R$ 1.2?4,56 [dígito incerto] hoje", texto)
        _, n2 = R.aplicar_marcas(texto, [(x, y)])
        self.assertEqual(n2, 0)


class DecisaoDaPagina(unittest.TestCase):
    def test_confirmada_libera_pagina_fraca_e_adota_texto_reforcado(self):
        novo, flag, info = R.avaliar_pagina(L(BASE), reg("texto lixo 1.2?4 ###", conf=40.0), "conferir")
        self.assertIsNone(flag)
        self.assertEqual((novo["metodo"], novo["confianca_media"], novo["texto"]), ("ocr-tesseract", 92.0, BASE))
        self.assertEqual(info["decisao"], "confirmada")
        self.assertEqual(info["numeros"]["divergentes"], 0)
        self.assertTrue(info["texto_substituido"])
        self.assertEqual((info["flag_anterior"], info["flag_final"]), ("conferir", None))

    def test_divergente_marca_digito_e_mantem_conferir_mesmo_sem_marca_anterior(self):
        r = BASE.replace("1.234,56", "1.284,56")
        novo, flag, info = R.avaliar_pagina(L(BASE, r), reg(BASE, conf=95.0), None)
        self.assertEqual(flag, "conferir")
        self.assertEqual(info["decisao"], "divergente")
        self.assertIn("R$ 1.2?4,56 [dígito incerto]", novo["texto"])
        self.assertNotIn("1.234,56", novo["texto"])
        self.assertNotIn("1.284,56", novo["texto"])      # nenhum dos dois palpites é apresentado como fato

    def test_numero_visto_por_um_so_motor_nao_libera_nem_completa(self):
        sem_valor = BASE.replace("R$ 1.234,56 ", "")          # o RapidOCR não viu o valor; a data e o CPF continuam iguais
        novo, flag, info = R.avaliar_pagina(L(BASE, sem_valor), reg("lixo", conf=40.0), "conferir")
        self.assertEqual((flag, info["decisao"]), ("conferir", "sem_confirmacao"))
        self.assertEqual((info["numeros"]["so_tesseract"], info["numeros"]["confirmados"]), (1, 2))

    def test_erro_silencioso_da_primeira_leitura_e_corrigido_quando_os_motores_confirmam_outro_numero(self):
        errado = BASE.replace("123.456.789-09", "123.456./89-09")   # 1ª leitura: confiante (95%), sem marca, CPF errado
        antigo = reg(errado, conf=95.0)
        novo, flag, info = R.avaliar_pagina(L(BASE), antigo, None)
        self.assertEqual((flag, info["decisao"]), (None, "confirmada"))
        self.assertEqual(novo["texto"], BASE)
        self.assertTrue(info["numeros_do_texto_anterior_divergiam"])
        # e não troca o texto guardado quando os números coincidem (página inalterada)
        n2, f2, i2 = R.avaliar_pagina(L(BASE), reg(BASE, conf=95.0), None)
        self.assertNotIn("numeros_do_texto_anterior_divergiam", i2)

    def test_confianca_abaixo_do_limiar_nao_libera(self):
        _, flag, info = R.avaliar_pagina(L(BASE, conf=60.0), reg("lixo", conf=20.0), "conferir", conf_min=75.0)
        self.assertEqual((flag, info["decisao"]), ("conferir", "fraca"))

    def test_motor_indisponivel_nao_muda_nada(self):
        antigo = reg("texto antigo", conf=40.0)
        novo, flag, info = R.avaliar_pagina(L(BASE, rapid=False), antigo, "conferir")
        self.assertEqual((novo, flag, info["decisao"]), (antigo, "conferir", "indisponivel"))

    def test_texto_nativo_misto_nunca_e_substituido_nem_liberado(self):
        antigo = reg("Texto nativo exato. R$ 999,99", metodo="texto-nativo+ocr-imagem")
        novo, flag, info = R.avaliar_pagina(L(BASE), antigo, "conferir")
        self.assertEqual((novo, flag, info["decisao"], info["resultado"]), (antigo, "conferir", "misto", "confirmada"))

    def test_pendente_lida_com_clareza_vira_texto_liberado(self):
        novo, flag, info = R.avaliar_pagina(L(BASE), reg("[PENDENTE: transcrição visual]", metodo="pendente-transcricao-visual"), "pendente")
        self.assertIsNone(flag)
        self.assertEqual(novo["texto"], BASE)

    def test_pendente_com_leitura_ruim_continua_pendente_com_texto_original(self):
        antigo = reg("[PENDENTE: transcrição visual]", metodo="pendente-transcricao-visual")
        novo, flag, info = R.avaliar_pagina(L("x y 1", "z", conf=20.0), antigo, "pendente")
        self.assertEqual((flag, novo["texto"]), ("pendente", "[PENDENTE: transcrição visual]"))

    def test_pagina_ja_boa_e_confirmada_fica_inalterada(self):
        antigo = reg(BASE, conf=95.0)
        novo, flag, info = R.avaliar_pagina(L(BASE + " texto extra do reforço"), antigo, None)
        self.assertEqual((novo, flag, info["decisao"], info["texto_substituido"]), (antigo, None, "confirmada", False))


class Selecao(unittest.TestCase):
    def test_quem_entra_e_quem_fica_de_fora(self):
        pag = {
            "1": {"reg": reg("Texto nativo R$ 10,00", "texto-nativo"), "flag": None},                       # nativa exata: fora
            "2": {"reg": reg("misto R$ 10,00", "texto-nativo+ocr-imagem"), "flag": "conferir"},             # só relatório
            "3": {"reg": reg("ocr com valor R$ 10,00", conf=90.0), "flag": None},                           # OCR com dado crítico
            "4": {"reg": reg("ocr sem dado crítico", conf=90.0), "flag": None},                             # fora
            "5": {"reg": reg("visual R$ 10,00", "transcricao-visual-llm"), "flag": "conferir"},             # visual: fora
            "6": {"reg": reg("lixo", conf=30.0), "flag": "conferir"},
            "7": {"reg": reg("[PENDENTE: transcrição visual]", "pendente-transcricao-visual"), "flag": "pendente"},
            "8": {"reg": reg("ocr R$ 10,00", conf=90.0), "flag": None, "segunda_leitura": {"decisao": "confirmada"}},  # já lida
        }
        self.assertEqual(R.selecionar(pag), [2, 3, 6, 7])
        self.assertEqual(R.selecionar(pag, forcar=True), [2, 3, 6, 7, 8])
        self.assertEqual(R.selecionar(pag, apenas={3, 4, 7}), [3, 7])

    def test_resumo_lista_so_numeros_de_pagina(self):
        pag = {"2": {"reg": {}, "flag": "conferir", "segunda_leitura": {"decisao": "confirmada", "flag_anterior": "conferir", "flag_final": None}},
               "3": {"reg": {}, "flag": "conferir", "segunda_leitura": {"decisao": "divergente", "flag_anterior": None, "flag_final": "conferir"}},
               "4": {"reg": {}, "flag": None}}
        r = R.resumo(pag)
        self.assertEqual((r["paginas_lidas"], r["liberadas"], r["confirmadas"], r["divergentes"]), ([2, 3], [2], [2], [3]))
        self.assertEqual(r["schema"], "cpj-segunda-leitura/1")
        self.assertIsNone(R.resumo({"1": {"reg": {}, "flag": None}}))


class QualidadeComSegundaLeitura(unittest.TestCase):
    def metricas(self, segunda, conferir=False):
        return qualidade.calcula_metricas(BASE * 3, "ocr-tesseract", 90.0, True, False, False, conferir, segunda=segunda)

    def test_confirmada_pelos_dois_motores_sai_da_fila_visual(self):
        sem, com = self.metricas(None), self.metricas({"decisao": "confirmada"})
        self.assertTrue(sem["precisa_ia"])                       # imagem grande sempre puxava a página para a IA
        self.assertFalse(com["precisa_ia"])
        self.assertIn("Números críticos confirmados por dois motores de OCR", com["motivos"])

    def test_confirmada_nao_esconde_pagina_ainda_marcada_para_conferencia(self):
        self.assertTrue(self.metricas({"decisao": "confirmada"}, conferir=True)["precisa_ia"])

    def test_divergente_continua_na_fila_visual_com_motivo(self):
        m = self.metricas({"decisao": "divergente"}, conferir=True)
        self.assertTrue(m["precisa_ia"])
        self.assertIn("Dígito divergente entre os motores de OCR", m["motivos"])


# ---------------------------------------------------------------------------------------------- integração
class Integracao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cpj-mq10-")
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sem_a_opcao_nada_muda_no_checkpoint_nem_no_relatorio(self):
        pdf = self.base / "a.pdf"; pdf_escaneado(pdf)
        r = extrair(pdf, self.base / "s")
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertNotIn("segunda_leitura", relatorio(r))
        self.assertTrue(all("segunda_leitura" not in p for p in estado(self.base / "s")["paginas"].values()))

    def test_opcoes_aparecem_na_ajuda(self):
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(EXTRAIR), "--help"], capture_output=True, text=True, encoding="utf-8")
        for op in ("--segunda-leitura", "--segunda-leitura-paginas", "--segunda-leitura-forcar"):
            self.assertIn(op, r.stdout)

    @unittest.skipUnless(TEM_RAPIDOCR, "rapidocr não instalado")
    def test_pagina_nitida_com_dado_critico_e_confirmada_pelos_dois_motores(self):
        pdf = self.base / "nitida.pdf"; pdf_escaneado(pdf)
        r = extrair(pdf, self.base / "s", "--segunda-leitura")
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        rel = relatorio(r)
        self.assertEqual(rel["segunda_leitura"]["confirmadas"], [1])
        self.assertEqual(rel["conferir_visualmente"], [])
        md = (self.base / "s" / "transcricao.md").read_text(encoding="utf-8")
        for t in (VALOR, CPF, DATA):
            self.assertIn(t, md)
        self.assertIn("2ª leitura: confirmada", md)
        self.assertEqual(rel["segunda_leitura"]["tessdata"]["idioma"], "por")

    def recuperar(self, degradacao):
        """Leitura comum falha; o CLI reaproveita o checkpoint e roda extrair.py --segunda-leitura."""
        pdf = self.base / f"{degradacao}.pdf"; pdf_escaneado(pdf, degradacao)
        saida = self.base / "s"
        r1 = extrair(pdf, saida)
        self.assertEqual(r1.returncode, 0, r1.stderr[-1500:])
        self.assertEqual(relatorio(r1)["conferir_visualmente"], [1])               # antes: marcada para conferência
        self.assertNotIn(CPF, (saida / "transcricao.md").read_text(encoding="utf-8"))
        r2 = subprocess.run([sys.executable, "-B", "-X", "utf8", str(REFORCADO), str(pdf), "--saida", str(saida)],
                            capture_output=True, text=True, encoding="utf-8", timeout=900)
        self.assertEqual(r2.returncode, 0, r2.stderr[-2000:])
        e = estado(saida)
        self.assertEqual(e["paginas"]["1"]["segunda_leitura"]["decisao"], "confirmada", e["paginas"]["1"]["segunda_leitura"])
        self.assertIsNone(e["paginas"]["1"]["flag"])
        self.assertEqual(e["relatorio"]["conferir_visualmente"], [])
        self.assertEqual(e["relatorio"]["segunda_leitura"]["liberadas"], [1])
        md = (saida / "transcricao.md").read_text(encoding="utf-8")
        for t in (VALOR, CPF, DATA):
            self.assertIn(t, md)
        self.assertNotIn("⚠ CONFERIR", md)
        self.assertEqual(e["paginas"]["1"]["reg"]["metodo"], "ocr-tesseract")
        return e["paginas"]["1"]["segunda_leitura"]

    @unittest.skipUnless(TEM_RAPIDOCR, "rapidocr não instalado")
    def test_pagina_com_iluminacao_irregular_so_e_lida_depois_do_reforco(self):
        self.recuperar("iluminacao")

    @unittest.skipUnless(TEM_RAPIDOCR, "rapidocr não instalado")
    def test_pagina_de_cabeca_para_baixo_so_e_lida_depois_do_reforco(self):
        seg = self.recuperar("180")
        self.assertNotEqual(seg["orientacao"], 0)                                   # rotação corrigida antes da leitura

    @unittest.skipUnless(TEM_RAPIDOCR, "rapidocr não instalado")
    def test_segunda_leitura_so_se_repete_com_forcar(self):
        pdf = self.base / "n.pdf"; pdf_escaneado(pdf)
        saida = self.base / "s"
        self.assertIn("segunda-leitura 1/1", extrair(pdf, saida, "--segunda-leitura").stderr)
        self.assertNotIn("segunda-leitura 1/1", extrair(pdf, saida, "--segunda-leitura").stderr)
        self.assertIn("segunda-leitura 1/1", extrair(pdf, saida, "--segunda-leitura", "--segunda-leitura-forcar").stderr)
        self.assertNotIn("segunda-leitura", extrair(pdf, saida, "--segunda-leitura", "--segunda-leitura-paginas", "9").stderr)

    @unittest.skipUnless(TEM_RAPIDOCR, "rapidocr não instalado")
    def test_digito_que_um_motor_confunde_nunca_sai_da_conferencia_com_numero_errado(self):
        """O Tesseract costuma ler o 7 como "/" nesta fonte. Invariante, valha o motor que valer: página liberada => números exatos;
        página que ficou com número diferente => segue em conferir e o dígito duvidoso vem como ? com [dígito incerto]."""
        cpf_com_7 = "123.456.789-09"
        pdf = self.base / "com7.pdf"; pdf_escaneado(pdf, linha2=f"CPF {cpf_com_7} conta 00012345-6")
        r = extrair(pdf, self.base / "s", "--segunda-leitura")
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        pagina = estado(self.base / "s")["paginas"]["1"]
        flag, seg, texto = pagina["flag"], pagina["segunda_leitura"], pagina["reg"]["texto"]
        if flag is None:                                   # liberada: os números têm de estar exatos
            self.assertEqual(seg["decisao"], "confirmada")
            self.assertIn(cpf_com_7, texto)
            self.assertIn(VALOR, texto)
        else:
            self.assertEqual(flag, "conferir")
            if seg["decisao"] == "divergente":             # dígito duvidoso marcado, nunca apresentado como fato
                self.assertIn("[dígito incerto]", texto)
                self.assertIn("?", texto)
        if "123.456./89-09" in texto:                      # a leitura errada conhecida só pode sobreviver em página a conferir
            self.assertEqual(flag, "conferir")

    def test_motor_indisponivel_avisa_em_caixa_alta_e_nao_grava_resultado(self):
        pdf = self.base / "n.pdf"; pdf_escaneado(pdf)
        codigo = ("import os,sys,runpy;sys.modules['rapidocr']=None;sys.path.insert(0,os.path.dirname(sys.argv[1]));"
                  "sys.argv=[sys.argv[1],sys.argv[2],'--saida',sys.argv[3],'--sem-reaproveitar','--segunda-leitura'];"
                  "runpy.run_path(sys.argv[0],run_name='__main__')")
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", codigo, str(EXTRAIR), str(pdf), str(self.base / "s")],
                           capture_output=True, text=True, encoding="utf-8", timeout=600, env=dict(os.environ))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn("SEGUNDA LEITURA INDISPONÍVEL", r.stderr)
        self.assertIn("CONTINUAM A CONFERIR", r.stderr)
        e = estado(self.base / "s")
        self.assertTrue(all("segunda_leitura" not in p for p in e["paginas"].values()))   # não marca como feita: poderá rodar depois
        self.assertNotIn("segunda_leitura", e["relatorio"])

    @unittest.skipUnless(TEM_RAPIDOCR, "rapidocr não instalado")
    def test_texto_nativo_nao_e_tocado_e_checkpoint_preserva_o_resultado(self):
        pdf = self.base / "misto.pdf"; pdf_misto(pdf)
        saida = self.base / "s"
        r = extrair(pdf, saida, "--segunda-leitura")
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        e = estado(saida)
        self.assertNotIn(1, e["relatorio"]["segunda_leitura"]["paginas_lidas"])
        self.assertNotIn("segunda_leitura", e["paginas"]["1"])
        self.assertEqual(e["paginas"]["1"]["reg"]["metodo"], "texto-nativo")
        self.assertIn("Texto nativo exato", e["paginas"]["1"]["reg"]["texto"])
        # nova execução comum reaproveita o checkpoint e não perde a segunda leitura
        r2 = subprocess.run([sys.executable, "-B", "-X", "utf8", str(EXTRAIR), str(pdf), "--saida", str(saida), "--sem-reaproveitar"],
                            capture_output=True, text=True, encoding="utf-8", timeout=600)
        self.assertEqual(r2.returncode, 0, r2.stderr[-1500:])
        self.assertIn("2 de 2 página(s) reaproveitada(s)", r2.stderr)
        e2 = estado(saida)
        self.assertEqual(e2["paginas"]["2"]["segunda_leitura"]["decisao"], e["paginas"]["2"]["segunda_leitura"]["decisao"])
        self.assertEqual(e2["relatorio"]["segunda_leitura"]["paginas_lidas"], e["relatorio"]["segunda_leitura"]["paginas_lidas"])

    @unittest.skipUnless(TEM_RAPIDOCR and GERADOR.exists(), "rapidocr ou gerador ausente")
    def test_pdf_ficticio_do_projeto_paginas_nativas_ficam_inalteradas(self):
        subprocess.run([sys.executable, "-B", str(GERADOR)], cwd=self.base, check=True, capture_output=True, timeout=300)
        from pypdf import PdfReader, PdfWriter
        w = PdfWriter()
        leitor = PdfReader(str(self.base / "ip_teste.pdf"))
        for i in (0, 1, 80, 81):        # 2 páginas nativas e 2 só de imagem do PDF fictício do projeto
            w.add_page(leitor.pages[i])
        pdf = self.base / "recorte.pdf"
        with open(pdf, "wb") as f:
            w.write(f)
        r = extrair(pdf, self.base / "s", "--segunda-leitura")
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        e = estado(self.base / "s")
        for n in ("1", "2"):
            self.assertEqual(e["paginas"][n]["reg"]["metodo"], "texto-nativo")
            self.assertNotIn("segunda_leitura", e["paginas"][n])
        validas = {"confirmada", "divergente", "sem_confirmacao", "fraca", "indisponivel", "misto"}
        for n in ("3", "4"):
            seg = e["paginas"][n].get("segunda_leitura")
            self.assertTrue(seg is None or seg["decisao"] in validas)


if __name__ == "__main__":
    unittest.main(verbosity=2)
