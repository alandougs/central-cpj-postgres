#!/usr/bin/env python3
"""Dupla leitura independente da transcrição visual (MQ11).

Quem lê: o MESMO modelo/executor que faz a análise do caso (determinação do operador, 17/11/2026). Nenhum provedor novo é
ativado nem substituído: se o executor da análise não enxerga imagem, a transcrição não é feita e as páginas são listadas
ao operador em CAIXA ALTA (`escolher_executor`, `aviso_operador`).

Como lê: duas chamadas separadas, sem contexto compartilhado, a 1ª sobre o PNG da página e a 2ª sobre uma versão legível dele
(de pé, recortada, com contraste e ampliada). Os números críticos (valor, CPF/CNPJ, conta, Pix, IDs, data/hora) das duas leituras
são comparados por SCRIPT, dígito a dígito (mesmo critério da MQ10):
  confirmada        todos os números iguais nas duas leituras, nenhum sem par, nenhuma incerteza declarada, textos parecidos;
  divergente        o mesmo número lido de forma diferente: os dígitos que diferem viram `?` com `[dígito incerto]` ao lado e
                    nenhum dos dois palpites é apresentado como fato;
  sem_confirmacao   número visto por uma só leitura, `[dígito incerto]`/`[ilegível]` declarado por uma delas, textos
                    muito diferentes ou executores diferentes entre as chamadas.
`divergente` e `sem_confirmacao` mantêm a página em `conferir` (o `extrair.py` lê o rótulo `dupla leitura: ...` do cabeçalho do
arquivo). Falha em qualquer chamada propaga e nada é publicado; arquivo já gravado nunca é sobrescrito nem reenviado.

CLI (para o agente da própria sessão, que também é "o executor da análise"):
  dupla_leitura.py preparar <01-extracao\\doc> --paginas 105-116       gera paginas_visao\\_2a-leitura\\pNNNN.png (versão legível)
  dupla_leitura.py comparar <01-extracao\\doc> --pagina N --leitura-a a.md --leitura-b b.md [--origem "..."]
                                                                      compara por script e grava transcricoes_visuais\\pNNNN.md
  dupla_leitura.py listar <01-extracao\\doc> [--motivo "..."]           páginas fracas em CAIXA ALTA, para o operador
Depois de gravar as transcrições, rode extrair.py com os mesmos parâmetros do documento (incorpora e mantém `conferir`).
"""
import argparse
import datetime
import hashlib
import io
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
SCHEMA = "cpj-dupla-leitura/1"
NAO_CONFIRMADAS = ("divergente", "sem_confirmacao")
CABECALHO_CONFERIR = "[CONFERIR — TRANSCRIÇÃO VISUAL POR IA; DÍGITOS INCERTOS DEVEM SER ?]"


def rotulo(decisao):
    """Texto gravado no cabeçalho do arquivo; o extrator procura exatamente este padrão."""
    return f"dupla leitura: {decisao}"


def faixas(paginas):
    """[1,2,3,5,7,8] -> '1-3, 5, 7-8'."""
    saida, ps = [], sorted(set(paginas))
    i = 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[j] + 1:
            j += 1
        saida.append(str(ps[i]) if i == j else f"{ps[i]}-{ps[j]}")
        i = j + 1
    return ", ".join(saida)


def aviso_operador(paginas, motivo):
    """Aviso em CAIXA ALTA quando a transcrição visual não pôde ser feita. Vazio se não há páginas."""
    if not paginas:
        return ""
    return (f"ATENÇÃO — TRANSCRIÇÃO VISUAL NÃO REALIZADA: {motivo.upper()}. CONFIRA NO ORIGINAL, PÁGINA A PÁGINA, AS PÁGINAS "
            f"{faixas(paginas).upper()}. NENHUM DADO FOI COMPLETADO OU PRESUMIDO; ATÉ A CONFERÊNCIA, ESSAS PÁGINAS NÃO "
            "SUSTENTAM VALOR, CONTA, PIX OU CPF NO RELATÓRIO.")


def escolher_executor(analise, provedores):
    """O executor da transcrição é o da análise, se enxerga imagem. Nunca escolhe outro provedor no lugar.
    analise = {"provedor": ..., "modelo": ...(opcional)} ou None; provedores = {nome: {"modelo", "capacidades"}}.
    Retorna (provedor, modelo) ou None."""
    if not analise or not provedores:
        return None
    nome = analise.get("provedor")
    cfg = provedores.get(nome)
    if not cfg or "vision" not in (cfg.get("capacidades") or ()):
        return None
    return nome, (analise.get("modelo") or cfg.get("modelo"))


def paginas_fracas(pasta):
    """Páginas que seguem a conferir ou pendentes depois da extração/segunda leitura (contrato do relatorio_extracao.json)."""
    import estado_extracao as estado
    rel = estado.ler(pasta, "relatorio_extracao.json")
    return sorted({int(p) for p in (rel.get("pendentes_transcricao_visual") or []) + (rel.get("conferir_visualmente") or [])})


# ----------------------------------------------------------------------------------------------- comparação
def comparar_leituras(texto_a, texto_b):
    """Compara duas transcrições da mesma página. Retorna {decisao, texto (da leitura A, com ? nos divergentes), numeros, similaridade}."""
    import ocr_reforcado as R
    c = R.comparar_numeros(R.numeros_criticos(texto_a), R.numeros_criticos(texto_b))
    sim = R.similaridade(texto_a, texto_b)
    incerto = bool(re.search(r"\[dígito incerto\]|\[ilegível\]|\d\?|\?\d", texto_a + "\n" + texto_b))
    if c["divergentes"]:
        decisao = "divergente"
    elif c["so_a"] or c["so_b"] or sim < R.SIMILARIDADE_MIN or incerto:
        decisao = "sem_confirmacao"
    else:
        decisao = "confirmada"
    texto, marcas = (R.aplicar_marcas(texto_a, c["divergentes"]) if c["divergentes"] else (texto_a, 0))
    return {"decisao": decisao, "texto": texto, "similaridade": round(sim, 2), "marcas": marcas, "incerteza_declarada": incerto,
            "numeros": {"confirmados": len(c["confirmados"]), "divergentes": len(c["divergentes"]), "so_a": len(c["so_a"]), "so_b": len(c["so_b"])}}


# ----------------------------------------------------------------------------------------------- imagem legível
def _graus_osd(cinza):
    """Rotação (graus, sentido horário) indicada pelo OSD do Tesseract; 0 se indisponível ou incerta."""
    try:
        import pytesseract
        from PIL import Image
        import ocr_reforcado as R
        if R.criar_leitor_tesseract("por") is None:        # só para configurar executável e idiomas
            return 0
        d = pytesseract.image_to_osd(Image.fromarray(cinza), config="--psm 0 -c min_characters_to_try=10",
                                     output_type=pytesseract.Output.DICT, timeout=60)
        return int(d.get("rotate", 0)) % 360 if float(d.get("orientation_conf", 0)) >= 2 else 0
    except Exception:
        return 0


def versao_legivel(png, orientar=True, lado_max=2200):
    """Segunda versão da página para a 2ª leitura: de pé (OSD), recortada, endireitada, com contraste e ampliada (até 2,5x)."""
    import cv2
    import numpy as np
    from PIL import Image
    import ocr_reforcado as R
    cinza = np.asarray(Image.open(io.BytesIO(png)).convert("L"))
    graus = _graus_osd(cinza) if orientar else 0
    cinza = R.recortar_conteudo(R._girar(cinza, graus) if graus in (0, 90, 180, 270) else cinza, margem=30)
    cinza, _ = R.endireitar(cinza)
    cinza = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(cinza)
    h, w = cinza.shape
    fator = max(1.0, min(2.5, lado_max / max(h, w)))
    if fator > 1.0:
        cinza = cv2.resize(cinza, None, fx=fator, fy=fator, interpolation=cv2.INTER_CUBIC)
    ok, buf = cv2.imencode(".png", cinza)
    if not ok:
        raise ValueError("Não foi possível gerar a versão legível da página.")
    return buf.tobytes()


def _texto(r):
    t = r.get("texto") if isinstance(r, dict) else None
    if not isinstance(t, str) or not t.strip():
        raise RuntimeError("Provedor não retornou transcrição.")
    return t.strip()


def ler_dupla(dados, executor, versao=None):
    """Duas chamadas independentes ao MESMO executor (a 2ª sobre a versão legível). Retorna o formato de `executor`
    ({texto, provedor, modelo}) mais `dupla`. A 1ª chamada só é aproveitada se a 2ª também concluir; erro propaga."""
    ra = executor(dados)
    ta = _texto(ra)
    try:
        dados2 = (versao or versao_legivel)(dados)
    except Exception:
        dados2 = dados                                      # sem 2ª versão: segue com a mesma imagem e registra
    rb = executor(dados2)
    tb = _texto(rb)
    c = comparar_leituras(ta, tb)
    diferentes = (ra.get("provedor"), ra.get("modelo")) != (rb.get("provedor"), rb.get("modelo"))
    decisao = c["decisao"] if not diferentes or c["decisao"] == "divergente" else "sem_confirmacao"
    return {"texto": c["texto"], "provedor": ra.get("provedor"), "modelo": ra.get("modelo"),
            "dupla": {"schema": SCHEMA, "decisao": decisao, "numeros": c["numeros"], "similaridade": c["similaridade"], "marcas": c["marcas"],
                      "png2_sha256": hashlib.sha256(dados2).hexdigest(), "mesma_imagem": dados2 == dados, "executores_diferentes": diferentes}}


# ----------------------------------------------------------------------------------------------- CLI
def _paginas(txt, limite):
    import ocr_reforcado as R
    ps = R.parse_paginas(txt)
    if ps is None or any(p < 1 or p > limite for p in ps):
        print(f"Página fora do documento (1 a {limite}).", file=sys.stderr)
        sys.exit(2)
    return sorted(ps)


def _limite(pasta):
    import estado_extracao as estado
    return int(estado.ler(pasta, "relatorio_extracao.json").get("paginas", 0))


def cmd_listar(a):
    ps = paginas_fracas(a.pasta)
    print(aviso_operador(ps, a.motivo) or "NENHUMA PÁGINA FRACA: NADA A TRANSCREVER.")


def cmd_preparar(a):
    pasta = Path(a.pasta)
    destino = pasta / "paginas_visao" / "_2a-leitura"
    destino.mkdir(parents=True, exist_ok=True)
    for n in _paginas(a.paginas, _limite(pasta)):
        origem = pasta / "paginas_visao" / f"p{n:04d}.png"
        if not origem.is_file():
            print(f"página {n}: PNG ausente em paginas_visao (rode extrair.py antes)", file=sys.stderr)
            continue
        (destino / f"p{n:04d}.png").write_bytes(versao_legivel(origem.read_bytes()))
        print(f"página {n}: {destino / f'p{n:04d}.png'}")


def cmd_comparar(a):
    pasta = Path(a.pasta)
    n = _paginas(str(a.pagina), _limite(pasta))[0]
    ta, tb = Path(a.leitura_a).read_text(encoding="utf-8-sig").strip(), Path(a.leitura_b).read_text(encoding="utf-8-sig").strip()
    if not ta or not tb:
        raise SystemExit("Leitura vazia.")
    c = comparar_leituras(ta, tb)
    png = pasta / "paginas_visao" / f"p{n:04d}.png"
    sha = hashlib.sha256(png.read_bytes()).hexdigest() if png.is_file() else "n/d"
    cab = (f"<!-- origem: leitura dupla pela sessão ({a.origem}); página {n}; PNG sha256 {sha}; "
           f"{datetime.datetime.now().isoformat(timespec='seconds')}; {rotulo(c['decisao'])} -->\n{CABECALHO_CONFERIR}\n\n")
    destino = pasta / "transcricoes_visuais" / f"p{n:04d}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".dupla-", dir=destino.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(cab + c["texto"].strip() + "\n")
        try:
            os.link(tmp, destino)                            # publicação exclusiva: nunca sobrescreve
        except FileExistsError:
            print(f"página {n}: já existe transcrição; nada foi alterado.", file=sys.stderr)
            sys.exit(3)
    finally:
        os.unlink(tmp)
    print(f"página {n}: {c['decisao']} — números {c['numeros']}, similaridade {c['similaridade']} -> {destino}")
    if c["decisao"] in NAO_CONFIRMADAS:
        print(f"página {n} SEGUE A CONFERIR (rode extrair.py com os mesmos parâmetros do documento).")


def main():
    ap = argparse.ArgumentParser(description="Dupla leitura da transcrição visual (MQ11).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("listar"); p.add_argument("pasta"); p.add_argument("--motivo", default="sem executor de visão disponível para a análise")
    p = sub.add_parser("preparar"); p.add_argument("pasta"); p.add_argument("--paginas", required=True)
    p = sub.add_parser("comparar"); p.add_argument("pasta"); p.add_argument("--pagina", type=int, required=True)
    p.add_argument("--leitura-a", required=True); p.add_argument("--leitura-b", required=True); p.add_argument("--origem", default="agente da análise")
    a = ap.parse_args()
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    {"listar": cmd_listar, "preparar": cmd_preparar, "comparar": cmd_comparar}[a.cmd](a)


if __name__ == "__main__":
    main()
