'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],q=new URL(location.href).searchParams;
 const people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people),cache=new Map();
 const cases={normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'双晚且滑点翻倍',capacity:'单根成交容量减半',reserve:'按涨停价预留现金'};
 const cmp={recheck:'换码后重训',base:'上轮原账户',stock:'只调整选股',money:'只调整资金',original:'原排序逐季卖出',backup:'双参照改选',risk:'逐季联选'};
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
 let data,checks,rules,rebuilt,rebuiltNames,book,tags,events=[],id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='risk',axis='nav',ref='',week=155,day=722,dates=[],counter=0;
 const a=(t=mode,k=id)=>data.models[k].accounts[t],s=()=>a().stats,category=t=>Object.keys(data.groups).find(k=>data.groups[k].includes(t));
 const label=t=>data.modes[t],tagKey=()=>id+'-'+mode,pass=s=>s.ret>=.018&&s.dd>=-.03,scenario=t=>t==='normal'?s():a().scenario[t];
 const filterNames={buy17:'换码后开仓变化日',pick17:'换码后候选变化日',changed:'早盘换股或放弃',switch:'换股日',veto:'放弃原股日',primary:'全部早盘候选日',trim:'主动减仓日',early:'提前退出日',late:'触发后未能提前卖出',open:'开仓日',extra:'旧仓未清时新买',supp:'补选成交日',multi:'日末持有多只',skip:'有买点但没成交',sell:'卖出日',all:'全部交易日'};
 const isAfter=()=>category(mode)==='事后筛选';
 const compact=matchMedia('(max-width:690px)');
const revision=()=>rebuilt?.[id]?.[mode];
 function checkPanel(){
  const r=revision(),el=$('#recheck');
  const url='https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/industry/recheck/method.md';
  const link=`<a class="link" target="_blank" rel="noopener" href="${url}">查看核对过程 ↗</a>`;
  if(!r){
   el.innerHTML=`<div class="flex"><strong>行业换码复验</strong>${link}</div><p>${rebuilt?'当前方案未复验。已重跑每套系统的 11 个早盘方案。':'复验数据未能载入，请刷新后重试。'}${rebuilt?'<button class="link" data-show="risk">查看逐季联选 →</button>':''}</p>`;
   return;
  }
  const z=r.stats;
  el.innerHTML=`<div class="flex"><strong>行业换码后重新训练</strong>${link}</div><div class="figures17">
    <div>复验周均收益 ${val(z.ret)}</div><div>复验周均回撤 ${val(z.dd)}</div>
    <div>五种最低周均 ${val(r.minimum)}</div><div>全程最大回撤 ${val(z.mdd,2)}</div>
   </div><p>补入换码前的行业记录，固定每季度交易规则，重训股票排序。与原快照相比，有 ${r.pickChanges} 天候选不同，${r.buyChanges} 天开仓股票不同或有一方未开仓。</p>
   <div class="flex"><button class="link" id="curve17">在图中对照</button><button class="link" id="days17" disabled>查看开仓变化 →</button></div>`;
  $('#curve17').onclick=()=>{ref='recheck';$('#ref').value=ref;plot();$('#chart14').scrollIntoView({block:'center'})};
  $('#days17').onclick=()=>{$('#filter').value='buy17';filters(false);$('#book').scrollIntoView({block:'start'})};
 }
 function compare17(){
  const z=revision(),block=$('#pick17');
  block.hidden=!z;
  if(!z){block.textContent='';return}
  const stock=c=>c?esc(rebuiltNames[c])+' '+esc(c):'无';
  const old=book.daily[day],entered=old[5]===1?old[6]:'';
  const same=z.picks[day]===old[6]&&z.buys[day]===entered;
  block.innerHTML=`<strong>换码复验 · ${same?'候选与开仓股票一致':'当日有变化'}</strong><p>重训后候选为${z.picks[day]?stock(z.picks[day]):'空'}，${z.buys[day]?'模拟开仓 '+stock(z.buys[day]):'未开仓'}。下方交割与持仓沿用原快照。</p>`;
 }
 function header(){
  const record=checks.accounts[tagKey()];
  const r=s(),study=category(mode);
  document.documentElement.dataset.who=id;document.title=people[id]+' · 行业选股与仓位';
  all('.brand,.back').forEach(x=>x.href='../../?who='+id);
  $('#rescan').href='../trim/?id='+id;$('#execution').href='../execution/?id='+id;$('#rules').href='../selection/?id='+id;
  $('#stable').href='../stable/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(k=>{
   const t=a(mode,k).stats;return `<button data-id="${k}" aria-pressed="${k===id}"><span class="identity"><b>${people[k]}</b><small>${t.count} 笔清仓 · 周均回撤 ${pct(t.dd,2)}</small></span><span class="preview"><small>周均收益</small>${val(t.ret)}</span></button>`;
  }).join('');
  const hint={
    original:'冻结上一轮原排序和卖法，不添加行业门槛。',
    leaders:'优先看行业强度所在的四分位，再按个股原排序选择。只在原本有早盘候选的日期重排。',
    confirm:'只保留龙头与容量参照均有报价、未同时破昨低且至少一只守住均价和昨收 99.5% 的候选。',
    backup:'原首选未获双参照确认时，在相同形态和流动性范围内改选。全部不合格就放弃。',
    strong:'原首选的同行上涨比例须至少 50%，同行均涨不低于市场，否则改选。',
    relative:'原排序和行业内相对收益分各占一半，重新选第一名。',
    core:'将来去由心项目的昨日量价、行业与双参照条件用于三组早盘候选。严格筛选后样本可能很少。',
    choose:'每季仅用季前数据比较换股或跳过的方案，沿用原预算与卖法。',
    strict:'换股方案训练时的五种成交收益均须改善超过 0.1 个百分点，全程最深回撤不能加大。',
    size:'保留原分档仓位，按季度选择行业筛选与改选条件。',
    mixed:'保留原盘中补选，只对早盘名单逐季调整行业门槛。',
    money:'不改变可用候选，每季只选资金比例和周内停买线。',
    risk:'每季用此前最多 360 个交易日，联合选择行业条件、仓位比例和周内停买线。',
    safe:'在训练中额外要求全程回撤不超过 18%，早盘最多用原预算的 85%。',
    frozen:'2023 年末确定行业与资金参数，之后不变。买卖时机沿用各季原方案。',
    budget:'原分档账户再按季度选择行业与资金规则。',
    port:'早盘重选与盘中补选分别分配资金，保留原补选股票。'};
  const warn=isAfter()?'基于全段历史筛选，存在过拟合风险。'+(mode==='corrected'?'仅删除已核实的失效早盘候选，旧账户可在图中对照。':`逐季联选的周均收益为 ${pct(a("risk").stats.ret)}，周均回撤为 ${pct(a("risk").stats.dd,2)}。`):hint[mode];
  $('#source').textContent=({moon:'乌江望月项目关注同组强股和相对强弱。这里只能用申万二级行业及首根成交做近似。',bibabu:'比巴卜作手项目看重题材内换手和晋级。行业不能完整代表题材，本试验只使用首根及此前行情。',laiqu:'来去由心项目从昨日强行业筛选量价合格股，另看龙头和容量核心。本页以 09:35 观察代替原项目 10:05 以后的确认，两个参照的选择也采用代理。'})[id]+' 行业和模型得分均为研究口径，卖点沿用开仓季度约定。';

  $('#context').textContent=study+' · '+warn;$('#context').classList.toggle('warn',isAfter());
  $('#title').textContent=people[id]+' · '+label(mode);
  $('#note').textContent=`${pass(r)?'原快照达到两项数值门槛':'原快照未同时达到两项门槛'}。目标为周均收益至少 1.8%，周均回撤不低于 −3%。`;
  const metrics=[['周均收益',val(r.ret),r.hits+' 周收益达到 1.8%'],['周均回撤',val(r.dd),r.breaches+' 周回撤超过 3%'],['全程最大回撤',val(r.mdd,2),'最差周内回撤 '+pct(r.worst,2)],['换股 / 放弃原股','<b>'+record.replaced+' / '+record.omitted+'</b>',record.entryChanged+' 天开仓有变化']];
  const floor=Math.min(r.ret,...['buy','sell','both','reset'].map(t=>a().scenario[t].ret));
  $('#note').textContent+=' 五种主要条件最低周均 '+pct(floor)+'，买卖均晚十分钟为 '+pct(a().scenario.ten.ret)+'。';
  $('#metrics').innerHTML=metrics.map(([key,x,z])=>`<div><span>${key}</span>${x}<small>${z}</small></div>`).join('');
  checkPanel();
  const list=Object.keys(cmp).filter(k=>k!=='recheck'&&(k!==mode||k==='money'));
  if(revision())list.push('recheck');
  $('#ref').innerHTML=list.map(k=>option(k,cmp[k])).join('');ref=list[0];$('#ref').value=ref;
  const z=checks.accounts[tagKey()];
  $('#years').innerHTML=Object.entries(z.annual).map(([key,r],j)=>{
    const weeks=a().weekly.slice(j*52,(j+1)*52),dd=weeks.reduce((s,e)=>s+e[1],0)/weeks.length;
    return `<div class="flex"><span>${key}</span>${val(r)}<span>${pct(dd,2)}</span></div>`;
  }).join('');
  $('#minus').textContent='剔除收益最高的五周后，周均 '+pct(z.minusFive)+'。周均收益的 95% 区间为 '+z.ci95.map(x=>pct(x,2)).join(' 至 ')+'。';
  $('#earlier').textContent='每年 52 周，含空仓和休市周。95% 区间按四周分块重复抽样 2 万次，未校正多次筛选。';
  $('#delta16').innerHTML=`<div class="flex"><h3>相对上轮的季度收益变化</h3><span>${z.qUp} 季提高 · ${z.qDown} 季下降 · ${z.qFlat} 季持平</span></div><div class="heat16">${z.quarters.map(row=>`<div><small>${row.quarter}</small>${val(row.deltaTotal,1).replace("%","")}</div>`).join('')}</div><p>当季复合收益之差，单位为百分点。净值图切换对照时，这里始终与上轮原账户比较。</p>`;
 }

 const total=weeklies=>{let n=1;return weeklies.map(w=>axis==='nav'?(n*=1+w[0]):100*w[1])};
 function plot(){
  const b=ref==='recheck'?revision():['base','stock','money'].includes(ref)?a()[ref]:a(ref),main=total(a().weekly),side=total(b.weekly);
  const diff=ref==='base'?checks.accounts[tagKey()]:null,gap=s().ret-b.stats.ret;
  $('#paired').textContent=(ref==='recheck'?'原快照':'当前方案')+'相对「'+(ref==='base'?a().oldName:cmp[ref])+'」，周均收益变化 '+pp(gap)+' 个百分点，周均回撤变化 '+pp(s().dd-b.stats.dd)+' 个百分点。'+(diff?'收益变化的配对 95% 区间为 '+diff.delta95.map(pp).join(' 至 ')+' 个百分点。':'')+'回撤变化为正表示收窄。';
  $('#legend14').innerHTML='<span>原快照</span><span>'+esc(ref==='base'?a().oldName:cmp[ref])+'</span>';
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
  $('#matrix').innerHTML=table(['成交条件','周均收益','周均回撤','全程回撤','清仓','回撤超 3% 周数','数值达标'],rows.map(([k,title])=>{
    const z=scenario(k);return [title,val(z.ret),pct(z.dd),pct(z.mdd,2),z.count,z.breaches,pass(z)?'是':'否'];
  }));
  const z=checks.accounts[tagKey()];
  $('#difference').textContent=`对比上轮「${a().oldName}」，早盘候选变化 ${z.changed} 天，实际开仓代码或时间变化 ${z.entryChanged} 天。`;
  $('#offTable').innerHTML=table(['对照账户','周均收益','周均回撤','全程最大回撤','平仓笔数','日末平均仓位','回撤超 3% 周数'],['base','stock','money','current'].map(k=>{
   const t=k==='current'?s():a()[k].stats;
   return [k==='current'?'本轮方案':cmp[k],val(t.ret),pct(t.dd),pct(t.mdd,2),t.count,wt(t.exposure),k==='base'?z.base.breaches:t.breaches];
  }),3);
  const {initial:g,risk:h,final:f}=data.models[id].search;
  $('#sample').textContent=`${people[id]}共 ${tags.length} 个账户。选择方案名称查看详情。`;
  $('#selection').textContent=`只调选股 ${money(g.n)} 组，再调仓位 ${money(h.n)} 组，行业分档 ${money(f.n)} 组。共 ${money(g.allJoint+h.allJoint+f.allJoint)} 组在五种条件下均达到两项门槛且分别平仓至少 72 笔。不同参数可能产生相同交易。`;
  const tab=$('#category').value,v=tab==='all'?tags:data.groups[tab];
  $('#list').innerHTML=table(['切换方案','周均收益','周均回撤','全程回撤','五种最低收益','五种最深周均回撤','达标情境','平仓'],v.map(t=>{
   const r=a(t).stats,u=checks.accounts[id+'-'+t];return [`<button data-show="${t}">${label(t)} ↗</button>`,val(r.ret),pct(r.dd),pct(r.mdd,2),val(u.minimum),pct(u.minimumDD),u.metCount+' / 5',r.count];
  }),v.indexOf(mode));
  $('#audit').textContent=`三套系统共 ${tags.length*ids.length} 个账户。当前账户有 ${a().imputed} 笔模拟成交使用估算金额。原快照剔除两条失效早盘候选。换码复验另行补入七条早盘候选，重新训练排序，保留原始交割记录。`;
  $('#links').innerHTML=[['recheck/fixed.json','换码后 33 个账户'],['recheck/universe.json','候选池变化'],[tagKey()+'.json','逐日明细'],['report.json','全部账户'],[id+'-search.json','参数筛选'],['paired.json','配对检验'],['sector.json','行业口径'],['core.json','双参照口径'],['coverage.json','换码修正'],['training.json','训练截点'],['ledger.json','独立账本'],['signals.json','卖点核对']].map(([file,title])=>`<a class="link" href="./${file}" download>${title} ↓</a>`).join('')+'<a class="link" href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/industry/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
 }
 function selection(q){
  const [type,g,r]=q.filter,[m,l]=q.risk;
  return (type?rules.gates[g]+'。':'')+rules.kinds[type]+(type>1?'，按「'+rules.scores[r]+'」排序':'')+'。早盘使用原预算的 '+m+'%'+(q.varGate?'，未满足「'+rules.gates[q.varGate]+'」改为 '+q.alternative+'%':'')+(q.add?'，补选用原预算的 '+l+'%':'')+'。单次预算上限为账户权益的 95%，周内回撤达 '+wt(q.pause)+' 后停止新开仓。';
 }
 function comparePicks(q){
  const [x,y,late,old,n,pass,items,scale,fix]=book.compare[day],display=c=>c?name(c):'空缺';
  const ratio=v=>v==null?'—':wt(v),num=v=>v==null?'—':pct(v,2);
  const ttl=!x?(late?'盘中也无补选':'无早盘候选'):late?'沿用补选':fix?(y?'行业修正后改选':'剔除失效原股'):y===x?'保留原股':y?'改选':'放弃原股';
  const outcome=x?`<div class="match16"><div><small>上轮 · ${data.states[old]}</small><strong>${display(x)}</strong></div><b>→</b><div><small>本轮 · ${data.states[book.daily[day][5]]}</small><strong>${display(y)}</strong></div></div>`:'';
  const keepFirst=[2,5].includes(q.filter[0])&&x===y;
  const message=fix?'补入换码前的行业记录后，原股不再符合当天的形态条件，已从候选池剔除。':late&&!x?'原方案没有选出盘中候选，本轮不新增股票。':late?'原方案在早盘没有首选，沿用原来的盘中补选。':x?`${rules.gates[q.filter[1]]}。${n} 只符合形态和金额要求，其中 ${pass} 只通过本轮行业条件。${keepFirst?'原股通过，未启动改选。':q.filter[0]>1?'按「'+rules.scores[q.filter[2]]+'」比较。':''}`:'仅在原账户已有早盘候选时才比较行业条件。';
  const grid=items.length?table(['股票 · 行业','筛选','备选排名','同行上涨','均涨超市场','强股占比','成交额倍数','站上均价','双参照'],items.map(([code,sector,count,br,ex,strong,lift,vwap,edge,ld,cp,confirm,cash,accepted,rank])=>[name(code)+'<small>'+esc(sector)+' · '+count+' 只同行</small>',fix&&code===x?'失效':accepted?'通过':'未过',rank||'—',ratio(br),num(ex),ratio(strong),lift==null?'—':lift.toFixed(2),ratio(vwap),confirm?'通过':'未过']),items.findIndex(row=>row[0]===y)):'';
  $('#choice').innerHTML=`<div class="split"><strong>${ttl}</strong><span>${y?"计划按原预算的 "+scale+"% 计算":"不下单"}</span></div>${outcome}<p>${message}</p>`+(grid?`<div class="scroll" tabindex="0" aria-label="原首选及备选对照">${grid}</div><p class="muted">仅展示原股、本轮首选及通过初筛的前两名。强股涨幅至少 2%，成交额倍数按近 20 日首根成交额计算。表中早盘同行统计排除目标股。</p>`:'');
 }

 function explain(q){
  const [loss,gain,action,trail,begin,confirm,cut,scope]=q.point;
  const bps=n=>+(n/100).toFixed(2)+'%', age=n=>{
   if(!n)return '入场日收盘';
   const j=(n-1)%48,minutes=575+j*5+(j>=24?90:0);
   return 'T+'+(Math.floor((n-1)/48)+1)+' '+String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');
  };
  const override=q.times.some(Boolean)?'本期卖出时间优先于原方案。早盘按'+q.schedule[0]+'，补选按'+q.schedule[1]+'。':'';
  if(!loss&&!gain&&!cut)return override+'不提前卖出。';
  const rules=[];
  if(loss)rules.push((confirm>1?'连续 '+confirm+' 根收线':'收线')+'亏损达到 '+bps(loss)+' 时全卖');
  if(action!==3&&gain)rules.push('首次收线浮盈达到 '+bps(gain)+(action===1?' 时全卖':' 时减半'));
  if(trail)rules.push('自入场日收盘起的最高收线浮盈曾达到 '+bps(gain)+'，从高点回落 '+trail/100+' 个百分点时全卖');
  if(cut)rules.push(age(cut)+' 起不盈利即全卖');
  return override+['所有持仓','只对空仓时买入的持仓','只对已有仓位时新买的持仓'][scope]+'从 '+age(begin)+' 起判断。'+rules.join('，')+'。收线确认后从下一时段起尝试卖出。';
 }

 const name=c=>c?esc(book.names[c])+' '+c:'无候选';
 function diary(){
  if(!book)return;
  const at=dates.indexOf(day),day0=data.days[day],quarter=a().quarters.find(e=>day0>=e.start&&day0<=e.end);
  $('#date').value=day;$('#prev').disabled=at<1;$('#next').disabled=at>=dates.length-1;
  const [nav,cash,dd,live,locked,state,pick,when,pre,budget,late,positions,available,fields]=book.daily[day];
  const branch=late?'盘中补选':'早盘选股';
  const total=positions.reduce((n,p)=>n+p[3],0);
  let signal=state===11?'本季度暂停选股。':'本日没有符合条件的首选。';
  if(pick){
   const [time,labels,width,avg,price,open]=fields;
   signal=`${time} 选入「${esc(labels.join('、'))}」，市场上涨占比 ${wt(width)}，均涨 ${pct(avg,2)}。`;
   if(when)signal+=`${when} 前持有 ${pre} 只，现金 ${money(available)} 元，预算 ${wt(budget)}。参照价 ${price.toFixed(2)} 元，本根开价 ${open>0?open.toFixed(2)+' 元':'缺失'}。`;
  }
  const blocks=positions.map(([slot,c,n,value])=>`<div><span>${slot+1} · ${name(c)}</span><strong>${wt(value/nav)}</strong><small>${money(n)} 股 · ${money(value)} 元</small></div>`);
  blocks.push(`<div><span>现金</span><strong>${wt(cash/nav)}</strong><small>${money(cash)} 元</small></div>`);
  const strip=[...positions.map(row=>row[3]),cash];let x=0;
  const bar=strip.map((v,i)=>{const left=x;x+=v/nav*1000;return `<rect class="fill${i===positions.length?3:i}" x="${left}" y="0" width="${v/nav*1000}" height="10"/>`}).join('');
  comparePicks(quarter);compare17();
  $('#daily').innerHTML=`<div class="split"><strong>${branch} · ${name(pick)}</strong><span>${data.states[state]}</span></div><p>${signal}</p>
  <div class="events">${events[day].length?events[day].join(''):'当日无模拟成交。'}</div>
  <div class="split"><h3>日末持仓 · ${live} 只</h3><span>权益 ${money(nav)} 元</span></div>
  <svg class="strip" preserveAspectRatio="none" viewBox="0 0 1000 10" role="img" aria-label="总持仓比例 ${wt(total/nav)}">${bar}</svg>
  <div class="positions">${blocks.join('')}</div>
  <p class="muted">截至当日，周内最大回撤 ${pct(dd,2)}。${locked?'本周已停止新开仓。':''}股数按复权折算，模拟权益含未平仓市值。</p>`;
  $('#plan').innerHTML='<p class="exit15">'+esc(selection(quarter))+'</p><p>'+esc(explain(quarter))+'</p>'+`<p>原方案 · 最多持有 ${quarter.limit} 只 · ${esc(quarter.description)}</p>`+(quarter.add?`<p>仅在原账户 09:35 无候选时补选，行业筛掉原股后不再补选 · ${esc(quarter.add)}</p>`:'');
 }
 function filters(reset){
  if(!book)return;
  if(reset){
   events=data.days.map(()=>[]);
   for(const t of book.trades){
    events[t.day].push(`<div>${t.entry.slice(-5)} <b class="up">买入</b> ${name(t.code)} · ${money(t.n)} 股 × ${t.px.toFixed(3)} 元 · 成交额占买入前权益 ${wt(t.weight)}${t.extra?' · 已有其他持仓':''}${t.plan?' · 常规退出 '+t.plan:''}</div>`);
    t.legs.forEach(([time,n,p,fee,cause,trigger,deadline,trim],j)=>{
     const i=data.days.indexOf(time.slice(0,10));
     const early=trigger&&!trim&&(deadline==='样本期后'||time<deadline),exit=['按期退出','亏损触发','达到盈利线','浮盈回落','主动减仓','限时未盈利'][cause];
     const extra=trigger?` · ${trigger} 收线触发 · 原定 ${deadline}`:'';
     events[i].push(`<div>${time.slice(-5)} <b class="down" ${trim?'data-trim':early?'data-early':trigger?'data-late':''}>卖出 · ${exit}${trigger&&!trim&&!early?'（已到或超过原期限）':''}</b> ${name(t.code)} · ${money(n)} 股 × ${p.toFixed(3)} 元 · 买入 ${t.entry}${extra}${t.closed&&j===t.legs.length-1?' · 清仓后该笔盈亏 '+money(t.net)+' 元':trim?' · 减仓成交':' · 分批退出'}</div>`);
    });
   }
   events.forEach(list=>list.sort((a,b)=>a.slice(5,10).localeCompare(b.slice(5,10))||(Number(b.includes('class="up"'))-Number(a.includes('class="up"')))));
  }
  const matches=(f,i)=>{const r=book.daily[i],buy=r[5]===1;
   const [x,y,late]=book.compare[i];return (f==='buy17'&&revision()&&revision().buys[i]!== (buy?r[6]:''))||(f==='pick17'&&revision()&&revision().picks[i]!==r[6])||f==='all'||(f==='changed'&&x!==y)||(f==='primary'&&x&&!late)||(f==='switch'&&x&&y&&x!==y)||(f==='veto'&&x&&!y)||(f==='trim'&&events[i].some(x=>x.includes('data-trim')))||(f==='late'&&events[i].some(x=>x.includes('data-late')))||(f==='early'&&events[i].some(x=>x.includes('data-early')))||(f==='multi'&&r[3]>1)||(f==='extra'&&buy&&r[8]>0)||(f==='supp'&&buy&&r[10])||(f==='open'&&buy)||(f==='skip'&&r[7]&&!buy)||(f==='sell'&&events[i].some(s=>s.includes('卖出')))};
  const d=data.days.map((_,i)=>i);
  if(reset){
   const available=Object.keys(filterNames).filter(f=>d.some(i=>matches(f,i)));
   if($('#days17'))$('#days17').disabled=!available.includes('buy17');
   $('#filter').innerHTML=available.map(f=>option(f,filterNames[f])).join('');
   $('#filter').value=['switch','changed','primary','open','all'].find(f=>available.includes(f));
  }
  dates=d.filter(i=>matches($('#filter').value,i));day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');diary();
 }
 async function refresh(){
  const token=++counter;book=null;const key=tagKey();
  const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();plot();results();
  $('#csv').href='./'+key+'-fills.csv';
  $('#freq').textContent=`${a().signals} 个有候选的交易日，模拟开仓 ${a().entries} 次。可按换股、放弃或成交情况筛选。`;
  $('#choice').textContent='';$('#pick17').hidden=true;
  $('#quarters').innerHTML=a().quarters.map(z=>{
   const when=z.cutoffRank?'行业选参截至 '+z.cutoffRank+' · '+z.eligibleRank+' / '+z.testedRank+' 组可选':isAfter()?'全期事后筛选':'固定选股条件';
   return `<p><b>${z.start} — ${z.end} · ${when}</b>${esc(selection(z))}${z.fallbackRank?' 训练期没有组合符合限制，回退至原排序与原预算的 55%。':''}<br>${esc(explain(z))}<br>原方案 · 最多持有 ${z.limit} 只 · ${esc(z.description)}${z.add?'<br>补选 · '+esc(z.add):''}</p>`;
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
   if(t.mode||t.show){mode=t.mode||t.show;refresh();if(t.show)$('#people').scrollIntoView()}
   if(t.axis){axis=t.axis;all('[data-axis]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.axis===axis));plot()}
   if(t.retry!==undefined)refresh();
  });
 }
 async function start(){
  try{
   const [primary,review]=await Promise.all([
    Promise.all(['report','paired','screen'].map(load)),
    Promise.all(['recheck/fixed','recheck/names'].map(load)).catch(()=>[null,null])
   ]);
   [data,checks,rules]=primary;[rebuilt,rebuiltNames]=review;
   tags=Object.keys(data.modes);if(tags.includes(q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,ts])=>`<optgroup label="${g}">${ts.map(t=>option(t,label(t))).join('')}</optgroup>`).join('');
   $('#category').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(k=>option(k,k)).join('');
   await refresh();bind();$('#page').hidden=false;$('#notice').hidden=true;
  }catch{$('#notice').innerHTML='页面数据未完整加载。<button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
