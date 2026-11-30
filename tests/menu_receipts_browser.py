"""Isolated Chrome checks for menu, receipts, roles and the product scanner."""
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
   dev.evaluate("applyRole();document.querySelector('#menuBtn').click()")
   assert dev.evaluate("getComputedStyle(document.querySelector('#menuBtn')).display!=='none' && document.querySelector('#sidebar').classList.contains('open')")
   dev.evaluate("document.querySelector('[data-view=history]').click()")
   wait_for(lambda:dev.evaluate("document.querySelector('#view-history').classList.contains('active')"))
   assert dev.evaluate("!document.querySelector('#sidebar').classList.contains('open') && document.querySelector('#histBody').textContent.includes('1001')")
   dev.evaluate("document.querySelector('#histSearch').value='missing';document.querySelector('#histSearch').dispatchEvent(new Event('input'))")
   assert dev.evaluate("!document.querySelector('#histBody').textContent.includes('1001')")
   dev.evaluate("document.querySelector('#histSearch').value='';document.querySelector('#histSearch').dispatchEvent(new Event('input'));go('pos')")
  dev.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
  for view in ['products','reports','customers','shifts','staff','settings']:
   dev.evaluate("applyRole();go('"+view+"')")
   wait_for(lambda:dev.evaluate("document.querySelector('#view-"+view+"').classList.contains('active') && getComputedStyle(document.querySelector('#view-"+view+"')).display!=='none'"))
  dev.evaluate("go('history')")
  wait_for(lambda:dev.evaluate("document.querySelector('#view-history').classList.contains('active') && !!document.querySelector('[data-view-sale]')"))
  dev.evaluate("document.querySelector('[data-view-sale]').click()")
  assert dev.evaluate("document.querySelector('#btnEditSale').hidden && document.querySelector('#rcptLines').textContent.includes('100')")
  dev.evaluate("closeModals();window.confirm=()=>true;document.querySelector('[data-del-sale]').click()")
  wait_for(lambda:json.loads((db/'db.json').read_text(encoding='utf8'))['sales'][0].get('deleted') is True)
  wait_for(lambda:dev.evaluate("!!document.querySelector('#histBody .pill.out')"))
  after=json.loads((db/'db.json').read_text(encoding='utf8'))
  assert after['products'][0]['stock']==5 and after['sales'][0]['debtOutstanding']==0 and len(after['sales'])==2
  assert dev.evaluate("greenvillePaymentReporting.activeRevenueEvents(DB.sales).events.every(s=>String(s.id)!=='1001')")
  dev.evaluate("go('pos')")
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':width<500})
   dev.evaluate("applyRole();go('products');openProductForm();window.__scanCode='12345670';window.__fakeStream=document.createElement('canvas').captureStream();navigator.mediaDevices.getUserMedia=async()=>window.__fakeStream;window.__origPlay=window.__origPlay||HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=()=>Promise.resolve();window.BarcodeDetector=class{async detect(){return [{rawValue:window.__scanCode}]}};document.querySelector('#btnScanProduct').click()")
   wait_for(lambda:dev.evaluate("!document.querySelector('#scanOv') && document.querySelector('#f-barcode').value==='12345670'"))
   assert dev.evaluate("!document.querySelector('#f-barcode-warning').hidden && !document.querySelector('#modalForm').hidden")
   dev.evaluate("closeModals();openProductForm('p');document.querySelector('#f-barcode').value='12345670';document.querySelector('#f-barcode').dispatchEvent(new Event('input'));window.__fakeStream=document.createElement('canvas').captureStream();window.__scanCode='ABC-128';document.querySelector('#btnScanProduct').click()")
   wait_for(lambda:dev.evaluate("!document.querySelector('#scanOv') && document.querySelector('#f-barcode').value==='ABC-128'"))
   assert dev.evaluate("document.querySelector('#f-barcode-warning').hidden && !document.querySelector('#modalForm').hidden")
   dev.evaluate("closeModals();openProductForm();navigator.mediaDevices.getUserMedia=async()=>{throw Error('denied')};document.querySelector('#btnScanProduct').click()")
   wait_for(lambda:dev.evaluate("document.querySelector('#scanOv .scan-tip')?.textContent.includes('\u0434\u043e\u0441\u0442\u0443\u043f')"))
   dev.evaluate("document.querySelector('#scanOv .scan-x').click();closeModals();go('pos')")
  dev.evaluate("""(()=>{HTMLMediaElement.prototype.play=window.__origPlay;window.BarcodeDetector=undefined;const bits='00000000000000000000101000101101011110111101011011101010100111011100101000100101110010100000000000000000000';const c=document.createElement('canvas');c.width=bits.length*4;c.height=180;const ctx=c.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);ctx.fillStyle='black';for(let i=0;i<bits.length;i++)if(bits[i]==='1')ctx.fillRect(i*4,0,4,180);window.__canvas=c;window.__videoStream=c.captureStream(10);navigator.mediaDevices.getUserMedia=async()=>window.__videoStream;openProductForm();document.querySelector('#btnScanProduct').click()})()""")
  wait_for(lambda:dev.evaluate("!document.querySelector('#scanOv') && document.querySelector('#f-barcode').value==='96385074'"))
  dev.evaluate("document.querySelector('#f-name').value='Scanned product';document.querySelector('#f-price').value='300';document.querySelector('#f-cost').value='100';document.querySelector('#f-sku').value='SCAN-1';document.querySelector('#formSave').click()")
  wait_for(lambda:any(p.get('sku')=='SCAN-1' and p.get('barcode')=='96385074' for p in json.loads((db/'db.json').read_text(encoding='utf8'))['products']))
  dev.evaluate("openProductForm('p');window.__videoStream=window.__canvas.captureStream(10);window.BarcodeDetector=class{async detect(){return [{rawValue:'updated-128'}]}};document.querySelector('#btnScanProduct').click()")
  wait_for(lambda:dev.evaluate("!document.querySelector('#scanOv') && document.querySelector('#f-barcode').value==='updated-128'"))
  dev.evaluate("document.querySelector('#formSave').click()")
  wait_for(lambda:any(p.get('id')=='p' and p.get('barcode')=='updated-128' for p in json.loads((db/'db.json').read_text(encoding='utf8'))['products']))
  admin=httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'}).json();headers={'Authorization':'Bearer '+admin['token']}
  staff=httpx.get(base+'/api/staff',headers=headers).json()['staff'];expected=staff.copy();staff.append({'id':'employee-id','login':'employee','name':'Test','role':'cashier','active':True,'pass':dev.evaluate("hashPass('synthetic-only')")})
  assert httpx.put(base+'/api/staff',headers=headers,json={'staff':staff,'expected':expected}).status_code==200
  dev.evaluate("logout()")
  dev.call('Page.reload')
  wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"))
  dev.evaluate("new Promise(r=>setTimeout(r,600))")
  dev.evaluate("document.querySelector('#loginName').value='employee';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("CURRENT && CURRENT.role==='cashier' && typeof window.__gvLoadHistory==='function'"))
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':width<500});dev.evaluate("applyRole();go('pos');document.querySelector('#menuBtn').click()")
   assert dev.evaluate("[...document.querySelectorAll('.nav-item')].filter(x=>!x.hidden).map(x=>x.dataset.view).join(',')==='pos,history'")
   dev.evaluate("document.querySelector('[data-view=history]').click()")
   wait_for(lambda:dev.evaluate("document.querySelector('#view-history').classList.contains('active') && document.querySelector('#histBody').textContent.includes('1001')"))
   assert dev.evaluate("!document.querySelector('[data-del-sale]') && !document.querySelector('#histBody').textContent.includes('2002')")
  cashier=httpx.post(base+'/api/login',json={'login':'employee','pass':'synthetic-only'}).json();ch={'Authorization':'Bearer '+cashier['token']}
  for path in ['/api/experimental/cash','/api/experimental/expenses','/api/experimental/debts']:
   assert httpx.get(base+path,headers=ch).status_code==403,path
  data=httpx.get(base+'/api/experimental/state?scope=full',headers=ch).json()
  assert 'cost' not in json.dumps(data).lower() and 'profit' not in json.dumps(data).lower()
  assert [str(x['id']) for x in data['db']['sales']]==['1001']
  assert httpx.get(base+'/api/data',headers=ch).status_code==403
  for route,body in [('/api/experimental/receipt-change',{'kind':'void','saleId':'1001','revision':2,'financialRevision':2}),('/api/experimental/product-save',{'kind':'product_save'}),('/api/experimental/refund',{'kind':'refund','saleId':'1001'})]:
   body.update(operationId=str(uuid.uuid4()),cashierId=cashier['id'])
   reply=httpx.post(base+route,headers=ch,json={'receipt':body})
   assert not reply.json().get('ok'),(route,reply.status_code)

  print('Admin and cashier menu, receipts, permissions and search: passed')

 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
