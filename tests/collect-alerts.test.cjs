const {test}=require('node:test');
const assert=require('node:assert/strict');
const {gzipSync}=require('node:zlib');
const C=require('../monitor/collect-alerts.cjs');
const J=require('../monitor/journal.js');
const A=require('../monitor/alerts.js');
const {times,clock}=require('../monitor/pulse-model.js');
const {decode,save,run}=require('../monitor/collect-tape.cjs');
const day='2026-12-28',prev='2026-12-25',local=i=>day+'T'+clock(times[i])+':20+08:00';
const codes=(base,n)=>Array.from({length:n},(_,j)=>String(base+j));
const row=(code,open=false,t='09:30:05')=>({name:'测试'+code,code,ftime:t,etime:open?'':t,plate:'机器人',lianban:open?null:1,fund:open?null:1e6});
function feed(i){
  const list=[...codes(600000,5).map(c=>row(c,i>=15)),...codes(600010,3).map(c=>row(c,i<15))];
  if(i>=15)list.push(...codes(600020,3).map(c=>row(c,false,'09:45:10')));
  const doc={date:day,result:'success',list};
  return {...decode(doc),doc};
}
function sources(i){
  const seq=f=>Array.from({length:257},(_,j)=>String(f(j-15)));
  const pm={date:day,now:{ZT:seq(j=>j<15?8:7),ZBJS:seq(j=>j<15?2:3),DT:seq(j=>j<15?5:4),
    SZ:seq(j=>2500-40*Math.max(0,j-10))}};
  const series=Array.from({length:i+1},(_,j)=>j<15?3200:3210);
  const plate={date:day,plates:[['801001','机器人',1000-i*40,3e8-i*1e7]],
    series:{'801001':{value:{[times[i]]:1000-i*40}}}};
  const dt={rc:0,data:{qdate:20261228,tc:1,pool:[{c:'600099',n:'高标',lbt:94502,zdp:-9.9}]}};
  const previousRows=['600000','600099'].map(code=>({code,boards:3,group:'机器人'}));
  return {pm,plate,series,dt,previousRows};
}

test('连续采集的原始窗口可同时触发七项默认规则，原始时间和阈值可核对',()=>{
  const sample=C.build(day),doc=J.blank(day);
  let x;
  for(let i=0;i<=15;i++){
    x=sample(feed(i),sources(i),local(i));
    assert.ok(J.capture(doc,x.d,x.result,A.settings(),local(i)));
  }
  const last=doc.records.filter(e=>e.stamp==='0945');
  assert.deepEqual([...new Set(last.map(e=>e.k))].sort(),Object.keys(A.rules).sort());
  assert.deepEqual(last.filter(e=>e.k==='high').map(e=>e.code).sort(),['600000','600099']);
  assert.ok(last.every(e=>e.threshold===A.settings()[e.k].n&&e.observed===local(15)));
  assert.equal(x.d.sectors[0].money['0945'],150000000);
  assert.deepEqual(Object.keys(doc.minutes),times.slice(0,16));
  assert.equal(J.asOf(doc,'0944').log.some(e=>e.stamp==='0945'),false);
});
test('跨分钟缺口和前一交易日数据不构造炸板、回封、跌停或板块预警',()=>{
  const sample=C.build(day);
  sample(feed(13),sources(13),local(13));
  const s=sources(15);
  s.dt.data.qdate=20261225;s.pm.date=prev;s.plate.date=prev;
  const x=sample(feed(15),s,local(15));
  assert.equal(x.result.coverage.open,false);
  assert.deepEqual(x.result.now.map(e=>e.k),['start']);
  assert.equal(sample(feed(14),sources(14),local(14)),null);
  assert.equal(sample({...feed(15),day:prev},sources(15),local(15)),null);
  assert.equal(sample(feed(16),sources(16),prev+'T09:46:00+08:00'),null);
});
test('板块最大时标无未来污染，重复取样不覆盖，缺失资金和无效值不能补零',()=>{
  const book=new Map(),s=sources(15);
  s.plate.series.extra={value:{'0946':'99'}};
  assert.deepEqual(C.sectors(book,s.plate,day,'0945'),[]);
  delete s.plate.series.extra;
  s.plate.plates[0][3]='';
  const sector=C.sectors(book,s.plate,day,'0945')[0];
  assert.equal(sector.money['0945'],null);
  s.plate.plates[0][3]=99;
  assert.equal(C.sectors(book,s.plate,day,'0945')[0].money['0945'],null);
  assert.deepEqual(C.sectors(book,null,day,'1006'),[]);
  s.pm.now.ZT[15]='';s.pm.now.DT[16]=-1;
  const pm=C.market(s.pm,day,'0945');
  assert.deepEqual([pm.ZT[15],pm.DT[16],pm.ZT.length],[null,null,31]);
  assert.equal(C.market(s.pm,day,'1300').SZ.length,137);
});
test('同日行情仅接收当前可见的价格和时间，不引入未来异动',()=>{
  const content={code:0,data:{sh000001:{data:[
    {date:20261225,data:['1500 3190']},{date:'20261228',data:['0930 3200','0931 3201','0932 3202']}
  ]}}};
  assert.deepEqual(C.benchmark(content,day,'0931'),{series:[3200,3201],prev});
  assert.deepEqual(C.benchmark(content,prev,'1500'),{});
  const pool=feed(15);pool.doc.list.at(-1).ftime='09:45:54';
  const s=sources(15);s.dt.data.pool[0].lbt=94530;
  const x=C.build(day)(pool,s,local(15));
  assert.equal(x.result.now.some(e=>e.k==='start'||e.k==='high'),false);
});
test('真实接口格式的模拟传输按指数交易日读取上一个收盘档，单源失败保留可用数据',async()=>{
  const urls=[],old={data:{day:prev,stamp:'1500',stocks:[{name:'上日',kind:'up',boards:3,code:'600000'}]}};
  const reader=C.reader(day,async url=>{
    urls.push(url);
    if(url.includes('platelive'))throw Error('missing');
    if(url.includes('sh000001'))return Response.json({code:0,data:{sh000001:{data:[
      {date:'20261225',data:['1500 3199']},{date:'20261228',data:['0930 3200 1 1']}
    ]}}});
    if(url.endsWith(prev+'.json.gz'))return new Response(gzipSync(JSON.stringify(old)));
    return Response.json(url.includes('pmlive')?sources(0).pm:sources(0).dt);
  });
  const x=await reader('0930');
  assert.deepEqual(x.previousRows,old.data.stocks);
  assert.equal(x.plate,null);assert.equal(x.pm.date,day);
  await reader('0931');
  assert.equal(urls.filter(u=>u.endsWith('.json.gz')).length,1);
  assert.equal(C.previous(old,day),null);
});
test('日志在首条、满十五分钟和收尾写入，失败保留重试，迟到结果不能回填',async()=>{
  let i=0,clockMs=Date.parse(local(0));
  const calls=[];
  const observer=C.collector(day,{now:()=>clockMs,log:()=>{},fetchSources:async stamp=>{
    i=times.indexOf(stamp);clockMs=Date.parse(local(i))+(i===7?60000:0);
    return sources(i);
  },publish:async doc=>{
    calls.push(Object.keys(doc.minutes).at(-1));
    assert.ok(!doc.minutes['0937']);
    if(calls.length===1)throw Error('409');
  }});
  for(i=0;i<=18;i++)observer.enqueue(feed(i),Date.parse(local(i)));
  await observer.finish();
  assert.deepEqual(calls,['0930','0931','0946','0948']);
});
test('GitHub 同日覆盖取并集，重复任务不改写，分支和路径固定',async()=>{
  const old=J.blank(day);old.minutes['0930']='open';
  const added=J.blank(day);added.minutes={'0930':'start','0931':'cool'};
  const env={GITHUB_REPOSITORY:'owner/test',GH_TOKEN:'dummy'};
  let stored=old,writes=0;
  const request=async(url,init)=>{
    assert.ok(url.includes('/contents/alerts/'+day+'.json'));
    if(init.method==='GET')return Response.json({sha:'a'.repeat(40),encoding:'base64',content:Buffer.from(JSON.stringify(stored)).toString('base64')});
    const body=JSON.parse(init.body);
    assert.equal(body.branch,'intraday-data');
    assert.equal(body.sha,'a'.repeat(40));
    stored=JSON.parse(Buffer.from(body.content,'base64'));writes++;
    return Response.json({});
  };
  await save(day,{},env,request,null,added);
  await save(day,{},env,request,null,added);
  assert.deepEqual(stored.minutes,{'0930':'open,start','0931':'cool'});
  assert.equal(writes,1);
  stored.day=prev;
  await assert.rejects(save(day,{},env,request,null,added),/Invalid alert/);
});
test('预警模块发生异常不影响封单主任务',async()=>{
  let now=Date.parse(local(239));
  const writes=[];
  await run('pm',{now:()=>now,sleep:async ms=>{now+=ms},read:async()=>({...feed(239),modified:now}),
    write:async(_,frames)=>writes.push(...Object.keys(frames)),log:()=>{},
    alerts:()=>({enqueue(){throw Error('feed down')},async finish(){throw Error('network')}})});
  assert.deepEqual(writes,['1459','1500']);
});

test('失效或未来时间的板池不生成记录，缺一分钟的指数不能触发背离',()=>{
  const sample=C.build(day),pool=feed(15),s=sources(15),t=Date.parse(local(15));
  assert.equal(sample({...pool,modified:t-121000},s,local(15)),null);
  assert.equal(sample({...pool,modified:t+1000},s,local(15)),null);
  assert.equal(sample(pool,s,local(15).replace('+08:00','Z')),null);
  s.series[12]=null;
  const x=sample(pool,s,local(15));
  assert.equal(x.result.coverage.split,false);
  assert.equal(x.result.now.some(e=>e.k==='split'),false);
});
