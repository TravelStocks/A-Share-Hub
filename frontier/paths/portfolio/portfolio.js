'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],q=new URL(location.href).searchParams;
 const people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people),cache=new Map();
 const cases={normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'双晚且滑点翻倍',capacity:'单根成交容量减半',reserve:'按涨停价预留现金'};
 const cmp={without:'关闭补选',solo:'最多持一只',size:'原分档单持',prior:'原排序单持',project:'项目预算近似',overlay:'逐季补选'};
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pct=(x,n=3)=>(x>0?'+':'')+(100*x).toFixed(n)+'%',pp=x=>(x>0?'+':'')+(100*x).toFixed(3),wt=x=>(x*100).toFixed(1)+'%';
 const val=(x,n=3)=>`<b class="${x>0?'up':x<0?'down':''}">${pct(x,n)}</b>`;
 const money=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
 const option=(k,x)=>`<option value="${k}">${esc(x)}</option>`;
 const table=(cols,rows,focus=-1)=>`<table><thead><tr>${cols.map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${focus===i?'active14':''}">${r.map((x,j)=>j?`<td>${x}</td>`:`<th scope="row">${x}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
 const load=k=>{
  if(!cache.has(k))cache.set(k,fetch('./'+k+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{if(!r.ok)throw Error(String(r.status));return r.json()}).catch(e=>{cache.delete(k);throw e}));
  return cache.get(k);
 };
 function theme(t){document.documentElement.dataset.theme=t==='dark'?'dark':'light';$('meta[name=theme-color]').content=t==='dark'?'#141b1e':'#f8f7f3'}
 try{
  theme(localStorage.getItem('ashare-hub:theme'));
  if(self!==top){document.documentElement.classList.add('embedded');const outer=parent.document.documentElement,mirror=()=>theme(outer.dataset.theme);mirror();new MutationObserver(mirror).observe(outer,{attributes:true,attributeFilter:['data-theme']})}
 }catch{}
 addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue)});
 let data,checks,paired,stop,book,tags,events=[],id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='overlay',axis='nav',ref='',week=155,day=722,dates=[],counter=0;
 const a=(t=mode,k=id)=>data.models[k].accounts[t],s=()=>a().stats,category=t=>Object.keys(data.groups).find(k=>data.groups[k].includes(t));
 const label=t=>data.modes[t],tagKey=()=>id+'-'+mode,pass=s=>s.ret>=.018&&s.dd>=-.04,scenario=t=>t==='normal'?s():a().scenario[t];
 const filterNames={open:'开仓日',extra:'旧仓未清时新买',supp:'补选成交日',multi:'日末持有多只',skip:'有买点但没成交',sell:'卖出日',all:'全部交易日'};
 const isAfter=()=>category(mode)==='事后筛选';
 const compact=matchMedia('(max-width:690px)');
 function header(){
  const r=s(),study=category(mode);
  document.documentElement.dataset.who=id;document.title=people[id]+' · 持仓与盘中补选';
  all('.brand,.back').forEach(x=>x.href='../../?who='+id);
  $('#rescan').href='../rescan/?id='+id;$('#execution').href='../execution/?id='+id;$('#rules').href='../selection/?id='+id;
  const trim=$('#trim');
  if(trim)trim.href='../trim/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(k=>{
   const t=a(mode,k).stats;return `<button data-id="${k}" aria-pressed="${k===id}"><span class="identity"><b>${people[k]}</b><small>${t.count} 笔清仓 · 周均回撤 ${pct(t.dd,2)}</small></span><span class="preview"><small>周均收益</small>${val(t.ret)}</span></button>`;
  }).join('');
  const hint={
   size:'复现第十二轮逐季分档预算，每次只持一只。',two:'原票、时机、卖点和预算不变，允许旧仓未清时买入另一只。',cross:'允许双持，新股与旧股须属不同行业。',profit:'最多两只，只有旧股价格高于入场均价才允许并持。',three:'最多三只，空仓时用 40% 预算，有持股时新开用 30%。',project:'仅近似项目仓位约束，单股预算分别取 12%、10% 和 20%，其余沿用原排序。',
   prior:'09:35 选定主形态，50% 预算，按模型预测期限退出。',prior2:'沿用原排序和 50% 预算，最多同时持两只。',
   overlay:'仅当 09:35 没有候选时，才按上季末已确定的规则补选。补选股次日开盘起卖出。',selective:'要求训练期五种情境的补选增益都至少为每周 0.1 个百分点，保留不补选选项。',hybrid:'沿用逐季补选的时点与持仓上限，主策略改用第十二轮逐季分档预算。',
   flex:'逐季以此前最多 360 个交易日，选择形态、环境、买卖时机、预算及持仓上限。',single:'在同一批开盘规则内逐季挑选，始终最多一只。',double:'只选允许双持的规则，训练期至少有 4 次旧仓未清时新买。',protect:'训练期五种情境均盈利、全程回撤不超过 20%，首笔预算不超过 70%。',priorFlex:'固定开盘首选和卖点，逐季只调仓位、持仓上限和并持条件。'};
  const warn=isAfter()?'看过全段行情再筛选。结果用于检查规则对成交条件的敏感度，不能视为未来收益。':hint[mode];
  $('#context').textContent=study+' · '+warn;$('#context').classList.toggle('warn',isAfter());
  $('#title').textContent=people[id]+' · '+label(mode);
  $('#note').textContent=`${pass(r)?'基准达到两项数值门槛':'基准未同时达到两项门槛'}。目标为周均收益至少 1.8%，周均回撤不低于 −4%。`;
  const metrics=[['周均收益',val(r.ret),r.hits+' 周收益达到 1.8%'],['周均回撤',val(r.dd),r.breaches+' 周回撤超过 4%'],['全程最大回撤',val(r.mdd,2),'最差周内回撤 '+pct(r.worst,2)],['日末平均仓位','<b>'+wt(r.exposure)+'</b>','日末同时持多只 '+r.overlap+' 天']];
  $('#metrics').innerHTML=metrics.map(([key,x,z])=>`<div><span>${key}</span>${x}<small>${z}</small></div>`).join('');
  const list=Object.keys(cmp).filter(k=>k!==mode&&(k!=='without'||a().without)&&(k!=='solo'||a().quarters.some(q=>q.limit>1)));
  $('#ref').innerHTML=list.map(k=>option(k,cmp[k])).join('');ref=list[0];$('#ref').value=ref;
  const z=checks.accounts[tagKey()];
  $('#years').innerHTML=Object.entries(z.annual).map(([key,r],j)=>{
    const weeks=a().weekly.slice(j*52,(j+1)*52),dd=weeks.reduce((s,e)=>s+e[1],0)/weeks.length;
    return `<div class="flex"><span>${key}</span>${val(r)}<span>${pct(dd,2)}</span></div>`;
  }).join('');
  $('#minus').textContent='剔除收益最高的五周后，周均 '+pct(z.minusFive)+'。周均收益的 95% 区间为 '+z.ci95.map(x=>pct(x,2)).join(' 至 ')+'。';
  const back=paired.models[id][mode].earlier;
  $('#earlier').textContent=back?'回看 2023 年，同一规则的基准周均为 '+pct(back.stats[0].ret)+'。该年也用于训练。':'每年按周五归属，共 52 周，含空仓与休市周。';
 }
 const total=weeklies=>{let n=1;return weeklies.map(w=>axis==='nav'?(n*=1+w[0]):100*w[1])};
 function plot(){
  const b=['solo','without'].includes(ref)?a()[ref]:a(ref),main=total(a().weekly),side=total(b.weekly);
  const diff=paired.models[id][mode][ref],gap=s().ret-b.stats.ret;
  $('#paired').textContent='相对「'+cmp[ref]+'」，周均收益变化 '+pp(gap)+' 个百分点，周均回撤变化 '+pp(s().dd-b.stats.dd)+' 个百分点。'+(diff?'收益变化的配对 95% 区间为 '+diff.ret95.map(pp).join(' 至 ')+' 个百分点。':'')+'回撤变化为正表示收窄。';
  $('#legend14').innerHTML='<span>当前方案</span><span>对照</span>';
  const base=axis==='nav'?1:0,low=Math.min(...main,...side,base),high=Math.max(...main,...side,base);
  const H=compact.matches?420:270,L=compact.matches?156:84,W=980;
  const x=i=>L+i*(W-L-14)/155,y=t=>18+(high-t)/(high-low||1)*(H-44);
  const at=t=>axis==='nav'?t.toFixed(2):t.toFixed(1)+'%';
  const paths=[side,main].map((v,i)=>`<polyline class="line${i}" points="${v.map((t,j)=>x(j)+','+y(t)).join(' ')}"/><circle cx="${x(week)}" cy="${y(v[week])}" r="7" fill="var(--${i?'accent':'minor'})"/>`).join('');
  const ticks=Array.from({length:5},(_,i)=>low+(high-low)*i/4);
  $('#chart14').innerHTML=`<svg viewBox="0 0 980 ${H}" role="img" aria-label="当前与对照账户的${axis==='nav'?'净值':'周内回撤'}"><rect class="year" x="${x(51.5)}" y="9" width="${x(103.5)-x(51.5)}" height="${H-24}"/>${ticks.map(t=>`<line x1="${L}" x2="975" y1="${y(t)}" y2="${y(t)}"/><text text-anchor="end" x="${L-10}" y="${y(t)+7}">${at(t)}</text>`).join('')}<line class="cross" x1="${x(week)}" x2="${x(week)}" y1="8" y2="${H-10}"/>${paths}</svg>`;
  const friday=new Date(Date.UTC(2024,0,5)+week*604800000).toISOString().slice(0,10);
  $('#week').value=week;$('#week').setAttribute('aria-valuetext',friday+' 周');
  $('#read14').textContent=friday+' 当周 · 当前 '+at(main[week])+' / 对照 '+at(side[week])+' · 本周收益 '+pct(a().weekly[week][0],2);
 }
 function results(){
  const rows=Object.entries(cases),ok=rows.slice(0,5).filter(([k])=>pass(scenario(k))).length;
  $('#pass').textContent='五种主要成交条件中，'+ok+' 种同时达到收益和回撤门槛。延迟和成本会影响后续每次下单。';
  $('#matrix').innerHTML=table(['成交条件','周均收益','周均回撤','全程回撤','清仓','回撤超 4% 周数','数值达标'],rows.map(([k,title])=>{
    const z=scenario(k);return [title,val(z.ret),pct(z.dd),pct(z.mdd,2),z.count,z.breaches,pass(z)?'是':'否'];
  }));
  const b=stop.models[id].accounts;
  $('#missed').innerHTML=table(['原单持方案','等到买点','旧仓未清','其中同股','同时暂停','可下单异股','其中不同行业'],Object.keys(b).map(k=>{
   const t=b[k].total;return [({prior:'原排序',size:'逐季分档',high:'事后最高',resilient:'事后兼顾延迟'})[k],t.confirmed,t.blocked,t.sameStock,t.blockedPaused,t.canOpen,t.canOpenOtherIndustry];
  }));
  const data0=data.models[id],g=data0.grid,h=data0.supp;
  $('#sample').textContent=`${people[id]}共 ${tags.length} 个账户。点击方案名称查看对应净值、交易和持仓。`;
  $('#selection').textContent=`事后并持试验 ${money(g.n)} 组，基准达标 ${money(g.joint)} 组，五种主要条件均达标 ${g.allJoint} 组。盘中补选试验 ${money(h.n)} 组，基准达标 ${money(h.joint)} 组，其中五种条件均达标 ${h.allJoint} 组。规则可能给出相同成交路径。`;
  const tab=$('#category').value,v=tab==='all'?tags:data.groups[tab];
  $('#list').innerHTML=table(['切换方案','周均收益','周均回撤','全程回撤','买卖均晚 5 分钟','平仓','已有仓时新买','补选买入'],v.map(t=>{
   const z=a(t),r=z.stats;return [`<button data-show="${t}">${label(t)} ↗</button>`,val(r.ret),pct(r.dd),pct(r.mdd,2),val(z.scenario.both.ret),r.count,r.extra,z.lateBuys];
  }),v.indexOf(mode));
  $('#audit').textContent=`三套系统共 ${tags.length*ids.length} 个账户，均按逐笔成交独立复算。当前方案有 ${a().imputed} 笔成交使用估算金额。`;
  $('#links').innerHTML=[[tagKey()+'.json','持仓回放'],['report.json','全部账户'],[id+'-search.json','参数筛选'],['paired.json','配对检验'],['blocked.json','受阻明细'],['ledger.json','独立账本'],['stability.json','分年与区间']].map(([file,title])=>`<a class="link" href="./${file}" download>${title} ↓</a>`).join('')+'<a class="link" href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/portfolio/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
 }
 const name=c=>c?esc(book.names[c])+' '+c:'无候选';
 function diary(){
  if(!book)return;
  const at=dates.indexOf(day),day0=data.days[day],quarter=a().quarters.find(e=>day0>=e.start&&day0<=e.end);
  $('#date').value=day;$('#prev').disabled=at<1;$('#next').disabled=at>=dates.length-1;
  const [nav,cash,dd,live,locked,state,pick,when,pre,budget,late,positions,available,fields]=book.daily[day];
  const branch=late?'盘中补选':'开盘选股';
  const total=positions.reduce((n,p)=>n+p[3],0);
  let signal='本日没有符合条件的首选。';
  if(pick){
   const [time,labels,width,avg,price,open]=fields;
   signal=`${time} 选入「${esc(labels.join('、'))}」，市场上涨占比 ${wt(width)}，均涨 ${pct(avg,2)}。`;
   if(when)signal+=`${when} 前持有 ${pre} 只，现金 ${money(available)} 元，预算 ${wt(budget)}。参照价 ${price.toFixed(2)} 元，本根开价 ${open>0?open.toFixed(2)+' 元':'缺失'}。`;
  }
  const blocks=positions.map(([slot,c,n,value])=>`<div><span>${slot+1} · ${name(c)}</span><strong>${wt(value/nav)}</strong><small>${money(n)} 股 · ${money(value)} 元</small></div>`);
  blocks.push(`<div><span>现金</span><strong>${wt(cash/nav)}</strong><small>${money(cash)} 元</small></div>`);
  const strip=[...positions.map(row=>row[3]),cash];let x=0;
  const bar=strip.map((v,i)=>{const left=x;x+=v/nav*1000;return `<rect class="fill${i===positions.length?3:i}" x="${left}" y="0" width="${v/nav*1000}" height="10"/>`}).join('');
  $('#daily').innerHTML=`<div class="split"><strong>${branch} · ${name(pick)}</strong><span>${data.states[state]}</span></div><p>${signal}</p>
  <div class="events">${events[day].length?events[day].join(''):'当日无模拟成交。'}</div>
  <div class="split"><h3>日末持仓 · ${live} 只</h3><span>权益 ${money(nav)} 元</span></div>
  <svg class="strip" preserveAspectRatio="none" viewBox="0 0 1000 10" role="img" aria-label="总持仓比例 ${wt(total/nav)}">${bar}</svg>
  <div class="positions">${blocks.join('')}</div>
  <p class="muted">截至当日，周内最大回撤 ${pct(dd,2)}。${locked?'本周已停止新开仓。':''}股数按复权折算，模拟权益含未平仓市值。</p>`;
  $('#plan').innerHTML=`<p>最多持有 ${quarter.limit} 只 · ${esc(quarter.description)}</p>`+(quarter.add?`<p>仅在 09:35 无候选时补选 · ${esc(quarter.add)}</p>`:'');
 }
 function filters(reset){
  if(!book)return;
  if(reset){
   events=data.days.map(()=>[]);
   for(const t of book.trades){
    events[t.day].push(`<div>${t.entry.slice(-5)} <b class="up">买入</b> ${name(t.code)} · ${money(t.n)} 股 × ${t.px.toFixed(3)} 元${t.extra?' · 已有其他持仓':''}${t.plan?' · 计划于 '+t.plan+' 起退出':''}</div>`);
    t.legs.forEach(([time,n,p],j)=>{
     const i=data.days.indexOf(time.slice(0,10));
     events[i].push(`<div>${time.slice(-5)} <b class="down">卖出</b> ${name(t.code)} · ${money(n)} 股 × ${p.toFixed(3)} 元${t.closed&&j===t.legs.length-1?' · 清仓后该笔盈亏 '+money(t.net)+' 元':' · 分批退出'}</div>`);
    });
   }
   events.forEach(list=>list.sort((a,b)=>a.slice(5,10).localeCompare(b.slice(5,10))||(a.includes('买入')?-1:b.includes('买入')?1:0)));
  }
  const matches=(f,i)=>{const r=book.daily[i],buy=r[5]===1;
   return f==='all'||(f==='multi'&&r[3]>1)||(f==='extra'&&buy&&r[8]>0)||(f==='supp'&&buy&&r[10])||(f==='open'&&buy)||(f==='skip'&&r[7]&&!buy)||(f==='sell'&&events[i].some(s=>s.includes('卖出')))};
  const d=data.days.map((_,i)=>i);
  if(reset){
   const available=Object.keys(filterNames).filter(f=>d.some(i=>matches(f,i)));
   $('#filter').innerHTML=available.map(f=>option(f,filterNames[f])).join('');
   $('#filter').value=['supp','extra','open','all'].find(f=>available.includes(f));
  }
  dates=d.filter(i=>matches($('#filter').value,i));day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');diary();
 }
 async function refresh(){
  const token=++counter;book=null;const key=tagKey();
  const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();plot();results();
  $('#csv').href='./'+key+'-fills.csv';
  $('#freq').textContent=`${people[id]} · ${a().entries} 次开仓，含补选 ${a().lateBuys} 次，已有持仓时新买 ${s().extra} 次。两类可能重合。`;
  $('#quarters').innerHTML=a().quarters.map(z=>{
   const when=z.cutoff?'截至 '+z.cutoff+' · '+z.eligible+' / '+z.tested+' 组通过':isAfter()?'全期事后筛选':z.sourceCutoff?'上轮选参截至 '+z.sourceCutoff:'固定对照';
   return `<p><b>${z.start} — ${z.end} · ${when}</b>持仓上限 ${z.limit} 只 · ${esc(z.description)}${z.add?'<br>补选 · '+esc(z.add):''}</p>`;
  }).join('');
  $('#daily').textContent='正在载入成交与持仓…';$('#plan').textContent='';
  all('.dates select,.dates button').forEach(e=>e.disabled=true);
  try{
   const b=await load(key);if(counter!==token)return;
   book=b;all('.dates select').forEach(e=>e.disabled=false);filters(true);
  }catch{if(counter===token)$('#daily').innerHTML='回放载入失败。 <button data-retry>重试</button>'}
 }
 function bind(){
  $('#filter').onchange=()=>filters(false);$('#mode').onchange=e=>{mode=e.target.value;refresh()};
  $('#date').onchange=e=>{day=Number(e.target.value);diary()};
  $('#prev').onclick=()=>{day=dates[dates.indexOf(day)-1];diary()};
  $('#next').onclick=()=>{day=dates[dates.indexOf(day)+1];diary()};
  $('#ref').onchange=e=>{ref=e.target.value;plot()};
  $('#week').oninput=e=>{week=Number(e.target.value);plot()};
  $('#chart14').onclick=e=>{const r=$('#chart14').getBoundingClientRect(),l=compact.matches?156:84;week=Math.min(155,Math.max(0,Math.round(((e.clientX-r.left)*980/r.width-l)/(966-l)*155)));plot()};
  $('#category').onchange=results;
  compact.addEventListener('change',()=>plot());
  document.addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;const t=b.dataset;
   if(t.id){id=t.id;refresh();$('#people [data-id="'+id+'"]').focus({preventScroll:true})}
   if(t.mode||t.show){mode=t.mode||t.show;refresh();if(t.show)$('#result').scrollIntoView()}
   if(t.axis){axis=t.axis;all('[data-axis]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.axis===axis));plot()}
   if(t.retry!==undefined)refresh();
  });
 }
 async function start(){
  try{
   [data,checks,paired,stop]=await Promise.all(['report','stability','paired','blocked'].map(load));
   tags=Object.keys(data.modes);if(tags.includes(q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,ts])=>`<optgroup label="${g}">${ts.map(t=>option(t,label(t))).join('')}</optgroup>`).join('');
   $('#category').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(k=>option(k,k)).join('');
   await refresh();bind();$('#page').hidden=false;$('#notice').hidden=true;
  }catch{$('#notice').innerHTML='页面数据未完整加载。<button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
