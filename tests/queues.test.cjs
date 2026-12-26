const {test}=require('node:test');
const assert=require('node:assert/strict');
const Queue=require('../monitor/queues.js');
const Pulse=require('../monitor/pulse-model.js');
const Reseal=require('../monitor/reseal.js');
const day='2026-12-25',code='600001';
const stock={code,name:'甲股份',kind:'up',group:'机器人',first:'09:30:00',count:0,limit:11,fund:5000000,
  floatCap:1e9,amount:2e8,boards:1};
const snap=(s={},stamp='0935')=>({day,stamp,sectors:[],stocks:[{...stock,...s}]});
const tape=values=>({day,ranks:new Map([[code,values]])});
const event=(label,time,source='盘口')=>({target:'stock',value:code,day,label,time,source});
const line={day,code,limitUp:11,points:[['09:30',11],['09:31',10.9],['09:32',11],['09:33',10.75],['09:34',11],['09:35',11],['09:36',10.9]]};
const check=(values,s={},events=[])=>Queue.analyze(snap(s),tape(values),events).rows[0];

test('无历史金额时只展示实测封单和占比，未开过板的涨停股也纳入',()=>{
  const d=snap({},'1500');
  d.stocks.push({...stock,kind:'down',code:'600002'},{...stock,st:true,code:'600003'},
    {...stock,name:'*ST公司',code:'600004'},stock);
  const m=Queue.analyze(d),r=m.rows[0];
  assert.deepEqual([m.sealed,m.covered,m.warnings.length,m.rows.length],[1,0,0,1]);
  assert.deepEqual([r.current,r.floatPct,r.amountPct,r.observations],[5000000,.5,2.5,1]);
  assert.deepEqual([r.peak,r.moves[1].change,r.moves[5].delta,r.recovery],[null,null,null,null]);
  assert.equal(Queue.chart(d,r,line).label,'相对涨停价');
  assert.equal(Queue.chart(d,r,{...line,day:'2026-12-24'}),null);
  assert.equal(Queue.chart(d,r,{...line,limitUp:12}),null);
});
test('1、3、5 分钟衰减均按连续封单计算，阈值含等号，仅一项命中也提醒',()=>{
  const one=check([70,70,70,70,100,70],{fund:70});
  assert.deepEqual(one.warnings,[1]);
  assert.deepEqual(one.moves[1],{change:-30,delta:-30});
  const three=check([90,90,100,80,70,60],{fund:60});
  assert.deepEqual(three.warnings,[3]);
  const five=check([100,70,65,60,55,50],{fund:50});
  assert.deepEqual(five.warnings,[5]);
  const all=check([200,180,150,140,130,80],{fund:80});
  assert.deepEqual(all.warnings,[1,3,5]);
  assert.deepEqual([all.peak,all.peakTime,all.observations],[200,'09:30',6]);
  assert.deepEqual(check([100,70,65,60,55,51],{fund:51}).warnings,[]);
});
test('未知、已炸、观测中断和开合均中止同一段衰减比较，实测零金额单独处理',()=>{
  for(const gap of [undefined,null,-1,NaN]){
    const r=check([100,100,100,gap,10,10],{fund:10});
    assert.deepEqual(r.warnings,[]);
    assert.equal(r.moves[3].change,null);
    assert.equal(r.moves[1].change,0);
  }
  const open=check([100,100,100,90,80,10],{kind:'broken',fund:0});
  assert.deepEqual([open.current,open.amountPct,open.moves[1].change],[null,null,null]);
  const touched=check([100,100,100,90,80,10],{fund:10},[event('炸板','09:34:55'),event('回封','09:35:15')]);
  assert.equal(touched.moves[3].change,null);
  assert.equal(touched.moves[1].change,null);
  const zero=check([100,100,100,100,80,0],{fund:0,floatCap:0,amount:0});
  assert.deepEqual([zero.moves[1].change,zero.floatPct,zero.amountPct],[-100,null,null]);
  assert.equal(check([1,1,1,1,0,0],{fund:0}).moves[1].change,null);
});
test('最近一次回封按开板前一刻和重新在封时的实测值，无法配对不沿用旧恢复率',()=>{
  const r=check([100,-1,80,60,-1,30],{fund:30,count:2,last:'09:35:22'});
  assert.deepEqual(r.recovery,{before:60,after:30,beforeTime:'09:33',time:'09:35',pct:50});
  assert.deepEqual(r.opens.map(e=>e.interval),[undefined,3]);
  assert.equal(r.sequence.at(-1).time,'09:35:22');
  assert.equal(check([100,-1,80,null,-1,30],{fund:30}).recovery,null);
  assert.equal(check([100,-1,80,-1,null,30],{fund:30}).recovery,null);
  const long=check([100,-1,-1,-1,40,50],{fund:50});
  assert.equal(long.recovery.pct,40);
});
test('没有快照时仍按分钟价提取多次炸板间隔，合并相邻重复回封记录',()=>{
  const d=snap({count:2,last:'09:33:58'});
  const q=Reseal.analyze(d,{[code]:line});
  const r=Queue.analyze(d,{},Pulse.events(d,q,null,[])).rows[0];
  assert.deepEqual(r.sequence.map(e=>e.type),['首封','炸板','回封','炸板','回封']);
  assert.equal(r.opens[1].interval,2);
  assert.equal(r.recovery,null);
  assert.equal(Queue.chart(d,r,line).points[6],null);
});
test('回看裁掉未来、异日与首封前样本，不将收盘市值或成交额带入盘中',()=>{
  const d={...snap({first:'09:33:20',fund:null}),replay:true};
  const visible=Queue.analyze(d,tape([900,900,900,100,90,80,880]),[
    event('炸板','09:32:59'),event('炸板','09:36:02'),{...event('炸板','09:34'),day:'2026-12-24'}
  ]).rows[0];
  assert.deepEqual([visible.current,visible.peak,visible.observations,visible.opens.length],[80,100,3,0]);
  assert.deepEqual([visible.floatPct,visible.amountPct],[null,null]);
  assert.equal(Queue.chart(d,visible,line).points[6],null);
  assert.equal(Queue.analyze(d,{...tape([1,2,3,4,5,6]),day:'2026-12-24'}).rows[0].current,null);
  assert.equal(Queue.analyze(snap({first:'09:40:01'})).rows.length,0);
});
test('午休不计时，13:00 不将上午金额当作当前，图表匹配双午间标签',()=>{
  const points=Array(124).fill(undefined);
  points.splice(118,6,100,-1,80,75,-1,60);
  const noon=Queue.analyze(snap({fund:null},'1300'),tape(points)).rows[0];
  assert.equal(noon.current,null);
  const d=snap({fund:60},'1303'),r=Queue.analyze(d,tape(points)).rows[0];
  assert.equal(r.opens[1].interval,3);
  assert.equal(r.recovery.pct,80);
  const series=Queue.chart(d,r,line);
  assert.equal(series.points.length,242);
  assert.deepEqual(series.points.slice(120,125),[.008,null,.0075,null,.006]);
});
