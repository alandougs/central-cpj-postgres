"""MQ09: negrito não é máscara numérica; gate real só com fonte fictícia."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / 'skills/relatorio-ip-fraude/scripts/conferir_minuta.py'
spec = importlib.util.spec_from_file_location('gate_mq09', SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class NegritoMQ09(unittest.TestCase):
    def test_delimitadores_nao_entram_no_dado_numerico(self):
        casos = [
            ('CPF **12345678901**', ('cpf', '12345678901')),
            ('CPF **123.456.789-01**', ('cpf', '123.456.789-01')),
            ('CNPJ **12.345.678/0001-90**', ('cnpj', '12.345.678/0001-90')),
            ('agência **0001**', ('agencia', '0001')),
            ('conta **12345678-9**', ('conta', '12345678-9')),
            ('telefone **(11) 91234-5678**', ('telefone', '(11) 91234-5678')),
        ]
        for texto, esperado in casos:
            with self.subTest(texto=texto):
                self.assertEqual(gate.extrair_dados(texto), [esperado])

    def test_mascara_interna_e_digito_incerto_preservados(self):
        self.assertEqual(gate.extrair_dados('CPF **123.***.789-0?** [dígito incerto]'),
                         [('cpf', '123.***.789-0?')])
        self.assertEqual(gate.extrair_dados('conta 1234***-?'), [('conta', '1234***-?')])

    def test_gate_confirma_bold_correto_e_bloqueia_bold_inexistente(self):
        with tempfile.TemporaryDirectory(prefix='cpj-mq09-gate-') as tmp:
            ws = Path(tmp)
            ext = ws / 'extracao/fonte-ficticia'
            ext.mkdir(parents=True)
            (ext / 'transcricao.md').write_text('## Página 1\nCPF 12345678901; conta 12345678-9; agência 0001.\n', encoding='utf-8')
            for numero, esperado in [('12345678901', 0), ('98765432109', 1)]:
                minuta = ws / 'minuta-v01.md'
                minuta.write_text('---\nreferencia: IPe nº 999/2099 / Processo nº 0000999-00.2099.8.26.0000\n'
                                  'ordem_servico: 999/2099\nnatureza: Estelionato\ninvestigados: PESSOA FICTÍCIA\n'
                                  'vitimas: VÍTIMA FICTÍCIA\nlocal: Cidade Fictícia\ndata_fatos: 01/01/2099\n'
                                  'local_data: Cidade Fictícia, 01/01/2099\ndata_rodape: 01/01/2099\n'
                                  'delegado: AUTORIDADE FICTÍCIA\ndelegado_genero: F\n---\n## RESUMO DOS FATOS\nRelato fictício.\n'
                                  '## DILIGÊNCIAS REALIZADAS\n'
                                  f'CPF **{numero}**, conta **12345678-9**, agência **0001** (pág. 1 do PDF).\n'
                                  '## CONCLUSÃO\nSem atribuição de autoria.\n', encoding='utf-8')
                proc = subprocess.run([sys.executable, '-B', str(SCRIPT), '--minuta', str(minuta),
                                       '--extracao', str(ext.parent), '--modo', 'entrega'],
                                      cwd=ws, env={**os.environ, 'CPJ_WORKSPACE': tmp, 'CPJ_SEM_AUTO_INDEXAR': '1'},
                                      capture_output=True, text=True, encoding='utf-8', timeout=30)
                resultado = json.loads((ws / 'conferencia-v01.json').read_text(encoding='utf-8'))
                self.assertEqual(proc.returncode, esperado, proc.stdout + proc.stderr)
                if esperado == 0:
                    self.assertEqual({x['tipo'] for x in resultado['conferidos']}, {'cpf', 'conta', 'agencia'})
                else:
                    self.assertTrue(any(x['codigo'] == 'NAO_LOCALIZADO' and x['tipo'] == 'cpf'
                                        for x in resultado['achados']))


if __name__ == '__main__':
    unittest.main(verbosity=2)
