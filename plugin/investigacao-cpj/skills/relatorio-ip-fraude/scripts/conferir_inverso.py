#!/usr/bin/env python3
"""Conferência inversa financeira (MQ13): identifica dados financeiros dos autos ausentes na minuta.

Varre as folhas financeiras extraídas em ``01-extracao/<doc>/transcricao.md``, extrai
valores, contas, agências, chaves Pix, CPF/CNPJ, IDs de transação e horários, e verifica
quais não constam no corpo da minuta (``minuta-vNN.md``).

Regra de contenção (MQ13): as saídas ``conferencia-inversa-vNN.json`` e ``.md`` gravam
exclusivamente códigos, identificadores estruturados e localizadores (documento, página
do PDF e folhas), jamais trechos narrativos dos autos.
"""

from __future__ import annotations

import argparse
import csv
import glob
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from conferir_minuta import (  # noqa: E402
    pasta_caso,
    NUMERICOS,
    RE_FLS,
    RE_MOEDA_PAG,
    RE_PAG,
    canon_num,
    carregar_documentos,
    carregar_mapa_fls,
    dec_brl,
    extrair_dados,
    fmt_brl,
    indexar_pagina,
    ler_minuta,
    procura,
    sem_acento,
    ws_padrao,
)

SCHEMA_INVERSO = "cpj-conferencia-inversa/1"

TIPOS_FINANCEIROS = {
    "valor",
    "conta",
    "agencia",
    "chave_pix",
    "cpf",
    "cnpj",
    "id_transacao",
    "horario",
}

CODIGO_OMISSAO = {
    "valor": "OMITIDO_VALOR",
    "conta": "OMITIDO_CONTA",
    "agencia": "OMITIDO_AGENCIA",
    "chave_pix": "OMITIDO_CHAVE_PIX",
    "cpf": "OMITIDO_CPF",
    "cnpj": "OMITIDO_CNPJ",
    "id_transacao": "OMITIDO_ID_TRANSACAO",
    "horario": "OMITIDO_HORARIO",
}

RE_FINANCEIRO_TERMOS = re.compile(
    r"\b(?:extrato|comprovante|transfer[êe]ncia|pix|ted|doc|ag[êe]ncia|conta\s+corrente|"
    r"conta\s+poupan[çc]a|conta\s+pagamento|conta\s+digital|chave\s*pix|saldo|lan[çc]amento|"
    r"cr[ée]dito|d[ée]bito|pagamento|dep[óo]sito|estorno|remetente|destinat[áa]rio|"
    r"favorecido|pagador|recebedor|bacen|ccs|sisbajud|coaf|rif|quebra\s+de\s+sigilo|"
    r"movimenta[çc][ãa]o\s+financeira)\b",
    re.I,
)
RE_CIFRAO = re.compile(r"R\$\s*\d")
RE_ID_E = re.compile(r"\bE\d{8}[0-9A-Za-z]{23}\b")
RE_CHAVE_PIX_LABEL = re.compile(
    r"\bchave\s*pix\b\s*(?:[:\-]\s*|\s+)([^\s,;|\[\]()\n]{5,80})",
    re.I,
)
RE_HORARIO = re.compile(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?!\d)")
RE_HORARIO_BR = re.compile(r"(?<!\d)([01]?\d|2[0-3])h([0-5]\d)\b", re.I)


def _versao_minuta(caminho_minuta: str) -> str:
    m = re.search(r"minuta-(v\d+)", os.path.basename(caminho_minuta), re.I)
    return m.group(1).lower() if m else "v01"


def _ultima_minuta(caso_dir: str) -> str:
    pasta_rel = os.path.join(caso_dir, "03-relatorios")
    candidatos = sorted(glob.glob(os.path.join(pasta_rel, "minuta-v*.md")))
    if not candidatos:
        raise FileNotFoundError(f"Nenhuma minuta-vNN.md encontrada em {pasta_rel}")
    return candidatos[-1]


def _folhas_fluxo(caso_dir: str) -> set[int]:
    """Lê números de folhas eventualmente referenciados em 02-analise/fluxo-financeiro.csv."""
    caminho = os.path.join(caso_dir, "02-analise", "fluxo-financeiro.csv")
    folhas: set[int] = set()
    if not os.path.isfile(caminho):
        return folhas
    try:
        with open(caminho, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f, delimiter=";"):
                for col in ("fls", "folha", "folhas", "origem_fls"):
                    val = (row.get(col) or "").strip()
                    for n in re.findall(r"\d{1,5}", val):
                        folhas.add(int(n))
    except (OSError, csv.Error):
        return set()
    return folhas


def _fls_pagina(doc_nome: str, pg: int, texto_pg: str, mapa_reverso: dict[tuple[str, int], list[int]]) -> str:
    """Resolve folha real da página via Mapa de folhas ou marcador ``fls. N`` na página."""
    fls_lista = mapa_reverso.get((doc_nome, pg))
    if fls_lista:
        return ",".join(str(x) for x in sorted(set(fls_lista)))
    encontrados = []
    for m in RE_FLS.finditer(texto_pg):
        encontrados.append(m.group(1))
    return encontrados[0] if encontrados else ""


def eh_folha_financeira(texto_pg: str, fls_str: str, folhas_fluxo: set[int]) -> bool:
    """Identifica se a página pertence a contexto documental financeiro."""
    if fls_str:
        for part in re.findall(r"\d+", fls_str):
            if int(part) in folhas_fluxo:
                return True
    norm = sem_acento(texto_pg)
    if RE_FINANCEIRO_TERMOS.search(norm):
        return True
    if RE_CIFRAO.search(texto_pg) or RE_ID_E.search(texto_pg):
        return True
    return False


def _norm_horario(h: str) -> tuple[str, str]:
    """Retorna (HH:MM:SS_ou_HH:MM, HH:MM) com zero à esquerda."""
    p = h.strip().split(":")
    hh = p[0].zfill(2)
    mm = p[1].zfill(2)
    hm = f"{hh}:{mm}"
    full = f"{hm}:{p[2].zfill(2)}" if len(p) == 3 else hm
    return full, hm


def _extrair_horarios_minuta(corpo_minuta: str) -> tuple[set[str], set[str]]:
    exatos: set[str] = set()
    minutos: set[str] = set()
    for m in RE_HORARIO.finditer(corpo_minuta):
        full, hm = _norm_horario(m.group(0))
        exatos.add(full)
        minutos.add(hm)
    for m in RE_HORARIO_BR.finditer(corpo_minuta):
        hm = f"{m.group(1).zfill(2)}:{m.group(2).zfill(2)}"
        exatos.add(hm)
        minutos.add(hm)
    return exatos, minutos


def _extrair_itens_financeiros(texto_pg: str) -> list[tuple[str, str]]:
    """Extrai itens financeiros candidatos da página sem reter prosa dos autos."""
    itens: list[tuple[str, str]] = []
    vistos: set[tuple[str, str]] = set()

    def add(tipo: str, dado: str, chave_canon: str) -> None:
        if (tipo, chave_canon) not in vistos:
            vistos.add((tipo, chave_canon))
            itens.append((tipo, dado))

    for tipo, dado in extrair_dados(texto_pg):
        if tipo not in TIPOS_FINANCEIROS:
            continue
        if tipo == "valor":
            dec = dec_brl(dado)
            canon = str(dec) if dec is not None else dado
            add(tipo, fmt_brl(dec) if dec is not None else dado, canon)
        elif tipo in NUMERICOS:
            add(tipo, dado, canon_num(dado))
        else:
            add(tipo, dado, dado.upper())

    # Valores monetários explícitos em tabelas/extratos sem prefixo R$
    limpo = RE_PAG.sub(lambda m: " " * len(m.group(0)), texto_pg)
    limpo = RE_FLS.sub(lambda m: " " * len(m.group(0)), limpo)
    for m in RE_MOEDA_PAG.finditer(limpo):
        pos_fim = m.end(1)
        if pos_fim < len(limpo) and limpo[pos_fim:pos_fim + 2].strip().startswith("%"):
            continue
        dec = dec_brl(m.group(1))
        if dec is not None:
            add("valor", fmt_brl(dec), str(dec))

    # Chaves Pix explícitas após o rótulo "Chave Pix:" (ex.: telefone sem DDD pontuado, aleatória)
    for m in RE_CHAVE_PIX_LABEL.finditer(limpo):
        bruto = m.group(1).strip().rstrip(".,;")
        if len(bruto) < 5 or re.fullmatch(r"[-–—_.]+", bruto):
            continue
        if bruto.lower() in {"nao", "não", "cpf", "cnpj", "email", "telefone", "celular", "aleatoria", "aleatória"}:
            continue
        digs = canon_num(bruto)
        # Se já foi capturado exatamente como cpf/cnpj/email/uuid, evita duplicidade desnecessária
        if any(
            t in {"cpf", "cnpj", "chave_pix"} and (c == digs or c == bruto.upper())
            for t, c in vistos
        ):
            continue
        canon = digs if digs and len(digs) >= 8 and "@" not in bruto else bruto.upper()
        add("chave_pix", bruto, canon)

    # Horários (HH:MM ou HH:MM:SS)
    for m in RE_HORARIO.finditer(limpo):
        bruto = m.group(0)
        full, _ = _norm_horario(bruto)
        add("horario", bruto, full)

    return itens


def _presente_na_minuta(
    tipo: str,
    dado: str,
    formas_exata: dict,
    formas_ocr: dict,
    horas_exatas: set[str],
    horas_minutos: set[str],
) -> bool:
    if tipo == "horario":
        full, hm = _norm_horario(dado)
        return full in horas_exatas or hm in horas_minutos
    if tipo == "chave_pix" and "@" not in dado and any(c.isdigit() for c in dado):
        digs = canon_num(dado)
        if digs and len(digs) >= 8:
            if procura("telefone", digs, formas_exata) or procura("telefone", digs, formas_ocr):
                return True
    return procura(tipo, dado, formas_exata) or procura(tipo, dado, formas_ocr, ocr=True)


def _formatar_markdown(relatorio: dict) -> str:
    versao = relatorio["versao_minuta"]
    linhas = [
        f"# Conferência Inversa Financeira — {versao}",
        "",
        f"- Caso: `{relatorio['caso']}`",
        f"- Folhas financeiras analisadas: `{relatorio['folhas_financeiras_analisadas']}`",
        f"- Itens financeiros extraídos: `{relatorio['total_itens_financeiros']}`",
        f"- Presentes na minuta: `{relatorio['total_presentes_minuta']}`",
        f"- Ausentes da minuta: `{relatorio['total_omitidos']}`",
        "",
    ]
    if not relatorio["omitidos"]:
        linhas.append("Nenhum dado financeiro omitido nas folhas analisadas.")
        linhas.append("")
        return "\n".join(linhas)

    linhas.extend([
        "| Código | Tipo | Identificador | Documento | Pág. PDF | Fls. |",
        "|---|---|---|---|---|---|",
    ])
    for item in relatorio["omitidos"]:
        fls_txt = item["fls"] or "—"
        linhas.append(
            f"| `{item['codigo']}` | `{item['tipo']}` | `{item['dado']}` | "
            f"`{item['doc']}` | `{item['pagina']}` | `{fls_txt}` |"
        )
    linhas.append("")
    return "\n".join(linhas)


def _validar_caminho_saida(caminho: str, base_dir: str) -> None:
    if os.path.islink(caminho) or os.path.isjunction(caminho):
        raise ValueError(f"Saída recusada (link/junção): {caminho}")
    if os.path.commonpath([os.path.realpath(base_dir), os.path.realpath(caminho)]) != os.path.realpath(base_dir):
        raise ValueError(f"Saída fora da pasta do caso: {caminho}")


def conferir_inverso(
    caso_dir: str | os.PathLike,
    minuta_path: str | os.PathLike | None = None,
    saida_json: str | os.PathLike | None = None,
    saida_md: str | os.PathLike | None = None,
    gravar: bool = True,
) -> dict:
    """Executa a conferência inversa das folhas financeiras contra a minuta do caso."""
    import json

    caso_str = os.path.abspath(os.fspath(caso_dir))
    ext_dir = os.path.join(caso_str, "01-extracao")
    if not os.path.isdir(ext_dir):
        raise FileNotFoundError(f"Extração não encontrada: {ext_dir}")

    minuta_str = os.path.abspath(os.fspath(minuta_path)) if minuta_path else _ultima_minuta(caso_str)
    if os.path.islink(minuta_str) or os.path.isjunction(minuta_str) or not os.path.isfile(minuta_str):
        raise FileNotFoundError(f"Minuta inválida ou ausente: {minuta_str}")

    docs = carregar_documentos(ext_dir)
    mapa = carregar_mapa_fls(minuta_str, docs)
    mapa_reverso: dict[tuple[str, int], list[int]] = {}
    for fl, pares in (mapa.get("folhas") or {}).items():
        for doc_dict, pg in pares:
            mapa_reverso.setdefault((doc_dict["doc"], pg), []).append(fl)

    linhas, _meta, inicio, _tem_fm = ler_minuta(minuta_str)
    corpo_minuta = "\n".join(linhas[inicio:])
    indice_minuta = indexar_pagina(corpo_minuta)
    formas_exata, formas_ocr = indice_minuta["exato"], indice_minuta["ocr"]
    horas_exatas, horas_minutos = _extrair_horarios_minuta(corpo_minuta)

    folhas_fluxo = _folhas_fluxo(caso_str)
    folhas_fin_qtd = 0
    total_itens = 0
    total_presentes = 0
    omitidos: list[dict] = []

    for d in docs:
        doc_nome = d["doc"]
        for pg in sorted(d["paginas"]):
            texto_pg = d["paginas"][pg]
            fls_str = _fls_pagina(doc_nome, pg, texto_pg, mapa_reverso)
            if not eh_folha_financeira(texto_pg, fls_str, folhas_fluxo):
                continue
            folhas_fin_qtd += 1
            for tipo, dado in _extrair_itens_financeiros(texto_pg):
                total_itens += 1
                if _presente_na_minuta(tipo, dado, formas_exata, formas_ocr, horas_exatas, horas_minutos):
                    total_presentes += 1
                else:
                    omitidos.append({
                        "codigo": CODIGO_OMISSAO[tipo],
                        "tipo": tipo,
                        "dado": dado,
                        "doc": doc_nome,
                        "pagina": pg,
                        "fls": fls_str,
                    })

    versao = _versao_minuta(minuta_str)
    resultado = {
        "schema": SCHEMA_INVERSO,
        "caso": os.path.basename(caso_str),
        "versao_minuta": versao,
        "folhas_financeiras_analisadas": folhas_fin_qtd,
        "total_itens_financeiros": total_itens,
        "total_presentes_minuta": total_presentes,
        "total_omitidos": len(omitidos),
        "omitidos": omitidos,
    }

    if gravar:
        pasta_rel = os.path.join(caso_str, "03-relatorios")
        os.makedirs(pasta_rel, exist_ok=True)
        dest_json = os.path.abspath(os.fspath(saida_json)) if saida_json else os.path.join(
            pasta_rel, f"conferencia-inversa-{versao}.json"
        )
        dest_md = os.path.abspath(os.fspath(saida_md)) if saida_md else os.path.join(
            pasta_rel, f"conferencia-inversa-{versao}.md"
        )
        _validar_caminho_saida(dest_json, caso_str)
        _validar_caminho_saida(dest_md, caso_str)
        with open(dest_json, "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False, indent=2)
        with open(dest_md, "w", encoding="utf-8") as f:
            f.write(_formatar_markdown(resultado))

    return resultado


def _resolver_caso(caso_arg: str, ws: str | None) -> str:
    if os.path.isdir(caso_arg) and os.path.isdir(os.path.join(caso_arg, "01-extracao")):
        return os.path.abspath(caso_arg)
    base_ws = os.path.abspath(ws) if ws else ws_padrao()
    return pasta_caso(base_ws, caso_arg)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Conferência inversa financeira dos autos contra a minuta (MQ13).")
    ap.add_argument("caso", help="ID do caso (ex.: OS-9913-2026) ou caminho da pasta do caso.")
    ap.add_argument("--ws", help="Caminho do workspace CPJ.")
    ap.add_argument("--minuta", help="Caminho explícito da minuta-vNN.md.")
    ap.add_argument("--saida-json", help="Caminho alternativo para o JSON de saída.")
    ap.add_argument("--saida-md", help="Caminho alternativo para o Markdown de saída.")
    ap.add_argument("--estrito", action="store_true", help="Retorna código 1 se houver itens omitidos.")
    args = ap.parse_args(argv)

    try:
        caso_dir = _resolver_caso(args.caso, args.ws)
        res = conferir_inverso(
            caso_dir,
            minuta_path=args.minuta,
            saida_json=args.saida_json,
            saida_md=args.saida_md,
            gravar=True,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    print(
        f"Conferência inversa {res['versao_minuta']} ({res['caso']}): "
        f"{res['folhas_financeiras_analisadas']} folha(s) financeira(s), "
        f"{res['total_itens_financeiros']} item(ns), {res['total_omitidos']} omitido(s)."
    )
    if args.estrito and res["total_omitidos"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
