const {test}=require('node:test');
const assert=require('node:assert/strict');
const {analyze,settings,rates,rules}=require('../monitor/alerts.js');
const {times,clock}=require('../monitor/pulse-model.js');

const stock=(label,i,code,theme='机器人')=>({
  label,time:clock(times[i])+':10',target:'stock',title:'股票'+code,value:code,text:theme
});
const events=(type,n,i,prefix,theme)=>Array.from({length:n},(_,j)=>stock(type,i,prefix+j,theme));
const market=(stamp='0945')=>({d:{day:'2026-12-25',stamp,trend:{},stocks:[],sectors:[]},events:[],benchmark:[]});
function point(ctx,key,i,value){
  (ctx.d.trend[key]??=[])[i+15+(i>120?1:0)]=value;
}
function sector(id='1'){
  return {id,name:'板块'+id,line:{'0930':800,'0945':300},money:{'0930':2e8,'0935':1e8,'0940':0,'0945':-1e8}};
}
function allRules(){
  const ctx=market();
  ctx.d.sectors=[sector()];
  ctx.previousRows=[{code:'A0',boards:2},{code:'A1',boards:1}];
  ctx.events=[...events('炸板',5,15,'A'),...events('回封',3,15,'B'),...events('首封',3,15,'C')];
  ctx.d.stocks=ctx.events.filter(e=>e.label==='首封').map(e=>({first:e.time}));
  for(const [name,start,end] of [['ZT',8,7],['ZBJS',2,3]]){
    point(ctx,name,5,start);point(ctx,name,15,end);
  }
  point(ctx,'DT',10,6);point(ctx,'DT',15,5);
  for(let i=10;i<=15;i++)point(ctx,'SZ',i,2500-(i-10)*40);
  ctx.benchmark[10]=3000;ctx.benchmark[15]=3030;
  return ctx;
}
test('七项预警达到默认阈值当天首次触发，有个股和题材定位',()=>{
  const result=analyze(allRules());
  assert.deepEqual(result.log.map(e=>e.k).sort(),['cool','heal','high','loss','open','split','start']);
  assert.deepEqual(result.now,result.log);
  assert.ok(result.log.every(e=>e.stamp==='0945'&&e.time==='09:45'));
  assert.equal(result.log.find(e=>e.k==='high').code,'A0');
  assert.equal(result.log.find(e=>e.k==='start').theme,'机器人');
  assert.equal(result.log.find(e=>e.k==='loss').theme,'板块1');
  assert.ok(Object.values(result.coverage).every(Boolean));
  assert.equal(new Set(result.log.map(e=>e.id)).size,7);
});
test('阈值越界、非整数回退至默认值，关停规则时日志和当前标记都不显示',()=>{
  const config=settings({open:{n:0},cool:{n:'12'},loss:{n:50001},start:{n:2.5},high:{on:false,n:30}});
  assert.equal(config.open.n,5);
  assert.equal(config.cool.n,10);
  assert.equal(config.loss.n,500);
  assert.equal(config.start.n,3);
  assert.deepEqual(config.high,{n:30,on:false});
  assert.deepEqual(settings(null),settings());
  const off=Object.fromEntries(Object.keys(rules).map(k=>[k,{on:false}]));
  const result=analyze(allRules(),off);
  assert.deepEqual(result.log,[]);
  assert.deepEqual(result.flags,{});
  const strict=Object.fromEntries(Object.entries(settings()).map(([k,v])=>[k,{n:v.n+1}]));
  assert.deepEqual(analyze(allRules(),strict).log,[]);
});
test('回退后重新计算，不保留未来日志、未来开板覆盖和过期标记',()=>{
  const ctx=allRules(),full=analyze(ctx);
  ctx.d.stamp='0944';
  const early=analyze(ctx);
  assert.deepEqual(early.log,[]);
  assert.equal(early.coverage.open,false);
  assert.deepEqual(early.now,[]);
  ctx.d.stamp='0945';
  assert.deepEqual(analyze(ctx),full);
  ctx.d.stamp='0950';
  const late=analyze(ctx);
  assert.deepEqual(late.log,full.log);
  assert.deepEqual(late.now,[]);
  assert.deepEqual(late.flags,{});
  ctx.d.stamp='1210';
  assert.deepEqual(analyze(ctx).log,[]);
});
test('炸板家数和同题材首封按代码去重，连续达标仅首次提示，五分钟冷却后可再触发',()=>{
  const ctx=market('0950');
  ctx.events=[
    ...events('炸板',2,0,'A'),stock('炸板',1,'A0'),stock('炸板',2,'A0'),
    ...events('炸板',2,8,'A'),...events('炸板',2,10,'A'),
    ...events('首封',2,10,'B'),stock('首封',11,'B0'),
    ...events('首封',3,10,'C','未分类'),stock('首封',11,'D','其他'),
    ...events('首封',3,16,'C'),{...stock('炸板',5,'A1'),target:'theme'}
  ];
  const opts={open:{n:2}},result=analyze(ctx,opts);
  assert.deepEqual(result.log.map(e=>[e.k,e.i]),[['start',16],['open',8],['open',0]]);
  assert.equal(result.now.length,1);
  assert.equal(analyze(ctx).log.length,1);
});
test('高标仅含并列最高，单股五分钟内重复炸板或跌停合并，按代码分别提醒',()=>{
  const ctx=market();
  ctx.previousRows=['A','B','C'].map((code,i)=>({code,boards:i<2?4:3}));
  ctx.events=[stock('炸板',1,'A'),stock('跌停',3,'A'),stock('跌停',2,'B'),stock('炸板',6,'A'),stock('跌停',7,'C')];
  const result=analyze(ctx);
  assert.deepEqual(result.log.map(e=>[e.code,e.i]),[['A',6],['B',2],['A',1]]);
  assert.deepEqual(analyze(ctx,{high:{n:5}}).log,[]);
});
test('主线分歧限于窗口起点前十，资金须三段净流出，中间缺失尤其不能补零',()=>{
  const ctx=market();
  ctx.d.sectors=Array.from({length:11},(_,i)=>{
    const s=sector(String(i));
    s.line['0930']-=i;
    s.line['0945']-=i;
    return s;
  });
  delete ctx.d.sectors[0].money['0940'];
  ctx.d.sectors[1].money['0935']=2e8;
  ctx.d.sectors[2].line['0945']+=1;
  assert.deepEqual(analyze(ctx).log.map(e=>e.theme).sort(),[3,4,5,6,7,8,9].map(n=>'板块'+n));
});
test('封板率缺失、涨家数中途回升或上证未涨、跌停不减时不提示',()=>{
  assert.deepEqual(rates({ZT:[3,0,-1,1],ZBJS:[1,0,1,null]}),[75,null,null,null]);
  const ctx=allRules();
  point(ctx,'ZBJS',5,null);point(ctx,'SZ',13,2500);point(ctx,'DT',15,6);
  assert.deepEqual(analyze(ctx).log.map(e=>e.k).sort(),['high','loss','open','start']);
  point(ctx,'SZ',13,2380);
  ctx.benchmark[15]=3000;
  assert.equal(analyze(ctx).log.some(e=>e.k==='split'),false);
  ctx.benchmark[15]=3001;
  point(ctx,'SZ',13,null);
  assert.equal(analyze(ctx).coverage.split,false);
});
test('午间同刻的下午事件不能提前到上午显示',()=>{
  const ctx=market('1130');
  ctx.events=[{...stock('炸板',120,'A'),time:'13:00:01'}];
  const opt={open:{n:1}};
  assert.equal(analyze(ctx,opt).log.length,0);
  ctx.d.stamp='1300';
  assert.deepEqual(analyze(ctx,opt).log.map(e=>e.stamp),['1300']);
  ctx.d.stamp='1302';
  assert.deepEqual(analyze(ctx,opt).log.map(e=>e.stamp),['1300']);
});
test('午间两个时间标签不重复计入，午休前后按交易分钟取数',()=>{
  const ctx=market('1303');
  ctx.events=[stock('炸板',119,'A'),{...stock('炸板',120,'B'),time:'13:00:01'},stock('炸板',123,'C')];
  point(ctx,'ZT',113,9);point(ctx,'ZBJS',113,1);
  point(ctx,'ZT',123,7);point(ctx,'ZBJS',123,3);
  const result=analyze(ctx,{open:{n:3}});
  assert.deepEqual(result.log.map(e=>e.k).sort(),['cool','open']);
  assert.ok(result.log.every(e=>e.stamp==='1303'));
});
