'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const zlib=require('node:zlib');
const M=require('../etf/model.js');
const codes=['510300','510330','588080'];
const funds=codes.map((code,i)=>({code,name:'测试'+i,index:'测试'}));
const dates=['2026-12-25','2026-12-24','2026-12-23','2026-12-22','2026-12-21'];
const point=(i,v=1000,p=1,average=p)=>[M.clock(i).replace(':',''),p,v,Math.round(average*v*10000)/100];
function archive(){
  return dates.map((date,n)=>({date,funds:Object.fromEntries(codes.map(code=>[code,{
    prev:1,points:Array.from({length:241},(_,i)=>point(i,[1000,500,750,1250,3500][n]))
  }]))}));
}
const rows=(d,n=0)=>d[0].funds[codes[n]].points;
const single=days=>M.build(days,funds,1,{amount:100});
test('ETF trading clock removes lunch and preserves the opening and closing auctions for charts only',()=>{
  assert.equal(M.clock(0),'09:30');
  assert.equal(M.clock(120),'11:30');
  assert.equal(M.clock(121),'13:01');
  assert.equal(M.slot('13:00'),-1);
  assert.equal(M.slot('1443'),223);
  assert.equal(M.slot('14:43'),223);
  assert.equal(M.clock(240),'15:00');
  const ds=archive();
  for(const i of [0,1,237,238,239,240])rows(ds)[i]=point(i,600000);
  const board=M.build(ds,funds);
  assert.equal(board.funds[0].bars.length,241);
  assert.deepEqual(board.events.map(x=>x.slot),[237,1]);
  assert.equal(board.funds[0].amount,60000000*6+100000*235);
  assert.equal(board.funds[0].bars[0].eligible,false);
  assert.equal(board.funds[0].bars.at(-1).eligible,false);
  ds[0].closedUntil='14:56';
  assert.deepEqual(M.build(ds,funds).events.map(x=>x.slot),[1]);
});
test('ETF compares the same minute across distinct, past, completed trading days only',()=>{
  const ds=archive();
  rows(ds)[1]=point(1,10000);
  assert.equal(single(ds).events[0].multiple,10);
  ds[4].date='2026-12-03';
  const event=single(ds).events[0];
  assert.equal(event.count,3);
  assert.equal(event.base,750);
  ds[3].date='2026-12-28';
  assert.equal(single(ds).events.length,0);
  ds[3].date=dates[1];
  assert.equal(single(ds).events.length,0);
  ds[3].date=dates[3];
  ds[3].funds[codes[0]].points.pop();
  assert.equal(single(ds).events.length,0);
  const zero=archive();
  for(const day of zero.slice(1))day.funds[codes[0]].points[1]=point(1,0);
  rows(zero)[1]=point(1,5000000);
  assert.equal(single(zero).events.length,0);
  assert.equal(single(zero).funds[0].bars[1].multiple,null);
});
test('ETF multi-minute bars use matched sums, truncate at 14:57 and reject unfinished intervals',()=>{
  const days=archive();
  rows(days)[237]=point(237,1000000);
  for(const step of [5,15]){
    const model=M.build(days,funds,step);
    const last=model.events[0];
    assert.equal(last.time,'14:57');
    assert.equal(last.start,step===5?'14:56':'14:46');
    assert.equal(last.base,(step-3)*1000);
    assert.equal(last.volume,1000000+(step-4)*1000);
    assert.ok(!model.funds[0].bars.some(x=>x.start<='11:30'&&x.time>'11:30'));
    assert.equal(model.funds[0].volume,M.build(days,funds).funds[0].volume);
  }
  rows(days)[236]=point(236,1000000);
  rows(days).length=237;
  const partial=M.build(days,funds,5).funds[0].bars.at(-1);
  assert.equal(partial.complete,false);
  assert.equal(partial.alert,false);
  assert.equal(partial.slot,236);
});
test('ETF direction samples, fallback price signals and same-time buyer counts are distinct',()=>{
  const days=archive();
  for(let n=0;n<3;n++)rows(days,n)[2]=point(2,1200000,1,0.999);
  rows(days)[1]=point(1,650000,1,1.001);
  const flows={date:dates[0],funds:Object.fromEntries(codes.map((code,n)=>[code,{
    points:[['0932',[550,450,200][n],[450,550,800][n],400]]
  }]))};
  const result=M.build(days,funds,1,{sync:2},flows);
  const [one,two,three]=result.funds.map(x=>x.bars[2]);
  assert.equal(one.signal,'主动扫货');
  assert.equal(two.signal,'托底承接');
  assert.equal(three.signal,'主动砸盘');
  assert.equal(one.buyPct,55);
  assert.equal(three.clue,false);
  assert.equal(two.clue,true);
  assert.equal(one.synchronous,true);
  assert.equal(one.sync,3);
  assert.equal(one.buyCount,2);
  assert.equal(one.streak,2);
  assert.equal(one.fallback,false);
  const fallback=result.funds[0].bars[1];
  assert.equal(fallback.buyPct,null);
  assert.equal(fallback.signal,'主动扫货');
  assert.equal(fallback.fallback,true);
  assert.equal(fallback.clue,false);
  flows.date=dates[1];
  assert.equal(M.build(days,funds,1,{},flows).funds[0].bars[2].buyPct,null);
});
test('ETF verified December 25 archive matches the published default volume totals',()=>{
  const dir=path.join(__dirname,'../etf');
  const read=name=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir,name+'.json.gz'))));
  const pool=JSON.parse(fs.readFileSync(path.join(dir,'funds.json')));
  const days=dates.map(date=>read('data/'+date));
  const result=M.build(days,pool);
  assert.equal(result.funds.length,64);
  assert.equal(result.events.length,108);
  assert.equal(new Set(result.events.map(e=>e.code)).size,11);
  assert.equal(new Set(result.events.filter(e=>e.synchronous).map(e=>e.time)).size,30);
  assert.equal(new Set(result.events.map(e=>e.time)).size,71);
  assert.equal((result.events.reduce((s,e)=>s+e.amount,0)/1e8).toFixed(2),'205.50');
  const event=result.events[0];
  assert.equal(event.time,'14:56');
  assert.equal(event.code,'510330');
  assert.equal(event.volume,529148);
  assert.equal(event.base,6648.5);
  assert.equal(event.streak,3);
  assert.equal(event.average.toFixed(5),'4.15904');
  assert.equal(event.multiple.toFixed(1),'79.6');
  assert.equal(event.pct.toFixed(2),'0.07');
  const selected=result.funds.find(f=>f.code==='588080');
  assert.equal(selected.price,1.264);
  assert.equal(selected.events.length,7);
  assert.equal((selected.amount/1e8).toFixed(2),'39.97');
  assert.equal(selected.bars.at(-1).avg.toFixed(3),'1.269');
});
test('ETF 1, 5 and 15 minute totals and buyer clues match the December 25 replay',()=>{
  const dir=path.join(__dirname,'../etf');
  const read=name=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir,name+'.json.gz'))));
  const pool=JSON.parse(fs.readFileSync(path.join(dir,'funds.json')));
  const days=dates.map(date=>read('data/'+date));
  const flows=read('flows/'+dates[0]);
  const money=events=>(events.reduce((total,e)=>total+e.amount,0)/1e8).toFixed(2);
  for(const [period,count,amount,stocks,moments,sync,buys,value] of [
    [1,108,'205.50',11,71,30,55,'139.04'],
    [5,31,'185.52',6,16,13,19,'125.94'],
    [15,13,'175.01',3,7,6,7,'71.11']
  ]){
    const {events}=M.build(days,pool,period,{},flows);
    assert.equal(events.length,count);
    assert.equal(money(events),amount);
    assert.equal(new Set(events.map(e=>e.code)).size,stocks);
    assert.equal(new Set(events.map(e=>e.time)).size,moments);
    assert.equal(new Set(events.filter(e=>e.synchronous).map(e=>e.time)).size,sync);
    const clues=events.filter(e=>e.clue);
    assert.equal(clues.length,buys);
    assert.equal(money(clues),value);
    if(period===1){
      const sales=events.filter(e=>e.sell/(e.buy+e.sell+e.unknown)>.5);
      assert.equal(sales.length,6);
      assert.equal(new Set(sales.map(e=>e.code)).size,5);
    }
  }
});

test('ETF daily aggregates cover matching sessions in all three periods without inventing missing tapes',()=>{
  const daily = require('../etf/daily.json');
  const recorded = require('../etf/data/index.json');
  const dates = daily.rows.map(row=>row.date);
  assert.equal(new Set(dates).size,89);
  assert.deepEqual(dates,[...dates].sort());
  assert.ok(dates.includes('2026-12-17'));
  assert.equal(recorded.days.includes('2026-12-17'),false);
  for(const [key,amount] of [['rows',205.50],['rows5',185.52],['rows15',175.01]]){
    assert.deepEqual(daily[key].map(r=>r.date),dates);
    assert.equal(daily[key].find(r=>r.date==='2026-12-25').total,Math.round(amount*1e8));
    for(const {date,total,parts} of daily[key]){
      assert.equal(parts.length,3);
      assert.ok(parts.every(v=>v>=0&&Number.isFinite(v)));
      assert.ok(Math.abs(parts.reduce((a,b)=>a+b,0)-total)<=1e6,date+' '+key);
    }
  }
});

test('ETF alert groups respect the lunch break and the sampled direction weights traded units',()=>{
  const bars = [118,120,121,123,128].map(slot=>({code:'510300',slot}));
  assert.deepEqual(M.waves(bars).map(w=>w.length),[2,2,1]);
  const current={complete:true, fallback:false, buy:300, sell:0,average:3};
  const other={...current,buy:0,sell:200,average:2};
  assert.deepEqual(M.direction([current,other,{...current,complete:false}]),{count:2,net:100,pct:50});
  assert.equal(M.direction([{...current,fallback:true}]).pct,null);
});

test('Core six select one traded ETF per index and match December 31 directional observations',()=>{
  const read=name=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname,'../etf/'+name+'.json.gz'))));
  const days=['31','30','29','28','25'].map(day=>read('data/2026-12-'+day));
  const pool=require('../etf/funds.json');
  const {funds}=M.build(days,pool,1,{},read('flows/2026-12-31'));
  const expected=['510300','510050','510500','512100','588080','159915'];
  const held=Object.fromEntries([...expected,'510330','159919'].map(c=>[c,true]));
  const selected=M.leaders(funds,held);
  assert.deepEqual(selected.map(f=>f.code),expected);
  assert.deepEqual(selected.map(f=>M.direction(f.bars).pct.toFixed(1)),['78.6','55.3','48.1','54.2','53.3','59.8']);
});
