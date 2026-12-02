"""Capture inventory screens using isolated synthetic data."""
import base64,json,os,socket,subprocess,tempfile
from pathlib import Path
import httpx
from browser_devtools import DevTools,wait_for

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ['GV_SCREENSHOT_DIR'])
width=int(os.environ.get('GV_TEST_WIDTH','390'))
with tempfile.TemporaryDirectory(prefix='gv-inventory-visual-',ignore_cleanup_errors=True) as tmp:
    folder=Path(tmp);db=folder/'db';db.mkdir();profile=folder/'browser'
    names=['Монстера деликатесная','Фикус Бенджамина','Грунт универсальный 5 л','Кашпо керамическое белое','Удобрение для комнатных растений']
    products=[{'id':str(i),'name':name,'price':50000+i*5000,'cost':12000+i*1000,'stock':15+i,'sku':f'ART-{i}','barcode':f'200000000000{i}','cat':'Грунты'} for i,name in enumerate(names,1)]
    (db/'db.json').write_text(json.dumps({'products':products,'customers':[],'sales':[],'operations':{},'counter':1,'bonusPct':0},ensure_ascii=False),encoding='utf8')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env=os.environ.copy();env.update(DATA_DIR=str(db),HOST='127.0.0.1',PORT=str(port),ADMIN_PASSWORD='synthetic-only',GREENVILLE_EXPERIMENTAL_V3='1',TELEGRAM_ENABLED='0')
    server=subprocess.Popen(['node','server.js'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));browser=dev=None
    try:
        def ready():
            try:return httpx.get(base+'/api/health',timeout=1).status_code==200
            except httpx.HTTPError:return False
        wait_for(ready);httpx.post(base+'/api/login',json={'login':'admin','pass':'synthetic-only'})
        browser=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--remote-debugging-port=0','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',f'--user-data-dir={profile}',base+'/'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        active=profile/'DevToolsActivePort';wait_for(active.exists);debug=int(active.read_text().splitlines()[0]);pages=httpx.get(f'http://127.0.0.1:{debug}/json').json();dev=DevTools(next(p for p in pages if p['url'].startswith(base))['webSocketDebuggerUrl']);dev.call('Runtime.enable');dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':width<600})
        wait_for(lambda:dev.evaluate("document.readyState==='complete' && !!document.querySelector('#loginForm')"));dev.evaluate("new Promise(r=>setTimeout(r,600))");dev.evaluate("document.querySelector('#loginName').value='admin';document.querySelector('#loginPass').value='synthetic-only';document.querySelector('#loginForm').requestSubmit()")
        wait_for(lambda:dev.evaluate("typeof window.__gvExperimentalSync==='function' && CURRENT?.role==='admin'"));dev.evaluate("go('inventory')")
        wait_for(lambda:dev.evaluate("!!document.querySelector('#inventoryContent input[type=date]')"))
        dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Добавить поставщика').click()")
        dev.evaluate("{const v=[...document.querySelectorAll('#inventoryContent .panel input')];v[0].value='Цветочная база Ташкент';v[1].value='901112233';[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Сохранить и выбрать').click()}")
        wait_for(lambda:dev.evaluate("document.querySelector('#inventoryContent select')?.value.length>0"))
        for i in range(1,6):
            dev.evaluate("{const q=document.querySelector('#inventoryContent input[type=search]');q.value='ART-"+str(i)+"';q.dispatchEvent(new Event('input'));document.querySelector('.inventory-matches button').click()}")
        wait_for(lambda:dev.evaluate("document.querySelectorAll('.inventory-item').length===5"))
        dev.evaluate("{const rows=[...document.querySelectorAll('.inventory-item')];rows.forEach((r,i)=>{const q=r.querySelectorAll('input');q[0].value=10+i;q[0].dispatchEvent(new Event('input'));q[1].value=10000+i*1500;q[1].dispatchEvent(new Event('input'))})}")
        assert dev.evaluate('document.documentElement.scrollWidth<=innerWidth')
        OUT.mkdir(parents=True,exist_ok=True)
        def screenshot(name):
            dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':3600 if width<600 else 2200,'deviceScaleFactor':1,'mobile':width<600})
            dev.evaluate("document.querySelector('#view-inventory').scrollIntoView({block:'start'})")
            (OUT/f'{name}-{width}.png').write_bytes(base64.b64decode(dev.call('Page.captureScreenshot',{'captureBeyondViewport':True})['data']))
            dev.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':width<600})
        screenshot('receipt')
        dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='Оформить приход').click()")
        wait_for(lambda:dev.evaluate("DB.products.find(p=>p.id==='1')?.stock===26"))
        dev.evaluate("[...document.querySelectorAll('#inventoryContent button')].find(b=>b.textContent==='История приходов').click()")
        wait_for(lambda:dev.evaluate("!!document.querySelector('details.inventory-receipt')"));screenshot('history')
        dev.evaluate("document.querySelector('details.inventory-receipt').open=true")
        assert dev.evaluate("document.querySelectorAll('.inventory-detail-table tbody tr').length===5 && document.querySelector('.inventory-detail-table').innerText.includes('Монстера') && document.documentElement.scrollWidth<=innerWidth")
        screenshot('details')
        print(f'visual checks passed {width}')
    finally:
        if dev:dev.socket.close()
        if browser:browser.terminate();browser.wait(timeout=10)
        server.terminate();server.wait(timeout=10)
