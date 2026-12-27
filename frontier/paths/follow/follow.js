'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.follow29;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.follow29[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['寻找前期强势股休整后的再突破，观察昨日封板股的反馈和当日成交承接。','从分歧后的修复中寻找机会，控制近期累计涨幅和当日追高幅度。','先看同行能否一起走强，再确认个股突破，过滤缺少板块支持的信号。'];
const groups=['昨日成交至少 2 亿元，前板日五日涨幅超过 8%，现涨跌幅介于 −6% 与 +8.8%，累计量至少为昨日的 4%。','主板，昨收较前板收盘的涨幅低于 6%，近十日涨幅低于 60%，现涨跌幅在 −5.5% 至 +9.6% 之间。','主板，同业至少还有一只通过盘前初筛。其他同行平均涨幅超过市场，且至少一只涨幅达到 2%，本股涨跌幅介于 −5% 与 +4.5%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='reference',day=0,week=155,scene=0,token=0;
const cache={},model=()=>db.models[id],current=()=>book.accounts[mode],info=()=>model()[mode],person=()=>db.names.indexOf(id),name=()=>db.people[person()];
const sym=j=>j<0?'—':esc((book.symbols[j]||events.symbols[j])[1])+' <small>'+esc((book.symbols[j]||events.symbols[j])[0])+'</small>';
function stamp(t,close=false){
 let k=t%48,d=Math.floor(t/48)-db.start;
 let minutes=570+5*k+(k>=24?90:0)+(close?5:0);
 return (book.days[d]??'样本外')+' '+String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0')
}
function sync(){
 if(embed)return;
 const q=new URLSearchParams({id,mode,date:book.days[day],scene:String(scene),stock:selectedKey||""});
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
 const alt=mode==='reference'?'cut04':'reference',a=equity(info()),b=equity(model()[alt]),n=week+1;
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

let events=null,selectedKey='',task=2,page=0,keysByDay,lookup,sourceList=[],pending=false;
const activeFilter=()=>db.reference[mode]!==undefined;
const pc=(n,d=1)=>n==null||n<0?'—':money(n*100,d)+'%';
const metricNames=['站稳','再涨','转弱','多次入池'];
const definitions=[
 '站稳要求信号后至收盘至少三分之二的五分钟收线高于昨高，且最后一根仍高于昨高。',
 '再涨要求收盘价比首次入池价高至少 1.5%，或以更高价封住涨停。',
 '转弱指收盘价比首次入池价低至少 1.5%，或收盘已不高于昨高。股价站稳昨高，也可能从高位转弱。',
 '多次入池指同一股票当天至少九次通过公共筛选。时间不足再出现八次时不评分。'
];
function section(tag){
 return tag==='reference'||db.reference[tag]?'reference':db.walk[tag]?'walk':db.alloc[tag]?'alloc':db.post[tag]?'post':'change'
}
function baseLabel(tag=mode){
 if(db.reference[tag])return tag.at(-2)==='0'?'reference':'r4';
 return 'reference'
}
function headline(){
 people();
 const {stats:s,flags:f}=info(),a=model().reference.stats,c=model().cut04.stats;
 text('title',name()+' · '+db.modes[mode]);
 const cap=({reference:mode==='reference'?'沿用上轮每季选定的信号，作为本轮比较基准。':'只处理既有信号，当日不再寻找其他股票。',walk:'每季开始前，在此前最多 360 个交易日中选择参数。',change:'保留原方案的时段、环境和仓位，用新的条件重新扫描当日买点。',alloc:'2024 年保留原方案，次年起在每季开始前重新选择过滤、卖点和仓位。',post:'这里展示事后筛选结果，选择参数时已看过完整历史。'})[section(mode)];
 text('caption',cap);
 html('quick',Object.entries({reference:'原首选',cut04:'只过滤转弱',r37:'过滤后重选',both:'逐季联合选参',cautious:'限仓对照'}).map(([k,t])=>`<button data-mode="${k}" aria-pressed="${mode===k}">${t}</button>`).join(''));
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['末 52 周周均净收益',ret(s.lastRet)]]));
 html('contrast',`<b>只过滤转弱</b>　取消首次转弱分高于同时间段历史频率的信号，周均净收益从 ${ret(a.ret)} 变为 ${ret(c.ret)}，周均回撤从 ${pct(a.dd)} 变为 ${pct(c.dd)}。<br><b>当前方案</b>　${f.signals} 次信号，开仓 ${f.entries} 次，清仓 ${s.count} 笔，最差单周回撤 ${pct(s.worst,2)}。${s.ret>=.018&&s.dd>=-.03?'基准成交同时满足两项目标，还需分段复核。':'没有同时达到周均净收益 1.8% 和周均回撤不低于 −3% 的目标。'}`);
 chart()
}
function bar(x,type='achieved'){
 return `<svg aria-hidden="true" viewBox="0 0 100 10" preserveAspectRatio="none"><rect width="100" height="10"/><rect width="${Math.min(100,Math.max(0,100*x))}" height="10" class="${type}"/></svg>`
}
function lens(){
 const data=db.diagnostics,area=el('population').value==='all'?'all':id,period=+el('period').value,q=data.models[area][period][task],items=q.bins;
 html('tasks',metricNames.map((t,i)=>`<button aria-pressed="${i===task}" data-task="${i}">${t}</button>`).join(''));
 text('definition',definitions[task]+' 按预判分数从低到高分成五组。右侧为统一按 45% 仓位上限、次日 10 点开始卖出的单笔账户平均净收益。');
 const scale=Math.max(.0001,...items.map(v=>Math.abs(v.rates[0])));
 html('forecastPlot','<div class="plotRow"><span>分数组</span><span>实际占比</span><span></span><span>单笔均值</span><span></span></div>'+items.map((r,i)=>`<div class="plotRow"><b>${['最低','较低','中间','较高','最高'][i]}</b>${bar(r.actual)}<span>${pc(r.actual)}</span>${bar(Math.abs(r.rates[0])/scale,r.rates[0]>=0?'positive':'negative')}<span>${ret(r.rates[0],2)}</span></div>`).join(''));
 const lo=items[0],hi=items[4];
 html('finding',`共 <b>${money(q.n,0)}</b> 条可比较的股票日。最低分组实际${metricNames[task]}占 ${pc(lo.actual)}，最高分组占 ${pc(hi.actual)}。两组平均净收益相差 ${bp(hi.rates[0]-lo.rates[0])}。分组使用整段历史，只用于事后检验。`);
 html('attribution',tbl(['分数','样本','预测','实际','成交','买入至收盘','隔夜','次日至卖出','费用','单笔均值'],items.map((r,i)=>[i+1,r.n,pc(r.estimate),pc(r.actual),r.filled,...r.split.map(v=>ret(v))]))+`<p>区分能力 AUC 为 ${money(q.auc,3)}，随机排序基准为 0.5。相比训练期同一时段的发生率，预测均方误差${q.skill>0?'降低':'增加'}了 ${pc(Math.abs(q.skill))}。</p>`)
}
function extra(tag,i){
 if(db.reference[tag])return db.comparison.tests[Number(tag.at(-1))];
 if(db.alloc[tag]){const a=book.risk.periods.find(q=>q.start<=book.days[i]&&book.days[i]<=q.end)?.methods[tag]?.plan;return a?db.extra[a[0]]:'保留原方案'}
 if(tag.startsWith('post'))return db.extra[book.risk.post[tag.slice(4)].plan[0]];
 return ''
}
function gate(c){return (c>=3&&c!==27?'上涨占比至少 45%。':'')+db.explain[c]+([3,4,5,32].includes(c)?db.special[person()]:'')}
function dayView(){
 const a=current(),v=a.daily[day],p=a.plan[day],f=a.facts[day],[k,j,sale]=a.selected[day],[t,r,c,b,u,h,sz,limit,pause]=p;
 const d=day+db.start,origin=book.accounts[baseLabel()],orig=origin.selected[day],opt=extra(mode,day);
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 const dropped=(activeFilter()||db.alloc[mode]||mode.startsWith('post'))&&orig[1]>=0&&j<0;
 const reason=j>=0?db.times[k]+'　'+sym(j)+'　·　'+db.states[v[5]]:dropped?'过滤当日原信号，未再选股':db.states[v[5]];
 const saleRule=u?'续持条件为'+db.conditions[u].replace('。','')+'，未达到则卖出。最迟第 '+h+' 个交易日 14:30 提交卖单。':'到原卖点按计划卖出。';
 let line=`<p><strong>${reason}</strong>　${book.days[day]}</p><ol><li>${db.timing[t]}。${gate(c)}</li><li>${db.notes[r]}${opt?' 额外检查为“'+opt+'”。':''}${activeFilter()&&mode.startsWith('trim')?' 未通过时单笔配置减半并向下取整至整数百分比。':''}</li>`;
 if(j>=0){
  line+=`<li>市场上涨占比 ${pc(f[14])}。当刻 ${f[2]} 只通过个股条件，其中 ${f[5]} 只符合本次基础排序和正分要求。${sym(j)} 距前板 ${f[1]} 日，五分钟收盘 ${money(f[7])} 元，昨高 ${money(f[6])} 元，同行均涨跌幅 ${ret(f[10],2)}。基础净分 ${ret(f[3])}。</li><li>单笔上限 ${sz}%，最多持有 ${limit} 只，周内回撤达到 ${money(pause/100,1)}% 停买。原定${db.sales[sale]}卖出。${saleRule}</li>`
 }else line+=`<li>${dropped?'原信号为 '+db.times[orig[0]]+' 的 '+sym(orig[1])+'。未通过额外条件，取消买入。':sz===0?'本季没有通过训练门槛的参数，暂停开仓。':'没有同时满足时段、环境、个股条件和正分要求的信号。'} 既有持仓仍按计划管理。</li>`;
 html('fact',line+'</ol>');
 html('guide',`<p><b>理念与模式</b>　${ideas[person()]}${groups[person()]}</p><p><b>择时与环境</b>　${db.timing[t]}，${gate(c)}</p><p><b>择股与入场</b>　最近 2 至 10 个交易日曾封板，昨日未触板，五分钟阳线收过昨高且不低于均价，下一根才尝试成交。${db.notes[r]} 初筛估计在首次入池后保持不变。开价偏离信号超过 1% 或在涨跌停价时不买。</p><p><b>卖出</b>　${db.sales[b]}。${saleRule} 受 T+1 和成交量限制，未售部分顺延。</p>`);
 eventView()

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}



function preferred(){
 const here=current().facts[day],base=book.accounts[baseLabel()].facts[day];
 return String(here[0]??base[0]??'')
}
function eventView(){
 if(!events){text('event','正在载入首次入池记录…');return}
 const key=selectedKey||preferred(),r=events.rows[key];
 if(!r||r[0]!==day){html('event','<p>本方案当天没有对应信号。展开下方查询，仍可查看当天的公共池记录。</p>');return}
 const [di,j,k,t,bits,price,hi,last,count,num]=r,show=el('reveal').checked;
 const notes=['实际未站稳','收盘未再涨','收盘未转弱','未满九次'];
 const cards=metricNames.map((z,i)=>{
  const p=r[10+i],q=r[18+i],res=r[14+i];
  return `<div class="meter"><b>${z}</b><strong>${pc(p)}</strong>${bar(p||0,'estimated')}<small>同段历史 ${pc(q)}</small>${show?`<div class="${res===1?'yes':''}">${res<0?'未知':res?'实际'+(i===3?'满九次':z):notes[i]}</div>`:''}</div>`
 }).join('');
 const names=db.people.filter((_,i)=>bits&(1<<i)).join('、');
 const selected=key===String(current().facts[day][0]);
 let title=selected?'当前方案信号':key===preferred()?'原方案信号':'查询记录';
 html('event',`<p><span class="tag">${title}</span><b>${sym(j)}</b>　${db.times[t]} 首次收过昨高 ${money(hi/100)} 元　·　${db.times[k]} 首次入池 ${money(price/100)} 元。</p><small>首次入池时符合个股条件的系统　${names||'无'}。后续可再次满足个股条件，预判分数只计算一次。</small><div class="meters">${cards}</div>${show?`<div class="note">${last===null?'后续价格记录有缺口，实际标签留空。':'后续 '+num+' 根中有 '+count+' 根收在昨高上方。收盘价 '+money(last/100)+' 元，较首次入池 '+ret(last/price-1,2)+'。'} 统一 45% 上限测试${r[27]?'的单笔净收益为 '+ret(r[26])+(r[28]?'（按期末估值）':''):'未成交'}。该测试固定在次日 10:00 开始卖出，独立于下方连续账户。${r[27]?"买入至收盘、隔夜、次日至卖出、费用贡献依次为 "+r.slice(22,26).map(v=>bp(v)).join("、")+"。":""}</div>`:'<p>上方是首次入池当时可得的估计。勾选“显示收盘结果”可核对事后标签与统一卖点的单笔表现。</p>'}${selectedKey!==''&&key!==preferred()?'<button class="linkish" id="resetEvent">返回当前方案</button>':''}`);
}
function roster(){
 if(!events||!el('source').open)return;
 const query=el('find').value.trim().toLowerCase(),by=el('anyday').checked;
 const all=by?sourceList:keysByDay[day];
 const list=query?all.filter(i=>lookup[events.rows[i][1]].includes(query)):all;
 const pages=Math.max(1,Math.ceil(list.length/20));page=Math.min(pages-1,page);
 el('before').disabled=page===0;el('after').disabled=page>=pages-1;
 text('matches',`${by?'全部交易日':book.days[day]}　${money(list.length,0)} 条。点击股票查看首次入池预判。池内记录不等于实际买入。`);
 text('page',`${page+1} / ${pages}`);
 const shown=list.slice(page*20,page*20+20);
 html('list',tbl(['股票','日期','首次突破','首次入池','转弱分','站稳分','再涨分','复现分'],shown.map(i=>{
  const r=events.rows[i];return [`<button class="linkish" data-event="${i}">${sym(r[1])}</button>`,book.days[r[0]],db.times[r[3]],db.times[r[2]],pc(r[12]),pc(r[10]),pc(r[11]),pc(r[13])]
 }),shown.indexOf(selectedKey||preferred())))
}
function controls(){
 const h=+el('compare').value,v=db.comparison.models[id][h],focus=activeFilter()&&+mode.at(-2)===h?+mode.at(-1):4;
 html('filterList',tbl(['条件','取消数','保留数','周均净收益','周均回撤','随机取消中位数','随机结果不高于该组','减量后周均'],v.map((r,i)=>[`<button class="linkish" data-mode="cut${h}${i}">${db.comparison.tests[i]}</button>`,r.denied.length,r.kept,ret(r.ret),pct(r.dd),ret(r.random[1]),pc(r.percentile),`<button class="linkish" data-mode="trim${h}${i}">${ret(model()['trim'+h+i].stats.ret)}</button>`]),focus));
 const o=v[focus];
 html('filterNote',`<b>${db.comparison.tests[focus]}</b>　相对不取消的基准，周均净收益变化 ${bp(o.delta)}。将周度差值按四周一段重抽 5,000 次，中间 95% 为 ${bp(o.interval[0])} 至 ${bp(o.interval[1])}。${o.interval[0]<=0&&o.interval[1]>=0?'区间跨过零，证据仍不足。':'区间未跨零，仍需独立时期检验。'} 随机取消只作事后对照。`)
}
function risk(){
 const a=info().scenario,v=a[scene];
 text('stressNote',db.modes[mode]+' · '+db.scenes[scene]+'。最弱情境的周均净收益为 '+pct(Math.min(...a.map(q=>q[0])))+'。');
 html('delta',tiles([['周均净收益',ret(v[0])],['周均回撤',pct(v[1])],['最大回撤',pct(v[2],2)],['末 52 周周均净收益',ret(v[6])]]))
 html('stress',tbl(['成交情境','周均净收益','周均回撤','全程最大回撤','清仓数','最差周回撤','末 52 周周均','末 52 周回撤'],a.map((q,i)=>[db.scenes[i],ret(q[0]),pct(q[1]),pct(q[2],2),q[4],pct(q[5],2),ret(q[6]),pct(q[7])]),scene))
}
function accounts(){
 const area=el('scope').value;
 const tags=Object.keys(db.modes).filter(k=>section(k)===area);
 text('bounds',({reference:'过滤时不换股。减少买入时预算减半，向下取整为整数百分比。',walk:'每季开始前最多回看 360 个交易日，基准和四种延迟成交都要过回撤与笔数门槛。',change:'固定原方案其他参数，替换排序后重新扫描首个合格买点。',alloc:'2024 年沿用原方案，2025 年起按季度使用此前已结束交易日调整过滤、仓位上限、停买阈值和续持。',post:'研究人员已看到全期结果。历史最高值只作事后诊断。'})[area]);
 html('accounts',tbl(['点方案切换','周均净收益','周均回撤','最大回撤','末 52 周周均','15 情境最低周均','开仓数','取消数','新增数'],tags.map(tag=>{
  const a=model()[tag],s=a.stats,f=a.flags;
  return [`<button class="linkish" data-mode="${tag}">${db.modes[tag]} ↗</button>`,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet),ret(Math.min(...a.scenario.map(x=>x[0]))),f.entries,f.skipped,f.added]
 }),tags.indexOf(mode)))
}
function study(){
 el('scope').value=section(mode);accounts();
 const dates=book.days.map((d,i)=>i).filter(i=>i===0||book.days[i].slice(0,4)!==book.days[i-1].slice(0,4)||Math.floor((+book.days[i].slice(5,7)-1)/3)!==Math.floor((+book.days[i-1].slice(5,7)-1)/3));
 html('plan',tbl(['生效日','择时','基础排序','市场','计划卖点','续持','单笔上限','额外检查'],dates.map(i=>{
  const p=current().plan[i];
  return [book.days[i],db.timing[p[0]],db.ranks[p[1]],db.climates[p[2]],db.sales[p[3]],db.styles[p[4]],mode.startsWith('trim')?'按日调整':p[6]+'%',extra(mode,i)||'—']
 })))
 const h=book.early,p=book.post;
 html('holdout',`<p>对${name()}的前段数据检验 ${money(h.base+h.refine,0)} 组参数。至少清仓 48 次且两项目标同时达标的有 <b>${h.hits}</b> 组，按成交记录去重为 ${h.paths} 条路径。${h.hits?'固定参数并在后段从 10 万元重新开始，'+h.next[0]+' 组盈利，'+h.next[1]+' 组回撤合格，'+h.next[2]+' 组同时达标。':'没有前段达标的参数可供复验。'}</p><p>下面是前段按三种标准选出的代表。选股模型按季用此前数据更新。另在全期事后检验 ${money(p.base+p.refine,0)} 组，至少清仓 72 次且同时达标 ${p.hits} 组。</p>`+tbl(['前段筛选','前段周均','前段回撤','后段周均','后段回撤','后段最大回撤'],['highest','floor','robust'].map(k=>{
  const a=h[k].train.scenario[0],b=h[k].hold.scenario[0];
  return [db.post[k].replace('事后 · ','').replace('全期最高','基准最高'),ret(a[0]),pct(a[1]),ret(b[0]),pct(b[1]),pct(b[2],2)]
 })))
}
function change(i,s=''){
 day=i;selectedKey=s;page=0;dayView();roster();sync()
}
function next(test){
 for(let i=1;i<=book.days.length;i++){
  const t=(day+i)%book.days.length;
  if(test(t)){change(t);return}
 }
}
function show(tag){
 mode=tag;el('mode').value=tag;
 text('entry',info().flags.entries?'下一笔开仓':'本方案未开仓');el('entry').disabled=!info().flags.entries;
 if(activeFilter())el('compare').value=mode.at(-2);
 headline();dayView();roster();lens();controls();risk();study();sync()
}
function failed(e){
 el('wait').hidden=false;html('wait','读取失败，请使用新版浏览器重试。<button id="retry">重新加载</button>');el('retry').onclick=()=>location.reload();el('book').hidden=true;console.error(e)
}
async function who(target,init=false){
 const count=++token;
 try{
  el('book').setAttribute('aria-busy','true');
  if(!cache[target])cache[target]=await read(target);
  if(token!==count)return;
  book=cache[target];id=target;document.documentElement.dataset.who=id;
  document.title=name()+' · 首次突破与持续性';
  html('date',book.days.map((d,i)=>option(i,d)).join(''));
  const d=init?book.days.indexOf(params.get('date')):-1;
  const flagged=db.comparison.models[id][0][4].denied;
  day=d>=0?d:(flagged.at(-1)??book.days.length-1);
  selectedKey=init&&/^\d+$/.test(params.get('stock'))?params.get('stock'):'';
  el('find').value='';el('anyday').checked=false;page=0;
  el('wait').hidden=true;el('book').hidden=false;el('book').setAttribute('aria-busy','false');
  show(mode);
  if(init&&location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView()
 }catch(e){if(token===count)failed(e)}
}
const files={scenarios:'成交情境',weekly:'每周损益',daily:'逐日计划',fills:'模拟交割单',reviews:'续持检查',candidates:'首次入池明细',calibration:'预判分组',segments:'损益拆解',random:'随机对照',quarters:'季度参数',frozen:'前段达标复查'};

async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第29轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

async function more(){
 if(pending)return;
 pending=true;
 try{
  const all=await read('events');
  lookup=Object.fromEntries(Object.entries(all.symbols).map(([j,r])=>[j,r.join(' ').toLowerCase()]));
  keysByDay=Array.from({length:723},()=>[]);sourceList=Object.keys(all.rows);
  for(const key of sourceList)keysByDay[all.rows[key][0]].push(key);
  sourceList.reverse();events=all;
  if(book){eventView();roster()}
 }catch(e){html('event','预判记录暂时不可用。<button class="linkish" id="again">重新载入</button>');console.error(e)}
 finally{pending=false}
}
async function start(){
 if(embed){
  document.querySelectorAll('a').forEach(a=>a.href=new URL(a.getAttribute('href'),'https://travelstocks.github.io/A-Share-Hub/frontier/paths/follow/').href);
  document.querySelectorAll('.heading nav a').forEach(a=>a.setAttribute('href',a.hash));
 }
 db=await read('summary');
 const tag=params.get('mode');if(Object.hasOwn(db.modes,tag))mode=tag;
 const x=Number(params.get('scene'));if(Number.isInteger(x)&&x>=0&&x<15)scene=x;
 html('mode',['reference','walk','change','alloc','post'].map((k,i)=>`<optgroup label="${['原时刻过滤与减量','逐季选择','更换评分','逐季再分配','事后筛选'][i]}">${Object.keys(db.modes).filter(a=>section(a)===k).map(a=>option(a,db.modes[a])).join('')}</optgroup>`).join(''));
 html('scene',db.scenes.map((v,i)=>option(i,v)).join(''));el('scene').value=scene;
 html('period',db.diagnostics.periods.map((v,i)=>option(i,v)).join(''));
 html('population',options({system:'当前系统首次符合个股条件',all:'全部公共池记录'}));
 html('downloads',Object.keys(files).map(k=>`<button data-file="${k}">↓ ${files[k]}</button>`).join(''));
 el('mode').onchange=e=>{selectedKey='';show(e.target.value)};
 el('week').oninput=e=>{week=Number(e.target.value);chart()};
 el('scope').onchange=accounts;el('period').onchange=el('population').onchange=lens;el('compare').onchange=controls;
 el('date').onchange=e=>change(Number(e.target.value));
 el('scene').onchange=e=>{scene=Number(e.target.value);risk();sync()};
 el('source').ontoggle=roster;
 el('reveal').onchange=eventView;
 el('find').oninput=el('anyday').onchange=()=>{page=0;roster()};
 el('before').onclick=()=>{page--;roster()};el('after').onclick=()=>{page++;roster()};
 el('prev').onclick=()=>change(day-1);el('next').onclick=()=>change(day+1);
 el('both').onclick=()=>{selectedKey='';show('cut04');next(t=>db.comparison.models[id][0][4].denied.includes(t))};
 el('entry').onclick=()=>next(t=>current().daily[t][5]===1);
 document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const data=b.dataset;
  if(data.id)who(data.id);
  if(data.mode){selectedKey='';show(data.mode);if(!b.closest('#quick')){location.hash='overview';el('overview').scrollIntoView()}}
  if(data.task!==undefined){task=+data.task;lens()}
  if(data.event!==undefined){change(events.rows[data.event][0],data.event);el('day').scrollIntoView()}
  if(b.id==='resetEvent')change(day);
  if(b.id==='again')more();
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book)chart()});
 const go=who(db.names.includes(params.get('id'))?params.get('id'):db.names[0],true);
 more();await go
}
start().catch(failed)
})();
