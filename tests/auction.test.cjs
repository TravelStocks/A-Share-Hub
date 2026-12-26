'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {snapshot}=require('../monitor/build-auction.cjs');
const auction=require('../monitor/auction.js');
const archive=require('../monitor/impact-data/auction.json');
const day='2026-12-25';
function source(){
  const trend={};
  for(const [k,a,b] of [['SZ',1000,1500],['XD',2000,1900],['ZT',5,10],['DT',8,11],['DPLN',null,1000]]){
    trend[k]=[...Array(11).fill(a),...Array(5).fill(b)];
  }
  const stocks=[
    {name:'甲',code:'000001',kind:'broken',first:'09:25:00',last:'10:03:00',fund:88888,group:'概念甲'},
    {name:'乙',code:'000002',kind:'up',first:'09:30:00'},
    {name:'丙',code:'000003',kind:'down',last:'09:25:00',amount:12345},
    {name:'ST甲',code:'000004',kind:'up',first:'09:25:00'}
  ];
  return {day,stamp:'1500',trend,stocks,sectors:[{name:'示例',line:{'0920':-5,'0925':10,'0930':550}}]};
}
function quote(symbol,stamp='20261225092538',yuan=123459000,wan=12346){
  const f=Array(39).fill('');
  f[2]=symbol.slice(2);f[30]=stamp;f[35]='3000/123456/'+yuan;f[37]=wan;
  return 'v_'+symbol+'="'+f.join('~')+'";';
}

test('09:25 之前逐分裁断，不用后续涨停、成交额、板块数值',()=>{
  const d=source();
  d.updated=day+'T09:20:00+08:00';
  const early=auction.extract(d);
  assert.equal(early.series.SZ.filter(Number.isFinite).length,6);
  assert.equal(early.series.ZT.filter(Number.isFinite).length,0);
  assert.deepEqual(early.stocks,[]);
  assert.equal(early.sectors['示例'][10],null);
  delete d.updated;
  const closed=auction.extract(d);
  assert.deepEqual(closed.stocks.map(r=>r.code),['000001','000003']);
  assert.equal(closed.stocks[0].fund,undefined);
  assert.equal(closed.stocks[1].amount,undefined);
  assert.equal(closed.series.ZT[10],5);
  assert.equal(closed.series.ZTJE[10],null);
  assert.equal(Math.max(...closed.sectors['示例']),10);
});

test('沪深指数均需 09:25 至 09:29 的同日分笔与相符的金额单位',()=>{
  const sh=quote('sh000001'),sz=quote('sz399001','20261225092959');
  assert.ok(auction.parseQuote(sh+sz,day));
  for(const x of ['',quote('sz399001','20261224092538'),quote('sz399001','20261225092459'),
    quote('sz399001','20261225093000'),quote('sz399001',undefined,12345),quote('sz399001',undefined,0,0)]){
    assert.equal(auction.parseQuote(sh+x,day),null);
  }
});

test('同日竞价成交与次日对照值严格分开，校验上涨下跌和涨跌停',()=>{
  const d=source();
  const pm={date:day,now:{...d.trend,ZTJE:Array(11).fill('123456')}};
  const next={day:'2026-12-28',prevDay:day,stamp:'1500',
    comparison:{SZ:1500,XD:1900,ZT:10,DT:11,JJYZ:5,JJDT:8,JJFD:'35678',ZTJE:'99999'}};
  const row=snapshot(day,d,pm,next);
  assert.equal(row.series.JJFD[10],35678);
  assert.equal(row.series.ZTJE[10],123456);
  assert.equal(row.series.ZTJE[9],null);
  next.comparison.SZ=1499;
  pm.date='2026-12-24';
  const missing=snapshot(day,d,pm,next);
  assert.equal(missing.series.JJFD[10],null);
  assert.equal(missing.series.ZTJE[10],null);
  assert.deepEqual(auction.merge(row,missing),row);
  assert.throws(()=>snapshot('2026-12-24',d));
});

test('12 月 25 日真实存档与回放的涨跌、可核实名单和金额一致',async()=>{
  const r=archive[day],a=r.series;
  assert.deepEqual(['SZ','XD','ZT','DT','JJFD','ZTJE'].map(k=>a[k][10]),[1868,2774,3,10,1314289970,382615542]);
  assert.deepEqual(['up','down'].map(k=>r.stocks.filter(s=>s.side===k).length),[3,8]);
  assert.equal(r.quote,undefined);
  const d={day,stamp:'0930',replay:true,sectors:[],stocks:[]};
  const saved=global.fetch;
  let calls=0;
  global.fetch=async()=>{calls++;return Response.json(archive)};
  try{await Promise.all([auction.load(d),auction.load(d)]);await auction.load(d)}
  finally{global.fetch=saved}
  assert.equal(calls,1);
  assert.equal(auction.model({...d,stamp:'0920'}).series.ZT[10],null);
  assert.equal(auction.model(d).series.SZ[10],1868);
  const el={dataset:{},contains:()=>true},ctx={d,esc:s=>s};
  auction.render(el,ctx);
  assert.match(el.innerHTML,/3\.83 亿/);
  assert.match(el.innerHTML,/09:25 同期观察/);
  assert.match(el.innerHTML,/弱于同期 -945 家/);
  assert.match(el.innerHTML,/涨停股成交额 · 1 日/);
  assert.doesNotMatch(el.innerHTML,/成交额放大|成交额缩小/);
  assert.match(el.innerHTML,/缺少开盘前实测快照/);
  el.onclick({target:{closest:()=>({dataset:{auctionTick:'5'}})}});
  assert.match(el.innerHTML,/09:20 试撮合/);
  assert.match(el.innerHTML,/09:20 同期观察/);
  assert.doesNotMatch(el.innerHTML,/3\.83 亿/);
});

test('前 5 个交易日同分钟中位数，跳过个别缺数，不读未来或用远期补齐',()=>{
  const row=(day,n)=>({day,series:{SZ:{5:n+1,10:n+20},XD:{5:1,10:20},
    JJFD:{5:n,10:n*10},ZTJE:{5:n,10:n*100}}});
  const book={};
  for(const [i,date] of ['15','16','17','18','21','22'].entries()){
    const day='2026-12-'+date;
    book[day]=row(day,i+1);
  }
  Object.defineProperty(book,'2026-12-24',{enumerable:true,get(){throw Error('future')}});
  const today=row('2026-12-23',7);
  const [breadth,queue,turnover]=auction.compare(today,10,{},book);
  assert.deepEqual([breadth.n,breadth.median,breadth.signal],[5,4,'强于同期']);
  assert.deepEqual([queue.median,queue.signal,turnover.median,turnover.signal],[40,'封单放大',400,'成交额放大']);
  delete book['2026-12-21'];
  const history={'2026-12-21':{}};
  const early=auction.compare(today,5,history,book);
  assert.deepEqual([early[1].n,early[1].median,early[2].n],[4,3.5,0]);
  book['2026-12-16'].series.JJFD[10]=null;
  book['2026-12-17'].series.JJFD[10]=null;
  today.series.ZTJE[10]=null;
  const limited=auction.compare(today,10,history,book);
  assert.deepEqual([limited[1].n,limited[1].signal,limited[2].signal],[2,'样本不足','当时缺数']);
});
