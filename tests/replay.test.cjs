// End-to-end minute projections with the real 12/25 ETF and prior-pool archives.
// An intentionally tiny stock pool exercises the boundaries without network access.
const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const {gunzipSync}=require('node:zlib');
const {prepare,times}=require('../monitor/replay.js');
const {sample}=require('../monitor/effect-model.js');
const {analyze}=require('../monitor/cycle.js');
const baseline=require('../monitor/impact-data/cycle.json');
const prior=require('../monitor/impact-data/2026-12-25.json');
const replay=require('../monitor/impact-data/replay-2026-12-25.json');
const funds=JSON.parse(gunzipSync(fs.readFileSync(require.resolve('../monitor/impact-data/frames-2026-12-25.json.gz'))));
const {etf:closing}=require('../monitor/impact-data/curves-2026-12-25.json');
const browser={window:{}};
vm.runInNewContext(fs.readFileSync(require.resolve('../monitor/hub-etf.js'),'utf8'),browser);
const etfAt=browser.window.HubETF.at;
const day='2026-12-25',prevDay='2026-12-24',code='600001',id='801012';
const resources={baseline,prevDay,prior,replay,funds,etfAt};
const ticker=(frame,symbol='510300')=>frame.etf.rows.find(x=>x.code===symbol);
const priorStock=frame=>frame.bundle.rows.find(x=>x.code==='002872');
function input(){
  const trend=Object.fromEntries(Object.entries(baseline[day]).map(([k,a])=>[k,[...Array(15).fill(null),...a]]));
  // This series has 256 values with no additional 13:00 observation.
  trend.DPLN=Array.from({length:256},(_,i)=>i*10);
  const sector={id,name:'板块甲',strength:-1061,net:-423039068,line:{1500:-1061},money:{1500:-423039068}};
  const stock={code,kind:'up',name:'甲',limit:11,first:'09:31:12',last:'15:00:00',
    group:'板块甲',boards:3,count:2,fund:12345678,price:11};
  const data={day,stamp:'1500',stocks:[stock],sectors:[sector],trend,events:[{time:'15:00:00',code,type:'回封'}]};
  const minutes={[code]:{code,day,prev:10,limitUp:11,limitDown:9,
    points:[['09:30',10],['09:31',11],['09:32',10.9],['09:33',10.8],['15:00',11]]}};
  return {data,minutes};
}

test('拖回早盘时撤销后续股票、事件、分时和高点，不污染原始收盘记录',()=>{
  const source=input(),copy=structuredClone(source);
  const {frame}=prepare(source,resources);
  const morning=frame('0932');
  assert.equal(morning.snap.stocks[0].kind,'broken');
  assert.ok(morning.snap.events.every(x=>x.time<'09:33'));
  assert.deepEqual(morning.lines[code].points,source.minutes[code].points.slice(0,3));
  const p=priorStock(morning);
  assert.deepEqual([p.prev,p.price,p.high,p.source],[7.82,7.94,7.99,'minute']);
  assert.equal(sample(morning.bundle,morning.snap).all.n,85);
  assert.equal(priorStock(frame('0930')).high,7.72);
  const end=frame('1500');
  assert.equal(priorStock(end).high,8.42);
  assert.equal(end.snap.stocks[0].fund,12345678);
  assert.deepEqual(end.snap.events,source.data.events);
  assert.deepEqual(frame('0932'),morning);
  const open=frame('0930');
  assert.equal(open.snap.stocks.length,0);
  assert.deepEqual(open.lines,{});
  assert.deepEqual(source,copy);
});

test('跨午休的交易分钟、成交额和 ETF 各自对齐，15:00 保留收盘成交额',()=>{
  const {frame}=prepare(input(),resources);
  for(const [stamp,n,amount,etfTime,price] of [
    ['0930',16,150,'09:30',funds.etf['510300'].prices[0]],
    ['1130',136,1350,'11:30',3.99],['1300',137,1350,'11:30',3.99],
    ['1301',138,1360,'13:01',3.989],['1500',257,2550,'15:00',3.978]
  ]){
    const f=frame(stamp);
    assert.equal(f.snap.stamp,stamp);
    assert.equal(f.snap.trend.DPLN.length,n);assert.equal(f.snap.trend.DPLN.at(-1),amount);
    assert.equal(f.snap.trend.ZT.length,n);
    assert.equal(f.snap.comparison.ZT,baseline[prevDay].ZT[n-16]);
    assert.equal(f.etf.stamp,etfTime);assert.equal(ticker(f).price,price);
  }
  assert.equal(frame('1301').etf.period,'11:26–13:01');
  assert.equal(frame('0930').etf.rows[0].amount5,null);
  assert.equal(analyze(frame('1500').snap,baseline).score,100/12);
});

test('ETF 异动只计截至选定时刻的记录，单分钟、近五分及收盘结果可核对',()=>{
  const {frame}=prepare(input(),resources);
  const one=ticker(frame('0939')),s=funds.etf['510300'];
  assert.equal(one.events,1);assert.equal(one.lastEvent,'09:39');assert.equal(one.eventAmount,136312539);
  assert.equal(one.amount5,(s.cents[9]-s.cents[4])/100);
  assert.equal(one.ratio5,one.amount5/s.base5[9]);
  const a=frame('1500');
  assert.equal(a.etf.rows.length,8);
  for(const saved of closing.rows){
    const current=ticker(a,saved.code);
    for(const k of ['events','amount','amount5','price','base5','ratio5','eventAmount','lastEvent'])
      assert.equal(current[k],saved[k],saved.code+' '+k);
  }
  const before=ticker(frame('0938'));
  assert.equal(before.events,0);assert.equal(before.alerts.length,0);assert.equal(before.lastEvent,null);
  assert.equal(before.eventAmount,0);
  const noBase={...s,base5:null,alerts:null};
  const raw=etfAt(day,{'510300':noBase},'0939').rows[0];
  assert.equal(raw.events,null);assert.equal(raw.ratio5,null);assert.equal(raw.amount5,one.amount5);
});

test('板块分时按已核验的同日曲线补缺，只输出已到达的点',()=>{
  const {frame}=prepare(input(),resources);
  const early=frame('0932').snap.sectors[0];
  assert.equal(early.net,17440000);assert.equal(early.strength,-18);
  assert.deepEqual(early.line,{'0930':-133,'0931':-241,'0932':-18});
  assert.equal(Object.keys(early.money).length,3);
  assert.equal(frame('1500').snap.sectors[0].net,-423039068);
  const source=input();
  source.data.sectors[0].money['0930']=1;
  source.data.sectors[0].strength=0;
  const bad=prepare(source,resources).frame('0932').snap.sectors[0];
  assert.equal(bad.net,null);assert.equal(bad.strength,null);
  assert.deepEqual(bad.money,{'0930':1});
});

test('前一交易日名单、价格表、证券分钟线和 ETF 归档均按日期及网格隔离',()=>{
  const source=input();
  source.minutes[code].day=prevDay;
  const mismatched=prepare(source,{...resources,funds:{...funds,day:prevDay},replay:{...replay,prevDay:'2026-12-23'}});
  const f=mismatched.frame('0932');
  assert.equal(f.etf.rows.length,0);assert.deepEqual(f.lines,{});
  assert.equal(f.snap.sectors[0].net,null);
  assert.equal(priorStock(f).price,null);assert.equal(priorStock(f).high,null);
  for(const wrong of [{day:prevDay},{prevDay:day},{prevDay:'2026-12-23'}]){
    const model=prepare(input(),{...resources,prior:{...prior,...wrong}});
    assert.equal(model.frame('0932').bundle,null);
    assert.equal(model.frame('1500').bundle,null);
  }
  const ticks=times.slice().reverse();
  const stale=prepare(input(),{...resources,funds:{...funds,ticks},replay:{...replay,ticks}}).frame('0930');
  assert.equal(stale.etf.rows.length,0);
  assert.equal(stale.snap.sectors[0].net,null);
  assert.equal(priorStock(stale).price,null);
});

test('缺失前段分钟价时保留该时点价格但不计算当日高点，缺当前价时不借收盘价',()=>{
  const prices=structuredClone(replay.prices);
  prices['002872'][1]=null;
  const {frame}=prepare(input(),{...resources,replay:{...replay,prices}});
  assert.equal(priorStock(frame('0931')).price,null);
  const later=priorStock(frame('0932'));
  assert.equal(later.price,7.94);assert.equal(later.high,null);
  const a=prepare(input(),{...resources,replay:null}).frame('0932');
  assert.equal(sample(a.bundle,a.snap).all.n,0);
});

test('提前、休市、盘后和不完整收盘档案不可回放',()=>{
  const source=input(),{frame}=prepare(source);
  for(const t of ['0929','1131','1230','1501','09:30',''])assert.throws(()=>frame(t));
  assert.deepEqual(frame('0932').snap.comparison,{});
  source.data.stamp='1459';
  assert.throws(()=>prepare(source));
});
