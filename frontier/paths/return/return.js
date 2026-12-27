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
 const packed=n=>['../relay/market','report'].includes(n)||n.startsWith('book-')||/^(walk|c1|c2|sharedBreak)-/.test(n);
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
 let data,names,market,book,paired,joint,scan=0,id=ids.includes(q.get('id'))?q.get('id'):'moon',mode='walk',week=155,axis='nav',day=722,dates=[],events=[],token=0;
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
 function observation(i,yes,c){
  const row=market.observations[day][i];
  const metric=(key,f=x=>ratio(x,2))=>{const v=row[10+market.terms.indexOf(key)];return v==null?'缺数据':f(v)};
  const limit='涨停占比 '+metric('upRate')+'、跌停占比 '+metric('downRate');
  const above='站上均价 '+metric('vwapBreadth');
  const trend='强股日内涨幅 '+metric('trendMove')+'，炸板率 '+metric('breakRate');
  const extra={3:{moon:'昨封板溢价 '+metric('limitPremium')+'，'+trend,bibabu:'昨首板溢价 '+metric('firstPremium')+'，昨封板跌超 5% 占比 '+metric('limitLoss5')+'，'+limit,laiqu:'强行业超额 '+metric('ySectorEdge')+'，其中昨未涨股上涨占比 '+metric('ySectorSpread')+'，'+above}[id],4:limit+'，'+above,5:'活跃股相对涨幅 '+metric('activeSpread')+'，同刻量能比 '+metric('cashRatio20',v=>v.toFixed(3)),6:trend}[c];
  return `${data.times[i]} 上涨占比 ${ratio(row[0],2)}，市场平均涨跌幅 ${pct(row[1],2)}${extra?'，'+extra:''}，${yes?'通过':'未通过'}。`;
 }

 const mainRows=()=>ids.indexOf(id);
 const pool=p=>data.pools[mainRows()][p];
 const gate=c=>c===3?data.rules[mainRows()]:data.climates[c];
 const idea={moon:'跟踪有成交支撑的前期强股，考察回调后再度走强能否延续。',bibabu:'前期涨停后的修复不一定能持续，区分盘中翻红与收复原板价。',laiqu:'先验证同业强度，再看个股修复，避免把单股脉冲当成板块共振。'};
 const details=p=>{
  const [base,event,dip,other]=data.definitions[mainRows()];
  const common='本根收阳，且收盘价不低于当日成交均价';
  return [base,['','','','上次收盘涨停距今 2 至 4 日','上次收盘涨停距今 5 至 7 日','上次收盘涨停距今 8 至 10 日',event,'昨收低于前次板价，昨量不足涨停日的八成',dip,other,common,common+'，超过昨日最高价',common+'，昨收低于原板价且现价已收复',common+'，同时超过昨高并从原板价下方收复板价',common+'，超过昨高且同行扩散',common+'，从原板价下方收复板价且同行扩散'][p]||'只增加成交额筛选'].join(' ')+'。本根成交至少 '+(p===1?'800':p===2?'2,000':'300')+' 万元。'+(p>=14?'同行中至少半数上涨、半数不低于均价，至少两只上涨 2%。':'');
 };
 const rationale=()=>family(mode).includes('事后')?'用整个回测期选参，含选择偏差。':mode.startsWith('shared')?'追加实验。三套系统各自记账，每季度用往期结果共同选一组参数。':mode.startsWith('c')&&/^c\d$/.test(mode)?'查看结果后追加。六个账户保持时段和预算一致，只调整确认条件。':family(mode).includes('逐季')?'季度开始前按历史表现选参，持仓与现金跨季延续。':'固定交易规则，预测模型逐季更新。';
 const filters={all:'全部交易日',buy:'模拟开仓',near:'开仓 · 距板 2 至 4 日',mid:'开仓 · 距板 5 至 7 日',far:'开仓 · 距板 8 至 10 日',skip:'有信号未成交',none:'没有信号',sell:'发生卖出'};
 const reason=()=>'到期退出';
 const stage=x=>x[4]?'选中':x[3]?'净分未过':x[1]?'无候选':'环境未过';
 function viewPlan(plan){
  const [t,p,r,b,c,a,size]=plan,off='本季暂停新增持仓。';
  const rules=[['理念与战略',idea[id]],['模式','前 2 至 10 个交易日内曾收盘涨停，昨日未触板。'+(size?'当季看「'+pool(p)+'」。':'')],
   ['择时',size?data.searches[t].map(i=>data.times[i]).join('、')+' 检查已收线时段，每天最多一次指令。':off],
   ['环境判断',size?gate(c):off],['择股',size?details(p)+'采用「'+data.methods[r]+'」，净分'+data.filters[a]+'。':off],
   ['买点与仓位',size?'首名符合条件后从下一根尝试。开价距参照价不超过 1% 且未触限。'+riskName(plan)+'。':off],
   ['卖点',size?data.sales[b]+'。'+(b===4?'四种期限的分数分别除以 1、1、1、√2 取最高项。':'')+'跌停或容量不足则顺延，跨季保留原卖点。':'原持仓按入场时的安排退出。']];
  $('#guideTitle').textContent=people[id]+' · '+data.modes[mode]+' · '+data.days[day].slice(0,4)+' 年第 '+(quarter(day)%4+1)+' 季度七项规则';
  $('#ruleSet').innerHTML=rules.map(([k,v])=>'<dt>'+k+'</dt><dd>'+v.replaceAll('。。','。')+'</dd>').join('');
  $('#seasons').innerHTML=table(['季度起始','选参截止','符合 / 测试','时段','入围条件','排序','仓位','拟卖点'],account().quarters.map(q=>{
   const p=q.plan;
   return [q.start,q.last||'—',q.tested?q.eligible+' / '+num(q.tested):'—',p[6]?data.timing[p[0]]:'暂停',p[6]?pool(p[1]):'—',p[6]?data.methods[p[2]]:'—',p[6]+'%',p[6]?data.sales[p[3]]:'—'];
  }),quarter(day));
 }
 function validation(){
  const h=model().holdout;
  $('#searchNote').textContent=people[id]+' · 前 104 周比较 '+num(h.initial+h.extended)+' 组参数，至少 48 次清仓，周均回撤不低于 −3%。';
  $('#validate').innerHTML=table(['前段选取依据','前段周均','后段周均','后段周均回撤','后段最大回撤','后段清仓','时段','条件','单笔预算'],['maxRet','floor','trimmed'].map((k,i)=>{
   const g=h[k],s=g.validation[0],[tm,p,r,b,c,a,sz]=g.plan;
   return [['基准较高','五种最低较高','兼顾弱分段'][i],pct(g.train[0].ret),val(s.ret),pct(s.dd),pct(s.mdd,2),s.count,data.timing[tm],pool(p),sz+'%'];
  }));
 }
 function compare(){
  const z=paired[id],b=z.cases[1],s=Number($('#sizing').value);
  $('#contrast').innerHTML=table(['追加实验','开仓','周均净收益','周均回撤','相对首行','四周分组区间','五种最低周均'],z.cases.map((q,i)=>{
   const k='c'+i,a=account(k);
   return [title(k),a.entries,val(a.stats.ret),pct(a.stats.dd),i?point(q.change):'参照',i?(100*q.lower).toFixed(3)+' 至 '+(100*q.upper).toFixed(3)+' 个百分点':'—',val(a.minimum)];
  }),z.cases.findIndex((v,i)=>mode==='c'+i));
  $('#readingDiff').textContent=people[id]+'加入突破昨高后，'+b.higher+' 周改善，'+b.lowerWeeks+' 周变差，'+b.equal+' 周不变。每 52 周的平均差依次为 '+b.annual.map(point).join('、')+'。';
  $('#variations').innerHTML=table(['时段','原周均','突破后周均','差值','突破后周均回撤','突破后清仓','五种最低周均','五种最小差值'],z.grid.filter(a=>a.size===s).map(a=>[data.timing[a.time],val(a.base),val(a.ret),point(a.delta),pct(a.dd),a.count,val(a.minRet),point(a.minDelta)]));
  $('#explanation').textContent='合计 6 组时段和 3 种预算。18 个设置中有 '+z.grid.filter(x=>x.delta>0).length+' 个加入突破后周均改善，'+z.grid.filter(x=>x.minRet>0).length+' 个在五种主要成交情境下均盈利。不同设置共用同一批历史，不独立。';
  $('#jointNote').textContent='三套共用参数时，全期事后共测试 '+num(joint.grid)+' 组。其中 '+num(joint.qualified)+' 组在三套系统的五种情境下都符合回撤限制并清仓至少 72 笔。取各组表现最差的系统和情境，最高周均净收益为 '+pct(joint.floor)+'。';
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
  $('#signal').innerHTML=y?'<b>'+stock(y[0])+'</b> · 近一次涨停在 '+y[1]+' 个交易日前，当时 '+y[13]+' 连板。昨收相对板价 '+pct(y[10],2)+'，调整期最低 '+pct(y[11],2)+'。<br>本根成交 '+num(y[2])+' 万元，股价涨跌 '+pct(y[3],2)+'，相对均价 '+pct(y[7],2)+'。同行平均涨跌 '+pct(y[8],2)+'，其中 '+ratio(y[9])+' 上涨。<br>净分 '+pct(y[4])+' · '+data.filters[z[5]]+' · '+stage(x)+'。':x?stage(x)+'。'+gate(z[4])+'。':'当季没有新订单。';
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
  $('#checklist').innerHTML=active.length?table(['时点','首名','距涨停','涨跌','均价偏离','净分','判定','拟卖点'],active.map(v=>{
   const z=v[3];return [data.times[v[0]],stock(z[0]),z[1]+' 日',pct(z[3]),pct(z[7]),pct(z[4]),stage(v),data.sales[z[5]]];
  }),active.findIndex(v=>v[4])):'';
  $('#history').hidden=!observe;
  if(observe){
   const trail=observe.trail;
   $('#origin').textContent=stock(code)+' · '+observe.event+' 收盘涨停，距信号 '+observe.age+' 个交易日';
   const width=compact.matches?330:680,n=trail.length,upper=Math.max(0,...trail.map(x=>x[2])),lower=Math.min(0,...trail.map(x=>x[3])),range=upper-lower||1;
   const X=i=>48+(width-72)*(i+.5)/n,Y=v=>13+(upper-v)*94/range;
   const lines=trail.map(([d,c,h,l,r],i)=>'<g><title>'+d+' 收盘相对板价 '+pct(c)+'</title><line x1="'+X(i)+'" y1="'+Y(h)+'" x2="'+X(i)+'" y2="'+Y(l)+'" stroke="var(--minor)" stroke-width="3"/><circle cx="'+X(i)+'" cy="'+Y(c)+'" r="4" fill="var(--accent)"/>'+(n<=5||!compact.matches||i%2===0?'<text x="'+X(i)+'" y="128" text-anchor="middle">'+d.slice(5)+'</text>':'')+'</g>').join('');
   $('#path').innerHTML='<svg role="img" aria-label="涨停日至昨日相对板价的高低区间与收盘价" viewBox="0 0 '+width+' 137"><path d="M42 '+Y(0)+' H'+(width-10)+'" stroke="var(--minor)" stroke-dasharray="4 4"/><text x="0" y="13">'+pct(upper,1)+'</text><text x="0" y="110">'+pct(lower,1)+'</text>'+lines+'</svg>';
   $('#track').innerHTML=table(['历史日期','收盘相对板价','最高','最低','成交量相对板日'],trail.map(([d,c,h,l,v])=>[d,val(c,2),pct(h,2),pct(l,2),ratio(v)]));
  }
  const reference=bar?'<p>参照价 '+(bar[0]/100).toFixed(2)+' 元，下根开价 '+(bar[1]?(bar[1]/100).toFixed(2)+' 元':'缺失')+'。预算 '+p[6]+'%，最多 '+p[8]+' 只。原拟'+data.sales[yes[5]]+'退出。'+(gap?'同刻次名为 '+stock(gap[0])+'，未递补。':'')+'</p>':'';
  $('#fills').innerHTML=reference+(events[day].map(tradeLine).join('')||'当日无成交。');
  $('#positions').innerHTML='<b>收盘权益 '+num(nav)+' 元</b> · 现金 '+num(cash)+' 元 · 周内最深回撤 '+pct(dd,2)+(lock?' · 暂停新买':'')+'<br>'+(live?pos.map(([,c,n,v])=>stock(c)+' · '+num(n)+' 股 · '+ratio(v/nav)).join('<br>'):'日末空仓');
  $('#later').hidden=status!==1;
  if(status===1){
   const orders=book.orders.filter(q=>q[10]===day),sold=orders.filter(q=>q[3]),done=sold.at(-1)?.[9]===2;
   const total=orders.reduce((v,q)=>v+(q[3]?1:-1)*q[5]*q[6]-q[7],0);
   $('#outcome').innerHTML='<p>'+(done?'扣费后本笔净损益 '+num(total)+' 元。':'期末尚未清仓，未计入清仓胜率。')+'</p>'+sold.map(tradeLine).join('');
  }
 }
 function matches(i,k){
  const v=book.daily[i],a=book.evidence[i][3]?.age;
  return k==='all'||k==='buy'&&v[5]===1||k==='none'&&!v[6]||k==='skip'&&v[6]&&v[5]!==1||v[5]===1&&(k==='near'&&a<=4||k==='mid'&&a>=5&&a<=7||k==='far'&&a>=8)||k==='sell'&&events[i].some(x=>x[3]);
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
 const family=t=>Object.keys(data.groups).find(g=>data.groups[g].includes(t));
 const compact=matchMedia('(max-width:650px)');
 const peers=()=>[...['walk','c1','c0'].filter(t=>t!==mode).slice(0,2),mode];
 const model=()=>data.models[id];
 const point=x=>(x>0?'+':'')+(x*100).toFixed(3)+' 个百分点';
 const title=t=>`<button data-show="${t}">${data.modes[t]} ↗</button>`;
 const hintPlan=rationale;
 function header(){
  const a=account(),s=a.stats;
  document.documentElement.dataset.who=id;document.title=people[id]+' · 涨停后的调整与再入场';
  all('.brand,.back').forEach(b=>b.href='../../?who='+id);
  $('#previous').href='../hold/?id='+id;
  $('#mode').value=mode;all('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  $('#people').innerHTML=ids.map(i=>{
   const z=account(mode,i).stats;
   return `<button data-id="${i}" aria-pressed="${id===i}"><span class="identity"><b>${people[i]}</b><small>${z.count} 笔清仓<span class="dot"> · </span><span class="ddtext">周均回撤 ${pct(z.dd,2)}</span></small></span><span class="preview"><small>周均净收益</small>${val(z.ret)}</span></button>`;
  }).join('');
  $('#hint').classList.toggle('after',family(mode).includes('事后')||family(mode).includes('追加')||family(mode).includes('补充'));
  $('#hint').textContent=family(mode)+' · '+hintPlan();
  $('#title').textContent=people[id]+' · '+data.modes[mode];
  $('#target').textContent=(target(s)?'达到':'未同时达到')+'周均净收益 ≥ 1.8%、周均回撤 ≥ −3% 的目标。';
  $('#summary').innerHTML=[['周均净收益',val(s.ret),s.hits+' 周收益达到 1.8%'],['周均回撤',val(s.dd),s.breaches+' 周内回撤超过 3%'],['全程最大回撤',val(s.mdd,2),'最差周内回撤 '+pct(s.worst,2)],['期末权益','<b>'+num(Math.round(100000*(1+s.total)))+' 元</b>','初始 10 万元 · 累计 '+pct(s.total,2)]].map(([label,x,sub])=>`<div><span>${label}</span>${x}<small>${sub}</small></div>`).join('');
  $('#changes').innerHTML=[['原周均净收益',val(s.ret)],['去掉最高一周',val(a.spread.withoutBest)],['去掉最佳连续四周',val(a.spread.without4)],['五种成交最低周均',val(a.minimum)]].map(([t,v])=>`<div><span>${t}</span><strong>${v}</strong></div>`).join('');
  $('#tailNote').textContent='有 '+a.excluded+' 天曾跳过未达净分门槛的首选。其中 '+a.replaced+' 天在稍晚时点重新选出一只。';
  const tags=[...new Set([mode,'walk','c0','c1','c2','shared','sharedBreak','defense'])];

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
  $('#files').innerHTML=[[data.segments[mode]+'-'+id,'当前方案所在账本'],['report','全部方案'],['paired','分组比较'],['shared','共用参数'],['checks','特征复核'],['universe','股票池'],['learn','训练边界']].map(([f,t])=>'<a download href="'+file(f)+'">'+t+(packed(f)?' GZ':'')+' ↓</a>').join('')+[...new Set(['walk','c1','sharedBreak','maxRet'])].map(t=>'<a download href="./'+id+'-'+t+'.csv">'+data.modes[t]+' CSV ↓</a>').join('')+'<a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/return/method.md">方法与限制 ↗</a>';


 }
 async function show(){
  const turn=++token;book=null;const url=new URL(location.href);url.searchParams.set('id',id);url.searchParams.set('mode',mode);history.replaceState(null,'',url);
  header();chart();list();stress();validation();compare();
  const a=account();
  $('#freq').textContent=`${a.signals} 天出现首选，开仓 ${a.entries} 笔。可切换系统对照同一天。`;
  $('#diary').hidden=true;$('#load').textContent='正在读取本系统的模拟交割与时点记录…';
  all('.dateNav select,.dateNav button').forEach(x=>x.disabled=true);
  try{
   const [b,m]=await Promise.all([load(data.segments[mode]+'-'+id),load('../relay/market')]);if(turn!==token)return;
   book=b[mode];market=m;all('.dateNav select').forEach(x=>x.disabled=false);$('#recent').disabled=!a.entries;
   prepare(true);$('#load').textContent='';$('#diary').hidden=false;
   if(location.hash==='#guide')$('#guide').open=true;
   if(['#guide','#day','#trend','#compare','#hold','#sensitivity','#stress','#all'].includes(location.hash))$(location.hash).scrollIntoView();
  }catch(e){console.error(e);if(turn===token)$('#load').innerHTML='交割数据加载失败。 <button data-retry>重新读取</button>'}
 }
 function bind(){
  $('#mode').onchange=e=>{mode=e.target.value;show()};
  $('#group').onchange=list;$('#sizing').onchange=compare;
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
   if(x.scan!==undefined){scan=Number(x.scan);updateChecks();$('#lineup [data-scan="'+scan+'"]').focus({preventScroll:true})}
   if(x.buy!==undefined){day=Number(x.buy);$('#filter').value='all';prepare(false);$('#later').open=true;$('#day').scrollIntoView()}
   if(x.retry!==undefined)show();
  });
 }
 async function start(){
  try{
   if(!q.get('mode')||q.get('mode')==='walk')load('walk-'+id).catch(()=>{});load('../relay/market').catch(()=>{});
   [data,names,paired,joint]=await Promise.all(['report','../stable/names','paired','shared'].map(load));
   if(Object.hasOwn(data.modes,q.get('mode')))mode=q.get('mode');
   $('#mode').innerHTML=Object.entries(data.groups).map(([g,t])=>`<optgroup label="${g}">${t.map(k=>option(k,data.modes[k])).join('')}</optgroup>`).join('');
   $('#group').innerHTML=option('all','全部方案')+Object.keys(data.groups).map(g=>option(g,g)).join('');
   $('#guideBtn').onclick=()=>{$('#guide').open=true};
   const initial=data.days.indexOf(q.get('date'));if(initial>=0)day=initial;
   bind();const opening=show();$('#notice').hidden=true;$('#body').hidden=false;await opening;
  }catch(e){console.error(e);$('#notice').hidden=false;$('#notice').innerHTML='页面未完整加载。 <button id="retry">重新载入</button>';$('#retry').onclick=()=>location.reload()}
 }
 start();
})();
