"""Isolated inventory browser check."""
import base64,json,os,socket,subprocess,tempfile,uuid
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
  dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='\u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u043f\u043e\u0441\u0442\u0430\u0432\u0449\u0438\u043a\u0430').click()")
  dev.evaluate("{const v=[...document.querySelectorAll('#inventoryContent .panel input')];v[0].value='Synthetic supplier';v[1].value='123456';v[2].value='note';[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u0438 \u0432\u044b\u0431\u0440\u0430\u0442\u044c').click()}")
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent select')?.value.length>0"))
  dev.evaluate("{const s=document.querySelectorAll('#inventoryContent select')[1];s.value='Горшки и кашпо';s.dispatchEvent(new Event('change'));const q=document.querySelector('#inventoryContent input[type=search]');q.value='SKU';q.dispatchEvent(new Event('input'))}")
  assert not dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].some(b=>b.textContent.includes('12345670'))")
  dev.evaluate("{const s=document.querySelectorAll('#inventoryContent select')[1];s.value='Грунты';s.dispatchEvent(new Event('change'))}")
  assert dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].some(b=>b.textContent.includes('12345670'))")
  for query in ['Това','SKU','12345670']:
   dev.evaluate("{let s=document.querySelector('#inventoryContent input[type=search]');s.value="+json.dumps(query)+";s.dispatchEvent(new Event('input'))}")
   assert dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].some(b=>b.textContent.includes('SKU') && b.textContent.includes('12345670'))")
  dev.evaluate("{let s=document.querySelector('#inventoryContent input[type=search]');s.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))}")
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('SKU')"))
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('Черновик сохранён')"))
  dev.evaluate("window.__draftFetch=window.fetch;window.__dropDraft=true;window.fetch=async(...a)=>{const r=await window.__draftFetch(...a);if(window.__dropDraft && String(a[0]).includes('/inventory/draft') && a[1]?.method==='POST'){window.__dropDraft=false;throw Error('synthetic draft response lost')}return r}")
  dev.evaluate("{const l=[...document.querySelectorAll('#inventoryContent label')];let q=l.find(x=>x.textContent.startsWith('\u041a\u043e\u043b\u0438\u0447\u0435\u0441\u0442\u0432\u043e')).querySelector('input');q.value=2;q.dispatchEvent(new Event('input'));let p=l.find(x=>x.textContent.startsWith('\u0417\u0430\u043a\u0443\u043f\u043e\u0447\u043d\u0430\u044f \u0446\u0435\u043d\u0430')).querySelector('input');p.value=100;p.dispatchEvent(new Event('input'))}")
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('Нет связи')"))
  dev.evaluate("{let e=[...document.querySelectorAll('#inventoryContent label')].find(x=>x.textContent.startsWith('Дополнительные расходы')).querySelector('input');e.value='20';e.dispatchEvent(new Event('input'))}")
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('\u0427\u0435\u0440\u043d\u043e\u0432\u0438\u043a \u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d')"))
  dev.evaluate("window.fetch=window.__draftFetch")
  dev.call('Page.reload');wait_for(lambda:dev.evaluate("typeof CURRENT!=='undefined' && CURRENT?.role==='admin' && typeof window.__gvInventoryCall==='function' && typeof window.__gvExperimentalSync==='function'"));dev.evaluate("go('inventory')")
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('\u0417\u0430\u043a\u0443\u043f\u043e\u0447\u043d\u0430\u044f \u0446\u0435\u043d\u0430')"))
  assert dev.evaluate("[...document.querySelectorAll('#inventoryContent label')].find(x=>x.textContent.startsWith('\u041a\u043e\u043b\u0438\u0447\u0435\u0441\u0442\u0432\u043e')).querySelector('input').value==='2'")
  try:dev.call('Browser.close')
  except (OSError,AssertionError,RuntimeError):pass
  dev.socket.close();dev=None;browser.wait(timeout=10);active.unlink(missing_ok=True)
  browser=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  def debug_port():
   try:return int(active.read_text().splitlines()[0])
   except (OSError,ValueError,IndexError):return None
  wait_for(debug_port);pages=httpx.get(f'http://127.0.0.1:{debug_port()}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable');dev.call('Emulation.setDeviceMetricsOverride',{'width':int(os.environ.get('GV_TEST_WIDTH','390')),'height':844,'deviceScaleFactor':1,'mobile':int(os.environ.get('GV_TEST_WIDTH','390'))<500})
  wait_for(lambda:dev.evaluate("typeof CURRENT!=='undefined' && CURRENT?.role==='admin' && typeof window.__gvExperimentalSync==='function'"));dev.evaluate("go('inventory')")
  wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('Закупочная цена')"))
  assert dev.evaluate("[...document.querySelectorAll('#inventoryContent label')].find(x=>x.textContent.startsWith('Количество')).querySelector('input').value==='2'")
  dev.evaluate("window.__originalFetch=window.fetch;window.__dropReceive=true;window.fetch=async(...a)=>{const result=await window.__originalFetch(...a);if(window.__dropReceive && String(a[0]).includes('/inventory/receive')){window.__dropReceive=false;throw Error('synthetic lost response')}return result};[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Оформить приход').click()")
  wait_for(lambda:dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].some(b=>b.textContent==='Проверить операцию')"))
  dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Проверить операцию').click()")
  try:wait_for(lambda:dev.evaluate("DB.products.find(x=>x.id==='p')?.stock===6"))
  except AssertionError:
   print('debug',dev.evaluate("document.querySelector('#inventoryContent').innerText"));raise
  assert json.loads((db/'db.json').read_text(encoding='utf8'))['products'][0]['stock']==6
  assert len(json.loads((db/'db.json').read_text(encoding='utf8'))['inventoryReceipts'])==1
  assert not json.loads((db/'db.json').read_text(encoding='utf8')).get('inventoryDrafts',{})
  wait_for(lambda:dev.evaluate("!!document.querySelector('#inventoryContent select')"))
  dev.evaluate("{let s=document.querySelector('#inventoryContent select');s.selectedIndex=1;s.dispatchEvent(new Event('change'));[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Создать товар').click()}")
  dev.evaluate("{window.__fakeStream=document.createElement('canvas').captureStream();navigator.mediaDevices.getUserMedia=async()=>window.__fakeStream;HTMLMediaElement.prototype.play=()=>Promise.resolve();window.BarcodeDetector=class{async detect(){return [{rawValue:'ABC-128'}]}};const b=[...document.querySelectorAll('#inventoryContent .panel')].find(e=>e.querySelector('h3')?.textContent==='Новый товар');const v=b.querySelectorAll('input');v[0].value='New synthetic';v[1].value='NEW-SKU';v[3].value='200';v[4].value='75';v[5].value='3';[...b.querySelectorAll('button')].find(x=>x.textContent==='Сканировать штрихкод').click()}")
  wait_for(lambda:dev.evaluate("!document.querySelector('#scanOv') && [...document.querySelectorAll('#inventoryContent .panel')].find(e=>e.querySelector('h3')?.textContent==='Новый товар').querySelectorAll('input')[2].value==='ABC-128'"))
  dev.evaluate("{const b=[...document.querySelectorAll('#inventoryContent .panel')].find(e=>e.querySelector('h3')?.textContent==='Новый товар');[...b.querySelectorAll('button')].find(x=>x.textContent==='Сохранить товар').click()}")
  wait_for(lambda:dev.evaluate("DB.products.some(p=>p.name==='New synthetic') && document.querySelector('#inventoryContent').textContent.includes('New synthetic')"))
  assert dev.evaluate("DB.products.find(p=>p.name==='New synthetic').stock===0")
  assert dev.evaluate("document.querySelector('#inventoryContent').innerText.includes('Текущий остаток: 0') && document.querySelector('#inventoryContent').innerText.includes('Новый остаток: 3')")
  assert dev.evaluate("document.documentElement.scrollWidth <= innerWidth")
  if os.environ.get('GV_SCREENSHOT_DIR'):
   out=Path(os.environ['GV_SCREENSHOT_DIR']);out.mkdir(parents=True,exist_ok=True)
   (out/('receipt-'+os.environ.get('GV_TEST_WIDTH','390')+'.png')).write_bytes(base64.b64decode(dev.call('Page.captureScreenshot',{'captureBeyondViewport':True})['data']))
  dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Оформить приход').click()")
  wait_for(lambda:dev.evaluate("DB.products.find(p=>p.name==='New synthetic')?.stock===3"))
  dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='История приходов').click()")
  assert dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('New synthetic') && document.querySelector('#inventoryContent').textContent.includes('Synthetic supplier')")
  assert dev.evaluate("!!document.querySelector('#inventoryContent details.inventory-receipt:not([open])') && document.documentElement.scrollWidth <= innerWidth")
  if os.environ.get('GV_SCREENSHOT_DIR'):
   (out/('history-'+os.environ.get('GV_TEST_WIDTH','390')+'.png')).write_bytes(base64.b64decode(dev.call('Page.captureScreenshot',{'captureBeyondViewport':True})['data']))
  dev.evaluate("{const r=[...document.querySelectorAll('#inventoryContent details.inventory-receipt')].find(x=>x.textContent.includes('New synthetic'));[...r.querySelectorAll('button')].find(b=>b.textContent==='Исправить').click();const l=[...document.querySelectorAll('#inventoryContent label')].find(x=>x.textContent.includes('New synthetic · количество'));l.querySelector('input').value='2';[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Сохранить исправление').click()}")
  wait_for(lambda:dev.evaluate("DB.products.find(p=>p.name==='New synthetic')?.stock===2"))
  wait_for(lambda:dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].some(b=>b.textContent==='История приходов')"))
  dev.evaluate("window.confirm=()=>true;[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='История приходов').click();const r=[...document.querySelectorAll('#inventoryContent details.inventory-receipt')].find(x=>x.textContent.includes('New synthetic'));[...r.querySelectorAll('button')].find(b=>b.textContent==='Отменить приход').click()")
  wait_for(lambda:dev.evaluate("DB.products.find(p=>p.name==='New synthetic')?.stock===0"))
  wait_for(lambda:dev.evaluate("!!document.querySelector('#inventoryContent input[type=date]')"))
  dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='История приходов').click()")
  assert dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('Отменён')")
  dev.evaluate("{const s=document.querySelector('#inventoryContent select');s.value='today';s.dispatchEvent(new Event('change'))}")
  assert dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('Synthetic supplier')")
  dev.evaluate("{const s=document.querySelector('#inventoryContent select');s.value='yesterday';s.dispatchEvent(new Event('change'))}")
  assert dev.evaluate("!document.querySelector('#inventoryContent').textContent.includes('Synthetic supplier')")
  dev.evaluate("{const s=document.querySelector('#inventoryContent select');s.value='week';s.dispatchEvent(new Event('change'))}")
  assert dev.evaluate("document.querySelector('#inventoryContent').textContent.includes('Synthetic supplier')")
  dev.evaluate("{const s=document.querySelector('#inventoryContent select');s.value='custom';s.dispatchEvent(new Event('change'));const a=document.querySelectorAll('#inventoryContent input[type=date]');a[0].value='2000-01-01';a[0].dispatchEvent(new Event('change'));a[1].value='2000-01-02';a[1].dispatchEvent(new Event('change'))}")
  assert dev.evaluate("!document.querySelector('#inventoryContent').textContent.includes('Synthetic supplier')")
  dev.evaluate("go('suppliers')")
  wait_for(lambda:dev.evaluate("document.querySelector('#suppliersContent').textContent.includes('Synthetic supplier')"))
  dev.evaluate("[...document.querySelectorAll('#suppliersContent button')].find(b=>b.textContent==='История закупок').click()")
  assert dev.evaluate("document.querySelector('#suppliersContent').innerText.includes('№1')")
  print('Supplier and stock receipt via browser: passed')

 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
