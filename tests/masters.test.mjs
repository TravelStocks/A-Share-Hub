import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {compare,counts,moonDay,readProfile,sample,desc} from '../masters/model.mjs';
import {cn} from '../masters/source.mjs';
import * as view from '../masters/views.mjs';
const text=path=>readFileSync(new URL('../'+path,import.meta.url),'utf8');
const day='2026-12-24',next='2026-12-25';
const item=(code,plan=false)=>({name:'测试证券',code,group:'组一',mode:'测试',reason:'<img src=x>',size:plan?5:0,lo:10,hi:11});
const period=rows=>({day,label:'观察',cap:10,reason:'市场记录',rows});
const profile=(id,days)=>readProfile({...sample,id,name:id,days},next);
const read=(p,k)=>p.days.get(k);

test('相同证券按六位代码合并，缺失日期不算空仓',()=>{
  const p=profile('one',[period([item('000001',true),item('000002')])]);
  const q=profile('two',[period([item('000001')])]);
  const r=profile('three',[{...period([]),day:next}]);
  const data=[p,q,r].map(p=>read(p,day));
  assert.equal(counts(data[2]),null);
  assert.deepEqual(compare(data).map(q=>q.hits),[2,1]);
  assert.deepEqual(compare(data,true).map(q=>q.hits),[1]);
  const html=view.comparison([p,q,r],p,day,null,read,false,false);
  assert.match(html,/有效策略 2 套 · 共同入选 1 只/);
  assert.match(html,/缺少当日记录/);
  assert.doesNotMatch(html,/NaN|undefined/);
  assert.match(view.lineup([p,q,r],p,day,read),/当日无记录/);
  assert.match(view.inspector(data[0].rows[0],data[0]),/&lt;img src=x&gt;/);
});
test('相邻期对照和独立计划筛选',()=>{
  const p=profile('daily',[period([item('000001',true),item('000002')]),
    {...period([item('000002'),item('000003',true)]),day:next}]);
  const render=plans=>view.comparison([p],p,next,day,read,plans,false);
  assert.match(render(false),/本期新增 1 只 · 两期保留 1 只 · 本期移出 1 只/);
  assert.match(render(true),/两期保留 0 只/);
  assert.deepEqual(desc([day,next,day,'2026-02-29']),[next,day]);
});
test('拒绝冒名、重复、未来记录和越界仓位，支持空观察名单',()=>{
  assert.equal(readProfile(sample,next).days.get(next).rows.length,0);
  const r=item('000001');
  for(const changes of [{id:'moon'},{name:'乌江望月'},{days:[period([]),period([])]},
    {days:[{...period([]),day:'2026-12-28'}]},{days:[period([r,r])]},
    {days:[period([item('000000')])]},{days:[period([{...r,size:20}])]},
    {days:[period([{...r,hi:9}])]}]){
    assert.throws(()=>readProfile({...sample,...changes},next));
  }
});
test('历史归档和延迟行情不能把计划计作盘中触发',()=>{
  const s={day,up:600,down:400,zt:40,dt:8,broken:10,count:100,index:{day,change:1},
    stocks:[{day,code:'000001',close:10,score:67,change:2,amount:9,avg:10,rel:1,factors:[20,17,10,10,10]}]};
  const engine={state:(_,now)=>now,climate:()=>({cap:30,ratio:.6,seal:.8}),
    plans:()=>[{shares:100,actual:100,actualSize:1,gates:Array(7).fill(['条件',true])}]};
  for(const [phase,archive,want] of [['盘中监测',true,null],['行情延迟',false,null],['盘中监测',false,1]]){
    const d=moonDay(s,engine,phase,archive);
    assert.deepEqual(counts(d),{watch:1,plans:1,hits:want});
    assert.equal(d.rows[0].actual,want?100:null);
  }
  assert.throws(()=>moonDay({...s,index:{day:next,change:1}},engine,'盘中监测',false));
  assert.equal(cn(Date.parse(day+'T09:45:00+08:00')).poll,true);
  assert.equal(cn(Date.parse(day+'T12:30:00+08:00')).poll,false);
  assert.equal(cn(Date.parse('2026-12-26T10:00:00+08:00')).poll,false);
});
test('历史核验缓存的时间和价格完整',()=>{
  const saved=JSON.parse(text('masters/prices.json'));
  let total=0;
  for(const [date,d] of Object.entries(saved)){
    assert.ok(d.next>date);
    for(const [code,[from,low,high,close]] of Object.entries(d.prices)){
      total++;assert.match(code,/^\d{6}$/);
      assert.ok(from>0&&low>0&&low<=close&&close<=high);
    }
  }
  assert.ok(total>=50);
});
test('既有工具与新策略看板可分别访问',()=>{
  const html=text('index.html');
  for(const key of ['masters','moon','bibabu','laiqu','monitor','radar']){
    assert.equal(html.split('class="item-link" data-view="'+key+'"').length,2);
  }
  for(const record of JSON.parse(text('masters/catalog.json')))readProfile(record,cn().day);
});
