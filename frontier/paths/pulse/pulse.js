'use strict';
(()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 const q=new URL(location.href).searchParams,people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'},ids=Object.keys(people);
 const cases={strict:'均价也限制在 1% 内',normal:'基准成交',buy:'买晚 5 分钟',sell:'卖晚 5 分钟',both:'买卖都晚 5 分钟',reset:'都晚 5 分钟并重算',ten:'都晚 10 分钟',resetTen:'都晚 10 分钟并重算',cost:'滑点翻倍',lateCost:'都晚 5 分钟且滑点翻倍',capacity:'成交容量减半',reserve:'按涨停价预留现金'};
 const filters={rejected:'曾因净分跳过',next:'跳过后另选',blocked:'全日未过环境',all:'全部交易日',trade:'模拟买入',signal:'选出首选',new:'首次出现即入场',repeat:'再次出现才入场',streak:'连续出现后入场',gap:'间隔后再入场',am:'上午入场',pm:'下午入场',skip:'选中未成交',sell:'有卖出'};
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pct=(v,n=3)=>(v>0?'+':'')+(v*100).toFixed(n)+'%',ratio=(v,n=1)=>(100*v).toFixed(n)+'%';
 const num=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
 const option=(k,n)=>`<option value="${k}">${esc(n)}</option>`;
 const val=(v,n=3)=>`<b class="${v>0?'up':v<0?'down':''}">${pct(v,n)}</b>`;
 const table=(cols,rows,focus=-1)=>`<table><thead><tr>${cols.map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${rows.map((row,i)=>`<tr class="${i===focus?'active':''}">${row.map((v,j)=>j?`<td>${v}</td>`:`<th scope="row">${v}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
 const cache=new Map();
 const packed=n=>['market','report','parts','size'].includes(n)||/^(moon|bibabu|laiqu)-/.test(n);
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
 let data,names,market,book,parts,same,paired,migration,sizing,finalists,metric="ret",qidx=11,scan=0,unit="meanBp",id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='walk',week=155,axis='nav',day=722,dates=[],events=[],token=0;
 const account=(tag=mode,who=id)=>data.models[who].accounts[tag],key=()=>id+'-'+mode;
 const stock=c=>c?esc(names[c]||'')+' '+esc(c):'无候选';
 const target=z=>z.ret>=.018&&z.dd>=-.03;
const fixedTime=v=>({walk:'逐季综合',fixed:'全天扫描',legacy:'原三时点'})[v]||data.modes[v];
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
 const peers=()=>[...['legacy','fixed','walk'].filter(t=>t!==mode).slice(0,2),mode];
 const model=()=>data.models[id];
 const point=x=>(x>0?'+':'')+(x*100).toFixed(3)+' 个百分点';
 const title=t=>`<button data-show="${t}">${data.modes[t]} ↗</button>`;
 const mins=xs=>Math.min(...xs.slice(0,5).map(x=>x.ret));
 const bp=x=>x==null?'—':(x>0?'+':'')+num(10000*x);
 const hintPlan=()=>family(mode)==='逐季检验'?'每季只用当时已完成的训练区间选参。仓位和持有时间按开仓时规则执行。':family(mode)!=='全期事后筛选'?'交易规则固定，预测模型按季更新。净分已估算费用和成交延迟，正分也会亏损。':'用整段历史事后筛选参数，存在过拟合风险。逐季选参周均净收益为 '+pct(account('walk').stats.ret)+'。';
 function header(){
  const a=account(),s=a.stats;
  document.documentElement.dataset.who=id;document.title=people[id]+' · 分时信号追踪';
  all('.brand,.back').forEach(b=>b.href='../../?who='+id);
  $('#rules').href='../selection/?id='+id;$('#previous').href='../edge/?id='+id;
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
  const tags=[...new Set([mode,'walk','walk3','fixed','legacy'])];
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
  $('#files').innerHTML=[[key(),'当前账户'],['report','完整规则'],['parts','盈亏拆解'],['market','逐时环境'],['paired','配对检验'],['size','分时预算'],['switch','新旧版'],['same','等待结果'],['replaycheck','截断核查'],['labels','标签核查']].map(([f,t])=>`<a download href="${file(f)}">${t}${packed(f)?' GZ':''} ↓</a>`).join('')+'<a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/pulse/method.md" target="_blank" rel="noopener">方法与局限 ↗</a>';
 }
function showScan(){
  const [checks]=book.evidence[day],[tm,p,r,h,c,a,sz]=account().quarters[quarter(day)].plan;
  const slots=data.searches[tm];
  $('#lineup').innerHTML=data.times.map((t,i)=>{
   const x=checks.find(y=>y[0]===i),tag=x?.[4]?'pass':!x?'off':!x[1]?'blocked':!x[3]?'empty':'reject';
   const name={pass:'选中',off:!sz?'本季暂停':!slots.includes(i)?'未安排':'已锁定',blocked:'环境未过',empty:'无候选',reject:'净分未过'}[tag];
   return `<button data-scan="${i}" class="${tag}" aria-pressed="${!!x&&scan===i}" ${x?'':'disabled'}><span>${t}</span><b>${name}</b></button>`;
  }).join('');
  const cur=checks.find(q=>q[0]===scan),card=cur?.[3];
  let msg=cur?observation(scan,cur[1],c):'本季暂停新开仓。';
  if(card){
   const [code,mask,cash,ret,score,e,,kind,first,prev,n,run,atFirst]=card;
   msg+=`<br><b>${stock(code)}</b> · ${num(cur[2])} 只入池 · 净分 ${pct(score,4)} · ${cur[4]?'通过':'未通过'}。${kindName[kind]}，今天第 ${n} 次，首次在 ${data.times[first]}，当时涨幅 ${pct(atFirst,2)}。本次涨幅 ${pct(ret,2)}，成交 ${num(cash)} 万元。`;
  }
  $('#reading').innerHTML=msg;
 }
 function hours(){
  all('[data-metric]').forEach(b=>b.setAttribute('aria-pressed',metric===b.dataset.metric));
  const group=data.times.map((t,i)=>account('time'+i));
  const max=Math.max(.001,...group.map(q=>Math.abs(q.stats[metric])));
  $('#heat').innerHTML=group.map((b,i)=>{
   const x=b.stats[metric];
   return `<button data-show="time${i}" aria-pressed="${mode==='time'+i}"><b>${data.times[i]}</b><span>${b.entries} 笔</span><i><em data-portion="${Math.abs(x)/max}" class="${x>=0?'rise':'decline'}"></em></i>${val(x)}</button>`;
  }).join('');
  all('#heat em').forEach(b=>b.style.width=(100*Number(b.dataset.portion))+'%');
  const a=account('fixed'),b=account('legacy');
  $('#hourNote').textContent=`${people[id]} · 仅把观察安排从 09:35、14:15、14:45 扩展到全天，每天最多一次指令。开仓从 ${b.entries} 次变为 ${a.entries} 次，周均净收益差 ${point(a.stats.ret-b.stats.ret)}。各时点账户已分别扣费，不能把收益直接相加。`;
 }
 const gap=x=>(x>0?'+':'')+(x*100).toFixed(3);
 function effects(){
  const b=$('#block').value,items=paired.models[id];
  const who=k=>k==='R20.walk'?'上轮逐季':data.modes[k];
  const band=r=>'['+r.blocks[b].joint.map(gap).join('，')+']';
  $('#effects').innerHTML=table(['本组','对照','收益差','95% 联合区间','回撤差','差值为正的周数','首段收益差','中段收益差','末段收益差'],Object.values(items).map(x=>[title(x.left),who(x.right),gap(x.ret.delta),band(x.ret),gap(x.dd.delta),x.ret.wins+' / 156',...x.annual.map(z=>gap(z.ret))]));
  const hits=Object.values(items).filter(x=>{const [l,h]=x.ret.blocks[b].joint;return l>0||h<0}).length;
  $('#bounds').textContent=`差值和区间的单位均为百分点。按连续 ${b} 周重抽样，在 ${people[id]} 的 12 项比较中，有 ${hits} 项收益差的联合区间不包含零。三段各为 52 周。`;
 }
 function pairing(){
  const k=Number($('#sale').value),v=same.models[id],z=v.variants.filter(a=>a.sell===k);
  $('#paired').innerHTML=table(['等待方式','开仓','周均收益','周均回撤','全程最大回撤','五种最低周均','无后续信号'],z.map(x=>[same.buys[x.buy],x.entries,val(x.stats.ret),pct(x.stats.dd),pct(x.stats.mdd,2),pct(x.minimum),x.absent]));
  const volt=x=>x==null?'—':pct(x);
  $('#common').innerHTML=table(['等待方式','共同买入','买价变化','配对净收益差','只立即买入','只等待买入','账户净额差'],z.slice(1).map(x=>{const p=x.pair;return [same.buys[x.buy],p.common,volt(p.price),volt(p.delta),p.nowOnly,p.waitOnly,num(p.netDelta)+' 元']}));
  $('#sameFile').href='./'+id+'-same.csv';
  const p=z.find(x=>x.buy==='again').pair;
  $('#sameNote').textContent=`${people[id]}在 ${v.picks} 天选出首选。若等待后续首次达标，双方共同买入且都清仓的有 ${p.closed} 笔。按各笔买入金额计算，等待相对立即买入的平均净收益率差为 ${p.delta==null?'无可比数据':point(p.delta)}。只在立即账户出现的交易合计净损益为 ${num(p.nowOnlyNet)} 元。`;
 }
 function switching(){
  const chosen=$('#rule').value,model=migration.models[id].modes,entry=model[chosen],current=entry.quarters[qidx];
  $('#switchFile').href='./'+id+'-switch.csv';
  $('#versions').innerHTML=table(['换版方式','周均收益','周均回撤','累计收益','最大回撤','五种最低周均','暂停季数','清仓'],Object.entries(model).map(([k,v])=>{
   const s=v.cases.normal;return [migration.variants[k],val(s.ret),pct(s.dd),val(s.total,2),pct(s.mdd,2),pct(mins(Object.values(v.cases))),v.quarters.filter(q=>q.selected===5).length,s.count];
  }),Object.keys(model).indexOf(chosen));
  $('#calendar').innerHTML=entry.quarters.map(({start,selected},i)=>`<button data-quarter="${i}" aria-pressed="${qidx===i}"><span>${start.slice(0,4)} Q${i%4+1}</span><b>${['旧版','新版','两段盈利','先控回撤','次日退出','暂停'][selected]}</b></button>`).join('');
  $('#quarterNote').textContent=current.start+' 至 '+current.end+' · '+migration.sources[current.selected]+'。'+(chosen.startsWith('base')?'固定沿用该版。':current.stats.length?'截至前一完整周，回看 '+current.length+' 周。':'可用历史不足 12 周，默认从旧版开始。');
  $('#scoreRows').innerHTML=current.stats.length&&!chosen.startsWith('base')?table(['候选规则','基准周均收益','五种最低周均','最差周均回撤','剔除各自最好一周','压力评分','通过压力检验'],current.stats.map(([r,f,d,drop,score,ok],i)=>[migration.sources[i],val(r),pct(f),pct(d),pct(drop),score.toFixed(5),ok?'是':'否']),current.selected):'';
 }
 function validation(){
  const h=model().holdout;
  $('#searchNote').textContent=`${people[id]} · 前段比较 ${num(h.initial+h.extended)} 组参数，要求至少 48 笔清仓。下表用同样的交易条件对照前后表现。`;
  $('#validate').innerHTML=table(['前段选择依据','前段周均收益','后段周均收益','后段周均回撤','后段最大回撤','后段清仓','观察时点','候选条件','卖点'],['maxRet','floor','trimmed'].map((k,i)=>{
   const g=h[k],y=g.validation[0],[tm,p,,b]=g.plan;
   return [['基准最高','五种最低收益较高','兼顾最弱分段'][i],pct(g.train[0].ret),val(y.ret),pct(y.dd),pct(y.mdd,2),y.count,data.timing[tm],pool(p),data.sales[b]];
  }));
 }
function review(){
  const rows=finalists.models,who=rows[id];
  const link=(k,a)=>`<a class="link" href="../${a.version===20?'edge':'pulse'}/?id=${k}&amp;mode=${a.mode}&amp;date=${data.days[day]}#guide">第 ${a.version} 轮 · ${esc(a.label)} ↗</a>`;
  $('#frozenRows').innerHTML=table(['系统','后段周均收益','后段周均回撤','后段最大回撤','前段周均收益','前段选定的规则','后段清仓','交割'],ids.map(k=>{
   const t=rows[k],a=t.rows[t.train[0]],s=t.forward.stats;
   return [people[k],val(s.ret),pct(s.dd),pct(s.mdd,2),pct(a.train.ret),link(k,a),s.trades,`<a class="link" href="./${k}-freeze.csv" download>后段 CSV ↓</a>`];
  }),ids.indexOf(id));
  $('#pastRows').innerHTML=table(['系统','周均净收益','周均回撤','全程最大回撤','五种最低周均','十二种最低周均','合格数','全期重选的规则'],ids.map(k=>{
   const t=rows[k],a=t.rows[t.full[0]],s=a.full;
   return [people[k],val(s.ret),pct(s.dd),pct(s.mdd,2),pct(s.weak5),pct(s.weak12),t.full.length+' / '+t.rows.length,link(k,a)];
  }),ids.indexOf(id));
  const test=$('#window').value,items=who[test].map(i=>who.rows[i]);
  $('#finalRows').innerHTML=table(['合格方案','基准周均收益','周均回撤','最弱 52 周段','剔除最好连续四周','五种最低周均','十二种最低周均','最差周均回撤','最少清仓'],items.map(a=>{
   const s=a[test];return [link(id,a),val(s.ret),pct(s.dd),pct(Math.min(...s.annual)),pct(s.trim),pct(s.weak5),pct(s.weak12),pct(s.lowestDD),s.minClosed];
  }),0);
  $('#finalHint').textContent=people[id]+' · '+items.length+' / '+who.rows.length+' 组合格，按五种主要成交情境的最低周均净收益降序排列。出现并列时按原始方案次序展示。';
 }
function sweep(){
  const pctB=Number($('#reserve').value),s=sizing.models[id],j=sizing.sizes.indexOf(pctB),m=s.tables.full.map(k=>k[j]);
  const pass=a=>a.every(v=>v[1]>=-.03&&v[3]>=72);
  const above=m.filter(pass);
  $('#keep35').setAttribute('aria-pressed',pctB===35);$('#keep45').setAttribute('aria-pressed',pctB===45);
  $('#limit').textContent=`${people[id]} · 单笔预算 ${pctB}% · ${above.length} 个时点在五种情境中均有至少 72 笔清仓，周均回撤不低于 −3%。`;
  $('#sizes').innerHTML=table(['时点','周均净收益','周均回撤','五种最低周均','最差周均回撤','五种均过回撤和笔数限制','全程最大回撤','清仓'],m.map((v,i)=>[data.times[i],val(v[0][0]),pct(v[0][1]),pct(Math.min(...v.map(a=>a[0]))),pct(Math.min(...v.map(a=>a[1]))),pass(v)?'是':'否',pct(v[0][2],2),v[0][3]]));
  const f=s.selected.train,g=s.selected.full,prep=s.tables.train[f.clock][sizing.sizes.indexOf(f.size)],z=f.cases.normal;
  $('#reserveNote').textContent=`${people[id]}从 204 组中选择 ${data.times[f.clock]}，预算 ${f.size}%。选定规则固定，独立于上方滑块。`;
  $('#rescore').innerHTML=table(['区间','周均净收益','周均回撤','全程最大回撤','累计收益','清仓'],[['前 104 周',val(prep[0][0]),pct(prep[0][1]),pct(prep[0][2],2),pct(prep[0][5],2),prep[0][3]],['后 52 周',val(z.ret),pct(z.dd),pct(z.mdd,2),pct(z.total,2),z.count]]);
  $('#fullNote').textContent=`若使用完整的 156 周，清仓下限提高至 72 次，事后重选的时点为 ${data.times[g.clock]}，预算 ${g.size}%，周均净收益 ${pct(g.cases.normal.ret)}，周均回撤 ${pct(g.cases.normal.dd)}。这是研究对照。`;
  $('#laterCSV').href='./'+id+'-size-train.csv';$('#fullCSV').href='./'+id+'-size-full.csv';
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
const kindName=['首次出现','连续出现','间隔再现'];
 const pool=p=>(p<3?'单根成交至少 '+['300','800','2,000'][p]+' 万元':data.pools[p]+'，本次成交至少 800 万元');
 const climate=c=>c===3?data.rules[ids.indexOf(id)]:data.climates[c];
 const gateText=a=>a?'首选净分须'+data.filters[a]:'不设净分门槛';
 const horizon=h=>h===4?'将四种卖点的净分分别除以 1、1、√2、2，取最高项':'从'+data.sales[h]+'开始尝试卖出';
 const budget=plan=>plan[6]?riskName(plan):'本季没有符合条件的预算，暂停开仓';
 function planText(z){
  const [tm,p,r,h,c,a,sz]=z.plan;
  const tip=z.first?`用 ${z.first} 至 ${z.last} 的数据，${num(z.eligible)} / ${num(z.tested)} 组符合限制。${z.fallback?'本季暂停新仓。':''}`:family(mode)!=='全期事后筛选'?'固定交易规则。':'使用完整历史事后筛选。';
  const line=sz?`${data.timing[tm]}，要求「${climate(c)}」。${pool(p)}，按「${data.methods[r]}」排序，${gateText(a)}。${horizon(h)}。`:'';
  return `<p><b>${z.start} 至 ${z.end}</b> · ${tip}<br>${line}${budget(z.plan)}。</p>`;
 }
 function observation(i,yes,c){
  const row=market.observations[day][i];
  const metric=(key,f=x=>ratio(x,2))=>{const v=row[10+market.terms.indexOf(key)];return v==null?'缺数据':f(v)};
  const limit='涨停占比 '+metric('upRate')+'、跌停占比 '+metric('downRate');
  const above='站上均价 '+metric('vwapBreadth');
  const trend='强股日内涨幅 '+metric('trendMove')+'，炸板率 '+metric('breakRate');
  const extra={3:{moon:'昨封板溢价 '+metric('limitPremium')+'，'+trend,bibabu:'昨首板溢价 '+metric('firstPremium')+'，昨封板跌超 5% 占比 '+metric('limitLoss5')+'，'+limit,laiqu:'强行业超额 '+metric('ySectorEdge')+'，其中昨未涨股上涨占比 '+metric('ySectorSpread')+'，'+above}[id],4:limit+'，'+above,5:'活跃股相对涨幅 '+metric('activeSpread')+'，同刻量能比 '+metric('cashRatio20',v=>v.toFixed(3)),6:trend}[c];
  return `${data.times[i]} 上涨占比 ${ratio(row[0],2)}，市场平均涨跌幅 ${pct(row[1],2)}${extra?'，'+extra:''}，${yes?'通过':'未通过'}。`;
 }
 function diary(){
  if(!book||!dates.length)return;
  const url=new URL(location.href);
  if(url.searchParams.has('date')||day!==data.days.length-1){url.searchParams.set('date',data.days[day]);history.replaceState(null,'',url)}
  review();
  const idx=dates.indexOf(day);
  $('#date').value=day;$('#prev').disabled=idx<1;$('#next').disabled=idx===dates.length-1;
  const [nav,cash,dd,live,paused,status,pick,at,pre,weight,,positions,free]=book.daily[day];
  const [checks,alt,bar,trail]=book.evidence[day],plan=account().quarters[quarter(day)].plan;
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
   ['模式',sz?data.forms.slice(baseIndex,baseIndex+(p===9?1:4)).join('、')+'。':off],
   ['择时',sz?allowed.map(v=>data.times[v]).join('、')+' 依次看已完成的五分钟线，锁定当天首个通过条件的候选。':off],
   ['环境判断',sz?climate(c)+'。':off],
   ['择股',sz?pool(p)+'，按「'+data.methods[r]+'」排序，'+gateText(a)+'。'+(allowed.length>1?'没有选中才继续看下一时点。':''):off],
   ['买点与仓位',sz?'从下一根开始尝试买入，开价须在信号价上下 1% 内且未触限。'+budget(plan)+'。':off],
   ['卖点',(sz?horizon(h)+'。':'')+'既有持仓沿用开仓日的退出安排，成交量不足时分批卖出。']
  ];
  $('#guideTitle').textContent=people[id]+' · '+data.modes[mode]+' · '+now.start+' 至 '+now.end+' 的七项规则';
  $('#ruleSet').innerHTML=items.map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join('');
  const top=checks.find(v=>v[4])?.[3];
  const steps=[];
  if(sz)steps.push(['择时',data.timing[tm]+'，要求「'+climate(c)+'」。今天检查了 '+checks.length+' 个时点，'+checks.filter(x=>x[1]).length+' 次通过环境判断。']);
  const forms=mask=>data.forms.slice(ids.indexOf(id)*4,ids.indexOf(id)*4+4).filter((_,j)=>mask&(1<<j)).join('、');
  const desc=pool(p)+'，按「'+data.methods[r]+'」排序，'+gateText(a)+'。';
  const cards=checks.filter(x=>x[3]).map(([i,,,v,y])=>[data.times[i],y?'首选':'低于或等于门槛',v]);
  const rejects=cards.filter(([,y])=>y!=='首选').length;
  scan=checks.at(-1)?.[0]??0;
  showScan();
  $('#explain').hidden=$('#trail').hidden=!trail.length;
  $('#trail').innerHTML=trail.length?table(['首选出现记录','形态','涨幅','成交额','轨迹','形态分'],trail.map(([t,f,cash,ret,k,s])=>[data.times[t],forms(f),pct(ret,2),num(cash)+' 万',kindName[k],s.toFixed(3)]),trail.length-1):'';
  if(sz)steps.push(['择股',desc+(rejects?rejects+' 次因净分不足跳过。':'')+(top?`选择 ${stock(pick)}，符合${forms(top[1])}，信号时段成交 ${num(top[2])} 万元，涨幅 ${pct(top[3],2)}，净分 ${pct(top[4],4)}。`:'今天没有新买入指令。')]);
  $('#rankBox').hidden=!cards.length;
  if(alt)cards.push([at,'对照第二名',alt]);
  if(cards.length){
   $('#ranks').innerHTML=table(['时点','候选','结果','净分 bp','拟卖出','出现','形态','排序值','市场','线性','浅树','原特征线性'],cards.map(([t,y,[code,mask,,,pred,e,score,k,,,,,,,,market,lin,tree,plain]])=>[t,stock(code),y,bp(pred),data.sales[e],kindName[k],forms(mask),score.toFixed(6),...[market,lin,tree,plain].map(bp)]),cards.findIndex(v=>v[1]==='首选'));
   $('#rankInfo').textContent='市场与个股模型分量均用基点表示，1 bp 等于 0.01 个百分点。排序值只在同一次扫描内比较。净分只检查第一名，通过后当天不再改选。';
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
  return k==='rejected'&&reject||k==='next'&&reject&&d[6]||k==='blocked'&&checks.length&&!checks.some(z=>z[1])||k==='all'||k==='trade'&&bought||k==='signal'&&d[6]||k==='sell'&&events[i].some(x=>x[3]===1)||k==='skip'&&d[6]&&!bought||bought&&((k==='am'&&t<9)||(k==='pm'&&t>=9)||({new:0,streak:1,gap:2})[k]===book.evidence[i][3].at(-1)?.[4]||k==='repeat'&&book.evidence[i][3].length>1);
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
  header();chart();list();stress();review();hours();sweep();effects();pairing();switching();validation();profit();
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
  }catch(error){console.error(error);if(turn===token)$('#load').innerHTML='交割记录加载失败。 <button data-retry>重新读取</button>'}
 }
 function bind(){
  $('#mode').onchange=e=>{mode=e.target.value;show()};
  $('#group').onchange=list;
  $('#window').onchange=review;
  $('#reserve').oninput=sweep;$('#keep35').onclick=()=>{$('#reserve').value=35;sweep()};$('#keep45').onclick=()=>{$('#reserve').value=45;sweep()};
  $('#sale').onchange=pairing;$('#rule').onchange=switching;$('#block').onchange=effects;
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
   if(x.mode||x.show){mode=x.mode||x.show;show();if(x.show){history.replaceState(null,'',location.pathname+location.search+'#trend');$('#controls').scrollIntoView()}}
   if(x.axis){axis=x.axis;all('[data-axis]').forEach(o=>o.setAttribute('aria-pressed',o.dataset.axis===axis));chart()}
   if(x.unit){unit=x.unit;profit()}
   if(x.scan!==undefined){scan=Number(x.scan);showScan();$('#lineup [data-scan="'+scan+'"]').focus({preventScroll:true})}
   if(x.quarter!==undefined){qidx=Number(x.quarter);switching();$('#calendar [data-quarter="'+qidx+'"]').focus({preventScroll:true})}
   if(x.metric){metric=x.metric;hours()}
   if(x.retry!==undefined)show();
  });
 }
 async function start(){
  try{
   const first=q.get('mode')||'walk';
   if(/^[a-zA-Z0-9]{1,20}$/.test(first))load(id+'-'+first).catch(()=>{});
   [data,names,market,parts,paired,same,migration,sizing,finalists]=await Promise.all(['report','../stable/names','market','parts','paired','same','switch','size','finalists'].map(load));
   $('#sale').innerHTML=same.sells.map((n,i)=>option(i,n)).join('');
   $('#sale').value='2';
   $('#rule').innerHTML=Object.entries(migration.variants).map(([k,n])=>option(k,n)).join('');
   $('#rule').value='stable';
   if(Object.hasOwn(data.modes,q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,t])=>`<optgroup label="${g}">${t.map(k=>option(k,data.modes[k])).join('')}</optgroup>`).join('');
   $('#group').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(g=>option(g,g)).join('');
   $('#guideBtn').onclick=()=>{$('#guide').open=true};
   if(location.hash==='#guide')$('#guide').open=true;
   const initial=data.days.indexOf(q.get('date'));if(initial>=0)day=initial;
   bind();const opening=show();$('#notice').hidden=true;$('#body').hidden=false;
   await opening;
   if(['#guide','#day','#trend','#pnl','#same','#hold','#hours','#review','#sweep','#pairs','#switch','#stress','#all'].includes(location.hash))$(location.hash).scrollIntoView();
  }catch(error){console.error(error);$('#notice').innerHTML='页面数据未完整加载。 <button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
