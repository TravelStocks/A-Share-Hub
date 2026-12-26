'use strict';
(()=>{
 const $=s=>document.querySelector(s), ids=['moon','bibabu','laiqu'],people=['乌江望月','比巴卜作手','来去由心'];
 const query=new URL(location.href).searchParams;
 let id=ids.includes(query.get('id'))?query.get('id'):'moon',mode='rolling',unit='amounts';
 const pp=()=>people[ids.indexOf(id)];
 let pack,phases,surface,contexts,caseRow,series,list=[],request=0;
 const cache=new Map();
 const fetchData=k=>{
  if(!cache.has(k))cache.set(k,fetch('./'+k+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{
   if(!r.ok)throw Error('HTTP '+r.status);
   return r.json();
  }).catch(e=>{cache.delete(k);throw e;}));
  return cache.get(k);
 };
 const num=(x,d=2)=>x.toLocaleString('zh-CN',{maximumFractionDigits:d});
 const pct=(x,d=2)=>(x>0?'+':'')+(x*100).toFixed(d)+'%';
 const color=x=>x>0?'up':x<0?'down':'neutral';
 const sign=x=>Math.abs(x)<.005?'0':(x>0?'+':'')+num(x);
 const text=s=>String(s).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
 const value=(x,d=3)=>`<b class="${color(x)}">${pct(x,d)}</b>`;
 const money=x=>Math.abs(x)<.005?'<b>0 元</b>':`<b class="${color(x)}">${sign(x)} 元</b>`;
 const link=(file,label)=>`<a class="link" href="./${file}" download>${label} ↓</a>`;
 const names=['买入当天','隔夜跳空','后续日内','交易费用','净盈亏'];
 const segments=['sameDay','overnight','later','costs','net'];
 const price=v=>Math.abs(v)<.0005?'0':(v>0?'+':'')+num(v,3);
 const choices=['prior','open','late','two','four','clock','trail','rolling','fast','swing','smart','free','guard'];
 const explain={
  prior:'沿用上一轮 09:35 的候选、预算和卖点，作为比较基准。',
  open:'沿用原候选和预算，次日 09:30 开始卖出，卖不完再顺延。',
  late:'沿用原候选和预算，次日 14:30 开始卖出。',
  two:'沿用原候选和预算，在买入后第 2 个交易日 14:30 开始卖出。',
  four:'沿用原候选和预算，在买入后第 4 个交易日 14:30 开始卖出。',
  clock:'沿用原候选和预算，买入时比较四种持仓期限的预测分，锁定计划卖点。',
  trail:'买入时选定期限。次日起收线较跟踪高点回落 3.5%，下一时段提前卖出。',
  rolling:'沿用原候选和预算，每季用过去 240 个交易日决定是否更换卖点。',
  fast:'重新选择形态、时机、排序和预算，只比较次日早盘和下午两种卖法。',
  swing:'重新选股与确定预算，只比较第 2、第 4 个交易日下午卖出。',
  smart:'重新选股与确定预算，仅比较按预测择期和加入回撤退出两组。',
  free:'同时比较全部入场与六种卖点，沿用每季度开始前的选择。',
  guard:'预算不超过 50%，训练期原成交、加倍滑点与延迟均需盈利，基础最大回撤不超过 20%。'
 };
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
 function cards(){
  document.documentElement.dataset.who=id;
  $('#mode').value=mode;$('#basis').textContent=explain[mode];
  $('#systems').innerHTML=ids.map((p,i)=>{
   const r=pack.models[p].accounts[mode].stats;
   return `<button data-id="${p}" aria-pressed="${id===p}"><span class="flex"><strong>${people[i]}</strong><small>${r.count} 笔</small></span><span class="primary">${value(r.ret)}<small>周均收益</small></span>
    <span class="flex"><small>周均回撤 <b>${pct(r.dd)}</b></small><small>全程最大回撤 <b>${pct(r.mdd)}</b></small></span></button>`;
  }).join('');
  const all=Object.values(pack.models).flatMap(m=>Object.values(m.accounts));
  $('#aim').textContent=`${all.filter(a=>a.stats.ret>=.018&&a.stats.dd>=-.04).length} / ${all.length} 个账户同时达到周均收益 ≥ 1.8% 和周均回撤 ≥ −4%。每户本金 10 万元，空仓周计入。`;
  $('#rules').href='../events/?id='+id+'#logic';$('.back').href='../events/?id='+id;$('.brand').href='../../?who='+id;
  const selection=$('#selection');
  if(selection)selection.href='../selection/?id='+id;
 }
 function explainPnL(){
  const compared=phases.round8[id+'-'+mode],ref=phases.round8[id+'-prior'];
  const series=[compared[unit],ref[unit]];
  const max=Math.max(...series.flatMap(s=>segments.map(k=>Math.abs(s[k]))),1e-8);
  const display=n=>unit==='amounts'?sign(n):Math.abs(n)<.000005?'≈0%':pct(n,3);
  $('#subtitle').textContent=pp()+' · '+pack.variants[mode]+' · '+(unit==='amounts'?'单位为元':'占开仓前权益的平均比例');
  const rows=segments.map((k,i)=>{
   const [a,b]=series.map(s=>s[k]);
   const bars=[a,b].map((v,j)=>{
    const width=Math.abs(v)/max*49;
    return `<rect x="${v<0?50-width:50}" y="${j?20:5}" width="${width}" height="${j?5:12}" class="${j?'previous':color(v)}"/>`;
   }).join('');
   return `<div class="axis"><span>${names[i]}</span><svg aria-hidden="true" viewBox="0 0 100 30" preserveAspectRatio="none"><path d="M50 0V30"/>${bars}</svg><b class="${color(a)}">${display(a)}</b><span>${display(b)}</span></div>`;
  }).join('');
  const share=compared.entries?100*compared.split/compared.entries:0;
  $('#contribution').innerHTML=`<div class="axis hint"><span>持仓阶段</span><span>← 亏损　　　　　　　盈利 →</span><span>当前方案</span><span>上轮原方案</span></div>${rows}
    <div class="band"><span>平均持仓 <b>${num(compared.meanDaysHeld)} 天</b></span><span>胜率 <b>${num(100*compared.winRate)}%</b></span><span>分批卖出 <b>${num(share,1)}%</b></span><span>累计收益 ${value(caseRow.stats.total,2)}</span></div>`;
 }
 function matrix(){
  const key=$('#measure').value;
  const lines=choices.map((v,n)=>{
   const label=n===0?'沿用 09:35 选股与预算':n===8?'逐季重选买卖规则':'';
   const title=label?`<tr class="group"><th colspan="4">${label}</th></tr>`:'';
   return title+`<tr class="${mode===v?'active':''}"><th scope="row"><button data-mode="${v}" aria-pressed="${v===mode}">${pack.variants[v]}</button></th>${ids.map(p=>{
    const row=pack.models[p].accounts[v];
    const x=['delay','cost'].includes(key)?row.stress[key].ret:row.stats[key];
    return `<td><button data-mode="${v}" data-focus="${p}" aria-label="${people[ids.indexOf(p)]}，${pack.variants[v]}，${pct(x,3)}">${value(x,['ret','delay','cost'].includes(key)?3:2)}</button></td>`;
   }).join('')}</tr>`;
  }).join('');
  $('#matrix').innerHTML=`<table><thead><tr><th>方案</th>${people.map(n=>`<th>${n}</th>`).join('')}</tr></thead><tbody>${lines}</tbody></table>`;
 }
 const ceiling=x=>x===null?'不限':x+'%';
 let cell=27;
 function grid(){
  const target=surface.models[id],raw=target.cells;
  const {lower,upper}=surface;
  const type=$('#surfaceType').value;
  $('#surfaceTitle').textContent=pp()+' · '+['高位换手','低位首板预备','领涨股回踩'][ids.indexOf(id)]+' · 09:35';
  $('#tiles').innerHTML=`<div class="tileRow"><span>上涨占比</span>${upper.map(v=>`<span>${ceiling(v)}</span>`).join('')}</div>`+lower.map((p,i)=>{
    const buttons=upper.map((a,j)=>{
     const k=i*upper.length+j,info=raw[k];
     const v=type==='peak'?info.peak:type==='robust'?info.robust:info.median?.[+type];
     const name=v==null?'不足':Math.abs(v)<.00005?'≈0%':pct(v,2);
     const desc=`上涨占比至少 ${p}%，均涨上限 ${ceiling(a)}，${name}`;
     const cls=v==null?'missing':color(v)+(Math.abs(v)>.004?'3':Math.abs(v)>.001?'2':'1');
     return `<button class="${cls}" data-cell="${k}" aria-pressed="${k===cell}" title="${desc}" aria-label="${desc}">${name}</button>`;
    }).join('');
    return `<div class="tileRow"><span>≥ ${p}%</span>${buttons}</div>`;
  }).join('');
  describeCell();
  requestAnimationFrame(()=>{
   const box=$('#gridView'),b=$('[data-cell="'+cell+'"]');
   if(!b||box.scrollWidth<=box.clientWidth)return;
   const pos=b.getBoundingClientRect().left-box.getBoundingClientRect().left;
   if(pos<80||pos+b.offsetWidth>box.clientWidth-4)box.scrollLeft+=pos-(box.clientWidth+70-b.offsetWidth)/2;
  });
 }
 function describeCell(){
  const item=surface.models[id],info=item.cells[cell],a=surface.upper[cell%8];
  const label='上涨占比 ≥ '+surface.lower[Math.floor(cell/8)]+'%'+(a===null?'，均涨不限':'，市场平均涨幅 < '+a+'%');
  const detail=info.n?`${info.n} 组满足配对笔数要求，${info.better} 组比不筛环境时改善，其中五种成交条件下均改善的有 ${info.allBetter} 组。原成交下 ${info.profiting} 组周均盈利，周均收益中位数 ${value(info.median[0])}，延迟五分钟后为 ${value(info.median[2])}。`:'配对后没有达到最低交易笔数的规则。';
  const other=contexts[id].other[2];
  $('#cellData').innerHTML=`<p><b>${label}</b>　${detail}</p>
  <p>在其他形态或时点，按原先的 55% 与 1.25% 条件配对，${num(other.n)} 组中有 ${num(other.better)} 组改善。筛选后周均收益中位数为 ${value(other.median[0])}。</p>
  <details><summary>事后扫描最高周均与执行风险</summary><p>在 56 个环境格、每格 144 组规则中，基础执行下最高周均为 ${value(item.highest.results[0].ret)}，晚五分钟为 ${value(item.highest.results[2].ret)}。${text(item.highest.description)}。</p>
  <p>若要求五种执行条件下都至少 72 次清仓、周均回撤合格，再按其中最差的周均收益排名，第一名的最差周均为 ${value(Math.min(...item.robust.results.map(r=>r.ret)))}。${text(item.robust.description)}。</p></details>`;
 }
 $('#surfaceType').onchange=grid;
 $('#tiles').onclick=e=>{const b=e.target.closest('[data-cell]');if(!b)return;cell=+b.dataset.cell;
  document.querySelectorAll('[data-cell]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));describeCell();};


 function checks(){
  const c=caseRow,s=c.stats,base=pack.models[id].accounts.prior.stats;
  const diff=c.difference.map(x=>num(x*100,3));
  const block=mode==='prior'?'上轮 09:35 基准在新引擎复算，指标与原记录一致。':`与上轮相比，周均收益相差 ${price((s.ret-base.ret)*100)} 个百分点。按四周连续区块配对重采样，95% 区间为 ${diff[0]} 至 ${diff[1]} 个百分点。${c.difference[0]<=0&&c.difference[1]>=0?'区间包含零，长期优势尚无把握。':'区间来自同一历史，存在反复筛选偏差。'}`;
  const items=[['基础模拟',s.ret],['晚五分钟',c.stress.delay.ret],['双倍滑点',c.stress.cost.ret],['容量减半',c.stress.small.ret],['均价也限幅',c.stress.band.ret],['最好两周记零',c.drop2]];
  const post=pack.models[id].post;
  $('#checks').innerHTML=`<h3>${pp()} · ${pack.variants[mode]} · 周均收益</h3><div class="stress">${items.map(([k,v])=>`<div><small>${k}</small>${value(v)}</div>`).join('')}</div>
   <p>${block}</p><p>${c.annual.map((v,i)=>`${2024+i} 年 ${value(v,2)}`).join('　')}　最深周内回撤 <b>${pct(s.worst)}</b>，${s.breaches} 周超过 4%。</p>
   <details><summary>全期事后扫描的结果</summary>
   <p>本系统共 ${num(post.tested)} 组。至少清仓 72 次且周均回撤合格的组中，原成交条件下最高周均为 ${value(post.base.results[0].ret)}。${text(post.base.description)}。</p><p>同一组在晚五分钟成交时为 ${value(post.base.results[2].ret)}。这是看完整段历史后选出的结果，不能视为当时可知的收益。</p></details>`;
 }
 function orders(){
  const order=$('#sort').value;
  list=series.trades.slice().sort((a,b)=>order==='new'?b.time.localeCompare(a.time):order==='loss'?a.amounts[4]-b.amounts[4]:order==='win'?b.amounts[4]-a.amounts[4]:b.duration-a.duration);
  $('#trade').innerHTML=list.map((t,i)=>`<option value="${i}">${t.time.slice(0,10)}　${text(t.name)}　${sign(t.amounts[4])} 元</option>`).join('');
  show(0);
 }
 function show(i){
  const t=list[i];if(!t)return;
  $('#trade').value=i;$('#prev').disabled=i===0;$('#next').disabled=i===list.length-1;
  const q=caseRow.quarters.find(r=>r.first<=t.time.slice(0,10)&&r.end>=t.time.slice(0,10));
  const rows=[[t.time,t.qty,t.price,t.fee],...t.sales].map(([date,n,p,fee],k)=>`<div class="order"><span>${date}</span><b>${!k?'买入':k===t.sales.length?'清仓':'分批卖出'}</b><span>${p.toFixed(4)} 元 × ${num(n,3)} 股</span><small>费用 ${num(fee)} 元</small></div>`).join('');
  $('#position').innerHTML=`<div class="flex"><h3>${text(t.name)}　${t.code}</h3><span>持仓 ${t.duration} 个交易日 · 仓位 ${num(100*t.weight,1)}%</span></div>
   <p>${text(q.description)}。计划卖点为${text(t.due)}。${q.rule[1]===5?'次日起收线较跟踪高点回落 3.5% 可提前退出。':''}</p>
   <small>选参区间 ${q.begin} 至 ${q.last}　·　成交时间为五分钟区间起点</small>
   <div class="band">${t.amounts.map((v,j)=>`<span>${names[j]} ${money(v)}</span>`).join('')}</div>${rows}`;
 }
 function book(){
  $('#ledgerTitle').textContent=`${pp()} · ${pack.variants[mode]} · ${caseRow.candidates} 天有候选 · ${series.trades.length} 次开仓`;
  const g=series.groups;
  $('#movement').innerHTML=g&&mode!=='prior'?`<p>同一批候选因持仓时长、可用资金和周内暂停而产生不同成交。两组都买入的 ${g.common.count} 笔相差 ${money(g.common.delta)}，新增 ${g.added.count} 笔贡献 ${money(g.added.delta)}，错过 ${g.missed.count} 笔影响 ${money(g.missed.delta)}。均按开仓时点配对。</p>`:'';
  orders();
  $('#quarters').innerHTML=`<details><summary>12 个季度的选参记录</summary>${caseRow.quarters.map(q=>`<div><b>${q.first} — ${q.end}</b>　${q.chosen?'采用'+pack.variants[q.chosen]+'。':''}${text(q.description)}<small>历史窗口 ${q.begin} — ${q.last}</small></div>`).join('')}</details>`;
  const stem=id+'-'+mode;
  $('#files').innerHTML=`<div><b>${pp()} · ${pack.variants[mode]}</b>${link(stem+'-fills.csv','逐笔成交')}${link(stem+'-daily.csv','每日权益与候选')}${link(stem+'-weeks.csv','周收益与回撤')}${link(stem+'.json','分笔盈亏')}</div>
    <div><b>39 个账户</b>${link('pack.json','完整比较')}${link('attribution.json','收益归因')}${link('ledger.json','独立对账')}${link('labels.json','训练标签抽查')+link('surface.json','环境测试')+link('contexts.json','分组验证')}</div>`;
 }
 async function load(p,v,top=false){
  const ticket=++request;
  $('#status').hidden=false;$('#status').textContent='正在对齐持仓和成交记录…';
  try{
   const [a,b,c,z,ctx]=await Promise.all(['pack','attribution',p+'-'+v,'surface','contexts'].map(fetchData));
   if(ticket!==request)return;
   if(c.key!==p+'-'+v||c.trades.length!==b.round8[c.key].entries||a.days.length!==723)throw Error('数据版本不符');
   pack=a;phases=b;surface=z;contexts=ctx;series=c;id=p;mode=v;caseRow=a.models[id].accounts[mode];
   $('#mode').innerHTML=choices.map(x=>`<option value="${x}">${pack.variants[x]}</option>`).join('');
   cards();explainPnL();matrix();checks();book();grid();
   $('#status').hidden=true;$('#body').hidden=false;
   const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);
   if(top)url.hash='';
   history.replaceState(null,'',url);
   if(top)window.scrollTo({top:0});
   else if(request===1&&['#mix','#variants','#logbook','#download','#environment'].includes(location.hash)){
    requestAnimationFrame(()=>document.getElementById(url.hash.slice(1))?.scrollIntoView());
   }
  }catch(err){
   if(ticket!==request)return;
   $('#body').hidden=true;$('#status').innerHTML='数据未能完整加载。<button>重试</button>';
   $('#status button').onclick=()=>{cache.clear();load(p,v,top);};console.error(err);
  }
 }
 $('#systems').onclick=e=>{const b=e.target.closest('[data-id]');if(b)load(b.dataset.id,mode);};
 $('#mode').onchange=e=>load(id,e.target.value);
 $('.toggles').onclick=e=>{const b=e.target.closest('[data-unit]');if(!b)return;unit=b.dataset.unit;
  document.querySelectorAll('[data-unit]').forEach(v=>v.setAttribute('aria-pressed',String(v===b)));explainPnL();};
 $('#matrix').onclick=e=>{const b=e.target.closest('[data-mode]');if(b)load(b.dataset.focus||id,b.dataset.mode,true);};
 $('#measure').onchange=matrix;
 $('#sort').onchange=orders;
 $('#trade').onchange=e=>show(+e.target.value);
 $('#prev').onclick=()=>show(+$('#trade').value-1);
 $('#next').onclick=()=>show(+$('#trade').value+1);
 load(id,choices.includes(query.get('mode'))?query.get('mode'):mode);
})();
