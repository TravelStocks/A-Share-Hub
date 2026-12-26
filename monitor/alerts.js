// Apply the same thresholds to a live snapshot or a prefix of the session.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,idx,clock}=node?require('./pulse-model.js'):window.PulseModel;
 const ok=Number.isFinite;
 const rules={
   open:['集中炸板','5 分钟内开板家数','家',5,1,100],
   cool:['情绪降温','10 分钟封板率下降','个百分点',10,1,100],
   high:['高标承压','昨日最高板开板或跌停，最低板数','板',2,2,30],
   loss:['主线分歧','每分钟检查前十板块近 15 分钟回落与连续三段净流出，起点强度覆盖须达 80%','点',500,10,50000],
   split:['指数背离','上证 5 分钟上涨，涨家数连续回落合计','家',200,1,5000],
   heal:['情绪修复','5 分钟内回封家数，且跌停减少','家',3,1,100],
   start:['题材启动','同题材 5 分钟内首封家数','家',3,2,50]
 };
 function settings(saved={}){
   return Object.fromEntries(Object.entries(rules).map(([k,[,,,d,min,max]])=>{
     const v=saved?.[k];
     return [k,{on:v?.on!==false,n:Number.isInteger(v?.n)&&v.n>=min&&v.n<=max?v.n:d}];
   }));
 }
 const minute=s=>String(s||'').slice(0,5).replace(':','');
 function rates(trend){
   return (trend?.ZT||[]).map((v,i)=>{
     const b=trend?.ZBJS?.[i];return ok(v)&&ok(b)&&v>=0&&b>=0&&v+b>0?100*v/(v+b):null;
   });
 }
 function analyze(ctx,options={}){
   const {d,events=[],previousRows=[],benchmark=[]}=ctx,cfg=settings(options);
   const end=idx(d.stamp),log=[],last=new Map(),track=new Map(),flags={},byMinute={};
   const total=Math.max(d.sectors?.length||0,d.sectorTotal||0);
   let ranking=null;
   if(end<0)return {log,flags,coverage:{},now:[],byMinute,ranking};
   let afternoon=false;
   const get=(k,i)=>d.trend?.[k]?.[i+15+(i>120||i===120&&afternoon?1:0)];
   const rate=i=>{const a=get('ZT',i),b=get('ZBJS',i);return ok(a)&&ok(b)&&a>=0&&b>=0&&a+b?100*a/(a+b):null};
   const tag=(k,i,scope,text,theme='',code='')=>{
     const id=k+'|'+scope;
     if(!cfg[k].on||i<0||i>end||i-(last.get(id)??-20)<5)return;
     last.set(id,i);
     const stamp=afternoon&&i===120?'1300':times[i];
     log.push({id:id+'|'+i,k,i,stamp,time:clock(stamp),label:rules[k][0],text,theme,code});
   };
   const highest=Math.max(0,...previousRows.map(s=>s.boards||0));
   const leaders=new Set(previousRows.filter(s=>highest>=cfg.high.n&&s.boards===highest).map(s=>s.code));
   const buckets=Array.from({length:end+1},()=>[]),noon=[];
   for(const e of events){
     const i=idx(minute(e.time));
     if(i<0||i>end||!['炸板','回封','首封','跌停'].includes(e.label)||e.target!=='stock')continue;
     if(minute(e.time)>d.stamp)continue;
     (minute(e.time)==='1300'?noon:buckets[i]).push(e);
   }
   const coverage={open:false,high:!!leaders.size,cool:false,loss:false,heal:false,split:false,start:false};
   const openCoverage=[...buckets,noon].some(arr=>arr.some(e=>e.label==='炸板'))||!!ctx.hasQuotes;
   function active(k,scope,i,test,text,theme){
     if(!cfg[k].on)return;
     const id=k+'|'+scope;
     if(test&&!track.get(id))tag(k,i,scope,text,theme);
     track.set(id,test);
     if(test&&i===end)flags[k]=true;
   }
   for(let j=0;j<=end+(d.stamp>='1300'?1:0);j++){
     const i=j>120?j-1:j;
     afternoon=j===121;
     if(afternoon)buckets[i].push(...noon);
     for(const e of afternoon?noon:buckets[i]){
       if((e.label==='炸板'||e.label==='跌停')&&leaders.has(e.value))
         tag('high',i,e.value,e.title+' · 昨日 '+highest+' 板，今日'+e.label,e.text,e.value);
     }
     const window=buckets.slice(Math.max(0,i-4),i+1).flat();
     const count=n=>new Set(window.filter(e=>e.label===n).map(e=>e.value)).size;
     const opened=count('炸板'),backs=count('回封'),dt=get('DT',i),prior=i>=5?get('DT',i-5):null;
     const themes=new Map();
     for(const e of window)if(e.label==='首封'&&e.text&&e.text!=='未分类'&&e.text!==e.value){
       if(!themes.has(e.text))themes.set(e.text,new Set());
       themes.get(e.text).add(e.value);
     }
     coverage.open=openCoverage;
     coverage.start=!!d.stocks?.some(s=>s.first);
     coverage.heal=ok(prior)&&ok(dt)&&coverage.open;
     active('open','',i,opened>=cfg.open.n,opened+' 家出现炸板');
     active('heal','',i,ok(prior)&&ok(dt)&&dt<prior&&backs>=cfg.heal.n,backs+' 家回封，跌停减少 '+(prior-dt)+' 家');
     for(const [name,set] of themes)active('start',name,i,set.size>=cfg.start.n,name+' · '+set.size+' 家首封',name);
     for(const k of track.keys())if(k.startsWith('start|')&&!themes.has(k.slice(6)))track.set(k,false);
     const x=i>=10?rate(i-10):null,y=rate(i);
     coverage.cool=ok(x)&&ok(y);
     active('cool','',i,coverage.cool&&x-y>=cfg.cool.n,'封板率下降 '+(x-y).toFixed(1)+' 个百分点');
     const values=i>=5?Array.from({length:6},(_,j)=>get('SZ',i-5+j)):[];
     const v=benchmark[i],base=benchmark[i-5],fall=values[0]-values[5];
     coverage.split=ok(v)&&ok(base)&&base>0&&values.length===6&&values.every(ok);
     active('split','',i,coverage.split&&v>base&&fall>=cfg.split.n&&values.every((p,j)=>!j||p<=values[j-1]),
       '上证 +'+((v/base-1)*100).toFixed(2)+'%，上涨少 '+fall+' 家');
     if(i>=15&&cfg.loss.on){
       coverage.loss=false;
       const t=times[i-15],endAt=afternoon?'1300':times[i];
       // Rank at the *start* of every rolling window, without sorting the entire market.
       const top=[];let ranked=0;
       for(const s of d.sectors||[]){
         const v=s.line?.[t];if(!ok(v))continue;
         ranked++;
         if(v<=0||top.length===10&&top[9].line[t]>=v)continue;
         let n=top.length;
         while(n&&top[n-1].line[t]<v)n--;
         top.splice(n,0,s);if(top.length>10)top.pop();
       }
       const enough=total>0&&ranked>=.8*total;
       if(i===end)ranking={t,ranked,total,enough,leaders:top.length,valid:0};
       if(enough)for(const s of top){
         const m=[0,5,10,15].map(j=>s.money?.[j===15?endAt:times[i-15+j]]);
         if(!m.every(ok)||!ok(s.line[endAt]))continue;
         if(i===end)ranking.valid++;
         coverage.loss=true;
         const diff=s.line[t]-s.line[endAt];
         if(diff>=cfg.loss.n&&m.slice(1).every((v,j)=>v<m[j]))
           tag('loss',i,s.id,s.name+' · 强度 -'+Math.round(diff)+'，流出 '+((m[0]-m[3])/1e8).toFixed(2)+' 亿',s.name);
       }
     }
     const tick=afternoon?'1300':times[i];
     const observed=Object.keys(coverage).filter(k=>cfg[k].on&&coverage[k]);
     if(observed.length)byMinute[tick]=observed.join(',');
   }
   log.reverse();
   return {log,flags,coverage,byMinute,ranking,now:log.filter(e=>e.i>end-5)};
 }
 const api={rules,settings,analyze,rates};
 if(node)module.exports=api;else window.AlertModel=api;
})();
