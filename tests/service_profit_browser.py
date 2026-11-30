"""Browser report checks with synthetic data on an isolated local server."""
import json, os, socket, subprocess, tempfile
from pathlib import Path
import httpx
from browser_devtools import DevTools, wait_for

ROOT=Path(__file__).resolve().parents[1]
CHROME=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
with tempfile.TemporaryDirectory(prefix='gv-service-report-',ignore_cleanup_errors=True) as tmp:
    root=Path(tmp);db=root/'db';db.mkdir();profile=root/'browser'
    (db/'db.json').write_text(json.dumps({'products':[],'customers':[],'sales':[],'counter':1001,'bonusPct':5}),encoding='utf8')
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',GREENVILLE_EXPERIMENTAL_V3='1')
    server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));browser=None;dev=None
    try:
        def ready():
            try:return httpx.get(base+'/api/health',timeout=1).status_code==200
            except httpx.HTTPError:return False
        wait_for(ready);httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'})
        browser=subprocess.Popen([CHROME,'--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json()
        dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable')
        wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"));dev.evaluate("new Promise(r=>setTimeout(r,600))")
        dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
        wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalSync==='function' && CURRENT && CURRENT.role==='admin'"))
        for width,mobile in [(390,True),(1440,False)]:
            dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':mobile})
            dev.evaluate("applyRole();go('reports')");wait_for(lambda:dev.evaluate("document.querySelector('#view-reports').classList.contains('active') && !document.querySelector('#reportContent').hidden"))
            dev.evaluate("""(()=>{const date=new Date().toISOString();DB.sales=[{id:'synthetic',date,paid:true,total:170,cost:null,profit:null,subtotal:200,discountTotal:30,cashier:'Test',items:[{id:'p',name:'Товар',qty:1,price:100,cost:40},{id:'svc',name:'Услуга',qty:1,price:100,isService:true}]}];reportPeriod='today';renderReports();})()""")
            assert dev.evaluate("[...document.querySelectorAll('#repStats .stat')].find(x=>x.textContent.includes('Валовая прибыль')).textContent.includes('130')")
            assert dev.evaluate("document.querySelector('#catReport').textContent.includes('маржа 100%')")
            for period in ['week','month','custom']:
                dev.evaluate("{reportPeriod="+json.dumps(period)+";let k=window.greenvillePaymentReporting.dayKey(new Date());document.querySelector('#reportFrom').value=k;document.querySelector('#reportTo').value=k;renderReports()}")
                assert dev.evaluate("[...document.querySelectorAll('#repStats .stat')].find(x=>x.textContent.includes('Валовая прибыль')).textContent.includes('130')"),period
            dev.evaluate("DB.sales[0].items[0].cost=null;renderReports()")
            assert dev.evaluate("[...document.querySelectorAll('#repStats .stat')].find(x=>x.textContent.includes('Валовая прибыль')).textContent.includes('Неизвестна')")
        print('Mobile and desktop report periods, service profit and unknown goods cost: passed')
    finally:
        if dev:dev.socket.close()
        if browser:browser.terminate();browser.wait(timeout=10)
        server.terminate();server.wait(timeout=10)
