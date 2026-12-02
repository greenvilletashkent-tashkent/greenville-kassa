'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),crypto=require('node:crypto'),{spawn}=require('node:child_process');
function hash(v){let a=0x811c9dc5,b=0x01000193;for(const c of 'gv:'+v){a^=c.charCodeAt(0);a=(a*16777619)>>>0;b=((b+c.charCodeAt(0))*31+(a>>>8))>>>0}return a.toString(36)+b.toString(36)}
test('inventory API protects access and persists one receipt across restart',async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'gv-inventory-')),staff=[{id:'a',login:'admin',name:'Admin',role:'admin',active:true,pass:hash('test-admin')},{id:'c',login:'cashier',name:'Cashier',role:'cashier',active:true,pass:hash('test-cashier')}];
 fs.writeFileSync(path.join(dir,'staff.json'),JSON.stringify({staff}));fs.writeFileSync(path.join(dir,'db.json'),JSON.stringify({products:[{id:'p',name:'Product',stock:5,cost:100,price:200,barcode:'123'}],sales:[{id:'prior',paid:true,total:20,cost:10,profit:10,items:[{id:'p',qty:1,price:20,cost:10}]}],customers:[],cashRegister:{openingBalance:1000,openedAt:'2026-01-01T00:00:00Z'},expenses:[],operations:{}}));
 const sock=net.createServer();await new Promise(r=>sock.listen(0,'127.0.0.1',r));const port=sock.address().port;await new Promise(r=>sock.close(r));let proc;const base='http://127.0.0.1:'+port;
 const start=async()=>{proc=spawn(process.execPath,['server.js'],{cwd:path.join(__dirname,'..'),env:{...process.env,DATA_DIR:dir,HOST:'127.0.0.1',PORT:String(port),TELEGRAM_ENABLED:'0'},windowsHide:true,stdio:'ignore'});for(let i=0;i<100;i++){try{if((await fetch(base+'/api/health')).ok)return}catch{}await new Promise(r=>setTimeout(r,50))}throw Error('server did not start')};
 const stop=async()=>{if(proc&&proc.exitCode===null){proc.kill();await new Promise(r=>proc.once('exit',r))}};
 const call=async(url,method,body,token)=>{const r=await fetch(base+url,{method,headers:{'content-type':'application/json',...(token?{authorization:'Bearer '+token}:{})},body:body?JSON.stringify(body):undefined});return {status:r.status,body:await r.json()}};
 try{
  await start();let admin=(await call('/api/login','POST',{login:'admin',pass:'test-admin'})).body.token;const cashier=(await call('/api/login','POST',{login:'cashier',pass:'test-cashier'})).body.token;const prefix='/api/experimental/inventory/';
  for(const route of ['suppliers','receipts','draft'])assert.equal((await call(prefix+route,'GET',null,cashier)).status,403);
  for(const route of ['draft','receive','cancel','amend'])assert.equal((await call(prefix+route,'POST',{operation:{}},cashier)).status,403);
  const product={operationId:crypto.randomUUID(),cashierId:'a',kind:'product_save',revision:0,product:{id:'new',name:'New',sku:'sku-new',barcode:'123',price:300,cost:null,stock:0}};
  assert.equal((await call(prefix+'product','POST',{receipt:product},cashier)).status,403);assert.equal((await call(prefix+'product','POST',{receipt:product},admin)).status,409);
  assert.equal((await call(prefix+'product','POST',{receipt:{...product,product:{...product.product,id:'p',barcode:'new-code'}}},admin)).status,409);
  product.product.barcode='456';assert.equal((await call(prefix+'product','POST',{receipt:{...product,product:{...product.product,stock:1}}},admin)).status,400);
  assert.equal((await call(prefix+'product','POST',{receipt:product},admin)).status,200);assert.equal((await call(prefix+'product','POST',{receipt:product},admin)).body.duplicate,true);
  const supplier={operationId:crypto.randomUUID(),kind:'supplier',revision:0,supplier:{id:'s',name:'Supplier',phone:'',note:''}};
  assert.equal((await call(prefix+'supplier','POST',{operation:supplier},cashier)).status,403);assert.equal((await call(prefix+'supplier','POST',{operation:supplier},admin)).status,200);
  const data={date:'2026-12-01',supplierId:'s',items:[{productId:'p',quantity:5,price:200,expectedStock:5,expectedCost:100,expectedRevision:0}],extra:0},draftId=crypto.randomUUID();
  assert.equal((await call(prefix+'draft','POST',{expectedRevision:0,draft:{id:draftId,data}},admin)).status,200);
  const draftDb=JSON.parse(fs.readFileSync(path.join(dir,'db.json')));assert.equal(draftDb.products[0].stock,5);assert.equal(draftDb.products[0].cost,100);
  const op={operationId:crypto.randomUUID(),kind:'inventory_receive',draftId,draftRevision:1,...data};
  const first=await call(prefix+'receive','POST',{operation:op},admin),again=await call(prefix+'receive','POST',{operation:op},admin);assert.equal(first.status,200);assert.equal(again.body.duplicate,true);
  assert.equal((await call(prefix+'receive','POST',{operation:{...op,operationId:crypto.randomUUID()}},admin)).status,409);
  assert.equal((await call(prefix+'receive','POST',{operation:{...op,extra:1}},admin)).status,409);
  const db=JSON.parse(fs.readFileSync(path.join(dir,'db.json')));assert.equal(db.products[0].stock,10);assert.equal(db.products[0].cost,150);assert.equal(db.inventoryReceipts.length,1);assert.equal(db.inventoryDrafts.a,undefined);assert.equal(db.sales[0].items[0].cost,10);assert.equal(db.sales[0].profit,10);assert.equal(db.cashRegister.openingBalance,1000);assert.deepEqual(db.expenses,[]);
  const visible=await call('/api/experimental/state?scope=pos','GET',null,cashier);assert.equal(JSON.stringify(visible.body).includes('lastPurchasePrice'),false);
  await stop();await start();admin=(await call('/api/login','POST',{login:'admin',pass:'test-admin'})).body.token;assert.equal((await call(prefix+'receipts','GET',null,admin)).body.receipts.length,1);
 }finally{await stop();fs.rmSync(dir,{recursive:true,force:true})}
});
