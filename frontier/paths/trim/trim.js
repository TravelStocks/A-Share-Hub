'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],q=new URL(location.href).searchParams;
 const people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people),cache=new Map();
 const cases={normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'双晚且滑点翻倍',capacity:'单根成交容量减半',reserve:'按涨停价预留现金'};
 const cmp={base:'上一轮原卖法',off:'关闭盘中补选',scheduled:'仅按本期卖出时间',full:'减半改为全卖',plain:'原补选按期退出',half:'浮盈 5% 减半',all:'浮盈 5% 全卖',walk:'逐季选卖点'};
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
 let data,checks,stop,earlier,omit,book,tags,events=[],id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='walk',axis='nav',ref='',week=155,day=722,dates=[],counter=0;
 const a=(t=mode,k=id)=>data.models[k].accounts[t],s=()=>a().stats,category=t=>Object.keys(data.groups).find(k=>data.groups[k].includes(t));
 const label=t=>data.modes[t],tagKey=()=>id+'-'+mode,pass=s=>s.ret>=.018&&s.dd>=-.04,scenario=t=>t==='normal'?s():a().scenario[t];
 const filterNames={trim:'主动减仓日',early:'提前退出日',late:'触发后未能提前卖出',open:'开仓日',extra:'旧仓未清时新买',supp:'补选成交日',multi:'日末持有多只',skip:'有买点但没成交',sell:'卖出日',all:'全部交易日'};
 const isAfter=()=>category(mode)==='事后筛选';
 const compact=matchMedia('(max-width:690px)');
 function header(){
  const r=s(),study=category(mode);
  document.documentElement.dataset.who=id;document.title=people[id]+' · 减仓与退出';
  all('.brand,.back').forEach(x=>x.href='../../?who='+id);
  $('#rescan').href='../portfolio/?id='+id;$('#execution').href='../execution/?id='+id;$('#rules').href='../selection/?id='+id;
  const industry=$('#industry');
  if(industry)industry.href='../industry/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(k=>{
   const t=a(mode,k).stats;return `<button data-id="${k}" aria-pressed="${k===id}"><span class="identity"><b>${people[k]}</b><small>${t.count} 笔清仓 · 周均回撤 ${pct(t.dd,2)}</small></span><span class="preview"><small>周均收益</small>${val(t.ret)}</span></button>`;
  }).join('');
  const hint={
   plain:'沿用上一轮逐季补选，下单后按原计划退出。图中默认与关闭盘中补选比较。',
   half:'可卖日起，首次五分钟收线浮盈达到 5% 后尝试减半，余仓照原计划退出。',
   all:'可卖日起，首次五分钟收线浮盈达到 5% 后尝试全卖。',
   trail:'浮盈曾达 5%，可卖日起从最高收线收益回落 3 个百分点后全卖。',
   halfTrail:'可卖日起，浮盈达到 5% 减半，从最高收线收益回落 3 个百分点后全卖。',
   stop:'可卖日起，连续两次五分钟收线亏损至少 4% 时全卖。',
   walk:'原排序，每次最多持有一只。每季只用此前最多 360 个交易日选择卖法，按开仓季度执行到底。',
   walk2:'原排序双持。每季重选卖法，最多同时持有两只。',
   walkSize:'沿用逐季分档仓位，在上一季结束时选择下一季卖法。',
   walkMix:'沿用盘中补选规则，每季为早盘和补选共用一套提前退出条件。',
   strict:'沿用盘中补选。训练中五种情境收益均提高至少 0.1 个百分点，且最差回撤未加深才更改。',
   light:'仅允许不止损的单次减半，训练期五种情境均要有至少五次主动减仓。',
   clock:'早盘和补选可分开设置原定卖出时间。每季从 960 种期限和保护条件中选择。'};
  const warn=isAfter()?'根据完整历史筛选，存在过拟合风险。请切换至「逐季选卖点」查看按时间顺序检验的结果。':hint[mode];
  $('#source').textContent=({moon:'乌江望月项目以区间上沿为基准，给出 1.5R 减仓、2.5R 退出价，未规定减半。',bibabu:'比巴卜作手项目只在弱开转强分支中，次日缩量低开且修复失败时减半，未要求普遍按浮盈比例减仓。',laiqu:'来去由心项目有首次触及 1.5R 减半、收盘盈利达到 1R 后次日提高保护价的设计。长期样本缺少逐笔初始失效价。'})[id]+'R 指每股初始风险。本页统一采用收线涨跌幅做对照实验。更多原项目链接见下方方法说明。';
  $('#context').textContent=study+' · '+warn;$('#context').classList.toggle('warn',isAfter());
  $('#title').textContent=people[id]+' · '+label(mode);
  $('#note').textContent=`${pass(r)?'基准达到两项数值门槛':'基准未同时达到两项门槛'}。目标为周均收益至少 1.8%，周均回撤不低于 −4%。`;
  const metrics=[['周均收益',val(r.ret),r.hits+' 周收益达到 1.8%'],['周均回撤',val(r.dd),r.breaches+' 周回撤超过 4%'],['全程最大回撤',val(r.mdd,2),'最差周内回撤 '+pct(r.worst,2)],['主动减仓 / 提前退出','<b>'+r.halves+' / '+r.accelerated+'</b>','按持仓计，可先减后退']];
  const floor=Math.min(r.ret,...['buy','sell','both','reset'].map(t=>a().scenario[t].ret));
  if(isAfter())$('#note').textContent+=' 五种主要条件最低周均 '+pct(floor)+'，买卖均晚十分钟为 '+pct(a().scenario.ten.ret)+'。';
  $('#metrics').innerHTML=metrics.map(([key,x,z])=>`<div><span>${key}</span>${x}<small>${z}</small></div>`).join('');
  const list=Object.keys(cmp).filter(k=>k!==mode&&(k!=='off'||omit[id][mode])&&(k!=='full'||a().quarters.some(x=>[2,4].includes(x.point[2])))&&(k!=='scheduled'||a().quarters.some(x=>x.times.some(Boolean)))&&(k!=='plain'||a().origin!=='overlay'));
  if(mode==='plain')list.splice(0,1);
  $('#ref').innerHTML=list.map(k=>option(k,cmp[k])).join('');ref=list[0];$('#ref').value=ref;
  const z=checks.accounts[tagKey()];
  $('#years').innerHTML=Object.entries(z.annual).map(([key,r],j)=>{
    const weeks=a().weekly.slice(j*52,(j+1)*52),dd=weeks.reduce((s,e)=>s+e[1],0)/weeks.length;
    return `<div class="flex"><span>${key}</span>${val(r)}<span>${pct(dd,2)}</span></div>`;
  }).join('');
  $('#minus').textContent='剔除收益最高的五周后，周均 '+pct(z.minusFive)+'。周均收益的 95% 区间为 '+z.ci95.map(x=>pct(x,2)).join(' 至 ')+'。';
  $('#earlier').textContent=(mode==='leader'?'同一卖法回看 2023 年，周均收益 '+pct(earlier[id].stats[0].ret)+'。该年参与过训练。':'')+'每年 52 周，含空仓与休市周。区间按四周分块重抽 2 万次，未校正多次筛选。';
 }
 const total=weeklies=>{let n=1;return weeklies.map(w=>axis==='nav'?(n*=1+w[0]):100*w[1])};
 function plot(){
  const b=ref==='off'?omit[id][mode]:['base','scheduled','full'].includes(ref)?a()[ref]:a(ref),main=total(a().weekly),side=total(b.weekly);
  const diff=ref==='base'?checks.accounts[tagKey()]:ref==='off'?{delta95:omit[id][mode].ret95}:null,gap=s().ret-b.stats.ret;
  $('#paired').textContent='相对「'+(ref==='base'?a().original:cmp[ref])+'」，周均收益变化 '+pp(gap)+' 个百分点，周均回撤变化 '+pp(s().dd-b.stats.dd)+' 个百分点。'+(diff?'收益变化的配对 95% 区间为 '+diff.delta95.map(pp).join(' 至 ')+' 个百分点。':'')+'回撤变化为正表示收窄。';
  $('#legend14').innerHTML='<span>当前方案</span><span>'+esc(ref==='base'?a().original:cmp[ref])+'</span>';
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
  const variants=['plain','walkMix','clock','leader'];
  $('#offTable').innerHTML=table(['同一套卖法','补选买入','开启后周均','关闭后周均','收益差（百分点）','收益差 95% 区间','关闭后周均回撤'],variants.map(t=>{
    const r=a(t),off=omit[id][t];return [`<button data-ablate="${t}">${label(t)} ↗</button>`,r.lateBuys,val(r.stats.ret),val(off.stats.ret),pp(r.stats.ret-off.stats.ret),off.ret95.map(pp).join(' 至 '),pct(off.stats.dd)];
  }),variants.indexOf(mode));

  const b=stop.models[id].accounts.overlay;
  $('#opportunity').textContent=`固定查看上一轮逐季补选。${b.closed} 笔已平仓，其中 ${b.early.withWindow} 笔在首次可卖后、原定退出前还有提前执行的机会。`;
  $('#missed').innerHTML=table(['曾浮盈','达到笔数','最终亏损','回吐 ≥ 3 个百分点','平均最高浮盈','平均净收益'],b.early.levels.map(z=>[wt(z.threshold),z.n,z.loss,z.giveback,z.n?pct(z.meanPeak,2):'—',z.n?val(z.meanNet,2):'—']));
  const ex=b.examples.find(x=>x.ahead&&x.netRet<0)||b.examples[0];
  $('#example').textContent=(ex?`例如 ${ex.code} 于 ${ex.entry} 模拟买入，${ex.peakAt} 的收线浮盈为 ${pct(ex.peak,2)}，最后一笔在 ${ex.lastSale} 时段卖出，整笔净收益 ${pct(ex.netRet,2)}。`:'')+'浮盈按收线事后统计，不是可成交价。回吐包含费用和滑点。';
  const {grid:g,periods:h}=data.models[id];
  $('#sample').textContent=`${people[id]}共 ${tags.length} 个账户。点击名称查看当季规则和逐笔卖出。`;
  $('#selection').textContent=`事后筛选中，提前退出共 ${money(g.n)} 组，调整期限及细化卖点共 ${money(h.n)} 组，其中 ${money(g.allJoint+h.allJoint)} 组在五种条件下同时达到两项目标且分别平仓至少 72 笔。不同参数可能产生相同交易。`;
  const tab=$('#category').value,v=tab==='all'?tags:data.groups[tab];
  $('#list').innerHTML=table(['切换方案','周均收益','周均回撤','全程回撤','五种最低收益','减仓','提前退出','平仓'],v.map(t=>{
   const z=a(t),r=z.stats;return [`<button data-show="${t}">${label(t)} ↗</button>`,val(r.ret),pct(r.dd),pct(r.mdd,2),val(Math.min(r.ret,...['buy','sell','both','reset'].map(k=>z.scenario[k].ret))),r.halves,r.accelerated,r.count];
  }),v.indexOf(mode));
  $('#audit').textContent=`三套系统共 ${tags.length*ids.length} 个账户，逐笔复算成交、现金和周内回撤。当前账户有 ${a().imputed} 笔成交使用估算金额。`;
  $('#links').innerHTML=[[tagKey()+'.json','逐笔回放'],['report.json','全部账户'],[id+'-search.json','参数筛选'],['excursion.json','浮盈与回吐'],['ledger.json','独立账本'],['stability.json','分年与区间'],['signals.json','信号核对'],['earlier.json','2023 年回看'],['supplement.json','关闭补选']].map(([file,title])=>`<a class="link" href="./${file}" download>${title} ↓</a>`).join('')+'<a class="link" href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/trim/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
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
  $('#plan').innerHTML='<p class="exit15">'+esc(explain(quarter))+'</p>'+`<p>原方案 · 最多持有 ${quarter.limit} 只 · ${esc(quarter.description)}</p>`+(quarter.add?`<p>仅在 09:35 无候选时补选 · ${esc(quarter.add)}</p>`:'');
 }
 function filters(reset){
  if(!book)return;
  if(reset){
   events=data.days.map(()=>[]);
   for(const t of book.trades){
    events[t.day].push(`<div>${t.entry.slice(-5)} <b class="up">买入</b> ${name(t.code)} · ${money(t.n)} 股 × ${t.px.toFixed(3)} 元${t.extra?' · 已有其他持仓':''}${t.plan?' · 常规退出 '+t.plan:''}</div>`);
    t.legs.forEach(([time,n,p,fee,cause,trigger,deadline,trim],j)=>{
     const i=data.days.indexOf(time.slice(0,10));
     const early=trigger&&!trim&&(deadline==='样本期后'||time<deadline),exit=['按期退出','亏损触发','达到盈利线','浮盈回落','主动减仓','限时未盈利'][cause];
     const extra=trigger?` · ${trigger} 收线触发 · 原定 ${deadline}`:'';
     events[i].push(`<div>${time.slice(-5)} <b class="down" ${trim?'data-trim':early?'data-early':trigger?'data-late':''}>卖出 · ${exit}${trigger&&!trim&&!early?'（已到或超过原期限）':''}</b> ${name(t.code)} · ${money(n)} 股 × ${p.toFixed(3)} 元 · 买入 ${t.entry}${extra}${t.closed&&j===t.legs.length-1?' · 清仓后该笔盈亏 '+money(t.net)+' 元':trim?' · 减仓成交':' · 分批退出'}</div>`);
    });
   }
   events.forEach(list=>list.sort((a,b)=>a.slice(5,10).localeCompare(b.slice(5,10))||(a.includes('买入')?-1:b.includes('买入')?1:0)));
  }
  const matches=(f,i)=>{const r=book.daily[i],buy=r[5]===1;
   return f==='all'||(f==='trim'&&events[i].some(x=>x.includes('data-trim')))||(f==='late'&&events[i].some(x=>x.includes('data-late')))||(f==='early'&&events[i].some(x=>x.includes('data-early')))||(f==='multi'&&r[3]>1)||(f==='extra'&&buy&&r[8]>0)||(f==='supp'&&buy&&r[10])||(f==='open'&&buy)||(f==='skip'&&r[7]&&!buy)||(f==='sell'&&events[i].some(s=>s.includes('卖出')))};
  const d=data.days.map((_,i)=>i);
  if(reset){
   const available=Object.keys(filterNames).filter(f=>d.some(i=>matches(f,i)));
   $('#filter').innerHTML=available.map(f=>option(f,filterNames[f])).join('');
   $('#filter').value=['trim','early','sell','open','all'].find(f=>available.includes(f));
  }
  dates=d.filter(i=>matches($('#filter').value,i));day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');diary();
 }
 async function refresh(){
  const token=++counter;book=null;const key=tagKey();
  const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();plot();results();
  $('#csv').href='./'+key+'-fills.csv';
  $('#freq').textContent=`${people[id]} · ${a().entries} 次开仓。按买入季度锁定卖法，减仓与全卖都可能分笔成交。`;
  $('#quarters').innerHTML=a().quarters.map(z=>{
   const when=z.cutoffExit?'选卖点截至 '+z.cutoffExit+' · '+z.eligibleExit+' / '+z.testedExit+' 组可选':isAfter()?'全期事后筛选':'固定卖法';
   return `<p><b>${z.start} — ${z.end} · ${when}</b>${esc(explain(z))}<br>原方案 · 最多持有 ${z.limit} 只 · ${esc(z.description)}${z.add?'<br>补选 · '+esc(z.add):''}</p>`;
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
   if(t.ablate){mode=t.ablate;refresh();ref='off';$('#ref').value=ref;plot();$('#people').scrollIntoView()}
   if(t.mode||t.show){mode=t.mode||t.show;refresh();if(t.show)$('#people').scrollIntoView()}
   if(t.axis){axis=t.axis;all('[data-axis]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.axis===axis));plot()}
   if(t.retry!==undefined)refresh();
  });
 }
 async function start(){
  try{
   [data,checks,stop,earlier,omit]=await Promise.all(['report','stability','excursion','earlier','supplement'].map(load));
   tags=Object.keys(data.modes);if(tags.includes(q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,ts])=>`<optgroup label="${g}">${ts.map(t=>option(t,label(t))).join('')}</optgroup>`).join('');
   $('#category').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(k=>option(k,k)).join('');
   await refresh();bind();$('#page').hidden=false;$('#notice').hidden=true;
  }catch{$('#notice').innerHTML='页面数据未完整加载。<button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
