'use strict';
(()=>{
 const $=s=>document.querySelector(s);
 const ids=['moon','bibabu','laiqu'],people=['乌江望月','比巴卜作手','来去由心'];
 const url=new URL(location.href),param=k=>url.searchParams.get(k);
 let id=ids.includes(param('id'))?param('id'):'moon',mode='rankOnly',day=-1,cell=-1;
 let report,draws,matched,facts,files,counter=0;
 const cache=new Map();
 const name=p=>people[ids.indexOf(p)];
 const models=p=>report.models[p];
 const entry=(p=id,v=mode)=>models(p).accounts[v];
 const stem=(p=id,v=mode)=>p+'-'+v;
 const num=(n,d=2)=>Number(n).toLocaleString('zh-CN',{maximumFractionDigits:d});
 const pct=(n,d=2)=>Math.abs(n)<.005*10**(-d)?(0).toFixed(d)+'%':(n>0?'+':'')+(100*n).toFixed(d)+'%';
 const percent=(n,d=1)=>n==null?'缺失':num(100*n,d)+'%';
 const color=x=>x>0?'up':x<0?'down':'neutral';
 const val=(n,d=3)=>`<b class="${color(n)}">${pct(n,d)}</b>`;
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const download=(f,n)=>`<a class="link" href="./${f}" download>${n} ↓</a>`;
 const sections=[['逐季与锁定检验',['rankOnly','locked','walk','guard','sizing']],['同条件选股',['prior','base','capital','peer','both','style','rank','mean','vote']],['事后筛选',['reference','ceiling','floor']]];
 const hints={
  prior:'沿用上轮事后选中的排序，三人统一使用 50% 预算和预测卖点。',
  base:'只用 09:35 候选训练基础模型。下列八种新排序与上轮排序的预算、市场门槛和退出方式一致。',
  capital:'在基础模型中加入流通规模、换手速度和涨停封板历史。',
  peer:'在基础模型中加入同业排名、资金份额和历史联动股的早盘表现。',
  both:'把股本与封板、同业与联动两组特征同时加入基础模型。',
  style:'用完整特征，分开训练三个系统。每个模型只看本系统历史候选。',
  rank:'预测同日候选的收益名次，降低少数极端盈亏对排序的影响。',
  mean:'六种新模型分别对当日候选排名，再按等权平均名次选择。',
  vote:'上轮排名占一半，其余六种新排名合计占一半。',
  rankOnly:'每季用此前数据从九种排序中选择。固定的候选条件、50% 预算与卖点参考了全期研究结果。',
  locked:'用 2023 年的结果锁定交易参数，之后每季只更新预测模型。',
  walk:'每季用此前最多 360 个交易日重选形态、排序、环境、过滤条件、卖点和预算。',
  guard:'单票预算至多 50%，训练期要求原成交、滑点加倍、延迟成交均盈利且基础全程回撤不超过 20%。',
  sizing:'沿用全期筛出的形态与排序，逐季选择环境、首根成交额和仓位。包含事后选择偏差。',
  reference:'事后对照。完整复现上轮主网格各自的最高周均方案，包含历史筛选偏差。',
  ceiling:'事后对照。在扩展网格中要求清仓至少 72 次、周均回撤合格，再按基础周均收益排名。',
  floor:'事后对照。五种执行条件都满足笔数和回撤要求，再比较每组最差的周均收益。'
 };
 const option=v=>`<option value="${v}">${report.modes[v]}</option>`;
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
 addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue);});
 function parse(s){
  const [header,...lines]=s.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
  const keys=header.split(',');
  return lines.map(line=>{
   const cells=line.split(',');
   if(cells.length!==keys.length)throw Error('列数异常');
   return Object.fromEntries(keys.map((k,i)=>[k,cells[i]]));
  });
 }
 function read(path){
  if(!cache.has(path))cache.set(path,fetch('./'+path,{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(async r=>{
   if(!r.ok)throw Error('HTTP '+r.status);
   return path.endsWith('.csv')?parse(await r.text()):r.json();
  }).catch(e=>{cache.delete(path);throw e;}));
  return cache.get(path);
 }
 function cards(){
  document.documentElement.dataset.who=id;
  $('#method').value=mode;$('#intro').textContent=hints[mode];
  $('#intro').classList.toggle('past',sections[2][1].includes(mode)||mode==='sizing');
  $('#systems').innerHTML=ids.map(p=>{
   const r=entry(p).stats;
   return `<button data-id="${p}" aria-pressed="${id===p}"><span class="flex"><strong>${name(p)}</strong><small>${r.count} 笔</small></span><span class="primary">${val(r.ret)}<small>周均收益</small></span>
    <span class="flex"><small>周均回撤 <b>${pct(r.dd)}</b></small><small>全程最大回撤 <b>${pct(r.mdd)}</b></small></span></button>`;
  }).join('');
  const all=ids.flatMap(p=>Object.values(models(p).accounts));
  $('#goals').textContent=`${all.length} 个模拟账户中，${all.filter(a=>a.stats.ret>=.018&&a.stats.dd>=-.04).length} 个同时达到周均收益 ≥ 1.8% 和周均回撤 ≥ −4%。`;
  $('#openGuide').onclick=()=>{$('#guide').open=true;$('#guide').scrollIntoView({block:'start'});};
  const exits=$('#exits');
  if(exits)exits.href='../exits/?id='+id;
  $('.brand').href='../../?who='+id;$('.back').href=$('.exit').href='../holding/?id='+id;
 }
 const hypotheses={
  moon:['从强势股中找成交足够活跃、同行也在走强的标的，控制追价幅度。','高位换手要求涨幅至少 4.5%、成交额超过 8,000 万元、守住均价且尚未触及涨停，至少一只同行上涨 2% 或更多。','早盘放量领涨要求涨幅达到 2% 且低于 4.5%，领先同行至少 1 个百分点。'],
  bibabu:['分开识别低位启动和接力修复，等量价转强后再比较候选。','首板预备要求此前五日未触板，五日涨幅低于 12%、二十日涨幅低于 20%，首根涨幅在 2.5% 至 7.5% 之间，量比至少 1.25。','接力修复观察近期封板股能否从低点回升超过 1.2% 并守住均价。弱开转强观察低开后能否翻红放量。'],
  laiqu:['先确认同行跑赢市场，再看前期领涨股回落时能否稳住。','领涨股回踩要求近五日涨超 3.5% 且领先同行，收线价比日内高点低至少 1%、比低点高至少 0.2%。首根内的高低点先后未知。','弱转强观察先前有相对强度或触过涨停的个股，开盘不高于昨收，收线时翻红并守住均价。']
 };
 function rules(q,record){
  const [idea,core,more]=hypotheses[id],parts=q.description.split(' · ');
  const skip=q.rule[0]<0,all=parts[0]==='本系统全部形态';
  const variants={moon:'高位换手、早盘放量领涨',bibabu:'低位首板预备、接力分歧修复、弱开转强',laiqu:'领涨股回踩、弱转强收复前收'};
  const filter=skip?'当季暂停新开仓。':parts[2].replace('沪深300昨在线上','沪深 300 昨收高于 20 日均线')+'。';
  const exit=q.rule[1],sell=skip?'暂停新增，既有持仓仍按入场时的规则处理。':exit<4?'按开仓日计，在'+parts[4]+' 起尝试退出。':
    '开仓时比较次日开盘、次日午后、第 2 日和第 4 日午后的预测收益，分别除以 1、1.35、2、3.5，选得分最高的时点。'+(exit===5?'次日起若收线价较持仓期间记录的最高收线价回落至少 3.5%，提前到下一根尝试退出。':'');
  const rows=[
   ['理念与战略',idea],
   ['模式',(all?'首根可能触发'+variants[id]+'。':'')+core+(all?more:'')],
   ['环境判断',filter+'上涨占比剔除涨跌幅绝对值不超过 0.01% 的个股。周内回撤达到 3.5% 就暂停新增，已有持仓照原规则处理。'],
   ['择时','只在开盘后第一根五分钟线结束时判断一次。'+(q.lastTrain?'选参数据止于 '+q.lastTrain+'。':'')+(['sizing','ceiling','floor','reference'].includes(mode)?'方案含事后筛选。':'')],
   ['择股',(id==='moon'?'沪深样本含创业板、科创板。':'仅沪深主板。')+(skip?'本季未选出交易参数。':parts[3].replace('不限个股','基础门槛外不另加筛选')+'。按「'+parts[1]+'」取第一名，当日通过个股条件的有 '+record.eligible+' 只。')],
   ['买点',(skip?'不下新单。':'单票预算为账户权益的 '+percent(q.budget)+'。')+'空仓才尝试买入，下一根开价须在信号价上下 1% 内且未触及涨跌停。按该时段均价模拟，成交量上限为 1%，失败不递补。'],
   ['卖点',sell+'最早次日卖出，跌停开盘或无量时顺延，容量不足则分批。']
  ];
  $('#guide').innerHTML=`<summary>${name(id)} · 本季七项交易规则</summary><dl>${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl><a class="link" href="../events/?id=${id}#logic">查看全部分时形态和入场检验 →</a>`;
 }

 function show(d){
  if(d<0||d>=report.days.length)return;
  day=d;
  const date=report.days[d],env=report.environment[d];
  $('#session').value=d;$('#prev').disabled=d===0;$('#next').disabled=d===report.days.length-1;
  $('#weather').innerHTML=`<span>市场上涨占比 <b>${percent(env[0])}</b></span><span>平均涨幅 ${val(env[1],2)}</span><span>沪深 300 昨收${env[3]>0?'高于':'不高于'} 20 日均线</span>`;
  $('#candidates').innerHTML=ids.map(p=>{
   const row=files[p].daily[d],sym=row.selected;
   const quote=facts[p].quotes[d][sym];
   const line=sym?`<strong>${esc(facts[p].names[sym])}</strong>　${sym}`:`<strong>未发出信号</strong>`;
   const budget=entry(p).quarters.find(q=>q.start<=date&&date<=q.end).budget;
   const weight=100*(1-row.cash/row.nav);
   const stock=row.holding?esc(facts[p].names[row.holding]||row.holding):'空仓';
   return `<button data-id="${p}" aria-pressed="${id===p}"><span class="flex"><b>${name(p)}</b><em>${row.status}</em></span>
    <span class="ticker">${line}</span><small>${sym?'合格候选 '+row.eligible+' 只 · 涨跌 '+pct(quote[2]):'个股筛选通过 '+row.eligible+' 只'}</small>
    <small>预算 ${percent(budget)}　收盘 ${stock} · ${num(weight,1)}%</small></button>`;
  }).join('');
  const row=files[id].daily[d],sym=row.selected,quote=facts[id].quotes[d][sym];
  const q=entry().quarters.find(k=>k.start<=date&&date<=k.end);
  rules(q,row);
  const active=q.lastTrain?`选参截至 ${q.lastTrain}`:sections[2][1].includes(mode)?'参数由事后比较得出':'固定形态、预算与环境';
  const explanation=sym?`<div class="facts"><span>触发 <b>${models(id).patterns.filter((_,i)=>quote[0]&(1<<i)).map(esc).join('、')}</b></span>
   <span>首根成交额 <b>${num(quote[1],4)} 亿</b></span><span>流通市值 <b>${quote[3]===null?'缺失':num(quote[3])+' 亿'}</b></span>
   <span>同业涨幅分位 <b>${percent(quote[5])}</b></span><span>相对联动股 <b>${quote[6]==null?'缺失':num(quote[6]*100)+' 个百分点'}</b></span></div>`:'';
  const fills=files[id].fills.filter(t=>t.time.startsWith(date));
  const executed=fills.map(t=>`<div class="fill"><span>${t.time.slice(11)}　${t.reason}　${esc(facts[id].names[t.code]||t.code)}</span><span>${Number(t.price).toFixed(4)} 元 × ${num(t.qty,3)} 股</span><small>费用 ${num(t.fee)} 元</small><small>计划卖点　${esc(t.due)}</small></div>`).join('');
  const votes=facts[id].first[d];
  const compare=votes.length&&votes[0]?votes.map((v,i)=>`<span>${report.modes[report.fixed[i]]}<b>${esc(facts[id].names[v])}</b></span>`).join(''):'';
  $('#decision').innerHTML=`<div class="flex"><h3>${name(id)} · ${report.modes[mode]}</h3><small>${active}</small></div>
   <p>${esc(q.description)}</p>${explanation}${executed||'<p>当日无成交。</p>'}
   <details><summary>同日九种排序分别选中了谁？</summary><p>统一采用第一形态、上涨占比至少 55%、市场均涨低于 1.25%。</p>
   ${compare?`<div class="voteList">${compare}</div>`:'<p>当日未通过这组环境条件或没有合格候选。</p>'}</details>`;
  const current=new URL(location.href);
  for(const [k,v] of Object.entries({id,mode,date}))current.searchParams.set(k,v);
  history.replaceState(null,'',current);
 }
 function latest(){
  let i=files[id].daily.findLastIndex(r=>r.status==='开仓');show(i>=0?i:report.days.length-1);
 }
 function histogram(){
  const tag=$('#sample').value,model=draws.models[id],r=model.common;
  const v=entry(id,tag),x=v.stats.ret,sample=r.returns;
  const lo=Math.floor(Math.min(...sample,x)*1000)/1000,hi=Math.ceil(Math.max(...sample,x)*1000)/1000;
  const bins=Array(42).fill(0),pos=y=>(y-lo)/(hi-lo);
  sample.forEach(y=>bins[Math.max(0,Math.min(41,Math.floor(pos(y)*42)))]++);
  const peak=Math.max(...bins),ticks=bins.map((n,i)=>`<rect x="${i*20+1}" y="${117-112*n/peak}" width="18" height="${112*n/peak}" />`).join('');
  const svg=`<svg class="histogram" role="img" aria-label="随机路径收益分布，灰色虚线为中位数，实线为当前排序" viewBox="0 0 840 120" preserveAspectRatio="none">${ticks}
  <path d="M${840*pos(r.quantiles.p50)} 0v120" stroke-dasharray="5 5"/><path class="mark" d="M${840*pos(x)} 0v120"/></svg>`;
  const a=tag==='prior'?null:matched[id].compare[tag];
  $('#scope').textContent=name(id)+' · '+model.pool.days+' 个候选日 · 统一预算 50% · 预测择期卖出 · 本区排序可单独切换';
  $('#random').innerHTML=`<div class="barText"><span>所选排序周均 ${val(x)}</span><span>随机中位数 ${val(r.quantiles.p50)}</span><span>处于第 <b>${num(v.percentile*100,2)}</b> 百分位</span></div>
    ${svg}<div class="flex caption"><span>${pct(lo)}</span><span>虚线为随机中位数，实线为所选排序</span><span>${pct(hi)}</span></div>
    <p>共 ${num(draws.paths)} 条随机路径，中间 95% 的周均收益介于 ${pct(r.quantiles.p025,3)} 和 ${pct(r.quantiles.p975,3)}。${a?'与统一预算的上轮排序相比，有 '+a.changed+' 天首选不同，实际买入相同股票且日期相同的有 '+a.sameBought+' 笔。':''}</p>`;
 }
 function matrix(){
  const key=$('#field').value;
  const html=sections.map(([group,options])=>`<tr class="group"><th colspan="4">${group}</th></tr>`+options.map(v=>{
   const caption=report.modes[v];
   const cols=ids.map(p=>{
    const r=entry(p,v),x=r.stress[key]?.ret??r.stats[key];
    return `<td><button data-person="${p}" data-mode="${v}" aria-pressed="${p===id&&mode===v}" aria-label="${name(p)}，${caption}，${pct(x,3)}">${val(x,['ret','delay','cost','small'].includes(key)?3:2)}</button></td>`;
   }).join('');
   return `<tr class="${mode===v?'active':''}"><th scope="row"><button data-mode="${v}" aria-pressed="${mode===v}">${caption}</button></th>${cols}</tr>`;
  }).join('')).join('');
  $('#matrix').innerHTML=`<table><thead><tr><th>方案</th>${people.map(n=>`<th scope="col">${n}</th>`).join('')}</tr></thead><tbody>${html}</tbody></table>`;
 }
 function checks(){
  const a=entry(),s=a.stats,r=a.stress;
  const cases=[['基础模拟',s.ret],['晚五分钟',r.delay.ret],['双倍滑点',r.cost.ret],['成交上限减半',r.small.ret],['均价也限幅',r.band.ret],['最好两周记零',a.drop2]];
  const pp=x=>(x>0?'+':'')+(x*100).toFixed(3);
  const band=matched[id].contrasts.map(t=>`<div><span>${report.modes[t.right]} − ${report.modes[t.left]}</span><b class="${color(t.delta)}">${pp(t.delta)}</b><span>${t.simultaneous.map(pp).join(' 至 ')}</span></div>`).join('');
  $('#checks').innerHTML=`<h3>${name(id)} · ${report.modes[mode]} · 执行条件变化后的周均收益</h3>
   <div class="stress">${cases.map(([n,x])=>`<div><small>${n}</small>${val(x)}</div>`).join('')}</div>
   <p>分年收益　${a.annual.map((v,i)=>`${2024+i} 年 ${val(v,2)}`).join('　')}　累计 ${val(s.total,2)}</p>
   <p>156 周内有 <b>${s.breaches} 周</b>回撤超过 4%，最深周内回撤 ${val(s.worst,2)}，全程最大回撤 ${val(s.mdd,2)}。周均回撤取各周内最大回撤的算术平均，不能限制单周亏损。</p>
   <details><summary>换一种选股排序，周均收益相差多少？</summary>
    <p>对 ${name(id)} 的九种固定排序做八组配对比较，单票预算均为 50%。单位是百分点。按连续四周为一组重复抽样 20,000 次，同时计算八组差值的 95% 区间。区间跨过零时，无法判断哪种排序更好。这里未校正此前多轮筛选的偏差。</p>
    <div class="intervals"><div><span>两种排序</span><span>差值</span><span>同时区间</span></div>${band}</div></details>`;
  $('#files').innerHTML=`<div><b>${name(id)} · ${report.modes[mode]}</b>${download(stem()+'-daily.csv','逐日账户')+download(stem()+'-fills.csv','逐笔成交')+download(id+'-facts.json','候选特征')}</div>
   <div><b>三套系统</b>${download('report.json','全部方案')+download('random.json','随机路径')+download('matched.json','配对比较')+download('ledger.json','对账结果')+download('candidates.json','选股核验')}</div>`;
 }
 function detail(){
  const {floors,weights}=models(id).liquidity,b=matched[id].budget,z=b.cells[cell];
  $('#cellData').innerHTML=`<p><b>${name(id)} · 首根 ≥ ${num(floors[Math.floor(cell/weights.length)])} 万元 · 预算 ${percent(weights[cell%weights.length])}</b>　${b.chosen===cell?'事后周均最高组 · ':''}清仓 ${z.n} 次，周均收益 ${val(z.ret)}，周均回撤 ${val(z.dd)}，累计收益 ${val(z.total,2)}。</p>
   <p>最深周内回撤 ${val(z.worst,2)}，全程最大回撤 ${val(z.mdd,2)}。晚五分钟成交的周均收益为 ${val(z.stress[2])}，双倍滑点后为 ${val(z.stress[1])}。</p>
   <p>五种执行条件${z.qualified?'均满足':'未全部满足'}清仓至少 72 次、周均回撤不深于 −4% 的要求。${z.hit?'基础模拟同时达到两项目标。':'基础模拟未同时达到两项目标。'}</p>`;
 }
 function grid(){
  const m=models(id).liquidity,b=matched[id].budget,metric=$('#sensitivity').value;
  if(cell<0)cell=b.chosen;
  $('#cellTitle').textContent=name(id)+' · 事后最高组　'+m.best.description;
  const header=m.weights.map(w=>`<span>${percent(w)}</span>`).join('');
  const limit={ret:.01,delay:.01,dd:.04,mdd:.25}[metric];
  const rows=m.floors.map((f,i)=>{
   const group=m.weights.map((w,j)=>{
    const n=i*m.weights.length+j,r=b.cells[n],x=metric==='delay'?r.stress[2]:r[metric];
    const desc=`首根成交额至少 ${f} 万元，预算 ${percent(w)}，${pct(x,3)}`;
    const tone=Math.abs(x)/limit;
    return `<button class="${color(x)}${tone>.85?3:tone>.45?2:1}" data-cell="${n}" aria-pressed="${n===cell}" aria-label="${desc}" title="${desc}">${pct(x,2)}</button>`;
   }).join('');
   return `<div class="tileRow"><span>≥ ${num(f)}</span>${group}</div>`;
  }).join('');
  $('#tiles').innerHTML=`<div class="tileRow"><span>万元</span>${header}</div>${rows}`;
  detail();
  requestAnimationFrame(()=>{
   const box=$('#gridView'),selected=$('#tiles [aria-pressed=true]');
   const x=selected.getBoundingClientRect().left-box.getBoundingClientRect().left;
   if(x<76||x+selected.offsetWidth>box.clientWidth-4)box.scrollLeft+=x-(box.clientWidth+70-selected.offsetWidth)/2;
  });
 }
 function fail(){
  $('#notice').hidden=false;$('#page').hidden=true;
  $('#notice').innerHTML='<span>历史数据读取失败或版本不一致。</span><button id="retry">重新载入</button>';
  $('#retry').onclick=()=>location.reload();
 }
 async function choose(p,v,scroll=false){
  const ticket=++counter;
  $('#page').setAttribute('aria-busy','true');
  try{
   const next=await Promise.all(ids.map(async who=>{
    const [daily,fills]=await Promise.all(['daily','fills'].map(file=>read(stem(who,v)+'-'+file+'.csv')));
    if(daily.length!==report.days.length||daily.some((row,i)=>row.date!==report.days[i]||row.selected&&!facts[who].quotes[i][row.selected]))throw Error('账户日期或候选记录不符');
    return [who,{daily,fills}];
   }));
   if(ticket!==counter)return;
   if(id!==p)cell=-1;
   files=Object.fromEntries(next);id=p;mode=v;
   $('#sample').value=[...report.fixed,'rankOnly'].includes(mode)?mode:'prior';
   cards();
   if(day<0)latest();else show(day);
   histogram();matrix();checks();
   $('#notice').hidden=true;$('#page').hidden=false;
   grid();$('#page').setAttribute('aria-busy','false');
   if(scroll){const dest=new URL(location.href);dest.hash='';history.replaceState(null,'',dest);$('.mode').scrollIntoView({block:'start'});}
   else if(ticket===1&&['#daily','#chance','#compare','#risk','#sources'].includes(location.hash))requestAnimationFrame(()=>$(location.hash)?.scrollIntoView());
  }catch(e){if(ticket===counter)fail();}
 }
 async function init(){
  const dataset=await Promise.all(['report','random','matched',...ids.map(p=>p+'-facts')].map(f=>read(f+'.json')));
  [report,draws,matched]=dataset;
  facts=Object.fromEntries(ids.map((p,i)=>[p,dataset[i+3]]));
  const valid=sections.flatMap(x=>x[1]);
  if(valid.includes(param('mode')))mode=param('mode');
  day=report.days.indexOf(param('date'));
  $('#method').innerHTML=sections.map(([n,list])=>`<optgroup label="${n}">${list.map(option).join('')}</optgroup>`).join('');
  $('#session').innerHTML=report.days.map((d,i)=>`<option value="${i}">${d}</option>`).join('');
  $('#sample').innerHTML=[...report.fixed,'rankOnly'].map(option).join('');
  $('#method').onchange=e=>choose(id,e.target.value);
  $('#prev').onclick=()=>show(day-1);$('#next').onclick=()=>show(day+1);
  $('#latest').onclick=()=>show(report.days.length-1);$('#enter').onclick=latest;
  $('#session').onchange=e=>show(+e.target.value);
  $('#sample').onchange=histogram;$('#field').onchange=matrix;$('#sensitivity').onchange=grid;
  $('#systems').onclick=$('#candidates').onclick=e=>{
   const btn=e.target.closest('[data-id]');if(btn)choose(btn.dataset.id,mode);
  };
  $('#matrix').onclick=e=>{
   const btn=e.target.closest('[data-mode]');if(btn)choose(btn.dataset.person||id,btn.dataset.mode,true);
  };
  $('#tiles').onclick=e=>{
   const btn=e.target.closest('[data-cell]');if(!btn)return;
   $('#tiles [aria-pressed=true]').setAttribute('aria-pressed','false');
   cell=+btn.dataset.cell;btn.setAttribute('aria-pressed','true');detail();
  };
  await choose(id,mode);
 }
 init().catch(fail);
})();
