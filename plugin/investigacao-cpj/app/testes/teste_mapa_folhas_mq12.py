"""MQ12: mapa proposto só de folhas explícitas; fontes inteiramente fictícias."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PASTA = Path(__file__).resolve().parents[2] / 'skills/relatorio-ip-fraude/scripts'
SCRIPT = PASTA / 'mapa_folhas.py'


class MapaFolhasMQ12(unittest.TestCase):
    def modulo(self):
        self.assertTrue(SCRIPT.is_file(), 'Falta o gerador de mapa automático de folhas')
        sys.path.insert(0, str(PASTA))
        self.addCleanup(lambda: sys.path.remove(str(PASTA)))
        spec = importlib.util.spec_from_file_location('mapa_mq12', SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    @staticmethod
    def doc(paginas, nome='autos-ficticios', **extra):
        return dict(doc=nome, paginas=paginas, pendentes=set(), conferir=set(), **extra)

    def test_numeracao_explicita_nao_coincide_com_pagina_pdf(self):
        m = self.modulo()
        res = m.propor_mapa([self.doc({1: 'Texto fictício\nfls. 41', 2: 'Texto\nfls. 42'})])
        self.assertEqual([(r['folha'], r['pagina']) for r in res['folhas']], [(41, 1), (42, 2)])
        md = m.gerar_md(res)
        self.assertIn('## Mapa de folhas\n', md)
        self.assertIn('| Fls. | Pág. do PDF | Documento |', md)
        self.assertIn('| 41 | 1 | autos-ficticios |', md)
        self.assertEqual(res['schema'], 'cpj-mapa-folhas/1')
        self.assertTrue(res['proposta'])

    def test_saltos_repeticoes_e_versos_sem_escolher_pagina_ambigua(self):
        m = self.modulo()
        res = m.propor_mapa([self.doc({1: 'fls. 10', 2: 'fls. 10 verso', 3: 'fls. 12',
                                      4: 'fls. 12', 5: 'fls. 13'})])
        self.assertEqual([(r['folha'], r['verso'], r['pagina']) for r in res['folhas']],
                         [(10, False, 1), (10, True, 2), (13, False, 5)])
        codigos = {a['codigo'] for a in res['avisos']}
        self.assertTrue({'SALTO_FOLHAS', 'FOLHA_REPETIDA', 'VERSO'} <= codigos)
        self.assertIn('| 10v | 2 | autos-ficticios |', m.gerar_md(res))

    def test_folhas_incertas_e_paginas_fracas_ficam_fora(self):
        m = self.modulo()
        doc = self.doc({1: 'fls. 1? [dígito incerto]', 2: 'fls. [ilegível]',
                        3: 'fls. 50', 4: 'fls. 51', 5: 'fls. 52'})
        doc['conferir'] = {3}
        doc['pendentes'] = {4}
        res = m.propor_mapa([doc])
        self.assertEqual([(r['folha'], r['pagina']) for r in res['folhas']], [(52, 5)])
        self.assertTrue({'FOLHA_INCERTA', 'PAGINA_CONFERIR', 'PAGINA_PENDENTE'} <=
                        {a['codigo'] for a in res['avisos']})

    def test_citacao_no_corpo_e_pagina_sem_numero_nao_viram_folha(self):
        m = self.modulo()
        res = m.propor_mapa([self.doc({1: 'Conforme consta nas fls. 200, houve um pagamento.',
                                      2: 'Documento sem numeração de folha.'})])
        self.assertEqual(res['folhas'], [])
        self.assertEqual([a['codigo'] for a in res['avisos']], ['SEM_FOLHA', 'SEM_FOLHA'])

    def test_carimbo_judicial_prevalece_sobre_folha_interna_do_documento(self):
        m = self.modulo()
        res = m.propor_mapa([self.doc({1: 'BO fictício\nFolha: 1\nEste documento é cópia do original. '
                                          'Para conferir o original, informe o código FICTICIO. fls. 87'})])
        self.assertEqual([(r['folha'], r['pagina']) for r in res['folhas']], [(87, 1)])

    def test_multiplos_carimbos_ou_documentos_nao_sao_resolvidos_por_deducao(self):
        m = self.modulo()
        res = m.propor_mapa([self.doc({1: 'fls. 70\nfls. 71', 2: 'fls. 90'}),
                             self.doc({1: 'fls. 90'}, nome='anexo-ficticio')])
        self.assertEqual(res['folhas'], [])
        self.assertTrue({'FOLHA_AMBIGUA', 'FOLHA_REPETIDA'} <= {a['codigo'] for a in res['avisos']})

    def test_carimbos_extraidos_de_pdf_ficticio_inclusive_rotacionado(self):
        m = self.modulo()
        from reportlab.pdfgen import canvas
        from pypdf import PdfReader
        with tempfile.TemporaryDirectory(prefix='cpj-mq12-pdf-') as tmp:
            pdf = Path(tmp) / 'autos-ficticios.pdf'
            c = canvas.Canvas(str(pdf))
            c.drawString(40, 700, 'Documento inteiramente ficticio')
            c.drawString(500, 30, 'fls. 101')
            c.showPage()
            c.saveState()
            c.translate(570, 300)
            c.rotate(90)
            c.drawString(0, 0, 'fls. 101 verso')
            c.restoreState()
            c.showPage()
            c.drawString(500, 30, 'fls. 103')
            c.save()
            with pdf.open('rb') as stream:
                paginas = {i: p.extract_text() for i, p in enumerate(PdfReader(stream).pages, 1)}
            res = m.propor_mapa([self.doc(paginas)])
            self.assertEqual([(r['folha'], r['verso'], r['pagina']) for r in res['folhas']],
                             [(101, False, 1), (101, True, 2), (103, False, 3)])
            self.assertIn('SALTO_FOLHAS', {a['codigo'] for a in res['avisos']})

    def test_cli_recusa_sobrescrever_rastreabilidade_existente(self):
        self.modulo()
        with tempfile.TemporaryDirectory(prefix='cpj-mq12-preservar-') as tmp:
            ws = Path(tmp)
            ext = ws / 'extracao'
            ext.mkdir()
            (ext / 'transcricao.md').write_text('## Página 1\nfls. 40\n', encoding='utf-8')
            out = ws / 'rastreabilidade-v01.md'
            out.write_text('MAPA MANUAL FICTÍCIO', encoding='utf-8')
            proc = subprocess.run([sys.executable, '-B', str(SCRIPT), '--extracao', str(ext), '--saida', str(out)],
                                  cwd=ws, env={**os.environ, 'CPJ_WORKSPACE': tmp, 'CPJ_SEM_AUTO_INDEXAR': '1'},
                                  capture_output=True, text=True, encoding='utf-8', timeout=30)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(out.read_text(encoding='utf-8'), 'MAPA MANUAL FICTÍCIO')
            self.assertFalse(out.with_suffix('.json').exists())

    def test_cli_preserva_fontes_e_mapa_e_consumido_pelo_gate_mq02(self):
        self.modulo()
        with tempfile.TemporaryDirectory(prefix='cpj-mq12-') as tmp:
            ws = Path(tmp)
            ext = ws / 'extracao/autos-ficticios'
            ext.mkdir(parents=True)
            fonte = ext / 'transcricao.md'
            texto = '## Página 1\nR$ 100,00\nfls. 40\n## Página 2\nR$ 200,00\nfls. 4? [dígito incerto]\n'
            fonte.write_text(texto, encoding='utf-8')
            out = ws / 'rastreabilidade-v01.md'
            env = {**os.environ, 'CPJ_WORKSPACE': tmp, 'CPJ_SEM_AUTO_INDEXAR': '1', 'PYTHONUTF8': '1'}
            proc = subprocess.run([sys.executable, '-B', str(SCRIPT), '--extracao', str(ext.parent), '--saida', str(out)],
                                  cwd=ws, env=env, capture_output=True, text=True, encoding='utf-8', timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(fonte.read_text(encoding='utf-8'), texto)
            self.assertEqual(len(json.loads(out.with_suffix('.json').read_text(encoding='utf-8'))['folhas']), 1)
            import conferir_minuta as gate
            docs = gate.carregar_documentos(str(ext.parent))
            minuta = ws / 'minuta-v01.md'
            mapa = gate.carregar_mapa_fls(str(minuta), docs)
            self.assertEqual(mapa['estado'], 'ok')
            self.assertEqual(list(mapa['folhas']), [40])
            paginas, motivo = gate.resolver_fls([41], mapa)
            self.assertEqual(paginas, [])
            self.assertIn('fora do mapa', motivo)
            achados = []
            gate.avaliar('Valor R$ 200,00 (Fls. 41).', 1, 'DILIGÊNCIAS REALIZADAS', None,
                         set(), docs, {1, 2}, set(), lambda *a, **kw: achados.append(a), mapa=mapa)
            self.assertTrue(any(a[1] == 'CITA_SO_FLS' for a in achados), achados)


if __name__ == '__main__':
    unittest.main(verbosity=2)
