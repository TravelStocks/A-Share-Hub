'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {readFileSync}=require('node:fs'),vm=require('node:vm');
const alerts=require('../monitor/alerts.js');
const journal=require('../monitor/journal.js');
const pulse=require('../monitor/pulse-model.js');
const day='2026-12-28',prior='2026-12-25';
const wall=(hhmm,sec='09',date=day)=>date+'T'+pulse.clock(hhmm)+':'+sec+'+08:00';
const opts=n=>({loss:{n}});
function sector(id='A'){
  // 10:02–10:17 is deliberately not aligned to five-minute clock boundaries.
  const line={},money={};
  for(let i=0;i<=23;i++){
    const t=String(1002+i);
    line[t]=1450-40*i;
    money[t]=5e8-i*1e7;
  }
  return {id,name:'板块'+id,line,money};
}
const live=(stamp='1017',sectors=[sector()])=>({day,stamp,active:true,sectors,stocks:[],trend:{}});
const model=(d,config)=>alerts.analyze({d},config);
const take=(doc,d,cfg=opts(590),observed=wall(d.stamp))=>journal.capture(doc,d,model(d,cfg),cfg,observed);

test('10:17 逐分钟检查起点前十、三个五分钟分段与有效覆盖，不等到 10:20',()=>{
  const d=live('1016');
  assert.equal(model(d).coverage.loss,false);
  assert.deepEqual(model(d).log,[]);
  d.stamp='1017';
  const result=model(d,opts(600));
  assert.equal(result.coverage.loss,true);
  assert.deepEqual(result.log.map(r=>[r.stamp,r.theme]),[['1017','板块A']]);
  assert.match(result.log[0].text,/600.*1\.50/);
  assert.deepEqual(model(d,opts(601)).log,[]);
  const s=d.sectors[0];
  s.money['1012']=s.money['1007'];
  assert.equal(model(d).coverage.loss,true);
  assert.deepEqual(model(d).log,[]);
  delete s.money['1012'];
  assert.equal(model(d).coverage.loss,false);
  assert.deepEqual(model(d).log,[]);

  // The ten leaders at the origin have empty flow data. A fully observed
  // sector outside those ten must not replace them, even if ranked first now.
  const leaders=Array.from({length:10},(_,i)=>({id:String(i),name:'前排'+i,
    line:{1002:1600+i,1017:-100},money:{}}));
  const ranked=live('1017',[sector(),...leaders]);
  assert.deepEqual(model(ranked).log,[]);
  assert.equal(model(ranked).coverage.loss,false);
  ranked.sectors[0].line['1002']=1700;
  assert.deepEqual(model(ranked).now.map(a=>a.theme),['板块A']);
});

test('每个板块分开冷却五个交易分钟，重复刷新不重复保存，不补写此前信号',()=>{
  const both=[sector(),sector('B')],doc=journal.blank(day);
  const first=live('1017',both);
  assert.equal(take(doc,first),true);
  assert.equal(take(doc,first),false);
  assert.equal(doc.records.length,2);
  for(const t of ['1018','1019','1020','1021']){
    const d=live(t,both);
    assert.equal(model(d).now.length,2);
    take(doc,d);
    assert.equal(doc.records.length,2);
  }
  const next=live('1022',both);
  assert.deepEqual(model(next).log.map(e=>e.stamp),['1022','1022','1017','1017']);
  take(doc,next);
  assert.equal(doc.records.length,4);
  assert.equal(new Set(doc.records.map(e=>e.id)).size,4);
  assert.deepEqual(journal.asOf(doc,'1022').now.map(e=>e.stamp),['1022','1022']);
  const late=journal.blank(day);
  take(late,live('1018',both));
  assert.deepEqual(late.records,[]);
  assert.equal(journal.asOf(late,'1018').coverage.loss,true);
});

test('实测保存当时阈值和观察时间，改阈值重算不改写，回放、休市和非实时状态不可写入',()=>{
  const doc=journal.blank(day),d=live(),cfg=opts(579);
  const observed=wall('1017','56');
  assert.equal(take(doc,d,cfg,observed),true);
  cfg.loss.n=710;
  assert.deepEqual(model(d,cfg).log,[]);
  assert.equal(take(doc,d,cfg),false);
  cfg.loss.n=501;
  assert.equal(take(doc,d,cfg),false);
  const [entry]=journal.asOf(doc,'1017').log;
  assert.deepEqual([entry.day,entry.stamp,entry.observed,entry.threshold],[day,'1017',observed,579]);
  assert.equal(journal.asOf(doc,'1016').minutes,0);
  assert.deepEqual(journal.asOf(doc,'1016').log,[]);
  const frozen=JSON.stringify(doc);
  for(const patch of [{active:false},{replay:true},{stale:'行情延迟'},{stamp:'1210'},{day:prior}]){
    assert.equal(take(doc,{...live('1022'),...patch},opts(500),wall('1022')),false);
  }
  assert.equal(JSON.stringify(doc),frozen);
  assert.deepEqual(journal.asOf(doc,'1210').log,[]);
  const disabled=journal.blank(day);
  assert.equal(take(disabled,d,{loss:{on:false,n:500}}),false);
  assert.equal(journal.asOf(disabled,'1017').minutes,0);
});

test('延时一分钟的覆盖与预警均须等到观测时刻，不能跨午休误收盘前旧数据',()=>{
  const doc=journal.blank(day),d=live();
  assert.equal(take(doc,d,opts(500),wall('1018','05')),true);
  assert.equal(journal.asOf(doc,'1017').minutes,0);
  assert.deepEqual(journal.asOf(doc,'1017').coverage,{});
  assert.deepEqual(journal.asOf(doc,'1017').log,[]);
  const view=journal.asOf(doc,'1018');
  assert.equal(view.coverage.loss,true);
  assert.equal(view.through,'1018');
  assert.equal(view.log[0].stamp,'1017');
  assert.equal(view.log[0].observed,wall('1018','05'));
  for(const bad of [wall('1019'),wall('1016'),wall('1017','09',prior)]){
    assert.equal(take(journal.blank(day),d,opts(500),bad),false);
  }
  const noon=live('1130',[{id:'X',name:'午间',
    line:{1115:700,1130:100},money:{1115:1e8,1120:0,1125:-1e8,1130:-2e8}}]);
  assert.equal(model(noon).now.length,1);
  assert.equal(take(journal.blank(day),noon,opts(500),wall('1300')),false);
});

test('同日合并按预警 ID 去重且同分钟覆盖取并集，拒绝错日、越界记录',()=>{
  const a=journal.blank(day),b=journal.blank(day);
  take(a,live(),opts(510));
  take(b,live(),opts(550));
  b.minutes['1017']='open,high';
  b.minutes['1022']='cool';
  b.minutes['1215']='split';
  b.records.push({...b.records[0],id:'bad-day',day:prior},{...b.records[0],id:'bad-stamp',stamp:'1215'});
  const merged=journal.merge(a,b);
  assert.equal(merged.records.length,1);
  assert.equal(merged.records[0].threshold,510);
  const view=journal.asOf(merged,'1017');
  assert.deepEqual(view.coverage,{loss:true,open:true,high:true});
  assert.equal(view.minutes,1);
  assert.equal(journal.asOf(merged,'1500').minutes,2);
  assert.equal(journal.asOf(merged,'1022').coverage.cool,true);
  assert.throws(()=>journal.merge(a,journal.blank(prior)),/date/i);
  assert.equal(journal.realDay('2026-02-30'),false);
});

const code='600001';
function closing(points){
  const stock={name:'示例股份',code,kind:'up',first:'10:14:15',last:'14:59:00',group:'芯片',limit:10,count:9};
  const d={day,stamp:'1500',stocks:[stock],sectors:[],trend:{}};
  return {d,archived:true,events:[{label:'回封',target:'stock',value:code,time:'14:59:00'}],
    lines:{[code]:{day,code,prev:9.09,limitUp:10,points}},previousRows:[{code,boards:3}]};
}
const turning=[['10:14',10],['10:15',9],['10:16',10]];
const transitions=events=>events.filter(e=>['炸板','回封'].includes(e.label)).map(e=>[e.label,e.time.slice(0,5)]).sort();
test('15:00 从实际分钟价重算转折，忽略收盘池次数与最后封板时刻，不把过去信号放进当前',()=>{
  const ctx=closing([...turning,['15:00',10]]);
  const events=journal.closeEvents(ctx,{});
  assert.deepEqual(transitions(events),[['回封','10:16'],['炸板','10:15']]);
  const result=alerts.analyze({...ctx,events},{open:{n:1}});
  assert.deepEqual(result.log.map(e=>e.k).sort(),['high','open']);
  assert.deepEqual(result.now,[]);
  assert.ok(result.log.every(e=>e.stamp==='1015'));
  assert.equal(result.coverage.open,true);
  assert.equal(result.coverage.high,true);
  assert.deepEqual(transitions(journal.closeEvents(closing([['10:14',10],['15:00',10]]),{})),[]);
  assert.equal(journal.closeEvents({...ctx,archived:false},{}),ctx.events);
  assert.equal(journal.closeEvents({...ctx,d:{...ctx.d,stamp:'1459'}},{}),ctx.events);
});

test('收盘价缺失仍保留早间连续可验证的触板，跨缺口、跨日期和错代码不得虚构转折',()=>{
  const ctx=closing(turning);
  assert.deepEqual(transitions(journal.closeEvents(ctx,{})),[['回封','10:16'],['炸板','10:15']]);
  const broken=closing([['10:14',10],['10:16',9],['15:00',9]]);
  assert.deepEqual(transitions(journal.closeEvents(broken,{})),[]);
  for(const bad of [{day:prior},{code:'600002'}]){
    const other=closing([...turning,['15:00',10]]);
    Object.assign(other.lines[code],bad);
    assert.deepEqual(transitions(journal.closeEvents(other,{})),[]);
  }
});

test('封单快照单独确认转折，同日可用，错日隔离',()=>{
  const ctx=closing([]);
  const frames={1014:{[code]:2000},1015:{[code]:-1},1016:{[code]:null},1500:{[code]:100}};
  assert.deepEqual(transitions(journal.closeEvents(ctx,{day,frames})),[['回封','10:16'],['炸板','10:15']]);
  assert.deepEqual(transitions(journal.closeEvents(ctx,{day:prior,frames})),[]);
});

test('浏览器的云端与本机记录独立，切换日期后忽略迟到响应，回放不写存储',async()=>{
  const source=readFileSync(require.resolve('../monitor/journal.js'),'utf8');
  const window={PulseModel:pulse,AlertModel:alerts,addEventListener(){}};
  const requests=[],writes=[];
  const fetch=()=>new Promise(resolve=>requests.push(doc=>resolve({ok:true,json:async()=>doc})));
  class FakeDate extends Date{static now(){return Date.parse(wall('1017'))}}
  const localStorage={getItem:()=>null,setItem:(key,v)=>writes.push([key,JSON.parse(v)])};
  vm.runInNewContext(source,{window,Date:FakeDate,localStorage,fetch,AbortSignal});
  const api=window.AlertJournal,d=live(),cfg=opts(525);
  const remote=journal.blank(day);
  take(remote,d,opts(500));
  const read=api.load(d);
  requests[0](remote);await read;
  const report=api.record(d,model(d,cfg),cfg);
  assert.equal(report.local.log[0].threshold,525);
  assert.equal(report.cloud.log[0].threshold,500);
  assert.equal(writes.length,1);
  api.record({...d,replay:true},model(d,cfg),cfg);
  assert.equal(writes.length,1);
  const tomorrow={...d,day:'2026-12-29'};
  const pending=api.load(tomorrow);
  await api.load({day:prior});
  requests[1]({...remote,day:tomorrow.day});await pending;
  const back=api.record({...d,day:prior,replay:true},model(d,cfg),cfg);
  assert.equal(back.cloud.minutes,0);
  assert.equal(back.local.minutes,0);
  assert.equal(writes.length,1);
});
