"""Isolated browser cash history filter checks."""
import json,os,socket,subprocess,tempfile,uuid
from pathlib import Path
import httpx
from browser_devtools import DevTools,wait_for
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='gv-mobile-report-',ignore_cleanup_errors=True) as tmp:
 root=Path(tmp);db=root/'db';db.mkdir();profile=root/'browser'
 sale={'id':'1001','operationId':'synthetic-sale','revision':1,'financialRevision':1,'date':'2026-01-01T08:00:00Z','paid':True,'total':100,'subtotal':100,'discountTotal':0,'cost':40,'profit':60,'items':[{'id':'p','name':'Товар','qty':1,'price':100,'cost':40}],'cashier':'Test','byId':'employee-id','customerId':'c','payments':{'cash':50,'terminal':0,'owner_card':0,'debt':50},'debtOutstanding':50,'debtPayments':[]}
 (db/'db.json').write_text(json.dumps({'products':[{'id':'p','name':'Товар','price':100,'cost':40,'stock':4,'sku':'SKU','barcode':'12345670','cat':'Грунты'}],'customers':[{'id':'c','name':'Тестовый покупатель','phone':'123','visits':0,'spent':0,'bonus':0}],'sales':[sale,{**sale,'id':'2002','byId':'other','cashier':'Other'}],'operations':{},'counter':1002,'bonusPct':0}),encoding='utf8')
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
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':width<500})
   dev.evaluate("""window.__cashTest={opened:true,balance:500,movements:[{at:new Date().toISOString(),purpose:'TODAY',amount:100},{at:new Date(Date.now()-86400000).toISOString(),purpose:'YESTERDAY',amount:30},{at:new Date(Date.now()-15*86400000).toISOString(),purpose:'OLD-DEPOSIT',amount:40}],expenses:[]};window.greenvilleCashDialog(async()=>window.__cashTest,async()=>{},true)""")
   wait_for(lambda:dev.evaluate("!!document.querySelector('select[aria-label=\"Период истории кассы\"]')"))
   assert dev.evaluate("document.body.innerText.includes('OLD-DEPOSIT') && ![...document.querySelectorAll('button')].some(b=>b.textContent.includes('Внести наличные'))")
   dev.evaluate("{let s=document.querySelector('select[aria-label=\"Период истории кассы\"]');s.value='today';s.dispatchEvent(new Event('change'))}")
   assert dev.evaluate("document.body.innerText.includes('TODAY') && !document.body.innerText.includes('OLD-DEPOSIT') && document.body.innerText.includes('500')")
   dev.evaluate("{let s=document.querySelector('select[aria-label=\"Период истории кассы\"]');s.value='yesterday';s.dispatchEvent(new Event('change'))}")
   assert dev.evaluate("document.body.innerText.includes('YESTERDAY') && !document.body.innerText.includes('OLD-DEPOSIT')")
   dev.evaluate("{let s=document.querySelector('select[aria-label=\"Период истории кассы\"]');s.value='week';s.dispatchEvent(new Event('change'))}")
   assert dev.evaluate("document.body.innerText.includes('TODAY') && document.body.innerText.includes('YESTERDAY') && !document.body.innerText.includes('OLD-DEPOSIT')")
   dev.evaluate("{let s=document.querySelector('select[aria-label=\"Период истории кассы\"]');s.value='custom';s.dispatchEvent(new Event('change'));let d=greenvillePaymentReporting.dayKey(new Date(Date.now()-15*86400000));let a=document.querySelector('input[aria-label=\"С даты\"]');a.value=d;a.dispatchEvent(new Event('change'));let b=document.querySelector('input[aria-label=\"По дату\"]');b.value=d;b.dispatchEvent(new Event('change'))}")
   assert dev.evaluate("document.body.innerText.includes('OLD-DEPOSIT') && !document.body.innerText.includes('TODAY') && document.body.innerText.includes('500')")
   dev.evaluate("[...document.querySelector('select[aria-label]').closest('section').querySelectorAll('button')].find(b=>b.textContent==='Закрыть').click()")
  dev.evaluate("window.greenvilleCashDialog(async()=>window.__cashTest,async()=>{},false)")
  assert dev.evaluate("!document.querySelector('select[aria-label=\"Период истории кассы\"]')")
  print('Cash history filters and admin restriction: passed')

 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
