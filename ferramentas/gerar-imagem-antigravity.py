#!/usr/bin/env python
"""Ponte local para o Claude Code solicitar geração de imagens ao agente Antigravity (Gemini)."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import uuid

from PIL import Image


FILA_PADRAO = Path.home() / ".gemini" / "antigravity" / "cpj-imagem-fila"
HEARTBEAT_OCIOSO_S = 15.0
HEARTBEAT_OCUPADO_S = 300.0
RE_ID = re.compile(r"^[A-Za-z0-9_-]{4,80}$")


def pasta_fila(arg_fila: Path | None = None) -> Path:
    if arg_fila is not None:
        return arg_fila.resolve()
    env = os.environ.get("CPJ_FILA_IMAGEM_ANTIGRAVITY", "").strip()
    return Path(env).resolve() if env else FILA_PADRAO.resolve()


def garantir_pastas(fila: Path) -> tuple[Path, Path, Path]:
    pedidos = fila / "pedidos"
    em_andamento = fila / "em_andamento"
    respostas = fila / "respostas"
    for p in (pedidos, em_andamento, respostas):
        p.mkdir(parents=True, exist_ok=True)
    return pedidos, em_andamento, respostas


def gravar_json_atomico(destino: Path, dados: dict) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    conteudo = json.dumps(dados, ensure_ascii=False, indent=2)
    try:
        tmp.write_text(conteudo, encoding="utf-8")
        for tentativa in range(5):
            try:
                os.replace(tmp, destino)
                return
            except PermissionError:
                if tentativa == 4:
                    raise
                time.sleep(0.05)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def ler_json(caminho: Path) -> dict | None:
    for tentativa in range(4):
        try:
            return json.loads(caminho.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (PermissionError, OSError, ValueError):
            if tentativa == 3:
                return None
            time.sleep(0.05)
    return None


def registrar_sinal(fila: Path, agente: str, estado: str) -> None:
    gravar_json_atomico(
        fila / "plantao.json",
        {
            "agente": agente,
            "pid": os.getpid(),
            "estado": estado,
            "atualizado_em": time.time(),
            "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
        },
    )


def remover_sinal_se_meu(fila: Path) -> None:
    sinal = fila / "plantao.json"
    dados = ler_json(sinal)
    if dados and dados.get("pid") == os.getpid():
        try:
            sinal.unlink()
        except OSError:
            pass


def plantao_ativo(fila: Path) -> tuple[bool, dict | None]:
    dados = ler_json(fila / "plantao.json")
    if not dados:
        return False, None
    atualizado = dados.get("atualizado_em")
    if not isinstance(atualizado, (int, float)):
        return False, dados
    idade = time.time() - float(atualizado)
    limite = HEARTBEAT_OCUPADO_S if dados.get("estado") == "ocupado" else HEARTBEAT_OCIOSO_S
    return (0 <= idade <= limite or idade < 0), dados


def validar_saida(saida: Path) -> Path:
    destino = saida.resolve()
    if destino.suffix.lower() != ".png" or not destino.parent.is_dir():
        raise RuntimeError("Informe um caminho .png em uma pasta existente.")
    if any(parte.casefold() == "00-originais" for parte in destino.parts):
        raise RuntimeError("Escolha um destino fora de 00-originais.")
    if destino.exists():
        raise FileExistsError(f"O arquivo já existe: {destino}")
    return destino


def validar_png(caminho: Path) -> Path:
    resolvido = caminho.resolve(strict=True)
    if not resolvido.is_file():
        raise RuntimeError(f"Arquivo PNG não encontrado: {resolvido}")
    with Image.open(resolvido) as img:
        if img.format != "PNG":
            raise RuntimeError("O arquivo informado não está no formato PNG.")
        img.verify()
    return resolvido


def cmd_pedir(fila: Path, args: argparse.Namespace) -> int:
    descricao = (args.descricao or "").strip()
    if not descricao:
        print("ERRO: Informe uma descrição visual.", file=sys.stderr)
        return 1

    try:
        destino = validar_saida(args.saida) if args.saida else None
    except (OSError, RuntimeError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1

    ativo, _ = plantao_ativo(fila)
    if not ativo:
        print(
            "ERRO: Nenhum agente Antigravity de plantão para geração de imagens no momento. "
            "Inicie 'aguardar' na sessão Antigravity ou use o subagente @agent-gerador-imagens (Codex).",
            file=sys.stderr,
        )
        return 1

    pedidos, _, respostas = garantir_pastas(fila)
    pedido_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    arq_pedido = pedidos / f"{pedido_id}.json"
    arq_resposta = respostas / f"{pedido_id}.json"

    gravar_json_atomico(
        arq_pedido,
        {
            "id": pedido_id,
            "descricao": descricao,
            "criado_em": time.time(),
        },
    )

    prazo = time.time() + max(1.0, float(args.timeout))
    resposta = None
    while time.time() < prazo:
        if arq_resposta.exists():
            resposta = ler_json(arq_resposta)
            if resposta is not None:
                break
        time.sleep(0.25)

    if resposta is None:
        if arq_pedido.exists():
            try:
                arq_pedido.unlink()
            except OSError:
                pass
        print("ERRO: Tempo esgotado aguardando resposta do agente Antigravity.", file=sys.stderr)
        return 1

    if not resposta.get("ok"):
        motivo = resposta.get("erro") or "Falha ao gerar imagem no Antigravity."
        print(f"ERRO: {motivo}", file=sys.stderr)
        return 1

    try:
        caminho = validar_png(Path(str(resposta["png"])))
        if destino is not None:
            with caminho.open("rb") as origem, destino.open("xb") as copia:
                try:
                    shutil.copyfileobj(origem, copia)
                    copia.flush()
                except OSError:
                    copia.close()
                    destino.unlink(missing_ok=True)
                    raise
            caminho = destino
    except (OSError, RuntimeError, KeyError, ValueError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1

    print(f"PNG: {caminho}")
    return 0


def cmd_aguardar(fila: Path, args: argparse.Namespace) -> int:
    pedidos, em_andamento, _ = garantir_pastas(fila)
    agente = args.agente
    minutos = float(args.minutos)
    prazo = (time.time() + minutos * 60.0) if minutos > 0 else None
    ultimo_sinal = 0.0

    try:
        while prazo is None or time.time() < prazo:
            agora = time.time()
            if agora - ultimo_sinal >= 2.0:
                registrar_sinal(fila, agente, "ocioso")
                ultimo_sinal = agora

            candidatos = sorted(
                (p for p in pedidos.glob("*.json") if not p.name.startswith(".")),
                key=lambda p: p.stat().st_mtime_ns,
            )
            for arq in candidatos:
                alvo = em_andamento / arq.name
                try:
                    os.replace(arq, alvo)
                except OSError:
                    continue
                dados = ler_json(alvo)
                if not dados or not dados.get("id") or not str(dados.get("descricao", "")).strip():
                    try:
                        alvo.unlink()
                    except OSError:
                        pass
                    continue
                registrar_sinal(fila, agente, "ocupado")
                print(f"PEDIDO_ID: {dados['id']}")
                print(f"DESCRICAO_JSON: {json.dumps(dados['descricao'], ensure_ascii=False)}")
                return 0
            time.sleep(0.4)
    except KeyboardInterrupt:
        remover_sinal_se_meu(fila)
        print("ENCERRADO")
        return 130

    remover_sinal_se_meu(fila)
    print("SEM_PEDIDO")
    return 1


def cmd_responder(fila: Path, args: argparse.Namespace) -> int:
    pedido_id = (args.pedido_id or "").strip()
    if not RE_ID.fullmatch(pedido_id):
        print("ERRO: ID de pedido inválido.", file=sys.stderr)
        return 1

    _, em_andamento, respostas = garantir_pastas(fila)
    if args.png:
        try:
            caminho = validar_png(Path(args.png))
        except (OSError, RuntimeError) as erro:
            print(f"ERRO: {erro}", file=sys.stderr)
            return 1
        payload = {"ok": True, "png": str(caminho), "respondido_em": time.time()}
    else:
        payload = {"ok": False, "erro": (args.erro or "Erro não especificado.").strip(), "respondido_em": time.time()}

    gravar_json_atomico(respostas / f"{pedido_id}.json", payload)
    (em_andamento / f"{pedido_id}.json").unlink(missing_ok=True)
    print(f"RESPONDIDO: {pedido_id}")
    return 0


def cmd_status(fila: Path) -> int:
    ativo, dados = plantao_ativo(fila)
    pedidos_n = len(list((fila / "pedidos").glob("*.json"))) if (fila / "pedidos").is_dir() else 0
    andamento_n = len(list((fila / "em_andamento").glob("*.json"))) if (fila / "em_andamento").is_dir() else 0
    if ativo and dados:
        idade = max(0.0, time.time() - float(dados["atualizado_em"]))
        print(
            f"ONLINE agente={dados.get('agente')} estado={dados.get('estado')} "
            f"sinal={idade:.1f}s fila={pedidos_n} em_andamento={andamento_n}"
        )
        return 0
    print(f"OFFLINE fila={pedidos_n} em_andamento={andamento_n}")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fila", type=Path, help="Diretório da fila local (padrão: ~/.gemini/antigravity/cpj-imagem-fila).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pedir = sub.add_parser("pedir", help="Envia descrição visual ao agente Antigravity e aguarda o PNG.")
    p_pedir.add_argument("--saida", type=Path, help="Caminho opcional de um novo arquivo PNG.")
    p_pedir.add_argument("--timeout", type=float, default=600.0, help="Tempo máximo de espera em segundos (padrão: 600).")
    p_pedir.add_argument("descricao", help="Descrição visual genérica ou fictícia, sem dados de autos.")

    p_aguardar = sub.add_parser("aguardar", help="Aguarda o próximo pedido de imagem enviado pelo Claude.")
    p_aguardar.add_argument("--agente", default="Antigravity-Imagem", help="Nome exibido no sinal de plantão.")
    p_aguardar.add_argument("--minutos", type=float, default=0.0, help="Limite de espera em minutos (0 = aguarda até chegar pedido).")

    p_resp = sub.add_parser("responder", help="Devolve o caminho do PNG gerado ou erro ao pedido.")
    p_resp.add_argument("pedido_id", help="Identificador do pedido recebido em 'aguardar'.")
    grupo = p_resp.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--png", help="Caminho do arquivo PNG gerado.")
    grupo.add_argument("--erro", help="Mensagem de erro caso a geração falhe.")

    sub.add_parser("status", help="Informa se há agente Antigravity de plantão.")

    args = parser.parse_args()
    fila = pasta_fila(args.fila)

    if args.cmd == "pedir":
        return cmd_pedir(fila, args)
    if args.cmd == "aguardar":
        return cmd_aguardar(fila, args)
    if args.cmd == "responder":
        return cmd_responder(fila, args)
    return cmd_status(fila)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
