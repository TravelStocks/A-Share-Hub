'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.choice28;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.choice28[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['寻找前期强势股休整后的再突破，观察昨日封板股的反馈和当日成交承接。','从分歧后的修复中寻找机会，控制近期累计涨幅和当日追高幅度。','先看同行能否一起走强，再确认个股突破，过滤缺少板块支持的信号。'];
const groups=['昨日成交至少 2 亿元，前板日五日涨幅超过 8%，现涨跌幅介于 −6% 与 +8.8%，累计量至少为昨日的 4%。','主板，昨收较前板收盘的涨幅低于 6%，近十日涨幅低于 60%，现涨跌幅在 −5.5% 至 +9.6% 之间。','主板，同业至少还有一只通过盘前初筛。其他同行平均涨幅超过市场，且至少一只涨幅达到 2%，本股涨跌幅介于 −5% 与 +4.5%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='reference',day=0,week=155,scene=0,token=0;
const cache={},model=()=>db.models[id],current=()=>book.accounts[mode],info=()=>model()[mode],pairs=()=>db.pairs[id],person=()=>db.names.indexOf(id),name=()=>db.people[person()];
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
 const alt=mode==='reference'?'runner':'reference',a=equity(info()),b=equity(model()[alt]),n=week+1;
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
function headline(){
 people();const {stats:s,flags:f}=info(),a=model().reference.stats,b=model().runner.stats;
 text('title',name()+' · '+db.modes[mode]);
 let message=db.reference[mode]?db.how[Object.keys(db.reference).indexOf(mode)]||'按季比较此前至多 360 个交易日的换股方案。':db.post[mode]?'观察全期后才选出的参数，仅用于诊断。':db.walk[mode]?'当季开始前确定规则，持仓与现金跨季度延续。':'沿用原季度其他参数，替换排序后重新寻找当天首个合格买点。';
 text('caption',message)
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['末 52 周周均净收益',ret(s.lastRet)]]))
 html('contrast',`<b>首选与备选</b>　${pairs().n} 个信号可在两只正分股之间选择。改买第二名后，周均净收益从 ${ret(a.ret)} 变为 ${ret(b.ret)}，另有 ${model().runner.flags.spill} 次后续同股信号的成交状态改变。<br><b>当前方案</b>　${f.signals} 次信号，${f.entries} 次开仓，${s.count} 笔清仓。最差单周回撤 ${pct(s.worst,2)}。${s.ret>=.018&&s.dd>=-.03?'本段基准成交同时满足目标，需结合分段和成交压力复查。':'未同时达到周均净收益 1.8% 与周均回撤不低于 −3% 的目标。'}`)
 chart()
}
function exitRule(u){return u?'续持条件为'+db.conditions[u].replace('。','')+'，不满足则卖出。':'到原卖点按计划卖出。'}
function rules(c){return ((c>=3&&c!==27)?'上涨占比至少 45%。':'')+db.explain[c]+([3,4,5,32].includes(c)?db.special[person()]:'')}
function describe(p){
 const [t,r,c,b,u,h,sz,lim,pause]=p;
 return `${db.timing[t]} · ${db.ranks[r]} · ${db.climates[c]} · ${db.sales[b]} · ${db.styles[u]} · 单笔 ${sz}% · 最多 ${lim} 只 · 周内回撤达到 ${money(pause/100,1)}% 停买`
}
function dayView(){
 const a=current(),v=a.daily[day],p=a.plan[day],f=a.facts[day],pick=a.selected[day], [k,j,sale]=pick, [t,r,c,b,u,h,sz,limit,pause]=p;
 const d=day+db.start,detail=book.details[day],original=book.accounts.reference.selected[day],event=pairs().events.find(e=>e.i===day);
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 const cmp=db.reference[mode]&&mode!=='reference';
 let condition=`${db.climates[c]}。${rules(c)}`;
 let status=cmp&&detail&&j<0?'按对照条件放弃原信号':db.states[v[5]];
 let record=`<p><strong>${j<0?status:db.times[k]+'　'+sym(j)+'　·　'+status}</strong>　${book.days[day]}</p>`
 let context=`<li>${db.timing[t]}。${condition}</li>`;
 if(j>=0)context+=`<li>市场上涨占比 ${money(f[20]*100,1)}%，当刻 ${f[2]} 只满足本系统的个股条件。${sym(j)} 距前板 ${f[1]} 日，今天第 ${f[0]} 次进入公共池。五分钟收盘价 ${money(f[7])} 元，昨高 ${money(f[6])} 元，同行均涨跌 ${ret(f[10],2)}。</li><li>${db.ranks[r]}，基础净分 ${ret(f[3])}。${cmp?'在原信号时刻按“'+db.modes[mode]+'”决定，卖出计划沿用原首选。':''} 单笔上限 ${sz}%，最多持有 ${limit} 只，周内回撤达到 ${money(pause/100,1)}% 后停买。</li><li>初定 ${db.sales[sale]} 卖出。${exitRule(u)}${u?' 最迟第 '+h+' 个交易日 14:30 提交卖单。':''}</li>`;
 else context+=`<li>${sz===0?'本季暂停开仓。':cmp&&detail?'原首选为 '+sym(original[1])+'，本方案放弃本次买入，不在当日重新挑选。':'没有同时满足环境、选股和正分要求的信号。'} 现有仓位仍按原方案管理。</li>`;
 html('fact',record+'<ol>'+context+'</ol>');
 html('guide',`<p><b>理念与模式</b>　${ideas[person()]}${groups[person()]}</p><p><b>环境与择时</b>　${db.timing[t]}，${condition}</p><p><b>择股</b>　${db.notes[r]}${cmp?' 另按当前换股方案处理。':''}</p><p><b>入场</b>　最近 2 至 10 个交易日曾封板，昨日未触板。五分钟阳线收过昨高且不低于当日均价，下一根才尝试成交。若开价偏离信号价超过 1%，或触及涨跌停，不开仓。</p><p><b>卖出与风控</b>　${db.sales[b]}。${exitRule(u)} T+1，卖出受限时顺延。${describe(p)}。</p>`)
 const cells=event?event.alternatives.map(([stock,score,state,n,profit,dd,fees,qty,exit],i)=>`<article><div class="flex"><b><span class="tag">${i?'备选':'首选'}</span>${sym(stock)}</b><strong>${ret(profit)}</strong></div><p>基础净分 ${ret(score)}　成交 ${money(qty,0)} 股　费用 ${money(fees)} 元</p><small>${n?'清仓于 '+exit:state===1?'截止估值日尚未清仓':db.states[state]}　最大回撤 ${pct(dd,2)}</small></article>`).join(''):'';
 html('event',event?`<h3>原信号的独立单笔对照 · ${db.times[event.k]}</h3><div class="match">${cells}</div><p>两边各从 10 万元空仓开始，使用原计划的 ${book.accounts.reference.plan[day][6]}% 上限与${db.sales[event.r]}卖点，无后续买入。上方为单笔占账户的收益，未清仓按期末估值。下方交割记录属于当前连续账户。</p>`:detail?'<p>原信号时刻只有一只正分股票，本日没有备选对照。</p>':'<p>原方案本日没有发出信号。</p>')
 el('detail').hidden=!detail;
 if(detail){
  text('roster',`原信号 ${db.times[original[0]]} · ${detail.n} 只候选，${detail.c} 只正分`)
  html('candidate',tbl(['顺位','名称','当日第几次','距板日','期限调整分','原净分','顺序合成同卖点','得票'],detail.pool.map(([st,num,age,rank,raw,ord,votes],i)=>[i+1,sym(st),num,age,ret(rank),ret(raw),ret(ord),votes]),k===original[0]?detail.pool.findIndex(row=>row[0]===j):-1))
 }
 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}

function historyRows(){
 const query=el('find').value.trim().toLowerCase();
 const rows=[...pairs().events].reverse().filter(e=>[e.date,...e.alternatives.flatMap(v=>book.symbols[v[0]])].join(' ').toLowerCase().includes(query));
 text('histNote',`共 ${pairs().n} 组，显示 ${rows.length} 组。点日期看原始排名和当日交易。各组独立从 10 万元开始，保留成交失败和期末估值。`);
 html('list',tbl(['信号日期','时点','首选','首选单笔','备选','备选单笔','备选减首选','原定卖点'],rows.map(e=>{
  const [a,b]=e.alternatives;
  return [`<button class="linkish" data-day="${e.i}">${e.date}</button>`,db.times[e.k],sym(a[0]),ret(a[4]),sym(b[0]),ret(b[4]),bp(b[4]-a[4]),db.sales[e.r]]
 }),rows.findIndex(e=>e.i===day)))
}
function risk(){
 const v=pairs().rows[scene],u=pairs().boot[scene],s=info().scenario;
 html('delta',tiles([['首选周均净收益',ret(v[0])],['改买备选周均净收益',ret(v[3])],['备选减首选',bp(u[0])],['末 52 周差值',bp(u[4])]]))
 html('range',`<b>差值的波动范围</b>　每次连续抽取四周，共重抽 10,000 次，差值中间 95% 分布在 ${bp(u[1])} 至 ${bp(u[2])}。${u[1]<=0&&u[2]>=0?'区间跨过零，无法确认哪种排序更好。':'区间不跨零，仍需用新行情检验。'}<br><b>随机选择</b>　在可换股的时刻以相同概率选首位或第二位，重跑 2,000 条连续路径，周均中位数 ${pct(v[7])}，其中 ${v[11]} 条同时达标。`);
 text('stressTitle',db.modes[mode]+' · 12 种成交假设')
 html('stress',tbl(['成交情境','周均净收益','周均回撤','全程最大回撤','清仓数','最差周回撤','末 52 周周均','末 52 周回撤'],s.map((q,i)=>[db.scenes[i],ret(q[0]),pct(q[1]),pct(q[2],2),q[4],pct(q[5],2),ret(q[6]),pct(q[7])]),scene))
}
function section(tag){return db.reference[tag]?'reference':db.walk[tag]?'walk':db.post[tag]?'post':'change'}
function accounts(){
 const area=el('scope').value;
 const tags=Object.keys(db.modes).filter(k=>section(k)===area);
 text('bounds',({reference:'原信号时刻不变，比较换股和放弃买入。差额包含后续资金和持仓的变化。',walk:'每季开始前最多回看 360 个交易日，基准与四种延迟成交都要过回撤和笔数门槛。已持有的股票保留买入日规则。',change:'固定原季度其他参数，换一种评分，重新扫描当日首个合格买点。信号时间和卖点都可能改变。',post:'研究人员已看到全期结果。只展示事后筛选，不能推断未来表现。'})[area]);
 html('accounts',tbl(['点方案回放','周均净收益','周均回撤','最大回撤','末 52 周周均','12 情境最低周均','开仓','信号改变','取消','新增'],tags.map(tag=>{
  const a=model()[tag],s=a.stats,f=a.flags;
  return [`<button class="linkish" data-mode="${tag}">${db.modes[tag]} ↗</button>`,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet),ret(Math.min(...a.scenario.map(x=>x[0]))),f.entries,f.swaps,f.skipped,f.added]
 }),tags.indexOf(mode)))
}
function research(){
 el('scope').value=section(mode);accounts();
 const seq=book.quarters[mode],periods=seq||book.adaptive;
 html('plan',tbl(['生效日','训练截至','当季择时','基础排序','环境','预设卖点','单笔上限','换股规则'],periods.map((q,i)=>{
  const p=current().plan[book.days.indexOf(q.start)];
  return [q.start,db.post[mode]?'全期事后':q.last,db.timing[p[0]],db.ranks[p[1]],db.climates[p[2]],db.sales[p[3]],p[6]+'%',mode==='adaptive'?db.modes[q.choice]:db.reference[mode]||'—']
 })))
 html('diagnosis',tbl(['区间','最终出现次数','股票日数','首次信号均值'],db.clock.diagnosis.map(x=>[x.period?'后段可观察部分':'前 104 周',x.lo===x.hi?x.lo:x.lo+' 至 '+x.hi,money(x.n,0),ret(x.avg[1])])))
 text('research',`公共池共 ${money(db.fit.signals,0)} 条观察，覆盖 ${money(db.fit.days,0)} 个股票日。不同训练方式分别按每次出现、每股每日合计一票、当日第 n 次权重 1/n，或只用每股每日首次出现。新模型以压力值保留第七日尚未卖完的训练标签，账户仍按可成交量逐笔结算。`)
 const h=book.early,p=book.post;
 html('holdout',`<p>前段检验 ${money(h.base+h.refine,0)} 组，至少清仓 48 次且周均回撤合格时，有 ${h.hits} 组同时达标。冻结三组代表参数，后段以 10 万元空仓重新开始。另有全期事后检验 ${money(p.base+p.refine,0)} 组，至少清仓 72 次时同时达标 ${p.hits} 组。</p>`+tbl(['前段筛选方法','前段周均','前段回撤','后段周均','后段回撤','后段最大回撤'],Object.keys(db.post).map(k=>{
  const a=h[k].train.scenario[0],b=h[k].hold.scenario[0];
  return [db.post[k].replace('事后 · ',''),ret(a[0]),pct(a[1]),ret(b[0]),pct(b[1]),pct(b[2],2)]
 })))
}
function change(i,scroll=false){
 day=i;dayView();historyRows();sync();
 if(scroll){location.hash='day';el('day').scrollIntoView()}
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
 headline();dayView();historyRows();risk();research();sync()
}
function failed(e){
 el('wait').hidden=false;
 html('wait','读取失败，请使用新版浏览器重试。<button id="retry">重新加载</button>');
 el('retry').onclick=()=>location.reload();el('book').hidden=true;console.error(e)
}
async function who(target,init=false){
 const count=++token;
 try{
  el('book').setAttribute('aria-busy','true');
  if(!cache[target])cache[target]=await read(target);
  if(token!==count)return;
  book=cache[target];id=target;document.documentElement.dataset.who=id;
  document.title=name()+' · 首选与备选';
  html('date',book.days.map((d,i)=>option(i,d)).join(''));
  const d=init?book.days.indexOf(params.get('date')):-1;
  day=d>=0?d:([...pairs().events].reverse().find(e=>e.alternatives.every(x=>x[3]))??pairs().events.at(-1)).i;
  el('find').value='';
  el('wait').hidden=true;el('book').hidden=false;
  el('book').setAttribute('aria-busy','false');show(mode);
  if(init&&location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView()
 }catch(e){if(token===count)failed(e)}
}
const files={scenarios:'成交情境',weekly:'每周损益',daily:'逐日计划',fills:'模拟交割单',reviews:'续持检查',candidates:'同刻排名',pairs:'单笔对照',delta:'差异检验',mix:'随机路径',quarters:'季度参数'};
async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第28轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}
async function start(){
 if(embed){
  document.querySelectorAll('a').forEach(a=>a.href=new URL(a.getAttribute('href'),'https://travelstocks.github.io/A-Share-Hub/frontier/paths/choice/').href);
  document.querySelectorAll('.heading nav a').forEach(a=>a.setAttribute('href',a.hash));
 }
 db=await read('summary');
 const tag=params.get('mode');if(Object.hasOwn(db.modes,tag))mode=tag;
 const x=Number(params.get('scene'));if(Number.isInteger(x)&&x>=0&&x<12)scene=x;
 html('mode',['reference','walk','change','post'].map((k,i)=>`<optgroup label="${['固定时刻','逐季选择','只换评分','事后筛选'][i]}">${Object.keys(db.modes).filter(a=>section(a)===k).map(a=>option(a,db.modes[a])).join('')}</optgroup>`).join(''));
 html('scene',db.scenes.map((v,i)=>option(i,v)).join(''));el('scene').value=scene;
 html('downloads',Object.keys(files).map(k=>`<button data-file="${k}">↓ ${files[k]}</button>`).join(''));
 el('mode').onchange=e=>show(e.target.value);
 el('week').oninput=e=>{week=Number(e.target.value);chart()};
 el('scope').onchange=accounts;
 el('date').onchange=e=>change(Number(e.target.value));
 el('scene').onchange=e=>{scene=Number(e.target.value);risk();sync()};
 el('find').oninput=historyRows;
 el('prev').onclick=()=>change(day-1);el('next').onclick=()=>change(day+1);
 el('both').onclick=()=>next(t=>book.details[t]?.c>=2);
 el('entry').onclick=()=>next(t=>current().daily[t][5]===1);
 document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const data=b.dataset;
  if(data.id)who(data.id);
  if(data.mode){show(data.mode);location.hash='overview';el('overview').scrollIntoView()}
  if(data.day!==undefined)change(Number(data.day),true);
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book)chart()});
 await who(db.names.includes(params.get('id'))?params.get('id'):db.names[0],true)
}
start().catch(failed)
})();
