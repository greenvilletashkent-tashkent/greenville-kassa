"""Isolated Chrome test for visible mobile reports and closed debts."""
import json,os,socket,subprocess,tempfile
from pathlib import Path
import httpx
from browser_devtools import DevTools,wait_for
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='gv-mobile-report-',ignore_cleanup_errors=True) as tmp:
 root=Path(tmp);db=root/'db';db.mkdir();profile=root/'browser'
 sale={'id':'1001','operationId':'synthetic-sale','revision':1,'financialRevision':1,'date':'2026-01-01T08:00:00Z','paid':True,'total':100,'subtotal':100,'discountTotal':0,'cost':40,'profit':60,'items':[{'id':'p','name':'Товар','qty':1,'price':100,'cost':40}],'cashier':'Test','byId':'u1','customerId':'c','payments':{'cash':50,'terminal':0,'owner_card':0,'debt':50},'debtOutstanding':50,'debtPayments':[]}
 (db/'db.json').write_text(json.dumps({'products':[{'id':'p','name':'Товар','price':100,'cost':40,'stock':4,'sku':'SKU','cat':'Грунты'}],'customers':[{'id':'c','name':'Тестовый покупатель','phone':'123','visits':0,'spent':0,'bonus':0}],'sales':[sale],'operations':{},'counter':1002,'bonusPct':0}),encoding='utf8')
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 base=f'http://127.0.0.1:{port}';env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',GREENVILLE_EXPERIMENTAL_V3='1',TELEGRAM_ENABLED='0')
 server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));browser=None;dev=None
 try:
  def ready():
   try:return httpx.get(base+'/api/health',timeout=1).status_code==200
   except httpx.HTTPError:return False
  wait_for(ready);httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'})
  browser=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable');dev.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
  wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"));dev.evaluate("new Promise(r=>setTimeout(r,600))")
  dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalSync==='function' && CURRENT?.role==='admin'"))
  dev.evaluate("window.__errors=[];window.addEventListener('error',e=>window.__errors.push(e.message));window.addEventListener('unhandledrejection',e=>window.__errors.push(String(e.reason)));window.__fetch=window.fetch;window.fetch=async(...a)=>{if(String(a[0]).includes('scope=full'))await new Promise(r=>setTimeout(r,700));return window.__fetch(...a)};document.querySelector('#mobileReports').click()")
  assert dev.evaluate("(()=>{let e=document.querySelector('#view-reports'),s=document.querySelector('#reportLoadState');return e.classList.contains('active')&&getComputedStyle(e).display!=='none'&&!s.hidden&&s.textContent.includes('Загружаем')&&document.querySelector('#reportContent').hidden})()")
  wait_for(lambda:dev.evaluate("!document.querySelector('#reportContent').hidden && document.querySelector('#repStats').textContent.includes('Выручка')"))
  for width in [320,360,390,430,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':width<500});dev.evaluate("applyRole()")
   assert dev.evaluate("(()=>{let e=document.querySelector('#view-reports'),s=document.querySelector('#repStats');return getComputedStyle(e).display!=='none' && s.getBoundingClientRect().width>0 && s.textContent.includes('Валовая прибыль')})()"),width
  dev.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True});dev.evaluate("applyRole();go('pos');window.fetch=async(...a)=>{if(String(a[0]).includes('scope=full'))throw Error('synthetic offline');return window.__fetch(...a)};document.querySelector('#mobileReports').click()")
  wait_for(lambda:dev.evaluate("!document.querySelector('#reportLoadState').hidden && document.querySelector('#reportLoadState').textContent.includes('Не удалось')"))
  assert dev.evaluate("document.querySelector('#reportContent').hidden && getComputedStyle(document.querySelector('#view-reports')).display!=='none'")
  dev.evaluate("window.fetch=window.__fetch;document.querySelector('#reportLoadState button').click()")
  wait_for(lambda:dev.evaluate("document.querySelector('#reportLoadState').hidden && !document.querySelector('#reportContent').hidden"))
  dev.evaluate("go('pos');document.querySelector('#mobileDebt').click()")
  wait_for(lambda:dev.evaluate("[...document.querySelectorAll('section')].some(s=>s.querySelector('h2')?.textContent==='Долги' && s.querySelector('article'))"))
  dev.evaluate("window.fetch=async(...a)=>{if(String(a[0]).includes('/api/experimental/debts'))throw Error('synthetic offline after payment');return window.__fetch(...a)}")
  dev.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent==='Принять платёж').click()")
  dev.evaluate("{const d=[...document.querySelectorAll('section')].find(s=>s.querySelector('input[placeholder=\"Сумма в сумах\"]'));d.querySelector('input').value='50';[...d.querySelectorAll('button')].find(b=>b.textContent==='Сохранить платёж').click()}")
  wait_for(lambda:json.loads((db/'db.json').read_text(encoding='utf8'))['sales'][0]['debtOutstanding']==0)
  wait_for(lambda:dev.evaluate("(()=>{let s=[...document.querySelectorAll('section')].find(s=>s.querySelector('h2')?.textContent==='Долги');return s && !s.querySelector('article') && s.textContent.includes('Активных долгов нет')})()"))
  assert dev.evaluate("document.body.textContent.includes('Платёж подтверждён. История обновится')")
  dev.evaluate("window.fetch=window.__fetch;[...document.querySelectorAll('section')].find(s=>s.querySelector('h2')?.textContent==='Долги').querySelector('button:last-child').click();document.querySelector('#mobileDebt').click()")
  wait_for(lambda:dev.evaluate("[...document.querySelectorAll('section')].some(s=>s.querySelector('h2')?.textContent==='Долги' && s.textContent.includes('Активных долгов нет'))"))
  dev.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent==='История долгов').click()")
  assert dev.evaluate("(()=>{let s=[...document.querySelectorAll('section')].find(s=>s.querySelector('h2')?.textContent==='Долги');return !!s.querySelector('article') && s.textContent.includes('Погашен')})()")
  assert dev.evaluate("window.__errors.length===0"),dev.evaluate("JSON.stringify(window.__errors)")
  print('Visible reports, loading, failure/retry and paid-debt history passed.')
 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
