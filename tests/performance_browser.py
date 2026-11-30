"""Synthetic local benchmark. No production traffic or data."""
import json,os,socket,subprocess,tempfile,time
from pathlib import Path
import httpx
from browser_devtools import DevTools,wait_for
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='gv-perf-',ignore_cleanup_errors=True) as tmp:
 root=Path(tmp);db=root/'db';db.mkdir();profile=root/'browser'
 products=[{'id':'p'+str(i),'name':'Тестовый товар номер '+str(i),'sku':'SKU'+str(i),'barcode':'88000'+str(i),'price':1000,'cost':500,'stock':100,'cat':'Грунты','emoji':'🌱'} for i in range(2000)]
 count=int(os.environ.get('GV_BENCH_SALES','2000'));role=os.environ.get('GV_BENCH_ROLE','admin')
 sales=[{'id':str(i+1001),'operationId':'historic-'+str(i),'date':'2025-01-01T08:00:00Z','paid':True,'total':1000,'subtotal':1000,'cost':500,'profit':500,'cashier':'Test','byId':'employee' if role=='cashier' else 'u1','items':[{'id':'p1','name':'Товар','qty':1,'price':1000,'cost':500}]} for i in range(count)]
 (db/'db.json').write_text(json.dumps({'products':products,'sales':sales,'customers':[],'counter':count+1001,'bonusPct':0}),encoding='utf8')
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 base=f'http://127.0.0.1:{port}';env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',GREENVILLE_EXPERIMENTAL_V3='1')
 server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));browser=None;dev=None
 try:
  def ready():
   try:return httpx.get(base+'/api/health',timeout=1).status_code==200
   except httpx.HTTPError:return False
  wait_for(ready);admin=httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'}).json()
  browser=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable');dev.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
  wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"));load=dev.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd")
  if role=='cashier':
   headers={'Authorization':'Bearer '+admin['token']};staff=httpx.get(base+'/api/staff',headers=headers).json()['staff'];expected=staff.copy();staff.append({'id':'employee','login':'employee','name':'Employee','role':'cashier','active':True,'pass':dev.evaluate("hashPass('synthetic-only')")});assert httpx.put(base+'/api/staff',headers=headers,json={'staff':staff,'expected':expected}).status_code==200
  dev.evaluate("new Promise(r=>setTimeout(r,600))");start=time.perf_counter();dev.evaluate("document.querySelector('#loginName').value="+json.dumps('employee' if role=='cashier' else 'admin')+";document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalSync==='function' && DB.products.length===2000 && !window.__gvCloudVerificationPending"));login=(time.perf_counter()-start)*1000
  metrics=dev.evaluate("""(async()=>{const ms=fn=>{let t=performance.now();fn();return performance.now()-t};const asyncms=async fn=>{let t=performance.now();await fn();return performance.now()-t};
   const search=ms(()=>{document.querySelector('#posSearch').value='sku1999';renderProductGrid()});
   const add=ms(()=>addToCart('p1999'));
   const draft=await asyncms(()=>window.__gvDraftSync());
   const catalog=ms(()=>go('products'));
   const reports=CURRENT.role==='admin'?ms(()=>{reportPeriod='all';go('reports')}):null;
   const debts=await asyncms(()=>window.__gvOpenDebts());document.querySelectorAll('section').forEach(s=>{if(s.querySelector('h2')?.textContent==='Долги')s.parentElement.remove()});
   const sync=await asyncms(()=>window.__gvExperimentalSync());
   const checkout=await asyncms(()=>window.__gvExperimentalCheckout({payments:{cash:1000,terminal:0,owner_card:0,debt:0},customer:null}));
   return {search,add,draft,catalog,reports,debts,sync,checkout};})()""")
  print(json.dumps({'role':role,'sales':count,'load':round(load,1),'login':round(login,1),**{k:round(v,1) if v is not None else None for k,v in metrics.items()}},ensure_ascii=False))
  assert dev.evaluate("(()=>{go('products');document.querySelector('#invSearch').value='';renderInventory();let n=document.querySelectorAll('#invBody tr').length;document.querySelector('#invNext').click();return n===100&&document.querySelector('#invPageLabel').textContent==='2 / 20'&&document.querySelector('#invBody').textContent.includes('номер 100')})()")
  assert dev.evaluate("(()=>{document.querySelector('#invSearch').value='SKU1999';renderInventory();return document.querySelector('#invBody').textContent.includes('SKU1999')})()")
 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
