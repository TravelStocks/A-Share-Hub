// Follow each signal from its own trigger minute. A model run cannot
// change the journal or look beyond the visible cursor.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,clock,idx}=node?require('./pulse-model.js'):window.PulseModel;
 const horizons=[5,15,30,'close'];
 const valid=Number.isFinite,positive=n=>valid(n)&&n>0;
 const key=v=>String(v||'').trim().replace(/概念$/,'').toLowerCase();
 const label={up:'修复',down:'恶化',mixed:'分化',flat:'持平',pending:'待观察',late:'时间不足',missing:'缺样本'};
 const trendSlot=t=>idx(t)+15+(t>='1300'?1:0);
 function numeric(n,places=0){
   const v=Number(n.toFixed(places));
   if(n!==0&&!v)return n>0?'<'+(10**-places).toFixed(places):'>-'+(10**-places).toFixed(places);
   return (v>0?'+':'')+v.toFixed(places);
 }
 function money(y){
   const scale=Math.abs(y)>=1e8?1e8:Math.abs(y)>=1e4?1e4:1;
   return numeric(y/scale,scale===1e8?2:0)+(scale===1e8?' 亿':scale===1e4?' 万':' 元');
 }
 function direction(values){
   const up=values.some(n=>n>0),down=values.some(n=>n<0);
   return up&&down?'mixed':up?'up':down?'down':'flat';
 }
 function sectorFor(sectors,a){
   if(a.k==='loss'){
     const id=a.id?.split('|')[1];
     if(id){
       const matches=sectors.filter(s=>String(s.id)===id);
       return matches.length===1?matches[0]:null;
     }
   }
   if(!a.theme||a.theme==='未分类')return null;
   const matches=sectors.filter(s=>key(s.name)===key(a.theme));
   return matches.length===1?matches[0]:null;
 }
 function compare(ctx,a,to){
   const from=a.stamp,{d}=ctx;
   if(a.k==='loss'||a.k==='start'){
     const s=sectorFor(d.sectors||[],a);
     const x=s?.line?.[from],y=s?.line?.[to],p=s?.money?.[from],q=s?.money?.[to];
     if(![x,y,p,q].every(valid))return null;
     return {state:direction([y-x,q-p]),text:'强度 '+numeric(y-x)+' 点 · 净额 '+money(q-p)};
   }
   if(a.k==='high'){
     const line=ctx.lines?.[a.code];
     if(!line||line.day!==d.day||line.code!==a.code||!Array.isArray(line.points))return null;
     const at=t=>{
       const v=line.points.filter(r=>Array.isArray(r)&&r[0]===clock(t)).map(r=>r[1]);
       return positive(v[0])&&v.every(p=>p===v[0])?v[0]:null;
     };
     const x=at(from),y=at(to);
     if(!positive(x)||!positive(y))return null;
     const limit=positive(line.limitUp)&&y===line.limitUp?' · 触及涨停价':
       positive(line.limitDown)&&y===line.limitDown?' · 触及跌停价':'';
     return {state:direction([y-x]),text:'股价 '+numeric(100*(y/x-1),2)+'%'+limit};
   }
   const get=(k,t)=>d.trend?.[k]?.[trendSlot(t)];
   const count=x=>Number.isInteger(x)&&x>=0;
   if(a.k==='split'){
     const x=get('SZ',from),y=get('SZ',to);
     if(!count(x)||!count(y))return null;
     const base=ctx.benchmark?.[idx(from)],end=ctx.benchmark?.[idx(to)];
     const percent=positive(base)&&positive(end)&&from!=='1300'?numeric(100*(end/base-1),2)+'%':'—';
     return {state:direction([y-x]),text:'上涨 '+numeric(y-x)+' 家 · 上证 '+percent};
   }
   if(['open','cool','heal'].includes(a.k)){
     const rate=t=>{
       const u=get('ZT',t),b=get('ZBJS',t);
       return count(u)&&count(b)&&u+b>0?100*u/(u+b):null;
     };
     const x=rate(from),y=rate(to),f=get('DT',from),g=get('DT',to);
     if(!valid(x)||!valid(y)||!count(f)||!count(g))return null;
     return {state:direction([y-x,f-g]),text:'封板率 '+numeric(y-x,2)+' 个百分点 · 跌停 '+numeric(g-f)+' 家'};
   }
   return null;
 }
 function visible(d,a){
   const seen=a?.observed;
   return idx(d?.stamp)>=0&&idx(a?.stamp)>=0&&a.stamp<=d.stamp&&(!a.day||a.day===d.day)&&
     (!seen||typeof seen==='string'&&seen.slice(0,10)===d.day&&seen.slice(11,16).replace(':','')<=d.stamp);
 }
 function at(ctx,a,horizon){
   const {d}=ctx;
   if(!horizons.includes(horizon)||!visible(d,a))return null;
   const i=idx(a.stamp),j=horizon==='close'?times.length-1:i+horizon;
   if(j<=i||j>=times.length)return {state:'late'};
   const stamp=times[j];
   if(stamp>d.stamp)return {state:'pending',stamp};
   const value=compare(ctx,a,stamp);
   return value?{...value,stamp}:{state:'missing',stamp};
 }
 function analyze(ctx,events,horizon=15){
   const counts=Object.fromEntries(Object.keys(label).map(k=>[k,0]));
   const rows=[];
   for(const a of events){
     const result=at(ctx,a,horizon);
     if(!result)continue;
     rows.push({a,result});counts[result.state]++;
   }
   const n=counts.up+counts.down+counts.mixed+counts.flat;
   return {rows,counts,n,total:rows.length};
 }
 const api={horizons,label,at,analyze};
 if(node)module.exports=api;else window.AlertFollow=api;
})();
