const test=require('node:test');
const assert=require('node:assert/strict');
const {analyze}=require('../monitor/reseal.js');

const day='2026-12-25';
const base={code:'000001',name:'样本',group:'板块甲',kind:'up',count:2,
  first:'09:30:00',limit:10,price:10,fund:100,cap:10000,floatCap:4000};
const quote=(points,patch={})=>({day,code:base.code,limitUp:10,points,...patch});
const snap=(stamp='1500',stocks=[base])=>({day,stocks,stamp});
const one=(points,stamp='1500',patch={})=>analyze(snap(stamp),{[base.code]:quote(points,patch)});
const minutes=(n,price)=>Array.from({length:n},(_,i)=>['09:'+String(i+30).padStart(2,'0'),price(i)]);
const windowCounts=x=>[x.hit,x.n,x.pending];

test('板池与分钟估算分开，去掉 ST、未开板、跌停和重复股',()=>{
  const open={...base,code:'000002',kind:'broken',price:9,group:'板块乙'};
  const stocks=[base,base,open,{...base,code:'000003',st:true},{...base,code:'000004',name:'*ST样本'},
    {...base,code:'000005',count:0},{...base,code:'000006',kind:'down'}];
  const {overall,groups,rows,events}=analyze(snap('1500',stocks));
  assert.deepEqual([overall.total,overall.sealed,overall.broken,overall.pct],[2,1,1,50]);
  assert.deepEqual([overall.lines,overall.observed,overall.back,overall.reopened],[0,0,0,0]);
  assert.deepEqual(groups.map(g=>[g.group,g.pct]),[['板块甲',100],['板块乙',0]]);
  assert.equal(overall.windows[5].pct,null);
  assert.equal(rows[0].minutes,null);
  assert.equal(rows[0].fundPct,2.5);
  assert.equal(rows[0].capPct,1);
  assert.equal(rows[1].fundPct,null);
  assert.equal(rows[1].gap.toFixed(2),'11.11');
  assert.deepEqual(events,[]);
});

test('仅用同日同股同一涨停价样本，分时中的未来价格不进入快照',()=>{
  const points=minutes(4,i=>i===1?9:10);
  for(const patch of [{day:'2026-12-24'},{code:'000002'},{limitUp:11}]){
    const a=one(points,'1000',patch);
    assert.deepEqual(a.events,[]);
    assert.equal(a.overall.lines,0);
  }
  const {rows,events}=one(points,'0931');
  assert.equal(rows[0].asOf,'09:31');
  assert.equal(rows[0].openedAt,'09:31');
  assert.equal(rows[0].backAt,null);
  assert.equal(rows[0].openMinutes,0);
  assert.equal(rows[0].reopened,null);
  assert.deepEqual(events.map(x=>x.type),['炸板']);
});

test('回封后再开按个股去重，窗口只计首次开板，当前时长计最近一次',()=>{
  const {rows,events,overall,groups}=one(minutes(23,i=>i===0||i>=6&&i<10?10:9));
  const s=rows[0];
  assert.deepEqual([s.openedAt,s.backAt,s.minutes,s.reopened],['09:31','09:36',5,true]);
  assert.deepEqual([s.lastOpenedAt,s.lastBackAt,s.openMinutes,s.reopenMinutes],['09:40',null,12,4]);
  assert.deepEqual(events.map(x=>x.time+' '+x.type),['09:40 炸板','09:36 回封','09:31 炸板']);
  assert.deepEqual([overall.observed,overall.back,overall.reopened],[1,1,1]);
  assert.deepEqual(windowCounts(overall.windows[5]),[1,1,0]);
  assert.deepEqual(windowCounts(overall.windows[10]),[1,1,0]);
  assert.deepEqual(windowCounts(overall.windows[30]),[0,0,1]);
  assert.deepEqual(windowCounts(overall.stable10),[0,1,0]);
  assert.equal(groups[0].reopened,1);
});

test('观察期未满时，已早回封和仍未回封的样本都不进入分母',()=>{
  for(const points of [minutes(5,i=>i===1?9:10),minutes(5,i=>i?9:10)]){
    const {overall}=one(points);
    assert.deepEqual(windowCounts(overall.windows[5]),[0,0,1]);
    assert.equal(overall.windows[5].pct,null);
  }
  const {overall}=one(minutes(13,i=>i===1?9:10));
  assert.deepEqual(windowCounts(overall.stable10),[1,1,0]);
  assert.equal(overall.stable10.pct,100);
});

test('午休不计时，连续 30 个交易分钟未回封计为未命中',()=>{
  const am=[['11:27',10],['11:28',9],['11:29',9],['11:30',9]];
  const pm=Array.from({length:29},(_,i)=>['13:'+String(i).padStart(2,'0'),i>=3?10:9]);
  const hit=one(am.concat(pm));
  assert.equal(hit.rows[0].minutes,5);
  assert.deepEqual(windowCounts(hit.overall.windows[30]),[1,1,0]);
  const miss=one(am.concat(pm.map(([time])=>[time,9])));
  assert.equal(miss.rows[0].minutes,30);
  for(const k of [5,10,30])assert.deepEqual(windowCounts(miss.overall.windows[k]),[0,1,0]);
});

test('分时中断、异常价格及冲突分钟不能用于推断回封或误计失败',()=>{
  for(const gap of [[],[['09:32',null]],[['09:32',11]],[['09:32',10],['09:32',9]]]){
    const {rows,overall,events}=one([['09:30',10],['09:31',9],...gap,['09:33',10],['09:40',10]]);
    assert.equal(rows[0].asOf,'09:31');
    assert.equal(rows[0].backAt,null);
    assert.deepEqual(windowCounts(overall.windows[5]),[0,0,1]);
    assert.deepEqual(events.map(e=>e.type),['炸板']);
  }
  assert.equal(one([['09:30',10],['09:32',9]]).overall.observed,0);
});

test('分时价一直贴板时不按板池开板次数推造时间和再开率',()=>{
  const {rows,overall,events}=one(minutes(10,()=>10));
  assert.equal(rows[0].sealed,true);
  assert.equal(rows[0].openedAt,null);
  assert.equal(overall.lines,1);
  assert.equal(overall.observed,0);
  assert.deepEqual(events,[]);
});
