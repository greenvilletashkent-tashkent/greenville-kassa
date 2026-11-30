'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {acceptReceipt,repayDebt,refundPayment,changeReceipt}=require('../sync/receipt_ledger');
const {activeRevenueEvents,activePayments,refundTotals}=require('../public/payment_reporting');
const {cashRegister}=require('../sync/cash_register');
const admin={id:'admin',role:'admin'},uid=()=>crypto.randomUUID();
for(const [label,p] of Object.entries({cash:{cash:300},terminal:{terminal:300},card:{owner_card:300},mixed:{cash:100,terminal:100,owner_card:100},debt:{debt:300},partial:{cash:100,debt:200},closed:{debt:300},refund:{cash:150,terminal:150}}))test('void '+label+' is atomic and refunds remain actual movements',()=>{
 let s={products:[{id:'p',name:'product',stock:10,cost:100}],customers:[{id:'c',visits:0,spent:0,bonus:0}],bonusPct:0,sales:[],operations:{},counter:1001};
 const receipt={operationId:uid(),items:[{productId:'p',quantity:1,price:200},{productId:'s',name:'service',service:true,quantity:1,price:150}],discount:50,total:300,payments:p,customerId:'c',date:'2025-01-01T08:00:00Z'};
 s=acceptReceipt(s,receipt,()=>true,admin).state;const id=s.sales[0].id;
 if(label==='partial'||label==='closed')s=repayDebt(s,{operationId:uid(),saleId:id,method:'cash',amount:label==='partial'?50:300},()=>true,admin).state;
 if(label==='refund')s=refundPayment(s,{operationId:uid(),saleId:id,expectedRevision:1,amounts:{cash:50},reason:'возврат'},()=>true,admin).state;
 const before=structuredClone(s),op={operationId:uid(),saleId:id,kind:'void',revision:1,financialRevision:s.sales[0].financialRevision};
 assert.throws(()=>changeReceipt(s,op,()=>false,admin),/persistence failed/);assert.deepEqual(s,before);
 const result=changeReceipt(s,op,()=>true,admin);s=result.state;
 assert.equal(s.products[0].stock,10);assert.equal(s.sales[0].debtOutstanding,0);assert.equal(activeRevenueEvents(s.sales).events.length,0);assert.equal(activePayments(s.sales,()=>true).cash,0);
 assert.equal(s.sales[0].refunds?.length||0,label==='refund'?1:0);
 assert.equal(changeReceipt(s,op,()=>{throw Error('must not write')},admin).duplicate,true);
 assert.throws(()=>changeReceipt(s,{...op,operationId:uid(),revision:2,financialRevision:s.sales[0].financialRevision},()=>true,admin));
 if(label==='refund')assert.equal(refundTotals(s.sales,()=>true).cash,50);
 if(label==='partial'){
  s.cashRegister={openingBalance:0,openedAt:'2020-01-01T00:00:00Z'};
  assert.equal(cashRegister(s).balance,150);
  const r={operationId:uid(),saleId:id,expectedRevision:s.sales[0].financialRevision,amounts:{cash:150},reason:'возврат денег'};
  const returned=refundPayment(s,r,()=>true,admin).state;
  assert.equal(cashRegister(returned).balance,0);assert.equal(refundTotals(returned.sales,()=>true).cash,150);
  assert.equal(refundPayment(returned,r,()=>{throw Error('duplicate')},admin).duplicate,true);
  assert.throws(()=>refundPayment(returned,{...r,operationId:uid(),expectedRevision:returned.sales[0].financialRevision},()=>true,admin),/exceeds/);
 }
});
