const {test}=require('node:test');
const assert=require('node:assert/strict');
const {archive,phase,scan}=require('../monitor/rotation.js');
const {parse}=require('../monitor/build-rotation.cjs');
const {times}=require('../monitor/pulse-model.js');
const bridge=require('../bridge.js');
const day='2026-12-25';
const mk=(id,name='板块'+id)=>({name,id:String(id),net:40000000,strength:4000-id,
 money:{'1105':5e7,'1120':1e7,'1125':2e7,'1130':4e7,'1305':7e7,'1306':1e10},
 line:{'1120':1300,'1130':1750,'1305':2200,'1306':10}});
const snap={day,stamp:'1305',sectors:Array.from({length:60},(_,i)=>mk(i)),
 stocks:[{kind:'up',group:'板块0',boards:3},{kind:'up',group:'板块0概念',boards:1},
  {kind:'up',group:'板块0',st:true,boards:6},{kind:'broken',group:'板块0'}]};
test('资金迁移按交易分钟计算，排除午休和未来板块数据',()=>{
 const a=scan(snap,{})[0];
 assert.deepEqual([a.a,a.b,a.c,a.move,a.long,a.height,a.up,a.broken],[3e7,6e7,2e7,450,900,3,2,1]);
 assert.deepEqual(a.legs,[1e7,2e7,3e7]);
 assert.deepEqual(a.tags,['转入','加速流入']);
 const cut=structuredClone(snap);
 delete cut.sectors[0].money['1125'];
 assert.deepEqual(scan(cut,{})[0].tags,['转入']);
 cut.sectors[0].line['1305']=1000;
 assert.ok(scan(cut,{})[0].tags.includes('资金与强度背离'));
});
test('阶段和主线回流只比较早于观察日的同编号同主题记录',()=>{
 const record=archive({...snap,stamp:'1500'});
 const doc={sectors:{'2026-12-24':record,[day]:record,'2026-12-28':record}};
 const r=scan(snap,doc)[0];
 assert.equal(r.stage,'发酵');
 assert.equal(r.days.length,1);
 assert.deepEqual(r.tags,['主线回流','加速流入']);
 const changed=structuredClone(snap);
 changed.sectors[0].name='改名';
 assert.equal(scan(changed,doc)[0].days[0],null);
 assert.throws(()=>archive(snap));
});
test('主线阶段、弱样本和缺档',()=>{
 const a=scan(snap,{})[0],idle={...a,up:0,rank:55,net:-1};
 assert.equal(phase(a,[idle])[0],'启动');
 assert.equal(phase({...a,up:5},[a])[0],'高潮');
 assert.equal(phase(a,[a,idle])[0],'二波');
 assert.equal(phase({...a,up:1},[a])[0],'分歧');
 assert.equal(phase(idle,[a])[0],'退潮');
 assert.equal(phase({...a,n:22},[a])[0],'样本不足');
 assert.equal(phase(null,[a])[0],'缺档');
});
test('上证指数需要完整有序且为正的盘中报价',()=>{
 const q={date:'20261225',data:times.map(t=>t+' 3621.61 20 200')};
 assert.equal(parse(q).prices.length,241);
 q.data.splice(121,0,'1300 3621.61 20 200');
 assert.equal(parse(q).prices.length,241);
 q.data.splice(41,1);assert.equal(parse(q),null);
});
test('六个专题可通过链接带入日期、时点及主题，拒绝未知面板',()=>{
 for(const panel of ['migration','life','leaders','risk','auction','compare']){
   const hash=bridge.route('monitor',{day,panel,at:'1032',theme:'机器人'});
   const ctx=bridge.parse(hash);
   assert.equal(ctx.panel,panel);
   assert.equal(bridge.target('https://example.org/','monitor',ctx).searchParams.get('panel'),panel);
   assert.equal(bridge.target('https://example.org/','radar',ctx).searchParams.has('panel'),false);
 }
 assert.equal(bridge.clean({panel:'constructor'}).panel,undefined);
});
