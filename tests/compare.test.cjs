const test=require('node:test');
const assert=require('node:assert/strict');
const {model,summary,render}=require('../monitor/compare.js');
const {prepare,times}=require('../monitor/replay.js');
const {sample}=require('../monitor/effect-model.js');
const history=require('../monitor/impact-data/cycle.json');
const prior=require('../monitor/impact-data/2026-12-25.json');
const replay=require('../monitor/impact-data/replay-2026-12-25.json');
const day='2026-12-25',prevDay='2026-12-24';
function snapshot(stamp='1500'){
  const trend={};
  for(const key of ['ZT','DT','ZBJS','SZ','XD','DPLN','ZHULI']){
    trend[key]=[...Array(15).fill(null),...history[day][key]];
  }
  trend.DPLN.splice(136,1);
  return {day,stamp,trend,stocks:[],sectors:[]};
}
const get=(m,key)=>m.rows.find(r=>r.key===key);
test('收盘同分钟按原始单位换算，近五日只用更早五日，近二十日据实计数',()=>{
  const ctx={d:snapshot(),history,prevDay};
  const result=model(ctx);
  assert.equal(summary(ctx),'较昨 +292亿');
  const a=result.active;
  assert.deepEqual([a.now,a.prior,a.delta,a.avg5,a.n5,a.n20],[12350,12058,292,13385.8,5,6]);
  assert.equal(a.avg20,80533/6);
  const flow=get(result,'ZHULI');
  assert.equal(flow.now,-472.5408);
  assert.equal(flow.prior,-9.9801);
  const premium=get(result,'ZTBX');
  assert.equal(premium.now,-1.428005);
  assert.equal(premium.prior,1.582904);
  assert.equal(result.n,62);assert.equal(result.priorN,32);
  const fb=get(result,'FB');
  assert.equal(fb.now,100*24/(24+history[day].ZBJS.at(-1)));
  assert.equal(result.rows.length,10);
});
test('回放顶部与详情同一分钟取数，11:30、13:00、13:01 及 14:59 不错位',()=>{
  const data=snapshot();
  const {frame}=prepare({data,minutes:{}},{baseline:history,prevDay,prior,replay});
  for(const t of ['0930','1130','1300','1301','1459','1500']){
    const {snap,bundle}=frame(t),i=times.indexOf(t);
    const ctx={d:snap,history,group:sample(bundle,snap),prevDay};
    for(const key of ['DPLN','ZHULI','ZTBX']){
      const {active,lines}=model(ctx,key);
      const raw=model({d:snapshot(t),history},key).active;
      if(key!=='ZTBX')assert.equal(snap.comparison[key],history[prevDay][key][i]);
      assert.ok(Math.abs(raw.now-active.now)<1e-6);
      assert.equal(active.prior,raw.prior);
      assert.equal(lines[0].v[i],active.now);assert.equal(lines[1].v[i],active.prior);
      assert.ok(lines.every(line=>line.v.slice(i+1).every(v=>v===null)));
      assert.equal(lines[0].v.length,242);
    }
  }
});
test('时间倒退时不会借用收盘或未来交易日，实时成交额按原始网格判断',()=>{
  const d=snapshot('1301'),i=times.indexOf(d.stamp);
  const ctx={d,history:structuredClone(history)};
  const reference=model(ctx,'ZTBX');
  for(const [k,series] of Object.entries(d.trend))series.splice(i+16-(k==='DPLN'?1:0));
  for(const row of Object.values(ctx.history)){
    for(const series of Object.values(row))series.fill(99999,i+1);
  }
  ctx.history['2026-12-28']=history[day];
  assert.deepEqual(model(ctx,'ZTBX'),reference);
  assert.equal(model(ctx).active.now,7938);
  d.stamp='1200';assert.equal(model(ctx).index,-1);
  assert.equal(model(ctx).active.now,null);
});
test('分母为零、昨日档案缺失与不满样本窗口均保留空值',()=>{
  const d=snapshot('0930'),date=n=>'2026-11-'+String(n).padStart(2,'0');
  const older=Object.fromEntries(Array.from({length:22},(_,i)=>[date(i+1),{DPLN:[i+1]}]));
  d.trend.ZT[15]=d.trend.ZBJS[15]=d.trend.SZ[15]=d.trend.XD[15]=0;
  const ctx={d,history:older};
  const result=model(ctx);
  assert.equal(result.days[0],date(3));
  assert.equal(result.active.n20,20);
  assert.equal(result.active.avg5,20);
  assert.equal(result.active.avg20,12.5);
  assert.equal(get(result,'FB').now,null);
  assert.equal(get(result,'breadth').now,null);
  const missing=model({...ctx,prevDay});
  assert.equal(missing.active.prior,null);
  assert.equal(missing.active.n5,4);
  assert.equal(missing.active.n20,19);
  assert.equal(missing.active.avg5,20.5);
  assert.equal(summary({...ctx,prevDay}),'暂无同期');
  const bad=model({...ctx,prevDay:day});
  assert.equal(bad.active.prior,null);
  assert.equal(bad.days.length,0);
});
test('实时溢价只用当时有效样本，切换指标后刷新保留选择和横向滚动',()=>{
  const d=snapshot('1000'),ctx={d,history:{[prevDay]:history[prevDay]},group:{up:{avg:1.2,n:30}}};
  const p=model(ctx,'ZTBX');
  assert.deepEqual(p.lines[0].v.filter(Number.isFinite),[1.2]);
  const buttons=['DPLN','ZTBX'].map(compareMetric=>({dataset:{compareMetric}}));
  const table={scrollLeft:77},el={ownerDocument:{},contains:()=>false,querySelector:()=>table,querySelectorAll:()=>buttons};
  const calls=[];ctx.plot=(id,lines)=>calls.push(lines[0].v[30]);
  render(el,ctx);
  buttons[1].onclick();
  assert.match(el.innerHTML,/data-compare-metric="ZTBX" aria-pressed="true"/);
  render(el,{...ctx,group:{up:{avg:-0.5,n:29}}});
  assert.deepEqual(calls,[history[day].DPLN[30],1.2,-0.5]);
  assert.equal(table.scrollLeft,77);
  assert.match(el.innerHTML,/29 家/);
});
