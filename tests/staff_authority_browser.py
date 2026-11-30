"""Isolated browser staff authority checks."""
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
  dev.evaluate("STAFF.push({id:'recover-one',login:'new-synthetic',name:'Synthetic one',role:'cashier',active:true,pass:hashPass('old-pass')});localStorage.setItem('greenville_pos_auth',JSON.stringify({staff:STAFF}));go('staff')")
  wait_for(lambda:dev.evaluate("document.querySelector('#view-staff').classList.contains('active')"))
  assert dev.evaluate("!document.querySelector('#staffBody').textContent.includes('Synthetic one') && JSON.parse(localStorage.getItem('greenville_staff_recovery_v1')).some(x=>x.id==='recover-one')")
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':width<500});dev.evaluate("applyRole()")
   assert dev.evaluate("getComputedStyle(document.querySelector('#view-staff')).display!=='none'")
  dev.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True});dev.evaluate("applyRole()")
  dev.evaluate("document.querySelector('#btnAddStaff').click();document.querySelector('#f-sname').value='New Synthetic';document.querySelector('#f-slogin').value='new-synthetic';document.querySelector('#f-spass').value='cashier-pass';document.querySelector('#formSave').click()")
  try:wait_for(lambda:any(u.get('login')=='new-synthetic' and u.get('id')=='recover-one' for u in json.loads((db/'staff.json').read_text(encoding='utf8'))['staff']))
  except AssertionError:
   print('state',dev.evaluate("({error:document.querySelector('#f-stafferr')?.textContent,hidden:document.querySelector('#modalForm').hidden,button:document.querySelector('#formSave').disabled})"));raise
  wait_for(lambda:dev.evaluate("document.querySelector('#staffBody').textContent.includes('New Synthetic')"))
  dev.call('Emulation.setDeviceMetricsOverride',{'width':1440,'height':844,'deviceScaleFactor':1,'mobile':False});dev.evaluate("applyRole()")
  dev.evaluate("{let u=STAFF.find(x=>x.login==='new-synthetic');document.querySelector('[data-staff-edit=\"'+u.id+'\"]').click();document.querySelector('#f-sname').value='Edited Synthetic';document.querySelector('#f-spass').value='new-cashier-pass';document.querySelector('#formSave').click()}")
  wait_for(lambda:any(u.get('name')=='Edited Synthetic' for u in json.loads((db/'staff.json').read_text(encoding='utf8'))['staff']))
  wait_for(lambda:dev.evaluate("document.querySelector('#staffBody').textContent.includes('Edited Synthetic')"))
  assert httpx.post(base+'/api/login',json={'login':'new-synthetic','pass':'new-cashier-pass'}).status_code==200
  dev.evaluate("window.__realFetch=window.fetch;window.fetch=(url,opt)=>String(url).includes('/api/staff')&&opt?.method==='PUT'?Promise.resolve(new Response(JSON.stringify({ok:false,msg:'Synthetic disk failure'}),{status:503,headers:{'content-type':'application/json'}})):window.__realFetch(url,opt);document.querySelector('#btnAddStaff').click();document.querySelector('#f-sname').value='Failed Synthetic';document.querySelector('#f-slogin').value='failed-synthetic';document.querySelector('#f-spass').value='test-pass';document.querySelector('#formSave').click()")
  wait_for(lambda:dev.evaluate("document.querySelector('#f-stafferr')?.textContent.includes('Synthetic disk failure')"))
  assert dev.evaluate("!document.querySelector('#modalForm').hidden && !STAFF.some(x=>x.login==='failed-synthetic')")
  assert all(u.get('login')!='failed-synthetic' for u in json.loads((db/'staff.json').read_text(encoding='utf8'))['staff'])
  dev.evaluate("window.fetch=window.__realFetch;closeModals()")
  print('Staff server source, stale-record preservation and confirmed creation: passed')

 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
