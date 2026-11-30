'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),{spawn}=require('node:child_process');
function hashPass(value){let h1=0x811c9dc5,h2=0x01000193;for(const c of 'gv:'+value){h1^=c.charCodeAt(0);h1=(h1*16777619)>>>0;h2=((h2+c.charCodeAt(0))*31+(h1>>>8))>>>0}return h1.toString(36)+h2.toString(36)}
test('phone login normalizes saved and submitted numbers for both roles without changing accounts',async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'gv-phone-auth-')),staff=[{id:'a',login:'admin',name:'Admin',role:'admin',active:true,pass:hashPass('test-admin')},{id:'s',login:'771234567',name:'Cashier',role:'cashier',active:true,pass:hashPass('test-cashier')},{id:'t',login:'+998 90 123 45 67',name:'Cashier 2',role:'cashier',active:true,pass:hashPass('test-cashier')}];
 fs.writeFileSync(path.join(dir,'staff.json'),JSON.stringify({staff}));fs.writeFileSync(path.join(dir,'db.json'),JSON.stringify({products:[],sales:[],customers:[],counter:1001}));
 const sock=net.createServer();await new Promise(r=>sock.listen(0,'127.0.0.1',r));const port=sock.address().port;await new Promise(r=>sock.close(r));
 const proc=spawn(process.execPath,['server.js'],{cwd:path.join(__dirname,'..'),env:{...process.env,DATA_DIR:dir,HOST:'127.0.0.1',PORT:String(port),TELEGRAM_ENABLED:'0'},windowsHide:true,stdio:'ignore'}),base='http://127.0.0.1:'+port;
 try{
  let ready=false;for(let i=0;i<100;i++){try{if((await fetch(base+'/api/health')).ok){ready=true;break}}catch{}await new Promise(r=>setTimeout(r,50))}assert.ok(ready);
  const login=async(user,pass)=>{const r=await fetch(base+'/api/login',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({login:user,pass})});return {status:r.status,body:await r.json()}};
  assert.equal((await login('admin','test-admin')).body.role,'admin');
  for(const format of ['771234567','998771234567','+998771234567','+998 77 123 45 67']){const r=await login(format,'test-cashier');assert.equal(r.status,200,format);assert.equal(r.body.id,'s');assert.equal(r.body.role,'cashier');}
  for(const format of ['901234567','998901234567','+998 90 123 45 67']){const r=await login(format,'test-cashier');assert.equal(r.status,200,format);assert.equal(r.body.id,'t');}
  assert.equal((await login('998771234567','incorrect')).status,401);assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir,'staff.json'))).staff,staff);
 }finally{proc.kill();await new Promise(r=>proc.once('exit',r));fs.rmSync(dir,{recursive:true,force:true});}
});
