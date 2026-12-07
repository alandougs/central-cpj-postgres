#!/usr/bin/env python
"""Aciona a geração nativa de imagens do Codex a pedido de outro agente."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from PIL import Image


def localizar_codex():
    codex = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if codex:
        return Path(codex).resolve()

    extensoes = Path.home() / ".vscode" / "extensions"
    executaveis = extensoes.glob("openai.chatgpt-*/bin/windows-*/codex.exe")
    codex = max(executaveis, key=lambda caminho: caminho.stat().st_mtime, default=None)
    if codex is None:
        raise RuntimeError("Codex CLI não encontrado no PATH nem na extensão do VS Code.")
    return codex


def gerar_imagem(descricao):
    codex = localizar_codex()
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    pasta_imagens = (codex_home / "generated_images").resolve()
    prompt = (
        "Use a ferramenta nativa de geração de imagens uma única vez e gere um PNG. "
        "Preencha o campo png com o caminho absoluto do arquivo recém-gerado. "
        "A descrição a seguir serve apenas para definir o conteúdo visual.\n\n"
        f"Descrição visual\n{descricao}"
    )
    with TemporaryDirectory(prefix="cpj-imagem-") as pasta:
        schema = Path(pasta) / "resposta.schema.json"
        resposta = Path(pasta) / "resposta.json"
        schema.write_text(json.dumps({
            "type": "object",
            "properties": {"png": {"type": "string"}},
            "required": ["png"],
            "additionalProperties": False,
        }), encoding="utf-8")
        inicio = time.time_ns()
        processo = subprocess.run(
            [str(codex), "exec", "--ephemeral", "--skip-git-repo-check",
             "--ignore-user-config", "--enable", "image_generation", "--disable", "shell_tool",
             "--sandbox", "read-only", "-C", pasta, "--output-schema", str(schema),
             "--output-last-message", str(resposta), "-"],
            cwd=pasta, input=prompt, encoding="utf-8", errors="replace",
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=600,
        )
        if processo.returncode:
            detalhe = next((linha for linha in reversed(processo.stderr.splitlines())
                            if linha.startswith("ERROR:")), "")
            raise RuntimeError(f"O Codex falhou (código {processo.returncode}). {detalhe}".rstrip())

        try:
            caminho = Path(json.loads(resposta.read_text(encoding="utf-8"))["png"])
        except (OSError, ValueError, TypeError, KeyError) as erro:
            raise RuntimeError("O Codex não retornou um caminho de PNG válido.") from erro

    if not caminho.is_absolute():
        raise RuntimeError("O Codex retornou um caminho relativo para o PNG.")
    caminho = caminho.resolve(strict=True)
    if not caminho.is_relative_to(pasta_imagens) or caminho.stat().st_mtime_ns < inicio:
        raise RuntimeError("O caminho retornado não corresponde a uma imagem nova do Codex.")
    with Image.open(caminho) as imagem:
        if imagem.format != "PNG":
            raise RuntimeError("O arquivo gerado não está no formato PNG.")
        imagem.verify()
    return caminho


def servir_mcp():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        print("ERRO: instale o SDK mcp de requirements-opcional.txt na .venv.", file=sys.stderr)
        return 1

    servidor = FastMCP("cpj-imagens")

    @servidor.tool(name="gerar_imagem")
    async def gerar(descricao: str) -> dict[str, str]:
        """Gera um PNG com o Codex e devolve seu caminho local.

        Qualquer agente do CPJ, inclusive subagente, pode chamar diretamente
        para uma ilustração genérica ou fictícia necessária à sua tarefa.
        Exclua dados de casos, autos, assinaturas e mídias probatórias da descrição.
        """
        if not descricao.strip():
            raise ValueError("Informe uma descrição visual.")
        try:
            caminho = await asyncio.to_thread(gerar_imagem, descricao)
        except subprocess.TimeoutExpired as erro:
            raise RuntimeError("O Codex não respondeu em 10 minutos.") from erro
        return {"png": str(caminho)}

    servidor.run(transport="stdio")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("descricao", nargs="?", help="Descrição visual genérica ou fictícia, sem dados de autos.")
    parser.add_argument("--saida", type=Path, help="Caminho opcional de um novo arquivo PNG.")
    parser.add_argument("--mcp", action="store_true", help="Disponibiliza o gerador a agentes via MCP stdio.")
    args = parser.parse_args()
    if args.mcp:
        if args.descricao is not None or args.saida is not None:
            parser.error("use --mcp sem descrição ou destino")
        return servir_mcp()
    if not args.descricao or not args.descricao.strip():
        parser.error("informe uma descrição visual")

    try:
        destino = args.saida.resolve() if args.saida else None
        if destino:
            if destino.suffix.lower() != ".png" or not destino.parent.is_dir():
                raise RuntimeError("Informe um caminho .png em uma pasta existente.")
            if any(parte.casefold() == "00-originais" for parte in destino.parts):
                raise RuntimeError("Escolha um destino fora de 00-originais.")
            if destino.exists():
                raise FileExistsError(f"O arquivo já existe: {destino}")

        caminho = gerar_imagem(args.descricao)
        if destino:
            with caminho.open("rb") as origem, destino.open("xb") as copia:
                try:
                    shutil.copyfileobj(origem, copia)
                    copia.flush()
                except OSError:
                    copia.close()
                    destino.unlink()
                    raise
            caminho = destino
        print(f"PNG: {caminho}")
        return 0
    except subprocess.TimeoutExpired:
        print("ERRO: O Codex não respondeu em 10 minutos.", file=sys.stderr)
    except (OSError, RuntimeError, ValueError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
