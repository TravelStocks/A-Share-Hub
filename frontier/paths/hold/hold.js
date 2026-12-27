'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const q=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const cases={strict:'均价也限制在 1% 内',normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'都晚 5 分钟且滑点翻倍',capacity:'成交容量减半',reserve:'按涨停价预留现金'};
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pct=(v,n=3)=>(v>0?'+':'')+(v*100).toFixed(n)+'%',ratio=(v,n=1)=>(100*v).toFixed(n)+'%';
 const num=x=>(Math.abs(x)<.005?0:x).toLocaleString('zh-CN',{maximumFractionDigits:2});
 const option=(k,n)=>`<option value="${k}">${esc(n)}</option>`;
 const val=(v,n=3)=>`<b class="${v>0?'up':v<0?'down':''}">${pct(v,n)}</b>`;
 const table=(cols,rows,focus=-1)=>`<table><thead><tr>${cols.map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${rows.map((row,i)=>`<tr class="${i===focus?'active':''}">${row.map((v,j)=>j?`<td>${v}</td>`:`<th scope="row">${v}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
 const cache=new Map();
 const packed=n=>['../relay/market','report','parts'].includes(n)||n.startsWith('book-')||n.startsWith('walk-');
 const file=n=>'./'+n+'.json'+(packed(n)?'.gz':'');
 function load(name){
  if(!cache.has(name))cache.set(name,fetch(file(name),{cache:'default',signal:AbortSignal.timeout(50000)}).then(async r=>{
   if(!r.ok)throw Error(String(r.status));
   if(!packed(name))return r.json();
   const b=await r.arrayBuffer();
   if(new Uint8Array(b)[0]!==31)return JSON.parse(new TextDecoder().decode(b));
   return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
  }).catch(e=>{cache.delete(name);throw e}));
  return cache.get(name);
 }
 function theme(t){document.documentElement.dataset.theme=t==='dark'?'dark':'light';$('meta[name=theme-color]').content=t==='dark'?'#141b1e':'#f8f7f3'}
 try{
  theme(localStorage.getItem('ashare-hub:theme'));
  if(self!==top){document.documentElement.classList.add('embedded');const outer=parent.document.documentElement,mirror=()=>theme(outer.dataset.theme);mirror();new MutationObserver(mirror).observe(outer,{attributes:true,attributeFilter:['data-theme']})}
 }catch{}
 addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue)});
 let data,names,market,book,parts,matched,calib,correction,scan=0,unit="meanBp",id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='walk',week=155,axis='nav',day=722,dates=[],events=[],token=0;
 const account=(tag=mode,who=id)=>data.models[who].accounts[tag],key=()=>id+'-'+mode;
 const stock=c=>c?esc(names[c]||'')+' '+esc(c):'无候选';
 const target=z=>z.ret>=.018&&z.dd>=-.03;
const time=k=>{const n=570+5*k+(k>=24?90:0);return String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')};
 const stamp=k=>k<0?'—':k>=48*data.days.length?'样本期后':data.days[Math.floor(k/48)]+' '+time(k%48);
 const quarter=d=>(+data.days[d].slice(0,4)-2024)*4+Math.floor((+data.days[d].slice(5,7)-1)/3);
 const riskName=([,,,,,,s,b,z])=>`按下单前权益的 ${s}% 预留，至多持有 ${z} 只，周内回撤达 ${b/100}% 后暂停新买`;
 const fixedTime=v=>({walk:'逐季综合',fixed:'固定规则',base:'上轮原规则',overlay:'同时调整'})[v]||data.modes[v];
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
 const groupName=(p,k=id)=>data.pools[ids.indexOf(k)][p];
 const groupDetail=p=>{
  const name=groupName(p);
  const detail=[
   ['','','','昨收涨停，前日收盘未涨停','连续至少两天收盘涨停','昨日最高触板但收盘未封','昨收封住，前半小时触板，至少 32 根收在板上，前根封住后下探的时段至多一次','昨收封住，午后才触板或至少一个时段前根封住而本根下探','离高点至少 1%，离低点反弹至少 0.5%，收阳且不低于当日均价','越过此前最多三根的最高价，收阳且不低于均价，首根对照开盘价'],
   ['','','','昨收涨停且前日未封','连续收盘涨停','昨触板但收盘未封','昨首板，非一字，十日涨幅低于 30%','昨日收板但午后才触板或至少一次前根封住后下探','日内低点触及或低于昨收，本根收阳翻红且不低于均价','收阳站稳均价，越过此前最多三根高点，本根量比大于 1.05，首根对照开盘价与昨日每根均量'],
   ['','','','至少一只昨日收板同行今天分时有效','昨天至少两只其他同行收涨停','昨日未触板的同业候选','昨日收板同行当前平均涨幅为正','昨日收板同行当前平均涨幅为负','离高点至少 1%，反弹至少 0.5%，收阳且不低于均价','至少半数同行上涨，至少半数同行不低于均价，至少两只涨幅达 2%']
  ][ids.indexOf(id)][p];
  return name+(detail?'（'+detail+'）':'')+'，单根成交至少 '+(p===1?'800':p===2?'2,000':'300')+' 万元';
 };
 function observation(i,yes,c){
  const row=market.observations[day][i];
  const metric=(key,f=x=>ratio(x,2))=>{const v=row[10+market.terms.indexOf(key)];return v==null?'缺数据':f(v)};
  const limit='涨停占比 '+metric('upRate')+'、跌停占比 '+metric('downRate');
  const above='站上均价 '+metric('vwapBreadth');
  const trend='强股日内涨幅 '+metric('trendMove')+'，炸板率 '+metric('breakRate');
  const extra={3:{moon:'昨封板溢价 '+metric('limitPremium')+'，'+trend,bibabu:'昨首板溢价 '+metric('firstPremium')+'，昨封板跌超 5% 占比 '+metric('limitLoss5')+'，'+limit,laiqu:'强行业超额 '+metric('ySectorEdge')+'，其中昨未涨股上涨占比 '+metric('ySectorSpread')+'，'+above}[id],4:limit+'，'+above,5:'活跃股相对涨幅 '+metric('activeSpread')+'，同刻量能比 '+metric('cashRatio20',v=>v.toFixed(3)),6:trend}[c];
  return `${data.times[i]} 上涨占比 ${ratio(row[0],2)}，市场平均涨跌幅 ${pct(row[1],2)}${extra?'，'+extra:''}，${yes?'通过':'未通过'}。`;
 }

 const prob=x=>x==null?"—":ratio(x,2),lag=(x,n=3)=>x==null?'—':pct(x,n),edge=x=>(x>0?'+':'')+num(x);
 const mainRows=()=>ids.indexOf(id);
 const pool=p=>data.pools[mainRows()][p];
 const gate=c=>c===3?data.rules[mainRows()]:data.climates[c];
 const entryText=r=>r<6?data.methods[r]:data.methods[r]+'，净分门槛仍用原合成分';
 const entryType=m=>({
   moon:'观察昨日成交至少两亿元、近五日领先行业的触板股。今天涨幅在 −6% 与 8.8% 间，累计量至少为昨日 4%。',
   bibabu:'主板昨日触板，十日涨幅不足 60%。当前涨幅在 −5.5% 与 9.6% 间。分开观察首板、连板、炸板修复。',
   laiqu:'主板，昨日有其他同行收板。今日涨幅在 −5% 与 4.5% 之间，行业跑赢市场且另有涨幅至少 2% 的股票。'
 })[m];
 const idea={moon:'强股换手后，验证回踩承接与隔夜风险能否同时改善。',bibabu:'分辨接力与弱转强，检验过早退出是否错过日内修复。',laiqu:'观察昨日强度能否传给同行，同时检查同业和分时均价。'};
 const rationale=()=>family(mode)==='事后搜索'?'使用全期数据事后选参，结果有选择偏差。':family(mode)==='季度滚动'?'规则在季度开始前锁定，现金和持仓跨季延续。':family(mode)==='原方案对照'?'沿用第 22 轮逐季主账户，逐项比较入场和退出调整。':'固定规则组共用原候选，默认次日 14:30 开始退出。预测按季更新。';
 function compare(){
  const a=matched[id],ix=+$('#matchRule').value,v=a.totals[ix];
  $('#matched').innerHTML=table(['提前退出条件','平均每笔差值','触发笔数','改善笔数','变差笔数','净损益差'],a.totals.slice(1).map((r,i)=>[`<button data-match="${i+1}">${data.sells[i+1]}</button>`,edge(r.meanBP)+' bp',r.triggered,r.won,r.lost,edge(r.netDelta)+' 元']),ix-1);
  $('#matchNote').textContent=`${people[id]} · 上轮 ${a.entries} 笔开仓中有 ${v.triggered} 笔触发提前退出。按每笔开仓前权益折算，再对所有开仓取均值，平均差 ${edge(v.meanBP)} bp。正值表示提前退出改善损益。未触发的计零。独立比较不等同于可连续交易的账户。`;
  const trades=a.trades.filter(t=>t.rows[ix][0]>=0);
  $('#examples').innerHTML=table(['开仓日','股票','信号收线','原清仓','改后清仓','原净损益','改后净损益','差值'],trades.map(t=>{
    const b=t.rows[0],r=t.rows[ix];
    return [`<button data-base="${t.day}">${data.days[t.day]} ↗</button>`,stock(t.code),stamp(r[0]+1),stamp(b[1]),stamp(r[1]),num(b[3]),num(r[3]),edge(r[4])+' bp'];
  }));
 }
 function calibration(){
  const o=calib.models[id][$('#sample').value],v=o.prob,z=correction[id];
  $('#bins').innerHTML=table(['预测低开风险','可核对样本','预测均值','实际比例','预测减实际'],v.bins.map((r,i)=>[['低于 5%','5% 至不足 10%','10% 至不足 20%','20% 至不足 30%','30% 以上'][i],num(r.n),prob(r.pred),prob(r.actual),lag(r.bias)]));
  $('#calibration').textContent=`${people[id]} · ${num(o.selected)} 个候选股日，${v.missing} 个缺少次日开盘。预估低开至少 3% 的概率均值 ${prob(v.pred)}，实际 ${prob(v.actual)}。概率误差平方均值为 ${v.brier.toFixed(5)}，用此前已知急跌比例作对照时为 ${v.rollingReference.toFixed(5)}，越小越好。这里按候选统计，不代表账户实际买入。`;
  $('#corrected').innerHTML=table(['方案','低开风险上限','原周均净收益','校正后周均','原周均回撤','校正后回撤','校正后末 52 周均值','校正后十二种最低'],z.rows.map(t=>{
   const [a,b]=t.pair;
   return [t.plan==='walk'?'上轮逐季':'固定退出',t.gate===4?'10%':'5%',val(a.stats.ret),val(b.stats.ret),pct(a.stats.dd),pct(b.stats.dd),pct(b.back52),pct(b.minRet)];
  }));
  $('#calNote').textContent=`按每股日首次入池统计，预测低开概率均值从 ${prob(z.old.mean)} 变为 ${prob(z.adjusted.mean)}，实际 ${prob(z.real)}。概率误差平方均值从 ${z.old.brier.toFixed(5)} 变为 ${z.adjusted.brier.toFixed(5)}。校正后末段沿用原有持仓和现金。`;
 }
 function validation(){
  const h=model().holdout;
  $('#searchNote').textContent=`${people[id]} · 前 104 周比较 ${num(h.initial+h.extended)} 组参数，至少 48 次清仓，周均回撤不低于 −3%。`;
  $('#validate').innerHTML=table(['前段选取依据','前段周均','后段周均','后段周均回撤','后段最大回撤','后段清仓','择时','买入限制','提前退出','单笔预算'],['maxRet','floor','trimmed'].map((k,i)=>{
   const g=h[k],s=g.validation[0],[tm,p,r,b,c,a,sz,,,risk,how]=g.plan;
   return [['基准较高','五种最低较高','兼顾弱分段'][i],pct(g.train[0].ret),val(s.ret),pct(s.dd),pct(s.mdd,2),s.count,data.timing[tm],pool(p)+' · '+data.gaps[risk],data.sells[how],sz+'%'];
  }));
 }

 const filters={all:'全部交易日',buy:'模拟开仓',early:'触发提前退出的买入日',blocked:'隔夜条件拦截过',skipped:'选中未开仓',none:'无入场信号',sell:'发生卖出',low:'实际低开 3% 以上的买入日'};
 const reason=c=>({0:'按期退出',6:'预估穿越门槛',7:'预估为负且跌破均价',8:'连续两次为负',9:'低于开盘与均价',10:'开盘或冲高后转弱',11:'预估偏弱且下跌'})[c];
 const stage=x=>x[3]?(x[4]?'选中':!x[3][10]?'净分不足':'隔夜未过'):x[1]?'无候选':'环境未过';
 const strategy=(p,k)=>p[6]?data.timing[p[0]]+' · '+pool(p[1])+' · '+entryText(p[2]):'暂停新增持仓';
 function viewPlan(plan){
  const [tm,p,r,b,c,a,size,pause,cap,g,s]=plan;
  const off='当季暂停新买。';
  const rules=[
   ['理念与战略',idea[id]],['模式',entryType(id)],
   ['择时',size?data.searches[tm].map(i=>data.times[i]).join('、')+' 只看已完成的时段，每日最多一次指令。':off],
   ['环境判断',size?gate(c):off],
   ['择股',size?groupDetail(p)+'。'+entryText(r)+'，'+data.filters[a]+'。':off],
   ['买点与仓位',size?data.gaps[g]+'。信号后下一根尝试，开价须在参照价上下 1% 内且未触限。'+riskName(plan)+'。':off],
   ['卖点',size?'原定「'+data.sales[b]+'」。'+(s?'第一可卖日观察「'+data.sells[s]+'」，满足条件后下一根开始卖出。':'沿用原退出安排。')+'跌停或容量不足顺延，持仓跨季仍按开仓时规则执行。':'已有持仓按各自原规则退出。']
  ];
  $('#guideTitle').textContent=people[id]+' · '+data.modes[mode]+' · '+data.days[day].slice(0,4)+' 年第 '+(quarter(day)%4+1)+' 季度七项规则';
  $('#ruleSet').innerHTML=rules.map(([x,y])=>`<dt>${x}</dt><dd>${y}</dd>`).join('');
  $('#seasons').innerHTML=table(['季度起始','训练截止','符合 / 测试','选股与择时','低开限制','单笔预算','计划退出','提前条件'],account().quarters.map(q=>{
   const p=q.plan;
   return [q.start,q.last||'—',q.tested?q.eligible+' / '+num(q.tested):'—',strategy(p),data.gaps[p[9]],p[6]+'%',data.sales[p[3]],data.sells[p[10]]];
  }),quarter(day));
 }
 function updateChecks(){
  const a=book.evidence[day][0],z=account().quarters[quarter(day)].plan;
  $('#lineup').innerHTML=data.times.map((t,i)=>{
   const x=a.find(v=>v[0]===i),cls=!x?'off':!x[1]?'blocked':!x[3]?'empty':x[4]?'pass':'reject';
   return `<button data-scan="${i}" class="${cls}" aria-pressed="${!!x&&i===scan}" ${x?'':'disabled'}><span>${t}</span><b>${x?stage(x):!z[6]?'暂停':!data.searches[z[0]].includes(i)?'未安排':'已锁定'}</b></button>`;
  }).join('');
  const x=a.find(v=>v[0]===scan);
  $('#reading').textContent=x?observation(scan,x[1],z[4])+' 候选范围「'+pool(z[1])+'」内有 '+x[2]+' 只。':'本季暂停新买。';
  const y=x?.[3];
  const msg=y?`<b>${stock(y[0])}</b> · ${data.forms[y[1]-1]}，信号时段成交 ${num(y[2])} 万元，涨跌 ${pct(y[3],2)}。<br>模型预估从信号至收盘 ${pct(y[7])}，隔夜 ${pct(y[6])}，低开至少 3% 的概率 ${ratio(y[8],2)}。净分 ${pct(y[4])}。<br>${data.filters[z[5]]} · ${data.gaps[z[9]]} · ${stage(x)}。`:x?stage(x)+'。'+gate(z[4])+'。':'本季没有新订单。';
  $('#signal').innerHTML=msg;
 }
 function tradeLine(q){
  const [i,k,c,side,w,n,p,cost,left,why,bought,,frac,kind,trig,deadline]=q;
  return `<div>${data.days[i]} ${time(k)}　<b class="${side?'down':'up'}">${['买入','分批卖出','清仓'][why]}</b> ${stock(c)}　${num(n)} 股 × ${p.toFixed(3)} 元 · 费用及滑点 ${num(cost)} 元<br><small>${side?'<button data-buy="'+bought+'">'+data.days[bought]+' 开仓 ↗</button> · '+reason(kind)+(trig<0?'':' · 信号收线 '+stamp(trig+1)):'占开仓前权益 '+ratio(frac,2)} · 原定退出 ${stamp(deadline)} </small></div>`;
 }
 function diary(){
  if(!book||!dates.length)return;
  const idx=dates.indexOf(day);$('#prev').disabled=!idx;$('#next').disabled=idx===dates.length-1;$('#date').value=day;
  const url=new URL(location.href);url.searchParams.set('date',data.days[day]);history.replaceState(null,'',url);
  const [checks,gap,bar,observe]=book.evidence[day],p=account().quarters[quarter(day)].plan;
  const [nav,cash,dd,live,lock,status,code,at,pre,weight,,pos,avail]=book.daily[day];
  const yes=checks.find(v=>v[4])?.[3],active=checks.filter(v=>v[3]);
  viewPlan(p);scan=checks.at(-1)?.[0]??0;updateChecks();
  $('#decision').textContent=data.days[day]+' · '+(code?at+' '+stock(code)+' · ':'')+data.states[status];
  $('#checklist').innerHTML=active.length?table(['信号','首名','净分','预估隔夜','低开风险','同刻市场预估','决定','拟卖点'],active.map(v=>{
   const a=v[3];return [data.times[v[0]],stock(a[0]),pct(a[4]),pct(a[6]),ratio(a[8],2),pct(a[9]),stage(v),data.sales[a[5]]];
  }),active.findIndex(v=>v[4])):'';
  const reference=bar?`<p>参照价 ${(bar[0]/100).toFixed(2)} 元。下根开价 ${bar[1]?(bar[1]/100).toFixed(2)+' 元':'缺失'}。单笔预算 ${p[6]}%，持仓上限 ${p[8]} 只，模拟结果为「${data.states[status]}」。</p>`:'';
  $('#fills').innerHTML=reference+(events[day].map(tradeLine).join('')||'当日无成交。');
  $('#positions').innerHTML=`<b>权益 ${num(nav)} 元</b> · 现金 ${num(cash)} 元 · 周内最深回撤 ${pct(dd,2)}${lock?' · 本周已暂停开仓':''}<br>${live?pos.map(([,c,n,v])=>stock(c)+' · '+num(n)+' 股 · '+ratio(v/nav)).join('<br>'):'日末空仓'}`;
  $('#later').hidden=status!==1;
  if(status===1){
   const orders=book.orders.filter(q=>q[10]===day&&q[3]),lot=parts[key()].parts.find(v=>v[0]===day);
   const firstExit=orders[0];
   $('#nextDay').innerHTML=`<p>次日实际开盘相对收盘 ${gap==null?'未能核对':val(gap)}。原定 ${data.sales[yes[5]]}，提前规则为「${data.sells[p[10]]}」。${p[10]?'预估列衡量等到 14:30 卖出相对下一根卖出的价差。':'下列预估仅作对照。'}</p>`;
   $('#sellChecks').innerHTML=observe.length?table(['收线时点','当日涨跌','相对均价','今开缺口','继续持有预估','判断'],observe.map(([k,f,v,r,g,c])=>[data.moments[k],lag(r),lag(v),lag(g),lag(f),f==null?'信息不足':c?reason(c):'维持计划']),observe.findIndex(x=>x[5])):'';
   $('#outcome').innerHTML=`<p>${firstExit?.[13]?'触发提前退出，实际首卖'+(48*firstExit[0]+firstExit[1]<firstExit[15]?'早于':'未早于')+'原计划。':'未触发提前退出。'} 本笔净损益 <b>${num(lot[7])} 元</b>，首个隔夜贡献 ${num(lot[4])} 元。</p>`+ (orders.map(tradeLine).join('')||'期末仍持有，按市值估算。');
  }
 }
 function matches(i,k){
  const [checks,gap,,o]=book.evidence[i],v=book.daily[i];
  return k==='all'||k==='buy'&&v[5]===1||k==='none'&&!v[6]||k==='skipped'&&v[6]&&v[5]!==1||k==='early'&&o.some(a=>a[5])||k==='low'&&v[5]===1&&gap!=null&&gap<=-.03||k==='blocked'&&checks.some(a=>a[3]?.[10]&&!a[3][11])||k==='sell'&&events[i].some(a=>a[3]);
 }
 function prepare(reset){
  const allDays=data.days.map((_,i)=>i),prior=$('#filter').value;
  if(reset){
   events=allDays.map(()=>[]);for(const a of book.orders)events[a[0]].push(a);
   const possible=Object.keys(filters).filter(f=>allDays.some(i=>matches(i,f)));
   $('#filter').innerHTML=possible.map(f=>option(f,filters[f])).join('');
   $('#filter').value=possible.includes(prior)&&matches(day,prior)?prior:'all';
  }
  dates=allDays.filter(i=>matches(i,$('#filter').value));
  if(!dates.includes(day))day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');diary();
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
 const family=t=>Object.keys(data.groups).find(g=>data.groups[g].includes(t));
 const compact=matchMedia('(max-width:650px)');
 const peers=()=>[...['base','overlay','walk'].filter(t=>t!==mode).slice(0,2),mode];
 const model=()=>data.models[id];
 const point=x=>(x>0?'+':'')+(x*100).toFixed(3)+' 个百分点';
 const title=t=>`<button data-show="${t}">${data.modes[t]} ↗</button>`;
 const mins=xs=>Math.min(...xs.slice(0,5).map(x=>x.ret));
 const bp=x=>x==null?'—':(x>0?'+':'')+num(10000*x);
 const hintPlan=rationale;
 function header(){
  const a=account(),s=a.stats;
  document.documentElement.dataset.who=id;document.title=people[id]+' · 隔夜风险与次日退出';
  all('.brand,.back').forEach(b=>b.href='../../?who='+id);
  $('#previous').href='../relay/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(i=>{
   const z=account(mode,i).stats;
   return `<button data-id="${i}" aria-pressed="${id===i}"><span class="identity"><b>${people[i]}</b><small>${z.count} 笔清仓<span class="dot"> · </span><span class="ddtext">周均回撤 ${pct(z.dd,2)}</span></small></span><span class="preview"><small>周均净收益</small>${val(z.ret)}</span></button>`;
  }).join('');
  $('#hint').classList.toggle('after',family(mode)==='事后搜索');
  $('#hint').textContent=family(mode)+' · '+hintPlan();
  $('#title').textContent=people[id]+' · '+data.modes[mode];
  $('#target').textContent=(target(s)?'达到':'未同时达到')+'周均净收益 ≥ 1.8%、周均回撤 ≥ −3% 的目标。';
  $('#summary').innerHTML=[['周均净收益',val(s.ret),s.hits+' 周收益达到 1.8%'],['周均回撤',val(s.dd),s.breaches+' 周内回撤超过 3%'],['全程最大回撤',val(s.mdd,2),'最差周内回撤 '+pct(s.worst,2)],['期末权益','<b>'+num(Math.round(100000*(1+s.total)))+' 元</b>','初始 10 万元 · 累计 '+pct(s.total,2)]].map(([label,x,sub])=>`<div><span>${label}</span>${x}<small>${sub}</small></div>`).join('');
  $('#changes').innerHTML=[['原周均净收益',val(s.ret)],['去掉最高一周',val(a.spread.withoutBest)],['去掉最佳连续四周',val(a.spread.without4)],['五种成交最低周均',val(a.minimum)]].map(([t,v])=>`<div><span>${t}</span><strong>${v}</strong></div>`).join('');
  $('#tailNote').textContent=`${a.blocked} 天有首名通过净分后被隔夜条件拦截。${a.early} 笔开仓触发提前退出，是否立即成交还要看容量与跌停。`;
  const tags=[...new Set([mode,'base','pureGap','pureSell','overlay','walk','switch','cautious'])];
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
  $('#files').innerHTML=[['book-'+id,'本系统逐笔账本'],['report','全部方案'],['parts','盈亏拆解'],['baseline','上轮归因'],['matched','同笔退出'],['calibration','低开核对'],['corrected','概率校正'],['sellpanel','截断复核'],['gap','缺口统计']].map(([f,t])=>`<a download href="${file(f)}">${t}${packed(f)?' GZ':''} ↓</a>`).join('')+['walk','base','overlay','maxRet'].map(t=>`<a download href="./${id}-${t}.csv">${data.modes[t]} CSV ↓</a>`).join('')+'<a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/hold/method.md">方法与限制 ↗</a>';
 }
 async function show(){
  const turn=++token;book=null;const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();chart();list();stress();validation();compare();calibration();profit();
  const a=account();
  $('#freq').textContent=`${a.signals} 天出现首选，开仓 ${a.entries} 笔，触发提前退出 ${a.early} 笔。可切换系统对照同一天。`;
  $('#diary').hidden=true;$('#load').textContent='正在读取本系统的模拟交割与时点记录…';
  all('.dateNav select,.dateNav button').forEach(x=>x.disabled=true);
  try{
   const [b,m]=await Promise.all([load((mode==='walk'?'walk-':'book-')+id),load('../relay/market')]);if(turn!==token)return;
   book=b[mode];market=m;all('.dateNav select').forEach(x=>x.disabled=false);$('#recent').disabled=!a.entries;
   prepare(true);$('#load').textContent='';$('#diary').hidden=false;
   if(location.hash==='#guide')$('#guide').open=true;
   if(['#guide','#day','#trend','#profit','#hold','#match','#calibrate','#stress','#all'].includes(location.hash))$(location.hash).scrollIntoView();
  }catch(e){console.error(e);if(turn===token)$('#load').innerHTML='交割数据加载失败。 <button data-retry>重新读取</button>'}
 }
 function bind(){
  $('#mode').onchange=e=>{mode=e.target.value;show()};
  $('#group').onchange=list;$('#sample').onchange=calibration;$('#matchRule').onchange=compare;
  $('#date').onchange=e=>{day=Number(e.target.value);diary()};
  $('#prev').onclick=()=>{day=dates[dates.indexOf(day)-1];diary()};
  $('#next').onclick=()=>{day=dates[dates.indexOf(day)+1];diary()};
  $('#filter').onchange=()=>prepare(false);
  $('#recent').onclick=()=>{$('#filter').value='buy';day=book.daily.findLastIndex(a=>a[5]===1);prepare(false)};
  $('#week').oninput=e=>{week=Number(e.target.value);chart()};
  $('#graph').onclick=e=>{const box=e.currentTarget.getBoundingClientRect(),w=compact.matches?440:840,l=compact.matches?61:68;week=Math.min(155,Math.max(0,Math.round(((e.clientX-box.left)*w/box.width-l)*155/(w-8-l))));$('#week').value=week;chart()};
  compact.addEventListener('change',chart);
  document.addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;
   const x=b.dataset;
   const jump=hash=>history.replaceState(null,'',location.pathname+location.search+hash);
   if(x.id){id=x.id;jump('');show();$('#people [data-id="'+id+'"]').focus({preventScroll:true})}
   if(x.mode||x.show){mode=x.mode||x.show;jump('');show();if(x.show)$('#controls').scrollIntoView()}
   if(x.axis){axis=x.axis;all('[data-axis]').forEach(o=>o.setAttribute('aria-pressed',o.dataset.axis===axis));chart()}
   if(x.unit){unit=x.unit;profit()}
   if(x.scan!==undefined){scan=Number(x.scan);updateChecks();$('#lineup [data-scan="'+scan+'"]').focus({preventScroll:true})}
   if(x.match!==undefined){$('#matchRule').value=x.match;compare()}
   if(x.buy!==undefined){day=Number(x.buy);$('#filter').value='all';prepare(false);$('#later').open=true;$('#day').scrollIntoView()}
   if(x.base!==undefined){mode='base';day=Number(x.base);jump('#day');$('#later').open=true;show()}
   if(x.retry!==undefined)show();
  });
 }
 async function start(){
  try{
   if(!q.get('mode')||q.get('mode')==='walk')load('walk-'+id).catch(()=>{});load('../relay/market').catch(()=>{});
   [data,names,parts,matched,calib,correction]=await Promise.all(['report','../stable/names','parts','matched','calibration','corrected'].map(load));
   if(Object.hasOwn(data.modes,q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,t])=>`<optgroup label="${g}">${t.map(k=>option(k,data.modes[k])).join('')}</optgroup>`).join('');
   $('#group').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(g=>option(g,g)).join('');
   $('#matchRule').innerHTML=data.sells.slice(1).map((v,i)=>option(i+1,v)).join('');
   $('#guideBtn').onclick=()=>{$('#guide').open=true};
   const initial=data.days.indexOf(q.get('date'));if(initial>=0)day=initial;
   bind();const opening=show();$('#notice').hidden=true;$('#body').hidden=false;await opening;
  }catch(e){console.error(e);$('#notice').hidden=false;$('#notice').innerHTML='页面未完整加载。 <button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
