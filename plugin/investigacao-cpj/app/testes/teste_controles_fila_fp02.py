"""FP02: controles e progresso reais na fila, somente fixtures sintéticas."""
import json
from pathlib import Path
import tempfile
import threading
import unittest

from werkzeug.serving import make_server
from teste_explorer_ex01 import ExplorerFixture
from teste_fila_progresso_fp01 import node

APP = Path(__file__).resolve().parents[1]


class ControlesFila(unittest.TestCase):
    def js(self, teste):
        return node("const assert=require('node:assert/strict');const F=require(" +
                    json.dumps(str(APP / 'static/js/fila-progresso.js')) + r''');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const op={esc,badge:s=>`<span>${esc(s)}</span>`,barraHTML:(p,ind)=>`<div class="prog${ind?' ind':''}"><i style="width:${p}%"></i></div>`,podeAgir:true,podeAbrir:true};
const t={caso:'OS-FICTICIA',doc:'autos',arquivo:'autos.pdf',status:'concluido',progresso:96,paginas:160,limitacao:'transcrição visual pendente, sem API ativa/aceite.'};
const html=(t,opts=op)=>F.html(F.criar().calcular([t]),opts);
''' + teste)

    def test_concluido_com_pendencia_mostra_barra_local_e_controles(self):
        self.js(r'''
const h=html(t);
assert.match(h,/role="progressbar"/);assert.match(h,/aria-valuenow="100"/);
assert.match(h,/Processamento local: 100%/);assert.match(h,/transcrição pendente/);
assert.match(h,/data-fila-pendente/);assert.match(h,/data-fila-terminal/);
assert.match(h,/data-fila-acao="reprocessar"/);assert.match(h,/Reprocessar OCR/);
assert.match(h,/data-fila-acao="abrir"/);assert.match(h,/data-fila-ocr/);
assert.doesNotMatch(h,/data-fila-acao="dispensar"/);
''')

    def test_estados_e_progresso_nao_inventam_conclusao(self):
        self.js(r'''
for(const status of ['na_fila','processando']) {
 const h=html({...t,status,progresso:37});
 assert.match(h,/data-fila-acao="cancelar"/);assert.doesNotMatch(h,/data-fila-acao="reprocessar"/);
 assert.match(h,/aria-valuenow="37"/);
}
let h=html({...t,status:'processando',progresso:null});
assert.match(h,/Progresso em cálculo/);assert.doesNotMatch(h,/aria-valuenow=/);
assert.match(h,/class="prog ind"/);
h=html({...t,status:'erro',progresso:46});
assert.match(h,/aria-valuenow="46"/);assert.match(h,/Último progresso registrado: 46%/);
assert.match(h,/data-fila-acao="dispensar"/);
h=html({...t,limitacao:''});assert.match(h,/aria-valuenow="100"/);
assert.doesNotMatch(h,/data-fila-pendente/);
''')

    def test_permissoes_escape_e_bloqueio_de_acao_em_curso(self):
        self.js(r'''
let h=html({...t,arquivo:'"><img src=x onerror=alert(1)>.pdf'}, {...op,podeAgir:false});
assert.match(h,/data-fila-acao="abrir"/);assert.match(h,/data-fila-acao="atualizar"/);
assert.doesNotMatch(h,/data-fila-acao="reprocessar"/);assert.doesNotMatch(h,/<img/);
h=html(t,{...op,ocupado:()=>true});
assert.match(h,/<button[^>]*data-fila-acao="reprocessar"[^>]*disabled/);
assert.match(h,/<select[^>]*data-fila-ocr[^>]*disabled/);
assert.match(h,/<button[^>]*data-fila-acao="abrir"[^>]*>/);
''')


class ControlesNoNavegador(ExplorerFixture, unittest.TestCase):
    def setUp(self):
        pass

    def test_reprocessar_cancelar_atualizar_e_abrir_sem_tocar_dados_reais(self):
        server = make_server('127.0.0.1', 0, self.s.app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            script = r'''
const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try {
  const context=await browser.newContext({viewport:{width:1100,height:850},reducedMotion:'reduce'});
  const login=await context.request.post(URL+'/api/entrar',{headers:{'X-CPJ':'1'},data:{login:'admin_ex01',senha:'Ficticia123'}});assert.equal(login.status(),200);
  const page=await context.newPage(),errors=[];page.setDefaultTimeout(12000);
  page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
  let jobs=[{caso:'OS-FICTICIA',doc:'autos',arquivo:'autos.pdf',status:'concluido',progresso:100,paginas:160,modo:'inteligente',enfileirado:'2099-01-01T11:00:00',inicio:'2099-01-01T11:00:00',fim:'2099-01-01T11:12:00',limitacao:'transcrição visual pendente, sem API ativa/aceite.'}];
  let gets=0,tentativas=0,liberar;const espera=new Promise(resolve=>liberar=resolve);
  await page.route('**/api/fila',r=>{gets++;return r.fulfill({json:{trabalhos:jobs,idioma_ocr:'por'}})});
  await page.route('**/api/casos/OS-FICTICIA/reprocessar/autos',async r=>{
   tentativas++;assert.equal(r.request().postDataJSON().ocr,'rapidocr');assert.equal(r.request().postDataJSON().modo,'inteligente');
   if(tentativas===1){await espera;return r.fulfill({status:503,json:{erro:'Falha fictícia ao reprocessar'}})}
   jobs=[{...jobs[0],status:'na_fila',progresso:0,inicio:null,fim:null,enfileirado:'2099-01-01T12:00:00'}];return r.fulfill({json:{ok:true}});
  });
  await page.route('**/api/casos/OS-FICTICIA/processamento/cancelar',r=>{
   assert.deepEqual(r.request().postDataJSON(),{doc:'autos',enfileirado:'2099-01-01T12:00:00'});
   jobs=[{...jobs[0],status:'cancelado',fim:'2099-01-01T12:01:00'}];return r.fulfill({json:{ok:true}});
  });
  await page.goto(URL+'/#nova');await page.waitForLoadState('networkidle');
  await page.locator('#fila [data-fila-pendente]').waitFor();
  assert.equal(await page.getByRole('progressbar').getAttribute('aria-valuenow'),'100');
  assert.match(await page.locator('#fila').innerText(),/Processamento local: 100%/);
  assert.equal(await page.locator('#fila .prog>i').evaluate(e=>getComputedStyle(e).animationName),'none');
  await page.locator('#fila').screenshot({path:SHOT.replace('.png','-desktop.png')});
  await page.setViewportSize({width:390,height:844});await page.locator('#fila').screenshot({path:SHOT});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.locator('[data-fila-ocr]').selectOption('rapidocr');
  let request=page.waitForRequest(r=>r.url().endsWith('/reprocessar/autos'));
  await page.getByRole('button',{name:'Reprocessar OCR: autos.pdf',exact:true}).click();await request;
  await page.evaluate(()=>atualizarFila());
  assert.equal(await page.locator('[data-fila-acao="reprocessar"]').isDisabled(),true);
  assert.equal(await page.locator('[data-fila-ocr]').isDisabled(),true);
  liberar();await page.waitForFunction(()=>document.querySelector('#toast').textContent.includes('Falha fictícia'));
  await page.waitForFunction(()=>!document.querySelector('[data-fila-acao="reprocessar"]').disabled);
  await page.getByRole('button',{name:'Reprocessar OCR: autos.pdf',exact:true}).click();
  await page.getByRole('button',{name:'Cancelar processamento: autos.pdf',exact:true}).waitFor();
  await page.getByRole('button',{name:'Cancelar processamento: autos.pdf',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('#fila').textContent.includes('Processamento cancelado'));
  const antes=gets,atualizado=page.waitForResponse(r=>r.url().endsWith('/api/fila'));
  await page.getByRole('button',{name:'Atualizar fila',exact:true}).click();await atualizado;
  assert.ok(gets>antes);
  await page.evaluate(()=>{abrirCaso=async id=>{window.fpCaso=id;casoAberto=id};abrirAba=aba=>{window.fpAba=aba}});
  await page.getByRole('button',{name:'Abrir O.S.: autos.pdf',exact:true}).click();
  assert.equal(await page.evaluate(()=>window.fpCaso),'OS-FICTICIA');assert.equal(await page.evaluate(()=>window.fpAba),'casos');
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  assert.deepEqual(errors,[]);
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
'''
            script = script.replace('URL', json.dumps(f'http://127.0.0.1:{server.server_port}'))
            script = script.replace('SHOT', json.dumps(str(Path(tempfile.gettempdir()) / 'cpj-fp02-fila.png')))
            node(script)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
