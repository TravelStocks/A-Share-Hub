'use strict';
(()=>{
 const $=q=>document.querySelector(q),all=q=>[...document.querySelectorAll(q)];
 const query=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const groups=[['逐季检验',['size','select','confirm','joint','oldjoint','stable','lock']],['固定规则',['prior','specific']],['事后筛选',['high','resilient','low','caution','peak','balance','best','robust','compact']]];
 const hints={
  size:'沿用原选股与卖点，每季度用此前最多 360 个交易日选择下单时机和两档预算。无杠杆，单次只持有一只股票。',
  select:'固定原排序、预测卖点和 50% 预算。每季只用此前数据，在 404 条买点规则和 8 档价格容许范围中重选。',
  confirm:'固定 1% 的开价偏离上限和 50% 预算，只调整何时允许开仓。',
  joint:'从 19,200 种选股、择时、价带、卖点与仓位组合中逐季选择，排除事后挑选的精细卖点。',
  oldjoint:'沿用逐季联合调整的选股与卖出范围，09:35 就尝试下单，开价偏离上限固定为 1%。',
  stable:'逐季联合调整，训练期 6 个场景均盈利、全程回撤不超过 20%、周均回撤达标，预算不超过 70%。',
  lock:'锁定 2024 年首季之前选出的联合组合，上游排序和预测模型按季更新。',
  prior:'原排序，50% 预算。09:35 上涨占比至少 55%、均涨低于 1.25%，立即尝试下单。',
  specific:'原候选增加独立确认。乌江望月等待锚价带回升，比巴卜作手等待放量突破，来去由心要求同行连续两根确认。样本量分开报告。',
  high:'先筛选买点与价带，再按 09:35 已知状态切换两档仓位。看过完整样本，不能作为未来收益预期。',
  resilient:'五种执行方式各自至少清仓 72 次、周均回撤达标，在分档仓位组中比较最差的一种周均收益。',
  low:'在两档预算都不高于 70% 的组中，选择基准周均收益最高的合格组合。',
  caution:'两档预算不超过 70%，五种情境各自全程回撤不超过 20%，按最低周均收益筛选。',
  peak:'沿用上轮的几组候选和退出规则，比较 404 种买点、8 档价带和 10 档固定预算，按基准收益筛选。',
  balance:'固定预算组中按五种情境最低周均收益筛选。基准至少清仓 72 次，其余情境至少 45 次。',
  best:'复现上轮主网格中各自的历史最高组，每日 09:35 尝试开仓。',
  robust:'复现上轮按五种成交条件最低收益筛选的组合。上轮的五项条件与本页延迟对照不同。',
  compact:'复现上轮预算不超过 70% 的候选递补组。首选未过筛时只看一个备选。'};
 const scenarios={normal:'基准成交',buy:'只晚买',sell:'只晚卖',both:'买卖都晚',reset:'都晚并重算',resetBuy:'晚买并重算',ten:'买卖晚十分钟',tenReset:'晚十分钟并重算',lateCost:'都晚且滑点翻倍',cost:'仅滑点翻倍',small:'单根容量减半',band:'均价也限幅 · 事后',reserve:'涨停价预留'};
 const scenes=Object.keys(scenarios).slice(0,5),description=['信号确认后，从下一根五分钟线开始尝试成交。','买入延迟五分钟，沿用确认时的价格和量。','买入不变，每次卖出计划向后推一根。','买卖都向后推一根，保留原买入价格和成交量参照。','买卖都向后推一根，按最新收线重算买单价格参照和可买数量。'];
 let id=ids.includes(query.get('id'))?query.get('id'):'moon',mode=Object.hasOwn(hints,query.get('mode'))?query.get('mode'):'size';
 let data,book,attrib,stability,index=0,token=0,axis='ret',selected=[],scene='both';
 const cache=new Map(),a=(k=mode,p=id)=>data.models[p].accounts[k],name=k=>data.modes[k];
 const results=k=>k==='normal'?a().stats:a().scenario[k].stats;
 const met=s=>s.ret>=.018&&s.dd>=-.04;
 const passed=s=>scenes.filter(k=>met(k==='normal'?s.stats:s.scenario[k].stats)).length;
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pct=(x,d=3)=>(x>0?'+':'')+(x*100).toFixed(d)+'%',pp=x=>(x>0?'+':'')+(100*x).toFixed(3),wt=x=>Math.round(x*100)+'%';
 const val=(x,d=3)=>`<b class="${x>0?'up':x<0?'down':''}">${pct(x,d)}</b>`,money=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
 const option=(k,v)=>`<option value="${k}">${esc(v)}</option>`;
 const table=(cols,rows)=>`<table><thead><tr>${cols.map(s=>`<th scope="col">${s}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map((s,i)=>i?`<td>${s}</td>`:`<th scope="row">${s}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
 const metric=(t,v)=>`<span><small>${t}</small><strong>${v}</strong></span>`;
 function load(k){
  if(!cache.has(k))cache.set(k,fetch('./'+k+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{if(!r.ok)throw Error(String(r.status));return r.json()}).catch(e=>{cache.delete(k);throw e}));
  return cache.get(k);
 }
 function theme(t){
  document.documentElement.dataset.theme=t==='dark'?'dark':'light';
  $('meta[name=theme-color]').content=t==='dark'?'#141b1e':'#f8f7f3';

 }
 try{
  theme(localStorage.getItem('ashare-hub:theme'));
  if(self!==top){
   document.documentElement.classList.add('embedded');
   const outer=parent.document.documentElement,mirror=()=>theme(outer.dataset.theme);
   mirror();new MutationObserver(mirror).observe(outer,{attributes:true,attributeFilter:['data-theme']});
  }
 }catch{}
 addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue)});

 function header(){
  document.documentElement.dataset.who=id;document.title=people[id]+' · 成交延迟与仓位';
  all('.brand,.back').forEach(el=>el.href='../../?who='+id);
  $('#opening').href='../selection/?id='+id;$('#quality').href='../quality/?id='+id;
  const rescan=$('#rescan');
  if(rescan)rescan.href='../rescan/?id='+id;
  $('#method').value=mode;
  const group=groups.find(([_,items])=>items.includes(mode))[0];
  $('#note').classList.toggle('warn',group==='事后筛选');
  $('#note').textContent=group+' · '+hints[mode];
  all('[data-quick]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.quick===mode));
  $('#systems').innerHTML=ids.map(p=>{
   const b=a(mode,p),s=b.stats;
   return `<button data-id="${p}" aria-pressed="${id===p}"><span class="flex"><strong>${people[p]}</strong><small>${b.entries} 次开仓</small></span>
    <span class="primary">${val(s.ret)}<small>基准周均收益</small></span>
    <span class="flex"><small>周均回撤 <b>${pct(s.dd,2)}</b></small><small>双侧延迟 <b>${pct(b.scenario.both.stats.ret,2)}</b></small></span></button>`
  }).join('');
  $('#target').textContent=`目标为周均收益 ≥ 1.8%、周均回撤 ≥ −4%。${people[id]}本方案在 ${passed(a())} / 5 种情境中同时达标。`;
  history.replaceState(null,'','?id='+id+'&mode='+mode+location.hash);
 }
 function chart(){
  const target=axis==='ret'?.018:-.04,points=scenes.map(k=>results(k)[axis]),min=Math.min(0,target,...points),max=Math.max(0,target,...points);
  const x=t=>6+288*(t-min)/(max-min);
  $('#bars12').innerHTML=scenes.map((k,i)=>{
   const n=points[i],left=x(Math.min(0,n)),ok=n>=target;
   return `<button data-scene="${k}" aria-pressed="${scene===k}"><span>${scenarios[k]}</span>
    <svg aria-hidden="true" viewBox="0 0 300 28" preserveAspectRatio="none"><rect class="rail" x="6" width="288" y="9" height="10" rx="3"/>
    <rect x="${left}" y="6" height="16" rx="2" width="${Math.max(.35,Math.abs(x(n)-x(0)))}" class="bar12 ${ok?'ok':''}"/>
    <path d="M${x(0)} 3v22" class="zero12"/><path d="M${x(target)} 0v28" class="goal12"/></svg><b>${pct(n)}</b></button>`
  }).join('');
  $('#legend').innerHTML=`<span>虚线为${axis==='ret'?'收益目标 1.8%':'回撤下限 −4%'}</span><span>深色条达到当前指标</span>`;
  $('#bars12').querySelectorAll('button').forEach(el=>el.onclick=()=>{scene=el.dataset.scene;chart();el=document.querySelector('#bars12 [aria-pressed=true]');el?.focus({preventScroll:true})});
  const s=results(scene),base=a().stats,p=attrib.models[id].accounts[mode][axis];
  $('#details12').innerHTML=`<p>${description[scenes.indexOf(scene)]}</p><p class="muted">清仓 ${s.count} 次　拒单 ${s.denied} 次　周均收益 ${pct(s.ret)}　周均回撤 ${pct(s.dd)}</p>`;
  const label=axis==='ret'?'周均收益':'周均回撤';
  const delta=pp(p.total.mean),score=key=>pp(p[key].mean);
  $('#effect12').innerHTML=`<small>双侧延迟相对基准的${label}变化</small>
   <p class="effectValue">${delta} <small>个百分点</small></p>
   <div class="row12"><span>买入延迟贡献</span><b>${score('buy')}</b></div>
   <div class="row12"><span>卖出延迟贡献</span><b>${score('sell')}</b></div>
   <div class="row12"><span>重新计算订单的影响</span><b>${score('reset')}</b></div>
   <p class="muted">前两项相加为总变化，交互影响已均分。总变化的 95% 区间为 ${pp(p.total.lo)} 至 ${pp(p.total.hi)} 个百分点。${axis==='dd'?'正值表示回撤变浅。':''}</p>`;
  $('#risk').innerHTML=metric('全程最大回撤',pct(base.mdd,2))+metric('最深周内回撤',pct(base.worst,2))+metric('回撤超 4%',base.breaches+' 周')+metric('剔除最佳五周',val(a().minusFive))+metric('晚十分钟',val(results('ten').ret));
  $('#stress').innerHTML=table(['成交情境','周均收益','周均回撤','全程最大回撤','清仓数','拒单数','平均收盘仓位'],Object.keys(scenarios).map(k=>{
   const v=results(k);return [scenarios[k],val(v.ret),pct(v.dd),pct(v.mdd,2),v.count,v.denied,wt(v.exposure)];
  }));
  const t=stability.accounts[id+'-'+mode];
  $('#intervals').textContent=`按四周区块配对重采样两万次，未校正多次选择。${label}差值的 95% 区间（百分点）分别为买入贡献 [${pp(p.buy.lo)}, ${pp(p.buy.hi)}]、卖出贡献 [${pp(p.sell.lo)}, ${pp(p.sell.hi)}]、重算相对不重算 [${pp(p.reset.lo)}, ${pp(p.reset.hi)}]。基准周均收益按周五归年，${Object.entries(t.annual).map(([y,r])=>y+' 年 '+pct(r)).join('，')}。`;
 }
 function choices(){
  const current=$('#scope'),was=current.value;
  const filters=[
   ['diff','延迟改变开仓',x=>x?.scenes&&Boolean(x.scenes.normal[1])!==Boolean(x.scenes.both[1])],
   ['restore','重算后才成交',x=>x?.scenes&&!x.scenes.both[1]&&x.scenes.reset[1]],
   ['buy','基准开仓',x=>x?.scenes?.normal[1]],['late','等到确认',x=>x?.slot>0],['miss','未触发买点',x=>x?.slot===-1],
   ['pool','全部入选',x=>x],['all','全部日期',()=>true]];
  const choices=filters.map(([k,n,f])=>[k,n,data.days.map((_,i)=>f(book.observations[i])?i:-1).filter(i=>i>=0)]).filter(x=>x[2].length);
  current.innerHTML=choices.map(([k,n,arr])=>option(k,n+' '+arr.length)).join('');
  current.value=choices.some(([k])=>k===was)?was:choices[0][0];
  current.onchange=()=>{
   selected=choices.find(([k])=>k===current.value)[2];
   $('#day').innerHTML=selected.map(i=>option(i,data.days[i])).join('');
   show(selected.at(-1));
  };current.onchange();
 }

 function show(d){
  if(!selected.includes(d))return;
  index=d;$('#day').value=d;
  $('#prev').disabled=d===selected[0];$('#next').disabled=d===selected.at(-1);
  const date=data.days[d],q=a().quarters.find(t=>t.start<=date&&date<=t.end),s=book.observations[d];
  const [nav,cash,,hold,,sym,state]=book.daily[d],env=data.env[d],stock=c=>c?esc(book.names[c])+' '+c:'空仓';
  const tr=book.trades.find(t=>t.day===d);
  $('#state').innerHTML=`<div class="flex"><h3>${date} · ${sym?stock(sym):state}</h3><strong>${sym?'基准 · '+state:''}</strong></div><p>上涨占比 ${pct(env[0],2).replace('+','')}，市场均涨 ${pct(env[1],2)}，沪深 300 昨收相对 20 日均线 ${pct(env[3],2)}。</p><p class="muted">${q.source||q.description}</p>`;
  const text= !s?'这一天没有入选股票。':s.slot<0?'在截止时点前未出现确认信号。':`${s.at} 确认，收价 ${s.px.toFixed(2)} 元，当日累计均价 ${s.vwap.toFixed(2)} 元。`;
  const budget=s?.feature?`${s.feature}为 ${pct(s.observed,2)}，${s.passed?'达到':'低于'} ${pct(s.threshold,2).replace('+','')} 的分档线。`:'';
  $('#plan').innerHTML=s?`<div><small>01　开盘五分钟</small><p>收价 ${s.initial.toFixed(2)} 元，成交 ${money(s.amount)} 万元。${q.timing}。</p></div>
    <div><small>02　确认与下单</small><p>${text}${q.limit}。</p></div>
    <div><small>03　预算与卖点</small><p>${budget}预算 ${wt(s.weight)}。卖点为${q.exit}。</p></div>`:'';
  $('#tape').innerHTML=s?.scenes?table(['成交情境','计划买入','参考价','下根开价','状态','买入均价','股数','清仓时点','净盈亏 / 元'],scenes.map(k=>{
   const [status,order]=s.scenes[k],late=['buy','both','reset'].includes(k),ref=k==='reset'?s.refresh:s.px,o=late?s.openingLate:s.openingNext;
   return [scenarios[k],late?s.later:s.at,ref.toFixed(2),o.toFixed(2),data.states[status],order?order[1].toFixed(3):'—',order?money(order[2]):'—',order?order[3]||'未平仓':'—',order?.[4]!=null?money(order[4]):'—'];
  })):'';
  const summary=s?.scenes?'时点为成交区间起点。各情境的早期成交也会改变当日持仓和可用资金。':text;
  $('#executionNote').textContent=`${summary} 基准收盘持仓为${hold?book.names[hold]+' '+hold:'空仓'}，现金 ${money(cash)} 元，权益 ${money(nav)} 元。`;
  $('#fills').hidden=!tr;$('#fills').open=false;
  $('#legs').innerHTML=tr?table(['模拟卖出','最早可卖','申请股数','成交股数','均价','费用 / 元'],tr.legs.map(x=>[x.at,x.due,money(x.want),money(x.n),x.px.toFixed(3),money(x.fee)])):'';
 }
 function details(){
  const b=a(),model=data.models[id];
  $('#counts').innerHTML=metric('开盘入选',b.signals+' 天')+metric('确认买点',b.confirmed+' 天')+metric('基准开仓',b.entries+' 次')+metric('双侧延迟开仓',results('both').count+results('both').open+' 次')+metric('重算后开仓',results('reset').count+results('reset').open+' 次');
  $('#train').textContent=b.quarters[0].cutoff?'选参截止日早于季度生效日。跨季持仓沿用原卖点，模型仍按季度更新。':['specific','prior'].includes(mode)?'固定规则对照，小样本同样保留。':'全期事后筛选，逐季复用同一套参数。';
  $('#quarters12').innerHTML=table(['生效日','截止日','合格 / 比较','选股、入场、卖出和预算'],b.quarters.map(q=>[q.start,q.cutoff||'—',q.tested?q.eligible+' / '+q.tested:'—',`<span class="long">${q.description}</span>`]));
  $('#search').textContent=`${people[id]} · 固定仓位网格 ${money(model.grid.n)} 组，分档仓位网格 ${money(model.budget.n)} 组。没有一组能在五种情境中都达到双目标并满足交易数要求。`;
  $('#table12').innerHTML=table(['点击切换方案','周均收益','周均回撤','双侧延迟','重算后','最大回撤','清仓','达标情境'],groups.flatMap(([label,keys])=>keys.map(k=>{
   const x=a(k),s=x.stats;
   return [`<button class="jump" data-mode="${k}" aria-pressed="${mode===k}">${label==='事后筛选'?'事后 · ':''}${name(k)}</button>`,val(s.ret),pct(s.dd),val(x.scenario.both.stats.ret),val(x.scenario.reset.stats.ret),pct(s.mdd,2),s.count,passed(x)+' / 5'];
  })));
  $('#table12 [aria-pressed=true]').closest('tr').classList.add('active');
  $('#downloads').innerHTML=[[id+'-'+mode+'-fills.csv','模拟交割单'],[id+'-'+mode+'.json','逐日订单'],[id+'-screen.json','参数筛选'],['report.json','全账户周数据'],['ledger.json','独立账本'],['attribution.json','延迟归因'],['stability.json','周收益检验']].map(([p,n])=>`<a class="link" href="./${p}" download>${n} ↓</a>`).join('');
 }
 function error(){
  $('#page').hidden=true;$('#notice').hidden=false;
  $('#notice').innerHTML='<p>未能读取完整的成交记录。</p><button id="reload">重新加载</button>';
  $('#reload').onclick=()=>location.reload();
 }
 async function render(){
  const seq=++token;$('#page').setAttribute('aria-busy','true');
  try{
   const payload=await load(id+'-'+mode);
   if(seq!==token)return;
   book=payload;$('#notice').hidden=true;$('#page').hidden=false;
   header();chart();details();choices();$('#page').removeAttribute('aria-busy');
  }catch(e){if(seq===token){console.error(e);error()}}
 }
 async function init(){
  [data,attrib,stability]=await Promise.all(['report','attribution','stability'].map(load));
  $('#method').innerHTML=groups.map(([label,keys])=>`<optgroup label="${label}">${keys.map(k=>option(k,name(k))).join('')}</optgroup>`).join('');
  $('#method').onchange=e=>{mode=e.target.value;render()};
  all('[data-quick]').forEach(el=>el.onclick=()=>{mode=el.dataset.quick;render()});
  $('#systems').onclick=e=>{const b=e.target.closest('button');if(b){id=b.dataset.id;render()}};
  $('#table12').onclick=e=>{const b=e.target.closest('button');if(b){mode=b.dataset.mode;render();scrollTo(0,0)}};
  $('#day').onchange=e=>show(+e.target.value);
  $('#prev').onclick=()=>show(selected[selected.indexOf(index)-1]);
  $('#next').onclick=()=>show(selected[selected.indexOf(index)+1]);
  for(const el of all('[data-axis]'))el.onclick=()=>{
   axis=el.dataset.axis;
   for(const btn of all('[data-axis]'))btn.setAttribute('aria-pressed',btn===el);
   chart();
  };
  await render();
 }
 init().catch(e=>{console.error(e);error()});
})();
