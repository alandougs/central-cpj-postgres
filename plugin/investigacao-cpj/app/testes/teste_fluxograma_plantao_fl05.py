#!/usr/bin/env python3
"""FL05 — o redator pede o PNG do fluxograma a uma sessão Codex/Antigravity de plantão.
Somente agentes SIMULADOS, dados fictícios e workspace temporário; nenhuma IA real é chamada.

Uso: .venv\\Scripts\\python.exe -B -X utf8 plugin/investigacao-cpj/app/testes/teste_fluxograma_plantao_fl05.py
"""
import datetime, json, os, shutil, subprocess, sys, tempfile, threading, time

AQUI = os.path.dirname(os.path.abspath(__file__))
APP = os.path.normpath(os.path.join(AQUI, ".."))
RAIZ = os.path.normpath(os.path.join(APP, "..", "..", ".."))
WS = tempfile.mkdtemp(prefix="cpj-fl05-")
os.environ["CPJ_WORKSPACE"] = WS
os.environ["CPJ_PLANTAO_SIMULADO"] = "1"
sys.path.insert(0, APP)
import plantao as PL  # noqa: E402

CLI = os.path.join(RAIZ, "ferramentas", "agente-plantao.py")
GERADOR = os.path.join(RAIZ, "plugin", "investigacao-cpj", "skills", "relatorio-ip-fraude", "scripts", "gerar_diagrama_financeiro.py")
falhas = []


def ok(cond, msg):
    print(("  OK    " if cond else "  FALHA ") + msg)
    if not cond: falhas.append(msg)


def cli(*args, timeout=120):
    r = subprocess.run([sys.executable, "-B", "-X", "utf8", CLI, *args], capture_output=True, text=True, encoding="utf-8",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def caso(id_):
    for sub in ("02-analise", "03-relatorios"):
        os.makedirs(os.path.join(WS, "casos", id_, sub), exist_ok=True)
    csv = os.path.join(WS, "casos", id_, "02-analise", "fluxo-financeiro.csv")
    with open(csv, "w", encoding="utf-8") as f:
        f.write("data;hora;valor;origem_titular;destino_titular;camada;categoria_vinculo;fonte_pag;fls\n"
                "01/01/2026;10:00;1.500,00;VITIMA FICTICIA;RECEBEDOR UM;1;documentado;5;5\n"
                "01/01/2026;10:20;1.500,00;RECEBEDOR UM;RECEBEDOR DOIS;2;hipotese_compativel;6;6\n")
    return csv, os.path.join(WS, "casos", id_, "03-relatorios", "fluxograma-v01.png")


def agente_chat(parar, nome, tipo, acao="gerar"):
    """Sessão de chat simulada: fica ociosa, reserva só o pedido direcionado a ela e roda o gerador local real."""
    pl = PL.Plantao(WS)
    pl.registrar(nome, tipo, "chat", aprovado=True)
    while not parar.is_set():
        pl.sinal(nome, "ocioso", "simulado")
        job = pl.reivindicar(nome)
        if job:
            d = json.loads(job["observacoes"])
            if acao == "gerar":
                subprocess.run([sys.executable, "-B", GERADOR, d["csv"], d["png"], "--caso", job["caso"]],
                               capture_output=True, timeout=120)
                cli("concluir", job["id"], "--agente", nome, "--resumo", "PNG gerado (simulado)")
            else:
                cli("falhar", job["id"], "--agente", nome, "--erro", "script falhou (simulado)")
        time.sleep(0.5)


def rodar_agentes(*specs):
    parar = threading.Event()
    ths = [threading.Thread(target=agente_chat, args=(parar, *s), daemon=True) for s in specs]
    for t in ths: t.start()
    time.sleep(1.5)
    return parar, ths


def parar_agentes(parar, ths, nomes):
    parar.set()
    for t in ths: t.join(10)
    pl = PL.Plantao(WS)
    for n in nomes: pl.sinal(n, "fora do ar", "fim do teste")


os.makedirs(os.path.join(WS, "config"), exist_ok=True)
json.dump({"expediente": {"ativo": False}}, open(os.path.join(WS, "config", "plantao.json"), "w", encoding="utf-8"))
pl = PL.Plantao(WS)

try:
    print("FL05.1 Validação do pedido de fluxograma")
    csv1, png1 = caso("OS-1-2026")
    obs = lambda c, p: json.dumps({"csv": c, "png": p})
    for desc, args in [("sem agente direcionado", dict(observacoes=obs(csv1, png1))),
                       ("observações sem JSON", dict(observacoes="csv e png", preferido="X")),
                       ("CSV fora de 02-analise", dict(observacoes=obs(os.path.join(WS, "fora.csv"), png1), preferido="X")),
                       ("PNG fora de 03-relatorios", dict(observacoes=obs(csv1, os.path.join(WS, "casos", "OS-1-2026", "f.png")), preferido="X")),
                       ("PNG de outro caso", dict(observacoes=obs(csv1, png1.replace("OS-1-2026", "OS-9-2026")), preferido="X"))]:
        try: pl.enfileirar("OS-1-2026", "fluxograma", "teste", **args); ok(False, f"recusado: {desc}")
        except ValueError: ok(True, f"recusado: {desc}")
    open(png1, "wb").close()
    try: pl.enfileirar("OS-1-2026", "fluxograma", "teste", obs(csv1, png1), preferido="X"); ok(False, "recusado: PNG já existente")
    except ValueError: ok(True, "recusado: PNG já existente")
    os.remove(png1)

    pl.registrar("Auto-Alvo", "codex", "auto", aprovado=True)
    for desc, dest in [("destino inexistente", "Ninguem"), ("destino agente automático", "Auto-Alvo")]:
        try: pl.enfileirar("OS-1-2026", "fluxograma", "teste", obs(csv1, png1), preferido=dest); ok(False, f"recusado: {desc}")
        except ValueError: ok(True, f"recusado: {desc}")
    os.makedirs(os.path.join(WS, "acervo", "x", "02-analise"), exist_ok=True)
    fora = os.path.join(WS, "acervo", "x", "02-analise", "fluxo-financeiro.csv"); shutil.copy(csv1, fora)
    try: PL.params_fluxograma(WS, "../acervo/x", obs(fora, fora.replace("02-analise", "03-relatorios")[:-3] + "png")); ok(False, "recusado: caso com ../")
    except ValueError: ok(True, "recusado: caso com ../")

    print("FL05.2 Convive com o pedido de relatório; só o agente direcionado reserva")
    pl.registrar("Codex-Alvo", "codex", "chat", aprovado=True); pl.sinal("Codex-Alvo", "fora do ar", "ainda não")
    rel = pl.enfileirar("OS-1-2026", "relatorio", "teste")
    antigo = pl.enfileirar("OS-1-2026", "fluxograma", "teste", obs(csv1, png1), preferido="Codex-Alvo")
    ok(bool(antigo), "fluxograma aceito com relatório do mesmo caso em andamento")
    png1 = png1.replace("v01", "v02")
    fx = pl.enfileirar("OS-1-2026", "fluxograma", "teste", obs(csv1, png1), preferido="Codex-Alvo")
    ok(pl.pedido(antigo)["estado"] == "cancelada", "novo fluxograma do caso substitui (cancela) o anterior")
    pl.registrar("Outro-Agente", "claude", "chat", aprovado=True)
    pego = pl.reivindicar("Outro-Agente")
    ok(pego and pego["id"] == rel, "agente não direcionado pega o relatório, nunca o fluxograma")
    pego = pl.reivindicar("Codex-Alvo")
    ok(pego and pego["id"] == fx, "agente direcionado reserva o fluxograma")
    prompt = PL.montar_prompt(pego, WS, "chat", "Codex-Alvo")
    ok(csv1 in prompt and png1 in prompt and "gerar_diagrama_financeiro.py" in prompt and "--caso \"OS-1-2026\"" in prompt,
       "instrução traz o comando com CSV, PNG e caso")
    ok("Observações do investigador" not in prompt, "JSON interno não aparece como observação do investigador")
    try: PL.pos_processar(WS, "OS-1-2026", "fluxograma", pedido=pego); ok(False, "concluir sem PNG é recusado")
    except ValueError: ok(True, "concluir sem PNG é recusado")
    with open(png1, "wb") as f: f.write(b"nao e png" * 200)
    try: PL.pos_processar(WS, "OS-1-2026", "fluxograma", pedido=pego); ok(False, "arquivo que não é PNG é recusado")
    except ValueError: ok(True, "arquivo que não é PNG é recusado")
    with open(png1, "wb") as f: f.write(bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10]) + bytes(2000))
    try: PL.pos_processar(WS, "OS-1-2026", "fluxograma", pedido=pego); ok(False, "PNG truncado/corrompido é recusado")
    except ValueError: ok(True, "PNG truncado/corrompido é recusado")
    subprocess.run([sys.executable, "-B", GERADOR, csv1, png1, "--caso", "OS-1-2026"], capture_output=True, timeout=120)
    ok(PL.pos_processar(WS, "OS-1-2026", "fluxograma", pedido=pego).get("png") == png1, "PNG real do gerador é aceito")

    print("FL05.2b Cancelado durante a execução: o agente não fica preso")
    pl.cancelar(fx)
    ok(pl.progresso(fx, "Codex-Alvo", 50) is False, "progresso responde CANCELADO")
    png1c = png1.replace("v02", "v03")
    fx_c = pl.enfileirar("OS-1-2026", "fluxograma", "teste", obs(csv1, png1c), preferido="Codex-Alvo")
    pego = pl.reivindicar("Codex-Alvo")
    ok(pego and pego["id"] == fx_c, "ao voltar ao plantão o agente reserva o pedido novo")
    ok(pl.pedido(fx)["estado"] == "cancelada", "pedido cancelado é encerrado")
    pl.falhar(fx_c, "Codex-Alvo", "teste"); pl.falhar(rel, "Outro-Agente", "teste")
    for n in ("Outro-Agente", "Codex-Alvo"): pl.sinal(n, "fora do ar", "fim")

    print("FL05.2c Fluxograma pendente esquecido expira")
    csv2, png2 = caso("OS-2-2026")
    fx2 = pl.enfileirar("OS-2-2026", "fluxograma", "teste", obs(csv2, png2), preferido="Codex-Alvo")
    with pl._c() as c:
        c.execute("UPDATE pedidos SET criado_em=? WHERE id=?", ((datetime.datetime.now() - datetime.timedelta(minutes=30)).isoformat(timespec="seconds"), fx2))
    pl.pedidos()
    ok(pl.pedido(fx2)["estado"] == "cancelada", "pendente com mais de 15 min é cancelado")

    print("FL05.2d CSV some depois do pedido: aguardar registra erro e segue")
    csv2d, png2d = caso("OS-2D-2026")
    pl.registrar("Codex-D", "codex", "chat", aprovado=True)
    fx2d = pl.enfileirar("OS-2D-2026", "fluxograma", "teste", obs(csv2d, png2d), preferido="Codex-D")
    os.remove(csv2d)
    rc, out = cli("aguardar", "--agente", "Codex-D", "--tipo", "codex", "--minutos", "0.2")
    ok(rc == 1 and "PEDIDO RECUSADO" in out, f"aguardar sai com 1 e recusa (rc={rc})")
    ok(pl.pedido(fx2d)["estado"] == "erro", "pedido registrado como erro; agente livre")
    pl.sinal("Codex-D", "fora do ar", "fim")

    print("FL05.3 Agente que some durante o fluxograma: erro, não volta à fila sem destino")
    csv3, png3 = caso("OS-3-2026")
    pl.registrar("Codex-Some", "codex", "chat", aprovado=True)
    fx3 = pl.enfileirar("OS-3-2026", "fluxograma", "teste", obs(csv3, png3), preferido="Codex-Some")
    pl.reivindicar("Codex-Some")
    with pl._c() as c:
        velho = (datetime.datetime.now() - datetime.timedelta(hours=1)).isoformat(timespec="seconds")
        c.execute("UPDATE agentes SET visto_em=? WHERE nome='Codex-Some'", (velho,))
    pl.pedidos()
    ok(pl.pedido(fx3)["estado"] == "erro", "pedido abandonado vira erro")
    csv3b, png3b = caso("OS-3B-2026")
    fx3b = pl.enfileirar("OS-3B-2026", "fluxograma", "teste", obs(csv3b, png3b), preferido="Codex-Alvo")
    with pl._c() as c: c.execute("UPDATE pedidos SET preferido=NULL WHERE id=?", (fx3b,))
    pl.registrar("Livre-Qualquer", "claude", "chat", aprovado=True)
    ok(pl.reivindicar("Livre-Qualquer") is None, "fluxograma sem destino não é reservado por agente qualquer")
    pl.cancelar(fx3b); pl.sinal("Livre-Qualquer", "fora do ar", "fim")

    print("FL05.4 pedir: sem agente livre")
    csv4, png4 = caso("OS-4-2026")
    rc, out = cli("pedir", "--caso", "OS-4-2026", "--csv", csv4, "--png", png4)
    ok(rc == 1 and "SEM AGENTE" in out, f"sai com 1 e 'SEM AGENTE' (rc={rc})")
    ok(not [p for p in pl.pedidos() if p["caso"] == "OS-4-2026"], "nenhum pedido criado")

    print("FL05.5 pedir: Codex livre gera o PNG com o gerador local")
    parar, ths = rodar_agentes(("Codex-1", "codex"), ("Antigravity-1", "antigravity"))
    rc, out = cli("pedir", "--caso", "OS-4-2026", "--csv", csv4, "--png", png4)
    ok(rc == 0 and f"PNG: {png4}" in out and "AGENTE: Codex-1" in out, f"Codex atende primeiro (rc={rc})")
    with open(png4, "rb") as f: ok(f.read(8) == b"\x89PNG\r\n\x1a\n", "PNG real criado")
    parar_agentes(parar, ths, ("Codex-1", "Antigravity-1"))

    print("FL05.6 pedir: Codex ocioso não reserva → Antigravity")
    csv6, png6 = caso("OS-6-2026")
    pl.registrar("Codex-Mudo", "codex", "chat", aprovado=True); pl.sinal("Codex-Mudo", "ocioso", "não atende")
    parar, ths = rodar_agentes(("Antigravity-2", "antigravity"))
    rc, out = cli("pedir", "--caso", "OS-6-2026", "--csv", csv6, "--png", png6, "--espera-reserva", "0.05")
    ok(rc == 0 and "AGENTE: Antigravity-2" in out and "direcionado a Codex-Mudo" in out, f"redirecionado ao Antigravity (rc={rc})")
    ok(os.path.isfile(png6), "PNG criado pelo Antigravity")
    parar_agentes(parar, ths, ("Antigravity-2", "Codex-Mudo"))

    print("FL05.7 pedir: ninguém reserva → cancelado")
    csv7, png7 = caso("OS-7-2026")
    pl.registrar("Codex-Mudo2", "codex", "chat", aprovado=True); pl.sinal("Codex-Mudo2", "ocioso", "não atende")
    rc, out = cli("pedir", "--caso", "OS-7-2026", "--csv", csv7, "--png", png7, "--ordem", "codex", "--espera-reserva", "0.05")
    ok(rc == 1 and "SEM AGENTE" in out, f"sai com 1 (rc={rc})")
    ok(all(p["estado"] == "cancelada" for p in pl.pedidos() if p["caso"] == "OS-7-2026"), "pedido cancelado")
    pl.sinal("Codex-Mudo2", "fora do ar", "fim")

    print("FL05.8 pedir: agente falha → alternativa")
    csv8, png8 = caso("OS-8-2026")
    parar, ths = rodar_agentes(("Codex-Falha", "codex", "falhar"))
    rc, out = cli("pedir", "--caso", "OS-8-2026", "--csv", csv8, "--png", png8)
    ok(rc == 1 and "FALHOU" in out and "NOVO nome" in out, f"sai com 1 e orienta novo nome (rc={rc})")
    parar_agentes(parar, ths, ("Codex-Falha",))

    print("FL05.9 agente automático nunca recebe pedido de fluxograma")
    csv9, png9 = caso("OS-9-2026")
    pl.registrar("Auto-Codex", "codex", "auto", aprovado=True)
    pl.registrar("Codex-Chat9", "codex", "chat", aprovado=True)
    pl.sinal("Codex-Chat9", "fora do ar", "")
    rc, out = cli("pedir", "--caso", "OS-9-2026", "--csv", csv9, "--png", png9, "--ordem", "codex")
    ok(rc == 1 and "SEM AGENTE" in out, "só sessão de chat é candidata")
finally:
    shutil.rmtree(WS, ignore_errors=True)

print("\nRESULTADO:", "TUDO OK" if not falhas else f"{len(falhas)} FALHA(S)")
sys.exit(1 if falhas else 0)
