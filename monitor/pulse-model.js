// All windows use exchange trading minutes. Never bridge a missing sample.
(() => {
 'use strict';
 const finite=Number.isFinite;
 const times=Array.from({length:241},(_,i)=>{
   const n=570+i+(i>120?90:0);
   return String(Math.floor(n/60)*100+n%60).padStart(4,'0');
 });
 const clock=t=>t.slice(0,2)+':'+t.slice(2,4);
 const idx=t=>t==='1300'?120:times.indexOf(t);
 const iso=t=>/^\d{2}:\d{2}$/.test(t)?t+':00':t;
 const taxon={in:'持续流入',out:'持续流出',speed:'流入加速',slow:'流入衰减',mixed:'方向不一'};
 const key=s=>String(s||'').replace(/概念$/,'').trim().toLowerCase();
 function windowAt(s,i,stamp=times[i]){
   if(i<15)return null;
   const values=[times[i-15],times[i-10],times[i-5],stamp].map(t=>s.money?.[t]);
   if(!values.every(finite))return null;
   const legs=values.slice(1).map((x,j)=>x-values[j]);
   const [a,b,c]=legs, into=legs.every(v=>v>0),out=legs.every(v=>v<0);
   const type=into?(a<b&&b<c?'speed':a>b&&b>c?'slow':'in'):out?'out':'mixed';
   return {id:s.id,name:s.name,legs,type,label:taxon[type],into,out,
     sum:values[3]-values[0],rotated:finite(s.money?.[times[i-30]])&&values[0]-s.money[times[i-30]]<=-5e6&&values[3]-values[0]>=5e6};
 }
 function flows(sectors,stamp){
   const i=idx(stamp), rows=sectors.map(s=>windowAt(s,i,stamp)).filter(Boolean)
     .sort((a,b)=>Math.abs(b.sum)-Math.abs(a.sum)||a.name.localeCompare(b.name,'zh'));
   const count=fn=>rows.filter(fn).length;
   return {rows,points:i>=15?[times[i-15],times[i-10],times[i-5],stamp].map(clock):[],total:sectors.length,
     into:count(s=>s.into),out:count(s=>s.out),speed:count(s=>s.type==='speed'),slow:count(s=>s.type==='slow'),
     switched:count(s=>s.rotated),steady:count(s=>s.into&&s.rotated)};
 }
 function flowEvents(sectors,stamp){
   const result=[];
   // Publish the strongest qualifying *new* streak on each side per five-minute boundary.
   const prior=new Map();
   for(let i=15;i<=idx(stamp);i+=5){
     const best={};
     for(const s of sectors){
       const v=windowAt(s,i), last=prior.get(s.id);
       const dir=v?.into?'in':v?.out?'out':'';
       const eligible=dir&&v.legs.every(n=>Math.abs(n)>=5e6);
       prior.set(s.id,eligible?dir:'');
       if(!eligible||last===dir)continue;
       if(!best[dir]||Math.abs(v.sum)>Math.abs(best[dir].sum))best[dir]=v;
     }
     for(const v of Object.values(best))result.push({time:clock(times[i]),category:'flow',title:v.name,
      label:v.label,text:'连续 3 段 · '+(v.sum>0?'+':'')+(v.sum/1e8).toFixed(2)+' 亿',tone:v.into?'up':'down',
      target:'flow',value:String(v.id),source:'5 分钟'});
   }
   return result;
 }
 function events(d,quality,funds,flowLog,observations=[]){
   const map=new Map(), allStocks=d.stocks.filter(s=>!s.st);
   const stocks=new Map(allStocks.filter(s=>s.kind!=='down').map(s=>[s.code,s]));
   const at=idx(d.stamp),rebuilding=d.replay&&(d.stamp!=='1500'||d.coverage?.source==='minute');
   function add(ev,identity){
     const time=iso(ev.time);
     if(!/^\d\d:[0-5]\d:[0-5]\d$/.test(time)||time<'09:15:00'||time>'15:00:59'||
       (at>=0&&time.slice(0,5)>clock(d.stamp)))return;
     map.set(identity||[time,ev.target,ev.value,ev.label].join('|'),{...ev,time});
   }
   const tag=(s,type,t,source)=>{
     if(!s||s.st||!t)return;
     const category=type==='炸板'||type==='回封'?'open':'pool';
     const id=[type,s.code,t.slice(0,5)].join('|');
     add({time:t,category,title:s.name,label:type,tone:['跌停','炸板'].includes(type)?'down':'up',
       text:s.group||s.code,target:'stock',value:s.code,kind:s.kind,source},id);
   };
   const themes=new Map();
   for(const v of quality.events)tag(stocks.get(v.code),v.type,v.time,'分钟价');
   for(const e of observations)tag(stocks.get(e.code),e.type,e.time,'封单快照');
   for(const e of d.events||[]){
     // Missing prices at the cursor must not erase verified earlier transitions.
     if(rebuilding&&e.source&&/^\d{6}$/.test(e.code)&&e.name&&!/^\*?ST/i.test(e.name)&&
        ['涨停','炸板','回封','跌停'].includes(e.type)){
       const kind=e.type==='跌停'?'down':e.type==='炸板'?'broken':'up';
       tag({...e,kind},e.type==='涨停'?'首封':e.type,e.time,e.source);
     }
     else if(['炸板','回封'].includes(e.type)&&stocks.has(e.code))tag(stocks.get(e.code),e.type,e.time,rebuilding?'分钟重建':'盘口');
     else if(e.type==='翘板'&&e.name&&!/^\*?ST/.test(e.name)&&e.group)
       add({time:e.time,category:'pool',title:e.name,label:e.type,text:e.group,tone:'up',target:'theme',value:e.group,source:rebuilding?'分钟重建':'盘口'});
   }
   for(const s of allStocks){
     if(s.kind==='down'){tag(s,'跌停',s.last,rebuilding?'分钟重建':'板池');continue}
     tag(s,'首封',s.first,'板池');
     if(s.kind==='up'&&s.count>0)tag(s,'回封',s.last,rebuilding?'分钟重建':'板池');
     const minute=idx(s.first?.slice(0,5).replace(':',''));
     if(!s.group||s.group==='未分类'||minute<0)continue;
     const k=key(s.group);
     if(!themes.has(k))themes.set(k,[]);
     themes.get(k).push({s,minute});
   }
   for(const arr of themes.values()){
     let start=0,marked=-10;
     arr.sort((a,b)=>a.s.first.localeCompare(b.s.first));
     arr.forEach(({s,minute},i)=>{
       while(arr[start].minute<=minute-5)start++;
       if(i-start>=2&&minute-marked>=5){
         marked=minute;
         add({time:s.first,category:'theme',title:s.group,label:'集中首封',tone:'up',
         text:'5 分钟内 '+(i-start+1)+' 股首封',target:'theme',value:s.group,source:'板池'});
       }
     });
   }
   for(const e of flowLog)add(e);
   if(funds?.day===d.day)for(const f of funds.rows||[])for(const e of f.alerts||[])
     add({time:e.time,category:'etf',title:f.name,label:'ETF 放量',text:'单分钟 '+(e.amount/1e4).toFixed(0)+' 万',
       target:'fund',value:f.code,source:'量比 '+e.ratio.toFixed(1)+'×',tone:'gold'});
   return [...map.values()].sort((a,b)=>b.time.localeCompare(a.time)||a.title.localeCompare(b.title,'zh'));
 }
 const api={flows,flowEvents,events,times,clock,idx};
 if(typeof module!=='undefined')module.exports=api;else window.PulseModel=api;
})();
