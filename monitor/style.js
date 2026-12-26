// Market-wide indices and the monitored stock pool are separate populations.
// The price grid includes both 11:30 and 13:00. All intraday calculations
// stop at the displayed minute, including those made from a closing file.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,validDay}=node?require('./cycle.js'):window.MarketCycle;
 const specs=[
   ['sh000016','上证50'],['sh000300','沪深300'],['sh000905','中证500'],['sh000852','中证1000'],
   ['sh563300','中证2000ETF'],['sz399006','创业板指'],['sh000688','科创50'],['bj899050','北证50']
 ].map(([id,name])=>({id,name}));
 const large='sh000300',small='sh000852',spans=[5,15,30];
 const ok=Number.isFinite,positive=v=>ok(v)&&v>0;
 const growth=(v,b)=>positive(v)&&positive(b)?100*(v/b-1):null;
 const delta=(a,b)=>ok(a)&&ok(b)?a-b:null;
 const trade=i=>i>120?i-1:i;
 const index=m=>m>120?m+1:m;
 const clock=t=>t?t.slice(0,2)+':'+t.slice(2):'—';
 const iso=v=>String(v||'').replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3');
 const base='https://web.ifzq.gtimg.cn/appstock/app/';
 function parse(raw,day,prev,closed=false){
   if(!validDay(day)||iso(raw?.date)!==day||!positive(+prev)||!Array.isArray(raw.data))return null;
   const prices=times.map(()=>null);
   let last=-1;
   for(const text of raw.data){
     const [t,p]=String(text).trim().split(/\s+/),i=times.indexOf(t);
     if(i<0)continue; // Ignore auction and post-close reports.
     if(i<=last)return null;
     last=i;
     if(positive(+p))prices[i]=+p;
   }
   if(last<0||closed&&(!positive(prices[0])||!positive(prices[241])))return null;
   return {prev:+prev,step:1,prices};
 }
 function liveRow(doc,id,day){
   const feed=doc?.data?.[id],qt=feed?.qt?.[id];
   if(!qt||qt[2]!==id.slice(2)||iso(String(qt[30]).slice(0,8))!==day)return null;
   return parse(feed.data,day,qt[4]);
 }
 const saved=new Map(),pending=new Map(),states=new WeakMap();
 let pools={},poolTime=0;
 async function json(url){
   const r=await fetch(url,{signal:AbortSignal.timeout(7200),credentials:'omit',cache:'no-cache'});
   if(!r.ok)throw Error(String(r.status));
   return r.json();
 }
 function once(key,fn){
   if(!pending.has(key))pending.set(key,fn().finally(()=>pending.delete(key)));
   return pending.get(key);
 }
 async function load(d){
   const day=d?.day;
   if(!validDay(day))return;
   const now=Date.now(),live=d.active&&!d.replay&&!d.stale;
   const todo=[];
   if(now>poolTime)todo.push(once('pools',async()=>{
     poolTime=now+180000;
     try{pools=await json('./impact-data/style-pools.json')}catch{poolTime=now+30000}
   }));
   const key=day+(live?':live':':archive');
   if(!(saved.get(key)?.until>now))todo.push(once(key,async()=>{
     let rows={};
     if(!live){
       const book=await json('./impact-data/style-'+day+'.json').catch(()=>null);
       if(book?.day===day)rows=book.rows||{};
     }
     // A just-closed session may precede its archive. Never use a different
     // day's quote, and never fetch live rows for an older replay.
     if(live||!Object.keys(rows).length&&!d.replay&&d.stamp==='1500'&&day===new Date(now+28800000).toISOString().slice(0,10)){
       await Promise.allSettled(specs.map(async({id})=>{
         const doc=await json(base+'minute/query?code='+id);
         const row=liveRow(doc,id,day);
         if(row)rows[id]=row;
       }));
     }
     if(saved.size>12)saved.delete(saved.keys().next().value);
     saved.set(key,{rows,until:now+(live?30000:Object.keys(rows).length?180000:30000)});
   }));
   await Promise.allSettled(todo);
 }
 function source(d){
   return saved.get(d.day+(d.active&&!d.replay&&!d.stale?':live':':archive'))?.rows||{};
 }
 const back=(i,n)=>index(trade(i)-n);
 function performanceAt(row,i,span){
   const v=row?.prices?.[i];
   return growth(v,span?row?.prices?.[back(i,span)]:row?.prev);
 }
 // Use a single completed observation across the table. A missing quote at
 // that minute is excluded, never substituted with another session's value.
 function market(d,quotes,span=15){
   const end=validDay(d?.day)?times.indexOf(d.stamp):-1;
   const available=specs.filter(({id})=>positive(quotes?.[id]?.prev));
   const step=available.length&&available.every(({id})=>quotes[id].step===5)?5:1;
   let i=end;
   if(step===5&&end>=0)i=index(Math.floor(trade(end)/5)*5);
   if(d.active&&!d.replay){
     while(i>=0&&end-i<=3&&!available.some(({id})=>positive(quotes[id].prices?.[i])))i--;
     if(end-i>3)i=-1;
   }
   const at=(id,j,n=0)=>j>=0&&j<=i?performanceAt(quotes?.[id],j,n):null;
   const rows=specs.map(r=>({...r,now:at(r.id,i),am:at(r.id,30),score:at(r.id,i,span),
     moves:spans.map(n=>at(r.id,i,n))})).sort((a,b)=>ok(b.score)-ok(a.score)||b.score-a.score);
   const spread=(j,n)=>delta(at(large,j,n),at(small,j,n));
   const side=v=>!ok(v)?'待数据':v>=.2?'大盘占优':v<=-.2?'小盘占优':'接近';
   const lead=spread(i,span),trail=[];
   let last=null;
   for(let j=0;j<=i;j++){
     if(step===5&&(trade(j)%5||j===121))continue;
     const v=spread(j,span),label=side(v);
     if(!ok(v)){last=null;continue}
     if(label!==last)trail.push({stamp:times[j],v,label});
     last=label;
   }
   const pair=[large,small].map((id,n)=>({name:n?'中证1000':'沪深300',c:n?'gold':'blue',
     v:times.map((_,j)=>at(id,j))}));
   return {i,stamp:times[i],step,rows,pair,trail,lead,side:side(lead),am:spread(30,0),today:spread(i,0),
     coverage:rows.filter(r=>ok(r.now)).length};
 }

 function band(s,q){
   const limit=positive(q?.limitUp)?q.limitUp:s.limit;
   if(positive(limit)&&positive(q?.prev)){
     const match=[10,20,30].find(n=>Math.abs(q.prev*(1+n/100)-limit)<=.0051);
     return match?match+'cm':'其他';
   }
   return /^(30|68)/.test(s.code)?'20cm':/^(4|8|92)/.test(s.code)?'30cm':/^(00|60)/.test(s.code)?'10cm':'其他';
 }
 function stocks(ctx,book){
   const {d}=ctx,end=times.indexOf(d.stamp);
   const prevDay=ctx.prevDay||ctx.bundle?.prevDay;
   const prior=validDay(prevDay)&&prevDay<d.day?book?.[prevDay]:null;
   const bundle=ctx.bundle?.day===d.day&&ctx.bundle.prevDay===prevDay&&prevDay<d.day?ctx.bundle:null;
   const priorUp=bundle?.rows?.filter(s=>s.kind==='up')||ctx.group?.up?.rows||ctx.previousRows||[];
   const yesterday=new Map(priorUp.map(s=>[s.code,s]));
   const complete=Number.isInteger(bundle?.counts?.up)&&bundle.counts.up===yesterday.size;
   const seen=new Set(),list=[];
   for(const s of ctx.stocks||d.stocks||[]){
     if(end<0||s.st||/^\*?ST/i.test(s.name)||!['up','broken'].includes(s.kind)||seen.has(s.code))continue;
     if(s.first&&s.first.slice(0,5)>clock(d.stamp))continue;
     seen.add(s.code);
     const q=ctx.lines?.[s.code],line=q?.day===d.day&&(!q.code||q.code===s.code)?q:null;
     const p=new Map((line?.points||[]).filter(([t,v])=>t<=clock(d.stamp)&&positive(v)));
     const opening=p.get('09:30'),price=positive(s.price)?s.price:p.get(clock(d.stamp));
     const old=prior?.[s.code];
     const consistent=positive(old?.close)&&positive(line?.prev)&&Math.abs(old.close-line.prev)<.0051;
     const live=!d.replay||d.stamp==='1500';
     const cap=live&&positive(s.cap)?s.cap:consistent&&positive(old.cap)&&positive(price)?old.cap*price/old.close:null;
     const amount=live&&positive(s.amount)?s.amount:null;
     const boards=Number.isInteger(s.boards)&&s.boards>0?s.boards:
       positive(yesterday.get(s.code)?.boards)?yesterday.get(s.code).boards+1:
       positive(old?.boards)?old.boards+1:complete&&!yesterday.has(s.code)?1:null;
     // Positive prior close and a matching ex-rights base are essential for
     // the two bodies to be comparable. Unobserved names remain unclassified.
     const engulf=consistent&&positive(old.open)&&positive(price)&&positive(opening)?
       old.close<old.open&&opening<=old.close&&price>=old.open:null;
     const path=[30,15,5,0].map(n=>p.get(clock(times[back(end,n)])));
     const rising=path.every(positive)?path.slice(1).every((v,i)=>v>path[i]):null;
     const capType=cap===null?null:cap<50e8?'小于 50 亿':cap<200e8?'50 至 200 亿':'200 亿及以上';
     const size=amount===null?null:amount<5e8?'小于 5 亿':amount<20e8?'5 至 20 亿':'20 亿及以上';
     const level=boards===1?'首板':boards===2?'二板':boards>=3?'三板及以上':null;
     list.push({code:s.code,name:s.name,up:s.kind==='up',amount,cap,estimated:positive(cap)&&!(live&&positive(s.cap)),
       band:band(s,line),level,capType,size,engulf,rising,opened:s.kind==='broken'||s.count>0});
   }
   return list;
 }
 const groups=[
   ['band','涨跌幅档',['10cm','20cm','30cm','其他'],'按涨停价与昨收核对，缺少限价时按证券代码归类。非标准限价可能与通常档位不同。'],
   ['level','首板与连板',['首板','二板','三板及以上'],'按今日尝试的板数分层，三板及以上视作高位。昨日涨停名单不完整时，不推断缺少板数的首板。'],
   ['capType','总市值',['小于 50 亿','50 至 200 亿','200 亿及以上'],'按 50 亿、200 亿分界，下限计入。回放缺市值时，仅对昨收一致、上日有档案的个股按上日总股本估算。'],
   ['size','成交额',['小于 5 亿','5 至 20 亿','20 亿及以上'],'按累计成交 5 亿、20 亿分界，下限计入。没有分时成交额的回放仅在收盘统计。'],
   ['pattern','回封与走势',['曾开板','阳包阴','盘中走高'],'曾开板组的封住家数即回封家数。阳包阴要求昨收低于昨开、今开不高于昨收、现价不低于昨开，仅核对昨日有档案的样本。盘中走高要求 30、15、5 分钟前至当前的四个价位依次抬高。分组可重叠。']
 ];
 function segments(list,key){
   const spec=groups.find(g=>g[0]===key)||groups[0];
   return spec[2].map((label,i)=>{
     const hit=key==='pattern'?['opened','engulf','rising'][i]:null;
     const known=list.filter(s=>(hit?s[hit]:s[key])!=null);
     const members=known.filter(s=>hit?s[hit]:s[key]===label);
     const up=members.filter(s=>s.up).length;
     const values=members.filter(s=>positive(s.amount));
     return {label,members,up,known:known.length,amount:values.length===members.length&&values.length?
       values.reduce((n,s)=>n+s.amount/1e8,0):null};
   });
 }
 const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const str=(x,unit='%')=>ok(x)?(x>=.005?'+':'')+(Math.abs(x)<.005?0:x).toFixed(2)+unit:'—';
 const color=x=>x>0?'up':x<0?'down':'dim';
 const value=(v,u)=>'<span class="'+color(v)+'">'+str(v,u)+'</span>';
 const chip=(label,k,active)=>'<button type="button" class="deskChip" data-st="'+k+'" aria-pressed="'+active+'">'+label+'</button>';
 function summary(ctx){
   const d=ctx.d,m=market(d,source(d),0);
   return ok(m.lead)?m.side+' '+str(Math.abs(m.lead),'').replace('+',''):'指数待补';
 }
 function ranking(m,span){
   const cell=(v,n)=>'<td'+(n===span?' class="stSelected"':'')+'>'+value(v)+'</td>';
   const head=['基准','10:00','当日','近 5 分','近 15 分','近 30 分'];
   return '<div class="deskTable stRank"><table aria-label="指数区间涨跌幅"><thead><tr>'+
     head.map((title,j)=>'<th>'+title+([null,null,0,...spans][j]===span?' ↓':'')+'</th>').join('')+
     '</tr></thead><tbody>'+m.rows.map(r=>'<tr><th scope="row">'+r.name+'</th>'+cell(r.am,-1)+cell(r.now,0)+
       r.moves.map((x,i)=>cell(x,spans[i])).join('')+'</tr>').join('')+'</tbody></table></div>';
 }
 function timeline(m,jump){
   const list=m.trail.slice().reverse();
   return '<div class="stTrail" aria-label="风格切换记录">'+(list.map(r=>{
     const body='<time>'+clock(r.stamp)+'</time><b>'+r.label+'</b><span>'+str(r.v,' 个百分点')+'</span>';
     return jump?'<button type="button" data-st-time="'+r.stamp+'">'+body+'</button>':'<div>'+body+'</div>';
   }).join('')||'<span class="dim">当前区间暂无对照。</span>')+'</div>';
 }
 // Older five-minute bars are displayed at their own cadence. No invented
 // one-minute samples are added to the interactive board chart.
 function sparseChart(pair){
   const all=pair.flatMap(r=>r.v.filter(ok));
   if(!all.length)return '<p class="deskNote">暂无分时记录。</p>';
   const lo=Math.min(0,...all)-.1,hi=Math.max(0,...all)+.1;
   const y=v=>12+130*(hi-v)/(hi-lo),x=i=>44+trade(i)*1.94;
   let svg='';
   for(const tick of [hi,0,lo]){
     const h=y(tick);
     svg+='<path d="M44 '+h+'H510" stroke="var(--line)" stroke-dasharray="3 4"/>'+
       '<text x="40" y="'+(h+4)+'" text-anchor="end">'+tick.toFixed(2)+'</text>';
   }
   for(const row of pair){
     let line='',draw=false;
     for(let i=0;i<times.length;i++){
       if(i===121||trade(i)%5)continue;
       const v=row.v[i];
       if(ok(v))line+=(draw?'L':'M')+x(i)+' '+y(v);
       draw=ok(v);
     }
     svg+='<path d="'+line+'" fill="none" stroke="var(--'+row.c+')" stroke-width="2"/>';
   }
   return '<svg class="stSparse" role="img" aria-label="沪深300 与中证1000 的 5 分钟涨跌幅" viewBox="0 0 520 170">'+svg+
     '<text x="44" y="164">09:30</text><text x="278" y="164" text-anchor="middle">11:30 / 13:00</text>'+
     '<text x="510" y="164" text-anchor="end">15:00</text></svg>';
 }
 function preference(list,s,ctx){
   const [key,,,note]=groups.find(g=>g[0]===s.group),rows=segments(list,key);
   const up=list.filter(x=>x.up),first=up.filter(x=>x.level==='首板').length;
   const multi=up.filter(x=>x.level&&x.level!=='首板').length;
   const est=list.filter(x=>x.estimated).length;
   const selected=rows[s.pick];
   return '<div class="deskBar stDivider"><b>触板股偏好</b><span>封住 '+up.length+' 家 · 未回封 '+(list.length-up.length)+
     ' 家</span><span class="dim">封住的个股中，首板 '+first+' 家 · 连板 '+multi+' 家</span></div>'+
     '<div class="deskBar">'+groups.map(([k,title])=>chip(title,k,key===k)).join('')+'</div>'+
     '<div class="stGroups">'+rows.map((r,i)=>{
       const count=r.members.length;
       return '<button type="button" class="stGroup" aria-pressed="'+(s.pick===i)+'" data-st-pick="'+i+'"><b>'+r.label+'</b>'+
         '<strong>'+(r.known?count+' 家':'—')+'</strong><span>封住 '+(r.known?r.up:'—')+' · 未回封 '+(r.known?count-r.up:'—')+'</span>'+
         '<span class="stMeter"><i style="width:'+(count?r.up/count*100:0)+'%"></i></span>'+
         '<small>封板率 '+(count?(r.up*100/count).toFixed(1)+'%':'—')+' · 可比 '+r.known+'/'+list.length+' 家</small>'+
         (key==='size'&&ok(r.amount)?'<small>累计成交 '+r.amount.toFixed(2)+' 亿</small>':'')+'</button>';
     }).join('')+'</div>'+
     (selected?'<div class="deskBar stMembers"><b>'+selected.label+'</b>'+
       (selected.members.map(x=>{
         const text=esc(x.name||x.code)+' · '+(x.up?'封住':'未封');
         return ctx.openStock?'<button class="deskChip" data-st-code="'+esc(x.code)+'">'+text+'</button>':'<span>'+text+'</span>';
       }).join('')||'<span class="dim">当前无符合条件的记录。</span>')+'</div>':'')+
     '<p class="deskNote">'+note+(key==='capType'?' 本次估算 '+est+' 家。':'')+
     ' 仅统计当时能确认的非 ST 涨停与炸板股，缺项不计。点击分组查看个股。</p>';
 }
 function render(el,ctx){
   const s=states.get(el)||{span:15,group:'band',pick:-1};
   states.set(el,s);
   const {span}=s,d=ctx.d,m=market(d,source(d),span),list=stocks(ctx,pools);
   const label=span?'近 '+span+' 分':'当日',top=m.rows.find(r=>ok(r.score));
   const tile=(title,v,foot)=>'<div><span>'+title+'</span><b>'+v+'</b><small>'+foot+'</small></div>';
   const savedScroll=el.querySelector('.stTrail')?.scrollTop||0;
   const scrollX=el.querySelector('.stRank')?.scrollLeft||0;
   const focus=el.contains(el.ownerDocument.activeElement)?el.ownerDocument.activeElement?.dataset?.st:null;
   const period=[0,...spans].map(n=>chip(n?'近 '+n+' 分':'当日',n,n===span)).join('');
   const full=m.coverage===specs.length;
   el.innerHTML='<div class="deskBar"><b>区间排名</b>'+period+
     '<span class="'+(full?'dim':'gold')+'">可比 '+m.coverage+'/'+specs.length+' · '+clock(m.stamp)+' · '+m.step+' 分钟线</span></div>'+
     '<div class="deskTiles stTiles">'+tile('早盘差值 · 10:00',value(m.am,''),'相对昨收 · 百分点')+
     tile('当日差值 · 百分点',value(m.today,''),'沪深300 − 中证1000')+
     tile(label+'风格',m.side,'差值 '+str(m.lead,' 个百分点'))+
     tile(label+'领先',top?.name||'—',top?'区间涨跌 '+str(top.score):'等待足够样本')+'</div>'+
     '<div class="stLayout"><section class="stChart"><div class="deskBar"><b>当日涨跌幅</b>'+
     '<span style="color:var(--blue)">━ 沪深300</span><span class="gold">━ 中证1000</span></div>'+
     (m.step===5?sparseChart(m.pair):m.pair.some(r=>r.v.some(ok))?'<div id="styleChart" class="chart"></div>':'<p class="deskNote">暂未取得该时刻的指数数据。</p>')+
     '<div class="deskBar"><b>'+label+'风格切换</b><span class="dim">最新在前'+(ctx.jump?' · 点击回放':'')+'</span></div>'+
     timeline(m,ctx.jump)+'</section>'+ranking(m,span)+'</div>'+
     '<p class="deskNote">沪深300 涨幅减中证1000 涨幅，差值达到 +0.20 个百分点记为大盘占优，低至 −0.20 记为小盘占优。'+
     '10:00 和当日涨幅相对昨收，区间按交易分钟计算。腾讯行情提供 7 个指数和中证2000ETF（563300，代理）。'+
     (m.step===5?'本日按已完成的 5 分钟行情展示。':'')+'缺项显示 —。</p>'+preference(list,s,ctx);
   const trail=el.querySelector('.stTrail');
   trail.scrollTop=savedScroll;
   el.querySelector('.stRank').scrollLeft=scrollX;
   for(const b of el.querySelectorAll('[data-st]')){
     b.onclick=()=>{
       const k=b.dataset.st;
       if(groups.some(g=>g[0]===k)){s.group=k;s.pick=-1}else s.span=+k;
       render(el,ctx);
     };
     if(b.dataset.st===focus)b.focus({preventScroll:true});
   }
   for(const b of el.querySelectorAll('[data-st-time]'))b.onclick=()=>ctx.jump(b.dataset.stTime);
   for(const b of el.querySelectorAll('[data-st-code]'))b.onclick=()=>ctx.openStock(b.dataset.stCode);
   for(const b of el.querySelectorAll('[data-st-pick]'))b.onclick=()=>{
     const i=+b.dataset.stPick;s.pick=s.pick===i?-1:i;render(el,ctx);
   };
   if(el.querySelector('#styleChart'))ctx.plot('styleChart',m.pair,'%',2,true);
 }
 const api={load,summary,render};
 if(node)module.exports={...api,base,specs,parse,liveRow,market,stocks,segments};
 else window.DeskStyle=api;
})();
