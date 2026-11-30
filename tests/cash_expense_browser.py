"""Cash expenses against an isolated server and Chrome."""
import json,os,socket,subprocess,tempfile
from pathlib import Path
import httpx
from browser_devtools import DevTools,wait_for
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='gv-expense-browser-',ignore_cleanup_errors=True) as tmp:
 root=Path(tmp);db=root/'db';db.mkdir();profile=root/'browser'
 (db/'db.json').write_text(json.dumps({'products':[],'customers':[],'sales':[],'operations':{},'counter':1001,'cashRegister':{'openingBalance':1000,'openedAt':'2026-01-01T00:00:00Z'}}),encoding='utf8')
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 base=f'http://127.0.0.1:{port}';env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',TELEGRAM_ENABLED='0')
 server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));browser=None;dev=None
 try:
  def ready():
   try:return httpx.get(base+'/api/health',timeout=1).status_code==200
   except httpx.HTTPError:return False
  wait_for(ready)
  browser=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable')
  wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"));dev.evaluate("new Promise(r=>setTimeout(r,600))")
  dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("CURRENT?.role==='admin' && typeof window.__gvOpenCash==='function'"))
  dev.evaluate("window.confirm=()=>true")
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':width<500});dev.evaluate("applyRole();document.querySelector('#menuBtn').click();document.querySelector('#cashNav').click()")
   wait_for(lambda:dev.evaluate("document.body.innerText.includes('Остаток наличных: 1000 сум')"))
   dev.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent==='Добавить расход').click();document.querySelector('input[placeholder="+'"Сумма расхода (сум)"'+"]').value='100';document.querySelector('textarea[placeholder="+'"Куда ушли деньги?"'+"]').value='Synthetic expense';[...document.querySelectorAll('button')].find(b=>b.textContent==='Подтвердить').click()")
   wait_for(lambda:dev.evaluate("document.body.innerText.includes('Остаток наличных: 900 сум') && document.body.innerText.includes('Synthetic expense')"))
   assert dev.evaluate("document.body.innerText.includes('Расходы за период с учётом изменений: 100 сум')")
   dev.evaluate("[...document.querySelector('select[aria-label]').closest('section').querySelectorAll('button')].find(b=>b.textContent==='Изменить').click();document.querySelector('input[placeholder="+'"Сумма расхода (сум)"'+"]').value='150';[...document.querySelectorAll('button')].find(b=>b.textContent==='Подтвердить').click()")
   wait_for(lambda:dev.evaluate("document.body.innerText.includes('Остаток наличных: 850 сум') && document.body.innerText.includes('Расходы за период с учётом изменений: 150 сум')"))
   dev.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent==='Удалить расход').click()")
   wait_for(lambda:dev.evaluate("document.body.innerText.includes('Остаток наличных: 1000 сум') && document.body.innerText.includes('Расходы за период с учётом изменений: 0 сум')"))
   dev.evaluate("[...document.querySelector('select[aria-label="+'"Период истории кассы"'+"]').closest('section').querySelectorAll('button')].find(b=>b.textContent==='Закрыть').click()")
  data=json.loads((db/'db.json').read_text(encoding='utf8'));assert len(data['expenses'])==2 and all(e['cancelled'] and len(e['history'])==2 for e in data['expenses'])
  print('Cash expense create, edit, delete, totals and audit: mobile and desktop passed')
 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
