(() => {
'use strict';
const $ = id => document.getElementById(id);
const icons = {
  calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M3 10h18M8 3v4m8-4v4M7 14h2m4 0h2m-8 3h2',
  refresh:'M20 11a8 8 0 0 0-14-4l-3 3m0-6v6h6m-5 3a8 8 0 0 0 14 4l3-3m0 6v-6h-6',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v.4',
  moon:'M20 15A9 9 0 0 1 9 4a9.3 9.3 0 1 0 11 11Z',
  flow:'M3 7h17l-4-4m4 4-4 4M21 17H4l4 4m-4-4 4-4',
  wave:'M2 13h5l3-10 5 18 3-10 2 2h2',rank:'M4 20V10m6 10V4m6 16v-7m5 7H2',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  signal:'M8 7a7 7 0 0 0 0 10M5 4a11 11 0 0 0 0 16M16 7a7 7 0 0 1 0 10M19 4a11 11 0 0 1 0 16M14 12a2 2 0 1 0-4 0 2 2 0 1 0 4 0',
  lines:'M2 17l6-7 4 4 9-11M2 22l6-6 4 4 9-10',chevron:'M5 9l7 7 7-7',
  bolt:'M14 2 3 14h8l-1 8 11-13h-8Z',out:'M14 4h6v6m0-6L10 14m0-9H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-4',
  expand:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',x:'M5 5l14 14M5 19 19 5',
  layers:'M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5'
};
document.querySelectorAll('[data-i]').forEach(el => el.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[el.dataset.i]+'"/></svg>');
const radar = 'https://travelstocks.github.io/A-Share-Market-Radar/';
const num=Number.isFinite, esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const color=n=>!num(n)||!n?'':n>0?'up':'down';
const fmt=(n,p=0)=>num(n)?n.toLocaleString('en-US',{minimumFractionDigits:p,maximumFractionDigits:p}):'—';
const signed=(n,p=0)=>num(n)?(n>0?'+':'')+fmt(n,p):'—';
const delta=(x,y)=>num(x)&&num(y)?x-y:null;
const pct=v=>num(v)?signed(v,2)+'%':'—';
const amount=n=>!num(n)?'—':Math.abs(n)>=1e8?fmt(n/1e8,2)+'亿':fmt(n/10000)+'万';
const net=n=>num(n)?signed(n/1e8,2):'—';
const key=s=>String(s||'').trim().replace(/概念$/,'').toLowerCase();
const time=t=>t?t.slice(0,2)+':'+t.slice(2,4):'—';
const last=vs=>(vs||[]).findLast(num)??null;
const empty=s=>'<div class="empty">'+esc(s)+'</div>';
const cn=()=>new Date(Date.now()+28800000).toISOString();
const dateOK=s=>/^\d{4}-\d\d-\d\d$/.test(s||'')&&Number.isFinite(Date.parse(s))&&new Date(s).toISOString().slice(0,10)===s;
const palette=['blue','gold','violet','green'];
const tickNames=[];
for(let k=555;k<=900;k++)if(k<=690||k>=780)tickNames.push(String(Math.floor(k/60)*100+k%60).padStart(4,'0'));
const ticks=tickNames.slice(15);
const tradingIndex=t=>{const i=ticks.indexOf(t);return i>120?i-1:i};
function before(t,n){
  const j=tradingIndex(t)-n;
  return j<0?'':ticks[j+(j>120?1:0)];
}
function minuteDiff(curve,t,n){return delta(curve?.[t],curve?.[before(t,n)])}
const prev=(n,cmp,unit='',p=0)=>num(n)&&cmp!=null&&cmp!==''&&num(+cmp)?'较昨 '+signed(n-(+cmp),p)+unit:'暂无可比';
const cmpText=(d,k,v,unit='',p=0)=>prev(v,d.comparison?.[k],unit,p);
let d,day='',cursor='',allDays=[],session,epoch=0,timer,ctrl,planned=0,lastLive;
let stocks=[],sectors=[],groups,chosen='',period=0,sort='strength',dir=-1,trend='breadth',pool='back',etfSort='ratio5',etfDir=-1,etf;
let lines={},pending=new Set(),queue=[],busy=0,activeModal=null;
const fetching=()=>!!$('refresh').disabled;
function selectTabs(attr,v){document.querySelectorAll('[data-'+attr+']').forEach(b=>{
  const on=b.dataset[attr]===String(v);b.classList.toggle('on',on);b.setAttribute('aria-pressed',on);
})}
function tag(label,c){return '<i class="key" style="--c:var(--'+c+')"></i>'+esc(label)}
function sorted(rows,k,order){
 return [...rows].sort((a,b)=>{
   if(a[k]==null||b[k]==null)return Number(a[k]==null)-Number(b[k]==null);
   return order*(typeof a[k]==='string'?a[k].localeCompare(b[k],'zh'):a[k]-b[k]);
 });
}
function activeSort(attr,k,order){
 document.querySelectorAll('[data-'+attr+']').forEach(b=>{
   b.dataset.text ||= b.textContent;
   const on=b.dataset[attr]===k;
   b.classList.toggle('picked',on);b.textContent=b.dataset.text+(on?(order>0?' ↑':' ↓'):'');
 });
}
function spark(vals,c) {
 const ns=vals.filter(num);
 if(ns.length<2)return '';
 const lo=Math.min(...ns),hi=Math.max(...ns);
 let open=false,points='';
 vals.forEach((v,i)=>{if(num(v)){points+=(open?'L':'M')+(i*96/(vals.length-1)).toFixed(1)+' '+(hi===lo?12:21-18*(v-lo)/(hi-lo)).toFixed(1);open=true}else open=false});
 return '<svg class="spark" aria-hidden="true" viewBox="0 0 96 24" preserveAspectRatio="none"><path d="'+points+'" fill="none" vector-effect="non-scaling-stroke" stroke-width="1.35" stroke="var(--'+c+')" stroke-linejoin="round"/></svg>';
}
// A morning and an afternoon curve share the lunch boundary. Never extend a
// line into time that has not traded, and never join over a missing minute.
function plot(id,raw,unit='',precision=0,zero=false){
 const el=$(id);
 if(!el)return;
 const rows=raw.filter(r=>r.v.some(num));
 if(!rows.length){el.innerHTML=empty('暂无可比的同日分时');el.onpointermove=null;return}
 const series=rows.flatMap(r=>r.v.filter(num));
 const low=Math.min(...series),high=Math.max(...series),pad=(high-low)*.09||(Math.abs(high)*.03||1);
 const lo=zero?Math.min(0,low-pad):low-pad,hi=zero?Math.max(0,high+pad):high+pad;
 const w=Math.max(200,el.clientWidth),h=Math.max(85,el.clientHeight);
 const left=precision?44:39,right=w-7,top=14,base=h-24;
 const x=i=>(left+(i>120?i-1:i)*(right-left)/240),y=v=>base-(v-lo)*(base-top)/(hi-lo);
 let s='';
 for(let i=0;i<=4;i++){
   if(h<145&&i%2)continue;
   const v=hi-i*(hi-lo)/4,py=y(v);
   s+='<path d="M'+left+' '+py+'H'+right+'" stroke="var(--line)" stroke-dasharray="3 3"/><text text-anchor="end" x="'+(left-6)+'" y="'+(py+4)+'">'+fmt(v,precision)+unit+'</text>';
 }
 if(lo<0&&hi>0)s+='<path d="M'+left+' '+y(0)+'H'+right+'" stroke="var(--muted)" opacity=".6"/>';
 for(const i of [0,60,120,181,241]){
   if(w<355&&[60,181].includes(i))continue;
   s+='<text text-anchor="'+(i===0?'start':i===241?'end':'middle')+'" x="'+x(i)+'" y="'+(h-5)+'">'+(i===120?'11:30 / 13:00':time(ticks[i]))+'</text>';
 }
 rows.forEach(({v,c})=>{
   let path='',start=false,end=-1;
   v.forEach((p,i)=>{if(!num(p)){start=false;return}
    path+=(start?'L':'M')+x(i).toFixed(1)+' '+y(p).toFixed(1);start=true;end=i;
   });
   if(end>=0)s+='<path d="'+path+'" fill="none" stroke="var(--'+c+')" stroke-width="1.75" stroke-linejoin="round"/><circle cx="'+x(end)+'" cy="'+y(v[end])+'" r="2.5" fill="var(--'+c+')"/>';
 });
 el.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" role="img" aria-label="'+esc(rows.map(r=>r.name).join('、')+' 分时')+'">'+s+'<path class="cross" stroke="var(--tone)" stroke-dasharray="3 2"/></svg><div class="tip" hidden></div>';
 const cross=el.querySelector('.cross'),tip=el.querySelector('.tip');
 el.onpointermove=el.onpointerdown=e=>{
   const n=Math.min(240,Math.max(0,Math.round(240*(e.clientX-el.getBoundingClientRect().left-left)/(right-left))));
   const i=n===120&&rows.some(r=>num(r.v[121]))?121:n>120?n+1:n;
   cross.setAttribute('d','M'+x(i)+' '+top+'V'+base);
   tip.innerHTML='<strong>'+time(ticks[i])+'</strong>'+rows.map(r=>'<div>'+tag(r.name,r.c)+'　'+fmt(r.v[i],precision)+(num(r.v[i])?unit:'')+'</div>').join('');
   tip.hidden=false;tip.style.left=Math.max(0,Math.min(w-tip.offsetWidth,x(i)>w*.55?x(i)-tip.offsetWidth-8:x(i)+8))+'px';
 };
 el.onpointerleave=()=>{tip.hidden=true;cross.removeAttribute('d')};
}
function stats(){
 const v=k=>d.replay?d.trend?.[k]?.[ticks.indexOf(d.stamp)+15]:last(d.trend?.[k]);
 const summarized=d.replay&&d.stamp!=='1500'||d.auctionOnly;
 const sealLine=AlertModel.rates(d.trend);
 const discrepancy=summarized?{ZT:stocks.filter(s=>s.kind==='up').length,DT:d.downMissing?null:stocks.filter(s=>s.kind==='down').length,ZBJS:stocks.filter(s=>s.kind==='broken').length}:{};
 const up=summarized?v('ZT'):stocks.filter(s=>s.kind==='up').length;
 const down=summarized?v('DT'):d.downMissing?null:stocks.filter(s=>s.kind==='down').length;
 const opens=summarized?v('ZBJS'):stocks.filter(s=>s.kind==='broken').length,backs=stocks.filter(s=>s.kind==='up'&&s.count).length;
 const rate=num(up)&&num(opens)&&up+opens?100*up/(up+opens):null,flow=num(v('ZHULI'))?v('ZHULI')/1e4:null;
 if(d.stamp==='1500'&&num(rate)&&sealLine.length===257)sealLine[256]=rate;
 const rising=v('SZ'),falling=v('XD');
 const fields=[
  ['上涨家数',fmt(rising),'up','下跌 '+fmt(falling),'SZ'],
  ['涨停',fmt(up),'up',cmpText(d,'ZT',up,' 家'),'ZT'],
  ['跌停',fmt(down),'down',cmpText(d,'DT',down,' 家'),'DT'],
  ['未回封',fmt(opens),'gold',(summarized?'分钟回封 ':'回封 ')+backs+' 家','ZBJS'],
  ['封板率',num(rate)?fmt(rate,1)+'%':'—','',cmpText(d,'FB',rate,' 个百分点',1),'FB'],
  ['两市成交 · 亿',fmt(v('DPLN')),'',cmpText(d,'DPLN',v('DPLN'))],
  ['主力净额 · 亿',signed(flow,2),color(flow),num(flow)&&d.comparison?.ZHULI!=null?'较昨 '+signed(flow-Number(d.comparison.ZHULI)/1e4,2):'暂无可比']
 ];
 const badge=(k,n)=>num(discrepancy[k])&&discrepancy[k]!==n?'<small class="gold" title="顶部为市场汇总，明细按个股分钟走势及快照重建，覆盖范围或采样时刻可能不同">明细 '+discrepancy[k]+'</small>':'';
 $('stats').innerHTML=fields.map(([title,value,c,sub,k])=>'<div class="stat"><label>'+title+badge(k,({ZT:up,DT:down,ZBJS:opens})[k])+'</label><strong class="'+c+'">'+value+'</strong><p title="'+esc(sub)+'">'+esc(sub)+'</p>'+(k?spark((k==='FB'?sealLine:d.trend[k]||[]).slice(15),({up:'red',down:'green',gold:'gold'})[c]||'blue'):'')+'</div>').join('');
}
function buildLists(){
 stocks=d.stocks.filter(s=>!s.st);
 groups=new Map();
 for(const s of stocks){
   const k=key(s.group);
   if(!groups.has(k))groups.set(k,{name:s.group,list:[]});
   groups.get(k).list.push(s);
 }
 sectors=d.sectors.map((s,i)=>{
   const g=groups.get(key(s.name))?.list||[];
   return {...s,index:i,move:minuteDiff(s.line,d.stamp,5),up:g.filter(v=>v.kind==='up').length,broken:g.filter(v=>v.kind==='broken').length};
 });
 const ranked=[...groups].map(([k,g])=>[k,g,g.list.filter(s=>s.kind==='up').length,g.list.filter(s=>s.kind!=='down').length])
   .sort((a,b)=>b[2]-a[2]||b[3]-a[3]||b[1].list.length-a[1].list.length);
 if(d.replay&&(!pinnedTheme||!groups.has(chosen)&&!sectors.some(s=>key(s.name)===chosen&&num(s.strength)))){
   chosen='';pinnedTheme=false;
 }
 if(!chosen)chosen=ranked[0]?.[0]||key(sorted(sectors,'strength',-1)[0]?.name);
 const opts=ranked.map(([k,g])=>[k,g.name]);
 if(chosen&&!groups.has(chosen))opts.unshift([chosen,sectors.find(s=>key(s.name)===chosen)?.name||chosen]);
 $('topic').innerHTML=opts.map(([k,name])=>'<option value="'+esc(k)+'">'+esc(name)+'</option>').join('');
 $('topic').value=chosen;
}
function drawFlow(){
 selectTabs('period',period);
 const rows=sectors.map(s=>({...s,value:period?minuteDiff(s.money,d.stamp,period):s.net})).filter(s=>num(s.value));
 const sides=[rows.filter(s=>s.value>0).sort((a,b)=>b.value-a.value),rows.filter(s=>s.value<0).sort((a,b)=>a.value-b.value)];
 $('cover').textContent='可比 '+rows.length+'/'+sectors.length;
 const max=Math.max(1,...rows.map(s=>Math.abs(s.value)));
 const btn=(r,i)=>{
   if(!r)return '<span></span>';
   const name='<span>'+esc(r.name)+'</span>',val='<b>'+net(r.value)+'</b>';
   return '<button data-sector="'+r.index+'" class="'+color(r.value)+'" title="'+esc(r.name)+' · '+net(r.value)+' 亿" style="--w:'+Math.max(.6,100*Math.abs(r.value)/max)+'%">'+(i?val+name:name+val)+'</button>';
 };
 const count=Math.max(...sides.map(a=>a.length));
 $('money').innerHTML=count?Array.from({length:count},(_,i)=>'<div class="moneyline">'+btn(sides[0][i],0)+btn(sides[1][i],1)+'</div>').join(''):empty('暂无足够的同日对照数据');
}
function drawStrength(){
 const term=key($('search').value);
 const available=sectors.filter(s=>!d.replay||num(s.strength));
 const shown=sorted(available.filter(s=>key(s.name).includes(term)||String(s.id).includes(term)),sort,dir);
 activeSort('sort',sort,dir);
 const covered=sectors.filter(s=>num(s[sort==='move'?'move':sort==='net'?'net':'strength'])).length;
 $('coverage').title='可比数为当前排序指标可用的板块数量，搜索不影响统计';
 $('coverage').textContent=(term?'匹配 '+shown.length+' · ':'')+'可比 '+covered+'/'+sectors.length;
 $('sectors').innerHTML=shown.map((s,i)=>'<button class="line sectors '+(key(s.name)===chosen?'selected':'')+'" data-sector="'+s.index+'" title="'+esc(s.name)+'"><b><small>'+String(i+1).padStart(2,'0')+'</small>'+esc(s.name)+'</b><span>'+fmt(s.strength)+'</span><span class="'+color(s.move)+'">'+signed(s.move)+'</span><span class="'+color(s.net)+'">'+net(s.net)+'</span><span>'+s.up+' / '+s.broken+'</span></button>').join('')||empty('没有匹配的板块');
}

function trendPlot(){
 selectTabs('trend',trend);
 const defs=trend==='breadth'?[['SZ','上涨','red'],['XD','下跌','green']]:
   trend==='limits'?[['ZT','涨停','red'],['DT','跌停','green'],['ZBJS','未回封','gold']]:[['ZHULI','主力净额','blue']];
 const flow=trend==='flow';
 const rows=defs.map(([k,name,c])=>({name,c,v:(d.trend[k]||[]).slice(15).map(x=>num(x)?x/(flow?1e4:1):null)}));
 $('trendLegend').innerHTML=rows.map(r=>'<span>'+tag(r.name,r.c)+' <b>'+fmt(last(r.v),flow?2:0)+(flow?' 亿':'')+'</b></span>').join('');
 plot('trendChart',rows,'',flow?1:0,true);
 const deltaRows=rows.map(r=>{
   const i=ticks.indexOf(d.stamp),j=ticks.indexOf(before(d.stamp,5));
   const change=delta(r.v[i],r.v[j]);
   return '<span>'+r.name+' <b class="'+(flow?color(change):'')+'">'+signed(change,flow?2:0)+(flow?' 亿':'')+'</b></span>';
 });
 $('trendNote').innerHTML='<span>近 5 分钟</span>'+deltaRows.join('');
}
function values(s){
 const m=lines[s.code];
 if(!m||m.day!==d.day||!(m.prev>0))return [];
 if(!m.pctLine){
  const pts=new Map(m.points);
  m.pctLine=ticks.map(t=>{const p=pts.get(time(t));return num(p)&&(!d.stamp||t<=d.stamp)?(p/m.prev-1)*100:null});
 }
 return m.pctLine;
}
function themeMembers(){
 const group=groups.get(chosen)?.list||[];
 return [...group].sort((a,b)=>{
   const k=s=>({up:0,broken:1,down:2})[s.kind];
   return k(a)-k(b)||(a.kind==='up'?b.boards-a.boards:0)||(a.first||a.last||'99').localeCompare(b.first||b.last||'99')||b.fund-a.fund;
 });
}
function representatives(members){
 // Show the front-runner, a recent reseal and an open board where possible.
 const recent=members.filter(s=>s.kind==='up'&&s.count).sort((a,b)=>b.last.localeCompare(a.last))[0];
 const broken=members.find(s=>s.kind==='broken');
 return [...new Set([members[0],recent,broken,...members].filter(Boolean))].slice(0,3);
}
function themeChart(){
 const members=themeMembers(),top=representatives(members);
 const sector=sectors.find(s=>key(s.name)===chosen);
 const tot=k=>members.filter(s=>s.kind===k).length;
 const firm=members.filter(s=>s.kind!=='down');
 const i=ticks.indexOf(d.stamp),j=ticks.indexOf(before(d.stamp,5));
 const change=firm.filter(s=>s.first&&s.first.slice(0,5)<=time(ticks[j])).map(s=>{const v=values(s);return delta(v[i],v[j])}).filter(num);
 const avg=change.reduce((a,b)=>a+b,0)/change.length;
 const sync=change.length===firm.filter(s=>s.first&&s.first.slice(0,5)<=time(ticks[j])).length&&change.length>=3&&(Math.abs(avg)>=.5)&&change.filter(n=>n*Math.sign(avg)>0).length*3>=change.length*2;
 const label=sync?(avg>0?'5 分同步走强':'5 分同步回落'):num(sector?.net)?'净额 '+net(sector.net)+' 亿':'';
 $('themeInfo').innerHTML='<span class="up">涨停 '+tot('up')+'</span><span class="gold">未封 '+tot('broken')+'</span><span class="down">跌停 '+(d.downMissing?'—':tot('down'))+'</span><strong class="'+color(sync?avg:sector?.net)+'">'+label+'</strong>';
 if(!members.length){
   $('themeLegend').innerHTML='<span class="dim">主概念下暂无触板股</span>';
   if(sector&&Object.keys(sector.line).length>1){
     $('themeLegend').innerHTML+=tag('板块强度','blue');
     plot('themeChart',[{name:sector.name,c:'blue',v:ticks.map(t=>sector.line[t])}]);return;
   }
   $('themeChart').innerHTML=empty('该板块没有可用的同日分时');return;
 }
 const rows=top.map((s,n)=>({name:s.name,c:palette[n],v:values(s)}));
 $('themeLegend').innerHTML=top.map((s,n)=>'<button data-stock="'+s.code+'" title="'+esc(s.name)+' '+pct(s.pct)+'">'+tag('',palette[n])+'<span>'+esc(s.name)+'</span><b class="'+color(s.pct)+'">'+pct(s.pct)+'</b></button>').join('');
 plot('themeChart',rows,'%',1,true);
}
function switchTheme(k){
 pinnedTheme=!!k;
 selectedStock=selectedFund='';
 chosen=k;buildLists();drawStrength();themeChart();wantLines();links(true);notifyDesk();
 if(!MonitorDesk.panel()&&innerWidth<=710)document.querySelector('.themes').scrollIntoView({block:'center',behavior:'smooth'});
}
function poolRows(){
 const rows=stocks.filter(s=>pool==='back'?s.kind==='up'&&s.count:s.kind===pool);
 const gap=s=>s.price&&s.limit?Math.max(0,(s.limit/s.price-1)*100):Infinity;
 return rows.sort((a,b)=>pool==='broken'?gap(a)-gap(b):b.last.localeCompare(a.last));
}
function drawStocks(){
 const filters=[['back','已回封'],['broken','未回封'],['up','涨停'],['down','跌停']];
 $('pool').innerHTML=filters.map(([k,n])=>'<button data-pool="'+k+'">'+n+'</button>').join('');
 selectTabs('pool',pool);
 const open=pool==='broken',list=poolRows();
 $('poolHead').innerHTML='<span>'+(d.replay&&d.stamp!=='1500'?'可见':'个股')+' · '+(pool==='down'&&d.downMissing?'—':list.length)+'</span><span>主概念</span><span class="middle">分时</span><span>涨幅</span><span>'+(open?'距板':pool==='back'?'回封':'末封')+'</span>';
 $('stocks').innerHTML=list.map(s=>{
   const gap=s.price&&s.limit?Math.max(0,(s.limit/s.price-1)*100):null;
   const at=open?(num(gap)?fmt(gap,2)+'%':'—'):s.last?.slice(0,5)||'—';
   return '<button class="line names" data-kind="'+s.kind+'" data-stock="'+s.code+'" title="'+esc(s.name+' · '+s.group)+'"><b>'+esc(s.name)+'</b><span class="dim">'+esc(s.group)+'</span><span data-mini="'+s.code+'"></span><span class="'+color(s.pct)+'">'+pct(s.pct)+'</span><span class="'+(open&&num(gap)&&gap<1?'gold':'')+'">'+esc(at)+'</span></button>';
 }).join('')||empty(pool==='down'&&d.downMissing?'跌停池暂不可用':'当前分类暂无个股');
 drawMinis();
}
function drawMinis(){
 document.querySelectorAll('[data-mini]').forEach(el=>{
   const s=stocks.find(x=>x.code===el.dataset.mini);
   el.innerHTML=s?spark(values(s),s.kind==='broken'?'gold':s.kind==='down'?'green':'red')||'—':'—';
 });
}
function drawEtfs(){
 activeSort('etf',etfSort,etfDir);
 if(!etf||!etf.rows.length){
   $('etfTime').textContent='';
   $('etfs').innerHTML=empty(etf?.reason||'正在核对宽基分时…');return;
 }
 $('etfTime').textContent=etf.stamp+' · '+etf.rows.length+' 只样本';
 $('etfs').innerHTML=sorted(etf.rows,etfSort,etfDir).map(r=>
  '<button class="line etfs" data-fund="'+r.code+'" title="'+esc(r.fullName)+' · 查看明细"><b>'+esc(r.name)+'</b><span class="'+color(r.pct)+'">'+pct(r.pct)+'</span><span>'+amount(r.amount5)+'</span><span class="track '+(r.ratio5>=1.5?'gold':'')+'" style="--w:'+Math.min(100,(r.ratio5||0)*38)+'%"><em>'+(num(r.ratio5)?fmt(r.ratio5,2)+'×':'—')+'</em></span><span>'+fmt(r.events)+'</span></button>').join('');
}
function signals(){
 const snippets=[];
 const move=minuteDiff(Object.fromEntries(tickNames.map((t,i)=>[t,d.trend.ZHULI?.[i]])),d.stamp,5);
 if(num(move))snippets.push('<span>5 分主力 <b class="'+color(move)+'">'+signed(move/1e4,2)+' 亿</b></span>');
 const rising=sorted(sectors,'move',-1).find(s=>s.move>0);
 if(rising)snippets.push('<button data-sector="'+rising.index+'">'+esc(rising.name)+' 5 分强度 <b class="up">'+signed(rising.move)+'</b></button>');
 const near=stocks.filter(s=>s.kind==='broken'&&s.limit>0&&s.price>0&&s.limit>=s.price&&s.limit/s.price<1.01);
 if(near.length)snippets.push('<button data-pick="broken">距涨停不足 1% <b class="gold">'+near.length+' 只</b></button>');
 const hot=etf?.rows?.filter(r=>r.ratio5>=1.5).sort((a,b)=>b.ratio5-a.ratio5)[0];
 if(hot)snippets.push('<button data-fund="'+hot.code+'">'+esc(hot.name)+' ETF 5 分放量 <b class="gold">'+fmt(hot.ratio5,2)+'×</b></button>');
 const fresh=stocks.filter(s=>s.kind==='up'&&s.count&&before(d.stamp,5)&&s.last?.slice(0,5)>time(before(d.stamp,5))).length;
 if(fresh)snippets.push('<button data-pick="back">近 5 分回封 <b class="up">'+fresh+' 只</b></button>');
 $('signals').innerHTML=snippets.join('')||'等待同日可比样本';
}

function popup(title,html){
 $('detailTitle').textContent=title;$('detailBody').innerHTML=html;
 if(!$('detail').open)$('detail').showModal();
}
function facts(list){return '<div class="facts">'+list.map(([k,v])=>'<div><small>'+esc(k)+'</small><b>'+esc(v)+'</b></div>').join('')+'</div>'}
function stockDetail(code,kind){
 const s=stocks.find(x=>x.code===code&&(!kind||kind===x.kind));if(!s)return;
 selectedFund='';selectedStock=code;links(true);
 activeModal=code;
 const what=s.kind==='down'?'跌停':s.kind==='broken'?'未回封':s.count?'已回封':'涨停';
 popup(s.name+'  '+code+' · '+what,
 '<p>'+esc(d.day)+'　最新价 <strong>'+fmt(s.price,2)+'</strong>　<span class="'+color(s.pct)+'">'+pct(s.pct)+'</span></p><div id="single" class="chart"></div>'+
 facts([['首封',s.first||'—'],['末封',s.last||'—'],[d.replay&&d.stamp!=='1500'?'可见开板次数':'开板次数',fmt(s.count)],['总市值',amount(s.cap)],['封单额',amount(s.fund)],['成交额',amount(s.amount)]])+
 '<p style="margin-top:15px">'+esc(s.tags?.join(' · ')||s.group)+'</p>'+DeskWatch.star(s.code)+(s.kind!=='down'?'<button class="pick" data-queues="'+s.code+'">封单追踪</button> ':'')+'<button class="pick" data-group="'+esc(key(s.group))+'">查看'+esc(s.group)+'联动 →</button> <a class="pick" href="'+esc(route('radar',{stock:code,theme:s.group,pool:s.kind}))+'" target="_top">盘面雷达 ↗</a> <a class="pick" href="'+esc(route('resonance',{stock:code,theme:s.group}))+'" target="_top">题材共振 ↗</a>');
 drawSingle();wantLines();
}
function drawSingle(){
 const s=stocks.find(a=>a.code===activeModal);
 if(!s||!$('single'))return;
 plot('single',[{name:s.name,c:s.kind==='down'?'green':'red',v:values(s)}],'%',1,true);
}
function fundDetail(code){
 const r=etf?.rows.find(x=>x.code===code);if(!r)return;
 selectedStock='';selectedFund=code;links(true);
 popup(r.fullName+' · '+code,'<p>'+esc(d.day)+'　截至 '+esc(etf.stamp)+'　'+esc(etf.source)+'</p>'+
 facts([['日涨幅',pct(r.pct)],['累计成交额',amount(r.amount)],['近 5 分涨幅',pct(r.change5)],['近 5 分成交额',amount(r.amount5)],['前四日同期中位数',amount(r.base5)],['同期倍数',num(r.ratio5)?fmt(r.ratio5,2)+'×':'—'],['日内异动次数',fmt(r.events)],['最近异动',r.lastEvent||'—'],['异动分钟成交',amount(r.eventAmount)]])+
 '<p style="margin-top:15px">异动按单分钟成交量达到前四个交易日同一分钟中位数的 5 倍、且该分钟成交额至少 3000 万元统计。放量无法单独确认资金的买卖方向。</p><a class="pick" target="_top" href="'+esc(route('etf',{fund:code}))+'">查看 ETF 异动详情 ↗</a>');
}
function help(){
 popup('数据来源与口径','<p><strong>同步和回看</strong>　北京时间，交易时段约每 10 秒请求行情，个股分时约 30 秒，ETF 约 1 分钟。受网络及上游时标影响可能延迟。回看读取指定日期的收盘档案，缺失数据用 — 标明。</p>'+
 '<p><strong>情绪周期和回放</strong>　点顶部周期查看历史同分钟分位。回放可逐分钟查看历史盘面，右侧数据说明列出当时的可用样本。早盘个股状态由分时与实测快照还原，市场汇总取原始分钟数据。</p>'+
 '<p><strong>全市场</strong>　涨跌停、开板来自短线侠与东方财富明细，不含 ST。封板率为涨停占全部触及涨停股的比例，回封股计入涨停。昨比取上一交易日同期，封板率差值按百分点。涨跌家数、成交额、主力净额采用短线侠市场汇总。</p>'+
 '<p><strong>赚钱与亏钱效应</strong>　用上一交易日的涨停、炸板未回封名单对照今日表现。涨跌幅按有效样本等权计算，连板和跌停按当日板池核对。盘中峰值取腾讯行情当日最高价，收盘档案取分钟最高价，回落统计可能略有差异。</p>'+
 '<p><strong>盘中监测明细</strong>　点上方七个指标可展开。连板梯队按昨日收盘板数分组。资金持续性看连续三段，每段 5 分钟。回封质量按分钟可见开板计时。时间轴由板池、分时和采集快照整理，可能缺少分钟内异动。</p>'+
 '<p><strong>资金切换</strong>　相邻两段主力净额方向相反才算切换。默认每段 15 分钟，两段绝对值均不少于 500 万元。点板块可看题材联动。</p>'+
 '<p><strong>资金对流</strong>　左右为独立的净流入和净流出排名，条长按同一尺度绘制。概念成分有重叠，不能相加或据此推断同一笔资金从哪个板块流向哪里。区间值取累计主力净额之差，跳过午休。板块强度沿用短线侠原值。“涨 / 炸”按涨停股、未回封股的主概念计数。</p>'+
 '<p><strong>题材共振</strong>　点榜单切换板块。按主概念聚合触板股，优先对比高连板或早封股、最近回封股和未封股，最多 3 只，以昨收为基准。板块无触板样本时显示可用的板块强度曲线。5 分钟前已触及涨停且两端价格可比的样本至少 3 只，其中至少三分之二同向，平均涨幅变化达到 0.5 个百分点时标记同步走强或回落。</p>'+
 '<p><strong>国家队异动</strong>　监测 8 只宽基 ETF 的放量线索，无法确认交易方身份。同期倍数为近 5 分钟成交额除以前四个交易日同期中位数，盘面变化提示阈值为 1.5 倍。异动次数按单分钟量达同期 5 倍且成交额至少 3000 万元统计。腾讯财经只提供近期分时，历史基准不足时留空。点击每行可查看详情。</p>'+
 '<p><a href="'+radar+'" target="_blank" rel="noopener">盘面雷达 ↗</a>　<a href="'+radar+'resonance/?view=market" target="_blank" rel="noopener">题材共振雷达 ↗</a>　<a href="https://travelstocks.github.io/ETF-Flow-Monitor/" target="_blank" rel="noopener">国家队异动 ↗</a></p>');
}
function wantLines(){
 if(!d||session||!window.RadarTencent)return;
 const list=$('stocks'),offset=Math.max(0,Math.floor(list.scrollTop/(list.firstElementChild?.offsetHeight||32))-1);
 const shown=poolRows().slice(offset,offset+Math.ceil(list.clientHeight/30)+3);
 const desired=[activeModal,...stocks.filter(s=>s.first?.startsWith('09:25')).map(s=>s.code),...representatives(themeMembers()).map(s=>s.code),...themeMembers().filter(s=>s.kind!=='down').slice(0,15).map(s=>s.code),...shown.map(s=>s.code),...stocks.filter(s=>s.kind==='broken'||s.kind==='up'&&s.count).map(s=>s.code)];
 queue=[...new Set(desired.filter(Boolean))].filter(c=>!pending.has(c)&&(!lines[c]||
     (lines[c].points.at(-1)?.[0]!=='15:00'&&Date.now()-lines[c].at>27000)));
 pump();
}
function pump(){
 while(busy<4&&queue.length){
   const code=queue.shift(),currentDay=d.day,gen=epoch;
   busy++;pending.add(code);
   RadarTencent.minutes(code,currentDay).then(m=>{
    if(gen!==epoch||currentDay!==d?.day||m.day!==d.day||m.code!==code)return;
    lines[code]={...m,at:Date.now()};themeChart();drawMinis();drawSingle();PulseUI.refreshLines(d);
   }).catch(()=>{}).finally(()=>{pending.delete(code);busy--;pump()});
 }
}
function warning(message=''){
 const list=[message,d?.stale,...(d?.warnings||[]).filter(s=>!s.includes('个板块的分时记录不完整'))].filter(Boolean);
 $('notice').hidden=!list.length;$('notice').textContent=list.join(' · ');
}
const params=new URLSearchParams(location.search);
const symbol=q=>/^\d{6}$/.test(q)?q:'';
let selectedStock=symbol(params.get('stock')),selectedFund=symbol(params.get('fund'));
let pinnedTheme=false;
let incomingTheme=key(params.get('theme')).slice(0,48),incomingPool=params.get('pool');
let openStock=selectedStock,openFund=selectedFund;
function context(){
 const item=stocks.find(s=>s.code===selectedStock);
 const theme=item?.group||groups?.get(chosen)?.name||sectors.find(s=>key(s.name)===chosen)?.name||'';
 return {day,at:cursor,panel:MonitorDesk.panel(),theme,stock:selectedStock,fund:selectedFund,pool:item?.kind||pool};
}
function args(c){
 const q=new URLSearchParams();
 for(const k of ['at','panel','theme','stock','fund','pool'])if(c[k])q.set(k,c[k]);
 return q;
}
function route(app,extra={}){
 const c={...context(),...extra};
 return '../#'+app+(day?'/'+day:'')+'?'+args(c);
}
function links(save=false){
 for(const [app,nav,side] of [['radar','toRadar','radarLink'],['resonance','toThemes','resLink'],['etf','toETF','etfLink']]){
   const url=route(app);
   $(nav).href=$(side).href=url;
   $(side).title='在新标签页打开'+$(nav).textContent.trim()+' · '+(day||'最新行情');
 }
 if(!save&&parent!==window)parent.postMessage({type:'monitor:visible',...context()},location.origin);
 if(save){
   const c=context(),q=args(c);
   if(day)q.set('date',day);
   history.replaceState(null,'',location.pathname+'?'+q);
   if(parent!==window)parent.postMessage({type:'monitor:context',...c},location.origin);
 }
}
function openName(code,kind){
 const s=stocks.find(x=>x.code===code&&(!kind||x.kind===kind));
 if(s)return stockDetail(code,s.kind);
 const old=previousRows?.find(a=>a.code===code);
 if(!old)return;
 popup(old.name+' · '+code,'<p>'+d.day+'　昨日 '+old.boards+' 板</p>'+facts([['涨跌幅',pct(old.pct)],['峰值涨幅',pct(old.peak)],['回撤',num(old.retreat)?fmt(old.retreat,2)+'%':'—']])+
   '<p>今日未进入看板的涨跌停及炸板池。</p><button class="pick" data-group="'+esc(key(old.group))+'">查看'+esc(old.group)+'联动 →</button>');
}
let previousRows=[];
let deskPending=false;
function notifyDesk(){
 if(deskPending)return;
 deskPending=true;
 queueMicrotask(()=>{
   deskPending=false;if(!d)return;
   MonitorDesk.update({d,stocks,sectors,lines,esc,plot,previousRows,etf,archived:!!session,theme:groups?.get(chosen)?.name||sectors.find(s=>key(s.name)===chosen)?.name||'',
      isHistory:!!day,latestDay:allDays[0]?.day,nextDay:allDays.filter(item=>item.day>d.day).at(-1)?.day,
      chooseWatchDay:date=>chooseDay(date,true,''),prevDay:allDays.find(item=>item.day<d.day)?.day,hasQuotes:Object.keys(lines).length>0,
      ...PulseUI.state(d),openStock:openName,pickTheme:name=>switchTheme(key(name)),
      jump:SessionDesk.canJump()?SessionDesk.jump:null,save:()=>links(true)});
 });
}
const pulseActions={notify:notifyDesk,canJump:SessionDesk.canJump,seek:SessionDesk.jump,theme:name=>switchTheme(key(name)),stock:openName,fund:fundDetail,plot,date:date=>chooseDay(date),sample:(rows,g,l)=>{previousRows=rows;SessionDesk.observe(d,g,l)}};
function pickSector(id){
 const item=sectors.find(x=>String(x.id)===id);
 if(item){$('search').value='';switchTheme(key(item.name))}
}
let lastContext=0;
function savePosition(){
 if(!cursor||!d?.replay)return;
 lastContext=performance.now();
 const dest=new URL(location.href);
 dest.searchParams.set('date',d.day);dest.searchParams.set('at',cursor);
 history.replaceState(null,'',dest);
 if(parent!==window)parent.postMessage({type:'monitor:context',...context()},location.origin);
}
function showFrame(frame){
 const fresh=!d?.replay;
 d=frame.snap;cursor=d.stamp;lines=frame.lines;etf=frame.etf;
 if(!fresh){
   if(!stocks.some(x=>x.code===selectedStock)||!d.stocks.some(x=>x.code===selectedStock))selectedStock='';
 }
 if(fresh&&!incomingPool)pool='up';
 const group=frame.bundle?ImpactModel.sample(frame.bundle,d):null;
 previousRows=group?.up.rows||[];
 render();
 SessionDesk.attach(d,d.day);
 const ladder=PulseUI.at(frame,group,pulseActions);
 HubEffects.at(d,frame.bundle,group,pickSector);
 SessionDesk.observe(d,group,ladder);
 if(openFund){
   if(etf?.rows.some(r=>r.code===openFund))fundDetail(openFund);
   else warning('所选基金在本时刻没有存档分时');
   openFund='';
 }
}
SessionDesk.init({save:savePosition,show:showFrame,choose:(date,at)=>chooseDay(date,true,at),funds:()=>etf});
function render(){
 $('waiting').hidden=true;
 $('stats').hidden=$('panels').hidden=$('foot').hidden=false;
 $('stamp').textContent=d.day+'  '+time(d.stamp);
 $('state').textContent=d.replay?'分钟回放':day?'历史回看':d.stale?'快照':d.status;
 $('state').className='state'+(day||d.stale?' warn':d.active?' open':'');
 $('updated').textContent=d.replay?'回放 '+time(d.stamp):day?'收盘档案':session?'收盘快照':'采集 '+d.updated?.slice(11,19);
 if(incomingTheme){chosen=incomingTheme;pinnedTheme=true;incomingTheme=''}
 if(['up','down','broken','back'].includes(incomingPool)){pool=incomingPool;incomingPool=''}
 warning();buildLists();stats();drawFlow();drawStrength();trendPlot();themeChart();drawStocks();drawEtfs();signals();wantLines();
 if(d.replay&&performance.now()-lastContext>350)savePosition();
 links();
 if(openStock&&!openFund){
   if(stocks.some(s=>s.code===openStock))openName(openStock);
   else{warning('所选 '+openStock+(d.replay?' 暂无该分钟的触板或跌停记录。':' 不在当日触板或跌停名单中，已保留题材。'));selectedStock='';}
   openStock='';
 }
}
const archiveCache=new Map();
async function get(path){
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),12000);
 try{
  const res=await fetch(radar+'history/'+path,{cache:'no-cache',credentials:'omit',signal:ctl.signal});
  if(!res.ok)throw Error('档案不可用');
  return new Uint8Array(await res.arrayBuffer());
 }finally{clearTimeout(timer)}
}
async function read(date){
 if(!dateOK(date))throw Error('日期错误');
 if(archiveCache.has(date))return archiveCache.get(date);
 const buf=await get(date+'.json.gz');
 const raw=buf[0]===31&&buf[1]===139?await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).text():new TextDecoder().decode(buf);
 const a=JSON.parse(raw);
 if(a?.data?.day!==date||!a.data.stocks?.length||!a.data.sectors?.length||!a.minutes||
 Object.entries(a.minutes).some(([c,m])=>m.day!==date||m.code!==c))throw Error('日期不匹配');
 if(archiveCache.size>=3)archiveCache.delete(archiveCache.keys().next().value);
 archiveCache.set(date,a);return a;
}
window.RadarHistory={read};
async function index(){
 try{
  const list=JSON.parse(new TextDecoder().decode(await get('index.json')));
  allDays=list.filter(e=>dateOK(e.day)&&e.day<=cn().slice(0,10)).sort((a,b)=>b.day.localeCompare(a.day));
 }catch{}
 const entries=allDays.map(e=>e.day);
 if(day&&!entries.includes(day))entries.unshift(day);
 $('dates').innerHTML='<option value="">最新行情</option>'+entries.map(v=>'<option value="'+v+'">'+v+'</option>').join('');
 $('dates').value=day;
}
function clear(){
 window.HubEffects?.reset();PulseUI.clear();SessionDesk.reset();MonitorDesk.clear();previousRows=[];
 clearTimeout(timer);ctrl?.abort();ctrl=new AbortController();
 epoch++;session=null;d=null;etf=null;lines={};queue=[];chosen='';pinnedTheme=false;activeModal=null;
 $('search').value='';$('notice').hidden=true;$('stats').hidden=$('panels').hidden=$('foot').hidden=true;
 $('waiting').hidden=false;$('waiting').innerHTML='<span></span>正在读取盘面…';
 $('stamp').textContent=day;$('state').textContent='同步中';$('state').className='state';
 $('refresh').disabled=false;
 for(const id of ['stocks','sectors','money','etfs'])$(id).scrollTop=0;
 if($('detail').open)$('detail').close();
}
function chooseDay(date,notify=true,at=cursor){
 day=dateOK(date)?date:'';cursor=day&&ticks.includes(at)?at:'';selectedStock=selectedFund=openStock=openFund='';
 clear();
 $('dates').value=day;
 const url=new URL(location.pathname,location.origin);if(day)url.searchParams.set('date',day);if(cursor)url.searchParams.set('at',cursor);
 history.replaceState(null,'',url.href);
 if(parent!==window&&notify)parent.postMessage({type:'monitor:date',day,at:cursor},location.origin);
 sync(!day);
}
function afterHours(){
 const china=cn(),hm=china.slice(11,16),wk=new Date(china).getUTCDay();
 return !wk||wk===6||hm<'09:12'||hm>='15:08';
}
function setPool(p){
 pool=p;selectedStock='';$('stocks').scrollTop=0;drawStocks();wantLines();links(true);
}
async function sync(force=false){
 if(fetching())return;
 const gen=epoch,started=Date.now();
 clearTimeout(timer);$('refresh').disabled=true;
 try{
   if(force||!allDays.length||(!day&&afterHours()&&allDays[0]?.day!==cn().slice(0,10)))await index();
   if(epoch!==gen)return;
   const latest=allDays[0]?.day, today=cn().slice(0,10);
   const useClose=afterHours()&&latest&&(latest===today||((cn().slice(11,16)<'09:12'||new Date(cn()).getUTCDay()%6===0)&&Date.parse(today)-Date.parse(latest)<=3*86400000));
   let archived=null,snap;
   if(day){
     if(force)archiveCache.delete(day);
     archived=await read(day);
   }else{
     if(useClose&&!force)archived=await read(latest).catch(()=>null);
     if(!archived){
       try{
         snap=await window.HubLive.refresh(lastLive);
         if(gen!==epoch)return;
         lastLive=snap;
         if(snap.stamp==='1500'&&snap.day===latest&&!snap.active){
           archived=await read(latest).catch(()=>null);
         }
       }catch(e){
         if(!latest||d?.day>latest||d?.active)throw e;
         archived=await read(latest);snap={...archived.data,stale:'行情源暂不可用，显示最近收盘档案'};
       }
     }
   }
   if(epoch!==gen)return;
   const incoming=archived?.data||snap;
   if(d&&d.day!==incoming.day){selectedStock=selectedFund='';previousRows=[];chosen='';lines={};etf=null;queue=[];$('search').value='';if($('detail').open)$('detail').close()}
   session=archived;
   if(archived&&cursor){
     $('waiting').innerHTML='<span></span>正在读取 '+day+' 的分钟档案…';
     const prevDay=allDays.find(e=>e.day<day)?.day;
     await SessionDesk.start(archived,cursor,prevDay);
     return;
   }
   if(archived)lines=archived.minutes;
   d=archived?{...incoming,active:false,status:'已收盘',stale:snap?.stale||''}:snap;
   if($('panels').hidden)pool=d.stocks.some(s=>!s.st&&s.kind==='up'&&s.count)?'back':'up';
   render();
   const current=d;
   SessionDesk.attach(d,day||latest);
   PulseUI.refresh(current,lines,pulseActions);
   function redrawCurves(){
     if(d!==current||epoch!==gen)return;
     buildLists();drawFlow();drawStrength();themeChart();signals();window.HubEffects?.flows(current);PulseUI.calcFlows(current);notifyDesk();
   }
   function setEtf(data){
     if(!data||data.day!==current.day||d!==current||epoch!==gen)return;
     etf=data;drawEtfs();signals();PulseUI.etf(current,data);
     if(openFund){
       if(etf.rows.some(r=>r.code===openFund))fundDetail(openFund);
       else warning('当前宽基 ETF 列表未覆盖 '+openFund+' 的当日行情，可点顶部国家队异动查看原站。');
       openFund='';
     }
   }
   if(archived)Replay.completeClose(current).then(changed=>{if(changed)redrawCurves()}).catch(()=>{});
   const restored=PulseFeed.curves(current).then(saved=>{if(saved!==undefined)redrawCurves();if(saved)setEtf(saved);return saved}).catch(()=>null);
   window.HubEffects?.update(current,read,pickSector,redrawCurves);
   if(window.HubCurves&&(!day||day===latest)){
     HubCurves.fill(current,ctrl.signal).then(redrawCurves).catch(()=>{});
   }
   restored.then(saved=>{
     if(d!==current||saved?.rows?.length===8&&saved.rows.every(x=>num(x.events)))return;
     return HubETF.load(current.day,current.active).then(result=>{
       if(!saved||result.rows.length>saved.rows.length||result.rows.filter(x=>num(x.events)).length>saved.rows.filter(x=>num(x.events)).length)setEtf(result);
     });
   }).catch(()=>{if(d===current&&!etf)$('etfs').innerHTML=empty('ETF 分时暂不可用')});
 }catch(err){
   if(gen!==epoch)return;
   if(d){warning('更新失败，保留上次数据，稍后重试');$('state').textContent='更新暂停';$('state').className='state warn'}
   else{
    $('state').textContent='未连接';
    $('waiting').innerHTML=(day?'该日收盘档案暂不可用':'暂未取得行情')+'　<button id="retry">重新加载</button>';
    $('retry').onclick=()=>sync(true);
   }
 }finally{
   if(gen===epoch){
    $('refresh').disabled=false;
    if(!day){
      const delay=Math.max(3000,1000*(session?(afterHours()?90:12):(d?.next||15))-(Date.now()-started));
      planned=Date.now()+delay;timer=setTimeout(()=>{if(!document.hidden)sync()},delay);
    }
   }
 }
}

function scheme(dark,save=false){
 document.documentElement.dataset.theme=dark?'dark':'light';
 document.querySelector('meta[name=theme-color]').content=dark?'#10171a':'#f5f5f1';
 if(save)try{localStorage.setItem('ashare-hub:theme',dark?'dark':'light')}catch{}
}
document.addEventListener('desk:overview',()=>{if(d){trendPlot();themeChart();drawSingle();wantLines()}});
$('toolLinks').hidden=parent!==window;
if(parent!==window){
  $('hub').hidden=true;
  try{
    const outer=parent.document.documentElement;
    const theme=()=>scheme(outer.dataset.theme==='dark');
    new MutationObserver(theme).observe(outer,{attributes:true,attributeFilter:['data-theme']});theme();
    $('mode').hidden=innerWidth>720;
  }catch{}
}
$('mode').onclick=()=>{
 if(parent!==window)try{const control=parent.document.getElementById('theme');if(control){control.click();return}}catch{}
 scheme(document.documentElement.dataset.theme!=='dark',true);
};
$('dates').onchange=e=>chooseDay(e.target.value);
$('refresh').onclick=()=>{if(day)archiveCache.delete(day);if(cursor)clear();sync(true)};
$('info').onclick=help;$('close').onclick=()=>$('detail').close();
$('detail').onclose=()=>{activeModal=null};
$('detail').onclick=e=>{if(e.target===$('detail'))$('detail').close()};
$('queueDirect').onclick=()=>{if(d)PulseUI.openQueues()};
$('topic').onchange=e=>switchTheme(e.target.value);
$('search').oninput=()=>{if(d){$('sectors').scrollTop=0;drawStrength()}};
$('wide').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{window.open(location.href,'_blank','noopener')}};
let delay;
$('stocks').onscroll=()=>{clearTimeout(delay);delay=setTimeout(wantLines,130)};
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||!d)return;
 const ds=b.dataset;
 if(ds.period){period=+ds.period;$('money').scrollTop=0;drawFlow()}
 if(ds.sector!=null){const s=sectors[+ds.sector];if(s)switchTheme(key(s.name))}
 if(ds.sort){dir=sort===ds.sort?-dir:ds.sort==='name'?1:-1;sort=ds.sort;$('sectors').scrollTop=0;drawStrength()}
 if(ds.trend){trend=ds.trend;trendPlot()}
 if(ds.pool)setPool(ds.pool);
 if(ds.pick){setPool(ds.pick);if(innerWidth<=710)document.querySelector('.limits').scrollIntoView({block:'center'})}
 if(ds.queues){$('detail').close();PulseUI.openQueues(ds.queues)}
 if(ds.stock)stockDetail(ds.stock,ds.kind);
 if(ds.group){$('detail').close();switchTheme(ds.group)}
 if(ds.fund)fundDetail(ds.fund);
 if(ds.etf){etfDir=etfSort===ds.etf?-etfDir:ds.etf==='name'?1:-1;etfSort=ds.etf;$('etfs').scrollTop=0;drawEtfs()}
});
let resizeTimer;
window.addEventListener('resize',()=>{
 clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{if(parent!==window)$('mode').hidden=innerWidth>720;
 if(d){trendPlot();themeChart();drawSingle();wantLines();notifyDesk()}},90);
});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!day&&Date.now()>=planned)sync()});
setInterval(()=>{if(!document.hidden)index()},300000);
day=new URLSearchParams(location.search).get('date')||'';
if(!dateOK(day))day='';
const start=Replay.stampOf(params.get('at'));
if(day&&ticks.includes(start))cursor=start;
clear();sync();
})();
