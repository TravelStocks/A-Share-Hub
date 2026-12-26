const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {createHash} = require('node:crypto');
const folder = join(__dirname,'../frontier');
const read = file => readFileSync(join(folder,file),'utf8').replace(/^\uFEFF/,'');
const data = JSON.parse(read('results.json'));
const frozen = JSON.parse(read('frozen.json'));
const near = (a,b) => assert.ok(Math.abs(a-b)<1e-8, String(a)+' vs '+b);
test('all three independent accounts and coverage metadata are accessible',()=>{
  assert.deepEqual(Object.keys(data.models),['moon','bibabu','laiqu']);
  assert.equal(data.days,read('quality.csv').trim().split('\n').length-1);
  for (const file of ['gaps.csv','method.md','sensitivity.csv']) assert.ok(read(file).length>100);
});
for(const [id,model] of Object.entries(data.models)) {
  test(id+' ledger, weekly results, independent test and search provenance',()=>{
    assert.equal(model.dimensions.length,7);
    assert.equal(model.curve.length,data.days);
    assert.equal(model.tested,frozen[id].n);
    assert.equal(createHash('sha256').update(readFileSync(join(folder,id+'-trials.csv'))).digest('hex'),frozen[id].file_sha256);
    for(const part of ['full','test']) {
      const s=model.stats[part], held=part==='test', q=held?model.testCurve:model.curve;
      const ledger=held?model.testTrades:model.trades;
      const prefix=id+(held?'-test-':'-');
      assert.equal(q.at(-1)[0],data.end);
      if(held) assert.ok(q.every(r=>r[0].startsWith('2026-')));
      near(q.at(-1)[1],1+s.total);
      assert.equal(ledger.filter(t=>t.exit).length,s.count);
      for(const t of ledger){
        if(t.exit)assert.ok(t.exit.slice(0,10)>t.entry.slice(0,10));
        assert.ok(t.weight<=model.params.weight+1e-8);
      }
      const weeks=read(prefix+'weeks.csv').trim().split(/\r?\n/).slice(1).map(r=>r.split(',').slice(1).map(Number));
      assert.equal(weeks.length,s.weeks);
      near(weeks.reduce((a,b)=>a+b[0],0)/s.weeks,s.ret);
      near(weeks.reduce((a,b)=>a+b[1],0)/s.weeks,s.dd);
      near(Math.min(...weeks.map(w=>w[1])),s.worst);
      near(weeks.at(-1).at(-1),1+s.total);
    }
  });
}
