'use strict';
(()=>{
 const $=q=>document.querySelector(q),all=q=>[...document.querySelectorAll(q)];
 const query=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const groups=[['同一市场和预算',['retry','skip','fixed','prior']],['按季验证',['walk','base','guard','freeze']],['事后筛选',['clock','best','low','robust','risk','replace','compact','omit']]];
 const hints={
  retry:'每季开始前比较 88 种递补规则。首选未过筛，允许另一种排序的第一名按同一门槛递补。',
  skip:'沿用逐季递补组的首选和门槛，首选未通过时不再看备选。只有是否递补发生改变。',
  fixed:'只用季前数据，在 24 种选股规则中重选。沿用 50% 预算、首选形态与预测卖点。',
  prior:'原预测排序与卖点。固定 50% 预算，上涨占比至少 55%，均涨低于 1.25%。',
  walk:'最多回看 360 个交易日，从 4,608 种选股、择时、预算和卖点组合中逐季选择。',
  base:'逐季联合调整的对照组。只使用原预测和同业联动两种排序，关闭首名筛选。',
  guard:'逐季联合调整。训练时额外要求三种成交条件都盈利，且各自全程最大回撤不超过 20%。',
  freeze:'沿用 2024 年首季前选出的组合，五个选股模型仍每季更新。',
  clock:'复现上一轮在完整样本中找到的高收益组合，用于检查选股变化。',
  best:'每个系统在 124,416 组参数中选出周均回撤达标、至少清仓 72 次的最高收益组。',
  low:'主网格中额外限制单票预算不高于 70%，成交价波动可能令实际比例偏离预算。',
  robust:'五种情境均要求清仓至少 72 次且周均回撤达标，比较每组最差的周均收益。',
  risk:'五种情境分别要求全程回撤不超过 20%、周均回撤合格、清仓至少 72 次。预算不高于 70%。',
  replace:'锁定上轮最高组的环境、预算和卖点，试验 88 种递补方案。',
  compact:'锁定上轮最高组的环境和卖点，在预算 50%、60%、70% 中筛选递补方案。',
  omit:'沿用低预算递补的首选、门槛、预算和卖点，取消递补。'};
 let id=ids.includes(query.get('id'))?query.get('id'):'moon',mode=Object.hasOwn(hints,query.get('mode'))?query.get('mode'):'retry';
 let data,book,pairs,summary,index=0,token=0,axis='nav',line,peer,selected=[],focus=155;
 const cache=new Map(),a=(k=mode,p=id)=>data.models[p].accounts[k],name=k=>data.modes[k];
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
  if(line)draw();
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
 function heading(){
  document.documentElement.dataset.who=id;
  document.title=people[id]+' · 选股与递补';
  for(const x of all('.brand,.back'))x.href='../../?who='+id;
  $('#rules').href='../selection/?id='+id;
  $('#exits').href='../exits/?id='+id;
  const execution=$('#execution');
  if(execution)execution.href='../execution/?id='+id;
  $('#method').value=mode;
  const after=groups[2][1].includes(mode);
  $('#note').classList.toggle('warn',after);
  $('#note').textContent=(after?'事后对照 · ':'')+hints[mode];
  $('#systems').innerHTML=ids.map(p=>{
   const b=a(mode,p),s=b.stats;
   return `<button data-id="${p}" aria-pressed="${id===p}"><span class="flex"><strong>${people[p]}</strong><small>${b.entries} 次开仓</small></span><span class="primary">${val(s.ret)}<small>周均收益</small></span><span class="flex"><small>周均回撤 <b>${pct(s.dd,2)}</b></small><small>最大回撤 <b>${pct(s.mdd,2)}</b></small></span></button>`
  }).join('');
  history.replaceState(null,'','?id='+id+'&mode='+mode+location.hash);
 }
 const baseFor=()=>pairs[id][mode]?.base||({prior:'fixed',skip:'retry',omit:'compact',clock:'best',guard:'walk',risk:'robust',freeze:'walk',low:'best',base:'walk'}[mode]||'prior');
 function compare(){
  peer=baseFor();
  const retry=['retry','compact','omit','skip'].includes(mode);
  const b=a(),s=b.stats,j=a(peer),p=pairs[id][mode],rev=pairs[id][peer],t=summary.accounts[id+'-'+mode];
  const ci=p?p.ci:rev?.base===mode?rev.ci.map(x=>-x).reverse():null;
  const changes=p||(rev?.base===mode?rev:null);
  $('#question').textContent=retry?'首选没过筛，递补有用吗？':'这套规则改善了收益吗？';
  $('#compareNote').textContent=retry?`两组只有递补开关不同。${changes.dates} 天递补通过，其中 ${changes.buys} 天实际模拟开仓。`:'按同一组日历周比较，起始资金均为 10 万元。';
  $('#legend').innerHTML=`<span class="mainKey">${name(mode)}</span><span class="baseKey">${name(peer)}</span>`;
  const diff=s.ret-j.stats.ret;
  $('#effect').innerHTML=`<small>周均收益差 · 当前方案减对照</small><p class="effectValue">${pp(diff)} <small>个百分点</small></p>
   <div class="row11"><span>当前方案</span>${val(s.ret)}</div><div class="row11"><span>对照方案</span>${val(j.stats.ret)}</div>
   <div class="row11"><span>均延迟五分钟后的差值</span><b>${pp(b.stress.delay.ret-j.stress.delay.ret)} 个百分点</b></div>
   <p class="muted">${ci?`差值的 95% 区间为 ${pp(ci[0])} 至 ${pp(ci[1])} 个百分点。${ci[0]<=0&&ci[1]>=0?'区间包含零，无法确认改善。':'未校正多次比较。'}`:'两组可能同时调整多个条件，差值不能单独归因于某一规则。'}</p>`;
  $('#stability').innerHTML=metric('剔除最好的五周',val(t.minusFive))+metric('最差一周收益',pct(t.worst,2))+metric('最大周内回撤',pct(s.worst,2))+metric('周内回撤超 4%',s.breaches+' 周')+metric('买卖晚五分钟',val(b.stress.delay.ret));
  $('#checks').innerHTML=table(['成交情境','周均收益','周均回撤','全程最大回撤','清仓','平均收盘仓位'],[
   ['正常模拟',s],['滑点翻倍',b.stress.cost],['买卖各晚五分钟',b.stress.delay],['均价也限幅 · 事后',b.stress.band],['单根成交上限减半',b.stress.small],['涨停价预留',b.stress.reserve],['补估成交取不利价',b.stress.missing],['放弃首根补估信号',b.firstBar.stats]
  ].map(([k,v])=>[k,val(v.ret),pct(v.dd),pct(v.mdd,2),v.count,wt(v.exposure)]));
  $('#context').textContent=`首根成交额补估涉及 ${b.firstBar.excluded.length} 个拟选交易日。周均收益的四周区块重采样 95% 区间为 ${pct(t.ci95[0])} 至 ${pct(t.ci95[1])}。共 2 万次，未重新选参或做多重比较校正。年度内周平均收益按周五归年，${Object.entries(t.annual).map(([k,v])=>k+' 年 '+pct(v)).join('，')}。`;
  const points=key=>{let n=1;return a(key).weekly.map(([r,d])=>{n*=1+r;return [n-1,d]})};
  line=[points(mode),points(peer)];draw();
 }
 function draw(){
  if(!line)return;
  const el=$('#graph'),ctx=el.getContext('2d'),w=el.clientWidth,h=el.clientHeight;
  if(!w||!h)return;
  const scale=Math.min(3,devicePixelRatio||1);
  el.width=Math.round(w*scale);el.height=Math.round(h*scale);ctx.scale(scale,scale);
  const prop=getComputedStyle(document.documentElement),tone=k=>prop.getPropertyValue('--'+k).trim(),k=axis==='nav'?0:1;
  const values=line.flatMap(v=>v.map(t=>t[k])),low=Math.min(0,...values),hi=Math.max(0,...values),spread=Math.max(.001,hi-low);
  const l=49,r=w-12,t=12,b=h-29,X=i=>l+(r-l)*i/155,Y=v=>b-(b-t)*(v-low)/spread;
  const mark=(x1,y1,x2,y2,hue)=>{ctx.strokeStyle=hue;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke()};
  ctx.font='12px "Segoe UI",sans-serif';ctx.textBaseline='middle';ctx.fillStyle=tone('minor');ctx.textAlign='right';
  for(let i=0;i<=4;i++){
   const v=low+i*spread/4,y=Y(v);
   ctx.fillText((100*v).toFixed(spread<.1?1:0)+'%',l-8,y);mark(l,y,r,y,tone('hair'));
  }
  mark(l,Y(0),r,Y(0),tone('line'));
  ctx.textAlign='left';
  [0,52,104].forEach((i,j)=>{ctx.fillText(2024+j+' 年',X(i)+3,b+17);mark(X(i),t,X(i),b,tone('line'))});
  mark(X(focus),t,X(focus),b,tone('minor'));
  for(const n of [1,0]){
   const color=tone(n?'gold':'accent');
   ctx.strokeStyle=color;ctx.lineJoin='round';ctx.lineWidth=n?1.65:2.1;
   if(n)ctx.setLineDash([5,3]);
   ctx.beginPath();line[n].forEach((p,i)=>i?ctx.lineTo(X(i),Y(p[k])):ctx.moveTo(X(i),Y(p[k])));ctx.stroke();ctx.setLineDash([]);
   ctx.beginPath();ctx.arc(X(focus),Y(line[n][focus][k]),3.5,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();
  }
  const monday=new Date(Date.UTC(2024,0,1+7*focus)).toISOString().slice(0,10);
  $('#reading').textContent=`${monday} 当周 · ${k?'周内最大回撤':'截至周末累计收益'}　当前 ${pct(line[0][focus][k],2)}　对照 ${pct(line[1][focus][k],2)}`;
  $('#week').setAttribute('aria-valuetext',$('#reading').textContent);
 }
 function options(){
  const s=$('#scope'),had=s.value;
  const sets=[['backup','递补通过',t=>t?.[4]?.[1]],['miss','首选被拒',t=>t?.[3]&&!t[3][1]],['bought','模拟开仓',(_,i)=>book.daily[i][6]==='开仓'],['other','信号未买',(_,i)=>book.daily[i][5]&&book.daily[i][6]!=='开仓'],['all','全部日期',()=>true]];
  const avail=sets.map(([k,v,fn])=>[k,v,book.why.map((t,i)=>fn(t,i)?i:-1).filter(i=>i>=0)]).filter(row=>row[2].length);
  s.innerHTML=avail.map(([k,v,arr])=>option(k,v+' '+arr.length)).join('');
  s.value=avail.some(([k])=>k===had)?had:avail[0][0];
  s.onchange=()=>{
   selected=avail.find(t=>t[0]===s.value)[2];
   $('#day').innerHTML=selected.map(i=>option(i,data.days[i])).join('');
   go(selected.at(-1));
  };s.onchange();
 }
 const fmtRank=x=>x<0?'不足 20 日':(x*100).toFixed(1)+'%';
 function gateText(raw,g,n){
  const q=raw[2],today=raw[7],f=i=>fmtRank(q[i]);
  const reasons=['本组不设首选门槛。',`延迟收益历史分位 ${f(0)}，要求 ≥ 20%。`,`延迟收益历史分位 ${f(0)}，要求 ≥ 40%。`,
   `较低收益历史分位 ${f(1)}，要求 ≥ 20%。`,`较低收益历史分位 ${f(1)}，要求 ≥ 40%。`,
   `亏损风险历史分位 ${f(2)}，要求 ≤ 80%。`,`敏感度历史分位 ${f(4)}，要求 ≤ 80%。`,`敏感度历史分位 ${f(4)}，要求 ≤ 60%。`,
   `盈利机会历史分位 ${f(3)}，要求 ≥ 20%。`,`当日延迟、较低收益名次值为 ${fmtRank(today[0])}、${fmtRank(today[1])}，两者均须 > 50%。`,
   `当日亏损风险名次值 ${fmtRank(today[2])}，要求 ≤ ${fmtRank((n-Math.floor(n/5))/n)}。`,
   `延迟历史分位 ${f(0)}，要求 ≥ 20%。敏感度历史分位 ${f(4)}，要求 ≤ 80%。`];
  return reasons[g];
 }
 function showStock(raw,title,route,gate,n){
  const [c,ok,rank,values,pos,cash,approx,local]=raw;
  return `<article><div class="flex"><small>${title} · ${route}</small><b class="${ok?'pass':'fail'}">${ok?'通过':'未通过'}</b></div>
    <h3>${esc(book.names[c])} <small>${c}</small></h3>
    <p class="gate">${gateText(raw,gate,n)}</p><p class="muted">首根成交 ${money(cash)} 万元${approx?'（补估）':''} · 原排序名次值 ${fmtRank(pos)}</p>
    <div class="scroll">${table(['预测项','原始分','当日名次值','历史分位'],['延迟收益','两者较低收益','亏损风险','盈利机会','时点敏感度'].map((label,i)=>[label,values[i].toFixed(4),fmtRank(local[i]),fmtRank(rank[i])]))}</div>
   </article>`;
 }
 function go(d){
  if(!selected.includes(d))return;
  index=d;$('#day').value=d;
  $('#prev').disabled=d===selected[0];$('#next').disabled=d===selected.at(-1);
  const day=data.days[d],q=a().quarters.find(t=>t.start<=day&&day<=t.end);
  const [n,yes,orig,first,second]=book.why[d],[nav,cash,,hold,,code,state]=book.daily[d],env=data.env[d];
  const stage=n<0?'本季暂停':!yes?'市场未通过':!n?'未找到符合条件的候选':!code?'未通过选股门槛':state;
  const what=c=>c?esc(book.names[c])+' '+c:'空仓';
  $('#snapshot').innerHTML=`<div class="flex"><h3>${day} · ${n<0?'暂停':q.pattern} · ${stage}</h3><small>形态与金额合格 ${Math.max(n,0)} 只</small></div>
   <p>上涨占比 ${pct(env[0],2).replace('+','')}，等权均涨 ${pct(env[1],2)}，沪深 300 昨收相对 20 日均线 ${pct(env[3],2)}。</p>
   ${n<0?'':`<p>要求${q.climate}，首根成交至少 ${money(q.liquidity)} 万元。${q.guard}。</p>`}
   ${orig?`<p class="muted">按原排序，池内首名为 ${what(orig)}。只在首选被筛掉且方案允许时，才考查一个备选。</p>`:''}`;
  $('#step').innerHTML=first?showStock(first,'首选',q.rank,(q.books?.[0]??q.rule[0])%12,n)+(second?showStock(second,'备选',q.alternate,q.books[1]%12,n):`<div class="ruleText"><h3>${first[1]?'首选过筛':'本次不递补'}</h3><p>${q.guard}。</p><p>当日名次值越大，表示这一项在候选中得分越高。历史分位与该排序过去 120 个交易日的首名比较。亏损风险和时点敏感度越低越好。</p></div>`):'';
  const tr=book.trades.find(t=>t.day===d);
  $('#outcome').innerHTML=`<h3>${code?'拟选 '+what(code):'当日无新增信号'} · 预算 ${wt(q.weight)}</h3>
    ${tr?`<p>${tr.which.join('、')} · 信号价 ${tr.signal.toFixed(2)} 元，09:35 起模拟买入 ${money(tr.size)} 股，均价 ${tr.price.toFixed(3)} 元。</p><p>卖出规则为${q.exit}。${tr.plan?'计划 '+tr.plan+' 起退出。':''}${tr.closed?`实际 ${tr.legs.at(-1).at} 清仓，净盈亏 ${money(tr.net)} 元。`:'样本末仍有持仓。'}</p>`:code?`<p>未开仓，原因为${state}。</p>`:''}
    <p class="muted">收盘持仓 · ${what(hold)}　现金 ${money(cash)} 元　总权益 ${money(nav)} 元</p>`;
  $('#steps').hidden=!tr;$('#steps').open=false;
  $('#legs').innerHTML=tr?table(['模拟卖出','最早可卖时点','申请股数','成交股数','均价','费用 / 元'],tr.legs.map(x=>[x.at,x.due,money(x.want),money(x.n),x.px.toFixed(3),money(x.fee)])):'';
 }

 function details(){
  const b=a(),f=b.flow,meta=data.models[id].analysis;
  $('#funnel').innerHTML=metric('市场通过',f.market+' 天')+metric('有候选',f.ranked+' 天')+metric('首选被拒',f.rejected+' 天')+metric('递补通过',f.switched+' 天')+metric('实际模拟开仓',b.entries+' 次');
  $('#how').textContent=b.quarters[0].cutoff?(mode==='skip'?'使用允许递补组的训练记录，只关闭实际递补。':'只使用截止日及之前的数据。各季持仓沿用开仓日卖出规则。'):mode==='prior'?'原始基准固定规则，排序模型仍每季重训。':'全期事后筛选，表中各季重复同一组参数。';
  $('#quarters11').innerHTML=table(['生效日','选参截止','合格 / 比较','预算','当季开仓规则'],b.quarters.map(q=>[q.start,q.cutoff||'—',q.tested?q.eligible+' / '+q.tested:'—',wt(q.weight),`<span class="long">${q.description}</span>`]));
  $('#howMany').textContent=`${people[id]} · 主网格 ${money(meta.tested)} 组，2,592 种入场配置对应 ${money(meta.unique)} 条不同选股序列。主网格和递补试验分别比较。`;
  $('#accounts').innerHTML=table(['方案','周均收益','周均回撤','延迟五分钟','剔除最佳五周','最大回撤','清仓数'],groups.flatMap(([label,keys])=>keys.map(k=>{
   const x=a(k),s=x.stats;
   return [`<button class="jump" data-mode="${k}" aria-pressed="${mode===k}">${label==='事后筛选'?'事后 · ':''}${name(k)}</button>`,val(s.ret),pct(s.dd),val(x.stress.delay.ret),val(summary.accounts[id+'-'+k].minusFive),pct(s.mdd,2),s.count];
  })));
  $('#accounts [aria-pressed=true]').closest('tr').classList.add('active');
  $('#downloads').innerHTML=[[id+'-'+mode+'-fills.csv','本账户交割单'],[id+'-'+mode+'.json','逐日选股记录'],['report.json','全部账户'],['training.json','训练边界'],['ledger.json','独立账本'],['stability.json','周收益检验'],['pairs.json','配对检验']].map(([p,n])=>`<a class="link" href="./${p}" download>${n} ↓</a>`).join('');
 }
 function error(){
  $('#page').hidden=true;$('#notice').hidden=false;
  $('#notice').innerHTML='<p>这次没能读取完整的复盘数据。</p><button id="reload">重新加载</button>';
  $('#reload').onclick=()=>location.reload();
 }
 async function render(){
  const seq=++token;$('#page').setAttribute('aria-busy','true');
  try{
   const payload=await load(id+'-'+mode);
   if(seq!==token)return;
   book=payload;$('#notice').hidden=true;$('#page').hidden=false;
   heading();compare();details();options();$('#page').removeAttribute('aria-busy');
  }catch(e){if(seq===token){console.error(e);error()}}
 }
 async function init(){
  [data,pairs,summary]=await Promise.all(['report','pairs','stability'].map(load));
  $('#method').innerHTML=groups.map(([label,keys])=>`<optgroup label="${label}">${keys.map(k=>option(k,name(k))).join('')}</optgroup>`).join('');
  $('#method').onchange=e=>{mode=e.target.value;render()};
  $('#systems').onclick=e=>{const b=e.target.closest('button');if(b){id=b.dataset.id;render()}};
  $('#accounts').onclick=e=>{const b=e.target.closest('button');if(b){mode=b.dataset.mode;render();scrollTo(0,0)}};
  $('#day').onchange=e=>go(+e.target.value);
  $('#prev').onclick=()=>go(selected[selected.indexOf(index)-1]);
  $('#next').onclick=()=>go(selected[selected.indexOf(index)+1]);
  $('#week').oninput=e=>{focus=+e.target.value;draw()};
  $('#graph').onclick=e=>{focus=Math.min(155,Math.max(0,Math.round(155*(e.offsetX-49)/(e.target.clientWidth-61))));$('#week').value=focus;draw()};
  for(const el of all('[data-axis]'))el.onclick=()=>{
   axis=el.dataset.axis;
   for(const btn of all('[data-axis]'))btn.setAttribute('aria-pressed',btn===el);
   draw();
  };
  new ResizeObserver(draw).observe($('#graph'));
  await render();
 }
 init().catch(e=>{console.error(e);error()});
})();
