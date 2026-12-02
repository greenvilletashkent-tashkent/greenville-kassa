"""Isolated draft concurrency check."""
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
  active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable');dev.call('Emulation.setDeviceMetricsOverride',{'width':int(os.environ.get('GV_TEST_WIDTH','390')),'height':844,'deviceScaleFactor':1,'mobile':int(os.environ.get('GV_TEST_WIDTH','390'))<500})
  wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"));dev.evaluate("new Promise(r=>setTimeout(r,600))")
  dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalSync==='function' && CURRENT?.role==='admin'"))
  dev.evaluate("go('inventory')")
  wait_for(lambda:dev.evaluate("!!document.querySelector('#inventoryContent input[type=date]')"))
  created=dev.call('Target.createTarget',{'url':base+'/'})['targetId']
  def second_page():
   return next((p for p in httpx.get(f'http://127.0.0.1:{debug}/json').json() if p.get('id')==created and p.get('webSocketDebuggerUrl')),None)
  wait_for(second_page);other=DevTools(second_page()['webSocketDebuggerUrl']);other.call('Runtime.enable')
  try:
   wait_for(lambda:other.evaluate("typeof CURRENT!=='undefined' && CURRENT?.role==='admin' && typeof window.__gvExperimentalSync==='function'"));other.evaluate("go('inventory')")
   wait_for(lambda:other.evaluate("!!document.querySelector('#inventoryContent input[type=date]')"))
   for browser_dev in [dev,other]:
    browser_dev.call('Network.enable');browser_dev.call('Network.emulateNetworkConditions',{'offline':True,'latency':0,'downloadThroughput':0,'uploadThroughput':0})
   dev.evaluate("{let d=document.querySelector('#inventoryContent input[type=date]');d.value='2026-01-10';d.dispatchEvent(new Event('change'))}")
   other.evaluate("{let d=document.querySelector('#inventoryContent input[type=date]');d.value='2026-01-20';d.dispatchEvent(new Event('change'))}")
   assert dev.evaluate("Object.keys(localStorage).filter(k=>k.includes('greenville_inventory_draft_v1')).some(k=>localStorage.getItem(k).includes('2026-01-10'))")
   assert dev.evaluate("Object.keys(localStorage).filter(k=>k.includes('greenville_inventory_draft_v1')).some(k=>localStorage.getItem(k).includes('2026-01-20'))")
   dev.call('Network.emulateNetworkConditions',{'offline':False,'latency':0,'downloadThroughput':-1,'uploadThroughput':-1});dev.evaluate("go('inventory')")
   wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('2026-01-20')"))
   dev.evaluate("window.confirm=()=>true;[...document.querySelectorAll('#inventoryContent article')].find(e=>e.textContent.includes('2026-01-20')).querySelector('button').click()")
   wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent input[type=date]')?.value==='2026-01-20'"))
   assert dev.evaluate("Object.keys(localStorage).filter(k=>k.includes(':conflict:')).some(k=>localStorage.getItem(k).includes('2026-01-20'))")
   print('Both offline drafts retained; conflict copy restored without deletion')
  finally:other.socket.close()

 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
