"""Isolated browser test for cloud drafts. No production services are used."""
import json, os, socket, subprocess, tempfile
from pathlib import Path
import httpx
from browser_devtools import DevTools, wait_for

ROOT=Path(__file__).resolve().parents[1]
CHROME=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
with tempfile.TemporaryDirectory(prefix='gv-draft-test-',ignore_cleanup_errors=True) as tmp:
    root=Path(tmp); db=root/'db';db.mkdir(); profile=root/'browser'
    (db/'db.json').write_text(json.dumps({'products':[{'id':'p1','name':'Тестовый товар','sku':'TEST','barcode':'123','price':10000,'cost':4000,'stock':10,'cat':'Тест','emoji':'🌱'}],'customers':[],'sales':[],'counter':1001,'bonusPct':5}),encoding='utf8')
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',GREENVILLE_EXPERIMENTAL_V3='1')
    server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    browser=None;dev=None
    def state():return json.loads((db/'db.json').read_text(encoding='utf8'))
    def launch(width,mobile):
        global browser,dev
        active=profile/'DevToolsActivePort'
        if active.exists():active.unlink()
        browser=subprocess.Popen([CHROME,'--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        wait_for(active.exists); debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json()
        dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable');dev.call('Page.enable')
        dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':mobile})
        wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"))
    try:
        def ready():
            try:return httpx.get(base+'/api/health',timeout=1).status_code==200
            except httpx.HTTPError:return False
        wait_for(ready);httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'})
        launch(390,True)
        dev.evaluate("new Promise(resolve=>setTimeout(resolve,600))")
        dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
        try:wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalCheckout==='function' && DB.products.some(p=>p.id==='p1')"))
        except AssertionError:
            print(dev.evaluate("JSON.stringify({current:CURRENT,cloud:window.cloudInfo&&window.cloudInfo(),pending:window.__gvCloudVerificationPending,checkout:typeof window.__gvExperimentalCheckout,products:DB.products.length,login:document.querySelector('#loginScreen').innerText.slice(0,200)})"));raise
        dev.evaluate("{let s=document.querySelector('#posSearch');s.value='Тест';s.dispatchEvent(new Event('input',{bubbles:true}))}")
        wait_for(lambda:dev.evaluate("!!document.querySelector('#matchList .m-row')"));dev.evaluate("document.querySelector('#matchList .m-row').click()")
        wait_for(lambda:len(state().get('drafts',{}))==1)
        dev.evaluate("addService(SERVICES[0].key);let i=document.querySelector('[data-sprice]');i.value='2000';i.dispatchEvent(new Event('input',{bubbles:true}));cartDiscountSum=1000;renderCart()")
        wait_for(lambda:len(next(iter(state()['drafts'].values()))['items'])==2 and next(iter(state()['drafts'].values()))['items'][1]['price']==2000 and next(iter(state()['drafts'].values()))['discount']==1000)
        assert state()['products'][0]['stock']==10 and not state()['sales']
        dev.call('Page.reload',{'ignoreCache':True})
        wait_for(lambda:dev.evaluate("typeof cart!=='undefined' && cart.length===2 && cart[0].id==='p1' && cart[1].isService && cart[1].price===2000 && cartDiscountSum===1000"))
        dev.socket.close();browser.terminate();browser.wait(timeout=10);browser=None;dev=None
        launch(1440,False)
        dev.evaluate("new Promise(resolve=>setTimeout(resolve,600))")
        if dev.evaluate("!document.querySelector('#loginScreen').hidden"):
            dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
        wait_for(lambda:dev.evaluate("typeof cart!=='undefined' && cart.length===2 && cart[0].id==='p1' && cart[1].price===2000 && cartDiscountSum===1000"))
        dev.evaluate("document.querySelector('#btnClearCart').click()")
        wait_for(lambda:not state().get('drafts'))
        assert state()['products'][0]['stock']==10 and not state()['sales']
        print('Mobile add/reload and desktop browser restart/cancel: passed')
        dev.evaluate("addToCart('p1')")
        wait_for(lambda:bool(state().get('drafts')))
        dev.call('Network.enable');dev.call('Network.emulateNetworkConditions',{'offline':True,'latency':0,'downloadThroughput':0,'uploadThroughput':0})
        dev.evaluate("changeQty('p1',1);cartDiscountSum=1000;renderCart();document.querySelector('#btnCheckout').click();[...document.querySelectorAll('#gvPaymentDialog button')].find(b=>b.textContent==='Подтвердить продажу')?.click()")
        dev.evaluate("new Promise(resolve=>setTimeout(resolve,500))")
        assert not state()['sales'] and state()['products'][0]['stock']==10
        dev.call('Network.emulateNetworkConditions',{'offline':False,'latency':0,'downloadThroughput':-1,'uploadThroughput':-1})
        dev.evaluate("window.cloudTick()")
        wait_for(lambda:next(iter(state()['drafts'].values()))['items'][0]['qty']==2)
        assert next(iter(state()['drafts'].values()))['discount']==1000
        dev.call('Page.reload',{'ignoreCache':True})
        wait_for(lambda:dev.evaluate("typeof cart!=='undefined' && cart.length===1 && cart[0].qty===2 && cartDiscountSum===1000 && typeof window.__gvExperimentalCheckout==='function'"))
        dev.evaluate("document.querySelector('#btnCheckout').click();[...document.querySelectorAll('#gvPaymentDialog button')].find(b=>b.textContent==='Подтвердить продажу')?.click()")
        wait_for(lambda:len(state()['sales'])==1)
        assert state()['products'][0]['stock']==8 and not state().get('drafts')
        dev.call('Page.reload',{'ignoreCache':True})
        wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalCheckout==='function' && cart.length===0"))
        assert len(state()['sales'])==1
        print('Offline edits, blocked sale, reconnect, checkout and no duplicate: passed')
        assert dev.evaluate("DB.sales.every(s=>s.paid===false) && !performance.getEntriesByType('resource').some(e=>e.name.includes('/api/experimental/state?scope=full'))")
        dev.evaluate("go('reports')")
        wait_for(lambda:dev.evaluate("document.querySelector('#view-reports').classList.contains('active') && document.querySelector('#repStats').textContent.includes('19')"))
        dev.evaluate("go('history')")
        wait_for(lambda:dev.evaluate("DB.sales.length===1 && document.querySelector('#view-history').classList.contains('active')"))
        dev.evaluate("window.confirm=()=>true;showReceipt(DB.sales[0]);setSaleDeleted(DB.sales[0].id,true)")
        wait_for(lambda:state()['sales'][0].get('deleted') is True)
        wait_for(lambda:dev.evaluate("document.querySelector('#rcptState').textContent.includes('УДАЛЁН')"))
        assert dev.evaluate("window.greenvillePaymentReporting.activeRevenueEvents(DB.sales).events.length===0")
        assert state()['products'][0]['stock']==10
        dev.evaluate("go('reports')")
        wait_for(lambda:dev.evaluate("document.querySelector('#view-reports').classList.contains('active') && document.querySelector('#chartTotal').textContent.includes('0')"))
        print('Receipt status and report update immediately after cancellation: passed')
    finally:
        if dev:
            try:dev.socket.close()
            except Exception:pass
        if browser:browser.terminate();browser.wait(timeout=10)
        server.terminate();server.wait(timeout=10)
