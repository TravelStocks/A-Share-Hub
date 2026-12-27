'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const q=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const cases={strict:'均价也限制在 1% 内',normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'都晚 5 分钟且滑点翻倍',capacity:'成交容量减半',reserve:'按涨停价预留现金'};
 const filters={rejected:'曾因净分跳过',next:'跳过后另选',blocked:'全日未过环境',all:'全部交易日',trade:'模拟买入',signal:'选出首选',am:'09:35 入场',first:'14:15 入场',late:'14:45 入场',skip:'选中未成交',sell:'有卖出'};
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
 let data,names,market,book,parts,skip,adapt,friction,reliability,unit="meanBp",id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='walk',week=155,axis='nav',day=722,dates=[],events=[],token=0;
 const account=(tag=mode,who=id)=>data.models[who].accounts[tag],key=()=>id+'-'+mode;
 const stock=c=>c?esc(names[c]||'')+' '+esc(c):'无候选';
 const target=z=>z.ret>=.018&&z.dd>=-.03;
const fixedTime=v=>({walk:'逐季选参',positive:'正分才买',allDays:'不过滤',short:'只到次日'})[v]||data.modes[v];
 function chart(){
  const nav=axis==='nav',a=account(),small=compact.matches,W=small?440:840,H=small?226:266,L=small?61:68;
  const vs=peers(),ver=Object.fromEntries(vs.map(v=>[v,v===mode?'当前方案':fixedTime(v)]));
  $('#legend').innerHTML=vs.map(v=>'<span>'+ver[v]+'</span>').join('');
  const yy=vs.map(v=>{let n=1;return account(v).weekly.map(w=>nav?n*=1+w[0]:100*w[1])});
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
const time=k=>{const n=570+5*k+(k>=24?90:0);return String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')};
 const stamp=k=>k<0?'—':k>=48*data.days.length?'样本期后':data.days[Math.floor(k/48)]+' '+time(k%48);
 const quarter=d=>(+data.days[d].slice(0,4)-2024)*4+Math.floor((+data.days[d].slice(5,7)-1)/3);
 const riskName=([,,,,,,s,b,z])=>`按下单前权益的 ${s}% 预留，至多持有 ${z} 只，周内回撤达 ${b/100}% 后暂停新买`;
const family=t=>Object.keys(data.groups).find(g=>data.groups[g].includes(t));
 const compact=matchMedia('(max-width:650px)');
 const peers=()=>[...['allDays','positive','walk','short'].filter(t=>t!==mode).slice(0,2),mode];
 const model=()=>data.models[id];
 const point=x=>(x>0?'+':'')+(x*100).toFixed(3)+' 个百分点';
 const title=t=>`<button data-show="${t}">${data.modes[t]} ↗</button>`;
 const mins=xs=>Math.min(...xs.slice(0,5).map(x=>x.ret));
 const bp=x=>x==null?'—':(x>0?'+':'')+num(10000*x);
 const hintPlan=()=>family(mode)==='逐季检验'?'每季只用当时已完成的训练区间选参。仓位和持有时间按开仓时规则执行。':family(mode)==='固定规则'?'交易规则固定，预测模型按季更新。净分已估算费用和成交延迟，正分也会亏损。':'用整段历史事后筛选参数，存在过拟合风险。逐季选参周均净收益为 '+pct(account('walk').stats.ret)+'。';
 function header(){
  const a=account(),s=a.stats;
  document.documentElement.dataset.who=id;document.title=people[id]+' · 开仓与空仓';
  all('.brand,.back').forEach(b=>b.href='../../?who='+id);
  $('#rules').href='../selection/?id='+id;$('#previous').href='../session/?id='+id;
  $('#pulse').href='../pulse/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(i=>{
   const z=account(mode,i).stats;
   return `<button data-id="${i}" aria-pressed="${id===i}"><span class="identity"><b>${people[i]}</b><small>${z.count} 笔清仓<span class="dot"> · </span><span class="ddtext">周均回撤 ${pct(z.dd,2)}</span></small></span><span class="preview"><small>周均净收益</small>${val(z.ret)}</span></button>`;
  }).join('');
  $('#hint').classList.toggle('after',family(mode)==='全期事后筛选');
  $('#hint').textContent=family(mode)+' · '+hintPlan();
  $('#title').textContent=people[id]+' · '+data.modes[mode];
  $('#target').textContent=(target(s)?'达到':'未同时达到')+'周均净收益 ≥ 1.8%、周均回撤 ≥ −3% 的目标。';
  $('#summary').innerHTML=[['周均净收益',val(s.ret),s.hits+' 周收益达到 1.8%'],['周均回撤',val(s.dd),s.breaches+' 周内回撤超过 3%'],['全程最大回撤',val(s.mdd,2),'最差周内回撤 '+pct(s.worst,2)],['期末权益','<b>'+num(Math.round(100000*(1+s.total)))+' 元</b>','初始 10 万元 · 累计 '+pct(s.total,2)]].map(([label,x,sub])=>`<div><span>${label}</span>${x}<small>${sub}</small></div>`).join('');
  $('#changes').innerHTML=[['原周均净收益',val(s.ret)],['去掉最高一周',val(a.spread.withoutBest)],['去掉最佳连续四周',val(a.spread.without4)],['五种成交最低周均',val(a.minimum)]].map(([t,v])=>`<div><span>${t}</span><strong>${v}</strong></div>`).join('');
  $('#tailNote').textContent=`${a.excluded} 天曾因净分不足放弃候选，其中 ${a.replaced} 天在更晚时点选出股票。`;
  const tags=[...new Set([mode,'walk','short','positive','allDays'])];
  $('#version').innerHTML=table(['账户对照','周均净收益','周均回撤','前 52 周均值','中 52 周均值','后 52 周均值','开仓'],tags.map(t=>{
   const b=account(t);return [title(t),val(b.stats.ret),pct(b.stats.dd),...b.spread.annual.map(x=>val(x)),b.entries+' 次'];
  }),0);
 }
 function list(){
  const tags=Object.keys(data.modes).filter(t=>$('#group').value==='all'||family(t)===$('#group').value);
  $('#list').innerHTML=table(['方案','类别','周均净收益','周均回撤','全程最大回撤','五种最低周均','剔除最佳四周','清仓'],tags.map(t=>{
   const b=account(t),r=b.stats;
   return [title(t),family(t),val(r.ret),pct(r.dd),pct(r.mdd,2),pct(b.minimum),pct(b.spread.without4),r.count];
  }),tags.indexOf(mode));
  const p=model().post;
  $('#search').textContent=`${people[id]}全期共测 ${num(p.initial+p.extended)} 组参数，满足周均回撤且至少 72 笔清仓的有 ${num(p.qualified)} 组，其中 ${p.both} 组同时达到收益目标。不同参数可能产生相同交易。`;
 }
 function stress(){
  const a=account();
  const dataRows=data.scenarios.map(k=>k==='normal'?a.stats:a.scenario[k]);
  $('#stressHint').textContent=`五种主要情境中，${dataRows.slice(0,5).filter(target).length} 种同时达标。最低周均净收益 ${pct(a.minimum)}，最差周均回撤 ${pct(a.worstMean)}。`;
  $('#matrix').innerHTML=table(['成交假设','周均净收益','周均回撤','全程最大回撤','清仓','期末权益','同时达标'],dataRows.map((s,i)=>[cases[data.scenarios[i]],val(s.ret),pct(s.dd),pct(s.mdd,2),s.count,num(100000*(1+s.total))+' 元',target(s)?'是':'否']));
  $('#files').innerHTML=[[key(),'当前账户'],['report','完整规则'],['adapt','后段预算'],['parts','逐笔归因'],['skip','空仓对照'],['reliability','净分检验'],['breadth','市场指标'],['friction','流动性']].map(([f,t])=>`<a download href="./${f}.json">${t} ↓</a>`).join('')+'<a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/edge/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
 }
 function pairing(){
  const tag=$('#gate').value,v=skip.models[id].accounts[tag],legends=['首选直接试买','不过门槛则放弃','放弃后继续观察'];
  const list=['A','B','C'].map((t,i)=>{const x=v[t],s=x.stats;return [legends[i],x.signals,x.entries,val(s.ret),pct(s.dd),pct(s.mdd,2),pct(x.minimum)]});
  $('#pairing').innerHTML=table(['固定规则 · '+people[id],'候选日','开仓','周均净收益','周均回撤','最大回撤','五种最低周均'],list,2);
  const rand=v.random;
  $('#pairsNote').textContent=`“${data.modes[tag]}”有 ${v.skipped} 天首选未过净分门槛，继续扫描后有 ${v.later} 天另有候选。只放弃时，相对直接试买的周均差值为 ${point(v.deltaAB)}。按季度和时点随机保留相同信号数重跑 256 次，周均净收益均值为 ${pct(rand.mean)}，只放弃的规则与随机均值相差 ${point(rand.excess)}。`;
  const test=reliability.models[id][tag];
  const ranges=['不高于 −20','−20 至 0','0 至 15','15 至 40','40 至 80','超过 80','所有正分','所有非正分'];
  $('#accuracy').innerHTML=table(['净分区间 · bp','条数','平均净分','加权模拟净表现','实现减估计','基准胜率'],[...test.bins,test.positive,test.nonpositive].map((g,i)=>[ranges[i],g.n,bp(g.pred),bp(g.actual),bp(g.error),g.n?ratio(g.win):'—']),6);
  $('#bias').textContent='固定第一只股票，每次独立模拟 4.5 万元预算，仅统计结果已成熟的样本。区间左开右闭，1 bp 为 0.01 个百分点。加权表现按正常 55%、买卖均晚五分钟 30%、均晚五分钟且滑点翻倍 15% 计算，不代表连续账户收益。';
  const y=friction.models[id].summary;
  $('#liquidity').innerHTML=table(['上轮对照','总开仓','平均周均收益','平均周均回撤','收益改善户数'],Object.entries(friction.gates).map(([key,g])=>[key==='original'?'原方案':(g.source==='signal'?'信号时段':'历史中位')+' ≥ '+g.minWan+' 万',y[key].entries,val(y[key].meanRet),pct(y[key].meanDD),key==='original'?'—':y[key].improved+' / 6']));
 }
 const wd=w=>new Date(Date.UTC(2026,0,2+7*w)).toISOString().slice(0,10);
 function hold(){
  const t=$('#adjust').value,who=adapt.models[id],i=Number($('#wk').value),view=who.variants[t];
  $('#validation').innerHTML=table(['系统','后段周均收益','周均回撤','累计收益','最大回撤','五种最低周均','前段所选规则','前段周均收益'],ids.map(k=>{
   const a=adapt.models[k],z=a.variants[t].validation,y=z.normal;
   return [people[k],val(y.ret),pct(y.dd),val(y.total,2),pct(y.mdd,2),pct(mins(Object.values(z))),data.modes[a.family]+' · '+a.limit+'%',pct(data.models[k].split.train[0][0])];
  }),ids.indexOf(id));
  $('#capKind').textContent=t==='frozen'?'前 104 周选择，后 52 周固定预算重启。原结果已多次查看。':'看过后段表现后加测，存在过拟合风险。';
  $('#capKind').classList.toggle('after',t!=='frozen');
  $('#capTitle').textContent=people[id]+' · '+adapt.modes[t];
  $('#capCSV').href='./'+id+'-check.csv';
  $('#budgets').innerHTML='<svg viewBox="0 0 624 97" role="img" aria-label="后 52 周每周单笔预算">'+view.budgets.map((b,j)=>`<rect data-week="${j}" x="${j*12+1}" y="${96-Math.max(2,b)}" width="9" height="${Math.max(2,b)}" rx="2" fill="var(--${i===j?'gold':'accent'})" opacity="${i===j ? 1 : b===0 ? .16 : .58}"/>`).join('')+'</svg>';
  const friday=wd(i),entries=view.days.filter(d=>{const dx=(Date.parse(friday)-Date.parse(d[0]))/86400000;return dx>=0&&dx<5});
  $('#capInfo').textContent=`${friday} 当周 · 单次预算 ${view.budgets[i]}% · 周收益 ${pct(view.weekly[i][0])} · 周内回撤 ${pct(view.weekly[i][1])}`;
  $('#capSteps').innerHTML=entries.length?table(['日期','状态','候选','尝试时段','日末持有','日末权益'],entries.map(([d,size,code,at,status,nav,cash,dd,h])=>[d,size===0?'本周暂停':data.states[status],stock(code),at||'—',h.map(q=>stock(q[0])).join('、')||'空仓',num(nav)+' 元'])):'本周无交易日。';
  const example=$('#caseNotes');
  example.hidden=id!=='moon';
  if(id==='moon'){
   const comp=['frozen','half'].map(x=>who.variants[x]);
   example.innerHTML=`<b>为何 40% 和 20% 的收益差距这么大？</b> 两个账户有 41 次共同买入。40% 账户在 <button data-case="24">6 月 15 日</button> 买入协创数据，而 20% 账户不足一手。<button data-case="31">8 月 3 日</button> 又因 20% 账户已有两只持仓，错过光智科技。两笔在 40% 账户共净赚 40,311.56 元，超过两组期末权益差 ${num(100000*(comp[0].validation.normal.total-comp[1].validation.normal.total))} 元。点击日期可对照固定预算和减半预算。`;
   const rows=comp.map((x,n)=>[n?'减半':'固定',x.budgets[i]+'%',pct(x.weekly[i][0]),...x.days.filter(d=>entries.some(y=>y[0]===d[0])).map(d=>data.states[d[4]]+(d[2]?' · '+stock(d[2]):''))]);
   example.innerHTML+='<div class="scroll" tabindex="0">'+table(['同周对照','预算','收益',...entries.map(d=>d[0].slice(5))],rows)+'</div>';
  }
  const notes={frozen:'固定前段所选的预算上限，后段不再调节。',half:'按前段预算上限的一半向下取整到整个百分点。',lag:'用前 8 周和 26 周检验各档位，五种主要情境的周均回撤均须不低于 −2.5%。',tight:'用前 4 周和 13 周检验各档位，五种主要情境的周均回撤均须不低于 −2%。'};
  $('#capNotes').textContent=notes[t]+(t==='lag'||t==='tight'?'从 15% 起按 5 个百分点逐级检查，首次不通过就停止加档。0% 只暂停新开仓。这两项在看过后段结果后加测，有过拟合风险。':'')+' 每周柱高表示单笔预算，实际仓位受价格和成交量限制。';
  $('#frozen').innerHTML=table(['后段预算方案','周均净收益','周均回撤','累计收益','最大回撤','清仓'],Object.entries(who.variants).map(([k,g])=>{const z=g.validation.normal;return [adapt.modes[k],val(z.ret),pct(z.dd),pct(z.total,2),pct(z.mdd,2),z.count]}),Object.keys(who.variants).indexOf(t));
  const f=model().holdout.floor;
  $('#other').textContent=`若在前 104 周直接搜索所有参数，再从中按五种情境选择规则，${people[id]}的基准周均收益由 ${pct(f.train[0].ret)} 变为 ${pct(f.validation[0].ret)}，后段周均回撤 ${pct(f.validation[0].dd)}。这是另一组独立模拟。`;
 }
 function sweep(){
  const tag=$('#riskFamily').value,size=Number($('#size').value),items=model().budget[tag],idx=items.findIndex(v=>v.budget===size),all=items[idx].stats;
  const [ret,dd,mdd,n,total,without,weak]=all[0];
  $('#sizeInfo').textContent=`${people[id]} · 单笔预算 ${size}% · 累计收益 ${pct(total,2)} · 去掉最佳连续四周后周均 ${pct(without)} · 最弱 52 周分段周均 ${pct(weak)}`;
  const filtered=items.filter((v,j)=>Math.abs(j-idx)<2||j===0||j===items.length-1);
  $('#sizeRows').innerHTML=table(['单笔预算','周均净收益','周均回撤','全程最大回撤','五种最低周均','清仓'],filtered.map(v=>{
   const z=v.stats[0];return [v.budget+'%',val(z[0]),pct(z[1]),pct(z[2],2),pct(Math.min(...v.stats.slice(0,5).map(q=>q[0]))),z[3]];
  }),filtered.indexOf(items[idx]));
 }
const legs=['买入至收盘','隔夜至开盘','开盘后持有','费用及滑点','净损益'],fields=['entryDay','overnight','afterOpen','cost','net'];
 function profit(){
  const a=parts[key()],bp=unit==='meanBp',v=a[unit],max=Math.max(...Object.values(v).map(Math.abs),.001);
  all('[data-unit]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.unit===unit));
  const format=x=>(x>0?'+':'')+num(x)+(bp?' bp':' 元');
  $('#pnlInfo').textContent=people[id]+' · '+data.modes[mode]+' · '+a.entries+' 笔开仓，'+a.open+' 笔期末未清仓';
  $('#phases').innerHTML=fields.map((k,i)=>{
   const w=Math.abs(v[k])/max*50;
   return `<div><span>${legs[i]}</span><div class="rail"><i data-left="${v[k]>0?50:50-w}" data-width="${w}" data-color="${v[k]>0?'red':'green'}"></i></div><b>${format(v[k])}</b></div>`;
  }).join('');
  all('#phases i').forEach(el=>{el.style.left=el.dataset.left+'%';el.style.width=el.dataset.width+'%';el.style.background='var(--'+el.dataset.color+')'});
  $('#year').innerHTML=table(['买入年份','笔数',...legs],Object.entries(a.byEntryYear).map(([y,s])=>[y,s.entries,...fields.map(k=>format(s[unit][k]))]));
  $('#pnlNote').textContent=(bp?'各笔损益除以该笔开仓前权益后取平均。1 bp 等于 0.01 个百分点。':'各笔实际模拟损益按人民币累加，含期末持仓估值。')+'隔夜按买入日收盘至下一个有量交易日开盘计算，停牌时会跨多日。费用含滑点。';
 }
const climate=c=>c===3?data.rules[ids.indexOf(id)]:data.climates[c];
 const gateText=a=>a?'首选净分须'+data.filters[a]:'不设净分门槛';
 const horizon=h=>h===4?'将四种卖点的净分分别除以 1、1、√2、2，取最高项':'从'+data.sales[h]+'开始尝试卖出';
 const budget=plan=>plan[6]?riskName(plan):'本季没有符合条件的预算，暂停开仓';
 function planText(z){
  const [tm,p,r,h,c,a,sz]=z.plan;
  const tip=z.first?`用 ${z.first} 至 ${z.last} 的数据，${num(z.eligible)} / ${num(z.tested)} 组符合限制。${z.fallback?'使用回退规则。':''}`:family(mode)==='固定规则'?'固定交易规则。':'使用完整历史事后筛选。';
  const line=sz?`${data.timing[tm]}，要求「${climate(c)}」。${data.pools[p]}，按「${data.methods[r]}」排序，${gateText(a)}。${horizon(h)}。`:'';
  return `<p><b>${z.start} 至 ${z.end}</b> · ${tip}<br>${line}${budget(z.plan)}。</p>`;
 }
 function observation(i,yes,c){
  const row=market.observations[day][i];
  const metric=(key,f=x=>ratio(x,2))=>{const v=row[10+market.terms.indexOf(key)];return v==null?'缺数据':f(v)};
  const limit='涨停占比 '+metric('upRate')+'、跌停占比 '+metric('downRate');
  const above='站上均价 '+metric('vwapBreadth');
  const trend='强股日内涨幅 '+metric('trendMove')+'，炸板率 '+metric('breakRate');
  const extra={3:{moon:'昨封板溢价 '+metric('limitPremium')+'，'+trend,bibabu:'昨首板溢价 '+metric('firstPremium')+'，昨封板跌超 5% 占比 '+metric('limitLoss5')+'，'+limit,laiqu:'强行业超额 '+metric('ySectorEdge')+'，其中昨未涨股上涨占比 '+metric('ySectorSpread')+'，'+above}[id],4:limit+'，'+above,5:'活跃股相对涨幅 '+metric('activeSpread')+'，同刻量能比 '+metric('cashRatio20',v=>v.toFixed(3)),6:trend}[c];
  return `${data.times[i]} 上涨占比 ${ratio(row[0],2)}，市场均涨 ${pct(row[1],2)}${extra?'，'+extra:''}，${yes?'通过':'未通过'}。`;
 }
 function diary(){
  if(!book||!dates.length)return;
  const url=new URL(location.href);
  if(url.searchParams.has('date')||day!==data.days.length-1){url.searchParams.set('date',data.days[day]);history.replaceState(null,'',url)}
  const idx=dates.indexOf(day);
  $('#date').value=day;$('#prev').disabled=idx<1;$('#next').disabled=idx===dates.length-1;
  const [nav,cash,dd,live,paused,status,pick,at,pre,weight,,positions,free]=book.daily[day];
  const [checks,alt,bar]=book.evidence[day],plan=account().quarters[quarter(day)].plan;
  const [tm,p,r,h,c,a,sz]=plan,allowed=data.searches[tm];
  const idea={
   moon:'在资金集中的强股中比较换手和同行表现，追涨前先检查成交与价格偏离。',
   bibabu:'把低位启动和近期强股的接力修复分开识别，检查量价转强后是否值得承担隔夜风险。',
   laiqu:'比较行业相对强弱，观察前期领涨股回落时是否企稳，或能否从弱势中收复关键价位。'
  };
  const off='本季暂停新开仓。';
  const now=account().quarters[quarter(day)],baseIndex=ids.indexOf(id)*4;
  const items=[
   ['理念与战略',idea[id]],
   ['模式',sz?data.forms.slice(baseIndex,baseIndex+(p===3?1:4)).join('、')+'。':off],
   ['择时',sz?allowed.map(v=>data.times[v]).join('、')+' 依次看已完成的五分钟线，锁定当天首个通过条件的候选。':off],
   ['环境判断',sz?climate(c)+'。':off],
   ['择股',sz?data.pools[p]+'，按「'+data.methods[r]+'」排序，'+gateText(a)+'。'+(allowed.length>1?'没有选中才继续看下一时点。':''):off],
   ['买点与仓位',sz?'从下一根开始尝试买入，开价须在信号价上下 1% 内且未触限。'+budget(plan)+'。':off],
   ['卖点',(sz?horizon(h)+'。':'')+'既有持仓沿用开仓日的退出安排，成交量不足时分批卖出。']
  ];
  $('#guideTitle').textContent=people[id]+' · '+data.modes[mode]+' · '+now.start+' 至 '+now.end+' 的七项规则';
  $('#ruleSet').innerHTML=items.map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join('');
  const top=checks.find(v=>v[4])?.[3];
  $('#tickets').innerHTML=data.times.map((t,i)=>{
   const x=checks.find(v=>v[0]===i),card=x?.[3],chosen=x?.[4];
   const label=!sz?'本季暂停':!allowed.includes(i)?'不在计划内':!x?'已有首选':!x[1]?'环境未通过':!card?'没有合格股':stock(card[0]);
   const note=!x?'未扫描':!x[1]?'未进入选股':!card?'入池 0 只':x[2]+' 只入池 · '+(chosen?'选中':'跳过')+' · '+bp(card[4])+' bp';
   return `<div class="${chosen?'chosen':card?'rejected':''}"><small>${t} 收线</small><strong>${label}</strong><span>${note}</span></div>`;
  }).join('');
  const steps=[];
  if(sz){
   steps.push(['择时',data.timing[tm]+'，要求「'+climate(c)+'」。'+checks.map(([i,yes])=>observation(i,yes,c)).join(' ')]);
  }
  const forms=mask=>data.forms.slice(ids.indexOf(id)*4,ids.indexOf(id)*4+4).filter((_,j)=>mask&(1<<j)).join('、');
  const desc=data.pools[p]+'，按「'+data.methods[r]+'」排序，'+gateText(a)+'。';
  const cards=checks.filter(x=>x[3]).map(([i,,,v,y])=>[data.times[i],y?'首选':'低于或等于门槛',v]);
  const rejects=cards.filter(([,y])=>y!=='首选').map(([t,,v])=>`${t} 的 ${stock(v[0])} 净分 ${pct(v[4],4)}，未通过。`).join(' ');
  if(sz)steps.push(['择股',desc+rejects+(top?`选择 ${stock(pick)}，符合${forms(top[1])}，信号时段成交 ${num(top[2])} 万元，涨幅 ${pct(top[3],2)}，净分 ${pct(top[4],4)}。`:'今天没有新买入指令。')]);
  $('#rankBox').hidden=!cards.length;
  if(alt)cards.push([at,'对照第二名',alt]);
  if(cards.length){
   $('#ranks').innerHTML=table(['时点','候选','结果','净分 bp','拟卖出','形态','排序值','同刻历史','当前环境','线性','浅树','首位票','次位票'],cards.map(([t,y,[code,mask,,,pred,e,score,b,v,lin,tree,n,m]])=>[t,stock(code),y,bp(pred),data.sales[e],forms(mask),score.toFixed(6),...[b,v,lin,tree].map(bp),n,m]),cards.findIndex(v=>v[1]==='首选'));
   $('#rankInfo').textContent='历史、环境和个股模型分量均用基点表示，1 bp 等于 0.01 个百分点。排序值只在同一次扫描内比较。净分只检查第一名，通过后当天不再改选。';
  }
  if(top){
   const [base,open,q1,q2]=bar;
   let text=`${at} 尝试买入。参照价 ${(base/100).toFixed(2)} 元，时段开价 ${open?(open/100).toFixed(2)+' 元':'缺失'}，允许偏离 1%。`;
   if([1,6,7].includes(status))text+=`可用现金 ${num(free)} 元，权益预算 ${ratio(weight)}。`;
   if([6,7].includes(status)){
    const lot=pick.startsWith('68')?200:100,need=lot*base/100*1.01*1.00131,available=Math.max(0,free-6);
    const cap=Math.min(Math.floor(q1/10000),Math.floor(q2/10000))*100;
    text+=`最低 ${lot} 股约需 ${num(need)} 元。信号与成交时段的量最多支持 ${num(cap)} 股。`;
    if(!pre)text+=`本笔预算约 ${num(Math.min(available,free*weight))} 元。`;
    if(status===7)text+='按成交均价加费后现金不足。';
    else if(available<need)text+='预留现金后无法买入最低股数。';
    else if(cap>=lot)text+='仓位预算不足。';
   }
   steps.push(['买点',text+'模拟结果为「'+data.states[status]+'」。']);
  }
  steps.push(['仓位',budget(plan)+'。'],['卖点',(top?(h===4?horizon(h)+'。':'')+'本笔计划从'+data.sales[top[5]]+'开始卖出。':'')+'原持仓按各自开仓日规则执行，受跌停和容量限制时顺延。']);
  $('#steps').innerHTML=steps.map(([label,value])=>`<div><b>${label}</b><p>${value}</p></div>`).join('');
$('#fills').innerHTML=events[day].map(([,k,code,side,want,n,price,fee,after,why,owner,z,frac,cause,trigger,deadline,trim])=>{
   const action=['按期退出','亏损退出','达到盈利线','浮盈回落','主动减半','限时未盈利'][cause];
   const more=side?`买入日 ${data.days[owner]} · ${action}${trigger>=0?' · 信号来自 '+stamp(trigger)+' 开始的时段':''} · 原定 ${stamp(deadline)}`:`成交额占买前权益 ${ratio(frac)} · 常规退出 ${stamp(deadline)}`;
   return `<div>${time(k)} <b class="${side?'down':'up'}">${['买入','分批卖出','清仓'][why]}</b> ${stock(code)} · ${num(n)} 股 × ${price.toFixed(3)} 元 · 费用及滑点 ${num(fee)} 元<br><small>${more}</small></div>`;
  }).join('')||'当日无模拟成交。';
  $('#positions').innerHTML=`<b>日末权益 ${num(nav)} 元</b> · 现金 ${num(cash)} 元 · 周内最深回撤 ${pct(dd,2)}${paused?' · 本周已暂停新买':''}<br>${positions.length?positions.map(([,c,n,v])=>stock(c)+' · '+num(n)+' 股 · '+ratio(v/nav)).join('<br>'):'日末空仓'}`;
const lot=parts[key()].parts.find(x=>x[0]===day);
  $('#deal').innerHTML=lot?`<details><summary>回看本笔盈亏 · ${num(lot[7])} 元</summary><p>以下结果仅供事后复盘。${lot[1]?'下一有成交的开盘日为 '+lot[1]:'期末仍未见下一次开盘'}，${lot[2]?'清仓于 '+lot[2]:'按期末持仓市值估算'}。</p><p>${legs.map((t,i)=>t+' '+num(lot[i+3])+' 元').join(' · ')}</p></details>`:'';
 }
 function matches(i,k){
  const d=book.daily[i],bought=d[5]===1,t=data.times.indexOf(d[7]);
  const checks=book.evidence[i][0],reject=checks.some(z=>z[3]&&!z[4]);
  return k==='rejected'&&reject||k==='next'&&reject&&d[6]||k==='blocked'&&checks.length&&!checks.some(z=>z[1])||k==='all'||k==='trade'&&bought||k==='signal'&&d[6]||k==='sell'&&events[i].some(x=>x[3]===1)||k==='skip'&&d[6]&&!bought||bought&&['am','first','late'].indexOf(k)===t;
 }
 function prepare(reset){
  if(!book)return;
  const allDays=data.days.map((_,i)=>i),prior=$('#filter').value;
  if(reset){
   events=allDays.map(()=>[]);
   for(const row of book.orders)events[row[0]].push(row);
   const possible=Object.keys(filters).filter(f=>allDays.some(i=>matches(i,f)));
   $('#filter').innerHTML=possible.map(f=>option(f,filters[f])).join('');
   $('#filter').value=possible.includes(prior)&&matches(day,prior)?prior:'all';
  }
  dates=allDays.filter(i=>matches(i,$('#filter').value));
  if(!dates.includes(day))day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');
  diary();
 }
 async function show(){
  const turn=++token;book=null;
  const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();chart();list();stress();hold();sweep();pairing();profit();
  const a=account();
  $('#plans').innerHTML=a.quarters.map(planText).join('');
  $('#csv').href='./'+key()+'.csv';
  $('#freq').textContent=`有 ${a.signals} 天产生下单候选，模拟开仓 ${a.entries} 次。`;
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
  $('#gate').onchange=pairing;const changeWeek=()=>{const url=new URL(location.href);url.searchParams.set('adjust',$('#adjust').value);url.searchParams.set('wk',Number($('#wk').value)+1);history.replaceState(null,'',url);hold()};
  $('#adjust').onchange=changeWeek;$('#wk').oninput=changeWeek;
  $('#budgets').onclick=e=>{if(e.target.dataset.week!=null){$('#wk').value=e.target.dataset.week;changeWeek()}};
  $('#caseNotes').onclick=e=>{if(e.target.dataset.case){$('#wk').value=e.target.dataset.case;changeWeek();$('#budgets').scrollIntoView({block:'center'})}};
  $('#size').oninput=sweep;$('#riskFamily').onchange=sweep;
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
   if(x.unit){unit=x.unit;profit()}
   if(x.retry!==undefined)show();
  });
 }
 async function start(){
  try{
   [data,names,market,parts,skip,reliability,friction,adapt]=await Promise.all(['report','../stable/names','market','parts','skip','reliability','friction','adapt'].map(load));
   $('#gate').innerHTML=Object.keys(skip.models[id].accounts).map(k=>option(k,data.modes[k])).join('');
   $('#gate').value='positive';
   $('#adjust').innerHTML=Object.entries(adapt.modes).map(([a,b])=>option(a,b)).join('');
   $('#riskFamily').innerHTML=Object.keys(model().budget).map(k=>option(k,data.modes[k])).join('');
   if(Object.hasOwn(adapt.modes,q.get('adjust')))$('#adjust').value=q.get('adjust');
   if(Number(q.get('wk'))>=1&&Number(q.get('wk'))<=52)$('#wk').value=Number(q.get('wk'))-1;
   if(Object.hasOwn(data.modes,q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,t])=>`<optgroup label="${g}">${t.map(k=>option(k,data.modes[k])).join('')}</optgroup>`).join('');
   $('#group').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(g=>option(g,g)).join('');
   $('#guideBtn').onclick=()=>{$('#guide').open=true};
   if(location.hash==='#guide')$('#guide').open=true;
   const initial=data.days.indexOf(q.get('date'));if(initial>=0)day=initial;
   bind();await show();$('#notice').hidden=true;$('#body').hidden=false;
   if(['#guide','#day','#trend','#pnl','#same','#hold','#sweep','#stress','#all'].includes(location.hash))$(location.hash).scrollIntoView();
  }catch{$('#notice').innerHTML='页面数据未完整加载。 <button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
