'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {join}=require('node:path'),fs=require('node:fs');
const base=join(__dirname,'../frontier/study');
const read=f=>fs.readFileSync(join(base,f),'utf8').replace(/^\uFEFF/,'');
const json=f=>JSON.parse(read(f));
const csv=f=>read(f).trim().split(/\r?\n/).slice(1).map(r=>r.split(','));
const near=(v,w,tol=1e-8)=>assert.ok(Math.abs(v-w)<tol,[v,w].join(' vs '));
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
const report=json('report.json'),sens=json('sensitivity.json'),audit=json('posthoc-check.json').accounts;
const ids=['moon','bibabu','laiqu'];
test('frontier integration and coverage of the research tables',()=>{
  assert.deepEqual(Object.keys(report),ids);
  assert.match(read('../index.html'),/id="study"/);
  assert.match(read('../app.js'),/renderStudy/);
  assert.equal(csv('trades.csv').length,1353);
  assert.equal(csv('annual.csv').length,27);
  assert.equal(csv('filters_summary.csv').length,14);
  assert.equal(json('training.json').reduce((n,row)=>{
    assert.ok(row.lastLabel<row.first && row.train>0);return n+row.events;
  },0),403496+508525+706951+722118);
});
function reconcile(key,s,retrospective){
  const weeks=csv(key+'-weeks.csv'),trades=csv(key+'-trades.csv');
  assert.equal(weeks.length,156);
  near(mean(weeks.map(r=>+r[1])),s.ret);near(mean(weeks.map(r=>+r[2])),s.dd);
  near(Math.min(...weeks.map(r=>+r[2])),s.worst);
  near(weeks.reduce((n,row)=>n*(1+Number(row[1])),1),s.total+1);
  assert.equal(weeks.filter(r=>+r[2]<-.04).length,s.breaches);
  assert.equal(trades.length,s.count+s.open);
  let realized=0,closed=0;
  for (const row of trades){
    const [entry,code]=row;
    const exit=row[retrospective?6:8];
    assert.match(code,/^\d{6}$/);
    if (!exit) continue;
    assert.ok(exit.slice(0,10)>entry.slice(0,10));
    const [buy,shares,weight,cost,,sell,eqShares,fee,net]=row.slice(retrospective?2:4).map(Number);
    assert.ok(shares>0 && shares%100===0 && weight>0 && weight<=.95);
    near(sell*eqShares-buy*shares-fee-cost,net,1e-4);
    realized+=net;closed++;
  }
  assert.equal(closed,s.count);if(!s.open)near(realized,100000*s.total,.005);
}
for(const id of ids){
  const d=report[id],a=sens[id];
  test(id+' annual decisions, full history and marked open positions',()=>{
    assert.equal(d.versions.length,3);
    for(const v of d.versions){
      const key=id+'-'+v.id,stats=v.stats;
      for(const step of v.steps)assert.ok(step.lastObserved<step.first);
      reconcile(key,stats,false);
      const daily=csv(key+'-daily.csv');
      assert.equal(daily.length,723);assert.equal(daily[0][0],'2024-01-02');assert.equal(daily.at(-1)[0],'2026-12-25');
      near(+daily.at(-1)[1]/100000,stats.total+1);
      near(v.annual.reduce((v,r)=>v*(1+r.ret),1),stats.total+1);
      for(const r of daily) assert.ok(+r[4]>=0 && +r[5]>=0 && +r[5]<=1);
      for(const scenario of Object.values(v.tests))assert.equal(scenario.weeks,156);
    }
    for(const ac of d.accounts){
      const [i,o,p,c,n]=ac.values;
      near(i+o+p-c,n);
      near(ac.annual.reduce((v,y)=>v+y.net,0),n);
    }
  });
  test(id+' retrospective scenario is independent of the preset results',()=>{
    reconcile(id+'-retrospective',a.stats,true);
    assert.equal(a.heat.length,63);
    near(a.heat[a.v[3]],a.stats.ret);
    assert.equal(a.survived,0);
    assert.equal(a.passes,id==='moon'?15:0);
    assert.equal(d.versions.reduce((n,v)=>n+v.hindsight.tested,a.count),132960);
    near(audit[id].maxDailyError,0);near(audit[id].metrics.ret,a.stats.ret);
  });
}
test('additional budget grid, OHLC order scenarios and stress thresholds',()=>{
  const grid=csv('budget.csv'),passing=csv('drawdown.csv');
  assert.equal(passing.length,15);assert.equal(passing.filter(r=>+r[7]>=-.04).length,0);
  assert.equal(grid.length,99);
  const picks=grid.filter(r=>+r[3]>=.018 && +r[7]>=-.04);
  assert.equal(picks.length,1);
  const p=picks[0].map(Number);
  near(p[2],.85);assert.ok(p.slice(10).every(v=>v<.018));
  const weeks=csv('moon-risk-weeks.csv');
  assert.equal(weeks.length,156);
  for(let k=1;k<=5;k++)near(mean(weeks.map(r=>Number(r[k]))),p[k+2]);
  assert.ok(weeks.every(r=>+r[5]<=+r[4]+1e-10));
  const fills=csv('moon-risk-trades.csv');
  assert.equal(fills.length,179);
  for(const r of fills)assert.ok(r[6].slice(0,10)>r[0].slice(0,10) && +r[4]<=.85);
  near(weeks.reduce((v,r)=>v*(1+Number(r[1])),1),1+fills.reduce((v,r)=>v+Number(r[10]),0)/100000);
});
