'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const q=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const cases={normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'都晚 5 分钟且滑点翻倍',capacity:'成交容量减半',reserve:'按涨停价预留现金'};
 const filters={all:'全部交易日',trade:'模拟买入',signal:'选出首选',am:'09:35 入场',first:'14:15 入场',late:'14:45 入场',skip:'选中未成交',sell:'有卖出'};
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
 let data,names,market,book,control,parts,same,unit="meanBp",id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='walk',week=155,axis='nav',day=722,dates=[],events=[],token=0;
 const account=(tag=mode,who=id)=>data.models[who].accounts[tag],key=()=>id+'-'+mode;
 const stock=c=>c?esc(names[c]||'')+' '+esc(c):'无候选';
 const target=z=>z.ret>=.018&&z.dd>=-.03;
const fixedTime=v=>/[012]$/.test(v)?data.times[Number(v.at(-1))]:data.modes[v].replace('仅 ','').replace(' 逐季选参','');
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
 const riskName=([,,,,,,s,b,z])=>`单次预算不超过权益的 ${s}%，至多持有 ${z} 只，周内回撤达 ${b/100}% 后暂停新买`;
const family=tag=>Object.keys(data.groups).find(x=>data.groups[x].includes(tag));
 const compact=matchMedia('(max-width:650px)');
 const model=()=>data.models[id];
 const peers=()=>{
  const fixed=mode.match(/^([a-z]+)[012]$/);
  const set=fixed?[0,1,2].map(i=>fixed[1]+i):['early','tail','pm'];
  return [...set.filter(v=>v!==mode).slice(0,2),mode];
 };
 const title=v=>`<button data-show="${v}">${data.modes[v]} ↗</button>`;
 const point=x=>(x>0?'+':'')+(x*100).toFixed(3)+' 个百分点';
 function header(){
  const a=account(),s=a.stats,kind=family(mode),after=kind==='全期事后筛选';
  document.documentElement.dataset.who=id;document.title=people[id]+' · 早盘与尾盘';
  all('.brand,.back').forEach(b=>b.href='../../?who='+id);
  $('#rules').href='../selection/?id='+id;$('#previous').href='../stable/?id='+id;
  $('#edge').href='../edge/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(i=>{
   const z=account(mode,i).stats;
   return `<button data-id="${i}" aria-pressed="${id===i}"><span class="identity"><b>${people[i]}</b><small>${z.count} 笔清仓<span class="dot"> · </span><span class="ddtext">周均回撤 ${pct(z.dd,2)}</span></small></span><span class="preview"><small>周均净收益</small>${val(z.ret)}</span></button>`;
  }).join('');
  $('#hint').classList.toggle('after',after);
  const why=mode==='defense'?'仅在训练期最大回撤不超过 15%、单次预算不超过 40% 的组合中选取。':mode==='flex'?'依次检查三个时点，一旦有合格首选，当天不再换股。':'每季开始前用最多 360 个交易日选择规则，按信号出现的先后顺序执行。';
  $('#hint').textContent=kind+' · '+(after?'使用整段历史筛选，存在过拟合风险。逐季选时的周均净收益为 '+pct(account('walk').stats.ret)+'。':kind==='固定规则'?'市场上涨占比至少 45%，单根成交额至少 800 万，单次预算 45%。排序模型按季更新。':why);
  $('#title').textContent=people[id]+' · '+data.modes[mode];
  $('#target').textContent=(target(s)?'达到':'未同时达到')+'周均净收益 ≥ 1.8%、周均回撤 ≥ −3% 的目标。';
  $('#summary').innerHTML=[['周均净收益',val(s.ret),s.hits+' 周收益达到 1.8%'],['周均回撤',val(s.dd),s.breaches+' 周内回撤超过 3%'],['全程最大回撤',val(s.mdd,2),'最差周内回撤 '+pct(s.worst,2)],['期末权益','<b>'+num(Math.round(100000*(1+s.total)))+' 元</b>','初始 10 万元 · 累计 '+pct(s.total,2)]].map(([label,x,sub])=>`<div><span>${label}</span>${x}<small>${sub}</small></div>`).join('');
  const y=control.accounts[key()];
  $('#changes').innerHTML=[['当前方案周均',val(s.ret)],['随机路径均值',pct(y.mean[0])],['周均差值',point(y.diff)],['跑赢随机路径',ratio(y.rank)]].map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
  $('#random').textContent=`共 ${y.days} 个选股日，${y.multiple} 天有多只合格股。随机重跑 ${control.trials} 次，第 5 到第 95 百分位的周均收益在 ${pct(y.quantile[0][0])} 至 ${pct(y.quantile[4][0])} 之间。`;
  const tags=family(mode)==='固定规则'?peers().sort():[...new Set(['walk','early','pm','tail','flex',mode])];
  $('#version').innerHTML=table(['对照方案','周均净收益','周均回撤','五种最低周均','09:35 买入','14:15 买入','14:45 买入'],tags.map(t=>{
   const b=account(t);return [title(t),val(b.stats.ret),pct(b.stats.dd),pct(b.minimum),...b.slots.map(n=>num(n)+' 次')];
  }),tags.indexOf(mode));
 }
 function list(){
  const tags=Object.keys(data.modes).filter(t=>$('#group').value==='all'||family(t)===$('#group').value);
  $('#list').innerHTML=table(['方案','类别','周均净收益','周均回撤','全程最大回撤','五种最低周均','清仓','跑赢随机路径'],tags.map(t=>{
   const b=account(t),r=b.stats;
   return [title(t),family(t),val(r.ret),pct(r.dd),pct(r.mdd,2),pct(b.minimum),r.count,ratio(control.accounts[id+'-'+t].rank)];
  }),tags.indexOf(mode));
  const p=model().post;
  $('#search').textContent=`${people[id]}全期搜索 ${num(p.screened+p.expanded)} 组。满足周均回撤要求且清仓至少 72 笔的有 ${num(p.qualified)} 组，其中 ${p.success} 组收益达标。不同参数可能产生相同交易。`;
 }
 function stress(){
  const a=account();
  const dataRows=data.scenarios.map(k=>k==='normal'?a.stats:a.scenario[k]);
  $('#stressHint').textContent=`五种主要成交情境中，${dataRows.slice(0,5).filter(target).length} 种同时达标。最低周均收益 ${pct(a.minimum)}，最差周均回撤 ${pct(a.worstMean)}。`;
  $('#matrix').innerHTML=table(['成交假设','周均净收益','周均回撤','全程最大回撤','清仓','期末权益','同时达标'],dataRows.map((s,i)=>[cases[data.scenarios[i]],val(s.ret),pct(s.dd),pct(s.mdd,2),s.count,num(100000*(1+s.total))+' 元',target(s)?'是':'否']));
  $('#files').innerHTML=[[key(),'当前账户'],['report','全部方案'],['parts','逐笔归因'],['control','随机对照'],['same','同股检验'],['decompose','上轮盈亏'],['prefix','分时指标'],['memory','历史指标']].map(([f,t])=>`<a download href="./${f}.json">${t} ↓</a>`).join('')+'<a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/session/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
 }
 function pairing(){
  const tag=$('#prior').value,a=same.models[id].accounts[tag],base=a.variants.find(x=>x.buy==='original'&&x.sell==='original').stats.ret;
  $('#pairing').innerHTML=table(['买入时点','卖出安排','周均净收益','比原组合变化','周均回撤','五种最低周均','清仓'],a.variants.map(x=>[same.buys[x.buy],same.sells[x.sell],val(x.stats.ret),point(x.stats.ret-base),pct(x.stats.dd),pct(x.minimum),x.stats.count]),a.variants.findIndex(x=>x.buy==='original'&&x.sell==='original'));
  $('#pairsNote').textContent=`${people[id]} · 上一轮「${same.tags[tag]}」选出 ${a.picks} 次首选，${a.confirmed} 次出现买点。延至午后仍用原股票，重新检查报价、成交量与现金。`;
 }
 function hold(){
  $('#validation').innerHTML=table(['系统','前段周均收益','后段周均收益','后段累计收益','后段周均回撤','后段五种最低周均','后段清仓','后段达标'],ids.map(i=>{
   const b=data.models[i].holdout.floor,s=b.validation[0];
   return [people[i],pct(b.stats[0].ret),val(s.ret),val(s.total,2),pct(s.dd),pct(Math.min(...b.validation.slice(0,5).map(g=>g.ret))),s.count,target(s)?'是':'否'];
  }),ids.indexOf(id));
  $('#frozen').innerHTML=['floor','maxRet'].map(k=>{
   const a=model().holdout[k],s=a.validation[0];
   return `<p><b>${k==='floor'?'兼顾五种情境':'仅看基准最高'}</b> · 周均净收益由 ${pct(a.stats[0].ret)} 变为 ${pct(s.ret)}。后段累计收益 ${pct(s.total,2)}，最大回撤 ${pct(s.mdd,2)}。<br>${rules(a.plan)}</p>`;
  }).join('');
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
function rules(plan){
  const [tm,p,r,f,c,u]=plan;
  return `${data.timing[tm]}。市场要求「${data.climates[c]}」。${data.pools[p]}，${data.filters[f]}。按「${data.methods[r]}」排序，收线后下一时段尝试买入。${riskName(plan)}。退出安排为${data.sales[u]}。`;
 }
 function planText(q){
  const tip=q.first?`用 ${q.first} 至 ${q.last} 的数据，${num(q.eligible)} / ${num(q.tested)} 组符合限制。${q.fallback?'使用回退规则。':''}`:family(mode)==='固定规则'?'固定交易规则。':'使用完整历史事后筛选。';
  return `<p><b>${q.start} 至 ${q.end}</b> · ${tip}<br>${rules(q.plan)}</p>`;
 }
 function diary(){
  if(!book||!dates.length)return;
  const idx=dates.indexOf(day);
  $('#date').value=day;$('#prev').disabled=idx<1;$('#next').disabled=idx===dates.length-1;
  const [nav,cash,dd,live,paused,status,pick,at,pre,weight,,positions,free]=book.daily[day];
  const [checks,top,alt,bar]=book.evidence[day],plan=account().quarters[quarter(day)].plan;
  const [tm,p,r,f,c,u]=plan,allowed=data.searches[tm];
  $('#tickets').innerHTML=data.times.map((t,i)=>{
   const x=checks.find(v=>v[0]===i);
   const main=x&&x[1]&&x[3];
   const result=main?stock(pick):!allowed.includes(i)?'规则未选此时点':!x?'已有首选':!x[1]?'环境未通过':'没有合格股';
   const note=!x?'未扫描':!x[1]?'未进入选股':x[2]+' 只入池 · '+x[3]+' 只通过';
   return `<div class="${main?'chosen':''}"><small>${t} 收线</small><strong>${result}</strong><span>${note}</span></div>`;
  }).join('');
  const check=checks.map(([i,yes])=>{
   const [b,ret,chg,idx,dn,up,prem,sd,seal]=market[day][i];
   const extra=['','','','，昨涨停股均涨 '+pct(prem,2),'，涨停 '+up+' 只、跌停 '+dn+' 只','，比昨收变化 '+point(chg),'','，封板率 '+ratio(seal)][c];
   return `${data.times[i]} 上涨占比 ${ratio(b)}，市场均涨 ${pct(ret,2)}${extra}，${yes?'通过':'未通过'}。`;
  }).join(' ');
  const steps=[['择时',data.timing[tm]+'，要求「'+data.climates[c]+'」。'+check]];
  const forms=mask=>data.forms.slice(ids.indexOf(id)*4,ids.indexOf(id)*4+4).filter((_,j)=>mask&(1<<j)).join('、');
  const desc=data.pools[p]+'，'+data.filters[f]+'，按「'+data.methods[r]+'」排序。';
  steps.push(['择股',desc+(top?`首选 ${stock(pick)}，符合${forms(top[1])}，信号时段成交 ${num(top[2])} 万元，涨幅 ${pct(top[3],2)}。`:'今日未选出股票。')]);
  $('#rankBox').hidden=!top;
  if(top){
   $('#ranks').innerHTML=table(['股票','形态','排序值','历史隔夜','同行量能','隔夜模型','次日下午','防守分','短线综合'],[top,alt].filter(Boolean).map(([code,mask,amt,ret,s,...other])=>[stock(code),forms(mask),s.toFixed(5),...other.map(x=>x.toFixed(2))]),0);
   $('#rankInfo').textContent=(alt?'按最终排序列出前两只。':'只有一只合格股。')+'分项为同系统、同一时点候选内的相对强弱，排序值在不同时点间不可直接比较。';
   const [base,open,q1,q2]=bar;
   let text=`${at} 尝试买入。参照价 ${(base/100).toFixed(2)} 元，时段开价 ${open?(open/100).toFixed(2)+' 元':'缺失'}，允许偏离 1%。资金余额 ${num(free)} 元，权益预算 ${ratio(weight)}。`;
   if([6,7].includes(status)){
    const lot=pick.startsWith('68')?200:100,need=lot*base/100*1.01*1.00131,available=Math.max(0,free-6);
    const cap=Math.min(Math.floor(q1*.01/100),Math.floor(q2/10000))*100;
    text+=`最低 ${lot} 股约需 ${num(need)} 元。按信号与成交时段事后核算，成交量最多支持 ${num(cap)} 股。`;
    if(!pre)text+=`本笔预算 ${num(Math.min(available,free*weight))} 元。`;
    if(status===7)text+='成交均价加费后现金不足。';
    else if(available<need)text+='预留现金后无法买入最低股数。';
    else if(cap>=lot)text+='仓位预算不足。';
   }
   steps.push(['买点',text+'模拟结果为「'+data.states[status]+'」。']);
  }
  steps.push(['仓位',riskName(plan)+'。'],['开仓后卖点',data.sales[u]+'。原持仓按各自开仓日规则执行。']);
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
  return k==='all'||k==='trade'&&bought||k==='signal'&&d[6]||k==='sell'&&events[i].some(x=>x[3]===1)||k==='skip'&&d[6]&&!bought||bought&&['am','first','late'].indexOf(k)===t;
 }
 function prepare(reset){
  if(!book)return;
  const allDays=data.days.map((_,i)=>i);
  if(reset){
   events=allDays.map(()=>[]);
   for(const row of book.orders)events[row[0]].push(row);
   const possible=Object.keys(filters).filter(f=>allDays.some(i=>matches(i,f)));
   $('#filter').innerHTML=possible.map(f=>option(f,filters[f])).join('');
   $('#filter').value=possible.includes('trade')?'trade':'all';
  }
  dates=allDays.filter(i=>matches(i,$('#filter').value));
  day=dates.at(-1);
  $('#date').innerHTML=dates.map(i=>option(i,data.days[i])).join('');
  diary();
 }
 async function show(){
  const turn=++token;book=null;
  const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();chart();list();stress();hold();pairing();profit();
  const a=account();
  $('#plans').innerHTML=a.quarters.map(planText).join('');
  $('#csv').href='./'+key()+'.csv';
  $('#freq').textContent=`有 ${a.signals} 天选出首选，模拟开仓 ${a.entries} 次。`;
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
  $('#prior').onchange=pairing;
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
   [data,names,market,control,parts,same]=await Promise.all(['report','../stable/names','market','control','parts','same'].map(load));
   if(Object.hasOwn(data.modes,q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,t])=>`<optgroup label="${g}">${t.map(k=>option(k,data.modes[k])).join('')}</optgroup>`).join('');
   $('#group').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(g=>option(g,g)).join('');
   bind();await show();$('#notice').hidden=true;$('#body').hidden=false;
   if(['#day','#trend','#pnl','#same','#hold','#stress','#all'].includes(location.hash))$(location.hash).scrollIntoView();
  }catch{$('#notice').innerHTML='页面数据未完整加载。 <button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
