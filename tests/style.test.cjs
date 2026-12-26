const test=require('node:test');
const assert=require('node:assert/strict');
const {times}=require('../monitor/cycle.js');
const {market,parse,specs,stocks,segments,liveRow,summary,load}=require('../monitor/style.js');
const {five,pool}=require('../monitor/build-style.cjs');
const history=require('../monitor/impact-data/style-2026-12-25.json');
const small=require('../monitor/impact-data/style-2026-12-17.json');
const {day,rows}=history,prevDay='2026-12-24',d={day,stamp:'1032',replay:true};
const stamp=t=>({...d,stamp:t});
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,a+' != '+b);
test('12/25 真实基准的区间排序、当日涨幅与收盘价均可复核',()=>{
  const m=market(d,rows);
  assert.equal(m.coverage,8);
  assert.equal(m.step,1);
  assert.equal(m.rows[0].name,'沪深300');
  close(m.lead,0.20956359137334069);
  assert.equal(m.side,'大盘占优');
  const end=market(stamp('1500'),rows,0);
  close(end.rows.find(r=>r.id==='sh000300').now,100*(3902.84/3929.50-1));
  close(end.rows.find(r=>r.id==='sh563300').now,100*(1.138/1.176-1));
  assert.equal(end.rows.at(-1).name,'北证50');
  assert.equal(end.coverage,specs.length);
});
test('回放时间截断适用于排序、曲线和切换记录，10:00 以前不预告早盘结果',()=>{
  const before=market(d,rows),future=structuredClone(rows);
  for(const row of Object.values(future))row.prices.fill(99999,before.i+1);
  assert.deepEqual(market(d,future),before);
  assert.ok(before.pair.every(s=>s.v.slice(before.i+1).every(p=>p===null)));
  assert.ok(before.trail.every(r=>r.stamp<=d.stamp));
  assert.equal(market(stamp('0959'),rows).am,null);
  assert.equal(market(stamp('0934'),rows,5).lead,null);
  assert.equal(market(stamp('1131'),rows).coverage,0);
  const x=market(stamp('1305'),rows,15);
  close(x.rows.find(r=>r.id==='sh000300').score,100*(rows.sh000300.prices[126]/rows.sh000300.prices[110]-1));
});
test('早期 5 分钟档案只展示已完成区间，历史缺失项留空',()=>{
  const m=market({...d,day:small.day},small.rows,5);
  assert.equal(m.step,5);assert.equal(m.stamp,'1030');
  assert.equal(m.coverage,7);
  assert.equal(m.rows.at(-1).score,null);
  const p=small.rows.sh000300.prices;
  close(m.rows.find(r=>r.id==='sh000300').score,100*(p[60]/p[55]-1));
  assert.equal(m.pair[0].v[61],null);
  const bars=[[prevDay,'9','10'],[day,'10','11']];
  const series=times.filter((t,i)=>t!=='1300'&&i&&+t.slice(-2)%5===0).map(t=>['20261225'+t,'9','11']);
  assert.equal(five(day,series,bars).prices.filter(Number.isFinite).length,49);
  assert.equal(five(day,series.slice(1),bars),null);
  assert.equal(five(day,series,[[prevDay,'9','10'],[day,'10','12']]),null);
});
test('行情日期、代码、昨收和分钟序列严格隔离，忽略盘后成交',()=>{
  const raw={date:'20261225',data:['0925 100','0930 101','0932 103','1500 90','1529 105']};
  const id='sh000300',qt=[];
  qt[2]='000300';qt[4]='100';qt[30]='20261225150200';
  const doc={data:{[id]:{data:raw,qt:{[id]:qt}}}};
  const m=liveRow(doc,id,day);
  assert.deepEqual(m.prices.slice(0,3),[101,null,103]);
  assert.equal(m.prices.at(-1),90);
  assert.equal(liveRow(doc,id,prevDay),null);
  qt[2]='000301';assert.equal(liveRow(doc,id,day),null);
  assert.equal(parse(raw,day,0),null);
  assert.equal(parse({...raw,data:raw.data.reverse()},day,100),null);
});
test('回放忽略收盘市值和累计成交，昨收一致才估算市值和阳包阴，缺价格不推断走高',()=>{
  const code='600001',s={code,name:'甲',kind:'up',price:11,cap:300e8,amount:50e8,boards:2,first:'09:31',count:2};
  const prior={[prevDay]:{[code]:{open:10.6,close:10,cap:40e8}}};
  const ctx={d,prevDay,stocks:[s,s,{...s,code:'600002',st:true},{...s,kind:'down',code:'600003'},
    {...s,code:'600004',first:'10:36'}],lines:{[code]:{day,code,prev:10,limitUp:11,
      points:[['09:30',9.8],['10:02',10],['10:17',10.1],['10:27',10.6],['10:32',11],['15:00',10]]}}};
  const xs=stocks(ctx,prior);
  assert.equal(xs.length,1);
  assert.deepEqual([xs[0].band,xs[0].cap,xs[0].amount,xs[0].level],['10cm',44e8,null,'二板']);
  assert.equal(xs[0].estimated,true);
  assert.ok(xs[0].engulf&&xs[0].rising);
  assert.deepEqual(segments(xs,'pattern').map(r=>r.up),[1,1,1]);
  const end=stocks({...ctx,d:stamp('1500')},prior);
  assert.equal(end[0].amount,50e8);
  assert.equal(end[0].cap,300e8);
  ctx.lines[code].day=prevDay;
  const incomplete=stocks(ctx,prior)[0];
  assert.deepEqual([incomplete.cap,incomplete.engulf,incomplete.rising],[null,null,null]);
  assert.throws(()=>pool(day,{data:{day:prevDay,stamp:'1500'}}));
});
test('板位和回封分母包含未封住样本，昨日名单不足时不猜首板',()=>{
  const ctx={d,prevDay,stocks:[
    {code:'002001',kind:'broken'},{code:'300001',kind:'broken'},
    {code:'920001',kind:'up',boards:1,count:2},{code:'688001',kind:'up',boards:1,count:0}
  ],bundle:{day,prevDay,rows:[{code:'002001',kind:'up',boards:2}],counts:{up:1}}};
  let xs=stocks(ctx,{});
  assert.deepEqual(segments(xs,'level').map(x=>[x.up,x.members.length]),[[2,3],[0,0],[0,1]]);
  assert.deepEqual(segments(xs,'band').map(x=>x.members.length),[1,2,1,0]);
  assert.equal(segments(xs,'pattern')[0].up,1);
  assert.equal(segments(xs,'pattern')[0].members.length,3);
  ctx.bundle.counts.up=2;
  xs=stocks(ctx,{});
  assert.equal(xs[1].level,null);
  assert.equal(segments(xs,'level')[0].known,3);
});
test('并发回放请求共用缓存，跨日从不借用旧基准',async()=>{
  const orig=global.fetch,urls=[];
  global.fetch=async url=>{urls.push(url);return {ok:true,json:async()=>url.includes('pools')?{}:history}};
  try{
    await Promise.all([load(d),load(d)]);
    await load(d);
    assert.equal(urls.length,2);
    assert.match(summary({d}),/大盘占优/);
    const other={...d,day:prevDay};
    await load(other);
    assert.equal(summary({d:other}),'指数待补');
    assert.ok(urls.every(u=>u.startsWith('./impact-data/')));
  }finally{global.fetch=orig}
});
