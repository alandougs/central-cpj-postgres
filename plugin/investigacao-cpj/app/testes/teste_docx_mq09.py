"""MQ09: escapes, título/figura e lançamento não bloqueante do indexador."""
import contextlib
import io
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from docx import Document
from PIL import Image
from fixtures_docx import criar_modelo

SCRIPT = Path(__file__).resolve().parents[2] / 'skills/relatorio-ip-fraude/scripts/gerar_docx.py'


class DocxMQ09(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='cpj-mq09-docx-')
        self.addCleanup(self.tmp.cleanup)
        self.ws = Path(self.tmp.name)
        self.modelo = criar_modelo(self.ws / 'modelos')
        self.rel = self.ws / 'casos/OS-9999-2099/03-relatorios'
        self.rel.mkdir(parents=True)
        (self.rel.parent / 'caso.json').write_text('{}', encoding='utf-8')
        self.minuta = self.rel / 'minuta-v01.md'
        self.saida = self.rel / 'relatorio.docx'
        self.env = {**os.environ, 'CPJ_WORKSPACE': str(self.ws), 'CPJ_SEM_AUTO_INDEXAR': '1', 'PYTHONUTF8': '1'}

    def argumentos(self, texto='Texto fictício.', fluxo=False):
        self.minuta.write_text('---\ndelegado_genero: F\n---\n## RESUMO DOS FATOS\n' + texto +
                              '\n## DILIGÊNCIAS REALIZADAS\nExame fictício.\n## CONCLUSÃO\nSem autoria definida.\n', encoding='utf-8')
        args = [str(SCRIPT), str(self.minuta), '--saida', str(self.saida), '--modelo', str(self.modelo)]
        if fluxo:
            png = self.ws / 'fluxo.png'
            Image.new('RGB', (200, 100), 'white').save(png)
            args += ['--fluxograma', str(png)]
        else:
            args += ['--sem-fluxograma']
        return args

    def gerar(self, texto='Texto fictício.', fluxo=False):
        proc = subprocess.run([sys.executable, '-B', *self.argumentos(texto, fluxo)], cwd=self.ws,
                              env=self.env, capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return Document(self.saida)

    def test_escape_de_asterisco_literal_e_negrito_real(self):
        doc = self.gerar(r'Máscara \*\*\*.123.456-\*\*; literal \*\*TEXTO\*\*; **NOME FICTÍCIO**. Caminho C:\pasta\arquivo.')
        p = next(p for p in doc.paragraphs if 'Máscara' in p.text)
        self.assertEqual(p.text, r'Máscara ***.123.456-**; literal **TEXTO**; NOME FICTÍCIO. Caminho C:\pasta\arquivo.')
        self.assertTrue(any(r.bold and r.text == 'NOME FICTÍCIO' for r in p.runs))
        self.assertFalse(any(r.bold and 'TEXTO' in r.text for r in p.runs))

    def test_titulo_fluxograma_inicia_pagina_e_fica_com_figura(self):
        doc = self.gerar(fluxo=True)
        i = next(i for i, p in enumerate(doc.paragraphs) if p.text.startswith('Fluxograma do Caminho'))
        titulo, figura, legenda = doc.paragraphs[i:i+3]
        self.assertTrue(titulo.paragraph_format.page_break_before)
        self.assertTrue(titulo.paragraph_format.keep_with_next)
        self.assertTrue(figura._element.xpath('.//pic:pic'))
        self.assertFalse(figura.paragraph_format.page_break_before)
        self.assertTrue(figura.paragraph_format.keep_with_next)
        self.assertTrue(legenda.text.startswith('Figura 1'))

    def test_indexacao_assincrona_sem_baixa_e_sem_espera(self):
        args = self.argumentos()
        # Somente a fronteira de subprocesso é simulada; DOCX real em workspace temporário.
        with patch.dict(os.environ, {**self.env, 'CPJ_SEM_AUTO_INDEXAR': '0'}), \
                patch.object(sys, 'argv', args), \
                patch('subprocess.run', side_effect=AssertionError('indexador síncrono bloqueia geração')), \
                patch('subprocess.Popen') as launch, contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(SCRIPT), run_name='__main__')
        self.assertTrue(self.saida.is_file())
        launch.assert_called_once()
        cmd = launch.call_args.args[0]
        self.assertIn('--sem-baixa', cmd)
        self.assertIn('--embeddings', cmd)
        self.assertEqual(launch.call_args.kwargs['env']['CPJ_WORKSPACE'], str(self.ws))
        launch.return_value.wait.assert_not_called()
        launch.return_value.communicate.assert_not_called()

    def test_falha_ao_iniciar_indexador_preserva_docx(self):
        args = self.argumentos()
        with patch.dict(os.environ, {**self.env, 'CPJ_SEM_AUTO_INDEXAR': '0'}), \
                patch.object(sys, 'argv', args), \
                patch('subprocess.Popen', side_effect=OSError('falha sintética')), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            runpy.run_path(str(SCRIPT), run_name='__main__')
        self.assertTrue(Document(self.saida).paragraphs)


if __name__ == '__main__':
    unittest.main(verbosity=2)
