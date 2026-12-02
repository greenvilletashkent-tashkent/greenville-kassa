'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),crypto=require('node:crypto'),cp=require('node:child_process');
function hash(v){let a=0x811c9dc5,b=0x01000193;for(const c of 'gv:'+v){a^=c.charCodeAt(0);a=(a*16777619)>>>0;b=((b+c.charCodeAt(0))*31+(a>>>8))>>>0}return a.toString(36)+b.toString(36)}
test('code rollback preserves inventory documents and subsequent sales on an isolated database',async()=>{
 const root=path.resolve(__dirname,'..'),tmp=fs.mkdtempSync(path.join(os.tmpdir(),'gv-inventory-rollback-')),old=path.join(tmp,'old'),data=path.join(tmp,'data');fs.mkdirSync(old);fs.mkdirSync(data);
 const archive=path.join(tmp,'old.tar');fs.writeFileSync(archive,cp.execFileSync('git',['-c','safe.directory='+root.replace(/\\/g,'/'),'archive','--format=tar','8067181'],{cwd:root,maxBuffer:30*1024*1024}));cp.execFileSync('tar',['-xf',archive,'-C',old]);
 fs.writeFileSync(path.join(data,'db.json'),JSON.stringify({products:[{id:'p',name:'Synthetic',stock:5,cost:100,price:200}],sales:[],customers:[],operations:{},counter:1001}));fs.writeFileSync(path.join(data,'staff.json'),JSON.stringify({staff:[{id:'a',login:'admin',name:'Synthetic',role:'admin',active:true,pass:hash('synthetic-only')}]}));
 const sock=net.createServer();await new Promise(r=>sock.listen(0,'127.0.0.1',r));const port=sock.address().port;await new Promise(r=>sock.close(r));const base='http://127.0.0.1:'+port;let proc;
 const start=async app=>{proc=cp.spawn(process.execPath,['server.js'],{cwd:app,env:{...process.env,DATA_DIR:data,HOST:'127.0.0.1',PORT:String(port),TELEGRAM_ENABLED:'0'},windowsHide:true,stdio:'ignore'});for(let i=0;i<100;i++){try{if((await fetch(base+'/api/health')).ok)return}catch{}await new Promise(r=>setTimeout(r,50))}throw Error('server unavailable')};
 const stop=async()=>{if(proc&&proc.exitCode===null){proc.kill();await new Promise(r=>proc.once('exit',r))}};
 const call=async(route,method,body,token)=>{const r=await fetch(base+route,{method,headers:{'content-type':'application/json',...(token?{authorization:'Bearer '+token}:{})},body:body?JSON.stringify(body):undefined});const j=await r.json();assert.equal(r.status,200,route);return j};
 const login=async()=> (await call('/api/login','POST',{login:'admin',pass:'synthetic-only'})).token;
 try{
  await start(root);let token=await login(),supplier={operationId:crypto.randomUUID(),kind:'supplier',revision:0,supplier:{id:'s',name:'Supplier',phone:'',note:'',archived:false}};
  await call('/api/experimental/inventory/supplier','POST',{operation:supplier},token);
  const draftId=crypto.randomUUID(),receiptData={date:'2026-12-01',supplierId:'s',items:[{productId:'p',quantity:2,price:200,expectedStock:5,expectedCost:100,expectedRevision:0}],extra:0};
  await call('/api/experimental/inventory/draft','POST',{expectedRevision:0,draft:{id:draftId,data:receiptData}},token);
  await call('/api/experimental/inventory/receive','POST',{operation:{operationId:crypto.randomUUID(),kind:'inventory_receive',draftId,draftRevision:1,...receiptData}},token);await stop();
  await start(old);token=await login();const sale={operationId:crypto.randomUUID(),cashierId:'a',items:[{productId:'p',quantity:1,price:200}],discount:0,total:200,payments:{cash:200,terminal:0,owner_card:0,debt:0}};
  await call('/api/experimental/receipt','POST',{receipt:sale},token);await stop();
  await start(root);const db=JSON.parse(fs.readFileSync(path.join(data,'db.json')));assert.equal(db.inventoryReceipts.length,1);assert.equal(db.suppliers.length,1);assert.equal(db.products[0].stock,6);assert.equal(db.sales.length,1);assert.equal(db.sales[0].operationId,sale.operationId);
 }finally{await stop();fs.rmSync(tmp,{recursive:true,force:true})}
});
