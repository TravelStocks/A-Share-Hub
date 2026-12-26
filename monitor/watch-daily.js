// A local event journal. Manual replay entries are tagged and never become a live list.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,validDay}=node?require('./cycle.js'):window.MarketCycle;
 const valid=Number.isFinite,positive=x=>valid(x)&&x>0;
 const codeOK=x=>typeof x==='string'&&/^\d{6}$/.test(x);
 const stampOK=t=>typeof t==='string'&&(/^(091[5-9]|092\d)$/.test(t)||times.includes(t));
 function liveAt(ctx,now){
   const {d}=ctx;
   if(!d.active||ctx.archived||ctx.isHistory||d.replay||d.stale||!validDay(d.day)||!stampOK(d.stamp)||
      now?.slice(0,10)!==d.day)return false;
   const actual=now.slice(11,16).replace(':',''),minute=t=>Number(t.slice(0,2))*60+Number(t.slice(2));
   return stampOK(actual)&&actual>=d.stamp&&minute(actual)-minute(d.stamp)<=1;
 }
 const label={watch:'自选',holding:'持仓',leader:'龙头'};
 const note=s=>typeof s==='string'?s.trim().slice(0,240):'';
 const clock=t=>stampOK(t)?t.slice(0,2)+':'+t.slice(2):'—';
 const brief=s=>({code:s.code,name:note(s.name),group:note(s.group),kind:Object.hasOwn(label,s.kind)?s.kind:'watch',
   date:validDay(s.date)?s.date:'',next:validDay(s.next)?s.next:''});
 const blank=day=>({version:1,day,log:[],quotes:{}});
 function restore(raw,day){
   if(!validDay(day)||raw?.day!==day||raw.version!==1||!Array.isArray(raw.log))return blank(day);
   const doc=blank(day);
   doc.log=raw.log.filter(e=>(!e?.observed||typeof e.observed==='string')&&stampOK(e?.at)&&['live','manual'].includes(e.source)&&
     (e.op==='themes'&&Array.isArray(e.names)||codeOK(e.code)&&['add','change','remove','note'].includes(e.op)));
   for(const [code,q] of Object.entries(raw.quotes||{})){
     if(codeOK(code)&&q?.code===code&&q.day===day&&Array.isArray(q.p))doc.quotes[code]=q;
   }
   return doc;
 }
 function project(doc,stamp,byObservation=false){
   const all=[],stocks=new Map();
   let themes=[];
   const events=doc.log.filter(e=>stampOK(stamp)&&e.at<=stamp&&
     (!byObservation||e.source!=='live'||!e.observed||e.observed.slice(0,10)===doc.day&&e.observed.slice(11,16).replace(':','')<=stamp)).sort((a,b)=>a.at.localeCompare(b.at));
   for(const e of events){
     if(e.op==='themes'){themes=e.names.map(note).filter(Boolean);continue}
     const s=stocks.get(e.code);
     if(e.op==='add'){
       if(s&&!s.removed)s.removed=e.at;
       const v={...brief(e),at:e.at,source:e.source,observed:note(e.observed),priceAt:positive(e.price)?e.price:null,
         removed:'',note:'',origin:note(e.origin),trace:[]};
       all.push(v);stocks.set(e.code,v);
     }else if(s&&!s.removed){
       if(e.op==='remove')s.removed=e.at;
       if(e.op==='note')s.note=note(e.text);
       if(e.op==='change')Object.assign(s,brief(e));
       s.trace.push(e);
       if(e.source==='manual')s.corrected=true;
     }
   }
   return {list:all.filter(r=>!r.removed),all,themes,events};
 }
 function sync(doc,target,{at,source,observed,origin='',prices={}}){
   if(!validDay(doc.day)||!stampOK(at)||!['manual','live'].includes(source))return false;
   const before=project(doc,at,source==='manual'),base={at,source,observed};
   const old=new Map(before.list.map(s=>[s.code,s])),log=[];
   for(const item of target.list){
     if(!codeOK(item.code))continue;
     const s=brief(item),prev=old.get(s.code);
     old.delete(s.code);
     if(!prev)log.push({...base,...s,op:'add',origin,price:positive(prices[s.code])?prices[s.code]:null});
     else if(['kind','next','group','date'].some(k=>s[k]!==prev[k]))log.push({...base,...s,op:'change'});
   }
   for(const code of old.keys())log.push({...base,op:'remove',code});
   if(JSON.stringify(target.themes)!==JSON.stringify(before.themes))log.push({...base,op:'themes',names:[...target.themes]});
   doc.log.push(...log);
   return !!log.length;
 }
 function annotate(doc,code,text,{at,source,observed}){
   const value=note(text),row=project(doc,at,source==='manual').list.find(s=>s.code===code);
   if(!row||row.note===value)return false;
   doc.log.push({op:'note',code,at,source,observed,text:value});return true;
 }
 // Keep quoted samples in cents at the 242 exchange slots. Missing prices
 // stay null. Quotes are separated from tags, notes and personal metadata.
 function cacheQuote(doc,q,stamp,auction){
   if(!stampOK(stamp)||!codeOK(q?.code)||!validDay(doc.day))return false;
   const prev=doc.quotes[q.code]||{day:doc.day,code:q.code,p:[]};
   const val={...prev,p:prev.p.slice(0,times.length)};
   if(q.name&&q.name!==q.code)val.name=note(q.name);
   if(q.theme&&q.theme!=='未分类')val.group=note(q.theme);
   if(positive(q.prev))val.prev=q.prev;
   if(positive(q.limitUp))val.limitUp=q.limitUp;
   if(stamp>='0925'&&['up','down'].includes(auction))val.auction=auction;
   for(let i=0;i<times.length&&times[i]<=stamp;i++)if(positive(q.samples?.[i]))val.p[i]=Math.round(q.samples[i]*100);
   if(stamp==='1500'&&positive(q.amount))val.amount=q.amount;
   if(JSON.stringify(prev)===JSON.stringify(val))return false;
   doc.quotes[q.code]=val;return true;
 }
 function asLine(doc,code,stamp){
   const v=doc.quotes[code];if(!v||!stampOK(stamp))return null;
   const points=[];
   for(let i=0;i<times.length&&times[i]<=stamp;i++)if(positive(v.p[i]))points.push([clock(times[i]),v.p[i]/100]);
   return {code,day:doc.day,prev:v.prev,name:v.name,limitUp:v.limitUp,points,amounts:stamp==='1500'?{'1500':v.amount}:{}};
 }
 const pct=(a,b)=>positive(a)&&positive(b)?100*(a/b-1):null;
 const signed=v=>valid(v)?(v>0?'+':'')+v.toFixed(2)+'%':'—';
 function performanceOf(row,q,stamp){
   const end=times.indexOf(stamp);
   const points=(q.samples||[]).slice(0,Math.max(0,end+1));
   const sample=t=>points[times.indexOf(t)];
   const entry=row.at<'0930'&&!positive(row.priceAt)?'0930':row.at;
   const base=row.priceAt??sample(entry);
   const open=sample('0930'),close=sample('1500');
   let high=null,draw=null,n=0;
   for(const price of points){
     if(!positive(price))continue;
     n++;
     if(!high||price>high)high=price;
     if(n>1)draw=Math.min(draw??0,pct(price,high));
   }
   return {open:pct(open,q.prev),highest:pct(high,q.prev),draw,base,entry,
     now:pct(q.price,base),close:pct(close,q.prev),since:entry<'1500'?pct(close,base):null,
     count:n,expected:end>=0?end+1:0};
 }
 function nextReturn(day,nextDay,next,code,extra){
   if(!validDay(day)||!validDay(nextDay)||nextDay<=day||next?.day!==nextDay||
      next.prevDay!==day||next.stamp!=='1500')return null;
   const row=next.rows?.find(r=>r.code===code);
   if(positive(row?.price)&&positive(row.prev))return pct(row.price,row.prev);
   if(extra?.code!==code||extra.day!==nextDay)return null;
   return pct(extra.points?.find(p=>p[0]==='15:00')?.[1],extra.prev);
 }
 const topic=v=>String(v||'').trim().replace(/概念$/,'');
 function warnings(row,theme,ctx){
   const seen=new Set(),out=[];
   for(const [tag,items] of [['本机',ctx.journal?.local?.log],['云端',ctx.journal?.cloud?.log],['重算',ctx.alerts?.log]]){
     for(const a of items||[]){
       if(!stampOK(a.stamp)||a.day&&a.day!==ctx.d.day||a.stamp<row.at||a.stamp>ctx.d.stamp||
          row.removed&&a.stamp>row.removed||seen.has(a.id))continue;
       if(a.observed&&(a.observed.slice(0,10)!==ctx.d.day||a.observed.slice(11,16).replace(':','')>ctx.d.stamp))continue;
       if(a.code?a.code!==row.code:!theme||theme==='未分类'||topic(a.theme)!==topic(theme))continue;
       out.push({stamp:a.stamp,label:a.label,tag,theme:!a.code});seen.add(a.id);
     }
   }
   return out.sort((a,b)=>a.stamp.localeCompare(b.stamp));
 }
 const alertText=a=>clock(a.stamp)+' '+(a.theme?'题材':'个股')+' · '+a.label+'（'+a.tag+'）';
 function draft(day,stamp,items,themes,nextDay){
   const lines=[day+' '+clock(stamp)+'　重点监控复盘草稿', '本机记录 '+items.length+' 段，标为补记的项目来自事后整理。'];
   if(themes.length)lines.push('关注题材　'+themes.join('、'));
   for(const {row:r,q,metrics:m,auction,signals,following} of items){
     lines.push('',q.name+' '+r.code+'　'+label[r.kind]+'　'+(q.theme||'未分类'),
       clock(r.at)+' '+(r.source==='manual'?'补记':r.corrected?'首见 · 含补记':'首见')+(r.origin?' · '+r.origin:'')+
       (r.removed?'　'+clock(r.removed)+' 移除':'')+(r.next===day?'　下日关注':''),
       '竞价 '+auction+'　09:30 '+signed(m.open)+'　分时最高涨幅 '+signed(m.highest)+'　最大回撤 '+signed(m.draw)+'　已取 '+m.count+'/'+m.expected+' 点',
       '关注基准 '+(positive(m.base)?m.base.toFixed(2):'—')+'　关注至'+(stamp==='1500'?'收盘 '+signed(m.since):'当前 '+signed(m.now))+
       (stamp==='1500'?'　当日收盘 '+signed(m.close):'')+(nextDay?'　次日 '+nextDay+' '+signed(following):''));
     if(signals.length)lines.push('相关预警　'+signals.map(alertText).join('、'));
     if(r.note)lines.push('备注　'+r.note);
   }
   lines.push('','统计基于可见分钟价。关注至收盘按关注时点价格计算，盘前使用 09:30 分时价，仅描述价格变化。');
   return lines.join('\n');
 }
 const api={blank,restore,liveAt,stampOK,project,sync,annotate,cacheQuote,asLine,performanceOf,nextReturn,warnings,alertText,draft,clock,label};
 if(node)module.exports=api;
 else window.WatchDaily=api;
})();
