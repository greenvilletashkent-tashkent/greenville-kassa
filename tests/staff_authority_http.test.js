'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),{spawn}=require('node:child_process');
function hash(v){let a=0x811c9dc5,b=0x01000193;for(const c of 'gv:'+v){a^=c.charCodeAt(0);a=(a*16777619)>>>0;b=((b+c.charCodeAt(0))*31+(a>>>8))>>>0}return a.toString(36)+b.toString(36)}
test('staff changes persist across restart, reject stale writes, and protect original accounts',async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'gv-staff-')),staff=[{id:'a',login:'admin',name:'Admin',role:'admin',active:true,pass:hash('admin-test')}];fs.writeFileSync(path.join(dir,'staff.json'),JSON.stringify({staff}));fs.writeFileSync(path.join(dir,'db.json'),JSON.stringify({products:[],sales:[{id:'old-sale',byId:'c'}],customers:[]}));
 const sock=net.createServer();await new Promise(r=>sock.listen(0,'127.0.0.1',r));const port=sock.address().port;await new Promise(r=>sock.close(r));const base='http://127.0.0.1:'+port;let proc;
 async function start(){proc=spawn(process.execPath,['server.js'],{cwd:path.join(__dirname,'..'),env:{...process.env,DATA_DIR:dir,HOST:'127.0.0.1',PORT:String(port),TELEGRAM_ENABLED:'0'},windowsHide:true,stdio:'ignore'});for(let i=0;i<100;i++){try{if((await fetch(base+'/api/health')).ok)return}catch{}await new Promise(r=>setTimeout(r,50))}throw Error('server did not start')}
 async function stop(){if(proc&&proc.exitCode===null){proc.kill();await new Promise(r=>proc.once('exit',r))}}
 async function call(route,method,body,token){const r=await fetch(base+route,{method,headers:{'content-type':'application/json',...(token?{authorization:'Bearer '+token}:{})},body:body?JSON.stringify(body):undefined});return {status:r.status,body:await r.json()}}
 try{await start();let a=await call('/api/login','POST',{login:'admin',pass:'admin-test'});assert.equal(a.status,200);const token=a.body.token;
 const before=(await call('/api/staff','GET',null,token)).body.staff,newStaff=[...before,{id:'c',login:'771234567',name:'Cashier',role:'cashier',active:true,pass:hash('cashier-test')}];
 assert.equal((await call('/api/staff','PUT',{staff:newStaff},token)).status,409);
 const saved=await call('/api/staff','PUT',{staff:newStaff,expected:before},token);assert.equal(saved.status,200);assert.equal(saved.body.records[1].id,'c');
 assert.equal((await call('/api/staff','PUT',{staff:before,expected:before},token)).status,409);
 assert.equal((await call('/api/staff','PUT',{staff:before,expected:saved.body.records},token)).status,409);
 const cashier=await call('/api/login','POST',{login:'+998 77 123 45 67',pass:'cashier-test'});assert.equal(cashier.status,200);
 assert.equal((await call('/api/staff','GET',null,cashier.body.token)).status,403);
 assert.equal((await call('/api/staff','PUT',{staff:newStaff,expected:saved.body.records},cashier.body.token)).status,403);
 assert.equal((await call('/api/experimental/self-password','POST',{password:'cashier-new'},cashier.body.token)).status,200);
 assert.equal((await call('/api/login','POST',{login:'771234567',pass:'cashier-new'})).status,200);
 assert.equal(JSON.parse(fs.readFileSync(path.join(dir,'db.json'))).sales[0].byId,'c');
 await stop();await start();a=await call('/api/login','POST',{login:'admin',pass:'admin-test'});assert.equal(a.status,200);const restored=(await call('/api/staff','GET',null,a.body.token)).body.staff;assert.equal(restored.length,2);assert.equal(restored[1].pass,hash('cashier-new'));
 const update=structuredClone(restored);update[1].active=false;assert.equal((await call('/api/staff','PUT',{staff:update,expected:restored},a.body.token)).status,200);assert.equal((await call('/api/login','POST',{login:'771234567',pass:'cashier-new'})).status,403);
 }finally{await stop();fs.rmSync(dir,{recursive:true,force:true})}
});
