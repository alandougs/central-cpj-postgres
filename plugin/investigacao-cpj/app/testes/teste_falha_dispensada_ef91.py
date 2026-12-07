"""EF91: falha de extração dispensada deixa de aparecer como erro; falha ativa continua visível. Dados fictícios."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_interface_astra_ag90 import SETUP_AG90, navegador  # noqa: E402
from teste_interface_rg26 import InterfaceFixtureRG26  # noqa: E402

DISPENSA = {"usuario": "rg26.admin", "em": "2026-10-30T09:00:00"}


def _caso(ws, cid, trabalhos):
    pasta = ws / "casos" / cid
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "caso.json").write_text(json.dumps({
        "schema": "cpj-caso/1", "id": cid, "ordem_servico": cid.split("-")[1] + "/2099", "status": "recebido",
        "vitimas": [], "investigados": [],
    }, ensure_ascii=False), encoding="utf-8")
    (pasta / "processamento.json").write_text(json.dumps({"trabalhos": trabalhos}, ensure_ascii=False), encoding="utf-8")


def _falha(doc, **extra):
    return {"doc": doc, "arquivo": doc + ".pdf", "status": "erro", "etapa": "tabelas (CSV)",
            "erro": "falhou (1): tabelas.py — ver log", "progresso": 91, "paginas": 10} | extra


class FalhaDispensada(InterfaceFixtureRG26):
    def cenario(self, js):
        navegador(self.url, js)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _caso(cls.ws, "OS-941-2099", [_falha("antigo-dispensado", dispensa=DISPENSA)])
        _caso(cls.ws, "OS-942-2099", [_falha("falha-ativa")])
        # EF92: dispensa vazia não conta como dispensa; cancelado dispensado; original sem transcrição com falha dispensada
        _caso(cls.ws, "OS-943-2099", [_falha("dispensa-vazia", dispensa={})])
        _caso(cls.ws, "OS-944-2099", [_falha("cancelado-removido", status="cancelado", erro=None, dispensa=DISPENSA)])
        _caso(cls.ws, "OS-945-2099", [_falha("pendente-dispensada", dispensa=DISPENSA)])
        orig = cls.ws / "casos" / "OS-945-2099" / "00-originais"
        orig.mkdir(parents=True, exist_ok=True)
        (orig / "pendente-dispensada.pdf").write_bytes(b"%PDF-1.4 ficticio")

    def test_lista_de_casos_marca_erro_so_para_falha_ativa(self):
        self.cenario(r'''
  const lista = await page.evaluate(() => fetch('/api/casos').then(r => r.json()));
  const erro = Object.fromEntries(lista.map(c => [c.id, c.erro]));
  assert.equal(erro['OS-941-2099'], false, 'falha dispensada não é erro');
  assert.equal(erro['OS-942-2099'], true, 'falha ativa continua sendo erro');
  assert.equal(erro['OS-943-2099'], true, 'dispensa vazia {} não dispensa nada (mesmo critério do JS)');
  assert.equal(erro['OS-944-2099'], false, 'cancelado dispensado não é erro');
''')

    def test_etapa_2_diz_a_verdade_com_falha_dispensada_e_sem_transcricao(self):
        self.cenario(SETUP_AG90 + r'''
  await page.evaluate(() => abrirCaso('OS-941-2099', true));
  await page.waitForSelector('#detalhe');
  const t = await page.evaluate(() => document.querySelector('#detalhe').textContent);
  assert.ok(t.includes('Extração com falha dispensada; reprocesse para obter a transcrição.'), 'texto da etapa 2');
  assert.ok(!t.includes('Aguardando processamento.'), 'não diz que está aguardando se ninguém reprocessou');
''')

    def test_dispensa_vazia_continua_sendo_falha_ativa_no_painel(self):
        self.cenario(SETUP_AG90 + r'''
  await page.evaluate(() => abrirCaso('OS-943-2099', true));
  await page.waitForSelector('#detalhe');
  const t = await page.evaluate(() => {
    const d = document.querySelector('#detalhe');
    return {avisos: Array.from(d.querySelectorAll('.aviso.alerta')).map(e => e.textContent), bErro: d.querySelectorAll('.job .badge.b-err').length};
  });
  assert.equal(t.avisos.filter(a => a.includes('tabelas.py')).length, 1, 'banner da falha ativa');
  assert.equal(t.bErro, 1, 'selo erro');
''')

    def test_cancelado_dispensado_diz_removido_da_fila(self):
        self.cenario(SETUP_AG90 + r'''
  await page.evaluate(() => abrirCaso('OS-944-2099', true));
  await page.waitForSelector('#detalhe');
  const job = await page.evaluate(() => (document.querySelector('#detalhe .job') || {}).textContent || '');
  assert.ok(job.includes('Removido da fila em 2026-10-30; registro e log preservados.'), job);
  assert.ok(!job.includes('Falha dispensada'), 'cancelamento não é falha: ' + job);
''')

    def test_pendencias_ocr_nao_mostra_falha_dispensada_em_vermelho(self):
        self.cenario(SETUP_AG90 + r'''
  const api = await page.evaluate(() => fetch('/api/pendencias-ocr').then(r => r.json()));
  const item = api.pendentes.find(p => p.caso === 'OS-945-2099');
  assert.ok(item, 'documento sem transcrição continua listado');
  assert.equal(item.dispensado, true, 'o backend informa a dispensa');
  assert.ok(!item.erro, 'o backend não repassa a mensagem de erro dispensada: ' + item.erro);
  await page.evaluate(async () => { carregarPendencias.assinatura = null; await carregarPendencias(); });
  const linha = await page.evaluate(() => {
    const tr = Array.from(document.querySelectorAll('#t-pendencias tr')).find(r => r.textContent.includes('945/2099'));
    return {existe: !!tr, texto: tr ? tr.textContent : '', bErro: tr ? tr.querySelectorAll('.badge.b-err').length : -1,
            vermelho: tr ? Array.from(tr.querySelectorAll('span')).filter(e => e.style.color.includes('crit')).length : -1};
  });
  assert.ok(linha.existe, 'linha da pendência');
  assert.equal(linha.bErro, 0, 'sem selo erro');
  assert.equal(linha.vermelho, 0, 'sem mensagem em vermelho');
  assert.ok(linha.texto.includes('dispensad'), 'indica a dispensa: ' + linha.texto);
  assert.ok(!linha.texto.includes('tabelas.py'), 'não repete o erro antigo');
''')

    def test_painel_do_caso_nao_mostra_dispensada_como_erro(self):
        self.cenario(SETUP_AG90 + r'''
  await page.evaluate(() => abrirCaso('OS-941-2099', true));
  await page.waitForSelector('#detalhe');
  await page.waitForFunction(() => document.querySelector('#detalhe')?.textContent.includes('OS-941') || true);
  const t = await page.evaluate(() => {
    const d = document.querySelector('#detalhe');
    return {
      avisos: Array.from(d.querySelectorAll('.aviso.alerta')).map(e => e.textContent),
      bErro: d.querySelectorAll('.job .badge.b-err').length,
      vermelho: Array.from(d.querySelectorAll('.job .muted')).filter(e => e.style.color.includes('crit')).length,
      job: (d.querySelector('.job') || {}).textContent || '',
      etapa: d.textContent.includes('Erro na extração'),
    };
  });
  assert.equal(t.avisos.filter(a => a.includes('tabelas.py')).length, 0, 'sem banner vermelho');
  assert.equal(t.bErro, 0, 'sem selo erro na lista Processamento');
  assert.equal(t.vermelho, 0, 'sem mensagem em vermelho');
  assert.ok(t.job.includes('dispensad'), 'a lista indica que a falha foi dispensada: ' + t.job);
  assert.equal(t.etapa, false, 'etapa 2 não fica como Erro na extração');
''')

    def test_painel_do_caso_mantem_falha_ativa(self):
        self.cenario(SETUP_AG90 + r'''
  await page.evaluate(() => abrirCaso('OS-942-2099', true));
  await page.waitForSelector('#detalhe');
  const t = await page.evaluate(() => {
    const d = document.querySelector('#detalhe');
    return {
      avisos: Array.from(d.querySelectorAll('.aviso.alerta')).map(e => e.textContent),
      bErro: d.querySelectorAll('.job .badge.b-err').length,
    };
  });
  assert.equal(t.avisos.filter(a => a.includes('tabelas.py')).length, 1, 'banner da falha ativa permanece');
  assert.equal(t.bErro, 1, 'selo erro da falha ativa permanece');
''')


if __name__ == "__main__":
    unittest.main(verbosity=2)
