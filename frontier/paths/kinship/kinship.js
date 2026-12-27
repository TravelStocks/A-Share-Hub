'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.kinship35;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.kinship35[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['先选强趋势和大成交股票，观察资金能否从领涨股扩散到活跃品种。','只在近期触板或封板的主板股里，检验强势股回流时能否再次接力。','先确认同行走强，再比较主动领涨与低位跟随的得失。'];
const groups=['昨成交至少 2 亿元。近 5、10 或 20 日涨幅至少达到 4.5%、9%、15% 中的一项，或昨成交至少 8 亿元。昨收距 20 日高点不超过 18%，信号时累计成交至少 2,000 万元。','主板，昨日触板或近五日封板。近十日涨幅低于 80%，昨收距 20 日高点不超过 22%。','主板，昨收距 20 日高点不超过 18%。至少 5 只其他同行，均涨幅领先市场，上涨占比至少 45%，至少一只涨幅达 2%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='g2m1',day=0,week=155,scene=0,token=0;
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
 html('quick',[['g2m1','强股带动'],['g2m0','自己领涨'],['g2m2','缩小差距'],['g2m5','同行对照'],['g2m6','随机对照'],['balanced','逐季综合'],['robust','逐季压力筛选'],['highest','事后最高']].map(([k,v])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${v}</button>`).join(''));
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
 html('noms','');html('currentChart','');el('reality').hidden=j<0;
 if(j>=0){
  const [f,pred,mask,next,cap]=a.facts[day],[num,good,candidates]=a.members[day];
  const env=['昨封板股较昨收 '+ret(f[54],2)+'，较今开 '+ret(f[55],2),'昨首板股平均 '+ret(f[58],2)+'，连板平均 '+ret(f[59],2),'昨日炸板组较今开 '+ret(f[61],2)+'，市场强于开盘占比 '+pc(f[52])][person()];
  line+=`<li><b>${db.times[k]}　${sym(j)} · ${db.entries[type]}</b>　${db.exits[type]}五分钟收盘 ${money(f[0])} 元，昨收 ${money(f[1])} 元，涨停价 ${money(cap)} 元。</li>
   <li>市场上涨占比 ${pc(f[51])}，${env}。今日使用「${db.gates[g]}」。${rule}</li>
   <li>同刻 ${num} 个候选，${good} 个进入排序。${db.notes[r]} 两套估计的次日平均净收益分别为 ${ret((pred[0]+pred[1])/2)}、${ret((pred[8]+pred[9])/2)}。</li>
   <li>目标仓位 ${sz}%，最多持有 ${limit} 只。${v[5]===1?'初定'+db.sales[sale]+' 卖出。'+saleRule:'没有新持仓，沿用各笔旧仓的退出规则。'}</li>`;
  const paid=a.orders.find(o=>o[0]===d&&!o[3]);
  const order=paid?'模拟买入 '+ints(paid[5])+' 股，成交均价 '+money(paid[6],3)+' 元，约占成交前权益 '+pc(paid[5]*paid[6]/paid[14])+'。':reason+'。';
  html('reality',`<b>信号之后 · ${stamp(d*48+k+1).slice(-5)} 至 ${stamp(d*48+k+1,true).slice(-5)}</b>　${next[4]>0?'次根开盘 '+money(next[0]/100)+' 元，最低 '+money(next[2]/100)+' 元，最高 '+money(next[1]/100)+' 元，收盘 '+money(next[3]/100)+' 元。':'次根无有效成交量。'}${order}${blocked(a,day)&&next[2]/100<cap?'后续虽有低于涨停价的成交，原委托已取消。':''}`);
  html('noms',tbl(['同刻前 3 名','当时涨幅','同行领先市场','预估次日10:00','预估次日14:30','下行概率'],candidates.map(([stock,score,a,b,p,now,peer])=>[sym(stock),ret(now,2),bp(peer),ret(a),ret(b),pc(p)]),0));
  paired(j,k,f,type);
 }else line+=`<li>${sz?'从 '+db.timing[tm]+' 起，未出现同时通过「'+db.entries[type]+'」、市场条件和排序门槛的信号。':'训练样本内没有满足要求的方案，未开新仓。'}既有持仓沿用原退出条件。</li>`;
 html('fact',line+'</ol>');
 const up='收盘须高于本根开价与前根收价，且不低于累计均价。首根与当日开盘比较。';
 html('guide',`<p><b>理念与选股</b>　${ideas[person()]}${groups[person()]} 基础条件含昨日成交至少 8,000 万元、20 个有效历史交易日等。</p>
 <p><b>择时与环境</b>　${sz?db.timing[tm]+' 至 14:45。'+rule:'本期暂停。'} 同日同股的每种形态仅使用首次合格记录，不把之后发生的情况提前用于下单。</p>
 <p><b>买点</b>　${sz?db.exits[type]+up+db.notes[r]:''} 收线后在下一根尝试成交，开在涨停价放弃。信号时涨幅需低于昨收到涨停价距离的 94%。五分钟行情无法确认排队顺序。</p>
 <p><b>卖点与风险</b>　${j>=0&&v[5]===1?db.sales[sale]+'。'+saleRule:'旧仓以建仓时的计划为准。'} T+1 模拟，跌停、停牌或成交不足顺延。周内回撤达到 3% 暂停新买，旧仓仍有风险。成交表时间为五分钟区间起点。</p>
 <p>下行概率估计的是扣买入成本后，持有至当日收盘或次日 10:00 起卖出时，任一模拟净收益低于 −3% 的可能性。未成交按零收益参与训练。</p>`);

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
}

function pairTable(){
 const k=el('basis').value,a=book.pairs[k],q=a.choices;
 text('pairIntro',name()+' · '+db.modes[k]+'。共触发 '+a.n+' 次，其中带动股当时封住 '+a.sealed+' 次。'+(k.endsWith('2')?'带动股固定为上一根的最强同组股，观察后续是否跟上。':'带动股为当时涨幅最高的同组股。'));
 html('switches',tbl(['相同信号下的选择','模拟开仓','周均净收益','周均回撤','最大回撤','前 104 周','后 52 周','15 情境最低周均'],q.map(({entries,stats:s,first,last,floor},i)=>[db.subtitles[i],entries,ret(s[0]),pct(s[1]),pct(s[2],2),ret(first),ret(last),ret(floor)]),0));
 const v=q[1],r=q[0].stats[0];
 html('switchNote',`改买带动股后，周均净收益相差 ${bp(v.stats[0]-r)}，连续四周抽样的 95% 差值区间为 ${bp(v.ci[0])} 至 ${bp(v.ci[1])}。${v.ci[0]<=0&&v.ci[1]>=0?'区间跨过零，方向尚不稳定。':'该区间没有校正多次比较。'} <button class="linkish" data-mode="${k}">看原方案 ↗</button>`)
}
function example(){
 const cases=db.case.filter(v=>v.who===id);
 const label=a=>esc(a[1])+' <small>'+esc(a[0])+'</small>';
 html('examples',tbl(['交易日','甲股','乙股','相似度','甲看乙 / 乙看甲','周前数据截止','出处'],cases.map(v=>[v.date,label(v.a),label(v.b),v.score==null?'—':money(v.score,3),v.ranks.map((r,i)=>v.top[i]?'<b>第 '+r+' 名</b>':r??'缺样本').join(' / '),v.last,v.name])));
 text('sampleNote','三人材料中的 '+db.case.length+' 组配对，只有 '+db.case.filter(v=>v.top.every(Boolean)).length+' 组互进前八。案例有重叠，部分材料在交易结束后才写成，仅用于核对概念。股票名称按本地代码表显示。')
}
function recovery(){
 const s=info(),a=s.rhythm,r=a.longest;
 html('durationFacts',tiles([['正收益周',a.positiveWeeks+' / '+a.weeks],['正收益月',a.positiveMonths+' / '+a.months],['最长连续亏损',a.longestLosingWeeks+' 周'],['最长未回到前高',(r?.weeks??0)+' 周']]));
 html('roles',tbl(['提名当时的相对强弱','信号','买入','已平仓','盈利笔数','周均贡献'],['self','peer'].map((k,i)=>{const v=s.roles[k];return [i?'同组其他股更强':'自己领涨或并列',v.signals,v.entries,v.closed,v.winning,ret(v.weekly)]})));
 text('under',(r?'按周末权益统计，最长一段自 '+r.peak+' 起，'+r.trough+' 触底，区间跌幅 '+pct(r.drawdown,2)+'，'+(r.recovered?r.recovered+' 回到前高。':'截至期末仍未恢复。'):'周末权益未出现低于此前高点的记录。')+'月份按每月最后一个周五划分。贡献按开仓时的信号分类，同行和随机对照也统一用原历史联动组。');
 html('errors',tbl(['新增买单过滤','跳过信号','周均收益','周均回撤','最大回撤'],s.drop.map((r,i)=>[db.changes[i],r.removed,ret(r.metrics[0]),pct(r.metrics[1]),pct(r.metrics[2],2)])))
}
function paired(j,k,f,type){
 const line=[[sym(j),k?f[6]-f[13]:null,f[6]],[sym(f[64]),k?f[72]:null,f[65]]];
 if(k&&f[74]>=0&&f[74]!==f[64])line.push([sym(f[74])+' · 上根最强',f[75],f[76]<-.5?null:f[76]]);
 const num=v=>v==null?'—':ret(v,2);
 const chart=tbl(['同刻对照','上一根涨幅','信号涨幅','本根变化'],line.map(([s,a,b])=>[s,num(a),num(b),a==null||b==null?'—':bp(b-a)]),0);
 const group=type===5?86:type===6?91:0;
 const note=group?'该对照组有 '+f[group]+' 只，最强为 '+sym(f[group+1])+'，涨幅 '+num(f[group+2])+'，组均 '+num(f[group+4])+'。':'';
 html('currentChart',chart+'<p>历史联动组中 '+f[67]+' / '+f[63]+' 只上涨，平均涨幅 '+num(f[66])+'，全市场平均 '+num(f[50])+'。当前最强股与候选的周前相似度 '+money(f[71],3)+'。'+note+'</p>')
}

function comparePeople(){
 const row=db.checkpoints[person()];
 html('checkpoint',tbl(['系统','选出的形态','前 104 周周均','后 52 周周均','后段周均回撤','后段最大回撤','逐季综合周均','全期事后最高'],db.checkpoints.map(({path:p,train:t,hold:h},i)=>{
  const k=db.names[i],m=db.models[k];
  return [db.people[i],db.entries[p[0]],ret(t[0]),ret(h[0]),pct(h[1]),pct(h[2],2),ret(m.balanced.stats.ret),ret(m.highest.stats.ret)]
 }),person()));
 const p=row.path;
 html('conclusion',`<b>${name()} · ${db.entries[p[0]]}</b>　从 ${db.timing[p[1]]} 开始，环境采用「${db.gates[p[2]]}」，选股排序采用「${db.ranks[p[11]]}」。目标仓位 ${p[6]}%，原定${db.sales[p[3]]} 卖出。${p[4]?'仅当'+db.conditions[p[4]].replace('。','')+'时续持。':'不续持。'}后段周均 ${ret(row.hold[0])}。<br>三套系统均未同时达到周均净收益 1.8% 和周均回撤不深于 −3% 的要求。全期最高值使用了事后信息。`)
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

const settingsTexts=['按昨日成交额排序，不用预测筛选。','按每条样本加权，两种次日卖点预估均值须为正。','按日期均分基础权重，两种次日卖点预估均值须为正。','先检查专属市场环境，两套预估的均值须为正。'];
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
  a.href=url;a.download='第35轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

const files={models:'全部账户',parameters:'各期参数',weekly:'每周表现',segments:'分段贡献',stress:'移除重算',scenarios:'成交假设',frontier:'冻结检验',walk:'季度训练',queue:'成交敏感性',pairs:'同刻换股'};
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
 if(+section(mode)<4)el('fixed').value=section(mode);people();overview();comparePeople();accounts();settings();risk();study();fixed();if(book.pairs[mode])el('basis').value=mode;pairTable();recovery();example();drawDetails();sync()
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
 html('basis',['g2m1','g2m2','g0m1','g0m2'].map(k=>option(k,db.modes[k])).join(''));el('basis').onchange=pairTable;
 await who(target,true);
 if('IntersectionObserver' in window){
  observer=new IntersectionObserver(entries=>{if(entries.some(v=>v.isIntersecting))details()},{rootMargin:'300px 0px'});
  observer.observe(el('day'))
 }else details()
}
start().catch(failed)
})();
