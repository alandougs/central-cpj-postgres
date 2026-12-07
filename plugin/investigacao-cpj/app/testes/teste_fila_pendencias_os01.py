"""OS01: conclusão local com pendência não pode parecer conclusão integral."""
import json
from pathlib import Path
import unittest

from teste_fila_progresso_fp01 import node

APP = Path(__file__).resolve().parents[1]


class PendenciasNaFila(unittest.TestCase):
    def html(self, trabalho):
        prefix = (
            "const F=require(" + json.dumps(str(APP / "static/js/fila-progresso.js")) + ");"
            "const f=F.criar();"
            "const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;');"
            "const badge=s=>`<span class=\"badge ${s==='concluido'?'b-ok':''}\">${s}</span>`;"
            "const op={esc,badge,barraHTML:()=>'',podeAgir:false};"
            "const agora=Date.parse('2099-01-01T12:00:00');"
        )
        return node(prefix + "process.stdout.write(f.html(f.calcular([" + json.dumps(trabalho) + "],agora),op));")

    def test_pendencia_visual_tem_alerta_e_nao_badge_verde_de_conclusao(self):
        for limitacao in (
            "Inteligente concluído apenas localmente: transcrição visual pendente, sem API ativa/aceite.",
            "OCR indisponível (Tesseract ou idioma português não encontrado): 2 página(s) sem transcrição.",
        ):
            with self.subTest(limitacao=limitacao):
                html = self.html({
                    "caso": "OS-FICTICIA", "doc": "autos", "arquivo": "autos.pdf",
                    "status": "concluido", "etapa": "concluído", "paginas": 160,
                    "inicio": "2099-01-01T11:00:00", "fim": "2099-01-01T11:12:00",
                    "limitacao": limitacao,
                })
                self.assertIn("Processamento local concluído", html)
                self.assertIn("pendências", html)
                self.assertIn("b-wait", html)
                self.assertNotIn("b-ok", html)
                self.assertNotIn("Fila concluída<", html)

    def test_conclusao_sem_pendencia_mantem_apresentacao_verde(self):
        html = self.html({
            "caso": "OS-FICTICIA", "doc": "autos", "arquivo": "autos.pdf",
            "status": "concluido", "etapa": "concluído", "paginas": 3,
            "inicio": "2099-01-01T11:00:00", "fim": "2099-01-01T11:01:00",
        })
        self.assertIn("Processamento concluído", html)
        self.assertIn("b-ok", html)
        self.assertIn("Fila concluída", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
