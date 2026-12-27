'use strict';
(()=>{
 const $=q=>document.querySelector(q),all=q=>[...document.querySelectorAll(q)];
 const query=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const groups=[['逐季检验',['rotate','locked','late','constant','clock']],['固定对照',['prior','wait','fresh','pairWait','pairFresh']],['事后筛选',['high','steady','later','cautious']]];
 const hints={
  rotate:'每季只用此前最多 360 个交易日，从 7,776 种组合中选择形态、市场、时点、排序、卖点和预算。',
  locked:'逐季选择，只能在 09:35 判断当日信号。',late:'逐季选择，最早从 10:15 开始找候选。',
  constant:'固定 50% 预算和第 3 日 14:30 卖点，逐季选择其他条件。',clock:'固定形态与排序、50% 预算和第 3 日卖点，逐季只选扫描时点。',
  prior:'本轮统一对照，09:35 选股，50% 预算，第 3 日 14:30 起卖出。',
  wait:'09:35 锁定首选，等到 10:30 才尝试买入。',fresh:'10:30 按当时行情重排四类形态，重新检查市场。',
  pairWait:'限 09:35 和 10:30 均有首选的日期，10:30 尝试买早盘原票。',pairFresh:'同样的信号日期，10:30 尝试买重选后的首名。',
  high:'看完全段历史后筛选，基准周均回撤不低于 −4% 且至少清仓 72 笔。',steady:'五种成交条件均过回撤和笔数门槛，再比较最差条件的收益。',
  later:'五种成交条件均过门槛，限 10:15 及以后，比较最低周均收益。',cautious:'五种条件均过门槛，预算不超过 70%，各自全程回撤不超过 20%，比较最低周均收益。'};
 let id=ids.includes(query.get('id'))?query.get('id'):'moon',mode=Object.hasOwn(hints,query.get('mode'))?query.get('mode'):'rotate';
 let data,stability,dec,alt,prefix,changes,book,serial=0,selected=6,axis='ret',dates=[],day=0;
 const cache=new Map(),acc=(tag=mode,key=id)=>data.models[key].accounts[tag],s=()=>acc().stats;
 const pct=(x,n=3)=>(x>0?'+':'')+(100*x).toFixed(n)+'%',pp=x=>(x>0?'+':'')+(100*x).toFixed(3);
 const val=(x,n=3)=>`<b class="${x>0?'up':x<0?'down':''}">${pct(x,n)}</b>`;
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const money=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
 const table=(cols,rows,active=-1)=>`<table><thead><tr>${cols.map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'selected':''}">${r.map((x,j)=>j?`<td>${x}</td>`:`<th scope="row">${x}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
 const selectTag=t=>`<button data-account="${t}">${data.modes[t]} ↗</button>`;
 function load(key){
  if(!cache.has(key))cache.set(key,fetch('./'+key+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{if(!r.ok)throw Error(String(r.status));return r.json()}).catch(e=>{cache.delete(key);throw e}));
  return cache.get(key);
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
 function head(){
  document.documentElement.dataset.who=id;document.title=people[id]+' · 盘中重新选股';
  all('.brand,.back').forEach(el=>el.href='../../?who='+id);
  $('#seven').href='../selection/?id='+id;$('#execution').href='../execution/?id='+id;
  const portfolio=$('#portfolio');
  if(portfolio)portfolio.href='../portfolio/?id='+id;
  $('#mode').value=mode;
  const category=groups.find(g=>g[1].includes(mode))[0];
  $('#status').textContent=category+' · '+hints[mode]+' '+(s().ret>=.018&&s().dd>=-.04?'基准数值达标，未验证未来表现。':'未同时达到 1.8% 与 −4% 两项目标。');
  $('#status').classList.toggle('warn',category==='事后筛选');
  all('[data-mode]').forEach(e=>e.setAttribute('aria-pressed',e.dataset.mode===mode));
  $('#people').innerHTML=ids.map(k=>{
   const a=acc(mode,k).stats;
   return `<button data-id="${k}" aria-pressed="${k===id}"><span class="identity"><b>${people[k]}</b><small>${a.count} 笔清仓 · 周均回撤 ${pct(a.dd,2)}</small></span><span class="preview"><small>周均收益</small>${val(a.ret)}</span></button>`;
  }).join('');
 }
 const compact=matchMedia('(max-width:690px)');
 compact.addEventListener('change',()=>{if(data)plot()});
 function plot(){
  const curve=data.models[id].curve,ix=selected,r=curve[ix],dd=axis==='dd',field=dd?'周均回撤':'周均收益';
  const series=curve.flatMap(z=>[z.wait[axis],z.fresh[axis]]),high=Math.max(...series,0),low=Math.min(...series,0);
  const gap=(high-low||.01)/4,upper=high+gap*.22,lower=low-gap*.22;
  const mobile=compact.matches,left=mobile?148:80,step=(980-left)/12,height=mobile?435:270;
  const x=i=>left+(i+.5)*step,y=t=>12+(upper-t)/(upper-lower)*(height-32);
  const graph=['wait','fresh'].map((key,n)=>{
   const dots=curve.map((e,j)=>[x(j),y(e[key][axis])]);
   return `<polyline class="${n?'later':'early'}" points="${dots.map(p=>p.join(',')).join(' ')}"/>`+dots.map(([a,b],j)=>`<circle cx="${a}" cy="${b}" r="${ix===j?10:5}" fill="var(--${n?'accent':'minor'})"/>`).join('');
  }).join('');
  const ticks=Array.from({length:5},(_,j)=>high-j*gap);
  $('#chart').innerHTML=`<svg viewBox="0 0 980 ${height}" role="img" aria-label="${field}随时点变化"><rect class="shadow" x="${x(ix)-step/2+1}" width="${step-2}" y="0" height="${height-6}" rx="9"/>${ticks.map(z=>`<line x1="${left+4}" x2="980" y1="${y(z)}" y2="${y(z)}" class="ref"/><text x="${left-4}" y="${y(z)+5}" text-anchor="end">${(100*z).toFixed(2)}%</text>`).join('')}<line class="zero" x1="${left+4}" x2="980" y1="${y(0)}" y2="${y(0)}"/>${graph}${curve.map((e,j)=>`<rect data-point="${j}" class="hit" x="${x(j)-step/2}" y="0" width="${step}" height="${height}"><title>${e.at} · 等原票 ${pct(e.wait[axis])} · 重选 ${pct(e.fresh[axis])}</title></rect>`).join('')}</svg>`;
  $('#times').innerHTML=curve.map((e,j)=>`<button data-time="${j}" aria-pressed="${ix===j}" aria-label="${e.at} 等原票 ${pct(e.wait[axis])} 重选 ${pct(e.fresh[axis])}">${e.at}</button>`).join('');
  const difference=r.fresh[axis]-r.wait[axis];
  $('#reading').innerHTML=`<h3>${r.at} · ${field}</h3><div class="duo"><div><small>等原票</small>${val(r.wait[axis])}<small>${r.wait.count} 笔清仓</small></div><div><small>重选</small>${val(r.fresh[axis])}<small>${r.fresh.count} 笔清仓</small></div></div><div>重选减去等待为 <strong>${pp(difference)}</strong> 个百分点。${dd?'回撤差为正表示收窄。':''}<p class="muted">${r.events.toLocaleString()} 个形态候选中，${(100*r.new/r.events).toFixed(1)}% 在 09:35 未入池。两边都有首选的 ${r.common} 天中有 ${r.different} 天换股。重选新增 ${r.added} 天信号，另失去 ${r.lost} 天。</p></div>`;
  $('#match').textContent='只看 10:30 和 09:35 都有首选的 '+curve[6].common+' 天';
  const pair=changes.models[id]['pairFresh-pairWait'];
  $('#pairCI').textContent='同日重选减去等原票，周均收益相差 '+pp(pair.ret)+' 个百分点。配对 95% 区间为 '+pair.ret95.map(pp).join(' 至 ')+' 个百分点。';
  $('#paired').innerHTML=table(['10:30 尝试买入','周均收益','周均回撤','最差周内回撤','全程回撤','平仓'],['pairWait','pairFresh'].map(t=>{
    const q=acc(t).stats;return [selectTag(t),val(q.ret),pct(q.dd),pct(q.worst),pct(q.mdd),q.count];
  }));
 }
 function compare(){
  const g=data.models[id].grid,tags=groups.flatMap(g=>g[1]);
  $('#grid').textContent=`事后检验 ${money(g.n)} 组，基准达标 ${g.joint} 组，五种成交条件均达标 ${g.allJoint} 组。事后筛选要求每个相应场景至少平仓 72 笔。`;
  $('#matrix').innerHTML=table(['切换方案','周均收益','周均回撤','最差周内回撤','全程回撤','买卖晚 5 分钟','滑点翻倍','平仓','回撤超 4% 周数'],tags.map(t=>{
   const a=acc(t),q=a.stats;return [selectTag(t),val(q.ret),pct(q.dd),pct(q.worst,2),pct(q.mdd,2),val(a.scenario.both.ret),val(a.scenario.cost.ret),q.count,q.breaches];
  }),tags.indexOf(mode));
  const a=stability.accounts[id+'-'+mode];
  $('#risk').textContent=`${data.modes[mode]} · 剔除最高 5 周后周均 ${pct(a.minusFive)}。按四周连续区块重抽样，周均收益的 95% 区间为 ${pct(a.ci95[0])} 至 ${pct(a.ci95[1])}。全程保留空仓周，区间未校正多次筛选。`;
  const z=dec.models[id],change=changes.models[id]['rotate-adaptive'];
  const text='本轮逐季选参相对上轮分档仓位的周均收益变化为 '+pp(change.ret)+' 个百分点，配对 95% 区间为 '+change.ret95.map(pp).join(' 至 ')+' 个百分点。';
  $('#shift').textContent=text;
  $('#attribution').innerHTML=table(['第十二轮调整项','周均收益变化','收益变化 95% 区间','周均回撤变化'],['买入时机','开价偏离范围','仓位变化','三项合计'].map((label,i)=>{
   const r=i===3?z.delta:z.shapley[['timing','band','size'][i]];return [label,pp(r.ret),r.ret95.map(pp).join(' 至 '),pp(r.dd)];
  }));
  $('#explain').textContent=`上轮从原排序的 ${pct(z.rows[0].stats.ret)} 变为分档仓位的 ${pct(z.rows[7].stats.ret)}。按六种调整顺序计算每项的平均影响，回撤变化为正表示收窄。用相同的四周区块配对抽样，结果仅解释这段历史。`;
  $('#reference').hidden=id!=='laiqu';
  $('#source').href=alt.meta.source;
  $('#alt').innerHTML=table(['规则','入池天数','形态通过','市场通过','同行通过','平仓','周均收益','周均回撤'],Object.values(alt.accounts).map(a=>[esc(a.title),...['pool','pattern','market','peers'].map(k=>a.coverage[k].days),a.stats.count,val(a.stats.ret),pct(a.stats.dd)]));
  $('#audit').textContent=`${money(prefix.dueChecked)} 条候选卖出期限、${money(prefix.marketChecks)} 个市场截面已核对。抽取 24 个交易日截断后续行情，重新生成 ${money(prefix.shapeEvents)} 条候选，合计差异 ${prefix.mismatches}。`;
  $('#links').innerHTML=[[id+'-'+mode+'.json','逐日记录'],['report.json','全部账户'],['training.json','季度训练'],['decomposition.json','上轮归因'],['prefix.json','截面复核'],['changes.json','配对检验'],['stability.json','周收益检验'],['ledger.json','独立账本'],['laiqu-reference.json','来去由心补充实验']].map(([p,n])=>`<a class="link" href="./${p}" download>${n} ↓</a>`).join('');
 }
 function label(sym){return sym?esc(book.names[sym])+' '+esc(sym):'无候选'}
 function renderDay(){
  if(!book)return;
  const i=day,d=data.days[i],q=acc().quarters.find(e=>d>=e.start&&d<=e.end);
  const [nav,cash,dd,held,paused,pick,status,original,fresh]=book.daily[i],o=book.observations[i],trade=book.trades.find(t=>t.day===i);
  const index=dates.indexOf(i);
  $('#date').value=i;$('#prev').disabled=index<1;$('#next').disabled=index>=dates.length-1;
  $('#policy').textContent=q.description;
  let line=o?`${o[0]} 选入「${esc(o[2].join('、'))}」，上涨占比 ${(100*o[5]).toFixed(1)}%，市场均涨 ${pct(o[6],2)}。${o[1]} 信号价 ${o[3].toFixed(2)} 元，当根成交 ${money(o[7]/10000)} 万元。下一根开价 ${o[4]>0?o[4].toFixed(2)+' 元':'缺失'}，允许偏离 ±${Number((o[9]*100).toFixed(2))}%，预算 ${Math.round(100*o[8])}%。`:'当天没有满足当前规则的候选。';
  if(o&&o[10]>=0)line+='预测卖点为'+['次日 09:30','次日 14:30','第 2 日 14:30','第 4 日 14:30'][o[10]]+'。';
  const tx=trade?`<p>模拟买入 ${trade.size} 股，成交均价 ${trade.price.toFixed(3)} 元。计划退出 ${trade.plan||'收盘后决定'}。${trade.closed?'最后卖出 '+trade.legs.at(-1).at+'，共 '+trade.legs.length+' 笔卖单，扣费后盈亏 '+money(trade.net)+' 元。':'期末尚未清仓。'}</p>`:'';
  $('#detail').innerHTML=`<div class="row13"><div><small>固定组 · 09:35 首选</small><strong>${label(original)}</strong></div><div><small>固定组 · 10:30 首选</small><strong>${label(fresh)}</strong></div><div><small>当前账户 · ${esc(status)}</small><strong>${label(pick)}</strong></div></div><p>${line}</p>${tx}<p class="muted">日末权益 ${money(nav)} 元，现金 ${money(cash)} 元，${held?'持有 '+label(held):'空仓'}。本周截至当日最大回撤 ${pct(dd,2)}。${paused?'本周已暂停新开仓。':''}</p>`;
 }
 function applyFilter(preserve){
  if(!book)return;
  const f=$('#filter').value;
  dates=book.daily.map((e,i)=>i).filter(i=>{
   const e=book.daily[i];return f==='all'||(f==='entry'&&e[6]==='开仓')||(f==='signal'&&e[5])||(f==='change'&&e[7]&&e[8]&&e[7]!==e[8]);
  });
  if(!dates.length){$('#filter').value='all';return applyFilter(false)}
  if(!preserve||!dates.includes(day))day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>`<option value="${i}">${data.days[i]}</option>`).join('');renderDay();
 }
 async function refresh(preserve=false){
  const token=++serial,tag=id+'-'+mode;book=null;
  const link=new URL(location.href);link.searchParams.set('id',id);link.searchParams.set('mode',mode);history.replaceState(null,'',link);
  head();plot();compare();
  $('#accountName').textContent=`${people[id]} · ${data.modes[mode]} · ${acc().signals} 个信号日，${acc().entries} 次开仓，${acc().imputed} 笔成交用到估算金额。`;
  $('#quarters').innerHTML=acc().quarters.map(q=>`<p><b>${q.start} 至 ${q.end} · ${q.cutoff?'只用截至 '+q.cutoff+' 的记录，'+q.eligible+' / '+q.grid+' 组通过':groups[2][1].includes(mode)?'全期事后筛选':'固定规则'}</b>${esc(q.description)}</p>`).join('');
  $('#csv').href='./'+tag+'-fills.csv';
  $('#detail').textContent='读取逐日回放…';$('#policy').textContent='';
  all('.dates select,.dates button').forEach(e=>e.disabled=true);
  try{
   const b=await load(tag);if(token!==serial)return;
   book=b;all('.dates select').forEach(e=>e.disabled=false);applyFilter(preserve);
  }catch{
   if(token===serial)$('#detail').innerHTML='逐日记录未加载。 <button data-repeat>重试</button>';
  }
 }
 function bind(){
  $('#mode').onchange=e=>{mode=e.target.value;refresh()};
  $('#filter').onchange=()=>applyFilter(false);
  $('#date').onchange=e=>{day=Number(e.target.value);renderDay()};
  $('#prev').onclick=()=>{day=dates[dates.indexOf(day)-1];renderDay()};
  $('#next').onclick=()=>{day=dates[dates.indexOf(day)+1];renderDay()};
  document.addEventListener('click',e=>{
   const item=e.target.closest('button,[data-point]');if(!item)return;
   const t=item.dataset;
   if(t.repeat!==undefined)return refresh(true);
   if(t.id){id=t.id;refresh(true);$('#people [data-id="'+id+'"]').focus({preventScroll:true})}
   if(t.mode||t.account){mode=t.mode||t.account;refresh();if(t.account)$('#diary').scrollIntoView()}
   if(t.axis){axis=t.axis;all('[data-axis]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.axis===axis));plot()}
   if(t.time!==undefined||t.point!==undefined){selected=Number(t.time??t.point);plot();if(t.time!==undefined)$('#times [aria-pressed=true]').focus({preventScroll:true})}
  });
 }
 async function init(){
  try{
   [data,stability,dec,alt,prefix,changes]=await Promise.all(['report','stability','decomposition','laiqu-reference','prefix','changes'].map(load));
   $('#mode').innerHTML=groups.map(([g,tags])=>`<optgroup label="${g}">${tags.map(t=>`<option value="${t}">${data.modes[t]}</option>`).join('')}</optgroup>`).join('');
   await refresh();bind();$('#notice').hidden=true;$('#page').hidden=false;
  }catch{
   $('#notice').innerHTML='未能加载历史模拟。<button id="retry">重新加载</button>';$('#retry').onclick=()=>location.reload();
  }
 }
 init();
})();
