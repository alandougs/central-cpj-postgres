#!/usr/bin/env python3
"""FL01 — confere o fluxo-financeiro.csv contra a regra 25 (caminho do dinheiro da vítima).

Usado pelo conferir_minuta.py (achados no mesmo formato do gate) e pelo gerar_docx.py (estado_csv).
Só lê o CSV e o cabeçalho da minuta.

`categoria_vinculo` aceita (sem distinção de acento, caixa ou espaço/sublinhado): `documentado` (ou vazio),
`hipotese_compativel` e `devolucao`. Qualquer outro valor bloqueia: o CSV só guarda o dinheiro da vítima.

BLOQUEIA
  FLUXO_AUSENTE             sem transação com valor no CSV e sem `fluxograma_dispensa:` (20+ caracteres) na minuta
  FLUXO_ILEGIVEL            o CSV existe mas não abre como UTF-8 (ex.: gravado pelo Excel em ANSI): salvar em UTF-8
  FLUXO_SEM_CAMADA          coluna `camada` ausente ou vazia em alguma linha
  FLUXO_CATEGORIA_INVALIDA  `categoria_vinculo` fora da lista (colateral, mistura, sem individualização, contexto,
                            tentativa, saldo preexistente...): não é dinheiro da vítima e fica fora do CSV
  FLUXO_SEM_ENCADEAMENTO    repasse (camada > 1) cuja origem não recebeu da vítima em camada anterior, ou sem titular
  FLUXO_EXCEDE_PARCELA      a conta repassa, no total, mais do que recebeu da vítima
  FLUXO_HIPOTESE_INVALIDA   `hipotese_compativel` na camada 1 (a saída da vítima é documentada) ou sem observação que
                            explique a compatibilidade e a lacuna de conciliação
REVISAR
  FLUXO_DISPENSADO          fluxograma dispensado pela justificativa do cabeçalho (o operador confere)
  FLUXO_HIPOTESE            repasse lançado como hipótese (seta tracejada): conferir antes de entregar
  FLUXO_ORIGEM_NAO_VITIMA   origem da camada 1 que não contém o nome de nenhuma vítima do cabeçalho (`vitimas:`):
                            conferir se é mesmo dinheiro da vítima (ex.: restituição, cartão vinculado)
"""
import csv
import os
import re
import unicodedata
from decimal import Decimal, InvalidOperation

DOCUMENTADO, HIPOTESE, DEVOLUCAO = "documentado", "hipotese_compativel", "devolucao"
CATEGORIAS = {"", DOCUMENTADO, HIPOTESE, DEVOLUCAO}
MIN_JUSTIFICATIVA = 20
TOLERANCIA = Decimal("0.01")


def _sem_acento(s):
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode()


def categoria(t):
    """`categoria_vinculo` normalizada: minúsculas, sem acento, espaços/hífens como '_'."""
    return re.sub(r"[\s\-]+", "_", _sem_acento(t.get("categoria_vinculo")).strip().lower())


def eh_hipotese(t):
    return categoria(t) == HIPOTESE


def _valor(txt):
    """'1.234,56' | '1234,56' | '1500.00' | '1.500' (milhar) -> Decimal; vazio, inválido ou <= 0 -> None."""
    s = str(txt or "").replace("R$", "").replace(" ", "").strip()
    if not s:
        return None
    if re.fullmatch(r"\d{1,3}(,\d{3})+\.\d{1,2}", s):  # formato americano 1,500.00
        s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        v = Decimal(s)
    except InvalidOperation:
        return None
    return v if v > 0 else None


def _chave(nome):
    s = _sem_acento(nome).upper()
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _camada(txt):
    m = re.fullmatch(r"\s*(\d+)\s*", str(txt or ""))
    return int(m.group(1)) if m else None


def delimitador(primeira_linha):
    """Separador decidido só pela linha de cabeçalho (observações com vírgulas não confundem)."""
    return ";" if primeira_linha.count(";") >= primeira_linha.count(",") else ","


def _ler_tudo(caminho):
    """('ausente'|'ilegivel'|'vazio'|'ok', cabeçalho, linhas com valor > 0, todas as linhas não vazias)."""
    if not caminho or not os.path.isfile(caminho):
        return "ausente", [], [], []
    try:
        with open(caminho, encoding="utf-8-sig", newline="") as f:
            delim = delimitador(f.readline())
            f.seek(0)
            leitor = csv.DictReader(f, delimiter=delim)
            cab = [(c or "").strip().lower() for c in (leitor.fieldnames or [])]
            linhas, todas = [], []
            for i, ln in enumerate(leitor, 2):
                ln = {(k or "").strip().lower(): (v or "").strip() for k, v in ln.items() if k}
                if not any(ln.values()):
                    continue
                ln["_linha"] = i
                todas.append(ln)
                v = _valor(ln.get("valor"))
                if v is not None:
                    ln["_valor"] = v
                    linhas.append(ln)
    except (OSError, csv.Error, UnicodeDecodeError):
        return "ilegivel", [], [], []
    return ("ok" if linhas else "vazio"), cab, linhas, todas


def _ler(caminho):
    """('ausente'|'ilegivel'|'vazio'|'ok', cabeçalho em minúsculas, linhas com valor > 0)."""
    return _ler_tudo(caminho)[:3]


def estado_csv(caminho):
    """'ausente' | 'ilegivel' | 'vazio' (sem transação com valor) | 'ok' (há caminho do dinheiro)."""
    return _ler(caminho)[0]


def carregar(caminho):
    """(cabeçalho em minúsculas, linhas com valor > 0). CSV ausente ou ilegível -> ([], [])."""
    _, cab, linhas = _ler(caminho)
    return cab, linhas


def _brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _vitimas(meta):
    return [k for k in (_chave(x) for x in re.split(r"[,;/]|\be\b", meta.get("vitimas") or "", flags=re.I)) if len(k) >= 5]


def verificar(caminho_csv, meta):
    """Lista de achados (dicts no formato do conferir_minuta.py) para o fluxo do caso."""
    achados = []

    def add(nivel, codigo, detalhe, dado="", linha_csv=None):
        achados.append({"nivel": nivel, "codigo": codigo, "linha": None, "secao": "fluxo-financeiro.csv",
                        "tipo": "fluxo", "dado": dado, "citado": "", "paginas_citadas": [], "localizado_em": [],
                        "detalhe": detalhe + (f" (linha {linha_csv} do CSV)" if linha_csv else ""), "trecho": ""})

    dispensa = (meta.get("fluxograma_dispensa") or "").strip()
    estado, cab, txs, todas = _ler_tudo(caminho_csv)
    for t in todas:  # categoria fora da lista bloqueia mesmo em linha sem valor válido
        if "_valor" not in t and categoria(t) not in CATEGORIAS:
            add("BLOQUEIA", "FLUXO_CATEGORIA_INVALIDA", "o CSV guarda só o dinheiro da vítima: retire a linha (categoria "
                "fora da lista e valor ausente ou ilegível)", dado=f"{t.get('valor') or 'sem valor'} [{categoria(t)}]",
                linha_csv=t["_linha"])
    if estado == "ilegivel":
        add("BLOQUEIA", "FLUXO_ILEGIVEL", "o fluxo-financeiro.csv existe mas não abre como texto UTF-8 (ex.: gravado "
            "pelo Excel em ANSI): salve-o em UTF-8 e rode de novo")
        return achados
    if not txs:
        if len(dispensa) >= MIN_JUSTIFICATIVA:
            add("REVISAR", "FLUXO_DISPENSADO", "fluxograma dispensado pela justificativa do cabeçalho: conferir se os "
                "autos de fato não trazem dado de movimentação", dado=dispensa[:200])
        else:
            add("BLOQUEIA", "FLUXO_AUSENTE", "fluxograma obrigatório (regra 25): monte o 02-analise/fluxo-financeiro.csv "
                "com o caminho do dinheiro da vítima ou, se os autos não trazem nenhum dado de movimentação, justifique "
                f"em `fluxograma_dispensa:` no cabeçalho da minuta ({MIN_JUSTIFICATIVA}+ caracteres)")
        return achados

    sem_camada = [t["_linha"] for t in txs if _camada(t.get("camada")) is None]
    if "camada" not in cab or sem_camada:
        add("BLOQUEIA", "FLUXO_SEM_CAMADA", "preencha `camada` em todas as linhas (1 = saída da vítima; 2 = repasse do "
            "1º recebedor...): sem ela o fluxograma não identifica a vítima",
            dado=", ".join(map(str, sem_camada[:10])) if "camada" in cab else "coluna ausente")
        return achados

    vitimas = _vitimas(meta)
    if not vitimas:
        add("REVISAR", "FLUXO_ORIGEM_NAO_VITIMA", "o cabeçalho da minuta não traz `vitimas:`: não foi possível conferir "
            "se as saídas da camada 1 partem da vítima (crédito de terceiro não entra)")
    validas = []
    for t in txs:
        cat, c = categoria(t), _camada(t["camada"])
        if cat not in CATEGORIAS:
            add("BLOQUEIA", "FLUXO_CATEGORIA_INVALIDA", "o CSV guarda só o dinheiro da vítima: `categoria_vinculo` aceita "
                "documentado, hipotese_compativel ou devolucao; saldo, crédito de terceiro, tentativa ou valor não "
                "individualizado fica fora do CSV, do texto e da figura", dado=f"{_brl(t['_valor'])} [{cat}]",
                linha_csv=t["_linha"])
            continue
        if cat == HIPOTESE:
            if c == 1:
                add("BLOQUEIA", "FLUXO_HIPOTESE_INVALIDA", "a saída da vítima (camada 1) é documentada; hipótese só a "
                    "partir do ponto de mistura", dado=_brl(t["_valor"]), linha_csv=t["_linha"])
            elif not (t.get("observacoes") or "").strip():
                add("BLOQUEIA", "FLUXO_HIPOTESE_INVALIDA", "explique em `observacoes` a compatibilidade de valor e "
                    "horário e a lacuna de conciliação", dado=_brl(t["_valor"]), linha_csv=t["_linha"])
            else:
                add("REVISAR", "FLUXO_HIPOTESE", "repasse lançado como hipótese (seta tracejada): conferir antes de "
                    "entregar", dado=_brl(t["_valor"]), linha_csv=t["_linha"])
        if c == 1 and vitimas and not any(v in _chave(t.get("origem_titular")) for v in vitimas):
            add("REVISAR", "FLUXO_ORIGEM_NAO_VITIMA", "a origem desta saída da camada 1 não contém o nome de nenhuma "
                "vítima do cabeçalho: confirme que é dinheiro da vítima (crédito de terceiro não entra)",
                dado=t.get("origem_titular") or "origem não informada", linha_csv=t["_linha"])
        validas.append(t)

    # Parcela da vítima por conta: tudo o que a conta recebeu, em qualquer camada, contra tudo o que repassou.
    recebido_em = {}  # titular -> {camada: soma recebida}
    for t in validas:
        k = _chave(t.get("destino_titular"))
        if k:
            por_camada = recebido_em.setdefault(k, {})
            c = _camada(t["camada"])
            por_camada[c] = por_camada.get(c, Decimal(0)) + t["_valor"]
    enviado_em = {}  # titular -> {camada: soma repassada}
    for t in validas:
        c = _camada(t["camada"])
        if c == 1:
            continue
        k = _chave(t.get("origem_titular"))
        if not k or not any(cr < c for cr in recebido_em.get(k, {})):
            add("BLOQUEIA", "FLUXO_SEM_ENCADEAMENTO", f"a origem deste repasse da camada {c} não recebeu valor da vítima "
                "em camada anterior (ou está sem titular): só entra o caminho que parte da vítima; confira também a "
                "grafia do titular", dado=f"{t.get('origem_titular') or 'origem não informada'} → {_brl(t['_valor'])}",
                linha_csv=t["_linha"])
            continue
        por_camada = enviado_em.setdefault(k, {})
        por_camada[c] = por_camada.get(c, Decimal(0)) + t["_valor"]
    # Até cada camada de repasse, a conta só pode ter repassado o que recebeu da vítima em camadas anteriores.
    for nome, envios in enviado_em.items():
        acumulado = Decimal(0)
        for c in sorted(envios):
            acumulado += envios[c]
            recebido = sum(v for cr, v in recebido_em[nome].items() if cr < c)
            if acumulado > recebido + TOLERANCIA:
                add("BLOQUEIA", "FLUXO_EXCEDE_PARCELA", f"até a camada {c} a conta repassa {_brl(acumulado)}, mas "
                    f"recebeu {_brl(recebido)} da vítima antes disso: lance só a parcela da vítima; o excedente é saldo "
                    "ou crédito de terceiros", dado=nome)
                break
    return achados
