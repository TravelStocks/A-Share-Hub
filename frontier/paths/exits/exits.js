'use strict';
(()=>{
 const $=s=>document.querySelector(s),query=new URL(location.href).searchParams;
 const people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const groups=[['按季检验',['joint','safe','roll','freeze']],['固定规则与个案',['prior','branchBase','branch']],['事后筛选',['ceiling','main','coarse','clock','near','robust']]];
 const hints={
 joint:'每季用此前最多 360 个交易日，在 11,760 组形态、排序、市场条件、卖点与仓位中重选。',
 safe:'逐季重选，预算不超过 70%。训练时额外要求三种执行均盈利且全程回撤不超过 20%。',
 roll:'保留首选形态、上轮排序和 50% 预算，只用此前数据从 602 种卖点中重选。',
 freeze:'锁定 2024 年首季开始前选出的组合，排序模型仍每季更新。',
 prior:'上轮首选形态与预测卖点。三人统一预算 50%，上涨占比至少 55%，市场均涨低于 1.25%。',
 branchBase:'个案对照。各自固定卖出期限，与个案退出规则使用相同候选和预算。',
 branch:'把案例中的持仓判断量化，观察改动卖点之后账户如何变化。均为研究假设。',
 ceiling:'事后对照，复现第九轮扩展网格中各系统入选的最高组。',
 main:'事后对照，每人比较 26 组入场条件、602 种卖点和 10 档仓位，要求至少 72 次清仓且周均回撤合格。',
 coarse:'事后对照，沿用上轮筛出的形态与排序，再比较首根成交额、市场条件、卖点与仓位。',
 clock:'事后对照，在扩展网格最高组附近按五分钟调整卖出时点，同时比较 10 档预算。',
 near:'事后对照，在合格时点中比较相同预算下相邻组合的周均收益中位数。边缘不补齐。',
 robust:'事后对照，扩展网格中五种成交假设均至少清仓 72 次且周均回撤合格，再按最差周均收益排名。'};
 let id=ids.includes(query.get('id'))?query.get('id'):'moon',mode='joint',current=0,nonce=0,data,book,grid,paired;
 const mem=new Map(),account=(p=id,k=mode)=>data.models[p].accounts[k];
 const num=(x,d=2)=>Number(x).toLocaleString('zh-CN',{maximumFractionDigits:d});
 const pct=(x,d=3)=>(x>0?'+':'')+(100*x).toFixed(d)+'%';
 const weight=x=>num(100*x,1)+'%';
 const hue=x=>x>0?'up':x<0?'down':'neutral';
 const val=(x,d=3)=>`<b class="${hue(x)}">${pct(x,d)}</b>`;
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const stock=c=>esc(book.names[c]||c);
 const link=(path,n)=>`<a class="link" href="./${path}" download>${n} ↓</a>`;
 const asset=file=>{
  if(!mem.has(file))mem.set(file,fetch('./'+file+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{
   if(!r.ok)throw Error('HTTP '+r.status);return r.json();
  }).catch(e=>{mem.delete(file);throw e;}));
  return mem.get(file);
 };
 function theme(t){
  document.documentElement.dataset.theme=t==='dark'?'dark':'light';
  $('meta[name=theme-color]').content=t==='dark'?'#141b1e':'#f8f7f3';
  if(grid)draw();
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
 function heading(){
  document.documentElement.dataset.who=id;
  document.title=people[id]+' · 卖出时机检验';
  $('.brand').href='../../?who='+id;
  $('.back').href=$('#back').href=$('#rules').href='../selection/?id='+id;
  const quality=$('#quality');
  if(quality)quality.href='../quality/?id='+id;
  $('#method').value=mode;$('#note').textContent=hints[mode];
  $('#note').classList.toggle('warn',groups[2][1].includes(mode));
  $('#systems').innerHTML=ids.map(p=>{
   const a=account(p),s=a.stats;
   return `<button data-id="${p}" aria-pressed="${id===p}"><span class="flex"><strong>${people[p]}</strong><small>${a.entries} 次开仓</small></span>
    <span class="primary">${val(s.ret)}<small>周均收益</small></span>
    <span class="flex"><small>周均回撤 <b>${pct(s.dd,2)}</b></small><small>最大回撤 <b>${pct(s.mdd,2)}</b></small></span></button>`;
  }).join('');
  const all=ids.flatMap(p=>Object.values(data.models[p].accounts));
  $('#target').textContent=`${all.length} 个展示账户中，${all.filter(a=>a.stats.ret>=.018&&a.stats.dd>=-.04).length} 个同时达到周均收益 ≥ 1.8% 和周均回撤 ≥ −4%。`;
 }
 const qFor=t=>account().quarters.find(q=>q.start<=t.entry.slice(0,10)&&q.end>=t.entry.slice(0,10));
 const stamp=s=>s&&s.length===16?s.substring(5):s||'待定';
 function replay(i){
  if(i<0||i>=book.trades.length)return;
  const t=book.trades[i],q=qFor(t),all=t.legs,first=all[0],end=all.at(-1),a=account(),env=data.env[t.day];
  current=i;$('#prev').disabled=i===0;$('#next').disabled=i===book.trades.length-1;
  $('#picker').value=i;
  $('#position').textContent=people[id]+' · '+data.modes[mode]+' · 第 '+(i+1)+' / '+book.trades.length+' 笔';
  const hasTrigger=all.some(l=>l.trigger),w=book.daily[t.day],lastTrigger=all.findLast(l=>l.trigger);
  const realized=t.closed?`<b class="${hue(t.net)}">${t.net>0?'+':''}${num(t.net)} 元</b>`:'期末仍持有';
  const condition=t.test<0?'':t.test?'满足续持条件':'未满足续持条件';
  const title=esc(q.description.replace('沪深300昨在线上','沪深 300 昨收高于 20 日均线'));
  $('#timeline').innerHTML=`<div class="flex headlineRow">
   <div><strong>${stock(t.code)}</strong><span>　${t.code}　${t.which.map(esc).join('、')}</span></div><span>单笔净盈亏　${realized}</span></div>
   <div class="track">
    <div><small>01　开仓</small><b>${stamp(t.entry)}</b><span>${num(t.price,4)} 元 × ${num(t.size,0)} 股</span></div>
    <div><small>02　收盘判断</small><b>${condition||'沿用入场计划'}</b><span>收盘 ${num(t.close)} 元 · 均价 ${num(t.closeAvg,3)} 元</span></div>
    <div><small>03　${hasTrigger?'触发调整':'原定卖点'}</small><b>${hasTrigger?lastTrigger.why:stamp(t.plan)}</b><span>${hasTrigger?'最早执行 '+stamp(lastTrigger.due):'首笔卖出 '+(first?stamp(first.at):'未成交')}</span></div>
    <div><small>04　${t.closed?'清仓':'期末'}</small><b>${t.closed?stamp(end.at):'持仓计入净值'}</b><span>${all.length} 笔卖出 · 费用 ${num(t.cost)} 元</span></div>
   </div>
   <div class="logic"><b>本笔规则</b>　${title}</div>
   <div class="facts"><span>上涨占比 ${weight(env[0])}</span><span>市场均涨 ${val(env[1],2)}</span><span>首根成交额 ${num(t.amount)} 万元</span><span>收盘持仓 ${weight(1-w[1]/w[0])}</span></div>
   ${t.ref.length?`<div class="logic">入场前冻结的同行与前低　${t.ref.map(v=>stock(v.code)+' '+num(v.level)+' 元').join('　')}</div>`:''}`;
  $('#order').innerHTML=`<div class="flex"><h3>卖出明细</h3><small>原计划 ${t.plan||'尚未确定'} · 成交时间为五分钟区间起点</small></div>`+(all.map(l=>{
   const why=l.ref?`${stock(l.ref.code)} 收线 ${num(l.ref.price,3)} 低于前低 ${num(l.ref.level,3)}`:l.why;
   return `<div class="tradeRow"><span>${l.at}</span><span>${why}${l.at>l.due?' · 延后成交':''}</span><span>${num(l.px,4)} 元 × ${num(l.n,3)} 股</span><small>费用 ${num(l.fee)} 元</small></div>`;
  }).join('')||'<p>截至样本末日没有卖出成交，保留持仓并按收盘价计值。</p>');
  $('#record').innerHTML=`<p>每日只在 09:35 判断，信号价 ${num(t.signal)} 元。下一根开价须在信号价 ±1% 内且未触及涨跌停，按该时段均价模拟，买卖单根成交不超过该根成交量的 1%。买入当日不可卖，已有仓位沿用入场时的退出规则。</p>
   <p>收盘强势要求收盘价不低于买价和日均价，且距离日高不超过 1.5%。收盘盈利按价格判断，未扣单笔费用。周内回撤达到 3.5% 暂停新增。</p>
   ${a.quarters.filter(c=>c.cutoff).map(c=>`<div class="entryRule ${q===c?'chosen':''}"><b>${c.start}　至　${c.end}</b><small>选参至 ${c.cutoff} · 合格 ${num(c.eligible)} / ${num(c.tested)}</small><div>${esc(c.description)}</div></div>`).join('')||'<p>本方案的交易规则固定，排序模型按季度更新。</p>'}`;
  const url=new URL(location.href);
  for(const [k,v] of Object.entries({id,mode,date:t.entry.slice(0,10)}))url.searchParams.set(k,v);
  history.replaceState(null,'',url);
 }
 function selectTrade(date,trigger){
  $('#picker').innerHTML=book.trades.map((t,i)=>`<option value="${i}">${t.entry.slice(0,10)} · ${stock(t.code)}</option>`).join('');
  const n=trigger?book.trades.findLastIndex(t=>t.legs.some(l=>l.trigger)):book.trades.findIndex(t=>t.entry.slice(0,10)===date);
  replay(n<0?book.trades.length-1:n);
 }

 function choices(list){return list.map((v,i)=>`<option value="${i}">${v}</option>`).join('');}
 function renderGrid(){
  $('#row').innerHTML=choices(grid.row);$('#column').innerHTML=choices(grid.col);
  $('#caption').textContent=people[id]+' · 全期事后筛选 · 预算 '+weight(grid.weight)+' · 从图中点选一格';
  $('#labels').innerHTML=`<span>↓ ${grid.header}</span><span>→ ${grid.column}</span>`;
  $('#rowLabel').textContent=grid.header;$('#colLabel').textContent=grid.column;
  $('#ticks').innerHTML=[0,12,24,36,46].map(k=>`<span>${grid.col[k]}</span>`).join('');
  $('#budget').value=Math.round(100*grid.weight);
  reset();budget();
 }
 function reset(){
  $('#row').value=grid.top[0];$('#column').value=grid.top[1];draw();
 }
 function draw(){
  if(!grid||$('#page').hidden)return;
  const row=+$('#row').value,col=+$('#column').value,metric=$('#axis').value;
  const a=grid[metric],values=a.flat(),lo=Math.min(...values),hi=Math.max(...values);
  const c=$('#heat'),w=c.clientWidth,h=c.clientHeight,ratio=Math.min(3,window.devicePixelRatio||1);
  c.width=w*ratio;c.height=h*ratio;
  const ctx=c.getContext('2d'),cols=a[0].length,rows=a.length;
  ctx.scale(ratio,ratio);
  const dx=w/cols,dy=h/rows;
  const ink=getComputedStyle(document.documentElement).getPropertyValue('--ink');
  const dark=document.documentElement.dataset.theme==='dark';
  a.forEach((r,i)=>r.forEach((v,j)=>{
   const f=(v-lo)/(hi-lo||1),warm=f>.5,t=Math.abs(f-.5)*2;
   ctx.fillStyle=`hsl(${warm?10:168},${25+t*35}%,${dark?24+t*36:94-t*48}%)`;
   ctx.fillRect(j*dx,i*dy,dx-.45,dy-.45);
  }));
  ctx.strokeStyle=ink;ctx.lineWidth=1;ctx.beginPath();
  ctx.moveTo(0,(row+.5)*dy);ctx.lineTo(w,(row+.5)*dy);
  ctx.moveTo((col+.5)*dx,0);ctx.lineTo((col+.5)*dx,h);ctx.stroke();
  ctx.lineWidth=4;ctx.strokeStyle='#fff';ctx.strokeRect(dx*col+1,dy*row+1,dx-2,dy-2);
  ctx.lineWidth=1.6;ctx.strokeStyle='#182324';ctx.strokeRect(dx*col+1,dy*row+1,dx-2,dy-2);
  $('#low').textContent='较低 '+pct(lo,2);$('#high').textContent='较高 '+pct(hi,2);
  const z=k=>grid[k][row][col],data0=data.models[id].timing,nb=data0.raw.around;
  const key=z('count')>=72&&z('risk')>=-.04?'符合基础筛选':'未通过笔数或回撤筛选';
  const clear=data0.steady?'五种成交条件都合格时，按最差周均收益排名的首位在基础模拟下为 '+pct(data0.steady.results[0].ret)+'。':'五种成交条件下均满足笔数和回撤要求的方案为零。';
  $('#scenario').innerHTML=`<div class="results">
   <span>周均收益 ${val(z('ret'))}</span><span>周均回撤 ${val(z('risk'))}</span>
   <span>晚五分钟 ${val(z('delay'))}</span><span>双倍滑点 ${val(z('cost'))}</span>
   <span>最深周内回撤 ${val(z('worst'),2)}</span><span>最大回撤 ${val(z('mdd'),2)}</span></div>
   <p>清仓 ${z('count')} 次，${key}。</p><p class="muted">最高组附近共 ${nb.n} 个时点组合，周均收益中位数 ${pct(nb.ret[1])}，${nb.met} 个同时达标。${clear}</p>`;
 }
 function budget(){
  const b=+$('#budget').value,item=grid.budgets[b-30];
  $('#weight').textContent=b+'%';
  $('#capital').innerHTML=`<span>固定历史最高组卖点</span><span>清仓 ${item.n} 次</span><span>周均收益 ${val(item.ret)}</span><span>周均回撤 ${val(item.dd)}</span><span>晚五分钟 ${val(item.delay)}</span><span>全程最大回撤 ${val(item.mdd,2)}</span>`;
 }
 const stories={
  moon:['封板是否值得多等一天？','赛事报道提到封板续持和未封后次日退出，未给出统一触发时刻。','买入日未封板，次日开盘退出。收盘仍封板，则从次日起看每根五分钟线，一旦收线不再封板，在下一根尝试退出，最迟第 4 日 14:30。','全部次日 09:30 退出。','https://xueqiu.com/1997137383/370898500','赛事报道索引'],
  bibabu:['弱开转强失败，先减半有用吗？','工作台预案提到缩量低开、修复失败时减半，反抽后走弱退出余仓。','仅在弱开转强分支，若次日低开，首根量低于买入日首根，且收线低于昨收与时段均价，下一根减半。重新站上开盘和均价后再失守二者，退出余仓。','弱开转强次日 14:30 退出，其他分支次日开盘退出。','https://github.com/TravelStocks/bibabu-trading-lab/blob/b338a9bc3687172b1a4aa30e2048376e2e68311e/plan.js#L89','工作台预案'],
  laiqu:['同行先跌破前低，要跟着退出吗？','上游研究程序保留两只同行作为参照，按五分钟收线判断是否破位。','入场前固定同行中成交额和涨幅领先的股票，排除自身。任一参照收线跌破入场前一日低点，下一根尝试退出。买入当日触发则顺延至次日。','统一第 3 日 14:30 退出。','https://github.com/TravelStocks/Laiquyouxin-Plan/blob/8ff979245d8dab10e662083ea8a7809571bed2cd/app.js#L209','上游研究规则']
 };
 function evidence(){
  const m=data.models[id],b=account(id,'branch'),r=account(id,'branchBase'),x=m.comparisons.branch;
  const [headline,source,rule,base,url,label]=stories[id];
  const pp=v=>(100*v).toFixed(3);
  $('#context').innerHTML=`<h3>${people[id]} · ${headline}</h3><p>${source} <a class="link" href="${url}" rel="noopener" target="_blank">${label} ↗</a></p>
   <p><b>参照账户</b>　${base}</p><p><b>退出假设</b>　${rule}</p>
   <div class="band"><span>参照周均 ${val(r.stats.ret)}</span><span>调整后周均 ${val(b.stats.ret)}</span><span>调整后周均回撤 ${val(b.stats.dd)}</span><span>额外信号触发卖出 ${b.triggered} 笔</span></div>
   <p>周均收益相差 <b>${pp(x.delta)} 个百分点</b>，按四周一组重抽样的 95% 区间为 ${pp(x.marginal[0])} 至 ${pp(x.marginal[1])} 个百分点。区间包含零，无法确定该调整能改善收益。</p>
   <p class="muted">以上是二手个案或研究预案的量化假设。模拟采用五分钟均价和成交量上限，无法还原交易者本人的指令。</p>`;
 }
 function matrix(){
  const metric=$('#field').value;
  const html=groups.map(([group,options])=>`<tr class="group"><th colspan="4">${group}</th></tr>`+options.map(v=>{
   const caption=data.modes[v];
   const cells=ids.map(p=>{
    const item=account(p,v),x=item.stress[metric]?.ret??item.stats[metric];
    return `<td><button data-person="${p}" data-mode="${v}" aria-pressed="${p===id&&mode===v}" aria-label="${people[p]}，${caption}，${pct(x)}">${val(x,['total','mdd','worst'].includes(metric)?2:3)}</button></td>`;
   }).join('');
   return `<tr class="${mode===v?'active':''}"><th scope="row"><button data-mode="${v}" aria-pressed="${mode===v}">${caption}</button></th>${cells}</tr>`;
  }).join('')).join('');
  $('#matrix').innerHTML=`<table><thead><tr><th>方案</th>${ids.map(p=>`<th scope="col">${people[p]}</th>`).join('')}</tr></thead><tbody>${html}</tbody></table>`;
 }
 function checks(){
  const a=account(),s=a.stats,r=a.stress,key=id+'-'+mode;
  const group=paired.prior,leader=group.rows.reduce((x,y)=>x.ret>y.ret?x:y);
  const cases=[['原成交',s.ret],['晚五分钟',r.delay.ret],['双倍滑点',r.cost.ret],['成交上限减半',r.small.ret],['缺额不利成交',r.missing.ret],['最好两周记零',a.minusTwo]];
  $('#checks').innerHTML=`<h3>${people[id]} · ${data.modes[mode]} · 成交条件变化后的周均收益</h3>
    <div class="stress">${cases.map(([n,x])=>`<div><small>${n}</small>${val(x)}</div>`).join('')}</div>
    <p>分年收益　${a.annual.map((v,i)=>`${2024+i} 年 ${val(v,2)}`).join('　')}　累计 ${val(s.total,2)}</p>
    <p>${s.breaches} 周的周内回撤超过 4%，最深周内回撤 ${val(s.worst,2)}。全程最大回撤 ${val(s.mdd,2)}。${s.open?'期末仍持有一只股票，计入浮动盈亏。':''}</p>
    <p>共 ${a.imputed} 笔成交涉及成交额补估。压力测试将这类买入改按时段最高价、卖出改按最低价，从头重算。</p>
    <details><summary>602 种卖点中挑最高，能否证明有改善？</summary>
    <p>固定首选形态和 50% 预算后，${people[id]} 的参照周均收益为 ${pct(group.rows[group.ref].ret)}，本组未加笔数和回撤限制时最高为 ${pct(leader.ret)}。该行相对参照的同时区间为 ${leader.joint.map(x=>(x*100).toFixed(3)).join(' 至 ')} 个百分点。</p>
    <p>每次按四周一组重抽 156 周，同时对照全部 602 行，重复 10,000 次。没有一种卖点的差值区间完全在零以上。此项未校正此前多轮研究对候选条件的筛选。</p></details>`;
  $('#files').innerHTML=`<div><b>${people[id]} · ${data.modes[mode]}</b>${link(key+'-fills.csv','模拟成交')+link(key+'.json','持仓与卖点')+link(id+'-grid.json','卖点分布')}</div>
    <div><b>复核数据</b>${link('report.json','全部账户')+link(id+'-paired.json','卖点配对比较')+link('ledger.json','独立对账')}</div>`;
 }


 function error(){
  $('#notice').hidden=false;$('#page').hidden=true;
  $('#notice').innerHTML='<span>历史记录载入失败或版本不一致。</span><button id="retry">重新读取</button>';
  $('#retry').onclick=()=>location.reload();
 }
 async function choose(person,method,scroll='',trigger=false){
  const id0=++nonce;
  $('#page').setAttribute('aria-busy','true');
  try{
   const [b,g,r]=await Promise.all([asset(person+'-'+method),asset(person+'-grid'),asset(person+'-paired')]);
   if(id0!==nonce)return;
   if(b.daily.length!==data.days.length||!b.trades.length||b.trades.length!==account(person,method).entries)throw Error('Incomplete');
   book=b;grid=g;paired=r;id=person;mode=method;
   heading();selectTrade(id0===1?query.get('date'):null,trigger);matrix();checks();evidence();
   $('#notice').hidden=true;$('#page').hidden=false;$('#page').setAttribute('aria-busy','false');
   renderGrid();
   const hash=location.hash,allowed=['#trade','#clock','#study','#all','#sources'];
   const to=scroll||(id0===1&&allowed.includes(hash)?hash:'');
   if(to){
    const url=new URL(location.href);url.hash=to.startsWith('#')?to:'';history.replaceState(null,'',url);
    requestAnimationFrame(()=>$(to).scrollIntoView({block:'start'}));
   }
  }catch{if(id0===nonce)error();}
 }
 async function init(){
  data=await asset('report');
  if(Object.hasOwn(data.modes,query.get('mode')))mode=query.get('mode');
  $('#method').innerHTML=groups.map(([name,list])=>`<optgroup label="${name}">${list.map(k=>`<option value="${k}">${data.modes[k]}</option>`).join('')}</optgroup>`).join('');
  $('#method').onchange=e=>choose(id,e.target.value);
  $('#systems').onclick=e=>{const b=e.target.closest('[data-id]');if(b)choose(b.dataset.id,mode);};
  $('#matrix').onclick=e=>{const b=e.target.closest('[data-mode]');if(b)choose(b.dataset.person||id,b.dataset.mode,'.mode');};
  $('#example').onclick=()=>choose(id,'branch','#trade',true);
  $('#prev').onclick=()=>replay(current-1);$('#next').onclick=()=>replay(current+1);
  $('#picker').onchange=e=>replay(+e.target.value);
  $('#field').onchange=matrix;
  $('#row').onchange=$('#column').onchange=$('#axis').onchange=draw;
  $('#heat').onclick=e=>{
   const box=e.target.getBoundingClientRect();
   $('#row').value=Math.max(0,Math.min(grid.row.length-1,Math.floor((e.clientY-box.top)*grid.row.length/box.height)));
   $('#column').value=Math.max(0,Math.min(grid.col.length-1,Math.floor((e.clientX-box.left)*grid.col.length/box.width)));
   draw();
  };
  $('#reset').onclick=reset;$('#budget').oninput=budget;
  $('#restore').onclick=()=>{$('#budget').value=Math.round(grid.weight*100);budget();};
  await choose(id,mode);
  new ResizeObserver(draw).observe($('#heat'));
 }
 init().catch(error);
})();
