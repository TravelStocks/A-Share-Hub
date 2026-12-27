'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.approach34;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.approach34[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['观察资金能否把成交活跃的强势股推向涨停。','从近期有触板记录的股票里寻找接力和开板后的修复。','先看其他同行能否共同走强，再看个股靠近涨停时的承接。'];
const groups=['昨成交至少 2 亿元。近 5、10 或 20 日涨幅至少达到 4.5%、9%、15% 中的一项，或昨成交至少 8 亿元。昨收距 20 日高点不超过 18%，信号时累计成交至少 2,000 万元。','主板，昨日触板或近五日封板。近十日涨幅低于 80%，昨收距 20 日高点不超过 22%。','主板，昨收距 20 日高点不超过 18%。至少 5 只其他同行，均涨幅领先市场，上涨占比至少 45%，至少一只涨幅达 2%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='g1m0',day=0,week=155,scene=0,token=0;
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
 const alt=info().alt,a=equity(info()),b=equity(model()[alt]),n=week+1;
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
const section=k=>String(db.kinds[k]),post=()=>db.kinds[mode]===7;
const pass=(a,b)=>a>=.018&&b>=-.03;
function overview(){
 const a=info(),s=a.stats,g=a.ledger,b=model()[a.alt].stats;
 el('overview').classList.toggle('retrospective',post());
 text('title',name()+'　'+db.modes[mode]);
 text('caption',mode==='g0m8'?'首封候选中有 98.27% 的下一根仍以涨停价开盘。此处按昨日成交额选股，查看拒单和成交的差别。':post()?'已用全期结果挑选参数，仅作事后对照。原系统保持不变。':ideas[person()]+' 历史模拟，原策略保持不变。');
 html('quick',[['g1m0','涨幅五成'],['g1m2','八成半'],['g1m4','触板未封'],['g1m5','封后打开'],['g1m7','再冲九成'],['g0m8','首次封板'],['g1m9','同行已封'],['robust','逐季筛选'],['highest','事后最高']].map(([k,v])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${v}</button>`).join(''));
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['剔除前三股后周均',ret(a.pressure.omit[2][0])]]));
 html('ledger',[['隔夜',g.overnight],['盘中',g.session],['交易摩擦',g.cost]].map(([label,n])=>`<span>${label}周均贡献<strong>${ret(n)}</strong></span>`).join('')+`<span>平仓 <strong>${s.count} 笔</strong></span><span>最差一周回撤 <strong>${pct(s.worst,2)}</strong></span>`);
 const fractions=current().settings.map(t=>t.plan[6]);
 const budget=fractions.length?'本方案单笔目标仓位最高 '+Math.max(...fractions)+'%，周均回撤并非最大损失上限。':'';
 const intro=!a.flags.entries?"本方案未能开仓，不能据此评价收益。":pass(s.ret,s.dd)?'历史全段达到两项数值目标，仍需跨期检验。':'历史全段未同时达到两项目标。';
 html('contrast','<b>'+intro+'</b> '+budget +(`与「${db.modes[a.alt]}」的周均差为 ${bp(s.ret-b.ret)}，按连续四周抽样的 95% 区间为 ${bp(a.ci[0])} 至 ${bp(a.ci[1])}，未校正重复筛选。`));
 chart()
}
function risk(){
 const a=info(),p=a.pressure,q=a.scenario[scene];
 text('riskLabel',name()+' · '+db.modes[mode]);
 html('omit',tbl(['整段重新成交','忽略信号','周均净收益','周均回撤','最大回撤','平仓笔数','末 52 周周均'],[p.base,...p.omit].map((r,i)=>[['保留原交易','跳过最大盈利一笔','跳过前三笔','跳过前三股全部信号'][i],i?p.ids[i-1].length:'—',ret(r[0]),pct(r[1]),pct(r[2],2),r[3],ret(r[9])]),3));
 html('lost',(p.codeTop.length?'剔除 '+p.codeTop.map(sym).join('、')+' 后，周均净收益变化 '+bp(p.omit[2][0]-a.stats.ret)+'。':'没有可剔除的正贡献股票。')+'按每笔净利润占入场前权益的比例排名。忽略指定信号后重算现金、持仓和停买状态，后续交易会随之改变。');
 html('winners',p.winners.length?'回看盈利交易　'+p.winners.slice(0,3).map(([t,j])=>`<button data-jump="${t}">${book.days[t]}　${sym(j)} ↗</button>`).join(''):'');
 html('parts',tbl(['连续区间','周均净收益','周均回撤','隔夜贡献','盘中贡献','交易摩擦','前三股占比','正贡献前三股'],[...a.parts,a.all].map(t=>[t.first+' 至 '+t.last,ret(t.ret),pct(t.dd),ret(t.overnight),ret(t.session),ret(t.cost),pc(t.topThreeShare),t.topCodes.slice(0,3).map(v=>v[0]).join('、')||'—'])));
 html('scenario',tiles([['周均净收益',ret(q[0])],['周均回撤',pct(q[1])],['最大回撤',pct(q[2],2)],['末 52 周周均',ret(q[6])]]));
 html('scenarios',tbl(['成交假设','周均净收益','周均回撤','最大回撤','平仓笔数','末 52 周周均'],a.scenario.map((r,i)=>[db.scenes[i],ret(r[0]),pct(r[1]),pct(r[2],2),r[4],ret(r[6])]),scene))
}

const blocked=(a,i)=>a.daily[i][5]===4&&a.facts[i]?.[3]?.[4]>0&&a.facts[i][3][0]/100>=a.facts[i][4]-.001;
function dayView(){
 const a=current(),v=a.daily[day],p=a.plan[day],[k,j,sale]=a.selected[day],[type,tm,g,b,u,h,sz,limit,pause,first,key,r]=p;
 const d=day+db.start;
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 const reason=blocked(a,day)?'次根开在涨停价，未买入':v[5]===11?'本期未选出合格参数':db.states[v[5]];
 const rule=g===6?db.special[person()]:db.explain[g];
 const saleRule=u?'若'+db.conditions[u].replace('。','')+'，延至下一观察点。最迟第 '+h+' 个交易日 14:30 提交卖单。':'按计划卖出，不续持。';
 let line=`<p><strong>${book.days[day]}　${post()?'事后选参 · ':''}${name()}　${reason}</strong></p><ol>`;
 html('noms','');html('currentChart','');el('currentChart').redraw=null;++chartEpoch;el('reality').hidden=j<0;
 if(j>=0){
  const [f,pred,mask,next,cap]=a.facts[day],[num,good,candidates]=a.members[day];
  const env=['昨封板股较昨收 '+ret(f[54],2)+'，较今开 '+ret(f[55],2),'昨首板股平均 '+ret(f[58],2)+'，连板平均 '+ret(f[59],2),'昨日炸板组较今开 '+ret(f[61],2)+'，市场强于开盘占比 '+pc(f[52])][person()];
  line+=`<li><b>${db.times[k]}　${sym(j)} · ${db.entries[type]}</b>　${db.exits[type]}五分钟收盘 ${money(f[0])} 元，昨收 ${money(f[1])} 元，涨停价 ${money(cap)} 元。已走完这段距离的 ${pc(f[64])}。</li>
   <li>市场上涨占比 ${pc(f[51])}，${env}。其他同行中 ${ints(f[76])} 只已触板，${ints(f[75])} 只当前封住。今日使用「${db.gates[g]}」。${rule}</li>
   <li>同刻 ${num} 个候选，${good} 个进入排序。${db.notes[r]} 模型估计买入并收盘封板的概率为 ${pc(pred[5])}。</li>
   <li>目标仓位 ${sz}%，最多持有 ${limit} 只。${v[5]===1?'初定'+db.sales[sale]+' 卖出。'+saleRule:'没有新持仓，沿用各笔旧仓的退出规则。'}</li>`;
  const paid=a.orders.find(o=>o[0]===d&&!o[3]);
  const order=paid?'实际买入 '+ints(paid[5])+' 股，成交均价 '+money(paid[6],3)+' 元，约占成交前权益 '+pc(paid[5]*paid[6]/paid[14])+'。':reason+'。';
  html('reality',`<b>信号之后 · ${stamp(d*48+k+1).slice(-5)} 至 ${slot(k+1)}</b>　${next[4]>0?'次根开盘 '+money(next[0]/100)+' 元，最低 '+money(next[2]/100)+' 元，最高 '+money(next[1]/100)+' 元，收盘 '+money(next[3]/100)+' 元。':'次根无有效成交量。'}${order}${blocked(a,day)&&next[2]/100<cap?'后续虽有低于涨停价的成交，原委托已取消。':''}`);
  html('noms',tbl(['同刻前 3 名','当时涨幅','同行领先市场','预估次日10:00','预估次日14:30','下行概率'],candidates.map(([stock,score,a,b,p,now,peer])=>[sym(stock),ret(now,2),bp(peer),ret(a),ret(b),pc(p)]),0));
  currentPlot=plotDay(day,j,k,f[1]);
 }else line+=`<li>${sz?'从 '+db.timing[tm]+' 起，未出现同时通过「'+db.entries[type]+'」、市场条件和排序门槛的信号。':'训练样本内没有满足要求的方案，未开新仓。'}既有持仓沿用原退出条件。</li>`;
 html('fact',line+'</ol>');
 const up=[0,1,2,3,6,7,9].includes(type)?'收盘须高于本根开价与前根收价，且不低于累计均价。':'';
 html('guide',`<p><b>理念与选股</b>　${ideas[person()]}${groups[person()]} 基础条件含昨日成交至少 8,000 万元、20 个有效历史交易日等。</p>
 <p><b>择时与环境</b>　${sz?db.timing[tm]+' 至 14:45。'+rule:'本期暂停。'} 同日同股的每种形态仅使用首次合格记录，不把之后发生的情况提前用于下单。</p>
 <p><b>买点</b>　${sz?db.exits[type]+up+db.notes[r]:''} 收线后在下一根尝试成交，开在涨停价放弃。涨幅进度用信号收盘价减昨收，再除以涨停价与昨收的价差。五分钟行情无法确认排队顺序。</p>
 <p><b>卖点与风险</b>　${j>=0&&v[5]===1?db.sales[sale]+'。'+saleRule:'旧仓以建仓时的计划为准。'} T+1 模拟，跌停、停牌或成交不足顺延。周内回撤达到 3% 暂停新买，旧仓仍有风险。成交表时间为五分钟区间起点。</p>
 <p>下行概率估计的是扣买入成本后，持有至当日收盘或次日 10:00 起卖出时，任一模拟净收益低于 −3% 的可能性。未成交按零收益参与训练。</p>`);

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}

const tapeCache=new Map();
let chartEpoch=0,currentPlot;
const slot=k=>{const m=570+5*(1+k)+(k>=24?90:0);return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')};
function spark(host,label,ref,k,lines,peek=false){
 const [c,a,o,bars,limit]=lines,node=el(host);
 html(host,`<div class="plot"><div class="flex"><strong>${label}</strong><span><span class="key">五分钟高低与收盘</span><span class="key avg">累计均价</span><span class="key cap">涨停价 ${money(limit)}</span></span></div><div class="figure"></div><input aria-label="移动观察时点" type="range" min="0" max="${peek?47:k}" value="${k}"><div class="flex"><output></output><label><input class="all" type="checkbox" ${peek?'checked':''}> 展开信号之后</label></div></div>`);
 const $=q=>node.querySelector(q),slider=$('[type=range]'),whole=$('.all'),figure=$('.figure');
 const avg=a.map(v=>v===-9999?null:ref*(1+v/1e4));
 function graph(){
  const n=whole.checked?47:k;slider.max=n;const i=Math.min(+slider.value,n);
  const raw=bars.slice(0,n+1);
  const W=Math.max(255,node.clientWidth-30),H=W<540?195:224,L=49,R=W-16,T=12,B=H-28;
  const bottom=Math.min(limit-.02,...raw.map(r=>r[2]>0?r[2]/100:limit),...avg.slice(0,n+1).filter(v=>v)),pad=(limit-bottom)*.09;
  const upper=limit+pad,lower=bottom-pad;
  const X=t=>L+(R-L)*(t+.5)/(n+1),Y=v=>B-(v-lower)/(upper-lower)*(B-T);
  const axis=Array.from({length:5},(_,j)=>{const v=bottom+(limit-bottom)*j/4;return `<path class="grid" d="M${L} ${Y(v)}H${R}"/><text x="${L-6}" y="${Y(v)+4}" text-anchor="end">${money(v)}</text>`}).join('');
  const trace=series=>series.slice(0,n+1).map((r,t)=>r?((t&&series[t-1]?'L':'M')+X(t)+' '+Y(r)):'').join(' ');
  const marker=avg[i]===null?'':'<circle cx="'+X(i)+'" cy="'+Y(avg[i])+'" r="3" fill="#b57e22"/>';
  const marks=raw.map(([op,h,l,cl],t)=>!cl?'':`<path d="M${X(t)} ${Y(h/100)}V${Y(l/100)}" stroke="var(--price)" stroke-width="${Math.min(4,(R-L)/(n+1)*.40)}" opacity=".42"/><circle cx="${X(t)}" cy="${Y(cl/100)}" r="${t===i?4:1.6}" fill="var(--price)"/>`).join('');
  const labels=(n===0?[0]:n<3?[0,n]:[0,Math.floor(n/2),n]).map(t=>`<text y="${H-5}" x="${X(t)}" text-anchor="${n===0?'middle':t===0?'start':t===n?'end':'middle'}">${slot(t)}</text>`).join('');
  figure.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="价格以元计，红虚线为当日涨停价"><g>${axis}</g><path stroke="#bb462f" stroke-width="1.6" stroke-dasharray="6 3" d="M${L} ${Y(limit)}H${R}"/><path stroke="var(--price)" fill="none" stroke-width="1.8" d="${trace(raw.map(r=>r[3]/100))}"/><path stroke="#b57e22" stroke-width="1.8" fill="none" d="${trace(avg)}"/><path stroke="var(--accent)" stroke-dasharray="2 4" d="M${X(k)} ${T}V${B}"/><path stroke="var(--minor)" opacity=".6" d="M${X(i)} ${T}V${B}"/>${marker}${marks}${labels}</svg>`;
  const [op,h,l,cl]=raw[i];
  $('output').textContent=slot(i)+(i>k?'　信号后':i===k?'　观察点':'')+(cl?'　开 '+money(op/100)+'　高 '+money(h/100)+'　低 '+money(l/100)+'　收 '+money(cl/100)+'　均 '+(avg[i]?money(avg[i],3):'—'):'　无报价');
  figure.onpointerdown=e=>{const b=figure.getBoundingClientRect();slider.value=Math.floor(((e.clientX-b.left)/b.width*W-L)*(n+1)/(R-L));graph()}
 }
 slider.oninput=graph;whole.onchange=()=>{if(!whole.checked)slider.value=k;graph()};graph();
 node.redraw=graph
}
async function plotDay(t,j,k,ref){
 const request=++chartEpoch;
 const key=db.q[t];text('currentChart','读取分时曲线…');
 try{
  if(!tapeCache.has(key))tapeCache.set(key,read('view/tape-'+key));
  const rec=await tapeCache.get(key);
  if(request!==chartEpoch)return;
  spark('currentChart',sym(j)+'　'+book.days[t]+' · '+slot(k)+' 信号',ref,k,rec[t+'-'+j])
 }catch(err){tapeCache.delete(key);if(request===chartEpoch)html('currentChart','曲线加载失败。<button id="replot" class="linkish">重试</button>')}
}
function example(){
 const i=+el('case').value,r=db.case[i];
 spark('caseChart',r.date+'　'+r.code+' · '+slot(r.k)+' 观察',r.ref,r.k,r.chart,true);
 text('caseNote',[
  '巨轮智能 14:30 收在涨停价 8.54 元，下一根以 8.54 元开盘，随后回落到 8.38 元。按开盘价判断时已经放弃买入。事后看见低价也不能补记成交。',
  '合锻智能 09:35 收在涨停价 26.16 元，以后 47 根四价均为 26.16 元。可以用于观察板块强弱，本轮不会在已封住的价格模拟买入。',
  '特发信息 09:40 首次触板后收在 7.72 元。昨日成交额约 7,153 万元，基础门槛为 8,000 万。把门槛降至 4,000 万，来去由心模型在该时点选中它。',
  '志特新材全部 48 根都开收于 27.82 元，但第一根和第四根最低分别为 27.50、27.32 元。只用收盘价判断会漏掉这两次短暂打开。'
 ][i])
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

const settingsTexts=['按昨日成交额排序，不看预估。','要求两个次日卖点的预估平均净收益为正。','先检查专属市场环境，要求预估平均净收益为正。','训练时把成交根触板后的正收益归零，按新的次日 10:00 估计排序。盈利且回吐有限可续持。','从 13:05 才接受新的形态，预估平均净收益须为正。','按买入且当日收盘封板的预估概率排序。'];
function fixed(){
 const i=+el('fixed').value,keys=db.entries.map((_,j)=>'g'+i+'m'+j),base=model()[keys[0]].stats;
 text('fixedText',settingsTexts[i]+' 目标 45%，原定次日 10:00 退出。涨幅进度为从昨收到涨停价已走完的比例。');
 html('seven',tbl(['点选入场方式','信号','买入','封板拒单','周均净收益','周均回撤','最大回撤','取消成交根触板后周均'],keys.map((k,j)=>{
  const a=model()[k],s=a.stats;
  return [`<button class="linkish" data-mode="${k}">${db.entries[j]} ↗</button>`,a.flags.signals,a.flags.entries,a.limit.openRejected,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(a.queue[1][0])]
 }),keys.indexOf(mode)));
 const l=model()[keys[8]],higher=keys.filter(k=>model()[k].stats.ret>base.ret&&model()[k].stats.dd>=base.dd).length;
 text('fixedRead','首次五分钟收在涨停价时，本组共有 '+l.flags.signals+' 次信号，其中 '+l.limit.openRejected+' 次因次根开盘涨停未成交，实际买入 '+l.flags.entries+' 次。相比涨幅走完五成的对照，有 '+higher+' 组提高周均净收益且周均回撤未加深。')
}
function limits(){
 const a=info(),h=a.limit;
 text('limitLabel',name()+' · '+db.modes[mode]);
 html('pipeline',tiles([['提名',ints(a.flags.signals)],['次根开盘涨停',ints(h.openAtLimit)],['因此拒单',ints(h.openRejected)],['实际买入',ints(a.flags.entries)]]));
 text('explainLimit','次根开盘涨停的提名中，另有 '+h.notAttempted+' 次先被持仓、同股或周内停买限制拦下。下表按实际买入所在的五分钟线分组，净盈亏含期末未平仓市值。');
 html('attribution',tbl(['成交根状态','开仓','完整平仓','盈利平仓','净盈亏（元）','周均贡献','近 52 周贡献'],[['sealed','收在涨停价'],['broken','触板未封'],['clean','未触板'],['all','合计']].map(([k,title])=>{const q=h[k];return [title,q.entries,q.closed,q.winning,color(q.pnl,money(q.pnl)),ret(q.weekly),ret(q.last52)]}),3));
 html('removeFill',tbl(['成交机会减少时','周均净收益','周均回撤','全程最大回撤','平仓','近 52 周周均'],[a.pressure.base,...a.queue].map((q,i)=>[['基准成交','取消次根收涨停的买入','取消次根触板的买入'][i],ret(q[0]),pct(q[1]),pct(q[2],2),q[3],ret(q[9])]),0));
 html('contacts',tbl(['全部候选 · 三风格去重','事件','次根开涨停','次根全程涨停','后来打开','开价低于涨停'],Object.values(db.candidate).slice(1).map((r,i)=>[db.entries[i],ints(r.slots),ints(r.nextOpenAtLimit),ints(r.nextAllAtLimit),ints(r.openLimitButLower),ints(r.nextOpenBelow)]),8));
}
const gapTitle=r=>r.mode<0?'全部模式':db.entries[r.mode];
function study(){
 const f=book.static.front,b=book.static.full,head=f[0],n=b[0].train;
 html('paths',tbl(['前段选出各组最高','前段周均','前段周均回撤','后段周均','后段周均回撤','后段最大回撤','后段平仓'],f.map(r=>{
  if(!r.train)return[gapTitle(r),'无合格方案','—','—','—','—','—'];
  const a=r.train.base,d=r.hold.base;
  return [gapTitle(r),ret(a[0]),pct(a[1]),ret(d[0]),pct(d[1]),pct(d[2],2),d[3]]
 }),0));
 html('holdNote',`<b>${name()} · </b>前 104 周有 ${ints(head.hits)} 组达到两项目标。前段最高组的入场条件为「${db.entries[head.train.plan[0]]}」，后段周均 ${ret(head.hold.base[0])}。全期事后最高 ${ret(n.base[0])}，最大回撤 ${pct(n.base[2],2)}。研究反复使用同一段历史，尚需未来验证。`);
 html('full',tbl(['事后最高组','合格配置','周均净收益','周均回撤','最大回撤','去前三股周均','15 情境最低周均'],b.map(r=>{
  if(!r.train)return[gapTitle(r),0,'—','—','—','—','—'];
  const t=r.train,b=t.base,k=r.mode<0?'highest':'top'+r.mode;
  return [`<button class="linkish" data-mode="${k}">${gapTitle(r)} ↗</button>`,ints(r.eligible),ret(b[0]),pct(b[1]),pct(b[2],2),ret(t.omit[2]),ret(t.floor)]
 }),0))
}
let extraData;
async function extra(){
 const which=id;
 const cash=db.liquid.models[id];
 html('liquid',tbl(['昨日最低成交额','四千万 · 信号','周均净收益','八千万 · 信号','周均净收益','1.6 亿 · 信号','周均净收益'],cash.map((arr,i)=>[db.entries[i],...arr.flatMap(q=>[q.signals,ret(q.result[0])])]),4));
 text('liquidNote','仅看「首次触板未封」，从八千万降到四千万，共增加 '+cash[4][0].added+' 个交易日的信号，有 '+cash[4][0].changed+' 天改选。'+(id==='moon'?'乌江望月风格本身要求至少两亿，以上门槛都不会放宽这条约束。':id==='laiqu'?'特发信息在 2024-01-22 09:40 因这项变化而入选。':'个别新增机会未必能抵消更多失败交易。'));
 text('biasLabel',name());text('biasLoad','正在载入按日重训结果…');
 try{
  if(!extraData)extraData=read('shift');
  const study=await extraData;
  if(which!==id)return;
  const u=study.models[id],top=u.distribution[3];
  html('freq',tbl(['次日预估均值','事件','有信号日期','候选平均','按日平均','去最拥挤日后','可买比例'],u.distribution.map((r,i)=>[study.bands[i],ints(r.rows),r.daily,ret(r.raw),ret(r.mean),ret(r.without),pc(r.filled)]),3));
  html('biasNote',`${top.date} 一天就占预估超过 0.5% 的 ${ints(top.number)} 条，占该档全部记录的 ${pc(top.number/top.rows)}。候选平均为 ${ret(top.raw)}，改为先求当日平均、再按日平均为 ${ret(top.mean)}。两项均为候选级模拟，按两种次日卖点等权，未买入计零。末三日不参与标签统计。`);
  html('weights',tbl(['训练与排序','买入','周均净收益','周均回撤','最大回撤','近 52 周','剔除前三股','15 情境最低'],u.walk.map((r,i)=>[study.types[i],r.entries,ret(r.metrics[0]),pct(r.metrics[1]),pct(r.metrics[2],2),ret(r.metrics[6]),ret(r.omit),ret(r.floor)]),1)+'<p>四组采用相同的逐季参数范围。日等权保留近期较高权重，消除同一天事件数带来的额外权重。原预测对照也在这个范围内重新选参。</p>');
  html('levels',tbl(['入场',...study.types],u.samples.map((row,i)=>[db.entries[i],...row.map(q=>ret(q.metrics[0]))])));
  html('fitTest',tbl(['新预测','前段最高周均','冻结后周均','冻结后周均回撤','全期事后周均','全期周均回撤','最大回撤'],u.choices.full.rows.map((row,i)=>{
   const f=u.choices.front.rows[i],d=row.train?.base;
   return [study.types[i+1],...(f.train?[ret(f.train.base[0]),ret(f.hold.base[0]),pct(f.hold.base[1])]:['无合格方案','—','—']),...(d?[ret(d[0]),pct(d[1]),pct(d[2],2)]:['无合格方案','—','—'])]
  })));
  text('biasLoad','')
 }catch(err){extraData=null;html('biasLoad','重训数据加载失败。<button id="retryExtra">重试</button>');console.error(err)}
}

function accounts(){
 const area=el('scope').value,tags=Object.keys(db.modes).filter(k=>section(k)===area);
 text('bounds',settingsTexts[+area]||(+area===6?'每季只使用此前已结束的行情选择规则，跨季持仓保留原退出条件。':'全期事后挑出的配置，不能视为当时可以选出的规则。'));
 html('accounts',tbl(['点方案切换','周均净收益','周均回撤','最大回撤','末 52 周周均','15 情境最低周均','去前三股周均','开仓数'],tags.map(tag=>{
  const a=model()[tag],s=a.stats;
  return [`<button class="linkish" data-mode="${tag}">${db.modes[tag]} ↗</button>`,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet),ret(Math.min(...a.scenario.map(x=>x[0]))),ret(a.pressure.omit[2][0]),a.flags.entries]
 }),tags.indexOf(mode)))
}
function settings(){
 html('plan',tbl(['季度首日','入场','起始','环境','排序','卖出','续持','目标仓位','训练周均','训练周均回撤'],current().settings.map((s,i)=>{
  const [m,t,g,b,u,,sz,,,,,r]=s.plan,train=book.walk[i].results[mode]?.base;
  return [`<button class="linkish" data-jump="${s.begin}">${book.days[s.begin]} ↗</button>`,...(sz?[db.entries[m],db.timing[t],db.gates[g],db.ranks[r],db.sales[b],db.styles[u],sz+'%',train?ret(train[0]):'—',train?pct(train[1]):'—']:['暂停','—','—','—','—','—','—','—','—'])]
 })))
}

async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第34轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

const files={models:'全部账户',parameters:'各期参数',signals:'入场指标明细',daily:'逐日决策',fills:'模拟交割',reviews:'卖点复核',weekly:'每周表现',segments:'分段贡献',stress:'移除重算',scenarios:'成交假设',frontier:'冻结检验',walk:'季度训练',queue:'成交敏感性',liquidity:'成交额门槛'};
function change(i){day=i;text('messageDay','');drawDetails();sync()}
function next(test){
 for(let i=1;i<=book.days.length;i++){
  const t=(day+i)%book.days.length;
  if(test(t)){const wrap=t<=day;change(t);if(wrap)text('messageDay','已回到样本开头继续查找。');return}
 }
}
function show(tag){
 mode=tag;el('mode').value=tag;
 el('refused').disabled=!info().limit.openRejected;el('entry').disabled=!info().flags.entries;el('signal').disabled=!info().flags.signals;
 el('scope').value=section(mode);text('messageDay','');
 if(+section(mode)<6)el('fixed').value=section(mode);people();overview();accounts();settings();risk();study();fixed();limits();drawDetails();sync()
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
  el('book').removeAttribute('aria-busy');show(mode);el('case').value=person();example();const side=extra();
  if(init&&location.hash)await alignTarget(location.hash,side)
 }catch(e){failed(e)}
}
async function alignTarget(hash,other){
 const node=el(hash.slice(1));if(!node)return;
 if(node.offsetTop>el('day').offsetTop){
  const target=book,subject=mode,changeAt=day;
  await Promise.all([other,details()]);
  await currentPlot;
  if(target!==book||subject!==mode||changeAt!==day||location.hash!==hash)return
 }
 node.scrollIntoView()
}
async function start(){
 const target=['moon','bibabu','laiqu'].includes(params.get('id'))?params.get('id'):'moon';db=(await getView(target)).db;const areas=db.groups;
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
 el('refused').onclick=()=>next(t=>blocked(current(),t));
 document.addEventListener('click',e=>{
  const jump=e.target.closest('a[href^="#"]');
  if(jump&&book&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey){const dest=jump.hash;requestAnimationFrame(()=>alignTarget(dest,extraData));return}
  const b=e.target.closest('button');if(!b)return;
  const data=b.dataset;
  if(b.id==='more')details();if(b.id==='replot')dayView();if(b.id==='retryExtra')extra();if(data.id)who(data.id);
  if(data.mode){show(data.mode);if(!b.closest('#quick'))el('overview').scrollIntoView()}
  if(data.jump!==undefined){change(Number(data.jump));el('day').scrollIntoView();details()}
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book){chart();el('currentChart').redraw?.();el('caseChart').redraw?.()}});
 html('fixed',options(areas.slice(0,6)));el('fixed').onchange=fixed;
 html('case',db.case.map((q,i)=>option(i,q.title)).join(''));el('case').onchange=example;
 await who(target,true);
 if('IntersectionObserver' in window){
  observer=new IntersectionObserver(entries=>{if(entries.some(v=>v.isIntersecting))details()},{rootMargin:'300px 0px'});
  observer.observe(el('day'))
 }else details()
}
start().catch(failed)
})();
