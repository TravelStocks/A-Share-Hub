// Returns in percent. An observation is a security on one disclosure date.
((root,factory)=>{
 const api=factory();
 if(typeof module==='object')module.exports=api;
 else root.Dragon=api;
})(globalThis,()=>{
 'use strict';
 const valid=Number.isFinite;
 const periods={open:1,one:1,three:3,five:5};
 const horizons={open:'次日开盘',one:'次日收盘',three:'第 3 日收盘',five:'第 5 日收盘'};
 const sides={buy:'净买入',sell:'净卖出',both:'全部上榜'};
 const benchmarks={pool:'其余人气股',market:'沪深 300',board:'其余上榜股'};
 const key=s=>s.id&&String(s.id)!=='0'?String(s.id):'group:'+s.name;
 const channel=n=>/专用|投资者类型/.test(n);
 const sum=a=>a.reduce((x,y)=>x+y,0);
 const mean=a=>{const b=a.filter(valid);return b.length?sum(b)/b.length:null};
 const net=s=>(s.buy||0)-(s.sell||0);
 const signed=(s,side)=>side==='both'||(side==='buy'?net(s)>0:net(s)<0);
 function metric(e,h,base){
   const raw=e.q[h],ref=e.bench[base]?.[h];
   return e.ready[h]&&valid(raw)&&valid(ref)?{raw,ref,diff:raw-ref}:null;
 }
 function aggregate(boards){
   const m=new Map();
   for(const s of boards||[]){
     const id=key(s),v=m.get(id);
     if(!v){m.set(id,{...s,key:id});continue}
     for(const f of ['buy','sell'])if(valid(s[f]))v[f]=(v[f]||0)+s[f];
   }
   return [...m.values()].sort((a,b)=>net(b)-net(a));
 }
 function build(doc,calendar,asof,span){
   const stop=calendar.findLastIndex(t=>t<=asof);
   const start=Math.max(0,stop-span+1),ticks=calendar.slice(start,stop+1);
   const days=[],seats=new Map(),events=[];
   for(const d of doc.days){
     const i=calendar.indexOf(d.date);if(i<start||i>stop||i<0)continue;
     const pool=d.pool||doc.pool;
     const rows=pool.rows.map(s=>({...s,day:d.date,i,q:d.quotes[s.code]||{},market:d.market,board:d.boards[s.code]}));
     const singles=rows.filter(e=>e.board?.period===1);
     const totals={pool:{},board:{}};
     for(const [target,bucket] of [['pool',rows],['board',singles]]){
       for(const h in periods){
         const vals=bucket.map(e=>e.q[h]).filter(valid);
         totals[target][h]={n:vals.length,sum:sum(vals)};
       }
     }
     for(const e of rows){
       e.members=aggregate(e.board?.seats);e.ready={};e.bench={pool:{},market:{},board:{}};
       for(const [h,delta] of Object.entries(periods)){
         e.ready[h]=i+delta<=stop;
         if(!e.ready[h]||!valid(e.q[h]))continue;
         e.bench.market[h]=d.market[h];
         for(const b of ['pool','board']){
           const t=totals[b][h],exclude=b==='pool'||e.board?.period===1?1:0;
           if(t.n-exclude>=(b==='pool'?40:2))e.bench[b][h]=(t.sum-exclude*e.q[h])/(t.n-exclude);
         }
       }
       if(e.board?.period!==1)continue;
       for(const info of e.members){
         let row=seats.get(info.key);
         if(!row){
           row={id:info.key,events:[],buy:0,sell:0,aliases:new Set()};
           seats.set(info.key,row);
         }
         row.name=info.name;row.aliases.add(info.name);row.channel=channel(info.name);
         row.events.push({...e,info,net:net(info)});
         row.buy+=info.buy||0;row.sell+=info.sell||0;
       }
       events.push(e);
     }
     days.push({date:d.date,market:d.market,pool,rows,singles});
   }
   return {ticks,days,events,seats,stop,calendar,asof,span};
 }
 // Only look back through the chosen cohort, never through later disclosures.
 // Include cumulative and exceptional boards for inspection, not premium estimates.
 function reports(doc,book,code){
   const live=new Map(book.days.map(d=>[d.date,d.rows.find(x=>x.code===code)]));
   const rows=[];
   for(const d of doc.days){
     if(d.date>book.asof||!d.boards[code])continue;
     let row=live.get(d.date);
     if(!row){
       const stock=(d.pool||doc.pool).rows.find(s=>s.code===code);
       if(!stock)continue;
       const board=d.boards[code];
       row={...stock,day:d.date,board,members:aggregate(board.seats),q:d.quotes[code]||{},ready:{}};
     }
     rows.push(row);
   }
   return rows.sort((a,b)=>b.day.localeCompare(a.day));
 }
 // Weight dates equally. Bartlett lag weights account for overlap in multi-day returns.
 function estimate(events,side,h,base){
   const obs=[],dates=new Map();
   let pending=0,missing=0,count=0;
   for(const e of events){
     if(!signed(e.info,side))continue;
     count++;
     const v=metric(e,h,base);
     if(!v){if(e.ready[h])missing++;else pending++;continue}
     obs.push(v);
     if(!dates.has(e.i))dates.set(e.i,[]);
     dates.get(e.i).push(v);
   }
   const daily=Array.from(dates,([i,arr])=>({i,raw:mean(arr.map(v=>v.raw)),ref:mean(arr.map(v=>v.ref)),diff:mean(arr.map(v=>v.diff))}));
   const n=daily.length,excess=mean(daily.map(x=>x.diff)),raw=mean(daily.map(x=>x.raw)),ref=mean(daily.map(x=>x.ref));
   let low=null,high=null,verdict=n?'样本偏少':pending?'待观察':'暂无样本';
   if(n>=15){
     const residual=new Map(daily.map(x=>[x.i,x.diff-excess]));
     const lag=Math.max(2,periods[h]-1);
     let variance=0;
     for(const [i,r] of residual){
       variance+=r*r;
       for(let j=1;j<=lag;j++)variance+=2*(1-j/(lag+1))*r*(residual.get(i-j)||0);
     }
     const half=1.96*Math.sqrt(Math.max(0,variance)/(n*(n-1)));
     low=excess-half;high=excess+half;
     verdict=low>0?'正溢价迹象':high<0?'负溢价迹象':'尚不明确';
   }
   return {n,raw,ref,excess,low,high,verdict,count,pending,missing,samples:obs.length,
     win:n?daily.filter(v=>v.diff>0).length/n*100:null,daily};
 }
 function rank(book,side,h,base){
   return [...book.seats.values()].map(s=>({...s,net:s.buy-s.sell,...estimate(s.events,side,h,base)}))
     .filter(s=>s.count).sort((a,b)=>b.n-a.n||b.samples-a.samples||b.count-a.count||b.buy-a.buy||a.name.localeCompare(b.name));
 }


 function activity(seat,book){
   const timeline=book.ticks.map(date=>{
     const d=book.days.find(x=>x.date===date),all=seat.events.filter(e=>e.day===date);
     const buy=sum(all.map(e=>e.info.buy||0)),sell=sum(all.map(e=>e.info.sell||0));
     return {date,known:!!d,buy,sell,net:buy-sell,all,market:d?.market.today};
   });
   const half=Math.floor(timeline.length/2);
   const width=Math.min(10,half);
   function stage(days){
     const all=days.flatMap(t=>t.all),buyers=all.filter(e=>e.net>0),sellers=all.filter(e=>e.net<0);
     const full=days.filter(t=>t.known),active=full.filter(t=>t.all.length);
     const topics=new Map();
     for(const e of buyers){
       const k=e.themes?.[0];if(!k)continue;
       topics.set(k,(topics.get(k)||0)+1);
     }
     const primary=[...topics].sort((a,b)=>b[1]-a[1]).slice(0,3);
     const denom=buyers.filter(e=>valid(e.q.today)).length;
     const buy=sum(full.map(t=>t.buy)),sell=sum(full.map(t=>t.sell));
     return {from:days[0]?.date,to:days.at(-1)?.date,n:full.length,active:active.length,buys:buyers.length,sells:sellers.length,
       buy,sell,net:buy-sell,primary,rank:mean(buyers.map(e=>e.rank)),speed:mean(buyers.map(e=>e.q.prior)),
       up:mean(buyers.map(e=>e.q.today)),exit:mean(sellers.map(e=>e.q.today)),
       market:mean(full.filter(t=>t.net>0).map(t=>t.market)),
       strong:denom?100*buyers.filter(e=>e.q.today>=5).length/denom:null};
   }
   const changes=[];
   const prev=new Map();
   for(const e of seat.events){
     const p=prev.get(e.code);
     if(p&&e.net*p.net<0)changes.push({from:p,to:e});
     if(e.net)prev.set(e.code,e);
   }
   return {timeline,changes:changes.reverse(),width,recent:stage(timeline.slice(-width)),before:stage(timeline.slice(-2*width,-width))};
 }
 function shifts(book){
   const width=Math.min(10,Math.floor(book.ticks.length/2));
   if(!width)return [];
   const split=book.ticks.at(-width),start=book.ticks.at(-2*width);
   const output=[];
   for(const s of book.seats.values()){
     const last=s.events.filter(e=>e.day>=split);
     const past=s.events.filter(e=>e.day>=start&&e.day<split);
     if(!last.length&&!past.length)continue;
     const totals=arr=>({buy:sum(arr.map(e=>e.info.buy||0)),sell:sum(arr.map(e=>e.info.sell||0)),
       net:sum(arr.map(e=>e.net)),days:new Set(arr.map(e=>e.day)).size});
     const now=totals(last),was=totals(past),delta=now.net-was.net;
     const change=!last.length?'近期未上榜':!past.length?'前期未上榜':now.net*was.net<0?(now.net>0?'转净买':'转净卖'):delta>0?'净额增加':delta<0?'净额减少':'持平';
     const names=new Map();
     for(const e of last)names.set(e.name,(names.get(e.name)||0)+e.net);
     const namesByNet=[...names].sort((a,b)=>b[1]-a[1]);
     output.push({id:s.id,name:s.name,now,was,delta,change,last,past,
       enter:namesByNet.find(x=>x[1]>0),exit:namesByNet.reverse().find(x=>x[1]<0)});
   }
   return output;
 }
 return {build,reports,estimate,metric,activity,shifts,rank,periods,horizons,sides,benchmarks,signed,channel,net,mean,sum,key};
});
