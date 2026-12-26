const {test} = require('node:test');
const assert = require('node:assert/strict');
const {join} = require('node:path');
const {readFileSync} = require('node:fs');
const base = join(__dirname,'../frontier');
const read = f => readFileSync(join(base,f),'utf8').replace(/^\uFEFF/,'');
const json = f => JSON.parse(read(f));
const csv = f => read(f).trim().split(/\r?\n/).slice(1).map(r=>r.split(','));
const same = (a,b) => assert.ok(Math.abs(a-b)<1e-7, a+' vs '+b);
const doc = json('results.json');
const evidence = json('rolling/recheck.json');
test('all positive-volume daily observations have intraday data in the evaluation period',()=>{
  const days=csv('rolling/coverage.csv').filter(row=>row[0]>=doc.start);
  assert.equal(days.length,723);
  for (const d of days) assert.equal(d[1],d[2]);
  assert.equal(days.reduce((sum,d)=>sum+Number(d[4]),0),doc.bars);
  assert.equal(days.reduce((sum,d)=>sum+Number(d[1]),0),3717949);
  const gap=json('rolling/coverage.json');
  assert.equal(gap['2024'].filled,226);
  assert.deepEqual(gap['2024'].match,[242,242,242,242]);
});
test('prediction windows exclude the target quarter and the future',()=>{
  const records=json('rolling/learning.json');
  assert.equal(records.length,18);
  for (const r of records) assert.ok(r.lastLabel<r.start && r.train>0 && r.events>0);
});
for (const [id,m] of Object.entries(doc.models)) {
  test(id+' historical entries and new rolling paths',()=>{
    const p=evidence[id];
    assert.equal(p.added+p.removed,0);
    assert.equal(p.full.changed,0);
    same(p.full.weekly,m.stats.full.ret);
    assert.equal(m.rolling.rules.length,7);
    assert.equal(m.rolling.patterns.length,3);
    assert.deepEqual(m.rolling.variants.map(v=>v.id),['previous','rule','learn']);
    for(const v of m.rolling.variants.slice(1)){
      const prefix='rolling/'+id+'-'+v.id;
      const picks=json(prefix+'-choices.json');
      assert.equal(v.quarters.length,12);
      assert.equal(picks.length,12);
      let nav=1,closed=0;
      v.quarters.forEach((q,i)=>{
        const period=(2024+Math.floor(i/4))+'Q'+(i%4+1);
        const first=(2024+Math.floor(i/4))+'-'+String(1+i%4*3).padStart(2,'0')+'-01';
        assert.equal(q.q,period);
        assert.equal(q.q,picks[i].q);
        assert.equal(q.asOf,picks[i].asOf);
        assert.ok(q.asOf<first);
        same(q.trainRet,picks[i].stats.ret);
        same(q.trainDd,picks[i].stats.dd);
        nav*=1+q.ret;closed+=q.count;
      });
      same(nav,1+v.stats.total);
      assert.equal(closed,v.stats.count);
      const weeks=csv(prefix+'-weeks.csv'),trades=csv(prefix+'-trades.csv');
      assert.equal(weeks.length,156);
      same(weeks.reduce((s,w)=>s+Number(w[1]),0)/weeks.length,v.stats.ret);
      same(weeks.reduce((s,w)=>s+Number(w[2]),0)/weeks.length,v.stats.dd);
      same(Math.min(...weeks.map(w=>+w[2])),v.stats.worst);
      assert.equal(trades.length,closed+v.stats.open);
      assert.equal(csv(prefix+'-daily.csv').length,doc.days);
      assert.equal(new Set(trades.map(t=>t[12].slice(0,10))).size,trades.length);
      for (const t of trades) {
        if(t[17]) assert.ok(t[17].slice(0,10)>t[12].slice(0,10));
        assert.ok(+t[14]%100===0);
      }
    }
  });
}
