import test from 'node:test';
import assert from 'node:assert/strict';
import {verifyDay} from '../masters/outcomes.mjs';

const sample=(code='600001')=>({code,name:'样本',close:10,lo:9.8,hi:10.1});
const first=d=>[d,'10','10','10.50','9.60'];
const second=d=>[d,'10.20','10.50','11.00','10.10'];
function quote(symbol,bars,extra={}){
  return Response.json({code:0,data:{[symbol]:{day:bars,...extra}}});
}
function params(url){
  const [sym,period,d,n,,adjust]=new URL(url).searchParams.get('param').split(',');
  assert.equal(period,'day');
  assert.equal(adjust,'');
  return {sym,d,n};
}

test('周末两侧相邻交易日、边界重叠、原始百分数、并发上限及会话缓存',async t=>{
  let active=0,peak=0,calls=0;
  t.mock.method(globalThis,'fetch',async url=>{
    const {sym,d,n}=params(url);
    active++;calls++;peak=Math.max(peak,active);
    await new Promise(resolve=>setTimeout(resolve,sym==='sh600001'?15:1));
    active--;
    return quote(sym,[first('2024-01-04'),first(d),second(n)]);
  });
  const rows=['600001','000001','300001','688001','002001','600001'].map(sample);
  rows[2].hi=10.09;
  const run=()=>verifyDay('2024-01-05','2024-01-08',rows);
  const [res,again]=await Promise.all([run(),run()]);
  assert.deepEqual(res,again);
  assert.deepEqual(res.map(r=>r.code),rows.map(r=>r.code));
  assert.equal(peak,3);
  assert.equal(calls,6);
  assert.equal(res[0].overlap,true);
  assert.equal(res[2].overlap,false);
  assert.ok(Math.abs(res[0].change-5)<1e-8);
  assert.match(res[1].url,/sz000001/);
  rows[0].lo=10;rows[0].hi=10.09;
  assert.equal((await run())[0].overlap,false);
  assert.equal(calls,6);
});

test('指数显示跳过一个交易日时不请求个股',async t=>{
  let calls=0;
  t.mock.method(globalThis,'fetch',async url=>{
    const {sym,d,n}=params(url);
    calls++;
    return quote(sym,[first(d),first('2024-01-10'),second(n)]);
  });
  const r=await verifyDay('2024-01-09','2024-01-11',[sample(),sample('300001')]);
  assert.equal(calls,1);
  assert.ok(r.every(q=>q.change===null&&q.overlap===null&&q.reason.includes('跨交易日')));
});

test('个别停牌、收盘不符、复权数据、网络错误及无效价格均单独降级',async t=>{
  let failures=0;
  t.mock.method(globalThis,'fetch',async url=>{
    const {sym,d,n}=params(url);
    if(sym==='sh600002')return quote(sym,[first(d)]);
    if(sym==='sh600003')return quote(sym,undefined,{qfqday:[first(d),second(n)]});
    if(sym==='sh600004'&&!failures++)return new Response('',{status:501});
    if(sym==='sh600005')return quote(sym,[first(d),[n,12,9,11,10]]);
    return quote(sym,[first(d),second(n)]);
  });
  const rows=[sample(),sample('600002'),sample('600003'),sample('600004'),sample('600005'),
    {...sample(),close:9.99},{...sample(),lo:null},sample('000000?'),{...sample(),close:null}];
  const run=()=>verifyDay('2024-01-11','2024-01-12',rows);
  const r=await run();
  assert.equal(r[0].close,10.5);
  assert.ok(r.slice(1).every(q=>q.change===null&&q.overlap===null&&q.reason));
  assert.match(r[5].reason,/收盘价不符/);
  assert.equal(failures,1);
  assert.equal((await run())[3].close,10.5);
  assert.equal(failures,2);
});

test('无下一期、日期无效和当日尚未收盘均不联网',async t=>{
  t.mock.method(Date,'now',()=>Date.parse('2024-01-16T14:59:59+08:00'));
  const stub=t.mock.method(globalThis,'fetch',async()=>{throw Error('不应请求')});
  for(const next of [null,'2024-01-16','2024-01-17','2024-01-12','2024-02-30']){
    const [r]=await verifyDay('2024-01-15',next,[sample()]);
    assert.equal(r.change,null);
    assert.equal(r.overlap,null);
    assert.ok(r.reason);
  }
  assert.equal(stub.mock.callCount(),0);
});

test('当日收盘后还要核对行情时间和收盘价',async t=>{
  t.mock.method(Date,'now',()=>Date.parse('2024-01-17T15:05:00+08:00'));
  t.mock.method(globalThis,'fetch',async url=>{
    const {sym,d,n}=params(url);
    const a=[];
    a[30]=sym==='sh600002'?'20240117145700':'20240117150003';
    a[3]=sym==='sh600003'?'10.40':'10.50';
    return quote(sym,[first(d),second(n)],{qt:{[sym]:a}});
  });
  const results=await verifyDay('2024-01-16','2024-01-17',[sample(),sample('600002'),sample('600003')]);
  assert.equal(results[0].close,10.5);
  assert.ok(results.slice(1).every(r=>r.reason.includes('收盘待确认')&&r.change===null));
});
