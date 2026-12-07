#!/usr/bin/env python3
"""Propõe mapa MQ02 a partir dos carimbos nas transcrições por página.

Uso: mapa_folhas.py --extracao <01-extracao> [--saida mapa-proposto.md]
Sem --saida, imprime o Markdown. Com --saida, grava proposta Markdown e JSON
cpj-mapa-folhas/1. Não altera transcrições nem registra aprovação/entrega.
Páginas sem texto legível dependem da extração/transcrição visual anterior.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

from conferir_minuta import carregar_documentos


def _carimbos(texto):
    """Aceita rótulo isolado ou sufixo do carimbo judicial, não citações no corpo."""
    candidatos = []
    for linha in texto.splitlines():
        linha = linha.strip()
        m = re.fullmatch(r'(fls?\.?|folha)\s*:?\s+(.+)', linha, re.I)
        if m:
            candidatos.append((1 if m.group(1).lower() == 'folha' else 2, m.group(2)))
        elif re.search(r'documento.*original', linha, re.I):
            m = re.search(r'\bfls?\.?\s*:?\s+(\S.*)$', linha, re.I)
            if m:
                candidatos.append((2, m.group(1)))
    if not candidatos:
        return []
    prioridade = max(p for p, _ in candidatos)
    return [valor for p, valor in candidatos if p == prioridade]


def propor_mapa(docs):
    """Recebe documentos de carregar_documentos; devolve proposta com avisos/localizadores.

    Uma folha repetida na mesma face ou em documentos distintos fica inteiramente
    fora do mapa. Frente/verso explícitos do mesmo documento são preservados.
    """
    folhas, avisos = [], []

    def aviso(codigo, documento, pagina, **campos):
        avisos.append(dict(codigo=codigo, documento=documento, pagina=pagina, **campos))

    for doc in docs:
        anterior = None
        for pagina, texto in sorted(doc['paginas'].items()):
            nome = doc['doc']
            if pagina in doc.get('pendentes', ()):
                aviso('PAGINA_PENDENTE', nome, pagina)
                continue
            if pagina in doc.get('conferir', ()):
                aviso('PAGINA_CONFERIR', nome, pagina)
                continue
            carimbos = _carimbos(texto)
            if not carimbos:
                aviso('SEM_FOLHA', nome, pagina)
                continue
            lidos = []
            for token in carimbos:
                m = re.fullmatch(r'(\d{1,5})\s*(v|verso)?\.?', token, re.I)
                if not m or int(m.group(1)) < 1:
                    break
                lidos.append((int(m.group(1)), bool(m.group(2))))
            if len(lidos) != len(carimbos):
                aviso('FOLHA_INCERTA', nome, pagina)
                continue
            if len(set(lidos)) != 1:
                aviso('FOLHA_AMBIGUA', nome, pagina)
                continue
            folha, verso = lidos[0]
            if verso:
                aviso('VERSO', nome, pagina, folha=folha)
            if anterior is not None and folha > anterior + 1:
                aviso('SALTO_FOLHAS', nome, pagina, folha_anterior=anterior, folha=folha)
            elif anterior is not None and folha < anterior:
                aviso('ORDEM_FOLHAS', nome, pagina, folha_anterior=anterior, folha=folha)
            anterior = folha
            folhas.append(dict(folha=folha, verso=verso, pagina=pagina, documento=nome))

    por_folha = defaultdict(list)
    for linha in folhas:
        por_folha[linha['folha']].append(linha)
    ambiguas = set()
    for folha, linhas in por_folha.items():
        faces = [(r['documento'], r['verso']) for r in linhas]
        if len(set(faces)) != len(faces) or len({r['documento'] for r in linhas}) > 1:
            ambiguas.add(folha)
            for r in linhas:
                aviso('FOLHA_REPETIDA', r['documento'], r['pagina'], folha=folha)
    return dict(schema='cpj-mapa-folhas/1', proposta=True,
                folhas=[r for r in folhas if r['folha'] not in ambiguas], avisos=avisos)


def gerar_md(resultado):
    linhas = ['# Proposta de rastreabilidade', '',
              'Conferir antes de adotar. Folhas incertas ou ambíguas não integram o mapa.', '',
              '## Mapa de folhas', '', '| Fls. | Pág. do PDF | Documento |', '| --- | --- | --- |']
    for r in resultado['folhas']:
        doc = r['documento'].replace('|', '&#124;').replace('\n', ' ')
        fl = str(r['folha']) + ('v' if r['verso'] else '')
        linhas.append(f"| {fl} | {r['pagina']} | {doc} |")
    linhas += ['', '## Avisos', '']
    for a in resultado['avisos']:
        doc = a['documento'].replace('\n', ' ')
        linhas.append(f"- {a['codigo']}: {doc}, página {a['pagina']}" +
                      (f", folha {a['folha']}" if 'folha' in a else '') + '.')
    if not resultado['avisos']:
        linhas.append('Nenhum aviso identificado pelo leitor de numeração.')
    return '\n'.join(linhas) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--extracao', required=True, help='pasta com transcrições por página')
    ap.add_argument('--saida', help='proposta Markdown; JSON gravado ao lado')
    args = ap.parse_args()
    try:
        docs = carregar_documentos(args.extracao)
        if not docs:
            ap.error('nenhuma transcrição por página localizada')
        resultado = propor_mapa(docs)
        md = gerar_md(resultado)
        if args.saida:
            destino = Path(args.saida)
            if destino.suffix.lower() != '.md':
                ap.error('--saida deve ter extensão .md')
            json_destino = destino.with_suffix('.json')
            if destino.exists() or json_destino.exists() or destino.is_symlink() or json_destino.is_symlink():
                ap.error('a proposta já existe; escolha outro nome para preservar o arquivo')
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(md, encoding='utf-8')
            json_destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        else:
            sys.stdout.write(md)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    raise SystemExit(main())
