'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),{spawn}=require('node:child_process');
test('admin backup restores synthetic database and users to isolated server',async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'gv-backup-local-')),source=path.join(dir,'source'),restored=path.join(dir,'restore');fs.mkdirSync(source);fs.mkdirSync(restored);
 const db={products:[{id:'p',name:'Тест',stock:4,price:100,cost:30}],sales:[{id:'1',total:100}],customers:[],counter:1002,cashRegister:{openingBalance:50,openedAt:'2026-01-01T00:00:00Z'}};
 fs.writeFileSync(path.join(source,'db.json'),JSON.stringify(db));let proc;
 async function start(folder){const reserve=net.createServer();await new Promise(r=>reserve.listen(0,'127.0.0.1',r));const port=reserve.address().port;await new Promise(r=>reserve.close(r));const base='http://127.0.0.1:'+port;
  proc=spawn(process.execPath,['server.js'],{cwd:path.join(__dirname,'..'),env:{...process.env,DATA_DIR:folder,HOST:'127.0.0.1',PORT:String(port),ADMIN_PASSWORD:'synthetic-only',GREENVILLE_EXPERIMENTAL_V3:'1',TELEGRAM_ENABLED:'0'},windowsHide:true,stdio:'ignore'});
  for(let i=0;i<100;i++){try{if((await fetch(base+'/api/health')).ok)return base}catch{}await new Promise(r=>setTimeout(r,50))}throw Error('server unavailable');}
 async function stop(){if(proc && proc.exitCode===null){proc.kill();await new Promise(r=>proc.once('exit',r));}proc=null;}
 async function login(base){const r=await fetch(base+'/api/login',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({login:'admin',pass:'synthetic-only'})});assert.equal(r.status,200);return (await r.json()).token;}
 try{let base=await start(source),token=await login(base);const res=await fetch(base+'/api/backup',{headers:{authorization:'Bearer '+token}});assert.equal(res.status,200);const backup=await res.json();assert.deepEqual(backup.db,db);await stop();
  fs.writeFileSync(path.join(restored,'db.json'),JSON.stringify(backup.db));fs.writeFileSync(path.join(restored,'staff.json'),JSON.stringify(backup.auth));base=await start(restored);token=await login(base);
  const copy=await (await fetch(base+'/api/backup',{headers:{authorization:'Bearer '+token}})).json();assert.deepEqual(copy.db,db);assert.deepEqual(copy.auth,backup.auth);
 }finally{await stop();fs.rmSync(dir,{recursive:true,force:true});}
});
