'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.gap30;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.gap30[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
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
 const alt=mode==='reference'?'trim0':'reference',a=equity(info()),b=equity(model()[alt]),n=week+1;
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

let events=null,selectedKey='',task=1,page=0,keysByDay,lookup,sourceList=[],pending=false;
const activeFilter=()=>Object.hasOwn(db.reference,mode);
const pc=(n,d=1)=>n==null?'—':money(n*100,d)+'%';
const names30=['隔夜收益','低开 ≥ 2%','高开 ≥ 2%','信号至收盘','开盘至 10 点','相对大盘'];
const showV=(t,z)=>z==null?'—':t===1||t===2?pc(z):ret(z,2);
const pick=(tag,label)=>`<button class="linkish" data-mode="${tag}">${label} ↗</button>`;
const section=tag=>tag==='reference'||db.reference[tag]?'reference':db.walk[tag]?'walk':db.alloc[tag]?'alloc':db.post[tag]?'post':'change';
const baseLabel=()=>'reference';
function ruleOf(tag,i){
 if(db.reference[tag])return [Number(tag.replace(/^\D+/,'')),tag.startsWith('trim')?-1:0,0,0,0];
 if(db.alloc[tag])return book.risk.periods.find(v=>v.start<=book.days[i]&&v.end>=book.days[i])?.methods[tag]?.plan;
 if(tag.startsWith('post'))return book.risk.post[tag.slice(4)].plan;
 return null
}
function extra(tag,i){const p=ruleOf(tag,i);return p?db.extra[p[0]]:''}
function headline(){
 people();const {stats:s,ledger:g,flags:f}=info(),t=model().reference.stats;
 text('title',name()+' · '+db.modes[mode]);
 const note=({reference:mode==='reference'?'沿用原方案，所有额外检查关闭。':'只处理原方案选中的股票，当日不补选。',walk:'每季用此前最多 360 个交易日选择排序和执行规则。',change:'原择时和仓位不变，重新寻找首个通过新条件的股票。',alloc:'2024 年沿用原方案，之后每季重选仓位、持仓上限和停买条件。',post:'该方案使用全期数据筛选，结果包含事后选择偏差。'})[section(mode)];
 text('caption',note+'  模拟开仓 '+f.entries+' 次，平仓 '+s.count+' 次。');
 el('overview').classList.toggle('retrospective',!!db.post[mode]);
 const special=['trim2','cut6','cut16'][person()];
 const quick=[['reference','原方案'],['trim0','低开风险高则减半'],['cut0','低开风险高则跳过'],[special,['相对大盘减半','转弱过滤','转弱与隔夜双过滤'][person()]],['context','逐季调仓'],['highest','全期事后最高']];
 html('quick',quick.map(([k,label])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${label}</button>`).join(''));
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['近 52 周周均',ret(s.lastRet)]]));
 html('ledger',[['日内',g.session],['隔夜',g.overnight],['费用',g.cost]].map(([label,n])=>`<span>${label}周均贡献<strong>${ret(n)}</strong></span>`).join('')+`<span>持仓 ${g.nights} 个股票夜</span>`);
 const test=db.stress.models[id].tests[mode].stats;
 const ex=mode==='reference'?`低开风险高于同段历史时，减半后的周均净收益为 ${ret(model().trim0.stats.ret)}，直接跳过为 ${ret(model().cut0.stats.ret)}。`:`与原方案比，周均净收益变化 ${bp(s.ret-t.ret)}，周均回撤变化 ${bp(s.dd-t.dd)}。`;
 html('contrast',`<b>${db.post[mode]?'事后筛选 · ':''}${s.ret>=.018&&s.dd>=-.03?'全期数值达到目标':'未同时达到两个周目标'}</b>　${ex} 去掉贡献最大的一笔后，周均净收益为 ${ret(test[1][0])}。${s.ret>=.018&&s.dd>=-.03?'目标为周均盈利 1.8%、周均回撤不低于 −3%。请同时查看后 52 周和压力测试。':''}`);
 chart()
}
function controls(){
 const g=Number(el('compare').value),r=db.comparison[id],a=r['cut'+g],b=r['trim'+g],tags=['reference','trim'+g,'cut'+g];
 el('both').disabled=!a.affected.length;
 text('filterNote',db.riskNotes[g]+' 共 '+a.n+' 次原始信号，'+a.affected.length+' 次未通过。减半时按整数百分比向下取整，未通过后不换股。');
 html('filterList',tbl(['未通过时','开仓','周均净收益','周均回撤','全程最大回撤','隔夜周均贡献','末 52 周周均'],tags.map((k,n)=>{
  const {stats:s,ledger:v,flags:f}=model()[k];
  return [pick(k,['保持仓位','减半','跳过'][n]),f.entries,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(v.overnight),ret(s.lastRet)]
 }),tags.indexOf(mode)));
 const interval=r=>`${bp(r.interval[0])} 至 ${bp(r.interval[1])}`;
 html('interval',a.affected.length?`相比原方案，减半后周均净收益变化 ${bp(b.delta)}，跳过后变化 ${bp(a.delta)}。${[a,b].every(v=>v.interval[0]<=0&&v.interval[1]>=0)?'两组差值的 95% 重抽区间都含零，暂时不能确认存在稳定改善。':'重抽结果见下表。尝试过多组条件，区间未校正重复比较。'}`:'所有原始信号均通过，三组结果相同。');
 html('random',tbl(['动作','周均收益差','差值 95% 区间','随机组收益中位数','随机组不高于该组的比例'],[b,a].map((v,i)=>[i?'跳过':'减半',bp(v.delta),interval(v),ret(v.random[1]),pc(v.percentile)])))
}
function bar(x,type='achieved'){
 return `<svg aria-hidden="true" viewBox="0 0 100 10" preserveAspectRatio="none"><rect width="100" height="10"/><rect width="${Math.min(100,Math.max(0,100*x))}" height="10" class="${type}"/></svg>`
}
function lens(){
 const q=db.diagnostics.results[el('population').value==='system'?id:'all'][+el('period').value][task],items=q.bins;
 html('tasks',names30.map((z,i)=>`<button data-task="${i}" aria-pressed="${task===i}">${z}</button>`).join(''));
 const scale=Math.max(.0001,...items.map(v=>Math.abs(v.rates[7]))),left=Math.max(.0001,...items.map(v=>Math.abs(v.actual)));
 html('forecastPlot','<div class="plotRow"><span>预判</span><span>实际值</span><span></span><span>单笔净收益</span><span></span></div>'+items.map((r,i)=>`<div class="plotRow"><b>${['最低','较低','中间','较高','最高'][i]}</b>${bar(Math.abs(r.actual)/left,r.actual<0?'negative':'achieved')}<span>${showV(task,r.actual)}</span>${bar(Math.abs(r.rates[7])/scale,r.rates[7]>=0?'positive':'negative')}<span>${ret(r.rates[7],2)}</span></div>`).join(''));
 html('finding',`按“${names30[task]}”排列 ${money(q.n,0)} 条有次日首根开盘报价的股票日。最低与最高组实际值为 ${showV(task,items[0].actual)} 和 ${showV(task,items[4].actual)}。${q.auc?'区分能力 AUC 为 '+money(q.auc,3)+'。':''}相比同段训练均值，预测均方误差${q.skill>0?'减少':'增加'} ${pc(Math.abs(q.skill))}。条长表示绝对值，两栏独立缩放。`);
 html('attribution',tbl(['分组','样本','预判','同段历史','实际','隔夜收益','低开率','高开率','单笔净收益'],items.map((r,i)=>[i+1,r.n,showV(task,r.pred),showV(task,r.prior),showV(task,r.actual),ret(r.rates[0]),pc(r.rates[1]),pc(r.rates[2]),ret(r.rates[7])])))
}
function eventView(){
 if(!events){text('event','正在读取股票日记录…');return}
 const key=selectedKey&&events.rows[selectedKey]?.[0]===day?selectedKey:preferred();
 if(!key){text('event','当天没有对应的原信号或当前信号，可在下方按代码查询候选。');return}
 const r=events.rows[key],j=r[1],k=r[2],reveal=el('reveal').checked;
 const cards=names30.map((label,i)=>`<div class="meter"><b>${label}</b><strong>${showV(i,r[5+i])}</strong><small>同段历史 ${showV(i,r[11+i])}</small>${reveal?'<div>实际 '+(r[22+i]===null?'未知':i===1||i===2?r[22+i]?'是':'否':ret(r[22+i],2))+'</div>':''}</div>`).join('');
 const title=String(current().facts[day][0])===key?'当前信号':key===preferred()?'原方案信号':'查询记录';
 const outcome=r[22]===null?'次日首根缺少有效成交或到达样本末日，隔夜结果留空。':`当日收盘 ${money(r[19])} 元，次日首个五分钟区间开盘 ${money(r[20])} 元，复权比 ${money(r[21],6)}。隔夜收益 ${ret(r[22])}。改用日线开盘为 ${r[28]==null?'未知':ret(r[28])}，改用末根收盘为 ${r[29]==null?'未知':ret(r[29])}。`;
 html('event',`<p><span class="tag">${title}</span> ${sym(j)}　${db.times[k]} 首次入池，信号价 ${money(r[4])} 元。收盘转弱预判 ${pc(r[17])}，同段历史 ${pc(r[18])}。</p><div class="meters">${cards}</div>${reveal?'<div class="note">'+outcome+'</div>':'<small>只使用首次入池时可得的信息。之后再次入选时不重算。</small>'}${key!==preferred()?'<button class="linkish" id="resetEvent">返回当前方案</button>':''}`)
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
 if(opt&&orig[1]>=0){
  const q=ruleOf(mode,day);
  line+='<li>'+db.riskNotes[q[0]]+' 原方案上限 '+origin.plan[day][6]+'%，本次检查'+(book.passes[day][q[0]]?'通过':'未通过')+'，当次上限 '+sz+'%。</li>'
 }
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
 html('list',tbl(['股票','日期','首次入池','信号价','隔夜预判','低开概率','高开概率','转弱概率'],shown.map(i=>{
  const r=events.rows[i];return [`<button class="linkish" data-event="${i}">${sym(r[1])}</button>`,book.days[r[0]],db.times[r[2]],money(r[4]),ret(r[5]),pc(r[6]),pc(r[7]),pc(r[17])]
 }),shown.indexOf(selectedKey||preferred())))
}
function accounts(){
 const area=el('scope').value;
 const tags=Object.keys(db.modes).filter(k=>section(k)===area);
 text('bounds',({reference:'过滤时不换股。减少买入时预算减半，向下取整为整数百分比。',walk:'每季开始前最多回看 360 个交易日，基准和四种延迟成交都要过回撤与笔数门槛。',change:'固定原方案其他参数，替换排序后重新扫描首个合格买点。',alloc:'2024 年沿用原方案，2025 年起按季度使用此前已结束交易日调整过滤、仓位上限、停买阈值和持仓只数。',post:'研究人员已看到全期结果。历史最高值只作事后诊断。'})[area]);
 html('accounts',tbl(['点方案切换','周均净收益','周均回撤','最大回撤','末 52 周周均','15 情境最低周均','开仓数','取消数','新增数'],tags.map(tag=>{
  const a=model()[tag],s=a.stats,f=a.flags;
  return [`<button class="linkish" data-mode="${tag}">${db.modes[tag]} ↗</button>`,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet),ret(Math.min(...a.scenario.map(x=>x[0]))),f.entries,f.skipped,f.added]
 }),tags.indexOf(mode)))
}

function risk(){
 const {scenario}=info(),s=scenario[scene];
 html('scenario',tiles([['周均净收益',ret(s[0])],['周均回撤',pct(s[1])],['最大回撤',pct(s[2],2)],['同时达标情境',scenario.filter(q=>q[0]>=.018&&q[1]>=-.03).length+' / 15']]));
 html('allScenes',tbl(['成交情境','周均净收益','周均回撤','全程最大回撤','清仓','末 52 周周均','末 52 周回撤'],scenario.map((q,i)=>[db.scenes[i],ret(q[0]),pct(q[1]),pct(q[2],2),q[4],ret(q[6]),pct(q[7])]),scene));
 const o=db.stress.models[id].tests[mode],top=o.top[0];
 html('stress',tbl(['常规成交','周均净收益','周均回撤','全程最大回撤','平仓数','末 52 周周均'],o.stats.map((q,i)=>[db.stress.labels[i],ret(q[0]),pct(q[1]),pct(q[2],2),q[4],ret(q[6])])));
 html('extreme',top?`贡献最大的一笔是 <button class="linkish" data-jump="${top[0]}">${esc(top[2])} ${top[1]} ↗</button>，${book.days[top[0]]} 开仓，${book.days[top[5]]} 平仓。净损益占买入前权益 ${ret(top[4],2)}。${o.top.length<5?'可用平仓记录不足五笔。':''}`:'本账户没有平仓记录。')
}
function study(){
 accounts();
 const seq=Object.values(book.quarters)[0];
 html('plan',tbl(['执行季度','择时','择股','环境','初始卖点','续持','单笔上限或检查','持仓上限'],seq.map(q=>{
  const i=book.days.indexOf(q.start),a=current().plan[i],r=ruleOf(mode,i),check=r?db.extra[r[0]]+(r[2]>0?' '+r[1]+'% / '+r[2]+'%':''):a[6]+'%';
  return [q.start,db.timing[a[0]],db.ranks[a[1]],db.climates[a[2]],db.sales[a[3]],db.styles[a[4]],check,a[7]]
 }))+`<p>双档仓位按“未通过 / 通过”排列。逐季仓位自 2025 年开始调整。逐日实际预算、信号与成交可在上方查看。</p>`);
 const f=book.early,p=book.post;
 html('holdout',`<p>前段评估 ${money(f.base+f.refine,0)} 组，至少 48 次平仓且周均净收益 ≥ 1.8%、周均回撤 ≥ −3% 的有 ${f.hits} 组。${f.hits?'合并为 '+f.paths+' 条交易路径。后段新开 10 万元账户，'+f.next[0]+' 组盈利，'+f.next[2]+' 组同时达标。':'没有可供复验的达标组。'} 下列三组在前段选出，股票预测模型仍按季只用过去数据更新。</p><div class="scroll">`+tbl(['前段选参','前段周均净收益','前段周均回撤','后段周均净收益','后段周均回撤','后段最大回撤'],['highest','floor','robust'].map((k,i)=>{
  const a=f[k].train.scenario[0],b=f[k].hold.scenario[0];return [['收益优先','五情境优先','兼顾分段'][i],ret(a[0]),pct(a[1]),ret(b[0]),pct(b[1]),pct(b[2],2)]
 }))+'</div>');
 const x=p.highest.train.scenario[0],hits=db.stress.models[id].hits;
 html('post',`<p>全期评估 ${money(p.base+p.refine,0)} 组，至少 72 次平仓且同时达标 ${p.hits} 组，对应 ${p.paths} 条交易路径。${pick('highest','事后最高')} 周均净收益 ${ret(x[0])}，周均回撤 ${pct(x[1])}，全程最大回撤 ${pct(x[2],2)}。反复使用同一段历史可能高估未来表现。</p>`);
 const paths=[...new Set(hits.map(t=>t.path))];
 html('paths',hits.length?tbl(['组号 / 路径','排序','单笔上限','周均收益','周均回撤','达标情境','去掉最大一笔','末 52 周周均'],hits.map((z,i)=>[i+1+' / '+(paths.indexOf(z.path)+1),db.ranks[z.plan[1]],z.plan[6]+'%',ret(z.scenario[0][0]),pct(z.scenario[0][1]),z.scenario.filter(s=>s[0]>=.018&&s[1]>=-.03).length+'/15',ret(z.test[1][0]),ret(z.scenario[0][6])])):'');
 const high=hits.find(t=>t.path===p.highest.train.digest);
 html('pathNote',high?'<details><summary>最高组降低单笔仓位后</summary><div class="scroll">'+tbl(['预算上限','周均收益','周均回撤','最大回撤','近 52 周周均'],high.sizing.map((v,i)=>[db.stress.sizes[i]+'%',ret(v[0]),pct(v[1]),pct(v[2]),ret(v[6])]))+'</div></details>':'')
}

async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第30轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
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
 if(activeFilter())el('compare').value=String(ruleOf(tag,day)[0]);el('scope').value=section(mode);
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
  document.title=name()+' · 隔夜风险与仓位';
  html('date',book.days.map((d,i)=>option(i,d)).join(''));
  const d=init?book.days.indexOf(params.get('date')):-1;
  const flagged=db.comparison[id].cut0.affected;
  day=d>=0?d:(mode==='highest'?db.stress.models[id].tests.highest.top[0][0]:(flagged.at(-1)??book.days.length-1));
  selectedKey=init&&/^\d+$/.test(params.get('stock'))?params.get('stock'):'';
  el('find').value='';el('anyday').checked=false;page=0;
  el('wait').hidden=true;el('book').hidden=false;el('book').setAttribute('aria-busy','false');
  show(mode);
  if(init&&location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView()
 }catch(e){if(token===count)failed(e)}
}

const files={attribution:'隔夜贡献',scenarios:'成交情境',weekly:'每周损益',daily:'逐日计划',fills:'模拟交割单',reviews:'续持检查',candidates:'首次入池明细',calibration:'预判分组',random:'等量随机对照',quarters:'季度参数',frozen:'前段冻结复查',hits:'全期达标路径',stress:'极端交易压力'};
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
  document.querySelectorAll('a').forEach(a=>a.href=new URL(a.getAttribute('href'),'https://travelstocks.github.io/A-Share-Hub/frontier/paths/gap/').href);
  document.querySelectorAll('.heading nav a').forEach(a=>a.setAttribute('href',a.hash));
 }
 db=await read('summary');
 const tag=params.get('mode');if(Object.hasOwn(db.modes,tag))mode=tag;
 const x=Number(params.get('scene'));if(Number.isInteger(x)&&x>=0&&x<15)scene=x;
 html('mode',['reference','walk','change','alloc','post'].map((k,i)=>`<optgroup label="${['原时刻过滤与减量','逐季选择','更换评分','逐季再分配','事后筛选'][i]}">${Object.keys(db.modes).filter(a=>section(a)===k).map(a=>option(a,db.modes[a])).join('')}</optgroup>`).join(''));
 html('scene',db.scenes.map((v,i)=>option(i,v)).join(''));el('scene').value=scene;
 html('period',db.diagnostics.period.map((v,i)=>option(i,v)).join(''));
 html('population',options({all:'全部共同池记录',system:'当前系统首次符合个股条件'}));
 html('compare',db.controls.map(t=>option(t,db.extra[t])).join(''));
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
 el('both').onclick=()=>{const k=(mode.startsWith('trim')?'trim':'cut')+el('compare').value;selectedKey='';show(k);next(t=>db.comparison[id][k].affected.includes(t))};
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
  if(data.jump!==undefined){change(Number(data.jump));el('day').scrollIntoView()}
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book)chart()});
 const go=who(db.names.includes(params.get('id'))?params.get('id'):db.names[0],true);
 more();await go
}
start().catch(failed)
})();
