"""Local admin/cashier catalogue and mobile geometry checks; synthetic data only."""
import json,os,socket,subprocess,tempfile
from pathlib import Path
import httpx
from browser_devtools import DevTools,wait_for
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='gv-catalog-roles-',ignore_cleanup_errors=True) as tmp:
 root=Path(tmp);db=root/'db';db.mkdir();profile=root/'browser'
 (db/'db.json').write_text(json.dumps({'products':[{'id':'p','name':'Очень длинное название редкого растения для зимнего сада','sku':'LONG-123','barcode':'987654321','price':45000,'cost':22222,'stock':7,'cat':'Грунты','emoji':'🌱'}],'customers':[],'sales':[],'counter':1001,'bonusPct':0}),encoding='utf8')
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 base=f'http://127.0.0.1:{port}';env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',GREENVILLE_EXPERIMENTAL_V3='1')
 server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));browser=None;dev=None
 try:
  def ready():
   try:return httpx.get(base+'/api/health',timeout=1).status_code==200
   except httpx.HTTPError:return False
  wait_for(ready);auth=httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'}).json();headers={'Authorization':'Bearer '+auth['token']}
  browser=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable')
  wait_for(lambda:dev.evaluate("document.readyState==='complete' && typeof hashPass==='function'"))
  staff=httpx.get(base+'/api/staff',headers=headers).json()['staff'];expected=staff.copy();staff.append({'id':'employee','login':'employee','name':'Employee','role':'cashier','active':True,'pass':dev.evaluate("hashPass('synthetic-only')")});assert httpx.put(base+'/api/staff',headers=headers,json={'staff':staff,'expected':expected}).status_code==200
  dev.evaluate("new Promise(r=>setTimeout(r,600))");dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalSync==='function' && DB.products.some(p=>p.id==='p')"))
  for width in [320,360,390,430]:
   for height in [800,480]:
    dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':True})
    dev.evaluate("{applyRole();go('pos');let s=document.querySelector('#posSearch');s.value='длинное';s.focus();s.dispatchEvent(new Event('input',{bubbles:true}))}")
    wait_for(lambda:dev.evaluate("!!document.querySelector('#matchList .m-row')"))
    geom=dev.evaluate("""(()=>{const n=document.querySelector('.m-name'),r=document.querySelector('.m-right'),a=n.getBoundingClientRect(),b=r.getBoundingClientRect();return {a:a.toJSON(),b:b.toJSON(),line:parseFloat(getComputedStyle(n).lineHeight),price:r.textContent}})()""")
    assert geom['a']['right']<=geom['b']['left']+1 and geom['a']['height']<=geom['line']*2+1 and geom['a']['height']>geom['line']*1.5 and '45' in geom['price'] and '7' in geom['price'],(width,height,geom)
   dev.evaluate("document.querySelector('#mobileProducts').click()")
   assert dev.evaluate("document.querySelector('#view-products').classList.contains('active')")
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':800,'deviceScaleFactor':1,'mobile':width<500});dev.evaluate("applyRole();go('products')")
   for q in ['длинное','LONG-123','987654321']:
    dev.evaluate("document.querySelector('#invSearch').value="+json.dumps(q)+";renderInventory()")
    assert dev.evaluate("document.querySelector('#invBody').innerText.includes('45') && document.querySelector('#invBody').innerText.includes('7')"),q
  dev.evaluate("document.querySelector('#invSearch').value='';renderInventory();document.querySelector('#btnAddProduct').click();document.querySelector('#f-name').value='Новый';document.querySelector('#f-price').value='500';document.querySelector('#f-cost').value='200';document.querySelector('#f-sku').value='NEW-1';document.querySelector('#f-barcode').value='111222';document.querySelector('#formSave').click()")
  wait_for(lambda:any(p.get('sku')=='NEW-1' for p in json.loads((db/'db.json').read_text(encoding='utf8'))['products']))
  dev.evaluate("document.querySelector('[data-edit=\"p\"]').click();document.querySelector('#f-name').value='Обновлённый';document.querySelector('#f-cat').selectedIndex=1;document.querySelector('#f-price').value='51000';document.querySelector('#f-cost').value='23000';document.querySelector('#f-sku').value='EDIT-1';document.querySelector('#f-barcode').value='333444';document.querySelector('#formSave').click()")
  wait_for(lambda:json.loads((db/'db.json').read_text(encoding='utf8'))['products'][0]['name']=='Обновлённый')
  edited=json.loads((db/'db.json').read_text(encoding='utf8'))['products'][0];assert edited['cat']!='Грунты' and edited['sku']=='EDIT-1' and edited['barcode']=='333444' and edited['price']==51000 and edited['cost']==23000
  dev.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':800,'deviceScaleFactor':1,'mobile':True});dev.evaluate("applyRole();go('products');document.querySelector('#btnAddProduct').click();document.querySelector('#f-name').value='Мобильный';document.querySelector('#f-price').value='700';document.querySelector('#f-cost').value='300';document.querySelector('#f-sku').value='MOBILE-1';document.querySelector('#f-barcode').value='555666';document.querySelector('#formSave').click()")
  wait_for(lambda:any(p.get('sku')=='MOBILE-1' for p in json.loads((db/'db.json').read_text(encoding='utf8'))['products']))
  wait_for(lambda:dev.evaluate("DB.products.some(p=>p.sku==='MOBILE-1')"))
  dev.evaluate("{let id=DB.products.find(p=>p.sku==='MOBILE-1').id;document.querySelector('[data-edit=\"'+id+'\"]').click();document.querySelector('#f-name').value='Мобильный изменён';document.querySelector('#f-price').value='800';document.querySelector('#f-cost').value='350';document.querySelector('#formSave').click()}")
  wait_for(lambda:any(p.get('name')=='Мобильный изменён' and p.get('cost')==350 for p in json.loads((db/'db.json').read_text(encoding='utf8'))['products']))
  dev.evaluate("logout();document.querySelector('#loginName').value='employee';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
  wait_for(lambda:dev.evaluate("CURRENT && CURRENT.role==='cashier' && typeof window.__gvExperimentalSync==='function' && DB.products.some(p=>p.name==='Обновлённый')"))
  assert dev.evaluate("DB.sales.every(s=>s.paid===false) && performance.getEntriesByType('resource').filter(e=>e.name.includes('/api/experimental/state')).every(e=>e.name.includes('scope=pos'))")
  for width in [390,1440]:
   dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':800,'deviceScaleFactor':1,'mobile':width<500});dev.evaluate("applyRole();go('products');document.querySelector('#invSearch').value='333444';renderInventory()")
   assert dev.evaluate("document.querySelector('#invBody').innerText.includes('Обновлённый') && !document.querySelector('#invBody').innerText.includes('23000') && !document.querySelector('#invBody [data-edit]') && !document.querySelector('#btnAddProduct').offsetParent")
   assert dev.evaluate("!JSON.stringify(DB).includes('23000')")
   assert dev.evaluate("(()=>{closeModals();openProductForm('p');go('reports');let before=URL.createObjectURL,calls=0;URL.createObjectURL=()=>{calls++;return ''};try{exportCSV();document.querySelector('#btnBackupSave').click();return document.querySelector('#modalForm').hidden&&!document.querySelector('#view-reports').classList.contains('active')&&calls===0}finally{URL.createObjectURL=before}})()")
   if width==390:
    assert dev.evaluate("(()=>{let cells=[...document.querySelectorAll('#invBody tr:first-child td')],price=cells[2].getBoundingClientRect(),stock=cells[3].getBoundingClientRect();return price.width>0&&stock.width>0&&price.right<=innerWidth&&stock.right<=innerWidth&&price.right<=stock.left+1})()")
  print('Admin/cashier catalogue, search, product writes and four mobile widths: passed')
 finally:
  if dev:dev.socket.close()
  if browser:browser.terminate();browser.wait(timeout=10)
  server.terminate();server.wait(timeout=10)
