const test=require('node:test'),assert=require('node:assert/strict');
const {flows,events,flowEvents}=require('../monitor/pulse-model.js');
const doc=require('../monitor/impact-data/curves-2026-12-25.json');
const sectors=Object.entries(doc.rows).map(([id,row])=>({id,name:id,money:Object.fromEntries(doc.points.map((t,i)=>[t,row.money?.[i]]))}));
test('资金持续性跨午休跳过 90 分钟，缺值与零值不算持续流入',()=>{
 const make=vals=>({money:{'1125':vals[0],'1130':vals[1],'1305':vals[2],'1310':vals[3]}});
 const f=flows([[20,21,23,26],[0,5,7,8],[8,5,3,1],[20,20,26,32],[0,1,null,3]].map(make),'1310');
 assert.deepEqual(f.points,['11:25','11:30','13:05','13:10']);
 assert.deepEqual([f.into,f.out,f.speed,f.slow,f.rows.length],[2,1,1,1,4]);
 assert.equal(flows(sectors,'0944').rows.length,0);
});
test('12/25 资金转入后有三个板块三段连续净流入',()=>{
 const f=flows(sectors,'1500');
 assert.deepEqual([f.rows.length,f.into,f.out,f.speed,f.slow,f.switched,f.steady],[242,30,58,3,2,10,3]);
 const a=f.rows.find(s=>s.id==='801807');
 assert.deepEqual(a.legs,[64820000,129140000,89982095]);
 assert.equal(a.sum,283942095);
});
test('资金异动仅取连续三段同向且每段达五百万的首次边界，方向内取幅度最大',()=>{
 const make=(id,rate)=>({id,name:id,money:Object.fromEntries(['0930','0935','0940','0945','0950'].map((t,i)=>[t,i*rate]))});
 const result=flowEvents([make('a',6000000),make('b',7000000),make('c',-4000000)],'0950');
 assert.deepEqual(result.map(x=>[x.time,x.value]),[['09:45','b']]);
});
test('异动按同股同分钟去重，合并首封，过滤未来、ST和不同交易日的 ETF',()=>{
 const s={kind:'up',group:'机器人',code:'600001',name:'A',count:1,last:'09:47:21',first:'09:39:30'};
 const d={day:doc.day,stamp:'0947',stocks:[s,{...s,code:'600002',count:0,first:'09:40:00'},
 {...s,code:'600003',count:0,first:'09:43:00'},{...s,code:'600004',st:true}]};
 const q={events:[{code:s.code,time:'09:47',type:'回封'},{code:s.code,time:'09:48',type:'炸板'}]};
 const rows=events(d,q,{...doc.etf,day:'2026-12-24'},[]);
 assert.deepEqual(rows.map(x=>x.label),['回封','集中首封','首封','首封','首封']);
 assert.equal(rows[0].time,s.last);
 const full=events({...d,stamp:'1500'},q,doc.etf,[]).filter(e=>e.category==='etf');
 assert.equal(full.length,doc.etf.rows.reduce((n,x)=>n+x.events,0));
 assert.equal(full[0].value,'159352');
});
test('本地与云端封单快照按日期隔离，只识别连续两次观测间的变化',async()=>{
 const vm=require('node:vm'),{readFileSync}=require('node:fs');
 const day='2026-12-28',d={day,stamp:'1500'},row=a=>({'600001':a});
 const frames={'0930':row(44),'0931':row(-1),'0934':row(20),'1130':row(-1),'1300':row(66)};
 const ctx={window:{},setTimeout,clearTimeout,AbortController,PulseModel:require('../monitor/pulse-model.js'),
  fetch:async()=>Response.json({day,frames})};
 vm.runInNewContext(readFileSync(require.resolve('../monitor/pulse-feed.js'),'utf8'),ctx);
 const p=ctx.window.PulseFeed;p.capture(d);await p.loadTape(d);
 const result=p.series(d);
 assert.equal(result.events.length,1);
 assert.equal(result.events[0].time,'09:31');
 assert.equal(result.ranks.get('600001')[120],-1);
 assert.equal(p.series({day:'2026-12-29',stamp:'1500'}).ranks.size,0);
});
