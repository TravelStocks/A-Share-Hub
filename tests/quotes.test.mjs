import test from 'node:test';
import assert from 'node:assert/strict';
import {watchQuotes} from '../masters/quotes.mjs';

const time=(hms,d='2026-12-28')=>Date.parse(d+'T'+hms+'+08:00');
const record=(rows,target='2026-12-28',day='2026-12-25')=>({day,target,rows});
const row=(code='002104',close=10)=>({code,close});
const quote=(code,fields={})=>({code,day:'2026-12-28',time:'100000',prev:10,open:10,low:9.9,high:10.6,close:10.5,change:5,...fields});
const parser=async()=>JSON.parse;

test('只订阅今天适用的沪深 A 股，合并同代码且只输出价格、涨幅、时间',async t=>{
  const f=t.mock.method(globalThis,'fetch',async()=>Response.json({
    sz002104:quote('002104'),sh600293:quote('600293'),sz300001:quote('300001')
  }));
  const rec=[record([row(),row('600293'),row('900001'),row('123'),row('510300')]),
    record([row()]),record([row('300001')],'2026-12-29')];
  const q=await watchQuotes(rec,time('10:00:30'),parser);
  assert.equal(f.mock.callCount(),1);
  assert.equal(f.mock.calls[0].arguments[0],'https://qt.gtimg.cn/q=sz002104,sh600293');
  assert.deepEqual([...q.keys()],['002104','600293']);
  assert.deepEqual(q.get('002104'),{price:10.5,change:5,time:'10:00:00'});
});

test('日期、昨收、涨跌幅、时效、代码、价格区间不符均不显示',async t=>{
  const bad=[{day:'2026-12-25'},{prev:9.99},{change:3},{time:'095700'},{time:'100100'},
    {code:'600001'},{low:10.1},{open:0},{time:'096099'}];
  const rows=bad.map((_,i)=>row('60000'+i));
  const table=Object.fromEntries(rows.map((r,i)=>['sh'+r.code,quote(r.code,bad[i])]));
  t.mock.method(globalThis,'fetch',async()=>Response.json(table));
  assert.equal((await watchQuotes([record(rows)],time('10:00:30'),parser)).size,0);
});

test('周末、假期、午休、盘前盘后、过期预案和冲突昨收不加载外部模块或报价',async t=>{
  const f=t.mock.method(globalThis,'fetch',async()=>Response.json({}));
  const load=t.mock.fn(parser);
  for(const [hms,day] of [['09:25:00'],['11:30:00'],['12:59:59'],['15:00:00'],['10:00:00','2026-12-26'],['10:00:00','2027-01-01']]){
    const q=await watchQuotes([record([row()],day)],time(hms,day),load);
    assert.equal(q.size,0);
  }
  await watchQuotes([record([row()],'2026-12-25')],time('10:00:00'),load);
  await watchQuotes([record([row()]),record([row('002104',11)])],time('10:00:00'),load);
  assert.equal(f.mock.callCount(),0);
  assert.equal(load.mock.callCount(),0);
});

test('午后不展示上午报价，接口或解析异常返回空表',async t=>{
  const records=[record([row()])],at=time('13:00:30');
  const mock=t.mock.method(globalThis,'fetch',async()=>Response.json({sz002104:quote('002104',{time:'113000'})}));
  assert.equal((await watchQuotes(records,at,parser)).size,0);
  mock.mock.mockImplementation(async()=>new Response('',{status:503}));
  assert.equal((await watchQuotes(records,at,parser)).size,0);
  mock.mock.mockImplementation(async()=>new Response('invalid'));
  assert.equal((await watchQuotes(records,at,parser)).size,0);
  assert.equal((await watchQuotes(records,at,async()=>{throw Error()})).size,0);
});
