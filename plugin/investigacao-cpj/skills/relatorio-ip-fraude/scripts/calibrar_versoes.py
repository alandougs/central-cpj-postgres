#!/usr/bin/env python3
"""K01 — compara localmente a minuta gerada com o FINAL do investigador e propõe lições genéricas.

Nada sai do computador. O comparativo usa só contagens (palavras, citações, termos de cautela, tópicos...), nunca
copia trecho, nome ou número do caso. As lições vêm de um catálogo fixo (CATALOGO): é impossível um dado de caso
chegar a calibracao\\ por aqui. Só entra no arquivo o que o investigador aprova, por id.

Uso (CLI): calibrar_versoes.py <minuta.md> <final.(md|docx|pdf)>   -> imprime a proposta em JSON (não grava)
"""
import datetime
import difflib
import io
import json
import os
import re
import sys

SECAO = "## 8. Lições aprovadas pelo comparativo minuta × FINAL"

CATALOGO = {
    "mais-conciso": "O investigador costuma enxugar o texto da minuta: redigir mais conciso, sem repetir fatos já ditos.",
    "mais-completo": "O investigador costuma acrescentar conteúdo à minuta: detalhar mais a dinâmica dos fatos e as circunstâncias.",
    "reforcar-cautela": "Reforçar a linguagem prudente (\"em tese\", \"investigado(a)\", \"há indícios\") ao tratar de autoria.",
    "menos-citacoes": "Reduzir a densidade de citações de página/folha: manter apenas nos pontos-chave e nos valores.",
    "mais-citacoes": "Ampliar as citações de página/folha: o investigador acrescenta a origem em mais afirmações.",
    "sem-topicos": "Preferir texto corrido; o investigador converte tópicos e listas em parágrafos.",
    "paragrafos-curtos": "Preferir parágrafos mais curtos e diretos.",
    "paragrafos-longos": "Agrupar ideias em parágrafos mais completos, em vez de frases soltas.",
    "menos-valores": "Citar menos valores de forma dispersa: concentrar os valores no resumo da dinâmica financeira.",
    "mais-valores": "Detalhar mais os valores e datas das transferências no texto.",
    "limpar-pendencias": "Eliminar marcadores de pendência e texto-guia do modelo antes de entregar a minuta.",
    "reescrita-profunda": "A minuta foi muito reescrita: conferir aderência ao estilo CPJ (texto corrido, foco na dinâmica e nos valores).",
}

RE_CAUTELA = re.compile(r"\bem tese\b|\binvestigad[oa]s?\b|\bind[íi]cios?\b|\bsupost[oa]s?\b|\bsupostamente\b", re.I)
RE_CITA = re.compile(r"\b(?:p[áa]gs?\.?|p[áa]ginas?|fls?\.?)\s*\d", re.I)
RE_VALOR = re.compile(r"R\$\s*[\d.]+,\d{2}")
RE_TOPICO = re.compile(r"^\s*(?:[-*•–]|\d{1,2}[.)])\s+\S", re.M)
RE_PENDENTE = re.compile(r"\{[^{}\n]{1,200}\}|\[\s*PENDENTE[^\]\n]*\]|\bPREENCHER\b|\(A\)|A\(o\)", re.I)


def ler_texto(nome, dados):
    """Texto do arquivo enviado (md/txt/docx/pdf), lido em memória."""
    ext = os.path.splitext(nome or "")[1].lower()
    if ext in (".md", ".txt", ""):
        return dados.decode("utf-8", errors="replace")
    if ext == ".docx":
        import docx
        d = docx.Document(io.BytesIO(dados))
        partes = [p.text for p in d.paragraphs]
        for t in d.tables:
            partes += [c.text for r in t.rows for c in r.cells]
        return "\n".join(partes)
    if ext == ".pdf":
        import pypdf
        r = pypdf.PdfReader(io.BytesIO(dados))
        return "\n".join((p.extract_text() or "") for p in r.pages)
    raise ValueError("Formato não suportado: envie PDF, DOCX ou MD.")


def _corpo(txt):
    """Remove o cabeçalho YAML da minuta, se houver."""
    if txt.startswith("---"):
        fim = txt.find("\n---", 3)
        if fim > 0:
            return txt[fim + 4:]
    return txt


def metricas(txt):
    txt = _corpo(txt)
    palavras = re.findall(r"\w+", txt)
    paragrafos = [p for p in re.split(r"\n\s*\n", txt) if len(p.split()) >= 5 and not RE_TOPICO.match(p)]
    n = max(len(palavras), 1)
    return {
        "palavras": len(palavras),
        "cautela_por_mil": round(1000 * len(RE_CAUTELA.findall(txt)) / n, 1),
        "citacoes_por_mil": round(1000 * len(RE_CITA.findall(txt)) / n, 1),
        "valores": len(RE_VALOR.findall(txt)),
        "topicos": len(RE_TOPICO.findall(txt)),
        "pendencias": len(RE_PENDENTE.findall(txt)),
        "palavras_por_paragrafo": round(sum(len(p.split()) for p in paragrafos) / max(len(paragrafos), 1), 1),
    }


def _sentencas(txt):
    return [re.sub(r"\s+", " ", s).strip().lower() for s in re.split(r"(?<=[.!?])\s+", _corpo(txt)) if len(s.split()) >= 4]


def similaridade(minuta, final):
    a, b = _sentencas(minuta), _sentencas(final)
    if not a or not b:
        return 0.0
    conj = set(b)
    return round(sum(1 for s in a if s in conj or difflib.get_close_matches(s, b, 1, 0.85)) / len(a), 2)


def comparar(minuta, final):
    """{'metricas': {...}, 'licoes': [{'id', 'texto'}]} — só números e frases do catálogo."""
    m, f = metricas(minuta), metricas(final)
    ids = []
    if m["palavras"] and f["palavras"] < 0.8 * m["palavras"]:
        ids.append("mais-conciso")
    elif m["palavras"] and f["palavras"] > 1.2 * m["palavras"]:
        ids.append("mais-completo")
    if f["cautela_por_mil"] >= 1.5 * max(m["cautela_por_mil"], 0.5) and f["cautela_por_mil"] - m["cautela_por_mil"] >= 1:
        ids.append("reforcar-cautela")
    if m["citacoes_por_mil"] and f["citacoes_por_mil"] < 0.7 * m["citacoes_por_mil"]:
        ids.append("menos-citacoes")
    elif f["citacoes_por_mil"] > 1.3 * max(m["citacoes_por_mil"], 1):
        ids.append("mais-citacoes")
    if m["topicos"] >= 3 and f["topicos"] <= m["topicos"] // 2:
        ids.append("sem-topicos")
    if m["palavras_por_paragrafo"] and f["palavras_por_paragrafo"] < 0.75 * m["palavras_por_paragrafo"]:
        ids.append("paragrafos-curtos")
    elif m["palavras_por_paragrafo"] and f["palavras_por_paragrafo"] > 1.3 * m["palavras_por_paragrafo"]:
        ids.append("paragrafos-longos")
    if m["valores"] >= 6 and f["valores"] < 0.6 * m["valores"]:
        ids.append("menos-valores")
    elif m["valores"] and f["valores"] > 1.5 * m["valores"]:
        ids.append("mais-valores")
    if m["pendencias"] and not f["pendencias"]:
        ids.append("limpar-pendencias")
    sim = similaridade(minuta, final)
    if sim < 0.4:
        ids.append("reescrita-profunda")
    return {"metricas": {"minuta": m, "final": f, "similaridade": sim},
            "licoes": [{"id": i, "texto": CATALOGO[i]} for i in ids]}


def registrar(ws, ids, data=None):
    """Grava em calibracao\\ somente lições do catálogo, escolhidas por id. Devolve (gravadas, ja_existentes)."""
    validos = [i for i in dict.fromkeys(ids) if i in CATALOGO]
    if not validos:
        raise ValueError("Nenhuma lição válida para gravar.")
    data = data or datetime.date.today().isoformat()
    arq = os.path.join(ws, "calibracao", "licoes-aprendidas.md")
    with open(arq, encoding="utf-8") as f:
        txt = f.read()
    novas = [i for i in validos if CATALOGO[i] not in txt]
    if novas:
        linhas = "".join(f"- **{data} · calibração aprovada pelo investigador:** {CATALOGO[i]}\n" for i in novas)
        if SECAO in txt:
            txt = txt.rstrip("\n") + "\n" + linhas
        else:
            txt = txt.rstrip("\n") + f"\n\n---\n\n{SECAO}\n\n" + linhas
        _gravar(arq, txt)
        hist = os.path.join(ws, "calibracao", "historico-calibracao.md")
        with open(hist, encoding="utf-8") as f:
            h = f.read().rstrip("\n")
        _gravar(hist, h + f"\n| {data} | — | comparativo minuta × FINAL (contagens, sem dados de caso) | {len(novas)} | "
                          f"{len(validos) - len(novas)} já existente(s) | — |\n")
    return novas, [i for i in validos if i not in novas]


def _gravar(caminho, texto):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(tmp, caminho)


NAO_RELATORIO_PDF = re.compile(r"pedido|dila[cç][aã]o", re.I)


def _ultima_minuta(pasta_rel):
    candidatos = [
        os.path.join(pasta_rel, f)
        for f in (os.listdir(pasta_rel) if os.path.isdir(pasta_rel) else [])
        if re.fullmatch(r"minuta-v\d+\.md", f, re.I)
    ]
    if not candidatos:
        return None
    return max(candidatos, key=lambda p: int(re.search(r"minuta-v(\d+)\.md$", p, re.I).group(1)))


def detectar_pdf_entregue(ws, caso_id, pdf_path=None):
    """Detecta o PDF de relatório entregue (RELATORIO-*.pdf / pasta da O.S.), retornando (caminho, texto) ou None."""
    if pdf_path:
        p = os.path.abspath(os.fspath(pdf_path))
        if os.path.islink(p) or os.path.isjunction(p) or not os.path.isfile(p):
            return None
        with open(p, "rb") as f:
            return p, ler_texto(p, f.read())

    ws_str = os.fspath(ws)
    from conferir_minuta import pasta_caso  # PE01
    rel = os.path.join(pasta_caso(ws_str, caso_id), "03-relatorios")
    try:
        import medir_entrega as ME  # lazy import: medir_entrega importa _corpo deste módulo

        achado = ME.achar_pdf(ws_str, caso_id, rel)
        if achado:
            return achado[0], achado[1]
        pastas_os = ME.pastas_da_os(ws_str, caso_id)
    except Exception:
        pastas_os = []

    candidatos = []
    for pasta in [rel, *pastas_os]:
        if not os.path.isdir(pasta):
            continue
        for nome in os.listdir(pasta):
            if not nome.lower().endswith(".pdf"):
                continue
            if NAO_RELATORIO_PDF.search(nome):
                continue
            if nome.upper().startswith("RELATORIO-"):
                p = os.path.join(pasta, nome)
                if os.path.isfile(p) and not (os.path.islink(p) or os.path.isjunction(p)):
                    candidatos.append(p)
    if not candidatos:
        return None
    escolhido = max(candidatos, key=lambda p: os.stat(p).st_mtime)
    with open(escolhido, "rb") as f:
        texto = ler_texto(escolhido, f.read())
    return (escolhido, texto) if texto.strip() else None


def _formatar_proposta_md(prop):
    linhas = [
        "# Proposta de Calibração (aguardando aprovação do investigador)",
        "",
        f"- Minuta comparada: `{prop['minuta']}`",
        f"- PDF entregue: `{prop['pdf_entregue']}`",
        f"- Gravado em `calibracao/licoes-aprendidas.md`: `não` (requer aceite explícito)",
        "",
        "## Lições genéricas propostas",
        "",
    ]
    if not prop["licoes_propostas"]:
        linhas.append("Nenhuma diferença estrutural relevante identificada para novas lições.")
    else:
        for lic in prop["licoes_propostas"]:
            linhas.append(f"- `{lic['id']}`: {lic['texto']}")
    linhas.append("")
    return "\n".join(linhas)


def propor_caso(ws, caso_id, pdf_path=None, gravar_proposta=False):
    """MQ15 — compara última minuta × PDF entregue e retorna PROPOSTA genérica sem alterar calibracao/."""
    ws_str = os.path.abspath(os.fspath(ws))
    from conferir_minuta import pasta_caso  # PE01
    pasta_rel = os.path.join(pasta_caso(ws_str, caso_id), "03-relatorios")
    minuta_p = _ultima_minuta(pasta_rel)
    if not minuta_p:
        raise FileNotFoundError(f"Nenhuma minuta-vNN.md encontrada em {pasta_rel}")
    entregue = detectar_pdf_entregue(ws_str, caso_id, pdf_path=pdf_path)
    if not entregue:
        raise FileNotFoundError(f"Nenhum PDF entregue detectado para {caso_id}")

    pdf_p, pdf_txt = entregue
    with open(minuta_p, encoding="utf-8", errors="replace") as f:
        minuta_txt = f.read()

    comp = comparar(minuta_txt, pdf_txt)
    prop = {
        "schema": "cpj-proposta-calibracao/1",
        "caso": caso_id,
        "minuta": os.path.basename(minuta_p),
        "pdf_entregue": os.path.basename(pdf_p),
        "aguardando_aprovacao": True,
        "gravado_em_licoes": False,
        "metricas": comp["metricas"],
        "licoes_propostas": comp["licoes"],
    }

    if gravar_proposta:
        os.makedirs(pasta_rel, exist_ok=True)
        _gravar(os.path.join(pasta_rel, "proposta-calibracao.json"), json.dumps(prop, ensure_ascii=False, indent=2))
        _gravar(os.path.join(pasta_rel, "proposta-calibracao.md"), _formatar_proposta_md(prop))

    return prop


def _ws_padrao():
    if os.environ.get("CPJ_WORKSPACE"):
        return os.environ["CPJ_WORKSPACE"]
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isdir(os.path.join(d, "casos")) and os.path.isdir(os.path.join(d, "calibracao")):
            return d
        pai = os.path.dirname(d)
        if pai == d:
            break
        d = pai
    return os.getcwd()


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 2 and not args[0].startswith("--"):
        with open(args[0], encoding="utf-8") as f:
            mi = f.read()
        with open(args[1], "rb") as f:
            fi = ler_texto(args[1], f.read())
        print(json.dumps(comparar(mi, fi), ensure_ascii=False, indent=2))
        return 0

    import argparse

    ap = argparse.ArgumentParser(description="Calibração minuta × FINAL e proposta automática a partir do PDF entregue.")
    ap.add_argument("--propor", metavar="ID", help="Gera proposta de lições para o caso (não grava em calibracao/).")
    ap.add_argument("--ws", help="Caminho do workspace CPJ.")
    ap.add_argument("--pdf", help="Caminho explícito do PDF entregue.")
    ap.add_argument("--gravar-proposta", action="store_true", help="Salva proposta-calibracao.json/.md dentro do caso.")
    ap.add_argument("--aprovar", nargs="+", metavar="ID_LICAO", help="Registra em calibracao/ lições aprovadas pelo investigador.")
    ap.add_argument("--data", help="Data ISO para registro aprovado.")
    ns = ap.parse_args(args)

    ws = os.path.abspath(ns.ws) if ns.ws else _ws_padrao()
    if ns.propor:
        try:
            prop = propor_caso(ws, ns.propor, pdf_path=ns.pdf, gravar_proposta=ns.gravar_proposta)
        except FileNotFoundError as exc:
            print(f"ERRO: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(prop, ensure_ascii=False, indent=2))
        return 0
    if ns.aprovar:
        novas, existentes = registrar(ws, ns.aprovar, data=ns.data)
        print(json.dumps({"gravadas": novas, "ja_existentes": existentes}, ensure_ascii=False, indent=2))
        return 0

    raise SystemExit(__doc__)


if __name__ == "__main__":
    raise SystemExit(main())
