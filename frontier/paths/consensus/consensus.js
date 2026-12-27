'use strict';
(()=>{
const el=id=>document.getElementById(id),html=(id,x)=>{el(id).innerHTML=x},text=(id,x)=>{el(id).textContent=x};
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const money=(v,d=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}), pct=(v,n=3)=>(v>0?'+':'')+money(v*100,n)+'%',color=(v,t)=>`<span class="${v>0?'up':v<0?'down':''}">${t}</span>`,ret=(v,n=3)=>color(v,pct(v,n)),bp=x=>money(x*10000,1)+' 基点';
const tbl=(head,rows,active=-1)=>rows.length?`<table><thead><tr>${head.map(v=>'<th scope="col">'+v+'</th>').join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${i===active?'active':''}"><th scope="row">${r[0]}</th>${r.slice(1).map(c=>'<td>'+c+'</td>').join('')}</tr>`).join('')}</tbody></table>`:'<p>当前没有记录。</p>';
const tiles=rows=>rows.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('');
const option=(v,t)=>`<option value="${v}">${esc(t)}</option>`,options=obj=>Object.entries(obj).map(([v,t])=>option(v,t)).join('');
const params=new URLSearchParams(location.search),embed=!!window.consensus33;
async function read(key,asFile=false){
 let buf;
 if(embed){const content=window.consensus33[key];if(!content)throw Error(key);buf=Uint8Array.from(atob(content),z=>z.charCodeAt(0))}
 else {const res=await fetch('./'+key+(asFile?'.csv.gz':'.json.gz'));if(!res.ok)throw Error(res.status+' '+key);buf=new Uint8Array(await res.arrayBuffer())}
 const raw=buf[0]===31&&buf[1]===139?new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))):new Response(buf);
 return asFile?raw.blob():raw.json()
}
const ideas=['寻找前期强势股休整后的再突破，观察昨日封板股的反馈和当日成交承接。','从分歧后的修复中寻找机会，控制近期累计涨幅和当日追高幅度。','先看同行能否一起走强，再确认个股突破，过滤缺少板块支持的信号。'];
const early=['昨日成交至少 2 亿元，前板日五日涨幅超过 8%，现涨跌幅介于 −6% 与 +8.8%，累计量至少为昨日的 4%。','主板，昨收较前板收盘的涨幅低于 6%，近十日涨幅低于 60%，现涨跌幅在 −5.5% 至 +9.6% 之间。','主板，同业至少还有一只通过盘前初筛。其他同行平均涨幅超过市场，且至少一只涨幅达到 2%，本股涨跌幅介于 −5% 与 +4.5%。'];
const groups=['昨成交至少 2 亿元，近 5、10 或 20 日分别至少上涨 8%、14% 或 22% 之一，昨收距 20 日最高价回落不超过 16%。现涨跌幅 −6% 至 +10.5%，累计成交至少 2,000 万元。','主板，昨日触板或近 5 日封板，近 10 日涨幅低于 80%，距 20 日高点回落不超过 22%。现涨跌幅 −6.5% 至 +9.5%。','主板，近 5、10 或 20 日分别至少上涨 2.5%、4.5% 或 9% 之一，或近 10 日封板。距 20 日高点回落不超过 15%，现涨跌幅 −6% 至 +5.5%。至少五只其他同行，均涨幅领先市场、上涨占比至少 45%，至少一只涨幅达 2%。'];
const why=['按原计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','无有效收线，提交卖单'];
let db,book,id,mode='r0',day=0,week=155,scene=0,token=0;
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
const section=k=>String(db.kinds[k]),post=()=>db.kinds[mode]>=4;
const pass=(a,b)=>a>=.018&&b>=-.03;
function overview(){
 const a=info(),s=a.stats,g=a.ledger,b=model()[a.alt].stats;
 el('overview').classList.toggle('retrospective',post());
 text('title',name()+' · '+db.modes[mode].replace('原方案 · 不再过滤','原方案').replace('原方案 · 排除收复后再失守','排除收复后再失守'));
 text('caption',post()?'已用全期结果挑选参数，仅作事后对照。原系统保持不变。':ideas[person()]+' 历史模拟，原策略未变。');
 html('quick',[['r0','原方案'],['r1','排除再失守'],['r3','合并同源'],['r5','跨风格'],['r6','风格独有'],['w_all','逐季重选'],['d_balance','逐季调仓'],['p_all','事后固定']].map(([k,v])=>`<button data-mode="${k}" aria-pressed="${k===mode}">${v}</button>`).join(''));
 html('stats',tiles([['周均净收益',ret(s.ret)],['周均回撤',pct(s.dd)],['全程最大回撤',pct(s.mdd,2)],['剔除前三股后周均',ret(a.pressure.omit[2][0])]]));
 html('ledger',[['隔夜',g.overnight],['盘中',g.session],['交易摩擦',g.cost]].map(([label,n])=>`<span>${label}周均贡献<strong>${ret(n)}</strong></span>`).join('')+`<span>平仓 <strong>${s.count} 笔</strong></span><span>最差一周回撤 <strong>${pct(s.worst,2)}</strong></span>`);
 const fractions=[current().maxSize];
 const budget=fractions.length?'单笔目标仓位最高 '+Math.max(...fractions)+'%，周均回撤并非最大损失上限。':'';
 const intro=!a.flags.entries?'没有模拟买入，无法评价收益。':pass(s.ret,s.dd)?'历史全段达到两项数值目标，仍需跨期检验。':'历史全段未同时达到两项目标。';
 html('contrast','<b>'+intro+'</b> '+budget +(`与「${db.modes[a.alt]}」的周均差为 ${bp(s.ret-b.ret)}，按连续四周抽样的 95% 区间为 ${bp(a.ci[0])} 至 ${bp(a.ci[1])}，未校正重复筛选。实际权重超过目标 ${a.sizing.overTarget} 次，最多多出 ${money(a.sizing.maxOver*100,2)} 个百分点。`));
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

const count=xs=>xs.filter(Boolean).length;
const source=j=>j<297?'第 '+db.cat[j].n+' 轮 · '+esc(db.cat[j].label):db.cross[j-297];
const timing=p=>p[2]<0?'依原来源信号':db.times[p[9]]+' 起 · '+db.ranks[p[2]];
const when=(x,plan)=>x?db.sizes[x[3]]+'时 '+x[5]+'%，其余 '+x[4]+'%':plan[6]+'%';
const demand=p=>p[1]===19?db.special[person()]:p[1]===20?'以下条件不满足时才保留。'+db.special[person()]:db.explain[p[1]];
const fund=q=>q?when(q,null):'';
const marks=['同刻','近四根','近七根'];
function dayView(){
 const a=current(),v=a.daily[day],p=a.plan[day],[k,j,sale]=a.selected[day],[src,g,t,b,u,h,sz,limit,pause,earlyBar,key,filter]=p;
 const d=day+db.start,raw=a.members[day],skip=raw>=0&&j<0,row=book.facts[raw],choice=a.changes.filter(x=>x[0]<=day).at(-1)?.[1];
 el('date').value=day;el('prev').disabled=day===0;el('next').disabled=day===book.days.length-1;
 el('rejected').hidden=!a.members.some((n,i)=>n>=0&&a.selected[i][1]<0);
 let desc=skip?'追加条件未通过，跳过当天买入':db.states[v[5]];
 const saleRule=u?'若'+db.conditions[u].replace('。','')+'，延至下一观察点。最迟第 '+h+' 个交易日 14:30 提交卖单。':'按计划卖出，不续持。';
 let line=`<p><strong>${book.days[day]}　${name()}　${post()?'事后选参 · ':''}${desc}</strong></p><ol>`;
 html('noms','');html('currentChart','');
 if(row){
  const [e,f,members]=row,stock=e[2],at=e[1],n=e.slice(3,8),voters=e.slice(18,21),singles=count(n),peers=count(voters);
  const merged=Number(n.slice(0,3).some(Boolean))+count(n.slice(3));
  const env=['昨封板股较昨收 '+ret(f[15],2)+'，较今开 '+ret(f[16],2),'昨首板平均 '+ret(f[17],2)+'，连板平均 '+ret(f[18],2),'昨炸板股较今开 '+ret(f[19],2)+'，强于开盘占比 '+pc(f[13])][person()];
  line+=`<li><b>${db.times[at]}　${sym(stock)}</b>　${source(src)}，${timing(p)}。当时市场上涨占比 ${pc(f[11])}，${env}。</li>
  <li>五分钟收盘 ${money(f[0])} 元，累计均价 ${money(f[2],3)} 元，较昨收 ${ret(f[5],2)}。此前${f[7]?'已有':'未出现'}收复均价后再失守的记录。${demand(p)}</li>
  <li>${members.length} 条规则来自 ${singles} 轮研究，合并第 28 至 30 轮后剩 ${merged} 组。${voters.map((y,i)=>y?db.people[i]:'').filter(Boolean).join('、')}的模型同刻提名。${filter?'追加条件为「'+db.filters[filter]+'」，'+(skip?'未通过，当天不再递补。':'通过。'):''}</li>`;
  if(!skip){
   const buy=a.orders.find(o=>o[0]===d&&!o[3]);
   const actual=buy?'实际买入占成交前权益 '+pc(buy[5]*buy[6]/buy[14])+'。':'没有建立新仓。';
   line+=`<li>${choice?fund(choice)+'。':''}目标仓位 ${sz}%，下一根五分钟线才尝试买入。${actual}${buy?'初定'+db.sales[sale]+' 卖出。'+saleRule:''}</li>`
  }
  html('currentChart',`<div class="votes">${n.map((val,i)=>`<div class="${val?'on':''}"><small>第 ${28+i} 轮</small><b>${db.rounds[i]}</b><strong>${val}<small> / ${[62,60,58,65,52][i]}</small></strong><progress max="${[62,60,58,65,52][i]}" value="${val}" aria-label="${db.rounds[i]}提名比例"></progress></div>`).join('')}</div><details><summary>核对同刻 ${members.length} 条来源规则</summary><p>${members.map(source).join('　·　')}</p></details>`);
  html('noms',tbl(['同股时间窗',...db.rounds,'命中轮数'],marks.map((q,i)=>{let r=e.slice(3+i*5,8+i*5);return [q,...r,count(r)]})));
 }else line+=`<li>${sz?source(src)+'，'+timing(p)+'。'+demand(p)+' 当天没有符合本方案的信号。':'本季没有通过训练门槛的配置，暂停开仓。'} 既有持仓仍按开仓时的规则管理。</li>`;
 html('fact',line+'</ol>');
 const all=book.events[day];
 html('rest',tbl(['收线','股票','轮数','风格数','失守过','收盘','均价'],all.map(([t,j,...r])=>[db.times[t],sym(j),count(r.slice(0,5)),count(r.slice(5,8)),r[8]?'是':'否',money(r[9]),money(r[10],3)]),row?all.findIndex(q=>q[0]===row[0][1]&&q[1]===row[0][2]):-1));
 html('guide',`<p><b>理念与战略</b>　${ideas[person()]}本轮检查同一只股票是否还有其他来源支持，防止同源规则重复计数。</p>
 <p><b>突破模式 · 第 28 至 31 轮</b>　前 2 至 10 个交易日内有过封板，昨天未触板。五分钟阳线收过昨高、收价不低于分时均价，单根至少成交 300 万元，累计至少 1,200 万元。${early[person()]}</p>
 <p><b>回落与收复 · 第 32 轮</b>　检查均价、开盘、昨收的收复，或低点反弹、下跌修复等对照。${groups[person()]}</p>
 <p><b>择时与环境</b>　09:35 至 14:45 按五分钟收线检查。风格专属条件为${db.special[person()]}仅在选中对应过滤条件时强制检查。本日采用「${db.gates[g]}」，${db.filters[filter]}。</p>
 <p><b>买点与仓位</b>　${timing(p)}。每日最多尝试开一只新股，同时持仓不超过 ${limit} 只，周内回撤触及 ${money(pause/100,1)}% 后停止新买。下单量以信号价预估，实际权重会偏离目标。</p>
 <p><b>卖点</b>　${j>=0?db.sales[sale]+'。'+saleRule:'每笔持仓沿用原卖点和续持规则。'} 新仓按 T+1 模拟，受成交量或跌停限制时顺延。交割时间指五分钟区间起点。账户权益已扣模拟费用。</p>`);

 text('cash',`收盘权益 ${money(v[0])} 元　现金 ${money(v[1])} 元　持仓 ${v[3]} 只${v[4]?'　已停买':''}`)
 const fills=a.orders.filter(o=>o[0]===d);
 html('trades',fills.length?tbl(['时间','股票','方向','委托股数','成交股数','成交价','费用','成交后现金'],fills.map(o=>[stamp(o[0]*48+o[1]).slice(-5),sym(o[2]),o[3]?'卖出':'买入',money(o[4],0),money(o[5],0),money(o[6],3),money(o[7]),money(o[8])])):'<p>本日无模拟成交。</p>')
 html('holds',tbl(['收盘持仓','股数','市值'],[11,14,17].filter(i=>v[i]>=0).map(i=>[sym(v[i]),money(v[i+1],2),money(v[i+2])])))
 html('reviews',tbl(['股票','观察截止','原卖点','处理','新卖点'],a.reviews.filter(o=>o[0]===d).map(o=>[sym(o[2]),stamp(d*48+o[1],true),stamp(o[5]),why[o[14]],stamp(o[6])])))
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

const button=(k,title)=>`<button class="linkish" data-mode="${k}">${title||db.modes[k]} ↗</button>`;
function accounts(){
 const ids=Object.keys(model()).filter(k=>section(k)===el('scope').value);
 text('bounds',['沿用原方案的择股、动态仓位和退出时点。','合并前四轮候选，按首个可能时点、轮次数及轮内占比选股。目标 45%，次日 10:00 退出，仍封板可续持。','前半年沿用原方案，随后每季用之前最多 360 个交易日选一次参数。','前半年沿用原方案，之后每季选择信号来源、两档仓位和卖点。','全样本事后挑选固定仓位参数。分组可以重叠。','全样本事后挑选两档仓位及触发条件。'][Number(el('scope').value)]+' 账户连续结算，未平仓部分按收盘价格计入。');
 html('accounts',tbl(['账户','信号','买入','周均净收益','周均回撤','最大回撤','近 52 周','剔除前三股','15 情境最低'],ids.map(k=>{
  const a=model()[k],s=a.stats;
  return [button(k),a.flags.signals,a.flags.entries,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(s.lastRet),ret(a.pressure.omit[2][0]),ret(Math.min(...a.scenario.map(v=>v[0])))]
 }),ids.indexOf(mode)))
}
function settings(){
 const a=info(),c=current(),g=+section(mode),u=a.sizing;
 const rows=c.settings.map(({begin,plan:p},i)=>{
  const q=book.walk.find(r=>r.begin===begin),dyn=c.changes.find(v=>v[0]===begin)?.[1]||c.changes[0]?.[0]===0&&c.changes[0][1];
  const ref=g===0||(!q&&(g===2||g===3));
  return [book.days[begin],q&&(g===2||g===3)?q.trainEnd:g>3?'全期事后':'沿用既定规则',p[6]?source(p[0]):'本季暂停',db.gates[p[1]],db.filters[p[11]],timing(p),when(dyn,p),ref?'按提名调整':db.sales[p[3]],db.styles[p[4]]]
 });
 html('plan',tbl(['生效日','训练截至','来源','筛选','追加条件','观察和排序','目标仓位','计划卖点','续持'],rows)+`<p>按信号价估算报单股数。实际买入权重高于当笔目标 ${u.overTarget} 次，最多超出 ${money(100*u.maxOver,2)} 个百分点。周内停买拦下 ${u.stoppedSignals} 个信号。逐日页可查看每个信号的仓位和卖点。</p>`)
}
function fixed(){
 const letter=el('fixed').value==='0'?'r':'m',key=letter+'0',ref=model()[key];
 text('fixedText',(letter==='r'?'沿用原选股、原时点、原仓位与卖点。':'前四轮合并候选，最早时刻优先。目标仓位 45%，原定次日 10:00 卖出，封板时可续持。')+' 只决定是否保留原信号。跳过后不买替补，从相同初始资金重算后续持仓。');
 html('seven',tbl(['附加条件','保留信号','买入','周均净收益','相差基点','周均回撤','最大回撤','后 52 周'],db.filters.map((t,i)=>{
  const k=letter+i,a=model()[k],s=a.stats;
  return [button(k,t),a.flags.signals,a.flags.entries,a.flags.entries?ret(s.ret):'无开仓',i&&a.flags.entries?money(10000*(s.ret-ref.stats.ret),1):'—',pct(s.dd),pct(s.mdd,2),ret(s.lastRet)]
 }),mode[0]===letter?+mode[1]:-1));
 const b=model()[letter+1],c=model()[letter+3],v=b.ci;
 html('fixedRead',`合并第 28 至 30 轮为一组，再把第 31、32 轮各算一组。要求至少两组同刻提名会留下 ${c.flags.signals} 个信号。仅排除收复均价后再次失守的股票，周均差为 ${bp(b.stats.ret-ref.stats.ret)}，四周连续抽样区间为 ${bp(v[0])} 至 ${bp(v[1])}。${v[0]<0&&v[1]>0?'区间跨过零，改善仍不确定。':''}`)
}
function study(){
 const data=book.events.flat(),ord=r=>count(r.slice(2,7)),hits=data.filter(r=>r[6]&&ord(r)>1).length,all=data.filter(r=>ord(r)===5).length;
 html('dist',`<div class="votes">${[1,2,3,4,5].map(i=>{
  const n=data.filter(r=>ord(r)===i).length;
  return `<div class="on"><b>${i} 轮</b><strong>${ints(n)}</strong><progress max="${data.length}" value="${n}" aria-label="${i}轮提名占比"></progress><small>${money(n*100/data.length,2)}%</small></div>`
 }).join('')}</div>`);
 html('evidence',`${name()}模型共有 ${ints(data.length)} 个同股同刻事件。第 32 轮回落模型与前四轮任一突破模型同时提名的只有 <strong>${hits}</strong> 个，其中五轮齐选 ${all} 个。事件数包括没有成为账户首选的候选股，不能直接当成成交笔数。`);
 const records=[];
 book.events.forEach((rows,t)=>rows.forEach(r=>{if(r[6]&&ord(r)>1)records.push([`<button class="linkish" data-jump="${t}">${book.days[t]}　${db.times[r[0]]} ↗</button>`,sym(r[1]),...r.slice(2,7)])}));
 html('examples',tbl(['回看当日候选', '股票',...db.rounds],records));
 const a=book.static.front,b=book.static.full,dyn=book.dynamic.front,postDyn=book.dynamic.full;
 const pairs=o=>Object.entries(o.table).map(([k,v])=>[db.scope[k],v.hits,v.train,v.hold,k]);
 const plus=o=>[['条件调仓',o.hits,o.profit,{base:o.profit.hold},'dyn']];
 html('paths',tbl(['搜索范围','前段达标','前段周均','冻结后周均','后段周均回撤','后段最大回撤','后段清仓'],[...pairs(a),...plus(dyn)].map(([title,n,r,h])=>[title,n,ret(r.base[0]),ret(h.base[0]),pct(h.base[1]),pct(h.base[2],2),h.base[3]])));
 html('holdNote',`前 104 周，固定仓位达标 ${a.table.all.hits} 组，调仓达标 ${dyn.hits} 组。冻结参数后，分别还有 ${a.summary.hold} 组和 ${dyn.summary.hold} 组在后 52 周同时达标。表格每行只展示该范围前段收益最高的合格配置。不同范围会重叠。`);
 html('full',tbl(['回看全部 156 周','符合笔数和回撤','达标数','周均净收益','周均回撤','最大回撤','去前三股','15 情境最低'],[...pairs(b),...plus(postDyn)].map(([title,n,r,z,k])=>[button(k==='dyn'?'df_profit':'p_'+k,title),ints(k==='dyn'?postDyn.eligible:b.table[k].eligible),n,ret(r.base[0]),pct(r.base[1]),pct(r.base[2],2),ret(r.omit[2][0]),ret(Math.min(...r.stress.map(t=>t[0]))) ])))
}


function tilt(){
 const rows=db.tilt[id],x=rows[2];
 const tag=r=>r.change?r.title+' '+(r.change>0?'+':'')+r.change+' 个百分点':r.title;
 html('adjust',tbl(['触发条件和调整幅度','调整信号数','周均净收益','周均回撤','全程最大回撤','近 52 周','剔除前三股'],rows.map(r=>[tag(r),r.signals,ret(r.base[0]),pct(r.base[1]),pct(r.base[2],2),ret(r.base[6]),ret(r.omit)]),2));
 html('match',`<strong>${name()} · 加仓时点的作用</strong>　合并前三轮后，如果至少两组同选就加仓，周均净收益为 ${ret(x.base[0])}。在相同季度、相同原仓位的信号中随机挑选同样数量加仓，500 次回放的中位数为 ${ret(x.placebo[1])}。本次按提名加仓比随机中位数${x.base[0]<x.placebo[1]?'低':'高'} ${bp(Math.abs(x.base[0]-x.placebo[1]))}。`);
 html('shuffle',tbl(['仓位改变','实际规则周均','随机下界','随机中位','随机上界'],rows.filter(r=>r.placebo).map(r=>[tag(r),ret(r.base[0]),...r.placebo.map(n=>ret(n))]),0))
}

async function download(k,button){
 button.disabled=true;text('message','正在生成文件…');
 try{
  const file=await read(k,true),url=URL.createObjectURL(file),a=document.createElement('a');
  a.href=url;a.download='第33轮-'+files[k]+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),15000);text('message','已生成「'+files[k]+'」')
 }catch(e){text('message','文件暂时无法读取，请重试。')}
 finally{button.disabled=false}
}

const files={models:'全部账户',parameters:'各期参数',signals:'入场指标明细',daily:'逐日决策',fills:'模拟交割',reviews:'卖点复核',weekly:'每周表现',segments:'分段贡献',stress:'移除重算',scenarios:'成交假设',frontier:'冻结检验',walk:'季度训练',events:'同刻提名',sizing:'仓位调整'};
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
 if(+section(mode)<2)el('fixed').value=section(mode);people();overview();accounts();settings();risk();study();tilt();fixed();drawDetails();sync()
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
  if(b.id==='more')details();if(data.id)who(data.id);
  if(data.mode){show(data.mode);if(!b.closest('#quick'))el('overview').scrollIntoView()}
  if(data.jump!==undefined){change(Number(data.jump));if(b.closest('#examples'))el('rest').parentElement.open=true;el('day').scrollIntoView();details()}
  if(data.file)download(data.file,b)
 });
 window.addEventListener('resize',()=>{if(book){chart();}});
 html('fixed',options(areas.slice(0,2)));el('fixed').onchange=fixed;
 el('rejected').onclick=()=>next(t=>current().members[t]>=0&&current().selected[t][1]<0);
 await who(target,true);
 if('IntersectionObserver' in window){
  observer=new IntersectionObserver(entries=>{if(entries.some(v=>v.isIntersecting))details()},{rootMargin:'300px 0px'});
  observer.observe(el('day'))
 }else details()
}
start().catch(failed)
})();
