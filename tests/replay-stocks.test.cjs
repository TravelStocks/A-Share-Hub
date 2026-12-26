const {test}=require('node:test');
const assert=require('node:assert/strict');
const {at}=require('../monitor/replay-stocks.js');
const {analyze}=require('../monitor/reseal.js');
const Ladder=require('../monitor/ladder.js');

const day='2026-12-25',code='600001';
const base={day,stamp:'1500',downMissing:false,events:[{time:'14:58:33',type:'回封',code}],stocks:[{
  code,name:'测试',kind:'up',group:'零部件',tags:['零部件'],st:false,limit:11,first:'09:30:17',
  last:'14:58:33',count:9,boards:5,fund:930000,price:11,pct:10,cap:11000000,
  floatCap:3200000,amount:200000,reason:'收盘分析',bidTime:'14:58:50',rebid:9
}]};
const make=(points,extra={})=>({[code]:{code,day,prev:10,limitUp:11,limitDown:9,points,...extra}});
const lines=make([['09:30',11],['09:31',10.7],['09:32',11],['09:33',10.6],['09:34',10.8]]);
const prior={day,prevDay:'2026-12-24',counts:{up:1},rows:[{code,kind:'up',boards:2}]};
const change=extra=>({...base,stocks:[{...base.stocks[0],...extra}]});

test('首封前不出现，当前分钟不泄露末封、最终高度、金额、封单和后续事件',()=>{
  const m=make([['09:30',10.1],['09:31',11],['09:32',10.72],['15:00',11]]);
  const s=change({first:'09:31:46'});
  assert.equal(at(s,m,'0930').stocks.length,0);
  const r=at(s,m,'0931',{},prior);
  assert.equal(r.stocks.length,1);
  const x=r.stocks[0];
  assert.deepEqual([x.first,x.last,x.price,x.boards,x.kind,x.count],
    ['09:31:46','09:31:46',11,3,'up',0]);
  assert.deepEqual([x.cap,x.floatCap,x.amount,x.fund,x.bidTime,x.rebid],Array(6).fill(null));
  assert.equal(x.reason,'');
  assert.deepEqual(r.events.map(e=>[e.time,e.type]),[['09:31:46','涨停']]);
  const alt=change({first:'09:31:46',last:'',name:'测试',kind:'broken',count:20,price:10.2,pct:2,boards:0});
  assert.deepEqual(at(alt,make(m[code].points.slice(0,2)),'0931',{},prior),r);
  assert.equal(base.stocks[0].last,'14:58:33');
});

test('分钟可见开板与回封兼容封板质量及梯队统计',()=>{
  const before=at(base,lines,'0931',{},prior);
  assert.deepEqual([before.stocks[0].kind,before.stocks[0].count,before.stocks[0].last],['broken',1,'']);
  const r=at(base,lines,'0932',{},prior);
  assert.deepEqual(r.events.map(e=>e.type),['回封','炸板','涨停']);
  assert.deepEqual([r.stocks[0].count,r.stocks[0].kind,r.stocks[0].last],[1,'up','09:32']);
  assert.equal(analyze({day,stamp:'0932',stocks:r.stocks},lines).rows[0].minutes,1);
  assert.equal(Ladder.analyze(null,{day,stocks:r.stocks}).height,3);
  assert.equal(at(base,lines,'0934').stocks[0].count,2);
  assert.equal(r.coverage.observed,1);
  assert.equal(r.coverage.levels,1);
});

test('首封同一分钟的低价不能反推炸板，下一分钟和实测快照仍可确认炸板',()=>{
  const s=change({first:'09:32:02'});
  const quotes=make([['09:32',10.99],['09:33',11],['09:34',10.9],['09:35',11]]);
  const r=at(s,quotes,'0933');
  assert.deepEqual([r.stocks[0].kind,r.stocks[0].count,r.stocks[0].last],['up',0,'09:32:02']);
  assert.deepEqual(r.events.map(e=>e.type),['涨停']);
  assert.deepEqual(at(s,quotes,'0935').events.map(e=>e.type),['回封','炸板','涨停']);
  const next=make([['09:32',10.99],['09:33',10.9],['09:34',11]]);
  const q=at(s,next,'0934');
  assert.equal(q.stocks[0].count,1);
  assert.equal(analyze({day,replay:true,stamp:'0934',stocks:q.stocks},next).rows[0].minutes,1);
  const measured=at(s,quotes,'0932',{'0932':{[code]:-1}});
  assert.equal(measured.stocks[0].kind,'broken');
  assert.equal(at(s,quotes,'0933',{'0932':{[code]:-1}}).stocks[0].count,1);
});

test('官方首封前短暂触价不启动计次，缺少首封记录时仍允许分钟推断',()=>{
  const quotes=make([['09:31',11],['09:32',10.97],['09:33',11]]);
  const s=change({first:'09:32:07'});
  assert.equal(at(s,quotes,'0931').stocks.length,0);
  assert.equal(at(s,quotes,'0933').stocks[0].count,0);
  assert.equal(at(change({first:''}),quotes,'0933').stocks[0].count,1);
});

test('板高来自前日名单，不从今天的收盘高度倒推；名单缺失时留空',()=>{
  const read=rows=>at(base,lines,'0930',null,rows).stocks[0].boards;
  assert.equal(read(prior.rows),3);
  assert.equal(read({rows:[],counts:{up:0}}),1);
  assert.equal(read([{code:'600002',kind:'up',boards:4}]),1);
  assert.equal(read({day,rows:[],counts:{up:1}}),null);
  assert.equal(read({...prior,day:'2026-12-24'}),null);
  assert.equal(read(null),null);
});

test('只采用同日、同分钟的实测封单，区分零、已封缺额与实测打开',()=>{
  const frames={'0930':{[code]:0},'0931':{[code]:null},'0932':{[code]:-1},'0934':{[code]:9800000}};
  const a=at(base,lines,'0930',{day,frames});
  assert.equal(a.stocks[0].fund,0);
  assert.equal(a.coverage.queues,1);
  const b=at(base,lines,'0931',frames);
  assert.deepEqual([b.stocks[0].kind,b.stocks[0].price,b.stocks[0].fund],['up',11,null]);
  const c=at(base,lines,'0932',frames);
  assert.deepEqual([c.stocks[0].kind,c.stocks[0].fund,c.stocks[0].price],['broken',null,null]);
  assert.equal(at(base,lines,'0930',{day:'2026-12-24',frames}).stocks[0].fund,null);
  assert.equal(at(base,lines,'0933',frames).stocks[0].fund,null);
  assert.equal(at(base,{},'0934',frames).stocks[0].fund,9800000);
});

test('错日、错股、重复冲突、缺档和超出限价都不会作为当时报价',()=>{
  for(const input of [
    make([['09:31',11]],{day:'2026-12-24'}),
    make([['09:31',11]],{code:'600002'}),
    make([['09:31',10.23],['09:31',10.9]]),
    make([['09:30',11],['09:32',10.95]]),
    make([['09:31',11.01]]),make([['09:31',8.99]]),
    {}
  ]){
    const r=at(base,input,'0931');
    assert.equal(r.stocks.length,0);
    assert.equal(r.coverage.missing,1);
    assert.equal(r.coverage.observed,0);
  }
  const g=at(base,make([['09:30',10.2],['09:32',11]]),'0932');
  assert.equal(g.stocks[0].last,'');
  assert.equal(g.events.some(x=>x.type==='回封'),false);
});

test('跌停仅按当时可见下限价；翘板后不留在跌停池，终盘封单不外泄',()=>{
  const d=change({kind:'down',first:'',last:'14:57:25',price:9,limit:9,boards:2});
  const m=make([['09:30',9.2],['09:31',9],['09:32',9.2],['09:33',9]]);
  assert.equal(at(d,m,'0930').stocks.length,0);
  const x=at(d,m,'0931').stocks[0];
  assert.deepEqual([x.kind,x.last,x.fund,x.boards],['down','09:31',null,null]);
  assert.equal(at(d,m,'0932').stocks.length,0);
  assert.deepEqual(at(d,m,'0933').events.map(x=>x.type),['跌停','翘板','跌停']);
  assert.equal(at(d,m,'0933').stocks[0].count,1);
});

test('跨午休按两段分时处理，拒绝休市及尚未到达的时刻，收盘直接还原档案',()=>{
  const s=change({first:'11:29:45'});
  const m=make([['11:29',11],['11:30',10.99],['13:00',11],['13:01',10]]);
  assert.equal(at(s,m,'1130').stocks[0].kind,'broken');
  assert.equal(at(s,m,'1300').stocks[0].kind,'up');
  assert.equal(at(s,m,'1300').stocks[0].last,'13:00');
  assert.equal(at(s,m,'1200').coverage.source,'missing');
  assert.equal(at({...s,stamp:'1130'},m,'1300').coverage.source,'missing');
  const end=at(s,m,'1500');
  assert.deepEqual(end.stocks,s.stocks);
  assert.deepEqual(end.events,s.events);
  assert.equal(end.coverage.source,'close');
});
test('跌停主概念随当前板块强度切换，不带入收盘强度排名',()=>{
  const d=change({kind:'down',first:'',group:'乙',tags:['甲','乙'],limit:9});
  d.sectors=[{name:'甲',strength:30,line:{'0931':500,'0932':30}},
             {name:'乙',strength:600,line:{'0931':40,'0932':600}}];
  const m=make([['09:30',9.8],['09:31',9],['09:32',9]]);
  assert.equal(at(d,m,'0931').stocks[0].group,'甲');
  assert.equal(at(d,m,'0932').stocks[0].group,'乙');
  assert.equal(at({...d,sectors:[]},m,'0931').stocks[0].group,'甲');
});

test('快照可补同分钟缺失成员，但不会重新纳入 ST 或伪造缺失股票的价格',()=>{
  const frames={'0930':{[code]:0,'000010':2500000,'000020':-1,'000030':-2}};
  const r=at(change({st:true}),lines,'0930',frames);
  assert.deepEqual(r.stocks.map(x=>x.code),['000010','000020']);
  assert.deepEqual(r.stocks.map(x=>x.price),[null,null]);
  assert.deepEqual([r.coverage.observed,r.coverage.queues],[2,1]);
});
