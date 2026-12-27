'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const q=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const ver={base:'原版',fix:'修正行业',clean:'完整修正'},vs=Object.keys(ver);
 const cases={normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'都晚 5 分钟且滑点翻倍',capacity:'成交容量减半',reserve:'按涨停价预留现金'};
 const filters={buy:'开仓变化日',pick:'候选变化日',units:'成交量修正后候选变化',trade:'实际模拟开仓',sell:'卖出日',skip:'有候选未买入',signal:'选出候选',all:'全部交易日'};
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pct=(v,n=3)=>(v>0?'+':'')+(v*100).toFixed(n)+'%',ratio=(v,n=1)=>(100*v).toFixed(n)+'%';
 const num=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
 const option=(k,n)=>`<option value="${k}">${esc(n)}</option>`;
 const val=(v,n=3)=>`<b class="${v>0?'up':v<0?'down':''}">${pct(v,n)}</b>`;
 const table=(cols,rows,focus=-1)=>`<table><thead><tr>${cols.map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${rows.map((row,i)=>`<tr class="${i===focus?'active':''}">${row.map((v,j)=>j?`<td>${v}</td>`:`<th scope="row">${v}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
 const cache=new Map();
 function load(name){
  if(!cache.has(name))cache.set(name,fetch('./'+name+'.json',{cache:'no-cache',signal:AbortSignal.timeout(40000)}).then(r=>{if(!r.ok)throw Error(String(r.status));return r.json()}).catch(e=>{cache.delete(name);throw e}));
  return cache.get(name);
 }
 function theme(t){document.documentElement.dataset.theme=t==='dark'?'dark':'light';$('meta[name=theme-color]').content=t==='dark'?'#141b1e':'#f8f7f3'}
 try{
  theme(localStorage.getItem('ashare-hub:theme'));
  if(self!==top){document.documentElement.classList.add('embedded');const outer=parent.document.documentElement,mirror=()=>theme(outer.dataset.theme);mirror();new MutationObserver(mirror).observe(outer,{attributes:true,attributeFilter:['data-theme']})}
 }catch{}
 addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue)});
 let data,names,market,book,id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='joint',week=155,axis='nav',day=722,dates=[],events=[],token=0;
 const account=(tag=mode,who=id)=>data.models[who].accounts[tag],key=()=>id+'-'+mode;
 const stock=c=>c?esc(names[c]||'')+' '+esc(c):'无候选';
 const target=z=>z.ret>=.018&&z.dd>=-.03;
 const floor=a=>Math.min(...vs.map(v=>a[v].minimum));
 const family=tag=>Object.keys(data.groups).find(x=>data.groups[x].includes(tag));
 const compact=matchMedia('(max-width:650px)');
 function header(){
  const a=account(),z=a.clean,r=z.stats,kind=family(mode);
  document.documentElement.dataset.who=id;document.title=people[id]+' · 选股稳定性';
  all('.brand,.back').forEach(x=>x.href='../../?who='+id);
  $('#previous').href='../industry/?id='+id;$('#rules').href='../selection/?id='+id;
  $('#session').href='../session/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(i=>{
   const s=account(mode,i).clean.stats;
   return `<button data-id="${i}" aria-pressed="${i===id}"><span class="identity"><b>${people[i]}</b><small>${s.count} 笔清仓 · 周均回撤 ${pct(s.dd,2)}</small></span><span class="preview"><small>周均收益</small>${val(s.ret)}</span></button>`;
  }).join('');
  const after=kind==='事后筛选';
  const hint={joint:'每季开始前，用此前最多 360 个交易日，在三版数据上选出同一组交易规则。',roll:'每个版本只用自己此前最多 360 个交易日独立选参。',vote:'各版每季只比较综合排序方案，使用季前数据。',linear:'各版每季只比较岭回归排序方案，使用季前数据。',cautious:'每季选参时，要求训练期全程回撤不超过 16%，单次预算不超过权益的 40%。'};
  $('#hint').classList.toggle('after',after);
  $('#hint').textContent=kind+' · '+(after?'用整段历史选出的研究样本，存在过拟合风险。三版联合选参的周均收益为 '+pct(account('joint').clean.stats.ret)+'。':hint[mode]||'只换排序方式。固定主形态、择时、买卖点和 45% 单次预算，逐季重训预测模型。');
  $('#title').textContent=people[id]+' · '+data.modes[mode];
  $('#target').textContent='完整修正版'+(target(r)?'达到':'未同时达到')+'两项目标。周均收益目标 ≥ 1.8%，周均回撤目标 ≥ −3%。';
  $('#summary').innerHTML=[['周均净收益',val(r.ret),r.hits+' 周收益达到 1.8%'],['周均回撤',val(r.dd),r.breaches+' 周回撤超过 3%'],['最差周内回撤',val(r.worst,2),'全程最大回撤 '+pct(r.mdd,2)],['候选变化',`<b>${a.both.pick} 天</b>`,'开仓变化 '+a.both.buy+' 天']].map(([label,x,sub])=>`<div><span>${label}</span>${x}<small>${sub}</small></div>`).join('');
  $('#legend').innerHTML=vs.map(v=>`<span>${ver[v]}</span>`).join('');
  $('#changes').innerHTML='<div><span>比较版本</span><span>候选</span><span>开仓</span></div>'+[['industry','仅补行业'],['units','再修正成交量'],['both','原版到终版']].map(([k,t])=>`<div><span>${t}</span><b>${a[k].pick} 天</b><b>${a[k].buy} 天</b></div>`).join('');
  $('#version').innerHTML=table(['版本','周均收益','周均回撤','五种最低周均','2024 周均','2025 周均','2026 周均','平仓笔数'],vs.map(v=>{
   const x=a[v];return [ver[v],val(x.stats.ret),pct(x.stats.dd),pct(x.minimum),...[0,52,104].map(j=>val(x.weekly.slice(j,j+52).reduce((a,b)=>a+b[0],0)/52)),x.stats.count];
  }),2);
 }
 function chart(){
  const nav=axis==='nav',a=account(),small=compact.matches,W=small?440:840,H=small?226:266,L=small?61:68;
  const yy=vs.map(v=>{let n=1;return a[v].weekly.map(w=>nav?n*=1+w[0]:100*w[1])});
  const low=Math.min(...yy.flat(),nav?1:-3),high=Math.max(...yy.flat(),nav?1:0),range=high-low||1;
  const x=j=>L+(W-L-8)*j/155,y=r=>12+(high-r)*(H-28)/range;
  const at=n=>nav?n.toFixed(3):n.toFixed(1)+'%';
  const ticks=Array.from({length:5},(_,j)=>low+j*range/4);
  const paths=yy.map((values,i)=>{
   const color=['var(--minor)','var(--gold)','var(--accent)'][i];
   return `<path stroke="${color}" stroke-dasharray="${['6 4','2 4','none'][i]}" d="${values.map((r,j)=>`${j?'L':'M'}${x(j).toFixed(2)} ${y(r).toFixed(2)}`).join('')}"/><circle cx="${x(week)}" cy="${y(values[week])}" r="4" fill="${color}"/>`;
  }).join('');
  $('#graph').innerHTML=`<svg role="img" aria-label="三个版本的${nav?'周末净值':'周内回撤'}" viewBox="0 0 ${W} ${H}"><rect x="${x(51.5)}" width="${x(103.5)-x(51.5)}" y="12" height="${H-28}" fill="var(--pale)"/>${ticks.map(t=>`<line x1="${L}" x2="${W-8}" y1="${y(t)}" y2="${y(t)}"/><text x="${L-7}" y="${y(t)+5}" text-anchor="end">${at(t)}</text>`).join('')}<line x1="${x(week)}" x2="${x(week)}" y1="10" y2="${H-14}" class="guide"/>${paths}</svg>`;
  const friday=new Date(Date.UTC(2024,0,5+7*week)).toISOString().slice(0,10);
  $('#readout').textContent=friday+' 当周 · '+vs.map((v,i)=>ver[v]+' '+at(yy[i][week])).join(' / ');
 }
 function list(){
  const tags=Object.keys(data.modes).filter(k=>$('#group').value==='all'||$('#group').value===family(k));
  $('#list').innerHTML=table(['方案','类别','周均收益','周均回撤','全程回撤','三版五种最低周均','候选变化','开仓变化'],tags.map(tag=>{
   const a=account(tag),s=a.clean.stats;
   return [`<button data-show="${tag}">${data.modes[tag]} ↗</button>`,family(tag),val(s.ret),pct(s.dd),pct(s.mdd,2),pct(floor(a)),a.both.pick+' 天',a.both.buy+' 天'];
  }),tags.indexOf(mode));
  const p=data.models[id].post;
  $('#search').textContent=`${people[id]}事后筛选 ${num(p.grid+p.extended)} 组参数，基准满足周均回撤和至少 72 笔清仓的有 ${num(p.qualified)} 组，其中 ${p.joint} 组同时达到收益目标。部分参数产生相同交易。`;
 }
 function stress(){
  const a=account(),c=a.clean;
  $('#stressHint').textContent=`完整修正版在五种主要情境中有 ${c.passes} 种达到两项目标。三个版本共 15 种情境的最低周均收益为 ${pct(floor(a))}。`;
  $('#matrix').innerHTML=table(['成交假设','原版周均','修正行业周均','完整修正版周均','修正版周均回撤','全程回撤','平仓','达标'],Object.entries(cases).map(([k,name])=>{
   const [x,y,z]=vs.map(v=>k==='normal'?a[v].stats:a[v].scenario[k]);
   return [name,pct(x.ret),pct(y.ret),val(z.ret),pct(z.dd),pct(z.mdd,2),z.count,target(z)?'是':'否'];
  }));
  $('#files').innerHTML=[[key()+'.json','逐日明细'],['report.json','全部账户'],['units18.json','成交量核查'],['clean.json','候选变化'],['ridge.json','岭回归训练'],['trees-clean.json','浅树训练'],['micro-clean.json','开盘指标']].map(([f,t])=>`<a href="./${f}" download>${t} ↓</a>`).join('')+'<a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/stable/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
 }
const time=k=>{const n=570+5*k+(k>=24?90:0);return String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')};
 const stamp=k=>k<0?'—':k>=48*data.days.length?'样本期后':data.days[Math.floor(k/48)]+' '+time(k%48);
 const quarter=d=>(+data.days[d].slice(0,4)-2024)*4+Math.floor((+data.days[d].slice(5,7)-1)/3);
 const poolName=p=>p===1?'主形态 '+(id==='moon'?'1.2 亿':'3000 万'):data.pools[p];
 const riskName=([,,,,,,s,b,z])=>`单次预算不超过权益的 ${s}%，至多持有 ${z} 只，周内回撤达 ${b/100}% 后暂停新买`;
 function planText(q){
  const [p,r,f,c,t,u]=q.plan;
  const when=q.first?`用 ${q.first} 至 ${q.last} 的数据，${num(q.eligible)} / ${num(q.tested)} 组符合训练限制。${q.fallback?'无合格组合，回退至固定规则。':''}`:family(mode)==='事后筛选'?'使用全段历史事后筛选。':'使用固定方案。';
  return `<p><b>${q.start} 至 ${q.end}</b> · ${when}<br>环境要求为「${data.gates[c]}」，候选池为「${poolName(p)}」，过滤条件为「${data.filters[f]}」，按「${data.methods[r]}」排序。买点规则为「${data.buys[t]}」。${riskName(q.plan)}。卖点为${data.sales[u]}。</p>`;
 }
 function diary(){
  if(!book||!dates.length)return;
  const idx=dates.indexOf(day);
  $('#date').value=day;$('#prev').disabled=idx<1;$('#next').disabled=idx===dates.length-1;
  $('#tickets').innerHTML=vs.map(v=>{
   const d=book[v].daily[day];
   return `<div><small>${ver[v]}</small><strong>${stock(d[6])}</strong><span>${d[7]?d[7]+' · ':''}${data.states[d[5]]}</span></div>`;
  }).join('');
  const q=account().clean.quarters[quarter(day)], [p,r,f,c,t,u]=q.plan;
  const [nav,cash,dd,live,paused,status,pick,at,pre,weight,,positions,free]=book.clean.daily[day];
  const ev=book.clean.evidence[day],env=market[day],good=!!ev;
  const steps=[['09:35 环境',`市场上涨占比 ${ratio(env[0])}，均涨 ${pct(env[1],2)}。要求「${data.gates[c]}」，${good?'通过':'未通过，今日不选股'}。`]];
  let candidates='市场门槛未通过，不进入排序。';
  $('#rankBox').hidden=true;
  if(good){
   const [n,passed,cards,bar,mask]=ev;
   const forms=data.forms.slice(ids.indexOf(id)*4,ids.indexOf(id)*4+4).filter((_,j)=>mask&(1<<j));
   candidates=`${poolName(p)}，共 ${n} 只。过滤条件「${data.filters[f]}」，${passed} 只通过。`+(pick?`按「${data.methods[r]}」排序，首选 ${stock(pick)}，符合${forms.join('、')}。`:'没有合格候选。');
   if(cards.length){
    $('#rankBox').hidden=false;
    $('#ranks').innerHTML=table(['股票','筛选','排序分','岭回归','浅树','近期表现','盈利','低亏损','形态分','同行强度','首根成交额','涨幅','双参照'],cards.map(([code,ok,score,ridge,tree,rec,win,low,form,peer,top,half,money,ret,br,ex,ref])=>[
     stock(code),ok?'通过':'未过',score.toFixed(3),...[ridge,tree,rec,win,low,form,peer].map(z=>z.toFixed(2)),num(money)+' 万',pct(ret,2),ref?'通过':'未过'
    ]),cards.findIndex(row=>row[0]===pick));
    $('#rankInfo').textContent='列出符合筛选的前两名与筛选前靠前的股票，去重后最多三只。分项表示当日候选内的相对强弱，越高越靠前，不能解读成盈利概率。';
   }
  }
  steps.push(['择股',candidates]);
  if(pick){
   let trigger=`「${data.buys[t]}」，收线后在下一时段尝试买入。`;
   if(at){
    const [ref,open,signalVol,barVol]=ev[3];
    trigger+=`${at} 参照价 ${ref.toFixed(2)} 元，开价 ${open>0?open.toFixed(2)+' 元':'缺失'}，允许偏离 1%。可用现金 ${num(free)} 元，预算比例 ${ratio(weight)}。`;
    if(status===6||status===7){
     const lot=pick.startsWith('68')?200:100;
     const need=lot*ref*1.01*1.00131,available=Math.max(0,free-6);
     const cap=Math.min(Math.floor(signalVol*.01/100),Math.floor(barVol/10000))*100;
     trigger+=`按模拟预留价，最低 ${lot} 股约需 ${num(need)} 元。预留 6 元后可用现金 ${num(available)} 元，按信号和成交时段的量事后核算，最多买 ${num(cap)} 股。`;
     if(!pre)trigger+=`本笔预算 ${num(Math.min(available,free*weight))} 元。`;
     if(cap<lot)trigger+='成交量不足。';
     if(available<need)trigger+='现金不足以买入最低股数。';
     else if(status===6&&cap>=lot)trigger+='本笔仓位预算不足。';
     else if(status===7)trigger+='按模拟成交均价计入费用后现金不足。';
    }
   }
   steps.push(['买点',trigger+`模拟结果为「${data.states[status]}」。`]);
  }
  steps.push(['资金管理',riskName(q.plan)+'。'],['若今日开仓',data.sales[u]+'。已有持仓继续按各自开仓日规则退出。']);
  $('#steps').innerHTML=steps.map(([k,x])=>`<div><b>${k}</b><p>${x}</p></div>`).join('');
  $('#fills').innerHTML=events[day].map(([,k,code,side,want,n,price,fee,after,why,owner,z,frac,cause,trigger,deadline,trim])=>{
   const action=['按期退出','亏损退出','达到盈利线','浮盈回落','主动减半','限时未盈利'][cause];
   const more=side?`买入日 ${data.days[owner]} · ${action}${trigger>=0?' · 信号来自 '+stamp(trigger)+' 开始的时段':''} · 原定 ${stamp(deadline)}`:`成交额占买前权益 ${ratio(frac)} · 常规退出 ${stamp(deadline)}`;
   return `<div>${time(k)} <b class="${side?'down':'up'}">${['买入','分批卖出','清仓'][why]}</b> ${stock(code)} · ${num(n)} 股 × ${price.toFixed(3)} 元 · 费用及滑点 ${num(fee)} 元<br><small>${more}</small></div>`;
  }).join('')||'当日无模拟成交。';
  $('#positions').innerHTML=`<b>日末权益 ${num(nav)} 元</b> · 现金 ${num(cash)} 元 · 周内最深回撤 ${pct(dd,2)}${paused?' · 本周已暂停新买':''}<br>${positions.length?positions.map(([,c,n,v])=>stock(c)+' · '+num(n)+' 股 · '+ratio(v/nav)).join('<br>'):'日末空仓'}`;
 }
 function matches(i,k){
  const [b,f,c]=vs.map(v=>book[v].daily[i]),bought=d=>d[5]===1?d[6]:'';
  return k==='all'||k==='trade'&&c[5]===1||k==='signal'&&c[6]||k==='sell'&&events[i].some(x=>x[3]===1)||k==='skip'&&c[6]&&c[5]!==1||k==='buy'&&bought(b)!==bought(c)||k==='pick'&&b[6]!==c[6]||k==='units'&&f[6]!==c[6];
 }
 function prepare(reset){
  if(!book)return;
  const allDays=data.days.map((_,i)=>i);
  if(reset){
   events=allDays.map(()=>[]);
   for(const row of book.clean.orders)events[row[0]].push(row);
   const possible=Object.keys(filters).filter(f=>allDays.some(i=>matches(i,f)));
   $('#filter').innerHTML=possible.map(f=>option(f,filters[f])).join('');
   $('#filter').value=['buy','pick','trade','all'].find(f=>possible.includes(f));
  }
  dates=allDays.filter(i=>matches(i,$('#filter').value));
  day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');
  diary();
 }
 async function show(){
  const turn=++token;book=null;
  const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();chart();list();stress();
  $('#plans').innerHTML=account().clean.quarters.map(planText).join('');
  $('#csv').href='./'+key()+'-fills.csv';
  $('#freq').textContent=`完整修正版有 ${account().clean.signals} 天选出候选，模拟开仓 ${account().clean.entries} 次。`;
  $('#diary').hidden=true;$('#load').textContent='正在读取模拟交割记录…';
  all('.dateNav select,.dateNav button').forEach(b=>b.disabled=true);
  try{
   const b=await load(key());if(turn!==token)return;
   book=b;all('.dateNav select').forEach(b=>b.disabled=false);
   prepare(true);$('#diary').hidden=false;$('#load').textContent='';
  }catch{if(turn===token)$('#load').innerHTML='交割记录加载失败。 <button data-retry>重新读取</button>'}
 }
 function bind(){
  $('#mode').onchange=e=>{mode=e.target.value;show()};
  $('#group').onchange=list;
  $('#date').onchange=e=>{day=Number(e.target.value);diary()};
  $('#prev').onclick=()=>{day=dates[dates.indexOf(day)-1];diary()};
  $('#next').onclick=()=>{day=dates[dates.indexOf(day)+1];diary()};
  $('#filter').onchange=()=>prepare(false);
  $('#week').oninput=e=>{week=Number(e.target.value);chart()};
  $('#graph').onclick=e=>{const box=e.currentTarget.getBoundingClientRect(),w=compact.matches?440:840,l=compact.matches?61:68;week=Math.min(155,Math.max(0,Math.round(((e.clientX-box.left)*w/box.width-l)*155/(w-8-l))));$('#week').value=week;chart()};
  compact.addEventListener('change',chart);
  document.addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;
   const x=b.dataset;
   if(x.id){id=x.id;show();$('#people [data-id="'+id+'"]').focus({preventScroll:true})}
   if(x.mode||x.show){mode=x.mode||x.show;show();if(x.show)$('#controls').scrollIntoView()}
   if(x.axis){axis=x.axis;all('[data-axis]').forEach(o=>o.setAttribute('aria-pressed',o.dataset.axis===axis));chart()}
   if(x.retry!==undefined)show();
  });
 }
 async function start(){
  try{
   [data,names,market]=await Promise.all(['report','names','market'].map(load));
   if(Object.hasOwn(data.modes,q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,t])=>`<optgroup label="${g}">${t.map(k=>option(k,data.modes[k])).join('')}</optgroup>`).join('');
   $('#group').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(g=>option(g,g)).join('');
   bind();await show();$('#notice').hidden=true;$('#body').hidden=false;
   if(['#day','#trend','#stress','#all'].includes(location.hash))$(location.hash).scrollIntoView();
  }catch{$('#notice').innerHTML='页面数据未完整加载。 <button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
