'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.switch36;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.switch36[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['先选强趋势和大成交股票，观察资金能否从领涨股扩散到活跃品种。','只在近期触板或封板的主板股里，检验强势股回流时能否再次接力。','先确认同行走强，再比较主动领涨与低位跟随的得失。'];
const groups=['昨成交至少 2 亿元。近 5、10 或 20 日涨幅至少达到 4.5%、9%、15% 中的一项，或昨成交至少 8 亿元。昨收距 20 日高点不超过 18%，信号时累计成交至少 2,000 万元。','主板，昨日触板或近五日封板。近十日涨幅低于 80%，昨收距 20 日高点不超过 22%。','主板，昨收距 20 日高点不超过 18%。至少 5 只其他同行，同行平均涨幅高于市场，上涨占比至少 45%，至少一只涨幅达 2%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='balanced',day=0,week=155,scene=0,token=0;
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
const section=k=>String(db.kinds[k]),post=()=>db.kinds[mode]===5;
const pass=(a,b)=>a>=.018&&b>=-.03;
function overview(){
 const a=info(),s=a.stats,g=a.ledger,b=model()[a.alt].stats;
 el('overview').classList.toggle('retrospective',post());
 text('title',name()+'　'+db.modes[mode]);
 text('caption',post()?'已用全期结果挑选参数，仅作事后对照。原系统保持不变。':ideas[person()]+' 历史模拟，原策略保持不变。');
 html('quick',[['balanced','逐季综合'],['robust','逐季压力筛选'],['aggressive','逐季收益优先'],['g0m1','保留原股'],['g1m1','强且未封就换'],['g2m1','成对比较'],['g3m1','同风格换股'],['highest','事后最高']].map(([k,v])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${v}</button>`).join(''));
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

function playbook(){
 const q=db.q[day],periods=current().settings,p=periods[q].plan;
 const [m,tm,g,b,u,h,sz,cap,pause,,,rank]=p;
 const yearMonth=s=>{const dt=book.days[s.begin];return dt.slice(0,4)+' 年第 '+Math.ceil(Number(dt.slice(5,7))/3)+' 季度'};
 html('planQuarter',periods.map((s,i)=>option(i,yearMonth(s))).join(''));
 el('planQuarter').value=q;
 text('planHeading',name()+' · 交易策略卡');
 text('planNote',db.modes[mode]+'　'+book.days[periods[q].begin]+' 至 '+book.days[(periods[q+1]?.begin??book.days.length)-1]+'。'+(post()?'本方案按全期收益事后选择。':'')+'下列为研究模型的执行条件，无法据此确认本人实际交易。');
 const paused='本季没有合格方案，暂停新开仓。';
 const gates=['昨日封板股相对昨收与今开平均涨幅均为正，市场上涨占比至少 40%。','昨日首板组平均上涨，连板组平均涨幅不低于 −1%，市场上涨占比至少 35%。','昨日炸板组相对开盘平均走强，至少半数股票高于开盘，市场上涨占比至少 40%。'];
 const entry=sz?db.exits[m]+([5,6,7,8].includes(m)?db.exits[1]:''):'';
 const sort=sz?db.notes[rank]:'';
 const rows=[
 ['理念与战略',ideas[person()]],
 ['交易模式',sz?db.entries[m]+' · '+db.ranks[rank]+'。'+sort:paused],
 ['环境判断',sz?(g===6?gates[person()]:db.explain[g]):'暂停期间不新增风险敞口。'],
 ['择时',sz?db.timing[tm]+' 至 14:45，每五分钟收线后检查。当天只尝试首个通过全部门槛的时点。':'本季无买入时段。'],
 ['择股',groups[person()]+' 这些条件用于筛选原股。只考虑改买当时涨幅最高的同组股，且它须比原股更强、尚未封住涨停。'],
 ['买点与仓位',sz?entry+' 原股收价须高于本根开价和前根收价，且不低于当日累计均价。首根与今开比较。下一根尝试成交，开在涨跌停价时放弃。单笔目标 '+sz+'%，最多同时持有 '+cap+' 只，周内回撤达到 '+money(pause/100,1)+'% 暂停买入。':'不下新买单。'],
 ['卖点',sz?'初定'+db.sales[b]+' 卖出。'+(u?'仅当'+db.conditions[u].replace('。','')+'时续持。最迟第 '+h+' 个交易日 14:30 提交卖单。':'按原计划退出，不续持。')+'停牌、跌停或成交量不足时可能顺延。':'存量持仓按其建仓时的卖点执行。']
 ];
 html('rules',rows.map(([k,value])=>`<div><dt>${k}</dt><dd>${esc(value)}</dd></div>`).join(''));
 text('ruleDay','核对 '+book.days[day]+' 的交易 →')
}

const blocked=(a,i)=>a.daily[i][5]===4&&book.events[a.daily[i][6]]?.[3]?.[4]>0&&book.events[a.daily[i][6]][3][0]/100>=book.events[a.daily[i][6]][4]-.001;
function dayView(){
 const a=current(),v=a.daily[day],p=a.settings[db.q[day]].plan,[k,j,sale]=a.selected[day],[type,tm,g,b,u,h,sz,limit,pause,first,key,r]=p;
 const d=day+db.start;
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 const reason=blocked(a,day)?'次根开在涨停价，未买入':v[5]===11?'本期未选出合格参数':db.states[v[5]];
 const rule=g===6?db.special[person()]:db.explain[g];
 const saleRule=u?'若'+db.conditions[u].replace('。','')+'，延至下一观察点。最迟第 '+h+' 个交易日 14:30 提交卖单。':'按计划卖出，不续持。';
 let line=`<p><strong>${book.days[day]}　${post()?'事后选参 · ':''}${name()}　${reason}</strong></p><ol>`;
 html('noms','');html('currentChart','');el('reality').hidden=j<0;
 if(j>=0){
  const [f,pred,mask,next,cap,original,vv,prior,no,np]=book.events[v[6]],[num,good,candidates]=a.members[day];
  const sw=v[6]%2===1;const env=['昨封板股较昨收 '+ret(f[54],2)+'，较今开 '+ret(f[55],2),'昨首板股平均 '+ret(f[58],2)+'，连板平均 '+ret(f[59],2),'昨日炸板组较今开 '+ret(f[61],2)+'，市场强于开盘占比 '+pc(f[52])][person()];
  line+=`<li><b>${db.times[k]}　${sym(original)} · ${db.entries[type]}</b>　${db.exits[type]}原股收价 ${money(f[0])} 元，涨幅 ${ret(f[6],2)}，同组最强股 ${sym(f[64])} 涨幅 ${ret(f[65],2)}。</li>
   <li>市场上涨占比 ${pc(f[51])}，${env}。本次择时采用「${db.gates[g]}」。${rule}</li>
   <li>同刻 ${num} 个候选，${good} 个进入排序。${db.notes[r]} <b>${sw?'改买同组股':'保留原股'} · ${sym(j)}</b>，信号价 ${money(sw?vv[0]:f[0])} 元。</li>
   <li>目标仓位 ${sz}%，最多持有 ${limit} 只。${v[5]===1?'初定'+db.sales[sale]+' 卖出。'+saleRule:'没有新持仓，沿用各笔旧仓的退出规则。'}</li>`;
  const paid=a.orders.find(o=>o[0]===d&&!o[3]);
  const order=paid?'模拟买入 '+ints(paid[5])+' 股，成交均价 '+money(paid[6],3)+' 元，约占成交前权益 '+pc(paid[5]*paid[6]/paid[14])+'。':reason+'。';
  html('reality',`<b>信号之后 · ${stamp(d*48+k+1).slice(-5)} 至 ${stamp(d*48+k+1,true).slice(-5)}</b>　${next[4]>0?'次根开盘 '+money(next[0]/100)+' 元，最低 '+money(next[2]/100)+' 元，最高 '+money(next[1]/100)+' 元，收盘 '+money(next[3]/100)+' 元。':'次根无有效成交量。'}${order}${blocked(a,day)&&next[2]/100<cap?'后续虽有低于涨停价的成交，原委托已取消。':''}`);
  html('noms',tbl(['同刻前三名','联动股','拟买标的','原股涨幅','联动股涨幅','排序分'],candidates.map(([u,w,t,score,a,b])=>[sym(u),sym(w),sym(t?w:u),ret(a,2),ret(b,2),money(score,5)]),0));
  paired(original,k,f,pred,vv,prior,no,np,sw,type);
 }else line+=`<li>${sz?'从 '+db.timing[tm]+' 起，未出现同时通过「'+db.entries[type]+'」、市场条件和排序门槛的信号。':'训练样本内没有满足要求的方案，未开新仓。'}既有持仓沿用原退出条件。</li>`;
 html('fact',line+'</ol>');
 const up='收盘须高于本根开价与前根收价，且不低于累计均价。首根与当日开盘比较。';
 html('guide',`<p><b>理念与选股</b>　${ideas[person()]}${groups[person()]} 以上条件约束原股。换股只在联动股更强且未封时考虑，只有同风格换股另核前日条件。基础条件含昨日成交至少 8,000 万元、20 个有效历史交易日等。</p>
 <p><b>择时与环境</b>　${sz?db.timing[tm]+' 至 14:45。'+rule:'本期暂停。'} 同日同股的每种形态仅使用首次合格记录，不把之后发生的情况提前用于下单。</p>
 <p><b>买点</b>　${sz?db.exits[type]+up+db.notes[r]:''} 收线后在下一根尝试成交，开在涨停价放弃。原股信号时涨幅需低于昨收到涨停价距离的 94%。五分钟行情无法确认排队顺序。</p>
 <p><b>卖点与风险</b>　${j>=0&&v[5]===1?db.sales[sale]+'。'+saleRule:'旧仓以建仓时的计划为准。'} T+1 模拟，跌停、停牌或成交不足顺延。周内回撤达到 3% 暂停新买，旧仓仍有风险。成交表时间为五分钟区间起点。</p>
 <p>下行概率估计的是扣买入成本后，持有至当日收盘或次日 10:00 起卖出时，任一模拟净收益低于 −3% 的可能性。未成交按零收益参与训练。</p>`);

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}

function pairTable(){
 const s=info(),all=s.switches,b=all[0],o=all[1],r=all[2];
 text('selectedName',name()+' · '+db.modes[mode]);
 text('pairIntro','固定 '+b.signals+' 次原始触发、仓位与退出计划，只改变下单对象。实际决策中有 '+b.swaps+' 次选择同组股。下列各账户独立管理现金和停买状态。');
 const bars=[b,o,r,all[8]],span=Math.max(.001,...bars.map(x=>Math.abs(x.stats[0])));
 html('choiceBars',bars.map((row,i)=>{
  const v=row.stats[0],w=Math.abs(v)/span*125;
  return `<div><span>${['本次决策','全留原股','全换同组','空仓'][i]}</span><svg viewBox="0 0 260 14" aria-hidden="true"><path d="M0 7H260 M130 0V14" stroke="var(--line)"/><rect x="${130-(v<0?w:0)}" y="3" width="${w}" height="8" rx="2" fill="${v>0?'#bf3c29':'#078375'}"/></svg><b>${ret(v)}</b></div>`
 }).join(''));
 html('switches',tbl(['下单规则','提名','改买','开仓','周均净收益','周均回撤','最大回撤','末52周周均'],all.map((item,i)=>{
  const a=item.stats;
  return [i===0?'本次模拟决策':db.variants[i],item.signals,item.swaps,item.entries,ret(a[0]),pct(a[1]),pct(a[2],2),ret(a[6])]
 }),0));
 html('switchNote','同样的信号若全部买回原股，周均为 '+ret(o.stats[0])+'。实际决策减去全留原股相差 <b>'+bp(b.stats[0]-o.stats[0])+'</b>。全部放弃不计现金利息。“更强且未封才换股”在对方不强或已封住时保留原股。全换同组股不要求对方更强，但开在涨停仍会拒买。');
 const pos=+el('block').value,band=db.bandNotes[pos],m=mode[0]==='g'?+mode.at(-1):1;
 text('intervalLabel','用「'+db.entries[m]+'」比较四组固定条件。'+band.valid+' 项有波动，'+band.above+' 项联合区间下限高于零。');
 html('band',tbl(['固定决策','总变化','其中换股','其中重筛','换股的联合95%区间（基点）'],[1,2,3].map(i=>{
  const k='g'+i+'m'+m,a=model()[k].profile,q=a.bounds[pos][1];
  return [`<button class="linkish" data-mode="${k}">${db.groups[i]} ↗</button>`,bp(a.full),bp(a.switch),bp(a.filter),money(q[0]*10000,1)+' 至 '+money(q[1]*10000,1)]
 })))
}
function example(){
 html('examples',tbl(['标的','09:35 收盘','当时涨幅','下一根开盘','下一根范围','可判断的事实'],[['四川长虹 600839','8.00 元','+5.125%','8.01 元','8.00 至 8.26 元','可继续检查量价和资金'],['常山北明 000158','22.36 元','+9.985%','22.36 元','22.36 元','开在涨停，拒买']]))
}
function recovery(){
 const s=info(),a=s.rhythm,r=a.longest;
 html('durationFacts',tiles([['正收益周',a.positiveWeeks+' / '+a.weeks],['正收益月',a.positiveMonths+' / '+a.months],['最长连续亏损',a.longestLosingWeeks+' 周'],['最长未回到前高',(r?.weeks??0)+' 周']]));
 html('roles',tbl(['下单对象','提名','开仓','成交率','隔夜贡献','盘中贡献','费用影响','周均贡献'],['self','peer'].map((key,i)=>{const v=s.roleSlice[0][key];return [i?'改买同组股':'原股',v.signals,v.entries,pc(v.fillRate),ret(v.overnight),ret(v.session),ret(v.cost),ret(v.ret)]})));
 text('under',(r?'按周末权益统计，最长一段自 '+r.peak+' 起，'+r.trough+' 触底，区间跌幅 '+pct(r.drawdown,2)+'，'+(r.recovered?r.recovered+' 回到前高。':'截至期末仍未恢复。'):'周末权益未出现低于此前高点的记录。')+'月份按每月最后一个周五划分。两行周均贡献合计等于账户周均净收益。');
 const u=s.repair,w=s.whole;
 html('retrained',tbl(['训练窗口','原行情周均','修订后周均','修订后周均回撤','修订后最大回撤','新增信号日','取消信号日','改股或时点'],[u,w].map((t,i)=>[i?'全部合格记录':'设抽样上限',ret(t.before[0]),ret(t.after[0]),pct(t.after[1]),pct(t.after[2],2),t.add,t.remove,t.change])));
 text('cleanNote',name()+' · '+db.modes[mode]+'。原训练方法有 '+w.prior+' 天改变了信号或下单对象。使用全部合格记录后有 '+(w.add+w.remove+w.change)+' 天改变。两次都锁定原来的季度交易规则。全量训练也扩大了建立分箱的样本量。')
}
function paired(original,k,f,p,v,prev,no,np,sw,type){
 const [a,b,d,c,e,d2,u,d3,ra,rb,fill]=p;
 const A=(a+c)/2,B=(b+e+u)/3,D=(d+d2+d3)/3,t=(D-B+A)/4;
 const data=[
  [sym(original),ret(f[6],2),money(f[0]),money(f[2]),ret(A),ret(A-t),pc(ra),no?money(no/100):'缺量'],
  [sym(f[64]),ret(f[65],2),money(v[0]),money(v[3]),ret(B),ret(B+t),pc(rb),np?money(np/100):'缺量']];
 const extra=type===5?87:type===6?92:-1;
 html('currentChart',tbl(['下单比较','信号涨幅','信号价','均价','综合预估','成对校正','下行概率','下一根开盘'],data,sw?1:0)+
 `<p>上轮按日估计 ${ret((prev[0]+prev[1])/2)}，换股收益差的直接估计 ${bp(D)}。同组股${v[14]?'已封住':'未封住'}，与原股的历史相似度 ${money(f[71],3)}，预估买入成功概率 ${pc(fill)}。${extra>0?'对照组最强股为 '+sym(f[extra])+'，涨幅 '+ret(f[extra+1],2)+'。':''}下一根开价只用于事后核对。</p>`)
}

function comparePeople(){
 const row=db.checkpoints[person()],p=row.path;
 html('checkpoint',tbl(['系统','前段最高形态','前 104 周周均','后 52 周周均','后段周均回撤','后段最大回撤','逐季综合周均','全期事后最高'],db.checkpoints.map(({path:p,train:t,hold:h},i)=>{
  const k=db.names[i],m=db.models[k];
  return [db.people[i],db.entries[p[0]],ret(t[0]),ret(h[0]),pct(h[1]),pct(h[2],2),ret(m.balanced.stats.ret),ret(m.highest.stats.ret)]
 }),person()));
 html('conclusion',`<b>${name()} · ${db.entries[p[0]]}</b>　从 ${db.timing[p[1]]} 开始，市场条件为「${db.gates[p[2]]}」，下单规则为「${db.ranks[p[11]]}」。目标仓位 ${p[6]}%，原定${db.sales[p[3]]} 卖出。${p[4]?'仅当'+db.conditions[p[4]].replace('。','')+'时续持。':'不续持。'}后段周均 ${ret(row.hold[0])}。<br>三套系统均未同时达到全期周均净收益 1.8% 和周均回撤不深于 −3% 的要求。全期最高值使用了事后信息。`);
 const t=book.hits.filter(v=>v.phase==='front'),unique=new Set(t.map(q=>q.path));
 text('survival',name()+'前段达标 '+t.length+' 组，按下单股票、时间和执行计划去重后共 '+unique.size+' 条路径。后段仍达标 '+t.filter(q=>pass(...q.later)).length+' 组。三人合计 15 组前段达标，后段均未延续。');
 html('passed',t.length?tbl(['路径','触发','下单规则','单笔目标','前段周均','后段周均','后段周均回撤','后段最大回撤'],t.map(({path,plan:p,base:a,later:l})=>[path,db.entries[p[0]],db.ranks[p[11]],p[6]+'%',ret(a[0]),ret(l[0]),pct(l[1]),pct(l[2],2)])):'')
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
 if(!pending){pending=Promise.all([read('view/'+key),focus.events??read('view/'+id+'-events')]);loading.set(key,pending)}
 try{
  const [data,events]=await pending;focus.events=events;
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

const settingsTexts=['沿用上一轮按交易日均分权重的预测，只买原候选。','保留同一触发和排序，若同组股更强且当前未封则改买。','同时估计两只股票的净收益和两者的差，再校正各自得分。','按成对估计选择，换股还要求对方满足原风格的前日条件。'];
function fixed(){
 const i=+el('fixed').value,keys=db.entries.map((_,j)=>'g'+i+'m'+j),base=model()[keys[0]].stats;
 text('fixedText',settingsTexts[i]+' 目标 45%，原定次日 10:00 退出。每种形态只取当日首次满足时的记录。');
 html('seven',tbl(['点选入场方式','信号','买入','封板拒单','周均净收益','周均回撤','最大回撤','取消成交根触板后周均'],keys.map((k,j)=>{
  const a=model()[k],s=a.stats;
  return [`<button class="linkish" data-mode="${k}">${db.entries[j]} ↗</button>`,a.flags.signals,a.flags.entries,a.limit.openRejected,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(a.queue[1][0])]
 }),keys.indexOf(mode)));
 const delta=k=>bp(model()[keys[1]].stats.ret-model()[keys[k]].stats.ret);
 html('fixedRead','强股带动的周均净收益减去同行对照为 '+delta(5)+'，减去随机对照为 '+delta(6)+'。组别改变时信号时间和数量也会改变。随机组使用单次固定抽样。')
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
function accounts(){
 const area=el('scope').value,tags=Object.keys(db.modes).filter(k=>section(k)===area);
 text('bounds',settingsTexts[+area]||(+area===4?'每季只使用此前已结束的行情选择规则，跨季持仓保留原退出条件。':'全期事后挑出的配置，不能视为当时可以选出的规则。'));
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
  a.href=url;a.download='第36轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

const files={models:'全部账户',parameters:'各期参数',weekly:'每周表现',segments:'分段贡献',stress:'移除重算',scenarios:'成交假设',frontier:'冻结检验',walk:'季度训练',queue:'成交敏感性',decisions:'九种下单决策'};
function change(i){day=i;text('messageDay','');playbook();drawDetails();sync()}
function next(test){
 for(let i=1;i<=book.days.length;i++){
  const t=(day+i)%book.days.length;
  if(test(t)){const wrap=t<=day;change(t);if(wrap)text('messageDay','已回到样本开头继续查找。');return}
 }
}
function show(tag){
 mode=tag;el('mode').value=tag;
 el('refused').disabled=!info().limit.openRejected;el('entry').disabled=!info().flags.entries;el('signal').disabled=!info().flags.signals;el('swap').disabled=!info().roles.peer.entries;
 el('scope').value=section(mode);text('messageDay','');
 if(+section(mode)<4)el('fixed').value=section(mode);people();overview();playbook();comparePeople();accounts();settings();risk();study();fixed();pairTable();recovery();example();drawDetails();sync()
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
  if(init&&location.hash)await alignTarget(location.hash)
 }catch(e){failed(e)}
}
async function alignTarget(hash,other){
 const node=el(hash.slice(1));if(!node)return;
 if(node.offsetTop>el('day').offsetTop){
  const target=book,subject=mode,changeAt=day;
  await Promise.all([other,details()]);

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
 el('planQuarter').onchange=e=>change(current().settings[Number(e.target.value)].begin);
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
  if(jump&&book&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey){const dest=jump.hash;requestAnimationFrame(()=>alignTarget(dest));return}
  const b=e.target.closest('button');if(!b)return;
  const data=b.dataset;
  if(b.id==='more')details();if(data.id)who(data.id);
  if(data.mode){show(data.mode);if(!b.closest('#quick'))el('overview').scrollIntoView()}
  if(data.jump!==undefined){change(Number(data.jump));el('day').scrollIntoView();details()}
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book){chart()}});
 html('fixed',options(areas.slice(0,4)));el('fixed').onchange=fixed;
 el('swap').onclick=()=>next(t=>current().daily[t][5]===1&&current().daily[t][6]%2===1);
 el('block').onchange=pairTable;
 await who(target,true);
 if('IntersectionObserver' in window){
  observer=new IntersectionObserver(entries=>{if(entries.some(v=>v.isIntersecting))details()},{rootMargin:'300px 0px'});
  observer.observe(el('day'))
 }else details()
}
start().catch(failed)
})();
