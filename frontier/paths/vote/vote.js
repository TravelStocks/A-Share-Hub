'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.vote31;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.vote31[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['寻找前期强势股休整后的再突破，观察昨日封板股的反馈和当日成交承接。','从分歧后的修复中寻找机会，控制近期累计涨幅和当日追高幅度。','先看同行能否一起走强，再确认个股突破，过滤缺少板块支持的信号。'];
const groups=['昨日成交至少 2 亿元，前板日五日涨幅超过 8%，现涨跌幅介于 −6% 与 +8.8%，累计量至少为昨日的 4%。','主板，昨收较前板收盘的涨幅低于 6%，近十日涨幅低于 60%，现涨跌幅在 −5.5% 至 +9.6% 之间。','主板，同业至少还有一只通过盘前初筛。其他同行平均涨幅超过市场，且至少一只涨幅达到 2%，本股涨跌幅介于 −5% 与 +4.5%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='raw_confirm',day=0,week=155,scene=0,token=0;
const cache={},model=()=>db.models[id],current=()=>book.accounts[mode],info=()=>model()[mode],person=()=>db.names.indexOf(id),name=()=>db.people[person()];
const sym=j=>j<0?'—':esc(book.symbols[j][1])+' <small>'+esc(book.symbols[j][0])+'</small>';
function stamp(t,close=false){
 let k=t%48,d=Math.floor(t/48)-db.start;
 let minutes=570+5*k+(k>=24?90:0)+(close?5:0);
 return (book.days[d]??'样本外')+' '+String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0')
}
function sync(){
 if(embed)return;
 const q=new URLSearchParams({id,mode,date:book.days[day],scene:String(scene)});
 history.replaceState(null,'','?'+q+location.hash)
}
function people(){
 html('people',db.names.map((k,i)=>{
  const s=db.models[k][mode].stats;
  return `<button data-id="${k}" aria-pressed="${k===id}"><span class="identity"><b>${db.people[i]}</b><small>周均回撤 ${pct(s.dd,2)}</small></span><span class="preview"><strong>${ret(s.ret)}</strong><small>周均净收益</small></span></button>`
 }).join(''))
}
function equity(a){return a.weekly.reduce((z,[r])=>{z.push(z.at(-1)*(1+r));return z},[10])}
function chart(){
 const alt=mode==='reference'?'raw_confirm':'reference',a=equity(info()),b=equity(model()[alt]),n=week+1;
 const W=Math.max(288,el('curve').clientWidth),H=W<600?195:220,L=36,R=W-18,T=12,B=H-28;
 const ceil=Math.ceil(Math.max(...a,...b)+.1),floor=Math.max(0,Math.floor(Math.min(...a,...b)-.1));
 const X=i=>L+(R-L)*i/156,Y=y=>B-(B-T)*(y-floor)/(ceil-floor);
 const line=(v,cls)=>`<polyline class="${cls}" points="${v.map((q,i)=>X(i)+','+Y(q)).join(' ')}"/>`;
 const axis=Array.from({length:5},(_,i)=>{const v=floor+(ceil-floor)*i/4;return `<path class="grid" d="M${L} ${Y(v)}H${R}"/><text x="${L-8}" y="${Y(v)+4}" text-anchor="end">${money(v,1)}</text>`}).join('');
 const labels=[0,52,104,156].map((v,i)=>`<text x="${X(v)}" y="${H-6}" text-anchor="${i===0?'start':i===3?'end':'middle'}">${['起点','52 周','104 周','156 周'][i]}</text>`).join('');
 html('curve',`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="所选方案和${db.modes[alt]}的净值对照，单位万元">${axis}${labels}${line(b,'base')}${line(a,'pick')}<path class="pointer" d="M${X(n)} ${T}V${B}"/><circle class="dot" cx="${X(n)}" cy="${Y(a[n])}" r="4.5"/></svg>`)
 html('keys',`<span>${db.modes[mode]}</span><span>${db.modes[alt]}</span>`)
 text('wn',n);el('week').value=week;
 html('value',`${db.fridays[week]}　权益 ${money(a[n])} 万　当周 ${ret(info().weekly[week][0],2)}　回撤 ${pct(info().weekly[week][1],2)}`)
}

const pc=x=>x==null?'—':money(100*x,1)+'%',ints=x=>money(x,0);
const areas={ref:'原方案',base:'固定投票条件',leaders:'每季调整投票条件',outer:'利用此前季度表现调整',post:'事后挑选固定名单',rolling:'事后挑选逐季名单'};
const section=k=>Object.keys(areas).slice(1).find(g=>Object.hasOwn(db[g],k))||'ref';
const post=()=>['post','rolling'].includes(section(mode));
const pass=(a,b)=>a>=.018&&b>=-.03;
function overview(){
 const a=info(),s=a.stats,g=a.ledger,b=model().reference.stats;
 el('overview').classList.toggle('retrospective',post());
 text('title',name()+'　'+db.modes[mode]);
 text('caption',post()?'已用全期结果挑选参数，仅作事后对照。原方案保持不变。':ideas[person()]+' 逐季回放，研究设计已接触历史样本。');
 html('quick',[['reference','原方案'],['raw_solo','单条规则'],['raw_confirm','三票确认'],['raw_hot','加环境条件'],['o_flex','跨季调整'],['highest','事后最高'],['r_highest','事后逐季最高']].map(([k,v])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${v}</button>`).join(''));
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['剔除前三股后周均',ret(a.pressure.omit[2][0])]]));
 html('ledger',[['隔夜',g.overnight],['盘中',g.session],['交易摩擦',g.cost]].map(([label,n])=>`<span>${label}周均贡献<strong>${ret(n)}</strong></span>`).join('')+`<span>平仓 <strong>${s.count} 笔</strong></span><span>最差一周回撤 <strong>${pct(s.worst,2)}</strong></span>`);
 const fractions=current().settings.filter(t=>t.plan).flatMap(t=>t.plan[4]>=2?[t.plan[7]]:t.plan[5]<2?[t.plan[6]]:t.plan.slice(6,8));
 const budget=fractions.length?'本方案单笔预算最高 '+Math.max(...fractions)+'%，周均回撤并非最大损失上限。':'';
 const intro=pass(s.ret,s.dd)?'历史全段达到两项数值目标，仍需跨期检验。':'历史全段未同时达到两项目标。';
 html('contrast','<b>'+intro+'</b> '+budget+(mode==='reference'?'点击「三票确认」查看规则如何共同选股。':`与原方案的周均差为 ${bp(s.ret-b.ret)}，按连续四周抽样的 95% 区间为 ${bp(a.ci[0])} 至 ${bp(a.ci[1])}，未校正重复筛选。`));
 chart()
}
function risk(){
 const a=info(),p=a.pressure,q=a.scenario[scene];
 text('riskLabel',name()+' · '+db.modes[mode]);
 html('omit',tbl(['整段重新成交','忽略信号','周均净收益','周均回撤','最大回撤','平仓笔数','末 52 周周均'],[p.base,...p.omit].map((r,i)=>[['保留原交易','跳过最大盈利一笔','跳过前三笔','跳过前三股全部信号'][i],i?p.ids[i-1].length:'—',ret(r[0]),pct(r[1]),pct(r[2],2),r[3],ret(r[7])]),3));
 html('lost',(p.codeTop.length?'剔除 '+p.codeTop.map(sym).join('、')+' 后，周均净收益变化 '+bp(p.omit[2][0]-a.stats.ret)+'。':'没有可剔除的正贡献股票。')+'按每笔净利润占入场前权益的比例排名。忽略指定信号后重算现金、持仓和停买状态，后续交易会随之改变。');
 html('winners',p.winners.length?'回看盈利交易　'+p.winners.slice(0,3).map(([t,j])=>`<button data-jump="${t}">${book.days[t]}　${sym(j)} ↗</button>`).join(''):'');
 html('parts',tbl(['连续区间','周均净收益','周均回撤','隔夜贡献','盘中贡献','交易摩擦','前三股占比','正贡献前三股'],[...a.parts,a.all].map(t=>[t.first+' 至 '+t.last,ret(t.ret),pct(t.dd),ret(t.overnight),ret(t.session),ret(t.cost),pc(t.topThreeShare),t.topCodes.slice(0,3).map(v=>v[0]).join('、')||'—'])));
 html('scenario',tiles([['周均净收益',ret(q[0])],['周均回撤',pct(q[1])],['最大回撤',pct(q[2],2)],['末 52 周周均',ret(q[6])]]));
 html('scenarios',tbl(['成交假设','周均净收益','周均回撤','最大回撤','平仓笔数','末 52 周周均'],a.scenario.map((r,i)=>[db.scenes[i],ret(r[0]),pct(r[1]),pct(r[2],2),r[4],ret(r[6])]),scene))
}

function gate(c){return (c>=3&&c!==27?'上涨占比至少 45%。':'')+db.explain[c]+([3,4,5,32].includes(c)?db.special[person()]:'')}
function dayView(){
 const a=current(),v=a.daily[day],p=a.plan[day],f=a.facts[day],[k,j,sale]=a.selected[day],[t,r,c,b,u,h,sz,limit,pause]=p;
 const d=day+db.start,cfg=a.settings.find(q=>q.begin<=day&&q.end>day),plan=cfg?.plan;
 const [who,support,together,seen,score,,best,nStocks]=a.signals[day];
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 const reason=j>=0?db.times[k]+'　'+sym(j)+'　·　'+db.states[v[5]]:db.states[v[5]];
 const saleRule=u?'续持条件为'+db.conditions[u].replace('。','')+'，未达到则卖出。最迟第 '+h+' 个交易日 14:30 提交卖单。':'到原卖点按计划卖出。';
 let line=`<p><strong>${reason}</strong>　${book.days[day]}　${post()?'事后选参 · ':''}${name()}</p><ol>`;
 if(j>=0){
  line+=`<li>${db.timing[t]}。${gate(c)} 市场上涨占比 ${pc(f[14])}。</li><li>${db.notes[r]} 当刻 ${f[2]} 只通过个股条件，${f[5]} 只符合本次排序和正分要求。${sym(j)} 距前板 ${f[1]} 日，五分钟收盘 ${money(f[7])} 元，昨高 ${money(f[6])} 元，同行均涨跌幅 ${ret(f[10],2)}。</li>`;
  if(who>=0)line+=`<li>环境 ${score}/4 分。${['半数上涨','昨日封板股转强','较前三根改善','策略特定条件'].map((s,i)=>s+(f[19+i]?' ✓':' ×')).join('　')}。${db.special[person()]}</li>`;
  line+=`<li>单笔上限 ${sz}%，最多 ${limit} 只，周内回撤达到 ${money(pause/100,1)}% 停买。原定${db.sales[sale]}卖出。${saleRule}</li>`
 }else line+=`<li>${sz===0?'本季没有通过训练门槛的配置，暂停开仓。':plan?'没有提名同时符合当前环境和最低票数要求。':'无符合时段、环境、个股条件及正分要求的信号。'} 持仓仍按原计划管理。</li>`;
 html('fact',line+'</ol>');
 el('members').hidden=!plan;html('rules','');html('noms','');
 if(plan){
  const [family,num,threshold,lag,min,max,cold,hot]=plan,kind=db.kinds[family],bank=book.banks[cfg.key],list=bank.lists[kind].slice(0,num);
  const events=(book.packets[cfg.key][kind][day]||[]).filter(([time,i])=>i<num&&(j<0||time<=k));
  const why=who>=0?`当时 ${seen} 条规则提名 ${nStocks} 只股票，所选股票获 ${support} 票，其中同刻 ${together} 票。沿用第 ${who+1} 条规则的卖点。`:`当日有 ${events.length} 条提名，通过环境条件的时点最多 ${Math.max(0,best)} 票。`;
  html('vote',`<b>${db.groups[family]}　${list.length} 条规则</b>　${lag?'当根及此前 '+lag+' 根':'同一根'}至少 ${threshold} 票，环境须在 ${min}–${max} 分。${min>=2?'本组单笔预算上限 '+hot+'%。':max<2?'本组单笔预算上限 '+cold+'%。':'低于 2 分预算 '+cold+'%，其余 '+hot+'%。'}${why} <br>${cfg.key==='full'?'事后使用全期数据选出名单':'训练期 '+bank.trainStart+' 至 '+bank.trainEnd}。每条规则每天只提名一次。${who>=0?'仅显示截至信号时已产生的提名。':''}`);
  html('noms',tbl(['提名时间','规则','股票','排序','计划卖点','计票状态'],events.map(([time,i,stock,sell])=>[db.times[time],i+1,sym(stock),db.ranks[bank.members[list[i]].plan[1]],db.sales[sell],j<0?'未触发':stock!==j?'不同股票':time<k-lag?'已过期':who===i?'计票 · 触发':'计票']),events.findIndex(row=>row[1]===who)));
  html('rules',tbl(['规则','时段','排序','环境','卖出','续持','训练周均','周均回撤','去前三笔周均'],list.map((key,i)=>{
   const x=bank.members[key],[t,r,c,b,u]=x.plan;
   return [i+1,db.timing[t],db.ranks[r],db.climates[c],db.sales[b],db.styles[u],ret(x.base[0]),pct(x.base[1]),ret(x.omit[1][0])]
  }),who))
 }else text('vote',cfg&&!cfg.fallback?'本季暂停新增持仓。':'沿用单条交易规则，无投票。');
 html('guide',`<p><b>理念与模式</b>　${ideas[person()]}${groups[person()]}</p><p><b>择时与环境</b>　${plan&&j<0?'各规则独立检查时段与市场环境，具体见上方规则列表。':!sz?'本期暂停开仓。':db.timing[t]+'，'+gate(c)}</p><p><b>择股与入场</b>　最近 2 至 10 个交易日曾封板，昨日未触板，五分钟阳线收过昨高且不低于均价，下一根才尝试成交。开价偏离信号超过 1% 或在涨跌停价时不买。${j>=0?db.notes[r]:''}</p><p><b>卖出</b>　${j>=0?db.sales[sale]+'。'+saleRule:'每笔持仓按入场时的卖点与续持条件检查。'} 受 T+1 和成交量限制，未售部分顺延。</p>`);

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}

function compare(){
 const list=['pair','confirm','many','hot','lean','flex','strict'],names=['同刻两票','三票确认','六票确认','三票且环境至少 2 分','三票且弱时减量','三票且强弱分别增减','同刻四票'];
 const med=arr=>[...arr].sort((a,b)=>a-b)[2];
 const rows=list.map(k=>db.kinds.slice(0,5).map(g=>{
  const x=model()[g+'_'+k].stats,y=model()[g+'_solo'].stats;
  return [x.ret-y.ret,x.dd-y.dd,x.mdd-y.mdd]
 }));
 const dual=arr=>arr.filter(([r,d])=>r>0&&d>=0).length;
 html('paired',tbl(['与同组单规则比较','周均提高','周均回撤变浅','同时改善','周均差中位数','周均回撤差中位数'],rows.map((arr,i)=>[names[i],arr.filter(x=>x[0]>0).length+' / 5',arr.filter(x=>x[1]>0).length+' / 5',dual(arr)+' / 5',bp(med(arr.map(x=>x[0]))),bp(med(arr.map(x=>x[1])))]),2));
 text('pairedText',name()+'的五组对照中，六票确认让 '+rows[2].filter(x=>x[1]>0).length+' 组周均回撤变浅，其中 '+dual(rows[2])+' 组周均收益也提高。三票确认有 '+dual(rows[1])+' 组同时改善。')
}

function study(){
 compare()
 const keys=['front','afront','full','afull'],c=book.choices;
 const titles=['前 104 周 · 固定名单','前 104 周 · 逐季更新','仅看全期 · 固定名单','仅看全期 · 逐季更新'];
 html('paths',tbl(['参数筛选范围','期内达标','不同交易路径','15 种成交均达标','去前三股仍达标','后 52 周继续达标'],keys.map((k,i)=>{
  const p=c[k];return [titles[i],ints(p.hits),ints(p.paths),ints(p.scenarios),ints(p.survived),p.hold==null||!p.hits?'—':ints(p.hold)]
 })));
 html('leaders',tbl(['期内最高组','筛选期周均','周均回撤','最大回撤','去前三股周均','后段周均','后段周均回撤'],keys.map((k,i)=>{
  const t=c[k].representatives.highest,b=t.train.base;
  return [titles[i],ret(b[0]),pct(b[1]),pct(b[2],2),ret(t.train.omit[2][0]),t.hold?ret(t.hold.base[0]):'—',t.hold?pct(t.hold.base[1]):'—']
 })));
 const t=c.front.representatives.highest;
 html('holdNote',`<b>${name()} · </b>${c.front.hits+c.afront.hits?'前 104 周两种筛法共 '+ints(c.front.hits+c.afront.hits)+' 组达到目标，后段仍达标 '+ints(c.front.hold+c.afront.hold)+' 组。':'前 104 周没有同时达标的配置。'}固定名单最高组从 ${ret(t.train.base[0])} 变为后段 ${ret(t.hold.base[0])}。后 52 周属于已反复研究过的历史，仍需未来验证。`)
}
function hypothesis(){
 text('question',['乌江望月 · 同行未连续走强，是否减半？','比巴卜作手 · 连板龙头与同组转弱，是否跳过？','来去由心 · 核心股和同行一起走弱，是否兑现一半？'][person()]);
 text('rule',['原方案信号出现时，剔除目标股，若同行平均涨幅未连续两根五分钟线领先市场，预算减半。观察不足则保留原计划。','用昨成交额打破连续涨停天数并列。若昨日最高连板股与昨日连板股等权均值同时下跌，取消原方案开仓。','在原方案 158 笔开仓中跟踪已有净浮盈的可卖持仓。用昨成交额最高的其他同行代表核心股，观察其与当日成交均价的关系，同时要求其他同行从领先市场转为落后。下一根尝试卖出一半。'][person()]);
 if(person()===2){
  html('test',tbl(['检查条件','触发','成交','改善笔数','变差笔数','净变化（元）','去最佳一笔（元）'],Object.values(db.saleTest).map(v=>[v.label,v.signals,v.filled,v.improved,v.worse,money(v.delta),money(v.withoutBest)])));
  text('reading','严格要求次日同步跌破仅发生两次。改为次日已在均价下方会增加样本，放宽到其他可卖日后结果也会变化。此处逐笔配对比较，没有把回笼现金用于下一笔。')
 }else{
  const x=db.cohort[id];
  html('test',tbl(['原账户重算','周均净收益','周均回撤','最大回撤','平仓笔数','期末权益（元）'],[x.reference,x.case].map((s,i)=>[i?'增加条件':'原方案',ret(s.ret),pct(s.dd),pct(s.mdd),s.count,money(s.end)])));
  text('reading',`共 ${x.signals} 个信号，触发 ${x.triggers} 次。周均收益变化 ${bp(x.paired.delta)}，配对抽样 95% 区间为 ${bp(x.paired.interval[0])} 至 ${bp(x.paired.interval[1])}，包含零。现有证据不足以替换原规则。`)
 }
}
function accounts(){
 const area=el('scope').value,tags=Object.keys(db.modes).filter(k=>section(k)===area);
 text('bounds',({ref:'沿用上一轮的原方案。',base:'规则名单逐季重选，投票和仓位条件固定。',leaders:'每季用当时已经结束的训练期，挑选规则、投票条件和仓位。',outer:'第一年沿用原方案。此后按此前逐季产生的提名重新选择投票和仓位条件。',post:'已看到全期结果。仅作事后诊断。',rolling:'名单按季产生，投票和仓位条件看过全段结果。'})[area]);
 html('accounts',tbl(['点方案切换','周均净收益','周均回撤','最大回撤','末 52 周周均','15 情境最低周均','去前三股周均','开仓数'],tags.map(tag=>{
  const a=model()[tag],s=a.stats;
  return [`<button class="linkish" data-mode="${tag}">${db.modes[tag]} ↗</button>`,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet),ret(Math.min(...a.scenario.map(x=>x[0]))),ret(a.pressure.omit[2][0]),a.flags.entries]
 }),tags.indexOf(mode)))
}
function settings(){
 const z=current().settings;
 el('plan').parentElement.hidden=!z.length;
 html('plan',tbl(['开始日期','规则选择','票数 / 规则数','回看根数','环境分','弱 / 强上限','最多持股','停买线'],z.map(s=>{
  const [f,n,k,lag,a,b,c,h,cap,stop]=s.plan||[];
  return [`<button class="linkish" data-jump="${s.begin}">${book.days[s.begin]} ↗</button>`,...(s.plan?[db.groups[f],k+' / '+n,lag,a+'–'+b,c+'% / '+h+'%',cap,money(stop/100,1)+'%']:[s.fallback?'沿用原方案':'暂停','—','—','—','—','—','—'])]
 })))
}

async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第31轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

let observer;
const loading=new Map();
function drawDetails(){
 const ready=!!current().daily;
 el('detail').hidden=ready;el('timeline').hidden=!ready;
 if(ready){dayView();return}
 html('detail','<button class="linkish" id="more">加载逐日提名和交割 ↓</button>');
 const r=el('day').getBoundingClientRect();
 if(r.top<innerHeight+320&&r.bottom>-300)details()
}
async function details(){
 if(!book||current().daily)return;
 const focus=book,chunk=current().chunk,key=id+'-'+chunk;
 text('detail','正在读取本方案的提名、交割和持仓…');
 let pending=loading.get(key);
 if(!pending){pending=read('view/'+key);loading.set(key,pending)}
 try{
  const data=await pending;
  for(const [k,row] of Object.entries(data))Object.assign(focus.accounts[k],row);
  if(focus===book&&current().chunk===chunk)drawDetails()
 }catch(e){
  if(focus===book&&current().chunk===chunk){
   html('detail','加载未完成。<button class="linkish" id="more">重试读取明细</button>');console.error(e)
  }
 }finally{loading.delete(key)}
}
async function getView(which){
 if(!cache[which])cache[which]=await read('view/'+which);
 return cache[which]
}

const files={models:'全部账户',policy:'各期参数',members:'投票规则',signals:'成员提名',daily:'逐日决策',fills:'模拟交割',reviews:'卖点复核',weekly:'每周表现',segments:'分段贡献',stress:'移除重算',scenarios:'成交假设',finalists:'达标配置逐项验证',cohort:'同行与接力验证',exit:'兑现浮盈逐笔验证'};
function change(i){day=i;text('messageDay','');drawDetails();sync()}
function next(test){
 for(let i=1;i<=book.days.length;i++){
  const t=(day+i)%book.days.length;
  if(test(t)){const wrap=t<=day;change(t);if(wrap)text('messageDay','已回到样本开头继续查找。');return}
 }
}
function show(tag){
 mode=tag;el('mode').value=tag;
 el('entry').disabled=!info().flags.entries;el('signal').disabled=!info().flags.signals;
 el('scope').value=section(mode);text('messageDay','');
 people();overview();accounts();settings();risk();study();hypothesis();drawDetails();sync()
}
function failed(e){
 el('wait').hidden=false;html('wait','读取失败，请使用新版浏览器重试。<button id="retry">重新加载</button>');el('retry').onclick=()=>location.reload();el('book').hidden=true;console.error(e)
}
async function who(target,init=false){
 const count=++token;
 try{
  el('book').setAttribute('aria-busy','true');if(!init)text('caption','正在读取所选策略的回测…');
  const view=await getView(target);
  if(token!==count)return;
  db=view.db;book=view.book;id=target;document.documentElement.dataset.who=id;
  if(init){
   day=book.days.indexOf(params.get('date'));
   if(day<0){day=current().last}
  }
  html('date',book.days.map((v,i)=>option(i,v)).join(''));
  el('wait').hidden=true;el('book').hidden=false;
  el('book').removeAttribute('aria-busy');show(mode);
  if(init&&location.hash)el(location.hash.slice(1))?.scrollIntoView()
 }catch(e){failed(e)}
}
async function start(){
 const target=['moon','bibabu','laiqu'].includes(params.get('id'))?params.get('id'):'moon';db=(await getView(target)).db;
 if(Object.hasOwn(db.modes,params.get('mode')))mode=params.get('mode');
 if(db.scenes[Number(params.get('scene'))])scene=Number(params.get('scene'));
 html('mode',Object.keys(areas).map(g=>`<optgroup label="${areas[g]}">${Object.keys(db.modes).filter(k=>section(k)===g).map(k=>option(k,db.modes[k])).join('')}</optgroup>`).join(''));
 html('scope',options(areas));html('scene',options(db.scenes));el('scene').value=scene;
 html('downloads',Object.entries(files).map(([k,v])=>`<button data-file="${k}">${v} ↓</button>`).join(''));
 el('mode').onchange=e=>show(e.target.value);
 el('scope').onchange=accounts;
 el('date').onchange=e=>change(+e.target.value);
 el('week').oninput=e=>{week=Number(e.target.value);chart()};
 el('scene').onchange=e=>{scene=Number(e.target.value);risk();sync()};
 el('prev').onclick=()=>change(day-1);el('next').onclick=()=>change(day+1);
 el('signal').onclick=()=>next(t=>current().selected[t][1]>=0);
 el('entry').onclick=()=>next(t=>current().daily[t][5]===1);
 document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const data=b.dataset;
  if(b.id==='more')details();if(data.id)who(data.id);
  if(data.mode){show(data.mode);if(!b.closest('#quick'))el('overview').scrollIntoView()}
  if(data.jump!==undefined){change(Number(data.jump));el('day').scrollIntoView();details()}
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book)chart()});
 await who(target,true);
 if('IntersectionObserver' in window){
  observer=new IntersectionObserver(entries=>{if(entries.some(v=>v.isIntersecting))details()},{rootMargin:'300px 0px'});
  observer.observe(el('day'))
 }else details()
}
start().catch(failed)
})();
