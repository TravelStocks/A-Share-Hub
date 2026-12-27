'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.reclaim32;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.reclaim32[asFile?key:((key==='pivot'||key==='pair')?key+'Data':key)];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['观察近期强势股在回落后能否重新获得承接。','从前日触过涨停或近期曾经封板的股票里寻找分歧后的修复。','观察同行走强时，个股能否结束回落。'];
const groups=['昨成交至少 2 亿元，近 5、10 或 20 日分别至少上涨 8%、14% 或 22% 之一，昨收距 20 日最高价回落不超过 16%。现涨跌幅 −6% 至 +10.5%，累计成交至少 2,000 万元。','主板，昨日触板或近 5 日封板，近 10 日涨幅低于 80%，距 20 日高点回落不超过 22%。现涨跌幅 −6.5% 至 +9.5%。','主板，近 5、10 或 20 日分别至少上涨 2.5%、4.5% 或 9% 之一，或近 10 日封板。距 20 日高点回落不超过 15%，现涨跌幅 −6% 至 +5.5%。至少五只其他同行，均涨幅领先市场、上涨占比至少 45%，至少一只涨幅达 2%。'];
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
 text('caption',post()?'已用全期结果挑选参数，仅作事后对照。原系统保持不变。':ideas[person()]+' 逐季回放，研究设计已接触历史样本。');
 html('quick',[['g1m0','收复均价'],['g1m1','收复开盘'],['g1m2','收复昨收'],['g1m6','再次跌破'],['g1m5','阳线对照'],['robust','逐季筛选'],['highest','事后最高']].map(([k,v])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${v}</button>`).join(''));
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['剔除前三股后周均',ret(a.pressure.omit[2][0])]]));
 html('ledger',[['隔夜',g.overnight],['盘中',g.session],['交易摩擦',g.cost]].map(([label,n])=>`<span>${label}周均贡献<strong>${ret(n)}</strong></span>`).join('')+`<span>平仓 <strong>${s.count} 笔</strong></span><span>最差一周回撤 <strong>${pct(s.worst,2)}</strong></span>`);
 const fractions=current().settings.map(t=>t.plan[6]);
 const budget=fractions.length?'本方案单笔预算最高 '+Math.max(...fractions)+'%，周均回撤并非最大损失上限。':'';
 const intro=pass(s.ret,s.dd)?'历史全段达到两项数值目标，仍需跨期检验。':'历史全段未同时达到两项目标。';
 html('contrast','<b>'+intro+'</b> '+budget +(`与「${db.modes[a.alt]}」的周均差为 ${bp(s.ret-b.ret)}，按连续四周抽样的 95% 区间为 ${bp(a.ci[0])} 至 ${bp(a.ci[1])}，未校正重复筛选。`));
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

const entryNotes=[
 '曾有收线比当时累计均价低至少 0.2%，上一根收线不高于当时均价，当前收线上穿当时均价。',
 '曾有收线比开盘价低至少 0.2%，上一根不高于开盘价，当前重新站上。',
 '曾有收线比昨收低至少 0.2%，上一根不高于昨收，当前重新站上。',
 '从第 3 根起，日低最近一次出现在首根之后且早于当前，较低点反弹至少 1.8%，收线高于均价。',
 '从第 3 根起，日内最低点较昨收下跌至少 3%，已回升至少 1.5% 且收线高于均价，相对昨收涨幅仍低于 1%。',
 '首根之后第一次收阳且收线高于前一根。无需先回落。',
 '较早曾技术性收复均价，上一根收在均价上方，当前收阴、低于上一根并跌回均价下方。此前收复未必满足本人的股票池条件。'
];
function gate(g){return g===6?db.special[person()]:db.explain[g]}
function dayView(){
 const a=current(),v=a.daily[day],p=a.plan[day],[k,j,sale]=a.selected[day],[type,tm,g,b,u,h,sz,limit,pause,r]=p;
 const d=day+db.start;
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 const reason=j>=0?db.times[k]+'　'+sym(j)+'　·　'+db.states[v[5]]:db.states[v[5]];
 const saleRule=u?'若'+db.conditions[u].replace('。','')+'，延至下一观察点。最迟第 '+h+' 个交易日 14:30 提交卖单。':'按计划卖出，不续持。';
 let line=`<p><strong>${reason}</strong>　${book.days[day]}　${post()?'事后选参 · ':''}${name()}</p><ol>`;
 html('noms','');html('currentChart','');el('currentChart').redraw=null;++chartEpoch;
 if(j>=0){
  const [f]=a.facts[day],[num,count,candidates]=a.members[day];
  line+=`<li>${db.timing[tm]} 起检查。${gate(g)} 当前上涨占比 ${pc(f[51])}，较前三根变化 ${bp(f[53])}，昨日封板组均涨跌幅 ${ret(f[54],2)}。</li><li>${sym(j)} 近五日 ${ret(f[25],2)}，近十日 ${ret(f[26],2)}，近二十日 ${ret(f[27],2)}。昨日成交 ${money(f[28])} 亿元，其他同行均涨跌幅 ${ret(f[40],2)}，与市场相差 ${bp(f[47])}。</li>`;
  line+=`<li><b>${db.entries[type]}</b>　收盘 ${money(f[0])} 元，累计均价 ${money(f[2],3)} 元，开盘 ${money(f[3])} 元，昨收 ${money(f[1])} 元。${entryNotes[type]}</li><li>同刻 ${num} 只符合入场条件，${count} 只可排序。${db.notes[r]} 单笔上限 ${sz}%，最多持有 ${limit} 只，周内回撤达 ${money(pause/100,1)}% 停买。</li><li>初定${db.sales[sale]}卖出。${saleRule}</li>`;
  html('noms',tbl(['同刻排序 · 最多三只','当前涨跌','同行领先市场','预估次日 10:00','预估次日 14:30','下行概率'],candidates.map(([stock,score,a,b,p,now,peer])=>[sym(stock),ret(now,2),bp(peer),ret(a),ret(b),pc(p)]),0));
  plotDay(day,j,k,f[1])
 }else line+=`<li>${sz===0?'本季没有通过训练门槛的配置，暂停开仓。':'从 '+db.timing[tm]+' 起，没有新的「'+db.entries[type]+'」同时满足市场和排序条件。'} 既有持仓仍按原规则管理。</li>`;
 html('fact',line+'</ol>');
 html('guide',`<p><b>理念与选股</b>　${ideas[person()]}${groups[person()]}</p><p><b>时段和环境</b>　${sz?db.timing[tm]+' 起至 14:45。'+gate(g):'本期暂停开仓。'}</p><p><b>入场</b>　${sz?entryNotes[type]+' '+db.notes[r]:''} 候选时点为当日首次合格记录，若当时未过时段或环境门槛，不会重复使用。收线后在下一根才尝试成交。</p><p><b>卖出</b>　${j>=0?db.sales[sale]+'。'+saleRule:'每笔持仓按入场时的卖点和续持条件检查。'} 新仓执行 T+1，受成交量或跌停限制时未售部分顺延。</p><p>下行指扣除买入成本后，到当日收盘或次日 10:00 开始卖出时的模拟收益低于 −3%。未开仓按零收益训练，概率只作比较。分时图按相对昨收的基点取整，价格可能有尾差。表内交易时刻为五分钟区间起点。</p>`);

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}

const tapeCache=new Map();
let chartEpoch=0;
const slot=k=>{
 const m=570+5*(1+k)+(k>=24?90:0);
 return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')
};
function spark(host,label,ref,k,lines,peek=false,facts=null){
 const [c,a,o]=lines,node=el(host);
 html(host,`<div class="plot"><div class="flex"><strong>${label}</strong><span><span class="key">收盘价</span><span class="key avg">累计均价</span><span class="key open">开盘价</span></span></div><div class="figure"></div><input aria-label="逐根查看收盘价与均价" type="range" min="0" max="${peek?47:k}" value="${k}"><div class="flex"><output></output><label><input class="all" type="checkbox" ${peek?'checked':''}> 查看全天走势</label></div></div>`);
 const $=q=>node.querySelector(q),slider=$('[type=range]'),whole=$('.all'),figure=$('.figure');
 function graph(){
  const n=whole.checked?47:k;
  slider.max=n;
  const i=Math.min(+slider.value,n);
  const v=[...c.slice(0,n+1),...a.slice(0,n+1),o,0].filter(r=>r!==-9999);
  const upper=Math.max(50,Math.ceil(Math.max(...v)/50)*50),lower=Math.min(-50,Math.floor(Math.min(...v)/50)*50);
  const W=Math.max(262,node.clientWidth-30),H=W<540?196:224,L=47,R=W-17,T=15,B=H-26;
  const X=t=>L+(R-L)*t/Math.max(1,n),Y=r=>B-(r-lower)/(upper-lower)*(B-T);
  const grid=Array.from({length:5},(_,j)=>{
   const r=lower+(upper-lower)*j/4;
   return `<path class="grid" d="M${L} ${Y(r)}H${R}"/><text x="${L-6}" y="${Y(r)+4}" text-anchor="end">${money(r/100,1)}%</text>`
  }).join('');
  const line=(v,color,w=2)=>`<path d="${v.slice(0,n+1).map((r,t)=>r===-9999?'':(t&&v[t-1]!==-9999?'L':'M')+X(t)+' '+Y(r)).join(' ')}" stroke="${color}" fill="none" stroke-width="${w}"/>`;
  const marks=[0,Math.floor(n/2),n].filter((t,j)=>j!==1||n>2).map(t=>`<text x="${X(t)}" y="${H-4}" text-anchor="${t===0?'start':t===n?'end':'middle'}">${slot(t)}</text>`).join('');
  const dot=(r,ink)=>r===-9999?'':`<circle cx="${X(i)}" cy="${Y(r)}" r="3.8" fill="${ink}" stroke="var(--surface)"/>`;
  figure.innerHTML=`<svg role="img" aria-label="分时收盘价及均价相对昨收的百分比" viewBox="0 0 ${W} ${H}">${grid}<path d="M${L} ${Y(o)}H${R}" stroke="var(--minor)" stroke-dasharray="4 5"/><path d="M${L} ${Y(0)}H${R}" stroke="var(--line)"/>${line(a,'#b57e22',1.8)}${line(c,'var(--price)')}<path d="M${X(k)} ${T}V${B}" stroke="var(--accent)" stroke-dasharray="2 3"/><path d="M${X(i)} ${T}V${B}" stroke="var(--minor)" opacity=".6"/>${dot(c[i],'var(--price)')}${dot(a[i],'#b57e22')}${marks}</svg>`;
  const val=r=>r===-9999?'缺报价':money(ref*(1+r/10000));
  $('output').textContent=`${slot(i)}　收盘 ${facts&&i===k?money(facts[0]):val(c[i])}　均价 ${facts&&i===k?money(facts[2],3):val(a[i])}　开盘 ${val(o)}　昨收 ${money(ref)}${i>k?'　观察时点之后':''}`;
  figure.onpointerdown=e=>{const b=figure.getBoundingClientRect();slider.value=Math.round(((e.clientX-b.left)/b.width*W-L)*n/(R-L));graph()}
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
  spark('currentChart',sym(j)+'　'+book.days[t]+' · '+slot(k)+' 信号',ref,k,rec[t+'-'+j],false,current().facts[t][0])
 }catch(err){tapeCache.delete(key);if(request===chartEpoch)html('currentChart','曲线加载失败。<button id="replot" class="linkish">重试</button>')}
}
function example(){
 const i=+el('case').value,r=db.case[i];
 spark('caseChart',r.date+'　'+r.code+' · '+slot(r.k)+' 观察',r.ref,r.k,r.chart,true);
 text('caseNote',[
  '中船特气在 09:40 收复均价，09:45 再次跌破。已存视频摘录的第一行买入时标是 09:50:53。图中的 09:50 为当时能看到的最后一根收线，个股当天没有进入本轮候选。',
  '长虹美菱在 10:10 同时收复均价和开盘价，10:15 再跌破开盘价，10:30 再跌破均价。这是三套股票池共有的行情案例，不能据此推断本人交易。',
  '特发信息在 10:00 收复均价，前六根收线始终高于开盘价，未出现从下向上收复开盘价的过程。当日未进入本轮候选。'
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

const settingsTexts=[
 '09:40 起检查，按两个次日卖点的预估均值排序，不设预估门槛。',
 '09:40 起检查，两个次日卖点的预估净收益均值须为正。',
 '09:40 起检查，预估净收益均值须为正，并检查专属环境。',
 '09:40 起检查，专属环境通过，当前涨幅低于 3%，预估均值高于下行概率乘 2%。盈利且回吐有限时可续持。',
 '14:15 起检查新入场信号，预估净收益均值须为正。',
 '09:40 起检查，只按昨日成交额排序，不使用预估值。'
];
function fixed(){
 const i=Number(el('fixed').value),keys=db.entries.map((_,j)=>'g'+i+'m'+j),base=model()[keys[5]].stats;
 text('fixedText',settingsTexts[i]+' 单笔上限 45%，原定次日 10:00 开始卖出。');
 html('seven',tbl(['点选入场方式','信号','开仓','周均净收益','比阳线对照','周均回撤','最大回撤','末 52 周周均'],keys.map((k,j)=>{
  const a=model()[k],s=a.stats;
  return [`<button class="linkish" data-mode="${k}">${db.entries[j]} ↗</button>`,a.flags.signals,a.flags.entries,ret(s.ret),j===5?'—':bp(s.ret-base.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet)]
 }),keys.indexOf(mode)));
 const improve=keys.filter(k=>model()[k].stats.ret>base.ret&&model()[k].stats.dd>=base.dd).length;
 text('fixedRead',name()+'在这组设定中，有 '+improve+' 种入场方式比首根合格阳线的收益更高，且周均回撤未加深。各组的买入日期、股票和资金占用也随之改变。')
}
function study(){
 const table=book.static,front=table.front[0],full=table.full[0];
 const title=r=>r.mode<0?'全部模式':db.entries[r.mode];
 html('paths',tbl(['前段选出各组最高','前段周均','前段周均回撤','后段周均','后段周均回撤','后段最大回撤','后段平仓'],table.front.map(r=>{
  const a=r.train.base,b=r.hold.base;
  return [title(r),ret(a[0]),pct(a[1]),ret(b[0]),pct(b[1]),pct(b[2],2),b[3]]
 }),0));
 html('holdNote',`<b>${name()} · </b>前 104 周有 ${ints(front.hits)} 组达到两项目标。前段最高组的入场条件为「${db.entries[front.train.plan[0]]}」，后段周均 ${ret(front.hold.base[0])}。全期事后最高 ${ret(full.train.base[0])}，全程最大回撤 ${pct(full.train.base[2],2)}。研究反复使用同一段历史，尚需未来验证。`);
 html('full',tbl(['事后最高组','合格配置','周均净收益','周均回撤','最大回撤','去前三股周均','15 情境最低周均'],table.full.map(r=>{
  const t=r.train,b=t.base,k=r.mode<0?'highest':'top'+r.mode;
  return [`<button class="linkish" data-mode="${k}">${title(r)} ↗</button>`,ints(r.eligible),ret(b[0]),pct(b[1]),pct(b[2],2),ret(t.omit[2]),ret(t.floor)]
 }),0))
}
let extraData;
async function extra(){
 const which=id;
 if(!extraData)extraData=Promise.all(['pair','pivot'].map(s=>read(s)));
 try{
  const [pair,pivot]=await extraData;
  if(which!==id)return;
  const study=pair.models[id],wait=study.wait,v=pivot.models[id];
  html('pair',tbl(['B 的条件','配对数','双方成交','A 平均净收益','B 平均净收益','B 减 A','双方成交价差'],study.rows.map(p=>[p.label,ints(p.n),ints(p.both),ret(p.allA),ret(p.allB),bp(p.allDelta),pct(p.fillGap)])));
  html('pairNote',`<b>已使用事后信息。</b>以全部 ${ints(wait.count)} 次收复均价为分母，其中 ${ints(wait.matched)} 次后来又出现合格失守。立即尝试买入的单笔平均为 ${ret(wait.immediate)}，等失守再买、没等到记零为 ${ret(wait.delayed)}。没有等到失守的样本若当初买入，平均为 ${ret(wait.unmatchedA)}。`);
  html('pivot',tbl(['原策略变化','受影响信号','开仓','周均净收益','周均回撤','最大回撤','周均差区间（基点）'],v.rows.map((q,i)=>[q.label,q.changed,q.entries,ret(q.ret),pct(q.dd),pct(q.mdd),i?q.ci.map(x=>money(x*10000,1)).join(' 至 '):'—']),1));
  text('pivotNote',`以第 31 轮原账户为基准，共 ${v.signals} 个信号，首根的 ${v.early} 个保持原计划。这里的失守指此前由不高于均价转为高于、再跌回下方，未要求跌幅和阴线。区间为四周分块重抽的 95% 区间。`)
 }catch(e){extraData=null;html('pairNote','读取未完成。<button id="retryExtra" class="linkish">重试</button>');console.error(e)}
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
 html('plan',tbl(['季度首日','入场','起始','环境','排序','卖出','续持','单笔上限','训练周均','训练周均回撤'],current().settings.map((s,i)=>{
  const [m,t,g,b,u,,sz,,,r]=s.plan,train=book.walk[i].results[mode]?.base;
  return [`<button class="linkish" data-jump="${s.begin}">${book.days[s.begin]} ↗</button>`,...(sz?[db.entries[m],db.timing[t],db.gates[g],db.ranks[r],db.sales[b],db.styles[u],sz+'%',train?ret(train[0]):'—',train?pct(train[1]):'—']:['暂停','—','—','—','—','—','—','—','—'])]
 })))
}

async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第32轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

const files={models:'全部账户',parameters:'各期参数',signals:'入场指标明细',daily:'逐日决策',fills:'模拟交割',reviews:'卖点复核',weekly:'每周表现',segments:'分段贡献',stress:'移除重算',scenarios:'成交假设',frontier:'冻结检验',walk:'季度训练',pair:'同股配对',pivot:'原策略对照'};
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
 if(+section(mode)<6)el('fixed').value=section(mode);people();overview();accounts();settings();risk();study();fixed();drawDetails();sync()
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
  el('book').removeAttribute('aria-busy');show(mode);el('case').value=person();example();extra();
  if(init&&location.hash)el(location.hash.slice(1))?.scrollIntoView()
 }catch(e){failed(e)}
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
 document.addEventListener('click',e=>{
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
