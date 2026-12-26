'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const follow=require('../monitor/auction-follow.js');
const auction=require('../monitor/auction.js');
const archive=require('../monitor/impact-data/auction.json');

function real(stamp){
  const day='2026-12-25';
  const curves=require('../monitor/impact-data/curves-2026-12-25.json');
  const sectors=require('../monitor/impact-data/rotation.json').sectors[day];
  const chart=(id,key)=>({...Object.fromEntries(curves.points.map((t,i)=>[t,curves.rows[id]?.[key]?.[i]])),
    '1500':sectors[id][key==='line'?1:2]});
  const d={stamp,day,sectors:Object.entries(sectors).map(([id,[name]])=>({id,name,line:chart(id,'line'),money:chart(id,'money')}))};
  return {ctx:{d},m:{...archive[day],end:10}};
}

test('五种承接状态使用可见检查点，资金缺档时不推断回流',()=>{
  const point=(rank,strength,net)=>({rank,strength,net,n:100,enough:true});
  const strong=point(3,100,10),dip=point(80,-6,-8),high=point(2,120,45),quiet=point(40,5,0);
  const state=(...path)=>follow.classify(path);
  assert.equal(state(strong,strong,high),'继续走强');
  assert.equal(state(strong,dip,high),'分歧回流');
  assert.equal(state(strong,quiet,dip),'持续偏弱');
  assert.equal(state(dip,high),'弱转强');
  assert.equal(state(quiet,quiet,high),'盘中新启动');
  assert.equal(state(quiet,high),'开盘转强');
  assert.equal(state(strong,dip,{...high,net:null}),'资金缺档');
  assert.equal(state(strong,dip,{...high,net:-9}),'回流待证');
  assert.equal(state(strong,{...strong,enough:false},high),'覆盖不足');
  assert.equal(state(strong,null,high),'缺档');
});

test('真实 12/25 分时轨迹，金融和数字经济先分歧，随后分别修复',()=>{
  for(const [stamp,finance,digital] of [
    ['0930',[4,'继续走强'],[1,'继续走强']],
    ['0935',[230,'开盘分歧'],[236,'开盘分歧']],
    ['0945',[163,'持续偏弱'],[2,'分歧回流']],
    ['1000',[17,'分歧回流'],[1,'分歧回流']],
    ['1500',[206,'持续偏弱'],[1,'分歧回流']]
  ]){
    const {ctx,m}=real(stamp),chart=follow.analyze(ctx,m);
    const row=name=>chart.rows.find(r=>r.name===name),f=row('金融'),d=row('数字经济');
    assert.deepEqual([f.base.rank,d.base.rank],[1,2]);
    assert.deepEqual([f.now.rank,f.state],finance);
    assert.deepEqual([d.now.rank,d.state],digital);
    assert.ok(chart.ticks.every(t=>t<=stamp));
    if(stamp==='0945')assert.equal(d.now.net,145490000);
  }
});

test('竞价覆盖过低时不判定。错日、未来板块数据和未来分时均不读取',()=>{
  const {ctx,m}=real('0935');
  ctx.d.sectors.forEach(s=>Object.defineProperty(s.line,'0945',{get(){throw Error('future')}}));
  assert.equal(follow.analyze(ctx,{...m,day:'2026-12-24'}),null);
  assert.equal(follow.analyze({d:{...ctx.d,stamp:'0929'}},m),null);
  const sparse={...m,sectors:Object.fromEntries(Object.entries(m.sectors).slice(0,22))};
  const result=follow.analyze(ctx,sparse);
  assert.equal(result.coverage['0925'].enough,false);
  assert.ok(result.rows.every(r=>r.state==='覆盖不足'||r.state==='缺档'));
});

test('个股优先实测封单，区分开板回封与缺档，不能用收盘板池判断早盘',()=>{
  const {ctx,m}=real('0935'),{day}=ctx.d,{code}=m.stocks.find(s=>s.side==='up');
  ctx.d.stocks=[{code,kind:'up',count:3,limit:10}];
  const q={day,code,limitUp:10,points:[['09:30',10],['09:34',9],['09:35',9],['09:36',10]]};
  ctx.lines={[code]:q};
  const stock=()=>follow.analyze(ctx,m).stocks.find(r=>r.code===code);
  assert.deepEqual([stock().opened,stock().resealed,stock().status],['0934','','已打开']);
  ctx.tape={day,ranks:new Map([[code,[100,-1,null,undefined,-1,0]]])};
  assert.deepEqual([stock().opened,stock().resealed,stock().status],['0931','0932','已回封']);
  q.day=ctx.tape.day='2026-12-24';
  assert.equal(stock().status,'缺档');
  q.day=ctx.tape.day=day;
  ctx.d.updated=day+'T09:30:30+08:00';
  assert.deepEqual([stock().status,stock().opened,stock().observed],['封板','',1]);
});

test('双向切换、历史时间和题材联动，回放不能点未来时间',()=>{
  const {ctx,m}=real('0945');
  const action=[];
  Object.assign(ctx,{esc:String,jump:t=>action.push(t),inspect:(n,v)=>action.push([n,v])});
  const el={dataset:{},contains:()=>true};
  const click=dataset=>el.onclick({target:{closest:()=>({dataset})}});
  auction.render(el,ctx);
  click({auctionMode:'follow'});
  assert.match(el.innerHTML,/竞价强势板块承接率/);
  follow.render(el,ctx,m,'',()=>action.push('返回'));
  assert.match(el.innerHTML,/分歧回流/);
  assert.doesNotMatch(el.innerHTML,/data-af-jump="1000"/);
  click({afJump:'1000'});click({afJump:'0935'});click({afTheme:'金融'});click({auctionMode:'match'});
  assert.deepEqual(action,['0935',['金融','life'],'返回']);
});
