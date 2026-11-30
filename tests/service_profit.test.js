'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {acceptReceipt,changeReceipt}=require('../sync/receipt_ledger');
const {revenueEvents,inPeriod}=require('../public/payment_reporting');
const {daily,buildEvent}=require('../sync/telegram_notifications');
const actor={id:'a',name:'Admin',role:'admin'};
const uid=()=>crypto.randomUUID();
test('service and mixed sales calculate profit after discount without consuming service stock',()=>{
 const initial={products:[{id:'p',name:'Goods',stock:8,cost:40}],sales:[],customers:[],operations:{},counter:1001};
 const svc={productId:'service',name:'Service',service:true,quantity:1,price:100};
 const first=acceptReceipt(initial,{operationId:uid(),items:[svc],discount:20,total:80},()=>true,actor).state;
 assert.equal(first.products[0].stock,8);assert.equal(first.sales[0].cost,0);assert.equal(first.sales[0].profit,80);
 const second=acceptReceipt(first,{operationId:uid(),items:[{productId:'p',quantity:1,price:100},svc],discount:30,total:170,payments:{cash:170}},()=>true,actor).state;
 assert.equal(second.products[0].stock,7);assert.equal(second.sales[1].cost,40);assert.equal(second.sales[1].profit,130);
 const voided=changeReceipt(second,{operationId:uid(),saleId:second.sales[1].id,revision:1,financialRevision:1,kind:'void'},()=>true,actor).state;
 assert.equal(voided.products[0].stock,8);
 const events=revenueEvents([voided.sales[1]]).events;assert.equal(events.reduce((n,e)=>n+e.profit,0),0);
});
test('historical service costs are recalculated without changing saved snapshots; missing goods remain unknown',()=>{
 const service={id:'s',isService:true,qty:1,price:100,cost:99};
 const sale={id:'1',paid:true,date:'2026-11-20T08:00:00Z',total:80,cost:null,profit:null,items:[service]};
 const before=JSON.stringify(sale),event=revenueEvents([sale]).events[0];
 assert.equal(event.cost,0);assert.equal(event.profit,80);assert.equal(event.items[0].cost,0);assert.equal(JSON.stringify(sale),before);
 const mixed={...sale,total:170,items:[service,{id:'p',qty:1,price:100,cost:40}]};
 assert.equal(revenueEvents([mixed]).events[0].profit,130);
 const missing={...mixed,cost:0,items:[service,{id:'p',qty:1,price:100}]};
 assert.equal(revenueEvents([missing]).events[0].cost,null);assert.equal(revenueEvents([missing]).events[0].profit,null);
});
test('service profit and void are attributed to event dates for day, week, month and custom periods',()=>{
 const snapshot={total:80,cost:null,profit:null,items:[{id:'s',isService:true,qty:1,price:100}]};
 const sale={...snapshot,id:'s',paid:true,deleted:true,date:'2026-11-20T08:00:00Z',financialEvents:[{kind:'void',at:'2026-11-22T08:00:00Z',snapshot}]};
 const events=revenueEvents([sale]).events,now=new Date('2026-11-22T12:00:00Z');
 const total=(period,from='',to='')=>events.filter(e=>inPeriod(e.date,period,now,from,to)).reduce((n,e)=>n+e.profit,0);
 assert.equal(total('today'),-80);assert.equal(total('week'),0);assert.equal(total('month'),0);assert.equal(total('custom','2026-11-20','2026-11-20'),80);
});
test('telegram sale and daily report recognise service profit',()=>{
 const sale={id:'1',paid:true,date:'2026-11-20T08:00:00Z',total:80,cost:0,profit:80,items:[{name:'Service',isService:true,qty:1,price:100,cost:0}]};
 const s={sales:[sale],operations:{x:{saleId:'1'}}};
 assert.match(buildEvent('sale',{operationId:'x'},s,actor).text,/Валовая прибыль: 80 сум/);
 assert.match(daily(s,'2026-11-20').text,/Валовая прибыль: 80 сум/);
});
