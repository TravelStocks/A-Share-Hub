const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),zlib=require('node:zlib');
const {commit,ticks}=require('../monitor/build-frames.cjs');
const {restore,at}=global.HubETF;
const code='510050',day='2026-12-25';
const previous=['2026-12-24','2026-12-23','2026-12-22','2026-12-21'];
const calendar=['2026-12-18',...previous,day,'2026-12-28'];
function series(lots,bursts={}){
  let total=0;
  const volume=Array.from({length:241},(_,i)=>total+=bursts[i]??lots);
  return {prec:1,prices:volume.map(()=>1),volume,cents:volume.map(v=>v*10000),base5:null,alerts:null};
}
const prior=()=>[10000,20000,40000,100000].map(n=>({[code]:series(n)}));
const current=()=>({[code]:series(30000,{6:300000,120:600000,121:200000})});
const row=(quotes,time)=>at(day,quotes,time).rows[0];

test('ETF 同期中位数和单分钟异动独立计算，回放只返回当时可见记录',()=>{
  const quotes=current();
  assert.equal(row(quotes,'0936').events,null);
  assert.equal(restore(quotes,prior()),1);
  assert.equal(restore(quotes,prior()),0);
  const before=row(quotes,'0934'),first=row(quotes,'0936');
  assert.equal(before.base5,null);
  assert.equal(before.events,0);
  assert.equal(first.base5,15000000);
  assert.equal(first.amount5,42000000);
  assert.equal(first.ratio5,2.8);
  assert.deepEqual(first.alerts,[{time:'09:36',ratio:10,amount:30000000}]);
  assert.deepEqual(row(quotes,'1130'),row(quotes,'1300'));
  const close=row(quotes,'1500');
  assert.equal(close.events,2);
  assert.equal(close.eventAmount,90000000);
  assert.equal(close.lastEvent,'11:30'); // 13:01 倍数足够，金额未达三千万。
});
test('不使用不足四日、错代码、截断、负值、累计量额回退等异常分时',()=>{
  for(const mutate of [
    p=>p.pop(),p=>p.push(prior()[0]),p=>p[1]=null,p=>p[0]={'510300':series(10000)},
    p=>p[0][code].prices.pop(),p=>p[1][code].prices[103]=-1,
    p=>p[2][code].volume[40]=0,p=>p[3][code].cents[5]=null
  ]){
    const p=prior(),q=current();mutate(p);
    assert.equal(restore(q,p),0);
    assert.equal(q[code].base5,null);
    assert.equal(q[code].alerts,null);
  }
  const q=current();q[code].prices[10]=NaN;
  assert.equal(restore(q,prior()),0);
});
function archive(t){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'hub-etf-test-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const frame=d=>path.join(dir,'frames-'+d+'.json.gz');
  const save=(d,etf,more={})=>fs.writeFileSync(frame(d),zlib.gzipSync(JSON.stringify({day:d,ticks,extra:{},etf,...more})));
  const read=d=>JSON.parse(zlib.gunzipSync(fs.readFileSync(frame(d))));
  const run=()=>commit({day:'2026-12-28',stamp:'1500',sectors:[]},new Map(),dir,calendar);
  const close=path.join(dir,'curves-'+day+'.json');
  const p=prior();
  previous.forEach((d,i)=>save(d,p[i]));
  for(const d of ['2026-12-18','2026-12-28'])save(d,{[code]:series(999999)});
  save(day,{...current(),'510300':series(10000)},{extra:{123:{line:[42]}}});
  return {dir,frame,save,read,close,run};
}
test('收盘任务按实际交易日日历修补旧档案，同步收盘行，保留板块、其他 ETF 和既有基准',t=>{
  const {dir,frame,read,close,run}=archive(t);
  const savedRow={code:'510300',events:4,amount:80000000};
  fs.writeFileSync(close,JSON.stringify({day,keep:123,etf:{rows:[{code,events:null},savedRow]}}));
  run();
  const repaired=read(day);
  assert.equal(repaired.etf[code].base5[6],15000000);
  assert.equal(repaired.etf['510300'].base5,null);
  assert.deepEqual(repaired.extra,{123:{line:[42]}});
  const doc=JSON.parse(fs.readFileSync(close));
  assert.equal(doc.keep,123);
  assert.deepEqual(doc.etf.rows,[row(repaired.etf,'1500'),savedRow]);
  assert.equal(doc.etf.stamp,'15:00');
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir,'frame-days.json'))),calendar.slice().sort().reverse());
  const raw=fs.readFileSync(frame(day));
  run();
  assert.deepEqual(fs.readFileSync(frame(day)),raw);
});
test('缺失指定交易日时不挪用较早或较新交易日，日期和时间轴不匹配均拒绝补值',t=>{
  const {frame,save,read,run}=archive(t);
  const missing=previous[1];
  fs.unlinkSync(frame(missing));
  run();
  assert.equal(read(day).etf[code].base5,null);
  save(missing,prior()[1],{day:'2026-12-18'});
  run();
  assert.equal(read(day).etf[code].base5,null);
  save(missing,prior()[1],{ticks:ticks.slice(1)});
  run();
  assert.equal(read(day).etf[code].base5,null);
  save(missing,prior()[1]);
  run();
  assert.equal(read(day).etf[code].base5[6],15000000);
});
