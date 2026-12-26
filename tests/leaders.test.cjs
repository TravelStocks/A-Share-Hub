const {test}=require('node:test');
const assert=require('node:assert/strict');
const {summary,render,analyze}=require('../monitor/leaders.js');

const day='2026-12-25';
const item=(code,first,extra={})=>({
  code,name:'个股'+code,group:'机器人概念',first,kind:'up',boards:1,amount:1e8,...extra
});
const line=(code,points,extra={})=>({day,code,points,prev:10,...extra});
const event=(value,label,time,source='盘口')=>({value,label,time,source,target:'stock'});
const a=item('A','09:33:15',{boards:3,amount:2e8});
const b=item('B','09:25:00',{kind:'broken',amount:4e8,boards:0});
const c=item('C','09:38:25');
const base=(options={})=>({
  theme:'机器人',d:{day,stamp:'1000'},stocks:[a,b,c],events:[],
  lines:{A:line('A',[['09:55',11],['10:00',11]]),B:line('B',[['09:55',10],['10:00',10.5]])},
  ...options
});
const roleCodes=m=>m.roles.map(([,list])=>list.map(r=>r.code).join(','));
test('只按非 ST 主概念分组，分开昨日和跌停，当日角色可重叠',()=>{
  const old=item('D','09:30',{pct:-8,boards:4});
  const ctx=base({stocks:[a,b,c,item('Z','09:31',{st:true,boards:8}),item('X','09:35',{group:'国企改革',tags:['机器人']}),item('Y','',{kind:'down'})],
    group:{all:{rows:[old,item('F','09:31',{pct:null})]}}});
  const m=analyze(ctx);
  assert.equal(summary(ctx),'3板 · 2封1炸');
  assert.deepEqual(m.rows.map(r=>r.code),['B','A','C']);
  assert.deepEqual(roleCodes(m),['A','B','B','B','C']);
  assert.equal(m.focus.code,'A');
  assert.equal(m.prior[0],old);
  assert.equal(m.prior.length,1);
  assert.equal(m.theme.down[0].code,'Y');
  assert.equal(m.peerCount,1);
  assert.ok(Math.abs(m.peerMean-5)<1e-8);
  assert.equal(analyze({...ctx,theme:'新能源'}).rows.length,0);
  assert.equal(analyze({...ctx,theme:''}).theme.name,'机器人概念');
});
test('回放仅用时点前的同日行情，回放途中不展示收盘成交额，收盘可恢复',()=>{
  const ctx=base({d:{day,stamp:'0936',replay:true},
    lines:{A:line('A',[['09:31',10],['09:36',11],['09:37',99]]),
           B:line('B',[['09:31',10],['09:36',21]],{day:'2026-12-24'})},
    events:[event('A','炸板','09:37:00'),event('A','炸板','09:35:00','分钟价')].map((e,i)=>i?{...e,day:'2026-12-24'}:e)});
  const m=analyze(ctx);
  assert.equal(m.rows.length,2);
  assert.deepEqual(roleCodes(m),['A','B','','A','A']);
  assert.equal(m.chain.length,1);
  assert.equal(m.chain[0].observed,3);
  assert.equal(m.chart.length,1);
  assert.equal(m.chart[0].v[7],null);
  assert.equal(m.rows[0].amount,null);
  assert.equal(roleCodes(analyze({...ctx,d:{day,stamp:'1500',replay:true}}))[2],'B');
});
test('午休不计入观察期，13:00 和 11:30 保留各自行情，缺端点不沿用前价',()=>{
  const ctx=base({d:{day,stamp:'1303'},lines:{
    A:line('A',[['11:28',10],['11:30',10.1],['13:00',10.2],['13:03',10.3]]),
    B:line('B',[['11:27',11],['13:03',10.4]])},
    events:[event('A','炸板','11:28'),event('B','炸板','13:03'),event('C','炸板','12:00')]});
  const m=analyze(ctx);
  assert.deepEqual(m.chain[0].followers.map(f=>f.code),['B']);
  assert.equal(m.chain[0].observed,5);
  assert.ok(Math.abs(m.focus.move-3)<1e-8);
  assert.equal(m.peerCount,0);
  assert.equal(m.rows[0].move,null);
  assert.notEqual(m.chart[0].v[120],m.chart[0].v[121]);
  assert.equal(analyze(ctx,{span:3}).chain[0].followers.length,0);
});
test('同分钟不推断先后，炸板到回封前截断，分钟回封与盘口相邻重复只计一次',()=>{
  const ctx=base({stocks:[{...a,last:'09:43:05',count:1},b,c],events:[
    event('A','炸板','09:35:00'),event('B','炸板','09:35:48'),event('C','炸板','09:39:12'),
    event('A','回封','09:43:05','板池'),event('A','回封','09:44','分钟价'),
    event('B','炸板','09:43:02'),event('C','回封','09:45:16'),event('C','回封','09:47:12'),
    event('B','回封','09:54:12')
  ]});
  const m=analyze(ctx,{span:10});
  assert.deepEqual(m.chain.map(x=>x.event.label),['回封','炸板','首封']);
  assert.equal(m.chain[0].event.time,'09:43:05');
  assert.deepEqual(m.chain[0].followers.map(f=>f.time),['09:45:16']);
  assert.deepEqual(m.chain[1].followers.map(f=>f.time),['09:39:12']);
  assert.equal(m.chain[1].observed,7);
  assert.equal(m.chain[1].reversed,true);
  assert.equal(m.chain[2].observed,1);
  assert.equal(m.chain[2].followers.length,0);
});
test('竞价首封按开盘后窗口统计，同高并列，可切换观察股',()=>{
  const ctx=base({stocks:[item('D','09:25:00'),item('A','09:30:30'),item('B','09:34:25'),item('C','09:35:00')]});
  const m=analyze(ctx);
  assert.deepEqual(roleCodes(m).slice(0,2),['D,A,B,C','D']);
  assert.deepEqual(m.chain[0].followers.map(e=>e.code),['A','B']);
  assert.equal(analyze(ctx,{focus:'C'}).focus.code,'C');
});
test('打开个股、切题材、跳回时点和更换观察股，刷新保留同日选择并转义名称',()=>{
  const el={},calls=[],ctx=base({stocks:[a,{...b,name:'<img src=x>'},c],
    openStock:(...args)=>calls.push(args),pickTheme:g=>calls.push(g),jump:t=>calls.push(t)});
  render(el,ctx);
  assert.ok(!el.innerHTML.includes('<img'));
  const click=(ld,ref,kind)=>el.onclick({target:{closest:()=>({dataset:{ld,ref,kind}})}});
  click('stock','B','broken');
  click('jump','0940');
  el.onchange({target:{matches:k=>k==='[data-ld-theme]',value:'0'}});
  assert.deepEqual(calls,[['B','broken'],'0940','机器人概念']);
  click('focus','C');
  click('span','10');
  render(el,ctx);
  assert.match(el.innerHTML,/value="C" selected/);
  assert.match(el.innerHTML,/异动后 10 分钟/);
  render(el,{...ctx,d:{day:'2026-12-28',stamp:'1000'}});
  assert.match(el.innerHTML,/value="A" selected/);
  render(el,{});
  assert.match(el.innerHTML,/暂无可比较/);
});
