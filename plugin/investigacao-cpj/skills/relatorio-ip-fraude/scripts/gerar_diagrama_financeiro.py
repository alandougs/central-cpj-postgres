#!/usr/bin/env python3
"""Fluxograma do caminho do dinheiro (PNG, 300 DPI) a partir de 02-analise\\fluxo-financeiro.csv.

Vertical, em A4 retrato (FL04): vítima no topo e uma faixa por camada; em cada seta, nº da ordem cronológica,
valor, data/hora, meio e fls.; até 4 blocos por camada, com o excedente agrupado (soma, quantidade e fls.).

Totalmente local (Pillow, sem rede). Só desenha o que está no CSV: não completa nome, banco, valor, camada nem
vínculo. Linha sem valor documentado é ignorada. A figura é transcrição provisória do CSV, não prova autônoma:
cada seta traz a página/folha de origem para conferência.

Uso: gerar_diagrama_financeiro.py <fluxo-financeiro.csv> <saida.png> [--caso OS-...-2026] [--dpi 300]
Uso como módulo (gerar_docx.py): carregar_transacoes(csv) -> list[dict]; desenhar_diagrama(txs, saida, ...) -> caminho.
"""
import argparse
import csv
import os
import re
import sys
import unicodedata
from decimal import Decimal

from PIL import Image, ImageDraw, ImageFont

# conferir_fluxo.py (mesma pasta) é a fonte única da categoria e do valor; este arquivo também é carregado por
# importlib a partir do gerar_docx.py, por isso a pasta entra no sys.path antes do import.
_AQUI = os.path.dirname(os.path.abspath(__file__))
if _AQUI not in sys.path:
    sys.path.insert(0, _AQUI)
import conferir_fluxo  # noqa: E402

COR_FUNDO, COR_TEXTO, COR_LINHA = (255, 255, 255), (33, 37, 41), (104, 112, 124)
COR_SUAVE, COR_MARINHO = (92, 101, 113), (23, 43, 77)
COR_FAIXA, COR_FAIXA_BORDA = (246, 248, 250), (222, 227, 234)
# (fundo, destaque) de cada papel na figura
COR_NO = {"vitima": ((233, 245, 237), (36, 122, 74)), "passagem": ((231, 240, 252), (32, 94, 176)),
          "destino": ((253, 241, 228), (194, 96, 14)), "origem": ((240, 241, 243), (108, 114, 122)),
          "agrupado": ((243, 244, 246), (88, 94, 104)), "devolvido": ((230, 246, 238), (24, 128, 82)),
          "devolvente": ((240, 241, 243), (108, 114, 122)),
          # FL06: destino alcançado só por seta tracejada; cor própria, distinta do destino documentado
          "destino_hip": ((246, 244, 238), (128, 108, 74))}
COR_DEVOLUCAO = (24, 128, 82)
COR_PENDENTE = (198, 40, 40)

# FL04: A4 retrato. A largura é a da inserção no DOCX (gerar_docx.imagem_antes, 6,2"); a altura livre da página do
# modelo oficial, descontados cabeçalho, rodapé e título da figura, é ~8,3" (medida no PDF renderizado pelo Word).
# Até 4 blocos por camada; o excedente vira um bloco agrupado. A figura é reduzida até caber na página (maior, seria
# cortada no DOCX); abaixo de ESCALA_MIN o texto fica pequeno para impressão e sai aviso para dividir a figura.
LARGURA_POL, ALTURA_MAX_POL = 6.2, 8.0
MAX_POR_FAIXA, ESCALA_MIN, ESCALA_PISO = 4, 0.78, 0.1
PAPEL = {"vitima": "VÍTIMA", "origem": "ORIGEM (POSIÇÃO CALCULADA)", "passagem": "CONTA DE PASSAGEM",
         "destino": "ÚLTIMO DESTINO DOCUMENTADO", "devolvido": "RECEBEU DEVOLUÇÃO", "devolvente": "DEVOLVEU À VÍTIMA",
         "destino_hip": "DESTINO NÃO DOCUMENTADO"}


def _fonte(tam, negrito=False):
    nomes = (["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if negrito else ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"])
    for pasta in (os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"), "/usr/share/fonts/truetype/dejavu", ""):
        for n in nomes:
            try:
                return ImageFont.truetype(os.path.join(pasta, n) if pasta else n, tam)
            except OSError:
                continue
    return ImageFont.load_default()


def _valor(txt):
    """'1.234,56' | '1234,56' | '1500.00' | '1.500' (milhar) | '3593' -> Decimal; vazio/inválido -> None. Nunca estima.
    Mesma leitura do conferir_fluxo, para a figura não divergir do gate."""
    return conferir_fluxo._valor(txt)


def _hipotese(t):
    """Repasse lançado como hipótese no ponto de mistura (regra 25, FL01), sem distinção de acento, caixa ou espaço."""
    return conferir_fluxo.eh_hipotese(t)


def _brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _inteiro(txt):
    m = re.search(r"\d+", str(txt or ""))
    return int(m.group()) if m else None


def carregar_transacoes(caminho):
    """Lê o CSV (UTF-8, com ou sem BOM, separador ';' ou ','). Mantém só linhas com valor documentado."""
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        delim = conferir_fluxo.delimitador(f.readline())  # só o cabeçalho decide (observações com vírgulas)
        f.seek(0)
        out = []
        for ln in csv.DictReader(f, delimiter=delim):
            ln = {(k or "").strip().lower(): (v or "").strip() for k, v in ln.items() if k}
            v = _valor(ln.get("valor"))
            if v is None:
                continue
            ln["_valor"] = v
            out.append(ln)
    return out


def _chave(nome):
    s = unicodedata.normalize("NFD", nome or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", s).strip()


def _conta(txt):
    """Agência/conta só com letras e dígitos, para comparar '0001/12345-6' com '0001 12345 6'."""
    return re.sub(r"[^0-9A-Z]", "", _chave(txt))


def _contas_conhecidas(refs):
    """refs: (escopo, nome, banco, conta). Guarda pares banco/conta documentados."""
    out = {}
    for escopo, nome, banco, conta in refs:
        if _conta(conta):
            out.setdefault((escopo, _chave(nome)), set()).add((_chave(banco), _conta(conta)))
    for k, pares in out.items():
        # Uma referência incompleta não vira alternativa adicional às identidades
        # bancárias explicitamente documentadas para aquela mesma conta.
        contas_com_banco = {c for b, c in pares if b}
        out[k] = {(b, c) for b, c in pares if b or c not in contas_com_banco}
    return out


def _identidade(escopo, nome, banco, conta, conhecidas):
    """Titular + banco + conta. Referência incompleta só se liga a UMA identidade
    compatível no escopo; ambiguidade permanece separada, sem escolher banco/conta."""
    k = _chave(nome) or "NAO INFORMADO"
    b, c = _chave(banco), _conta(conta)
    if not b or not c:
        candidatos = {(b or cb, cc) for cb, cc in conhecidas.get((escopo, k), ())
                      if (not b or not cb or b == cb) and (not c or c == cc)}
        if len(candidatos) == 1:
            b, c = next(iter(candidatos))
    return (k, b, c)


def _camadas(txs):
    """(camada de cada transação, calculada). A do CSV se todas tiverem (calculada=False); senão a profundidade no
    grafo pelo encadeamento titular+banco+conta (sem ciclos), que é posição calculada e não fato documentado."""
    cam = [_inteiro(t.get("camada")) for t in txs]
    if all(c for c in cam):
        return cam, False
    conhecidas = _contas_conhecidas([("g", t.get(f"{l}_titular"), t.get(f"{l}_banco"), t.get(f"{l}_ag_conta")) for t in txs for l in ("origem", "destino")])

    def ident(t, lado):
        return _identidade("g", t.get(f"{lado}_titular"), t.get(f"{lado}_banco"), t.get(f"{lado}_ag_conta"), conhecidas)
    prof, destinos = {}, {ident(t, "destino") for t in txs}
    raizes = {ident(t, "origem") for t in txs} - destinos or {ident(txs[0], "origem")}
    for r in raizes:
        prof[r] = 0
    for _ in range(len(txs) + 1):
        mudou = False
        for t in txs:
            o, d = ident(t, "origem"), ident(t, "destino")
            if o in prof and prof[o] + 1 > prof.get(d, 0) and prof[o] + 1 <= len(txs):
                prof[d] = prof[o] + 1
                mudou = True
        if not mudou:
            break
    return [max(1, prof.get(ident(t, "origem"), 0) + 1) for t in txs], True


def montar_grafo(txs):
    """Nós por coluna e arestas. Devolve dict(colunas, nos, arestas, cams, calculada). Só estrutura, sem desenho."""
    cams, calculada = _camadas(txs)
    conhecidas = _contas_conhecidas(
        [(c - 1, t.get("origem_titular"), t.get("origem_banco"), t.get("origem_ag_conta")) for t, c in zip(txs, cams)]
        + [(c, t.get("destino_titular"), t.get("destino_banco"), t.get("destino_ag_conta")) for t, c in zip(txs, cams)])
    colunas, nos, arestas = {}, {}, []

    def no(col, nome, banco, conta, tipo):
        k = (col,) + _identidade(col, nome, banco, conta, conhecidas)
        n = colunas.setdefault(col, {}).setdefault(k, {"nome": nome or "Não informado", "banco": banco or "", "tipo": tipo, "entra": Decimal(0), "sai": Decimal(0), "conta": conta or ""})
        if not n["banco"] and banco:
            n["banco"] = banco
        if not n["conta"] and conta:
            n["conta"] = conta
        nos[k] = n
        return k

    # sem camada documentada não se afirma "vítima": a origem é só "origem" (posição calculada)
    tipo_origem = "origem" if calculada else "vitima"
    for t, c in zip(txs, cams):
        o = no(c - 1, t.get("origem_titular"), t.get("origem_banco"), t.get("origem_ag_conta"), tipo_origem if c == 1 else "passagem")
        d = no(c, t.get("destino_titular"), t.get("destino_banco"), t.get("destino_ag_conta"), "destino")
        nos[o]["sai"] += t["_valor"]
        nos[d]["entra"] += t["_valor"]
        nos[d]["entra_hip" if _hipotese(t) else "entra_doc"] = True
        arestas.append((o, d, t))
    # nó que repassa adiante é de passagem; o último destino é só "destino" (sem afirmar beneficiário final)
    for n in nos.values():
        if n["tipo"] == "destino" and n["sai"] > 0:
            n["tipo"] = "passagem"
        # alcançado só por seta tracejada: não é destino documentado (regra 25)
        hip, doc = n.pop("entra_hip", False), n.pop("entra_doc", False)
        n["por_hipotese"] = hip and not doc
    return {"colunas": colunas, "nos": nos, "arestas": arestas, "cams": cams, "calculada": calculada}


def _palavras(draw, texto, fonte, largura):
    """Palavras do texto; a que sozinha não cabe na largura é partida em pedaços que caibam (nada transborda)."""
    out = []
    for p in (texto or "").split():
        while draw.textlength(p, font=fonte) > largura and len(p) > 1:
            n = len(p) - 1
            while n > 1 and draw.textlength(p[:n], font=fonte) > largura:
                n -= 1
            out.append(p[:n])
            p = p[n:]
        out.append(p)
    return out


def _reticencias(draw, texto, fonte, largura):
    """Texto que cabe na largura; se for cortado, termina em " …" (o corte fica visível)."""
    if draw.textlength(texto, font=fonte) <= largura:
        return texto
    t = texto
    while t and draw.textlength(t.rstrip(" ;·,") + " …", font=fonte) > largura:
        t = t[:-1]
    return t.rstrip(" ;·,") + " …"


def _quebra_total(draw, texto, fonte, largura):
    linhas, atual = [], ""
    for p in _palavras(draw, texto, fonte, largura):
        teste = (atual + " " + p).strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    return linhas + ([atual] if atual else [])


def _quebra(draw, texto, fonte, largura):
    palavras, linhas, atual = _palavras(draw, texto, fonte, largura), [], ""
    for p in palavras:
        teste = (atual + " " + p).strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas[:3] + (["…"] if len(linhas) > 3 else [])


def _segmentos(p1, p2, tracejada, traco):
    """Segmentos da seta de p1 a p2: cheia = um segmento; tracejada (hipótese) = traços de `traco` px com lacunas iguais."""
    (x1, y1), (x2, y2) = p1, p2
    if not tracejada:
        return [((x1, y1), (x2, y2))]
    comp = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1
    ux, uy, traco = (x2 - x1) / comp, (y2 - y1) / comp, max(1, traco)
    return [((x1 + ux * i, y1 + uy * i), (x1 + ux * min(i + traco, comp), y1 + uy * min(i + traco, comp)))
            for i in range(0, int(comp), 2 * traco)]


def _rotulo_valor(t):
    """1ª linha do rótulo da seta: valor, com " (hipótese)" no repasse não documentado."""
    return _brl(t["_valor"]) + (" (hipótese)" if _hipotese(t) else "")


def _marca_no(n):
    """Linha extra do nó alcançado só por seta tracejada (não é destino documentado); None nos demais."""
    if not n.get("por_hipotese"):
        return None
    return "(destino por hipótese)" if n["tipo"] in ("destino", "destino_hip") else "(recebido por hipótese)"


def _nota(hipotese, calculada, no_hipotese=False, destino_documentado=True):
    """Nota de rodapé da figura."""
    nota = "Transcrição provisória do fluxo-financeiro.csv; não é prova autônoma. Conferir cada valor nas páginas citadas."
    if destino_documentado:  # FL06: só explica o rótulo quando ele aparece na figura
        nota += " \"Último destino documentado\" não significa beneficiário final."
    if hipotese:
        nota += (" Seta tracejada = hipótese: saída posterior ao ponto de mistura, com valor e horário compatíveis, "
                 "lançada só pela parcela da vítima; o repasse não está documentado e depende de conciliação.")
    if no_hipotese:
        nota += " Nó marcado \"por hipótese\" só é alcançado por seta tracejada: não é destino documentado."
    if calculada:
        nota += (" A coluna de cada nó foi CALCULADA pelo encadeamento titular/conta do CSV, que não traz a camada: não indica "
                 "que a origem seja a vítima nem que o repasse esteja documentado.")
    return nota


def _devolucao(t):
    return conferir_fluxo.categoria(t) == conferir_fluxo.DEVOLUCAO


def _data_hora(t):
    """(data, hora) ordenáveis ou None. Data dd/mm/aaaa (também com '.' ou '-') ou aaaa-mm-dd; hora hh:mm[:ss].
    Ano com 2 dígitos não é lido (o século seria suposição). Nunca completa o que falta."""
    s = (t.get("data") or "").strip()
    m = re.match(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\b", s)
    if m:
        dt = (int(m.group(3)), int(m.group(2)), int(m.group(1)))
    else:
        m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
        dt = (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    h = re.match(r"\s*(\d{1,2}):(\d{2})(?::(\d{2}))?", t.get("hora") or "")
    return dt, ((int(h.group(1)), int(h.group(2)), int(h.group(3) or 0)) if h else None)


def _dias_sem_hora(txs):
    """Datas em que há transação sem hora ao lado de outra com hora (a ordem do dia não sai do horário)."""
    dias = {}
    for t in txs:
        dt, hr = _data_hora(t)
        if dt:
            dias.setdefault(dt, set()).add(hr is not None)
    return {dt for dt, v in dias.items() if v == {True, False}}


def ordem_cronologica(txs):
    """Número de ordem (1..n) de cada transação por data, hora e seq; as sem data vão ao fim, pela seq/posição. No dia
    em que alguma transação não tem hora, a ordem desse dia segue só a seq (não se supõe horário)."""
    sem_hora = _dias_sem_hora(txs)

    def chave(i):
        dt, hr = _data_hora(txs[i])
        seq = _inteiro(txs[i].get("seq"))
        hr = (0, 0, 0) if dt in sem_hora else (hr or (99, 0, 0))
        return (0 if dt else 1, dt or (0, 0, 0), hr, seq if seq is not None else 10 ** 9, i)
    ordem = [0] * len(txs)
    for n, i in enumerate(sorted(range(len(txs)), key=chave), 1):
        ordem[i] = n
    return ordem


def _fmt_data(dt):
    return f"{dt[2]:02d}/{dt[1]:02d}/{dt[0]:04d}"


def _periodo(txs):
    datas = sorted(dt for dt, _ in map(_data_hora, txs) if dt)
    if not datas:
        return ""
    return _fmt_data(datas[0]) if datas[0] == datas[-1] else f"{_fmt_data(datas[0])} a {_fmt_data(datas[-1])}"


def _data_ilegivel(txs):
    """Há data preenchida fora dos formatos lidos?"""
    return any((t.get("data") or "").strip() and not _data_hora(t)[0] for t in txs)


def _origem_fls(t):
    pag, fls = t.get("fonte_pag") or "", t.get("fls") or ""
    if pag and pag == fls:
        return f"pág./fls. {pag}"
    return " · ".join(x for x in (f"pág. {pag}" if pag else "", f"fls. {fls}" if fls else "") if x)


def _reposicionar_devolucoes(txs):
    """Posição da devolução na figura: sai do bloco da conta que devolveu, na faixa seguinte à camada em que essa conta
    recebeu o dinheiro. Só muda a posição no desenho (cópia da linha); o CSV e os valores não mudam. Sem camada em todas
    as linhas, ou sem conta correspondente única, nada muda. Devolve (transações, houve_mudança)."""
    cams = [_inteiro(t.get("camada")) for t in txs]
    if not txs or not all(cams) or not any(_devolucao(t) for t in txs):
        return txs, False
    recebeu = {}
    for t, c in zip(txs, cams):
        if not _devolucao(t):
            k = (_chave(t.get("destino_titular")), _conta(t.get("destino_ag_conta")))
            recebeu[k] = max(recebeu.get(k, 0), c)
    out, mudou = [], False
    for t, c in zip(txs, cams):
        if _devolucao(t):
            nome, conta = _chave(t.get("origem_titular")), _conta(t.get("origem_ag_conta"))
            cand = [v for (n, cc), v in recebeu.items() if n == nome and (cc == conta or not conta or not cc)]
            if len(cand) == 1 and cand[0] + 1 != c:
                t = dict(t, camada=str(cand[0] + 1))
                mudou = True
        out.append(t)
    return out, mudou


def _grupo(k):
    return isinstance(k[0], str)


def _agrupar(g):
    """Faixas de desenho: até MAX_POR_FAIXA blocos por camada; o excedente (primeiro os destinos sem repasse, de menor
    valor) vira um bloco agrupado. Devolve (faixas {col: [chave]}, nos {chave: dict}, mapa {chave_do_grafo: chave})."""
    colunas, nos = g["colunas"], g["nos"]
    faixas, nos_d, mapa = {}, {}, {}
    for col in sorted(colunas):
        chaves = list(colunas[col])
        if len(chaves) > MAX_POR_FAIXA:
            prior = sorted(chaves, key=lambda k: (nos[k]["sai"] <= 0, -(nos[k]["entra"] + nos[k]["sai"])))
            ficam, vao = prior[:MAX_POR_FAIXA - 1], prior[MAX_POR_FAIXA - 1:]
            gk = ("grupo", col)
            membros = [nos[k] for k in vao]
            nos_d[gk] = {"nome": f"Demais {len(vao)} contas desta camada", "banco": "", "conta": "", "tipo": "agrupado",
                         "entra": sum((m["entra"] for m in membros), Decimal(0)),
                         "sai": sum((m["sai"] for m in membros), Decimal(0)),
                         "por_hipotese": all(m["por_hipotese"] for m in membros), "membros": [m["nome"] for m in membros]}
            for k in vao:
                mapa[k] = gk
            chaves = ficam + [gk]
        for k in chaves:
            if k not in nos_d:
                nos_d[k] = dict(nos[k])
                mapa[k] = k
        faixas[col] = chaves
    return faixas, nos_d, mapa


MAX_PARALELAS = 3


def _arestas_desenho(g, mapa):
    """Uma seta por transação. Somam-se numa só seta, sempre da MESMA categoria (documentado, hipótese, devolução), as
    que tocam bloco agrupado e as paralelas entre o mesmo par quando passam de MAX_PARALELAS."""
    def chave(o, dst, t):
        return (mapa[o], mapa[dst], conferir_fluxo.categoria(t))
    conta = {}
    for o, dst, t in g["arestas"]:
        conta[chave(o, dst, t)] = conta.get(chave(o, dst, t), 0) + 1
    out, idx = [], {}
    for o, dst, t in g["arestas"]:
        k = chave(o, dst, t)
        if _grupo(k[0]) or _grupo(k[1]) or conta[k] > MAX_PARALELAS:
            if k in idx:
                out[idx[k]]["txs"].append(t)
                continue
            idx[k] = len(out)
        out.append({"o": k[0], "d": k[1], "txs": [t]})
    return out


def _texto_aresta(a, ordem, pos_tx):
    """(linha do valor, linha de data/meio/fls., número de ordem ou None, pendente). Seta somada é de uma só categoria."""
    txs = a["txs"]
    pendente = any((t.get("status_conferencia") or "").lower() in ("pendente", "divergente") for t in txs)
    if len(txs) == 1:
        t = txs[0]
        l1 = _rotulo_valor(t) + (" (devolução)" if _devolucao(t) else "")
        quando = " ".join(x for x in (t.get("data"), t.get("hora")) if x)
        return l1, " · ".join(x for x in (quando, t.get("meio"), _origem_fls(t)) if x), ordem[pos_tx[id(t)]], pendente
    soma = sum((t["_valor"] for t in txs), Decimal(0))
    l1 = (f"{_brl(soma)} em {len(txs)} transações" + (" (hipótese)" if _hipotese(txs[0]) else "")
          + (" (devolução)" if _devolucao(txs[0]) else ""))
    fls, pags = [], []
    for t in txs:  # fls. quando houver; a página do PDF só para a linha sem fls., e com o rótulo "pág."
        f, pg = t.get("fls") or "", t.get("fonte_pag") or ""
        if f and f not in fls:
            fls.append(f)
        elif not f and pg and pg not in pags:
            pags.append(pg)
    origem = " · ".join(x for x in (("fls. " + ", ".join(fls)) if fls else "", ("pág. " + ", ".join(pags)) if pags else "") if x)
    return l1, " · ".join(x for x in (_periodo(txs), origem) if x), None, pendente


def planejar(transacoes, dpi=300, titulo="FLUXOGRAMA DO CAMINHO DO DINHEIRO", caso_id=""):
    """Geometria da figura vertical (A4 retrato), sem desenhar. Reduz a escala até caber na altura útil da página
    (mínimo ESCALA_MIN). Devolve dict com largura, altura, escala, nos, arestas, faixas, cabecalho e rodapé."""
    if not transacoes:
        raise ValueError("Sem transações com valor documentado para desenhar.")
    cams_csv = [_inteiro(t.get("camada")) for t in transacoes]
    camadas_csv = max(cams_csv) if all(cams_csv) else None
    transacoes, dev_movida = _reposicionar_devolucoes(list(transacoes))
    g = montar_grafo(transacoes)
    faixas, nos_d, mapa = _agrupar(g)
    arestas = _arestas_desenho(g, mapa)

    def soma(ts, f):
        return sum((t["_valor"] for t in ts if f(t)), Decimal(0))

    def doc(t):
        return not _hipotese(t) and not _devolucao(t)
    # valores de cada bloco por categoria: hipótese e devolução nunca entram como recebido/repassado documentado
    for k, n in nos_d.items():
        ent = [t for a in arestas if a["d"] == k for t in a["txs"]]
        sai = [t for a in arestas if a["o"] == k for t in a["txs"]]
        n.update({"rec_doc": soma(ent, doc), "rec_hip": soma(ent, _hipotese), "rec_dev": soma(ent, _devolucao),
                  "rep_doc": soma(sai, doc), "rep_hip": soma(sai, _hipotese), "devolveu": soma(sai, _devolucao)})
        if n["tipo"] == "agrupado":
            continue
        if n["tipo"] == "passagem" and n["rep_doc"] + n["rep_hip"] <= 0:
            n["tipo"] = "destino"  # só devolveu: devolução não é repasse
        if n["tipo"] in ("vitima", "origem") and n["rep_doc"] + n["rep_hip"] <= 0 and n["devolveu"] > 0:
            n["tipo"] = "devolvente"  # devolução lançada na camada 1 sem conta correspondente: não é a vítima
        if ent and all(_devolucao(t) for t in ent) and n["rep_doc"] + n["rep_hip"] + n["devolveu"] <= 0:
            n["tipo"] = "devolvido"  # quem recebeu o dinheiro de volta
        if n["tipo"] == "destino" and n.get("por_hipotese"):
            n["tipo"] = "destino_hip"  # FL06: só alcançado por seta tracejada, não é "último destino documentado"
    ordem_x = {}
    for col in sorted(faixas):  # ordena cada camada pela posição média das origens (menos cruzamentos)
        if ordem_x:
            def bary(k):
                xs = [ordem_x[a["o"]] for a in arestas if a["d"] == k and a["o"] in ordem_x]
                return (sum(xs) / len(xs) if xs else 1e9, _grupo(k), -nos_d[k]["entra"])
            faixas[col].sort(key=bary)
        for i, k in enumerate(faixas[col]):
            ordem_x[k] = i
    for a in arestas:
        a["valor"] = sum((t["_valor"] for t in a["txs"]), Decimal(0))
        a["hip"] = all(_hipotese(t) for t in a["txs"])
        a["dev"] = all(_devolucao(t) for t in a["txs"])
    ctx = {"tx": transacoes, "g": g, "faixas": faixas, "nos": nos_d, "arestas": arestas, "ordem_x": ordem_x,
           "ordem": ordem_cronologica(transacoes), "pos_tx": {id(t): i for i, t in enumerate(transacoes)},
           "titulo": titulo, "caso_id": caso_id, "dev_movida": dev_movida, "camadas_csv": camadas_csv}
    limite, esc = ALTURA_MAX_POL * dpi, 1.0
    for _ in range(14):  # reduz até caber: figura maior que a página seria cortada no DOCX
        p = _geometria(ctx, dpi, esc)
        if p["altura"] <= limite or esc <= ESCALA_PISO:
            break
        esc = max(ESCALA_PISO, esc * min(0.97, limite / p["altura"]))
    return p


def _geometria(ctx, dpi, esc):
    pt = lambda v: max(6, int(round(v * dpi / 72 * esc)))  # noqa: E731  tamanho de fonte em pontos -> px
    mm = lambda v: max(1, int(round(v * dpi / 25.4 * esc)))  # noqa: E731
    lh = lambda v: max(int(round(v * dpi / 72 * esc * 1.3)), int(pt(v) * 1.25))  # noqa: E731  altura de linha
    F = {"tit": _fonte(pt(11.5), True), "sub": _fonte(pt(7.5)), "kpi_v": _fonte(pt(8.6), True), "kpi_r": _fonte(pt(5.6), True),
         "faixa": _fonte(pt(7), True), "faixa_r": _fonte(pt(6.6)), "tag": _fonte(pt(5.6), True), "nome": _fonte(pt(7.6), True),
         "det": _fonte(pt(6.3)), "rot_v": _fonte(pt(6.8), True), "rot": _fonte(pt(6.2)), "badge": _fonte(pt(5.4), True),
         "leg": _fonte(pt(6.1)), "nota": _fonte(pt(5.8))}
    med = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    W = int(round(LARGURA_POL * dpi))
    M, bp, gx = mm(3.5), mm(2.2), mm(2.6)
    CW = W - 2 * M - 2 * bp
    nos, arestas, faixas, g = ctx["nos"], ctx["arestas"], ctx["faixas"], ctx["g"]
    calculada, txs = g["calculada"], ctx["tx"]

    # cabeçalho: título, caso, régua e indicadores
    y = M
    cab = {"titulo": [], "kpis": []}
    for ln in _quebra_total(med, ctx["titulo"], F["tit"], W - 2 * M):
        cab["titulo"].append((M, y, ln))
        y += lh(11.5)
    if ctx["caso_id"]:
        cab["titulo"].append((M, y, ctx["caso_id"], "sub"))
        y += lh(7.5)
    cab["regua"] = (M, y + mm(0.8), W - M, y + mm(0.8) + max(1, mm(0.45)))
    y += mm(3)
    total_v = sum((t["_valor"] for t, c in zip(txs, g["cams"]) if c == 1 and not _devolucao(t)), Decimal(0))
    devolvido = sum((t["_valor"] for t in txs if _devolucao(t)), Decimal(0))
    kpis = [("1ª POSIÇÃO (CALCULADA)" if calculada else "SAIU DA VÍTIMA", _brl(total_v), 2),
            ("TRANSAÇÕES", str(len(txs)), 1), ("CAMADAS", str(ctx["camadas_csv"] or max(faixas)), 1),
            ("PERÍODO" + (" (DATAS LEGÍVEIS)" if _data_ilegivel(txs) and _periodo(txs) else ""), _periodo(txs) or "não informado", 2.4)]
    if devolvido > 0:
        kpis.append(("DEVOLVIDO", _brl(devolvido), 2))
    kh, gk = lh(5.6) + lh(8.6) + 2 * mm(1.5), mm(2)
    unid = (W - 2 * M - gk * (len(kpis) - 1)) / sum(p for _, _, p in kpis)
    kx = M
    for rot, val, peso in kpis:
        w = unid * peso
        cab["kpis"].append({"x": kx, "y": y, "w": w, "h": kh, "rot": rot, "val": val})
        kx += w + gk
    y += kh + mm(3)

    pad = mm(1.5)

    def larg_bloco(n_blocos):
        return min(CW * (0.46 if n_blocos == 1 else 1), (CW - (n_blocos - 1) * gx) / n_blocos)
    alt_linha = {"tag": lh(5.6) + mm(0.5), "nome": lh(7.6), "det": lh(6.3)}
    entradas = {k: [a for a in arestas if a["d"] == k] for k in nos}
    saidas = {k: [a for a in arestas if a["o"] == k] for k in nos}
    for k in nos:
        entradas[k].sort(key=lambda a: ctx["ordem_x"][a["o"]])
        saidas[k].sort(key=lambda a: ctx["ordem_x"][a["d"]])

    faixas_g, rotulos, corredores = [], [], []
    for col in sorted(faixas):
        chaves = faixas[col]
        n = len(chaves)
        cw = larg_bloco(n)
        x0 = M + bp + (CW - (n * cw + (n - 1) * gx)) / 2
        top, hdr_h = y, lh(7) + mm(1.6)
        # altura dos blocos desta camada: a do bloco de conteúdo mais longo
        CH = 2 * pad + max(sum(alt_linha[f] for _, f, _ in _linhas_no(med, nos[k], F, cw - mm(1.1) - 2 * pad)) for k in chaves)
        origens = sorted({a["o"] for k in chaves for a in entradas[k]}, key=lambda k: ctx["ordem_x"][k])
        lane_h = mm(1.9)
        # bloco único abaixo de bloco único da mesma largura: a seta desce reta, sem corredor
        reta = (n == 1 and len(origens) == 1 and abs(nos[origens[0]]["w"] - cw) < 1 and abs(nos[origens[0]]["x"] - x0) < 1)
        # FL06: um corredor por seta (não por origem), para duas saídas da mesma conta não correrem juntas
        grupos = [[a for a in saidas[ok] if a["d"] in chaves] for ok in origens]
        n_lanes = sum(len(g_) for g_ in grupos)
        lanes_h = 0 if reta else ((n_lanes * lane_h + mm(0.8)) if origens else 0)
        # rótulos empilhados acima de cada bloco
        pilhas = {}
        for k in chaves:
            pilha = []
            origens_k = {a["o"] for a in entradas[k]}
            nomes_k = [nos[o]["nome"] for o in origens_k]
            for a in entradas[k]:
                l1, l2, num, pend = _texto_aresta(a, ctx["ordem"], ctx["pos_tx"])
                if len(origens_k) > 1:  # diz de onde veio, para o rótulo não depender da posição da seta
                    o = nos[a["o"]]
                    quem = o["nome"] + (f" ({o['conta']})" if nomes_k.count(o["nome"]) > 1 and o.get("conta") else "")
                    l2 = "de " + quem + (" · " + l2 if l2 else "")
                largura_txt = cw - 2 * mm(1)
                badge = lh(6.8) + mm(0.8) if num else 0
                linhas = [(x, "rot_v") for x in _quebra_total(med, l1, F["rot_v"], largura_txt - badge)]
                linhas += [(x, "rot") for x in _quebra_total(med, l2, F["rot"], largura_txt)]
                pilha.append({"a": a, "linhas": linhas, "num": num, "pend": pend, "badge": badge})
            pilhas[k] = pilha
        alt_pilha = lambda p: sum(len(r["linhas"]) * lh(6.6) + mm(1.6) for r in p)  # noqa: E731
        labels_h = max((alt_pilha(p) for p in pilhas.values()), default=0)
        labels_h = labels_h + mm(1.4) if labels_h else 0
        node_y = top + hdr_h + lanes_h + labels_h
        for i, k in enumerate(chaves):
            nos[k].update({"x": x0 + i * (cw + gx), "y": node_y, "w": cw, "h": CH, "col": col})
        corredores.append((top + hdr_h + mm(0.4), grupos))
        for k in chaves:
            yb = node_y - mm(1.4) - alt_pilha(pilhas[k])
            for r in pilhas[k]:
                r["x"], r["y"], r["cx"] = nos[k]["x"], yb, nos[k]["x"] + cw / 2
                yb += len(r["linhas"]) * lh(6.6) + mm(1.6)
                rotulos.append(r)
        bottom = node_y + CH + mm(1.6)
        # resumo da faixa: o que entrou nela (devolução à parte)
        entrou = [t for k in chaves for a in entradas[k] for t in a["txs"]]
        doc_t = [t for t in entrou if not _hipotese(t) and not _devolucao(t)]
        hip = sum((t["_valor"] for t in entrou if _hipotese(t)), Decimal(0))
        dev = sum((t["_valor"] for t in entrou if _devolucao(t)), Decimal(0))
        if col == min(faixas):
            nome = "ORIGEM (POSIÇÃO CALCULADA)" if calculada else "VÍTIMA"
            saiu = sum((nos[k]["rep_doc"] for k in chaves), Decimal(0))
            resumo = f"transferiu {_brl(saiu)}" if saiu > 0 else ""
        else:
            nome = f"{col}ª CAMADA" + (" (CALCULADA)" if calculada else "")
            partes = []
            if doc_t:
                partes.append(f"recebeu {_brl(sum((t['_valor'] for t in doc_t), Decimal(0)))} em {len(doc_t)} "
                              + ("transação" if len(doc_t) == 1 else "transações"))
            if hip > 0:
                partes.append(f"por hipótese {_brl(hip)}")
            if dev > 0:
                partes.append(f"devolução {_brl(dev)}")
            resumo = " · ".join(partes)
        faixas_g.append({"col": col, "top": top, "bottom": bottom, "nome": nome, "resumo": resumo, "x0": M, "x1": W - M})
        y = bottom + mm(2)

    # setas: saída distribuída na base da origem, corredor próprio da origem, entrada distribuída no topo do destino
    seta = mm(1.6)
    for k in nos:
        for j, a in enumerate(saidas[k]):
            a["ox"] = nos[k]["x"] + nos[k]["w"] * (j + 1) / (len(saidas[k]) + 1)
        for i, a in enumerate(entradas[k]):
            a["ex"] = nos[k]["x"] + nos[k]["w"] * (i + 1) / (len(entradas[k]) + 1)
    # corredores: na mesma origem, a seta que vai à esquerda e sai mais à esquerda fica mais acima; a que vai à
    # direita e sai mais à direita também (assim a descida de uma não atravessa o trecho horizontal da outra)
    lane_h = mm(1.9)
    for base, grupos in corredores:
        j = 0
        for grp in grupos:
            esq = sorted((a for a in grp if a["ex"] < a["ox"]), key=lambda a: a["ox"])
            dir_ = sorted((a for a in grp if a["ex"] >= a["ox"]), key=lambda a: -a["ox"])
            for a in esq + dir_:
                a["lane_y"] = base + j * lane_h + lane_h // 2
                j += 1
    for a in arestas:
        o, d = nos[a["o"]], nos[a["d"]]
        oy, ey = o["y"] + o["h"], d["y"]
        ly = a.get("lane_y", (oy + ey) / 2)
        pts = [(a["ox"], oy), (a["ox"], ly), (a["ex"], ly), (a["ex"], ey - seta)]
        a["pontos"] = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
        a["ponta"] = [(a["ex"], ey), (a["ex"] - seta * 0.55, ey - seta), (a["ex"] + seta * 0.55, ey - seta)]

    # rodapé: legenda (só o que aparece na figura) e nota
    y += mm(0.5)
    tipos = {n["tipo"] for n in nos.values()}
    leg = [("chip", t, r) for t, r in (("origem" if calculada else "vitima", "origem (posição calculada)" if calculada else "vítima"),
                                       ("passagem", "conta de passagem"), ("destino", "último destino documentado"),
                                       ("destino_hip", "destino por hipótese (não documentado)"),
                                       ("agrupado", "contas agrupadas"), ("devolvido", "recebeu devolução"),
                                       ("devolvente", "devolveu à vítima")) if t in tipos]
    leg.append(("linha", "cheia", "seta cheia = transferência documentada"))
    if any(_hipotese(t) for t in txs):
        leg.append(("linha", "tracejada", "seta tracejada = hipótese"))
    if any(_devolucao(t) for t in txs):
        leg.append(("linha", "devolucao", "seta verde = devolução"))
    if any(r["num"] for r in rotulos):
        leg.append(("badge", "", "nº no círculo = ordem cronológica"
                    + (" (seta com soma não tem nº)" if any(len(a["txs"]) > 1 for a in arestas) else "")))
    itens, lx, ly = [], M, y
    for tipo, chave, rot in leg:
        w = mm(5) + med.textlength(rot, font=F["leg"]) + mm(4)
        if lx + w > W - M and lx > M:
            lx, ly = M, ly + lh(6.1) + mm(1)
        itens.append({"x": lx, "y": ly, "tipo": tipo, "chave": chave, "rot": rot})
        lx += w
    y = ly + lh(6.1) + mm(2)
    nota = _nota(any(_hipotese(t) for t in txs), calculada, any(n.get("por_hipotese") for n in nos.values()),
                 "destino" in tipos)
    if ctx["dev_movida"]:
        nota += (" A seta de devolução parte do bloco da conta que devolveu, na faixa seguinte à camada em que ela "
                 "recebeu; a camada lançada no CSV não muda.")
    if _dias_sem_hora(txs):
        nota += " Há transação sem hora: no dia em que isso ocorre, o nº de ordem segue a seq do CSV."
    if _data_ilegivel(txs):
        nota += " Há data fora do padrão dd/mm/aaaa: o período e a ordem cronológica consideram só as datas legíveis."
    nota_l = []
    for ln in _quebra_total(med, nota, F["nota"], W - 2 * M):
        nota_l.append((M, y, ln))
        y += lh(5.8)
    return {"largura": W, "altura": int(y + M), "escala": esc, "dpi": dpi, "F": F, "nos": nos, "arestas": arestas,
            "faixas": faixas_g, "rotulos": rotulos, "cabecalho": cab, "legenda": itens, "nota": nota_l,
            "total_vitima": total_v, "devolvido": devolvido, "mm": mm, "lh": lh, "pt": pt, "calculada": calculada}


def _linhas_no(d, n, F, largura):
    """Texto do bloco: (texto, fonte, cor). Papel do ator conforme os autos; não atribui autoria."""
    fundo, borda = COR_NO[n["tipo"]]
    tag = f"{len(n['membros'])} CONTAS AGRUPADAS" if n["tipo"] == "agrupado" else PAPEL[n["tipo"]]
    out = [(x, "tag", borda) for x in _quebra_total(d, tag, F["tag"], largura)]
    nome = _quebra_total(d, n["nome"], F["nome"], largura)
    if len(nome) > 2:
        nome = [nome[0], _reticencias(d, " ".join(nome[1:]), F["nome"], largura)]
    out += [(x, "nome", COR_TEXTO) for x in nome]
    if n["tipo"] == "agrupado":
        membros = _quebra_total(d, "; ".join(n["membros"]), F["det"], largura)
        if len(membros) > 2:
            membros = [membros[0], _reticencias(d, " ".join(membros[1:]), F["det"], largura)]
        out += [(x, "det", COR_SUAVE) for x in membros]
    else:
        det = " · ".join(x for x in (n["banco"], n["conta"]) if x)
        if det and d.textlength(det, font=F["det"]) > largura:  # não cabe numa linha: a conta ganha linha própria
            det = [x for x in (_reticencias(d, n["banco"], F["det"], largura) if n["banco"] else "",
                               _reticencias(d, n["conta"], F["det"], largura) if n["conta"] else "") if x]
        else:
            det = [det] if det else []
        out += [(x, "det", COR_SUAVE) for x in det]
        marca = _marca_no(n)
        if marca:
            out.append((marca, "det", COR_TEXTO))
    valores = []
    for chave, rot in (("rec_doc", "recebeu"), ("rec_hip", "recebeu por hipótese"), ("rec_dev", "recebeu de volta"),
                       ("rep_doc", "transferiu" if n["tipo"] in ("vitima", "origem") else "repassou"),
                       ("rep_hip", "saída por hipótese"), ("devolveu", "devolveu")):
        if n.get(chave, 0) > 0:
            valores.append(f"{rot} {_brl(n[chave])}")
    junto = " · ".join(valores)
    if valores and d.textlength(junto, font=F["det"]) <= largura:
        valores = [junto]
    return out + [(x, "det", COR_TEXTO) for x in valores]


def desenhar_diagrama(transacoes, saida, titulo="FLUXOGRAMA DO CAMINHO DO DINHEIRO", caso_id="", dpi=300):
    """Desenha o fluxograma vertical (A4 retrato) e grava o PNG em `saida` (com metadado de DPI). Devolve o caminho."""
    if not transacoes:
        raise ValueError("Sem transações com valor documentado para desenhar.")
    saida = str(saida)
    p = planejar(transacoes, dpi=dpi, titulo=titulo, caso_id=caso_id)
    if p["altura"] > ALTURA_MAX_POL * dpi:
        print(f"Aviso: o fluxograma excede a altura útil de uma página A4 mesmo reduzido a {p['escala']:.0%}; "
              "divida a figura por ramo.", file=sys.stderr)
    elif p["escala"] < ESCALA_MIN:
        print(f"Aviso: para caber numa página A4 o fluxograma foi reduzido a {p['escala']:.0%} e o texto pode ficar "
              "ilegível na impressão; divida a figura por ramo.", file=sys.stderr)
    F, mm, lh, pt = p["F"], p["mm"], p["lh"], p["pt"]
    img = Image.new("RGB", (p["largura"], p["altura"]), COR_FUNDO)
    d = ImageDraw.Draw(img)
    esc = p["escala"]
    esp = max(1, int(round(0.5 * dpi / 72 * esc)))  # contorno fino

    # cabeçalho
    for item in p["cabecalho"]["titulo"]:
        x, y, txt = item[:3]
        sub = len(item) > 3
        d.text((x, y), txt, font=F["sub" if sub else "tit"], fill=COR_SUAVE if sub else COR_MARINHO)
    d.rectangle(p["cabecalho"]["regua"], fill=COR_MARINHO)
    for k in p["cabecalho"]["kpis"]:
        d.rounded_rectangle([k["x"], k["y"], k["x"] + k["w"], k["y"] + k["h"]], radius=mm(1.2), fill=COR_FAIXA,
                            outline=COR_FAIXA_BORDA, width=esp)
        d.text((k["x"] + mm(1.8), k["y"] + mm(1.5)), k["rot"], font=F["kpi_r"], fill=COR_SUAVE)
        val = _reticencias(d, k["val"], F["kpi_v"], k["w"] - mm(3.6))
        d.text((k["x"] + mm(1.8), k["y"] + mm(1.5) + lh(5.6)), val, font=F["kpi_v"], fill=COR_TEXTO)

    # faixas das camadas
    for f in p["faixas"]:
        d.rounded_rectangle([f["x0"], f["top"], f["x1"], f["bottom"]], radius=mm(1.6), fill=COR_FAIXA,
                            outline=COR_FAIXA_BORDA, width=esp)

    # setas (por baixo dos blocos e dos rótulos); regra 25: hipótese tracejada; devolução em verde
    larg_linha = max(2, int(round(0.85 * dpi / 72 * esc)))
    for a in p["arestas"]:
        cor = COR_DEVOLUCAO if a["dev"] else COR_LINHA
        if a["hip"]:
            for p1, p2 in zip(a["pontos"], a["pontos"][1:]):
                for seg in _segmentos(p1, p2, True, mm(1.4)):
                    d.line(list(seg), fill=cor, width=larg_linha)
        else:
            d.line(a["pontos"], fill=cor, width=larg_linha, joint="curve")
        d.polygon(a["ponta"], fill=cor)

    # cabeçalho de cada camada por cima das setas que o atravessam
    for f in p["faixas"]:
        tx0, ty0 = f["x0"] + mm(2.2), f["top"] + mm(1)
        fim = tx0 + d.textlength(f["nome"], font=F["faixa"])
        if f["resumo"]:
            fim += mm(1.5) + d.textlength("· " + f["resumo"], font=F["faixa_r"])
        d.rectangle([tx0 - mm(0.8), ty0, fim + mm(0.8), ty0 + lh(7)], fill=COR_FAIXA)
        d.text((tx0, ty0), f["nome"], font=F["faixa"], fill=COR_MARINHO)
        if f["resumo"]:
            d.text((tx0 + d.textlength(f["nome"], font=F["faixa"]) + mm(1.5), ty0 + mm(0.25)), "· " + f["resumo"],
                   font=F["faixa_r"], fill=COR_SUAVE)

    # blocos dos atores
    pad = mm(1.5)
    for n in p["nos"].values():
        fundo, borda = COR_NO[n["tipo"]]
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        d.rounded_rectangle([x, y, x + w, y + h], radius=mm(1.4), fill=fundo, outline=borda, width=max(1, esp))
        d.rounded_rectangle([x, y, x + mm(1.1), y + h], radius=mm(0.5), fill=borda)
        ty = y + pad
        for txt, fonte, cor in _linhas_no(d, n, F, w - mm(1.1) - 2 * pad):
            if txt:
                d.text((x + mm(1.1) + pad, ty), txt, font=F[fonte], fill=cor)
            ty += {"tag": lh(5.6) + mm(0.5), "nome": lh(7.6), "det": lh(6.3)}[fonte]

    # rótulos das setas: nº da ordem cronológica, valor, data/hora, meio e fls.
    for r in p["rotulos"]:
        larguras = [d.textlength(t, font=F[f]) + (r["badge"] if i == 0 else 0) for i, (t, f) in enumerate(r["linhas"])]
        bw = max(larguras) + 2 * mm(1)
        bx, by = r["cx"] - bw / 2, r["y"]
        bh = len(r["linhas"]) * lh(6.6) + mm(0.6)
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=mm(0.8), fill=COR_FUNDO, outline=COR_FAIXA_BORDA, width=esp)
        for i, (txt, fonte) in enumerate(r["linhas"]):
            tx_, ty_ = bx + mm(1), by + mm(0.3) + i * lh(6.6)
            if i == 0 and r["num"]:
                diam = lh(6.8) - mm(0.3)
                d.ellipse([tx_, ty_ + mm(0.1), tx_ + diam, ty_ + mm(0.1) + diam], fill=COR_MARINHO)
                num = str(r["num"])
                d.text((tx_ + (diam - d.textlength(num, font=F["badge"])) / 2, ty_ + mm(0.1) + diam * 0.12), num,
                       font=F["badge"], fill=COR_FUNDO)
                tx_ += r["badge"]
            cor = COR_PENDENTE if (i == 0 and r["pend"]) else (COR_DEVOLUCAO if (i == 0 and r["a"]["dev"]) else COR_TEXTO)
            d.text((tx_, ty_), txt, font=F[fonte], fill=cor)

    # legenda e nota
    for it in p["legenda"]:
        x, y = it["x"], it["y"]
        meio = y + lh(6.1) / 2
        if it["tipo"] == "chip":
            fundo, borda = COR_NO[it["chave"]]
            d.rounded_rectangle([x, meio - mm(1.3), x + mm(3.6), meio + mm(1.3)], radius=mm(0.6), fill=fundo, outline=borda, width=esp)
        elif it["tipo"] == "badge":
            d.ellipse([x + mm(0.6), meio - mm(1.2), x + mm(3), meio + mm(1.2)], fill=COR_MARINHO)
        else:
            cor = COR_DEVOLUCAO if it["chave"] == "devolucao" else COR_LINHA
            passos = range(0, 4) if it["chave"] == "tracejada" else [None]
            for s in passos:
                x0 = x if s is None else x + s * mm(1)
                x1 = x + mm(3.6) if s is None else x0 + mm(0.55)
                d.rectangle([x0, meio - larg_linha / 2, x1, meio + larg_linha / 2], fill=cor)
        d.text((x + mm(5), y), it["rot"], font=F["leg"], fill=COR_TEXTO)
    for x, y, ln in p["nota"]:
        d.text((x, y), ln, font=F["nota"], fill=COR_SUAVE)

    os.makedirs(os.path.dirname(os.path.abspath(saida)), exist_ok=True)
    img.save(saida, "PNG", dpi=(dpi, dpi))
    return saida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("saida")
    ap.add_argument("--caso", default="")
    ap.add_argument("--dpi", type=int, default=300)
    a = ap.parse_args()
    txs = carregar_transacoes(a.csv)
    if not txs:
        raise SystemExit("Nenhuma transação com valor documentado no CSV.")
    print(desenhar_diagrama(txs, a.saida, caso_id=a.caso, dpi=a.dpi))


if __name__ == "__main__":
    main()
