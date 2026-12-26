// A sector is identified by its provider ID. Never add flows across overlapping baskets.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,idx}=node?require('./pulse-model.js'):window.PulseModel;
 const valid=Number.isFinite, key=n=>String(n||'').trim().replace(/概念$/,'').toLowerCase();
 const change=(a,b)=>valid(a)&&valid(b)?a-b:null;
 const iso=t=>t.slice(0,2)+':'+t.slice(2);
 const positive=x=>valid(x)&&x>0;
 function market(data){
   const groups=new Map(),rows=[];
   for(const s of data.stocks||[]){
     if(s.st||/^\*?ST/i.test(s.name))continue;
     const k=key(s.group),g=groups.get(k)||{up:0,broken:0,down:0,height:0};
     if(['up','broken','down'].includes(s.kind))g[s.kind]++;
     if(s.kind==='up'&&valid(s.boards))g.height=Math.max(g.height,s.boards);
     groups.set(k,g);
   }
   for(const s of data.sectors||[]){
     if(!valid(s.strength))continue;
     const g=groups.get(key(s.name));
     rows.push({id:String(s.id),name:s.name,strength:s.strength,net:valid(s.net)?s.net:null,
       up:g?.up||0,broken:g?.broken||0,down:g?.down||0,height:g?.height||0});
   }
   rows.sort((a,b)=>b.strength-a.strength||a.id.localeCompare(b.id));
   let rank=0;
   rows.forEach((r,i)=>{if(!i||r.strength!==rows[i-1].strength)rank=i+1;r.rank=rank;r.n=rows.length});
   return rows;
 }
 function archive(data){
   if(data.stamp!=='1500'||!data.stocks?.length)throw Error('Incomplete market');
   const rows=market(data);
   if(!rows.length)throw Error('No sectors');
   return Object.fromEntries(rows.map(r=>[r.id,[r.name,r.strength,r.net,r.up,r.broken,r.down,r.height,r.rank,r.n]]));
 }
 function past(doc,day,id,name){
   const a=doc?.sectors?.[day]?.[id];
   if(!a||key(a[0])!==key(name))return null;
   const [,strength,net,up,broken,down,height,rank,n]=a;
   return {day,id,name,strength,net,up,broken,down,height,rank,n};
 }
 const top=r=>!!r&&r.n>=40&&r.rank<=Math.ceil(r.n*.1)&&r.strength>0;
 const strong=r=>top(r)&&r.up>=2;
 function phase(now,days){
   const last=days.at(-1),before=days.slice(0,-1),active=strong(now);
   if(!now)return ['缺档','该日无板块记录'];
   if(now.n<40)return ['样本不足','可比较板块少于 40 个'];
   if(active&&last&&!strong(last)&&before.slice(-4).some(strong)&&positive(now.net))
     return ['二波','前期活跃，上一日走弱，重新进入前列且资金净流入'];
   if(active&&now.up>=5&&now.rank<=3&&now.broken*2<=now.up)
     return ['高潮','强度前三，至少 5 家涨停，未封数不超过涨停一半'];
   if(active&&strong(last)&&now.up>=last.up&&now.strength>=last.strength)
     return ['发酵','连续活跃，涨停家数和强度均未回落'];
   if(active&&strong(last)&&(now.broken>=now.up||now.net<0||now.up<last.up))
     return ['分歧','仍在前列，但有开板压力、资金流出或涨停减少'];
   if(active&&!strong(last))return last?['启动','进入强度前 10%，至少 2 家涨停']:['活跃','当前活跃，缺少上个交易日对照'];
   if(active)return ['活跃','强度位于前 10%，至少 2 家涨停'];
   if(strong(last)||last&&before.slice(-2).some(strong)){
     if(!top(now)&&now.up<2&&now.net<0)return ['退潮','近期活跃，当前排名和涨停家数走弱且资金流出'];
     return ['分歧','近期活跃，当前未同时满足强度和涨停条件'];
   }
   return ['观察','暂未满足活跃条件'];
 }
 function migration(s,stamp,row,days){
   const i=idx(stamp),m=s.money||{},line=s.line||{};
   const at=(v,n)=>i>=n?v[n===0?stamp:times[i-n]]:null;
   const f=n=>change(at(m,0),at(m,n)),swing=n=>change(at(line,0),at(line,n));
   const a=f(5),b=f(15),c=f(30),old=change(c,b),move=swing(5),long=swing(15);
   const legs=[15,10,5].map(n=>change(at(m,n-5),at(m,n)));
   const [x,y,z]=legs,complete=legs.every(valid);
   const tags=[],limit=5e6;
   if(valid(b)&&b>=limit&&old<=-limit)tags.push(days.slice(-5).some(strong)?'主线回流':'转入');
   if(b<=-limit&&old>=limit)tags.push('转出');
   if(complete&&x>=limit&&x<y&&y<z)tags.push('加速流入');
   else if(complete&&legs.every(n=>n>=limit))tags.push('持续流入');
   if(complete&&legs.every(n=>n<=-limit))tags.push('持续流出');
   if(valid(b)&&Math.abs(b)>=limit&&valid(long)&&Math.abs(long)>=100&&long*b<0)tags.push('资金与强度背离');
   if(b<=-3e7&&long<=-300)tags.push('集中撤退');
   if(b>=limit&&long>=100&&top(row)&&row.up>=2&&days.at(-1)&&!strong(days.at(-1)))tags.push('主线启动');
   return {a,b,c,move,long,old,tags,legs,complete,points:[15,10,5,0].map(n=>i>=n?iso(n?times[i-n]:stamp):'')};
 }
 function scan(d,doc){
   const dates=Object.keys(doc?.sectors||{}).filter(t=>t<d.day).sort().slice(-14);
   const map=new Map(d.sectors.map(s=>[String(s.id),s]));
   return market(d).map(row=>{
     const s=map.get(row.id);
     const days=dates.map(day=>past(doc,day,row.id,row.name));
     const [stage,reason]=phase(row,days);
     const count=days.slice(-5).filter(strong).length;
     return {...row,day:d.day,days,dates,count,stage,reason,...migration(s,d.stamp,row,days)};
   });
 }
 const api={market,archive,past,top,strong,phase,migration,scan,key};
 if(node)module.exports=api;else window.Rotation=api;
})();
