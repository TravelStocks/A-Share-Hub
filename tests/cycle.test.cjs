const test=require('node:test');
const assert=require('node:assert/strict');
const {analyze,series,times}=require('../monitor/cycle.js');
const {collect,complete}=require('../monitor/build-cycle.cjs');
const archive=require('../monitor/impact-data/cycle.json');
const day='2026-12-25';
const snapshot=(d=day,stamp='1500')=>({
  day:d,stamp,trend:Object.fromEntries(Object.entries(archive[d]).map(([k,a])=>[k,[...Array(15).fill(null),...a]]))
});
const vals=p=>({ZT:p,DT:100-p,ZBJS:100-p,SZ:p*10,XD:(100-p)*10});
const flat=(p,n)=>Object.fromEntries(Object.entries(vals(p)).map(([k,v])=>[k,Array(n).fill(v)]));
const ref=Object.fromEntries([10,30,50,70,90].map((p,i)=>['2026-12-0'+(i+1),flat(p,242)]));
function run(now,earlier=now){
  const trend=flat(now,257);
  for(const [k,v] of Object.entries(vals(earlier)))trend[k][241]=v;
  return analyze({day,stamp:'1500',trend},ref);
}
test('同日和未来日期不计入，15:00 汇总与前六天手工复算一致',()=>{
 const d=snapshot(),a=analyze(d,archive);
 assert.deepEqual([a.day,a.stamp,a.n,a.provisional,a.phase],[day,'1500',6,true,'冰点']);
 assert.equal(a.days.at(-1),'2026-12-24');
 assert.equal(a.previousStamp,'1445');
 assert.equal(a.score,100/12);
 assert.equal(a.previous,100/6);
 assert.equal(a.change,-100/12);
 assert.deepEqual(a.metrics.map(m=>m.rank),[0,0,100/6,100/6]);
 assert.deepEqual(a.metrics.map(m=>m.percentile),[0,100,100/6,100/6]);
 assert.deepEqual(a.metrics.slice(0,2).map(m=>[m.value,m.prev,m.delta]),[[24,25,-1],[66,58,8]]);
 assert.deepEqual(analyze(d,{...archive,[day]:flat(0,242),'2026-12-28':flat(75,242)}),a);
});
test('回放截至选定分钟，拒绝当前时间之后的请求',()=>{
 const d=snapshot(day,'0945'),a=analyze(d,archive);
 assert.equal(a.score,6.25);
 assert.equal(a.previous,37.5);
 assert.equal(a.previousStamp,'0930');
 const line=series(d,archive);
 assert.equal(line.length,242);assert.equal(line[15],6.25);
 assert.ok(line.slice(16).every(x=>x===null));
 assert.equal(analyze(d,archive,'0946').score,null);
 assert.equal(analyze(d,archive,'0944').previousStamp,null);
 for(const arr of Object.values(d.trend))arr.fill(987,31);
 assert.deepEqual(analyze(d,archive),a);
});
test('午休两端各用原始数据，跨午间回看按交易分钟',()=>{
 const d=snapshot();
 assert.equal(times[120],'1130');assert.equal(times[121],'1300');
 const a=analyze(d,archive,'1130'),b=analyze(d,archive,'1300');
 assert.equal(a.metrics[1].value,23);assert.equal(b.metrics[1].value,25);
 assert.equal(b.previousStamp,'1115');
 assert.equal(analyze(d,archive,'1305').previousStamp,'1120');
 assert.equal(analyze(d,archive,'1315').previousStamp,'1130');
 assert.equal(analyze(d,archive,'1200').score,null);
});
test('同值按一半权重，跌停反向，其余正向；封板率源自涨停及炸板数',()=>{
 assert.equal(run(50).score,50);
 const trend={...flat(50,257),DT:Array(257).fill(95),FB:Array(257).fill(0)};
 const a=analyze({day,stamp:'1500',trend},ref);
 assert.equal(a.metrics[1].rank,0);
 assert.equal(a.metrics[1].percentile,100);
 assert.equal(a.metrics[2].value,50);
});
test('至少三日才试算，历史不足及分母为零不会按零计分',()=>{
 for (const [i,date] of ['2026-12-17','2026-12-18','2026-12-21'].entries()) {
   const a=analyze(snapshot(date),archive);
   assert.equal(a.n,i);assert.equal(a.phase,'样本不足');assert.equal(a.score,null);
 }
 assert.equal(analyze(snapshot('2026-12-22'),archive).n,3);
 const d=snapshot();d.trend.ZT[256]=d.trend.ZBJS[256]=0;
 assert.equal(analyze(d,archive).score,null);
 d.trend.SZ[256]=null;
 assert.equal(analyze(d,archive).metrics[3].value,null);
 const partial=structuredClone(ref);partial['2026-12-01'].XD[241]=null;
 const result=analyze(snapshot(),partial);
 assert.equal(result.n,4);assert.equal(result.change,null);
});
test('仅取最近 20 个更早的交易日，低样本提示阈值为10',()=>{
 const history=Object.fromEntries(Array.from({length:22},(_,i)=>['2026-11-'+String(i+1).padStart(2,'0'),flat(40,242)]));
 const a=analyze(snapshot(),history);
 assert.equal(a.n,20);assert.equal(a.provisional,false);
 assert.equal(a.days[0],'2026-11-03');
});
test('分段阈值和 15 分钟变化给出可解释的试算结果',()=>{
 for(const [current,previous,phase] of [[5,5,'冰点'],[95,95,'高潮'],[50,15,'修复'],[50,75,'分歧'],[65,65,'发酵'],[35,35,'退潮'],[50,50,'中性']]){
  const a=run(current,previous);
  assert.equal(a.phase,phase);
  assert.ok(a.reason.length>0);
 }
});
test('收盘归档严格核对时点和数组长度，保留同日已核实数据',()=>{
 const d=snapshot();
 assert.deepEqual(collect(day,d),archive[day]);assert.ok(complete(archive[day]));
 assert.throws(()=>collect('2026-12-24',d));
 assert.throws(()=>collect(day,{...d,stamp:'1459'}));
 d.trend.ZT[256]=null;
 assert.ok(!complete(collect(day,d)));
 assert.deepEqual(collect(day,d,archive[day]),archive[day]);
 d.trend.ZT.pop();assert.throws(()=>collect(day,d));
});
