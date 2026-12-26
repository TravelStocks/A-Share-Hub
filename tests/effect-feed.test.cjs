const {test}=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const {sample}=require('../monitor/effect-model.js');
const code=readFileSync(require.resolve('../monitor/effect-feed.js'),'utf8');
const day='2026-12-21',prevDay='2026-12-18';
const snap={day,stamp:'1000',active:true,stocks:[]};
const clock=class extends Date{static now(){return Date.parse(day+'T10:00:00+08:00')}};
function quote(c,at,vol=100){
  const v=Array(34).fill('');
  Object.assign(v,{2:c,3:10,4:11,6:vol,30:at,33:12});
  return 'v_sz'+c+'="'+v.join('~')+'";';
}
function start(fetch){
  const ctx={window:{},fetch,Date:clock,setTimeout,clearTimeout,TextDecoder,AbortController};
  vm.runInNewContext(code,ctx);
  return ctx.window.ImpactFeed;
}
function history(sym,prev){
  const data=[prev,'20261221'].map(date=>({date,data:['0930 1.0']}));
  return Response.json({data:{[sym]:{data}}});
}
test('周一用上周五名单，拒绝错日、过旧、未来及零成交报价',async()=>{
 const feed=start(async url=>{
   if(url.includes('day/query'))return history(url.split('=').at(-1),'20261218');
   return new Response([
     quote('000001','20261221095950'),quote('000002','20261218150000'),
     quote('000003','20261221095500'),quote('000004','20261221103000'),
     quote('000005','20261221100000',0)
   ].join('\n'));
 });
 const bundle=await feed.load(snap,async date=>{
   assert.equal(date,prevDay);
   const stocks=Array.from({length:5},(_,i)=>({kind:i?'broken':'up',code:'00000'+(i+1)}));
   return {data:{day:date,stamp:'1500',stocks}};
 });
 const result=sample(bundle,snap);
 assert.equal(bundle.stamp,'0959');
 assert.equal(result.all.total,5);
 assert.equal(result.all.n,1);
 assert.equal(result.all.rows[0].code,'000001');
 assert.equal(result.all.rows[0].high,12);
 assert.equal(result.broken.avg,null);
});
test('两地指数的上一交易日冲突时不拼接名单',async()=>{
 const feed=start(async url=>history(url.split('=').at(-1),url.includes('sh000001')?'20261218':'20261217'));
 await assert.rejects(feed.load(snap,()=>assert.fail('不应取名单')),/上一交易日/);
});
test('补存的板块净额仅填同日、收盘一致的缺口，并保留原始数值',async()=>{
 const feed=start(async url=>Response.json(url.endsWith('switch-days.json')?[day]:
   {day,points:['1430','1445','1500'],rows:{a:[10,20,30],b:[1,2,3]}}));
 const sectors=[{id:'a',net:30,money:{'1430':15}},{id:'b',net:5,money:{}}];
 await feed.restoreFlow({...snap,sectors});
 assert.deepEqual(sectors[0].money,{'1430':15});
 await feed.restoreFlow({...snap,stamp:'1500',sectors});
 assert.deepEqual(sectors[0].money,{'1430':15,'1445':20,'1500':30});
 assert.deepEqual(sectors[1].money,{});
});
