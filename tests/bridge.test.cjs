const {test}=require('node:test');
const assert=require('node:assert/strict');
const bridge=require('../bridge.js');
const ctx={day:'2026-12-25',theme:'数字经济 / AI+&5G',stock:'002104',fund:'510300',pool:'back'};
const site='https://travelstocks.github.io/';
test('all four routes retain valid dates, encoded themes and leading zeros',()=>{
  for(const key of ['monitor','resonance','radar','etf']){
    const hash=bridge.route(key,ctx);
    assert.equal(hash.startsWith('#'+key+'/2026-12-25?'),true);
    assert.deepEqual(bridge.parse(hash),ctx);
    assert.equal(bridge.route(key,{}),'#'+key);
    assert.equal(bridge.parse('#'+key+'?stock=000001').stock,'000001');
  }
  assert.equal(bridge.parse('#masters/2026-12-25/laiqu'),null);
  assert.equal(bridge.parse('#apps'),null);
});
test('playback time survives toolbar navigation and only the monitor consumes it',()=>{
  for(const at of ['0930','1032','1130','1300','1459','1500']){
    const playback={...ctx,at};
    for(const key of ['monitor','radar','resonance','etf']){
      const hash=bridge.route(key,playback);
      const restored=bridge.parse(hash);
      assert.deepEqual(restored,playback);
      assert.equal(bridge.target(site,key,restored).searchParams.get('at'),key==='monitor'?at:null);
    }
  }
  for(const at of ['0929','1131','1200','1260','1501','10:32','<1032>','10320'])
    assert.deepEqual(bridge.clean({...ctx,at}),ctx);
  assert.equal(bridge.parse('#monitor/2026-02-29?at=1032').at,undefined);
  assert.equal(bridge.route('monitor',{at:'1032'}),'#monitor');
});
test('only route date and valid selections are forwarded',()=>{
  assert.deepEqual(bridge.parse('#monitor/2026-02-29?day=2026-12-25&theme=%3Ctag%3E&stock=x&pool=bad&fund=0000'),bridge.clean());
  assert.equal(bridge.route('monitor',{day:'2024-02-29',pool:'up'}),'#monitor/2024-02-29?pool=up');
  assert.equal(bridge.parse('#monitor?theme=机器人概念').theme,'机器人概念');
  assert.equal(bridge.route('monitor',{theme:'1'.repeat(90)}),'#monitor');
});
test('each app receives only its supported parameters',()=>{
  const url=(key,c=ctx)=>bridge.target(site,key,c);
  assert.equal(url('etf').searchParams.get('date'),ctx.day);
  assert.equal(url('etf').searchParams.get('fund'),ctx.fund);
  assert.equal(url('etf').searchParams.get('stock'),ctx.stock);
  assert.equal(url('radar').search,'?date=2026-12-25');
  assert.equal(url('resonance').search,'?date=2026-12-25&view=market');
  assert.equal(url('resonance',{}).href,site);
  const {day,...values}=ctx;
  assert.deepEqual(Object.fromEntries(url('monitor').searchParams),{date:day,...values});
});
test('prefer an exact match over a normalized concept name',()=>{
  const a={dataset:{theme:'机器人'}},b={dataset:{topic:'机器人概念'}};
  assert.equal(bridge.lookup([a,b],'机器人概念'),b);
  assert.equal(bridge.lookup([b],'机器人'),b);
  assert.equal(bridge.lookup([a],'工业机器人'),undefined);
});
