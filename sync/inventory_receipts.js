'use strict';
const crypto=require('crypto');
const {receiptHash}=require('./receipt_ledger');
const uuid=x=>typeof x==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(x);
const number=x=>Number.isSafeInteger(x)&&x>=0;
function admin(actor){if(!actor?.id||actor.role!=='admin')throw Error('forbidden');}
function execute(state,op,persist,actor,apply){
  admin(actor);if(!uuid(op?.operationId))throw Error('invalid operation id');
  const hash=receiptHash(op),previous=(state.operations||{})[op.operationId];
  if(previous){if(previous.hash!==hash||previous.actorId!==actor.id)throw Error('operation id conflict');return {state,duplicate:true,id:previous.id};}
  const next=structuredClone(state);next.operations=next.operations||{};const id=apply(next);
  next.operations[op.operationId]={hash,actorId:actor.id,id,kind:op.kind};
  if(persist(next)===false)throw Error('persistence failed');return {state:next,duplicate:false,id};
}
function saveSupplier(state,op,persist,actor){return execute(state,op,persist,actor,next=>{
  const v=op.supplier;if(!v||typeof v.id!=='string'||!v.id||typeof v.name!=='string'||!v.name.trim()||v.name.length>200||typeof v.phone!=='string'||v.phone.length>80||typeof v.note!=='string'||v.note.length>2000||!number(op.revision))throw Error('invalid supplier');
  next.suppliers=next.suppliers||[];let old=next.suppliers.find(x=>x.id===v.id);
  if((old?.revision||0)!==op.revision)throw Error('supplier revision conflict');
  const phone=v.phone.replace(/\D/g,''), normalized=phone.length===9?'998'+phone:phone,name=v.name.trim().toLocaleLowerCase();
  if(next.suppliers.some(x=>x.id!==v.id && (x.name.trim().toLocaleLowerCase()===name || (normalized && (x.phone.replace(/\D/g,'').length===9?'998'+x.phone.replace(/\D/g,''):x.phone.replace(/\D/g,''))===normalized))))throw Error('supplier already exists');
  const updated={id:v.id,name:v.name.trim(),phone:v.phone.trim(),note:v.note.trim(),archived:!!v.archived,revision:op.revision+1};
  if(old)Object.assign(old,updated);else next.suppliers.push(updated);return v.id;
});}
function allocate(items,extra){
  const gross=items.reduce((n,x)=>n+BigInt(x.quantity)*BigInt(x.price),0n),ex=BigInt(extra);
  if(gross===0n && ex!==0n)throw Error('cannot allocate expenses to zero cost');
  const parts=items.map((x,i)=>{const v=BigInt(x.quantity)*BigInt(x.price),a=gross?v*ex/gross:0n;return {i,value:a,remainder:gross?v*ex%gross:0n};});
  let left=ex-parts.reduce((n,x)=>n+x.value,0n);for(const p of [...parts].sort((a,b)=>a.remainder===b.remainder?a.i-b.i:a.remainder>b.remainder?-1:1)){if(left<=0n)break;p.value++;left--;}
  return parts.map(x=>Number(x.value));
}
function operationDigest(operations,exclude){return crypto.createHash('sha256').update(JSON.stringify(Object.keys(operations||{}).filter(x=>{const op=operations[x];return x!==exclude && !(op?.kind==='supplier'||op?.kind==='cash_open'||op?.expenseId||op?.customerId);}).sort())).digest('hex');}
function receive(state,op,persist,actor){return execute(state,op,persist,actor,next=>{
  if(!uuid(op.draftId) || !Number.isSafeInteger(op.draftRevision))throw Error('invalid draft');
  const draft=next.inventoryDrafts?.[String(actor.id)];if(!draft||draft.id!==op.draftId||draft.revision!==op.draftRevision || JSON.stringify(draft.data)!==JSON.stringify({date:op.date,supplierId:op.supplierId,items:op.items,extra:op.extra}))throw Error('draft revision conflict');
  if(!Array.isArray(op.items)||!op.items.length||op.items.length>500||!number(op.extra)||typeof op.date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(op.date))throw Error('invalid receipt');
  const day=new Date(op.date+'T00:00:00Z');if(!Number.isFinite(day.getTime())||day.toISOString().slice(0,10)!==op.date)throw Error('invalid receipt date');
  const supplier=(next.suppliers||[]).find(x=>x.id===op.supplierId&&!x.archived);if(!supplier)throw Error('supplier not found');
  const seen=new Set();for(const x of op.items){if(!x||typeof x.productId!=='string'||seen.has(x.productId)||!number(x.quantity)||x.quantity===0||!number(x.price))throw Error('invalid item');seen.add(x.productId);if(!Number.isSafeInteger(x.quantity*x.price))throw Error('amount too large');}
  const total=op.items.reduce((n,x)=>n+x.quantity*x.price,0);if(!Number.isSafeInteger(total)||!Number.isSafeInteger(total+op.extra))throw Error('amount too large');
  const shares=allocate(op.items,op.extra),lines=[];
  for(const [i,x] of op.items.entries()){
    const p=next.products.find(p=>String(p.id)===x.productId && !p.deleted);if(!p||p.isService===true||!Number.isSafeInteger(p.stock))throw Error('product unavailable');
    if(p.catalogRevision!=null && (!number(p.catalogRevision)||p.catalogRevision>=Number.MAX_SAFE_INTEGER-1))throw Error('invalid product revision');
    if(x.expectedStock!==p.stock || x.expectedCost!==(p.cost??null) || x.expectedRevision!==(p.catalogRevision||0))throw Error('product changed since preview');
    if(p.stock<0)throw Error('negative stock requires manual reconciliation');
    if(p.stock>0&&(!number(p.cost)))throw Error('unknown existing cost requires manual reconciliation');
    const stock=p.stock+x.quantity,amount=x.quantity*x.price+shares[i];if(!Number.isSafeInteger(stock)||!Number.isSafeInteger(amount))throw Error('amount too large');
    const base=BigInt(p.stock)*BigInt(p.cost||0)+BigInt(amount),den=BigInt(stock),weighted=Number((base+den/2n)/den);
    if(!number(weighted))throw Error('amount too large');
    const before={stock:p.stock,cost:p.cost??null,lastPurchasePrice:p.lastPurchasePrice??null,hadCost:Object.hasOwn(p,'cost'),hadLastPurchasePrice:Object.hasOwn(p,'lastPurchasePrice')};
    p.stock=stock;p.cost=weighted;p.lastPurchasePrice=x.price;p.catalogRevision=(p.catalogRevision||0)+1;
    lines.push({productId:p.id,name:p.name,sku:p.sku||'',barcode:p.barcode||'',quantity:x.quantity,price:x.price,gross:x.quantity*x.price,extra:shares[i],landedTotal:amount,before,after:{stock:p.stock,cost:p.cost,lastPurchasePrice:p.lastPurchasePrice,catalogRevision:p.catalogRevision}});
  }
  next.inventoryReceipts=next.inventoryReceipts||[];let numberId=Number(next.inventoryReceiptCounter||1);if(!Number.isSafeInteger(numberId)||numberId<1)throw Error('invalid counter');
  const used=new Set(next.inventoryReceipts.map(x=>String(x.id)));while(used.has(String(numberId))){if(numberId>=Number.MAX_SAFE_INTEGER-1)throw Error('receipt numbers exhausted');numberId++;}
  if(numberId>=Number.MAX_SAFE_INTEGER)throw Error('receipt numbers exhausted');const id=String(numberId);next.inventoryReceiptCounter=numberId+1;
  next.inventoryReceipts.push({id,operationId:op.operationId,date:op.date,at:new Date().toISOString(),supplierId:supplier.id,supplierName:supplier.name,byId:actor.id,by:actor.name||'',items:lines,gross:total,extra:op.extra,total:total+op.extra,status:'posted',revision:1,history:[],operationDigest:operationDigest(next.operations)});
  delete next.inventoryDrafts[String(actor.id)];
  return id;
});}
function cancel(state,op,persist,actor){return execute(state,op,persist,actor,next=>{
  const r=(next.inventoryReceipts||[]).find(x=>x.id===op.id);if(!r||r.status!=='posted'||r.revision!==op.revision)throw Error('receipt revision conflict');
  const last=r.lastOperationId||r.operationId;if(!next.operations[last] || !r.operationDigest || operationDigest(next.operations,last)!==r.operationDigest)throw Error('subsequent operations require manual reconciliation');
  for(const line of r.items){const p=next.products.find(x=>String(x.id)===String(line.productId));if(!p||p.stock!==line.after.stock||p.cost!==line.after.cost||p.catalogRevision!==line.after.catalogRevision)throw Error('product changed; manual reconciliation required');}
  for(const line of r.items){const p=next.products.find(x=>String(x.id)===String(line.productId));p.stock=line.before.stock;if(line.before.hadCost)p.cost=line.before.cost;else delete p.cost;if(line.before.hadLastPurchasePrice)p.lastPurchasePrice=line.before.lastPurchasePrice;else delete p.lastPurchasePrice;p.catalogRevision++;}
  r.status='cancelled';r.revision++;r.history.push({action:'cancel',at:new Date().toISOString(),byId:actor.id,by:actor.name||'',operationId:op.operationId});return r.id;
});}
function amend(state,op,persist,actor){return execute(state,op,persist,actor,next=>{
  const receipt=(next.inventoryReceipts||[]).find(x=>x.id===op.id);
  if(!receipt||receipt.status!=='posted'||receipt.revision!==op.revision)throw Error('receipt revision conflict');
  const original=structuredClone(receipt),oldDraft=structuredClone(next.inventoryDrafts?.[String(actor.id)]||null),counter=next.inventoryReceiptCounter;
  const undoId=crypto.randomUUID(),receiveId=crypto.randomUUID(),draftId=crypto.randomUUID();
  let work=cancel(next,{operationId:undoId,kind:'inventory_cancel',id:op.id,revision:op.revision},()=>true,actor).state;
  if(!Array.isArray(op.items))throw Error('invalid receipt');
  const items=op.items.map(x=>{const p=work.products.find(p=>String(p.id)===String(x?.productId));if(!p)throw Error('product unavailable');return {...x,expectedStock:p.stock,expectedCost:p.cost??null,expectedRevision:p.catalogRevision||0};});
  const data={date:op.date,supplierId:op.supplierId,items,extra:op.extra};
  work.inventoryDrafts=work.inventoryDrafts||{};work.inventoryDrafts[String(actor.id)]={id:draftId,revision:1,data};
  work=receive(work,{operationId:receiveId,kind:'inventory_receive',draftId,draftRevision:1,...data},()=>true,actor).state;
  const updated=work.inventoryReceipts.pop();work.inventoryReceiptCounter=counter;delete work.operations[undoId];delete work.operations[receiveId];
  if(oldDraft)work.inventoryDrafts[String(actor.id)]=oldDraft;else delete work.inventoryDrafts[String(actor.id)];
  const existing=work.inventoryReceipts.find(x=>x.id===op.id);
  Object.assign(existing,{date:updated.date,supplierId:updated.supplierId,supplierName:updated.supplierName,items:updated.items,gross:updated.gross,extra:updated.extra,total:updated.total,status:'posted',revision:original.revision+1,lastOperationId:op.operationId,operationDigest:operationDigest(next.operations),history:[...(original.history||[]),{action:'edit',at:new Date().toISOString(),byId:actor.id,by:actor.name||'',operationId:op.operationId,before:{date:original.date,supplierId:original.supplierId,supplierName:original.supplierName,items:original.items,gross:original.gross,extra:original.extra,total:original.total},after:{date:updated.date,supplierId:updated.supplierId,supplierName:updated.supplierName,items:updated.items,gross:updated.gross,extra:updated.extra,total:updated.total}}]});
  Object.assign(next,work);return op.id;
});}
module.exports={saveSupplier,receive,cancel,amend,allocate};
