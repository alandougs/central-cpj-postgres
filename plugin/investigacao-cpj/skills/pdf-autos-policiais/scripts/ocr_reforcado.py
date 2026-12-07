#!/usr/bin/env python3
"""Segunda leitura local das páginas fracas (MQ10): reforço de imagem, dois motores de OCR e conferência dígito a dígito.

Quando atua (só páginas OCR/pendentes; texto nativo e transcrição visual nunca são tocados):
  - página marcada `conferir` ou `pendente`; ou
  - página lida por OCR cujo texto traz valor, CPF/CNPJ, conta/agência ou chave/ID de Pix.

Como lê: renderiza a 400 dpi, corrige a orientação (0/90/180/270), recorta a margem vazia, endireita a inclinação, aplica
contraste (CLAHE), normalização de fundo e binarização (OpenCV) e lê com Tesseract (melhor variante) e com RapidOCR.

Como decide (falha fechada — na dúvida a página continua a conferir):
  confirmada        os dois motores concordam em TODOS os números críticos, nenhum número fica sem par e a confiança do
                    Tesseract reforçado alcança o limiar -> a página sai de `conferir`;
  divergente        os motores leem de forma diferente o mesmo número -> os dígitos que diferem viram `?` com
                    `[dígito incerto]` ao lado e a página fica em `conferir` (mesmo que antes não estivesse);
  sem_confirmacao   número visto por um só motor, ou textos muito diferentes -> segue como estava / `conferir`;
  fraca             confiança abaixo do limiar -> segue `conferir` (cabe à transcrição visual);
  indisponivel      falta um dos motores -> nada muda;
  misto             página de texto nativo com imagem: o texto nativo não é substituído; só se registra a leitura.

Nada é completado por dedução. O resultado fica em `.checkpoint/estado.json`, no campo `segunda_leitura` de cada página
(schema `cpj-segunda-leitura/1`), e o resumo em `relatorio.segunda_leitura`. Quem executa é `extrair.py --segunda-leitura`
(com a trava da extração); este arquivo também é um CLI que roda esse comando com os parâmetros do checkpoint:
  ocr_reforcado.py <pdf> --saida <01-extracao\\doc> [--paginas 3,7-9] [--forcar]
"""
import argparse
import difflib
import hashlib
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCHEMA = "cpj-segunda-leitura/1"
DPI = 400
CONF_ALVO = 88.0           # para de tentar variantes quando o Tesseract chega a este nível
SIMILARIDADE_MIN = 0.70    # texto dos dois motores deve se parecer para a página ser confirmada
METODOS_OCR = {"ocr-tesseract", "ocr-rapidocr"}
METODOS_NATIVOS = {"texto-nativo", "texto-nativo+ocr-imagem"}
METODOS_VISUAIS = {"texto-nativo+transcricao-visual", "transcricao-visual-llm"}
MARCA_INCERTO = "[dígito incerto]"


# ----------------------------------------------------------------------------- números críticos
_TIPADOS = [
    ("pix_id", re.compile(r"\bE\d{8}[0-9A-Za-z]{23}\b")),
    ("chave_pix", re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")),
    ("cnpj", re.compile(r"(?<![\d.])\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)")),
    ("cpf", re.compile(r"(?<![\d.])\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")),
    ("valor", re.compile(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+,\d{2}(?!\d)|(?<![\d.,])\d+,\d{2}(?!\d)")),
    # notação de planilha/tela (299.8, 70.00): 1 ou 2 decimais, sem ponto ou vírgula encostados; não pega IP, data com ponto,
    # versão (1.2.3), milhar (1.299) nem percentual
    ("valor_ponto", re.compile(r"(?<![\w.,])\d{1,6}\.\d{1,2}(?!\d)(?![.,]\d)(?![\w%])")),
    ("ip", re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")),
    ("data", re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?)?(?!\d)")),
    ("data", re.compile(r"(?<![\d/.])\d{2}[/.]\d{2}[/.]\d{4}(?!\d)")),
    ("hora", re.compile(r"(?<![\d:])\d{2}:\d{2}(?::\d{2})?(?!\d)")),
    ("conta", re.compile(r"(?i)(?:ag[êe]ncia|ag\.|conta|c/c)\D{0,12}?(\d[\d.\-]*\d)")),
]
_NUMERO = re.compile(r"(?<![\w])\d(?:[\d.,/:\-]*\d)?(?![\w])")
MIN_DIGITOS_NUMERO = 6


def chave(token):
    """Forma de comparação: só letras e dígitos ASCII, em maiúsculas (separadores não contam)."""
    return re.sub(r"[^0-9A-Za-z]", "", token).upper()


def numeros_criticos(texto):
    """Números que não podem ser completados nem corrigidos por dedução: [{tipo, texto, chave}], em ordem de aparição."""
    ocupados, achados = [], []

    def livre(a, b):
        return all(b <= x or a >= y for x, y in ocupados)

    for tipo, rx in _TIPADOS:
        for m in rx.finditer(texto):
            g = 1 if rx.groups else 0
            a, b = m.span(g)
            if livre(a, b):
                ocupados.append((a, b)); achados.append((a, tipo, m.group(g)))
    for m in _NUMERO.finditer(texto):
        a, b = m.span()
        if livre(a, b) and sum(c.isdigit() for c in m.group(0)) >= MIN_DIGITOS_NUMERO:
            ocupados.append((a, b)); achados.append((a, "numero", m.group(0)))
    return [{"tipo": t, "texto": s, "chave": chave(s)} for _, t, s in sorted(achados)]


def tem_dado_critico(texto):
    return any(n["tipo"] in ("valor", "cpf", "cnpj", "conta", "pix_id", "chave_pix") for n in numeros_criticos(texto))


def comparar_numeros(a, b):
    """a = Tesseract, b = RapidOCR (listas de numeros_criticos). Igual = mesma chave, qualquer tipo/separador.
    Retorna {confirmados, divergentes[(a, b)], so_a, so_b}. Parecido (>= 0.6) e diferente = divergente."""
    livres_b = list(b)
    confirmados, restantes_a = [], []
    for x in a:
        par = next((y for y in livres_b if y["chave"] == x["chave"]), None)
        if par is not None:
            livres_b.remove(par); confirmados.append(x)
        else:
            restantes_a.append(x)
    divergentes, so_a = [], []
    for x in restantes_a:
        melhor, razao = None, 0.0
        for y in livres_b:
            r = difflib.SequenceMatcher(None, x["chave"], y["chave"], autojunk=False).ratio()
            if r > razao and abs(len(x["chave"]) - len(y["chave"])) <= 2:
                melhor, razao = y, r
        if melhor is not None and razao >= 0.6:
            livres_b.remove(melhor); divergentes.append((x, melhor))
        else:
            so_a.append(x)
    return {"confirmados": confirmados, "divergentes": divergentes, "so_a": so_a, "so_b": livres_b}


def mascarar_divergente(texto_a, texto_b):
    """Texto de `a` com `?` nos caracteres que `b` não confirma (e `?` onde `b` tem caractere a mais)."""
    ca, cb = chave(texto_a), chave(texto_b)
    incerto, antes = [False] * len(ca), set()
    for op, i1, i2, _j1, _j2 in difflib.SequenceMatcher(None, ca, cb, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            for i in range(i1, i2):
                incerto[i] = True
        elif op == "insert":
            antes.add(i1)
    if not any(incerto) and not antes:
        incerto[-1] = True
    saida, k = [], 0
    for ch in texto_a:
        if ch.isascii() and ch.isalnum():
            if k in antes:
                saida.append("?")
            saida.append("?" if incerto[k] else ch)
            k += 1
        else:
            saida.append(ch)
    if len(ca) in antes:
        saida.append("?")
    return "".join(saida)


def aplicar_marcas(texto, divergentes):
    """Troca, no texto, cada número divergente pela forma com `?` seguida de [dígito incerto]. Retorna (texto, aplicadas)."""
    aplicadas = 0
    for x, y in divergentes:
        # próxima ocorrência ainda não marcada, com borda numérica (não casa 59,93 dentro de 159,93)
        achado = re.search(r"(?<!\d)(?<!\d[.,/:\-])" + re.escape(x["texto"]) + r"(?!\d)(?![.,/:\-]\d)", texto)
        if achado:
            marcado = mascarar_divergente(x["texto"], y["texto"]) + " " + MARCA_INCERTO
            texto = texto[:achado.start()] + marcado + texto[achado.end():]
            aplicadas += 1
    return texto, aplicadas


def similaridade(texto_a, texto_b):
    """Dice sobre o multiconjunto de palavras (>= 3 letras): não depende da ordem em que cada motor devolve as linhas."""
    from collections import Counter
    pa = Counter(p for p in re.findall(r"\w+", texto_a.lower()) if len(p) >= 3)
    pb = Counter(p for p in re.findall(r"\w+", texto_b.lower()) if len(p) >= 3)
    if not pa and not pb:
        return 1.0
    total = sum(pa.values()) + sum(pb.values())
    return 0.0 if not total else 2 * sum((pa & pb).values()) / total


# ----------------------------------------------------------------------------- decisão (função pura)
def avaliar_pagina(leitura, reg, flag, conf_min=75.0, min_chars=50):
    """leitura = {"tesseract": {"conf", "texto", ...}|None, "rapidocr": {"texto"}|None, + metadados da variante}.
    Retorna (reg_novo, flag_novo, info). Falha fechada: só `confirmada` tira a página de `conferir`."""
    metodo = reg.get("metodo")
    t, r = leitura.get("tesseract"), leitura.get("rapidocr")
    conf_ant = reg.get("confianca_media")
    info = {"schema": SCHEMA, "motores": [m for m, v in (("tesseract", t), ("rapidocr", r)) if v], "dpi": DPI,
            "flag_anterior": flag, "confianca_anterior": conf_ant, "texto_substituido": False}
    for k in ("orientacao", "giro", "variante"):
        if k in leitura:
            info[k] = leitura[k]
    if t is None or r is None:
        info.update(decisao="indisponivel", flag_final=flag, numeros={"confirmados": 0, "divergentes": 0, "so_tesseract": 0, "so_rapidocr": 0})
        return reg, flag, info
    info["confianca_reforcada"] = t["conf"]
    cmp_ = comparar_numeros(numeros_criticos(t["texto"]), numeros_criticos(r["texto"]))
    info["numeros"] = {"confirmados": len(cmp_["confirmados"]), "divergentes": len(cmp_["divergentes"]),
                       "so_tesseract": len(cmp_["so_a"]), "so_rapidocr": len(cmp_["so_b"])}
    sim = similaridade(t["texto"], r["texto"])
    info["similaridade"] = round(sim, 2)
    if cmp_["divergentes"]:
        decisao = "divergente"
    elif cmp_["so_a"] or cmp_["so_b"] or sim < SIMILARIDADE_MIN:
        decisao = "sem_confirmacao"
    elif t["conf"] < conf_min:
        decisao = "fraca"
    else:
        decisao = "confirmada"
    if metodo in METODOS_NATIVOS:                      # texto nativo é exato: não se substitui nem se libera
        info.update(decisao="misto", resultado=decisao, flag_final=flag)
        return reg, flag, info
    util = len([c for c in t["texto"] if not c.isspace()])
    anterior_pendente = flag == "pendente" or metodo == "pendente-transcricao-visual"
    melhor = t["conf"] >= (conf_ant if isinstance(conf_ant, (int, float)) else 0.0)
    adotar = melhor and util >= min_chars and (flag in ("conferir", "pendente") or decisao == "divergente")
    # Erro silencioso da 1ª leitura: o texto guardado traz números diferentes dos que os dois motores confirmaram.
    guardados = {n["chave"] for n in numeros_criticos(reg.get("texto", ""))}
    if decisao == "confirmada" and util >= min_chars and guardados != {n["chave"] for n in numeros_criticos(t["texto"])}:
        adotar = True
        info["numeros_do_texto_anterior_divergiam"] = True
    if anterior_pendente and decisao not in ("confirmada", "divergente") and t["conf"] < 0.6 * conf_min:
        adotar = False                                 # leitura ruim demais: mantém a pendência de transcrição visual
    texto = t["texto"] if adotar else reg.get("texto", "")
    if decisao == "divergente":
        texto, aplicadas = aplicar_marcas(texto, cmp_["divergentes"])
        info["marcas_aplicadas"] = aplicadas
    novo = dict(reg)
    if adotar:
        novo = {"pagina": reg["pagina"], "metodo": "ocr-tesseract", "confianca_media": round(t["conf"], 1), "texto": texto}
    elif decisao == "divergente":
        novo["texto"] = texto
    if decisao == "confirmada":
        flag_novo = None if flag in ("conferir", "pendente") else flag
    elif anterior_pendente and not adotar:
        flag_novo = "pendente"
    else:
        flag_novo = "conferir"
    info.update(decisao=decisao, flag_final=flag_novo, texto_substituido=bool(adotar or novo.get("texto") != reg.get("texto")))
    return novo, flag_novo, info


def selecionar(paginas, forcar=False, apenas=None):
    """Páginas do checkpoint (dict "n" -> {reg, flag, ...}) que merecem a segunda leitura."""
    escolhidas = []
    for n in sorted(paginas, key=int):
        if apenas is not None and int(n) not in apenas:
            continue
        obj = paginas[n]
        reg, flag = obj.get("reg", {}), obj.get("flag")
        if reg.get("metodo") in METODOS_VISUAIS:
            continue
        if obj.get("segunda_leitura") and not forcar:
            continue
        if flag in ("conferir", "pendente"):
            escolhidas.append(int(n))
        elif reg.get("metodo") in METODOS_OCR and tem_dado_critico(reg.get("texto", "")):
            escolhidas.append(int(n))
    return escolhidas


def resumo(paginas):
    """Resumo para relatorio_extracao.json['segunda_leitura'] a partir dos checkpoints (só números de página)."""
    grupos = {k: [] for k in ("confirmada", "divergente", "sem_confirmacao", "fraca", "indisponivel", "misto")}
    liberadas = []
    for n in sorted(paginas, key=int):
        s = paginas[n].get("segunda_leitura")
        if not s:
            continue
        grupos.setdefault(s.get("decisao"), []).append(int(n))
        if s.get("flag_anterior") in ("conferir", "pendente") and s.get("flag_final") is None:
            liberadas.append(int(n))
    lidas = sorted(p for lista in grupos.values() for p in lista)
    if not lidas:
        return None
    nomes = {"confirmada": "confirmadas", "divergente": "divergentes", "sem_confirmacao": "sem_confirmacao", "fraca": "fracas",
             "indisponivel": "indisponiveis", "misto": "mistas"}
    return {"schema": SCHEMA, "motores": ["tesseract", "rapidocr"], "dpi": DPI, "paginas_lidas": lidas, "liberadas": liberadas,
            **{nomes[k]: v for k, v in grupos.items() if v and k in nomes}, "tessdata": _info_idioma()}


def parse_paginas(texto):
    """'3,7-9' -> {3, 7, 8, 9}; vazio -> None (todas as selecionadas)."""
    saida = set()
    for parte in (texto or "").split(","):
        parte = parte.strip()
        if parte:
            ini, _, fim = parte.partition("-")
            saida.update(range(int(ini), int(fim or ini) + 1))
    return saida or None


# ----------------------------------------------------------------------------- imagem (OpenCV)
def _gray(img):
    import numpy as np
    a = np.asarray(img.convert("L"))
    return a


def _tentar_variantes(cinza):
    import cv2
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(cinza)
    fundo = cv2.GaussianBlur(cinza, (0, 0), 25)
    norm = cv2.divide(cinza, fundo, scale=255)
    _, otsu = cv2.threshold(norm, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adapt = cv2.adaptiveThreshold(norm, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    return [("clahe", clahe, 3), ("fundo+otsu", otsu, 3), ("fundo+otsu", otsu, 6), ("fundo+adaptativa", adapt, 6), ("clahe", clahe, 11)]


def recortar_conteudo(cinza, margem=40):
    import cv2
    import numpy as np
    _, m = cv2.threshold(cinza, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    pts = cv2.findNonZero(m)
    if pts is None:
        return cinza
    x, y, w, h = cv2.boundingRect(pts)
    if w * h < 0.02 * cinza.shape[0] * cinza.shape[1]:
        return cinza
    y0, y1, x0, x1 = max(0, y - margem), min(cinza.shape[0], y + h + margem), max(0, x - margem), min(cinza.shape[1], x + w + margem)
    return np.ascontiguousarray(cinza[y0:y1, x0:x1])


def endireitar(cinza, limite=10.0):
    """Corrige inclinação pequena (±limite graus) pelo retângulo mínimo dos pixels escuros. Retorna (imagem, graus)."""
    import cv2
    import numpy as np
    _, m = cv2.threshold(cinza, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    pts = cv2.findNonZero(m)
    if pts is None or len(pts) < 200:
        return cinza, 0.0
    ang = cv2.minAreaRect(pts)[-1]
    ang = ang - 90 if ang > 45 else (ang + 90 if ang < -45 else ang)
    if abs(ang) < 0.3 or abs(ang) > limite:
        return cinza, 0.0
    h, w = cinza.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    return cv2.warpAffine(cinza, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), round(float(ang), 2)


def melhor_orientacao(cinza, ler):
    """Graus (0/90/180/270) em que o Tesseract lê mais texto confiável; 0 se a leitura direta já for boa."""
    import cv2
    import numpy as np
    h, w = cinza.shape
    fator = min(1.0, 1800 / max(h, w))
    peq = cv2.resize(cinza, None, fx=fator, fy=fator, interpolation=cv2.INTER_AREA) if fator < 1 else cinza
    placar = {}
    for graus, k in ((0, 0), (90, 3), (270, 1), (180, 2)):
        l = ler(np.ascontiguousarray(np.rot90(peq, k)), 3)
        placar[graus] = l["placar"]
        if graus == 0 and l["conf"] >= 70 and l["palavras"] >= 15:
            return 0
        if graus == 270 and max(placar.values()) >= 300 and max(placar, key=placar.get) != 0:
            break
    melhor = max(placar, key=placar.get)
    return melhor if placar[melhor] > 1.3 * placar[0] + 20 else 0


def _girar(cinza, graus):
    import numpy as np
    return np.ascontiguousarray(np.rot90(cinza, {0: 0, 90: 3, 180: 2, 270: 1}[graus]))


# ----------------------------------------------------------------------------- motores
def _info_idioma(lang="por"):
    candidatos = [Path(os.environ.get("TESSDATA_PREFIX", "")) / f"{lang}.traineddata",
                  Path(__file__).resolve().parents[5] / "ferramentas" / "tessdata" / f"{lang}.traineddata"]
    for p in candidatos:
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            return {"idioma": lang, "bytes": p.stat().st_size, "sha256": h}
    return {"idioma": lang, "disponivel": False}


def criar_leitor_tesseract(lang="por", timeout=180):
    """Leitor Tesseract (image_to_data): (imagem numpy, psm) -> {conf, texto, palavras, placar}; None se indisponível."""
    try:
        import pytesseract
        raiz = Path(__file__).resolve().parents[5]
        for cand in (os.environ.get("CPJ_TESSERACT", ""), str(raiz / "ferramentas" / "tesseract"), r"C:\Program Files\Tesseract-OCR",
                     r"C:\Program Files\PDF24\tesseract"):
            exe = cand if cand.lower().endswith("tesseract.exe") else os.path.join(cand, "tesseract.exe")
            if cand and os.path.isfile(exe):
                pytesseract.pytesseract.tesseract_cmd = exe
                break
        if not os.environ.get("TESSDATA_PREFIX"):
            ld = raiz / "ferramentas" / "tessdata"
            if (ld / f"{lang}.traineddata").is_file():
                os.environ["TESSDATA_PREFIX"] = str(ld)
        if lang not in pytesseract.get_languages(config=""):
            return None
    except Exception:
        return None
    from PIL import Image

    def ler(img, psm=3):
        try:
            d = pytesseract.image_to_data(Image.fromarray(img), lang=lang, config=f"--psm {psm}",
                                          output_type=pytesseract.Output.DICT, timeout=timeout)
        except Exception:
            return {"conf": 0.0, "texto": "", "palavras": 0, "placar": 0.0}
        confs = [float(c) for c, w in zip(d["conf"], d["text"]) if w.strip() and float(c) >= 0]
        out, ult = [], None
        for i, w in enumerate(d["text"]):
            if int(d["level"][i]) != 5:
                continue
            ch = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
            if ult is not None:
                out.append("\n\n" if ch[:2] != ult[:2] else "\n" if ch != ult else " ")
            out.append(w); ult = ch
        return {"conf": round(sum(confs) / len(confs), 1) if confs else 0.0, "texto": "".join(out).strip(),
                "palavras": len(confs), "placar": float(sum(c for c in confs if c > 50))}
    return ler


def criar_leitor_rapidocr():
    """Leitor RapidOCR (ONNX local, latino): imagem numpy -> {texto}; None se indisponível."""
    try:
        from rapidocr import RapidOCR, LangRec, ModelType, OCRVersion
        motor = RapidOCR(params={"Global.log_level": "warning", "Rec.lang_type": LangRec.LATIN,
                                 "Rec.model_type": ModelType.MOBILE, "Rec.ocr_version": OCRVersion.PPOCRV5})
    except Exception:
        return None
    trava = threading.Lock()
    import numpy as np

    def ler(img):
        rgb = np.stack([img] * 3, axis=-1) if img.ndim == 2 else img
        with trava:
            try:
                res = motor(rgb)
            except Exception:
                return {"texto": ""}
        if not getattr(res, "txts", None):
            return {"texto": ""}
        itens = sorted(((b[:, 1].mean(), b[:, 1].max() - b[:, 1].min(), b[:, 0].min(), t)
                        for b, t in zip(res.boxes, res.txts) if t.strip()), key=lambda x: x[0])
        linhas = []
        for y, alt, x, t in itens:
            if linhas and abs(y - linhas[-1][0]) <= alt / 2:
                linhas[-1][1].append((x, t))
            else:
                linhas.append([y, [(x, t)]])
        return {"texto": "\n".join(" ".join(t for _, t in sorted(p)) for _, p in linhas).strip()}
    return ler


# ----------------------------------------------------------------------------- leitura de uma página
def ler_pagina(img_pil, ler_tess, ler_rapid, max_tentativas=5):
    """Pré-processa e lê uma página renderizada. Retorna o dicionário esperado por avaliar_pagina."""
    cinza = _gray(img_pil)
    graus = melhor_orientacao(cinza, ler_tess) if ler_tess else 0
    cinza = recortar_conteudo(_girar(cinza, graus))
    cinza, giro = endireitar(cinza)
    melhor, nome = None, ""
    if ler_tess:
        for nm, im, psm in _tentar_variantes(cinza)[:max_tentativas]:
            l = ler_tess(im, psm)
            if melhor is None or l["placar"] > melhor["placar"]:
                melhor, nome = l, f"{nm}/psm{psm}"
            if melhor["conf"] >= CONF_ALVO and melhor["palavras"] >= 8:
                break
    rapido = ler_rapid(_tentar_variantes(cinza)[0][1]) if ler_rapid else None
    return {"tesseract": melhor if ler_tess else None, "rapidocr": rapido, "orientacao": graus, "giro": giro, "variante": nome}


def salvar_png_conferencia(img_pil, saida, num, dpi_destino):
    """PNG usado na conferência visual/transcrição, na mesma convenção do extrator (paginas_visao/pNNNN.png)."""
    destino = Path(saida) / "paginas_visao" / f"p{num:04d}.png"
    if destino.exists():
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    f = dpi_destino / DPI
    img_pil.resize((max(1, int(img_pil.width * f)), max(1, int(img_pil.height * f)))).save(destino)


def reforcar_documento(pdf_path, saida, checkpoints, meta, forcar=False, apenas=None, workers=2, max_tentativas=5,
                       ler_tess=None, ler_rapid=None, progresso=None):
    """Executa a segunda leitura nas páginas selecionadas e atualiza `checkpoints["paginas"]` (em memória).
    Retorna {"lidas": [...], "indisponiveis": [...]}. Motor ausente NÃO grava resultado (a página poderá ser lida depois).
    O chamador grava o estado e regenera o Markdown."""
    import pypdfium2 as pdfium
    from contextlib import closing
    paginas = checkpoints["paginas"]
    alvo = selecionar(paginas, forcar=forcar, apenas=apenas)
    if not alvo:
        return {"lidas": [], "indisponiveis": []}
    if ler_tess is None:
        ler_tess = criar_leitor_tesseract(meta.get("lang", "por"))
    if ler_rapid is None:
        ler_rapid = criar_leitor_rapidocr()
    conf_min, min_chars, dpi_png = float(meta.get("conf_min", 75)), int(meta.get("min_chars", 50)), int(meta.get("dpi", 200))
    lidas, indisponiveis = [], []

    def concluir(num, img, leitura):
        obj = paginas[str(num)]
        novo, flag, info = avaliar_pagina(leitura, obj["reg"], obj.get("flag"), conf_min, min_chars)
        if info["decisao"] == "indisponivel":
            indisponiveis.append(num)
            return
        obj["reg"], obj["flag"], obj["segunda_leitura"] = novo, flag, info
        if flag in ("conferir", "pendente"):
            salvar_png_conferencia(img, saida, num, dpi_png)
        lidas.append(num)
        if progresso:
            progresso(len(lidas), len(alvo), num)

    fila = []
    with closing(pdfium.PdfDocument(str(pdf_path))) as doc, ThreadPoolExecutor(max_workers=max(1, min(2, workers))) as pool:
        for num in alvo:
            with closing(doc[num - 1]) as pag, closing(pag.render(scale=DPI / 72)) as bm:
                img = bm.to_pil().copy()
            fila.append((num, img, pool.submit(ler_pagina, img, ler_tess, ler_rapid, max_tentativas)))
            if len(fila) >= max(1, min(2, workers)):
                n0, i0, f0 = fila.pop(0)
                concluir(n0, i0, f0.result())
        for n0, i0, f0 in fila:
            concluir(n0, i0, f0.result())
    return {"lidas": lidas, "indisponiveis": indisponiveis}


# ----------------------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description="Segunda leitura local das páginas fracas (executa extrair.py --segunda-leitura).")
    ap.add_argument("pdf"); ap.add_argument("--saida", required=True)
    ap.add_argument("--paginas", default="", help="ex.: 3,7-9 (padrão: todas as selecionadas)")
    ap.add_argument("--forcar", action="store_true", help="refaz a segunda leitura de páginas já lidas")
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import estado_extracao as estado
    meta = estado.ler(a.saida, ".checkpoint/meta.json")
    if not meta:
        raise SystemExit("Sem checkpoint nesta pasta: rode primeiro extrair.py (a segunda leitura reaproveita os parâmetros dele).")
    cmd = [sys.executable, str(Path(__file__).resolve().parent / "extrair.py"), a.pdf, "--saida", a.saida,
           "--ocr", str(meta.get("ocr", "auto")), "--lang", str(meta.get("lang", "por")), "--dpi", str(meta.get("dpi", 200)),
           "--min-chars", str(meta.get("min_chars", 50)), "--conf-min", str(meta.get("conf_min", 75)),
           "--texto-misto", str(meta.get("texto_misto", 600)), "--sem-reaproveitar", "--segunda-leitura"]
    if a.paginas:
        cmd += ["--segunda-leitura-paginas", a.paginas]
    if a.forcar:
        cmd += ["--segunda-leitura-forcar"]
    sys.exit(subprocess.run(cmd, env=dict(os.environ, CPJ_SEM_AUTO_INDEXAR=os.environ.get("CPJ_SEM_AUTO_INDEXAR", "1"))).returncode)


if __name__ == "__main__":
    main()
