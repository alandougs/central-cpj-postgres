#!/usr/bin/env python3
"""EA01: esquema de agentes do fluxo de análise e relatório (engenharia de contexto e de agentes).

Teste estático: lê somente procedimentos, agentes, adaptadores e portáteis do repositório.
Nenhum caso é lido.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[4]
PLUGIN = ROOT / "plugin" / "investigacao-cpj"


def ler(*partes):
    return ROOT.joinpath(*partes).read_text(encoding="utf-8")


class EsquemaDeAgentesEA01(unittest.TestCase):
    def test_fluxo_traz_o_esquema_com_niveis_por_cliente(self):
        t = (PLUGIN / "commands" / "fluxo-ip.md").read_text(encoding="utf-8")
        self.assertIn("## Esquema de agentes", t)
        esquema = t.split("## Esquema de agentes", 1)[1]
        for termo in ("Sonnet", "Astra", "Gemini", "redator único", "seletor do cliente"):
            self.assertIn(termo, esquema, termo)
        # escala pelo tamanho e retorno curto
        for termo in ("100 páginas", "600 páginas", "cinco linhas", "Toda a transcrição é lida"):
            self.assertIn(termo, esquema, termo)

    def test_leitura_visual_fica_no_modelo_da_analise(self):
        """Determinação de 17/11/2026 (MQ11): mesmo modelo e executor da análise, nunca outro provedor."""
        esquema = (PLUGIN / "commands" / "fluxo-ip.md").read_text(encoding="utf-8").split("## Esquema de agentes", 1)[1]
        self.assertIn("no mesmo modelo de quem faz a análise", esquema)
        self.assertIn("nunca outro provedor nem modelo menor", esquema)
        linhas = {l.split("|")[1].strip()[:1]: l for l in esquema.splitlines() if l.startswith("| ") and l[2:3].isdigit()}
        self.assertIn("leitura visual", linhas["1"])
        self.assertNotIn("leitura visual", linhas["2"])
        self.assertNotIn("leitura visual", linhas["3"])

    def test_amostra_nao_substitui_a_conferencia_visual(self):
        esquema = (PLUGIN / "commands" / "fluxo-ip.md").read_text(encoding="utf-8").split("## Esquema de agentes", 1)[1]
        self.assertIn("não substitui a conferência visual", esquema)
        self.assertIn("Folha nunca é calculada pela página", esquema)

    def test_segunda_rodada_tem_o_mesmo_escopo_no_fluxo_e_no_revisor(self):
        frase = "os trechos que a correção alterou"
        self.assertIn("dos trechos que a correção alterou", (PLUGIN / "commands" / "fluxo-ip.md").read_text(encoding="utf-8"))
        self.assertIn(frase, (PLUGIN / "agents" / "revisor-de-relatorio.md").read_text(encoding="utf-8"))

    def test_fluxo_continua_apontando_para_a_memoria_central(self):
        self.assertIn("MEMORIA.md", (PLUGIN / "commands" / "fluxo-ip.md").read_text(encoding="utf-8"))

    def test_extrator_entrega_folhas_e_retorno_curto(self):
        t = (PLUGIN / "agents" / "analista-documental.md").read_text(encoding="utf-8")
        self.assertIn("`| tipo | valor como consta | pág. | fls. | legibilidade |`", t)
        self.assertIn("## Retorno ao coordenador", t)
        self.assertIn("não a calcule pela página do PDF", t)
        self.assertIn("memória central e das lições aprendidas", t)

    def test_financeiro_tem_retorno_curto(self):
        self.assertIn("## Retorno ao coordenador",
                      (PLUGIN / "agents" / "analista-financeiro.md").read_text(encoding="utf-8"))

    def test_revisor_cobra_referencia_so_com_cnj_e_usa_o_gate(self):
        t = (PLUGIN / "agents" / "revisor-de-relatorio.md").read_text(encoding="utf-8")
        self.assertNotIn("EXCLUSIVAMENTE o número do IPe", t)
        self.assertNotIn("se constar número de BO ou IP local", t)
        self.assertIn("número CNJ", t)
        # o gate é só a primeira passagem: o revisor não pode tratar CONFIRMADO como dado conferido na imagem
        self.assertNotIn("não os reconfira", t)
        for termo in ("`CONFIRMADO`", "primeira passagem", "`PAGINA_CONFERIR`", "o mapa de folhas é escrito pelo redator"):
            self.assertIn(termo, t, termo)
        self.assertIn("## Retorno ao coordenador", t)

    def test_analisar_ip_aponta_para_o_esquema(self):
        self.assertIn("Esquema de agentes", (PLUGIN / "commands" / "analisar-ip.md").read_text(encoding="utf-8"))

    def test_adaptadores_falam_em_nivel_e_nao_em_nome_de_um_fornecedor(self):
        for nome in ("CLAUDE.md", "GEMINI.md"):
            t = ler(nome)
            self.assertNotIn("preferência Astra", t, nome)
            for comercial in ("Sonnet", "Opus", "Haiku", "Fable"):
                self.assertNotIn(comercial, t, f"{nome}: nome comercial fica só na tabela de fluxo-ip.md")
            self.assertIn("fluxo-ip.md", t, nome)

    def test_memoria_registra_a_determinacao(self):
        t = ler("MEMORIA.md")
        self.assertIn("04/12/2026", t)
        self.assertIn("nível de capacidade", t)

    def test_portateis_correspondem_a_fonte(self):
        self.assertIn("## Esquema de agentes", ler("portatil", "10-fluxo-completo.md"))
        revisao = ler("portatil", "05-revisar-relatorio.md")
        self.assertNotIn("se constar número de BO ou IP local", revisao)
        self.assertIn("## Retorno ao coordenador", revisao)
        self.assertIn("## Retorno ao coordenador", ler("portatil", "03-analista-financeiro.md"))
        self.assertIn("`| tipo | valor como consta | pág. | fls. | legibilidade |`", ler("portatil", "02-analisar-ip.md"))


class HarmonizacaoEA02(unittest.TestCase):
    """Referência só com o número CNJ (lição de 25/11/2026) e regras 23 e 27 alinhadas ao esquema."""

    SKILL = PLUGIN / "skills" / "relatorio-ip-fraude" / "SKILL.md"

    def test_regras_de_agents_md(self):
        t = ler("AGENTS.md")
        self.assertEqual([c for c in t if ord(c) < 32 and c not in "\n\r\t"], [], "caractere de controle em AGENTS.md")
        self.assertIn(r"`portatil\10-fluxo-completo.md`", t)
        self.assertIn("15 Referência só com o número CNJ do processo", t)
        self.assertNotIn("EXCLUSIVAMENTE o número do Inquérito Policial Eletrônico", t)
        regra = {n: t.split(f"\n{n}. **", 1)[1].split("\n\n", 1)[0] for n in (15, 23, 27)}
        self.assertIn("número CNJ", regra[15])
        self.assertIn("Astra, Sol, Terra e Luna", regra[23])
        self.assertNotIn("Astra na coordenação; Sol, Terra e Luna nas tarefas", regra[23])
        self.assertIn("Esquema de agentes", regra[23])
        self.assertIn("Esquema de agentes", regra[27])
        self.assertIn("100 páginas", regra[27])

    def test_skill_de_redacao_legivel_e_com_referencia_cnj(self):
        t = self.SKILL.read_text(encoding="utf-8")
        # "Ã" sozinho é letra legítima (NÃO, CONCLUSÃO); corrompido é "Ã" ou "Â" seguido de símbolo,
        # e "â" seguido de símbolo tipográfico (aspas, travessão, seta, ≤, ≥ lidos como cp1252)
        corrompido = re.findall(r"[ÃÂ][\u0080-¿Œ-™]|â[‘-™]", t)
        self.assertEqual(corrompido, [], "acentuação corrompida no SKILL.md de redação")
        self.assertNotIn("\r", t.replace("\r\n", ""), "retorno de carro solto corrompe caminho")
        self.assertIn("description: Redige o Relatório de Investigação", t)
        self.assertIn(r"`analise-ip-fraude\references\osint-empresas.md`", t)
        self.assertNotIn("IPe nº", t)
        self.assertIn("número CNJ", t)

    def test_nenhuma_instrucao_manda_ipe_na_referencia(self):
        for partes in (("plugin", "investigacao-cpj", "commands", "relatorio-ip.md"),
                       ("plugin", "investigacao-cpj", "commands", "fluxo-ip.md"),
                       ("plugin", "investigacao-cpj", "skills", "relatorio-ip-fraude", "references", "modelo-cpj.md"),
                       ("plugin", "investigacao-cpj", "skills", "relatorio-ip-fraude", "scripts", "gerar_docx.py"),
                       ("plugin", "investigacao-cpj", "app", "plantao.py"),
                       ("portatil", "04-relatorio-ip.md"), ("portatil", "10-fluxo-completo.md")):
            t = ler(*partes)
            nome = "/".join(partes)
            for velho in ("IPe nº", "SOMENTE IPe", "IPe/Processo", "(IPe) e do Processo Judicial",
                          "SOMENTE o número do IPe"):
                self.assertNotIn(velho, t, f"{nome}: {velho}")
            self.assertIn("CNJ", t, nome)

    def test_revisor_nao_cita_mais_conflito_resolvido(self):
        self.assertNotIn("ainda trazem o padrão antigo",
                         (PLUGIN / "agents" / "revisor-de-relatorio.md").read_text(encoding="utf-8"))

    def test_ordem_da_linha_gpt_na_tabela(self):
        esquema = (PLUGIN / "commands" / "fluxo-ip.md").read_text(encoding="utf-8").split("## Esquema de agentes", 1)[1]
        linhas = {l.split("|")[1].strip()[:1]: l.split("|")[4] for l in esquema.splitlines() if l.startswith("| ") and l[2:3].isdigit()}
        self.assertIn("Astra", linhas["1"])
        self.assertIn("Sol", linhas["2"])
        self.assertNotIn("Terra", linhas["2"])
        self.assertIn("Terra", linhas["3"])
        self.assertIn("Luna", linhas["3"])
        self.assertIn("Astra, Sol, Terra e Luna", ler("MEMORIA.md"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
