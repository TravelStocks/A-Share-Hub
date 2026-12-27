'use strict';
(()=>{
const $=s=>document.getElementById(s), esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const query=new URLSearchParams(location.search),offline=!!window.embedded26,phone=matchMedia('(max-width:660px)');
const pct=(x,d=3)=>(x>0?'+':'')+(100*x).toFixed(d)+'%', num=(x,d=2)=>Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d});
const cash=x=>(x>0?'+':'')+num(x),color=(x,txt)=>`<span class="${x>0?'pos':x<0?'neg':''}">${txt}</span>`,ret=x=>color(x,pct(x)),money=x=>color(x,cash(x));
const bp=x=>(x*10000).toFixed(2)+' 基点',arr=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)),max=Math.max,min=Math.min;
const option=(x,i)=>`<option value="${i}">${esc(x)}</option>`,options=obj=>Object.entries(obj).map(([t,n])=>option(n,t)).join('');
const table=(cols,rows,active=-1)=>rows.length?'<table><thead><tr>'+cols.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+rows.map((r,i)=>`<tr class="${i===active?'active':''}">${r.map((x,j)=>j?'<td>'+x+'</td>':'<th scope="row">'+x+'</th>').join('')}</tr>`).join('')+'</tbody></table>':'<p>本次选择没有对应记录。</p>';
const tiles=rows=>rows.map(([t,n])=>`<div><span>${t}</span><strong>${n}</strong></div>`).join('');
const read=async key=>{
 let bytes;
 if(offline){bytes=Uint8Array.from(atob(window.embedded26[key]),x=>x.charCodeAt(0))}
 else {const r=await fetch('./'+key+'.json.gz');if(!r.ok)throw Error(key+' '+r.status);bytes=new Uint8Array(await r.arrayBuffer())}
 if(bytes[0]===31&&bytes[1]===139)return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
 return JSON.parse(new TextDecoder().decode(bytes))
};
let data,frozen,paired,uncertainty,book,user,mode,day,matched,week=155,ready=false,loadId=0;
const cache=new Map(), person=()=>data.names.indexOf(user), name=()=>data.people[person()], account=(tag=mode)=>book.accounts[tag],summary=(tag=mode)=>data.models[user][tag];
const symbol=j=>{const a=book.symbols[j];return a?esc(a[1]+' '+a[0]):'—'};
const saleName=c=>c===3?data.special[person()]:data.climates[c];
const stamp=k=>{const v=570+k*5+(k>=24?90:0);return String(Math.floor(v/60)).padStart(2,'0')+':'+String(v%60).padStart(2,'0')};
const when=t=>{const s=book.days[Math.floor(t/48)-data.start];return s?s+' '+stamp(t%48):'样本期后'};
const ideas=['从有成交承接的前期强势股中，找休整后再度走强的机会。','观察主板涨停股经过分歧后的修复，限制近期涨幅和追高幅度。','只在同行同步走强时确认突破，观察个股是否还有跟随者。'];
const official=['按计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','行情缺失，提交卖单'];
function sync(section){
 if(offline)return;
 const q=new URLSearchParams({id:user,mode,date:book.days[day],rule:String(matched)});
 history.replaceState(null,'','?'+q+(section||location.hash))
}
function nav(){
 $('mode').value=mode;$('match').value=matched;
 $('dates').value=day;
 $('prev').href=(offline?'https://travelstocks.github.io/A-Share-Hub/frontier/paths/':'../')+'break/?id='+user;
 $('people').innerHTML=data.names.map((id,i)=>{
  const v=data.models[id][mode].stats;
  return `<button data-id="${id}" aria-pressed="${user===id}"><span><b>${data.people[i]}</b><br><small><span>周均回撤 </span>${pct(v.dd,2)}</small></span><span><strong>${ret(v.ret)}</strong><br><small>周均净收益</small></span></button>`
 }).join('');
 document.title=name()+' · 卖点与续持';
}
function curve(){
 const data0=summary('r0'),v=summary(),stats=v.stats;
 $('title').textContent=name()+' · '+data.modes[mode];
 const fixed=mode.startsWith('r')&&mode!=='robust';
 $('why').textContent=(fixed?data.conditions[Number(mode.slice(1))]+' 新开仓按过去 13 周的风险调节。':book.quarters[mode]?'每个季度只用此前数据确定规则，季度之间不清空持仓。':'此处在全期结果中筛选，存在事后偏差。')+' 周均净收益与回撤'+(stats.ret>=.018&&stats.dd>=-.03?'同时达标。':'未同时达标。');
 $('nums').innerHTML=tiles([['累计净收益',ret(stats.total)],['全程最大回撤',pct(stats.mdd,2)],['末 52 周周均净收益',ret(stats.lastRet)],['清仓 / 周回撤超 3%',stats.count+' 笔 / '+stats.breaches+' 周']]);
 const mobile=phone.matches,W=mobile?390:1020,H=mobile?230:238,L=44,R=W-12,B=H-28;
 const values=[data0,v].map(s=>{let n=1;return [1,...s.weekly.map(([x])=>n*=1+x)]});
 const lo=min(...values.flat()),hi=max(...values.flat()),gap=hi-lo||1;
 const X=i=>L+(R-L)*i/156,Y=x=>10+(B-10)*(hi-x)/gap;
 let html=arr(5,i=>{const v=lo+gap*i/4;return `<line class="grid" x1="${L}" x2="${R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="0" y="${Y(v)+4}">${v.toFixed(2)}</text>`}).join('');
 for(let i of [0,52,104,156])html+=`<text text-anchor="${i===156?'end':'start'}" x="${X(i)}" y="${H-7}">${['2024','2025','2026','期末'][i/52]}</text>`;
 html+=values.map((a,i)=>`<polyline fill="none" class="${i?'pick':'base'}" points="${a.map((n,k)=>X(k)+','+Y(n)).join(' ')}"/>`).join('');
 html+=`<line class="pointer" x1="${X(week+1)}" x2="${X(week+1)}" y1="6" y2="${B}"/><circle class="dot" cx="${X(week+1)}" cy="${Y(values[1][week+1])}" r="4.5"/>`;
 $('curve').innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="156 周末净值，初始十万元计为一">${html}</svg>`;
 $('curve').onclick=e=>{const b=$('curve').getBoundingClientRect();week=min(155,max(0,Math.round(((e.clientX-b.left)*W/b.width-L)/(R-L)*156)-1));curve()};
 $('week').value=week;
 $('weekRead').innerHTML=`${data.fridays[week]} 当周　净值 <b>${values[1][week+1].toFixed(4)}</b>　周收益 ${ret(v.weekly[week][0])}　周内回撤 ${pct(v.weekly[week][1])}　原计划同期收益 ${ret(data0.weekly[week][0])}`;
}
function dayView(){
 const a=account(),v=a.daily[day],i=data.start+day,signal=a.signals[day],p=a.plan[day],date=book.days[day];
 const [tm,r,c,b,rule,h,size,cap,stop]=p;
 const [n,pass,hits,k,breadth,mean,above,breakout,j,age,score,e,yHigh,close,move,vwap,ind,group,amount,vol]=signal;
 const open=signal.length>8;
 const ord=a.orders.filter(o=>o[0]===i),rev=a.reviews.filter(o=>o[0]===i);
 $('dates').value=day;$('older').disabled=day===0;$('newer').disabled=day===book.days.length-1;
 $('nextSkip').disabled=!a.flags.missed.length;
 $('nextReview').disabled=!a.flags.kept;
 $('nextOpen').disabled=!a.flags.entries;
 const positions=[11,14,17].filter(z=>v[z]>=0).map(z=>symbol(v[z])+' '+num(v[z+1],2)+' 股');
 $('today').innerHTML=`<h3>${date}　${open?symbol(j)+' · '+data.times[k]+' · ':''}${data.states[v[5]]}</h3><p>收盘权益 ${num(v[0])} 元　现金 ${num(v[1])} 元　周内已发生回撤 ${pct(v[2])}　${v[4]?'已暂停本周新开仓':''}</p><p>收盘持仓　${positions.length?positions.join('　/　'):'空仓'}</p>`;
 $('story').innerHTML=rev.length?rev.map(q=>{
  const [d,bar,t,buy,rule,orig,dest,price,cost,level,avg,peak,lmt,w,reason]=q;
  return `<h3>${symbol(t)} · ${bar===47?'15:00':stamp(bar+1)}　${official[reason]}</h3><p>${book.days[buy-data.start]} 买入，执行「${data.styles[rule]}」。${data.conditions[rule]}原定 ${when(orig)}。${reason===1?'下次计划 '+when(dest)+'。':'挂单后如受限或成交不足，余量继续排队。'}</p><p>收线 ${num(price)} 元 · 持仓成本 ${num(cost,3)} 元 · 浮动收益 ${ret(price/cost-1)} · 均价 ${num(avg,3)} 元 · 突破位 ${num(level)} 元 · 观察期高点 ${num(peak)} 元 · 涨停价 ${num(lmt)} 元 · 市场上涨占比 ${pct(w,1).replace('+','')}${bar===47?'（14:45）':''}</p>`
 }).join(''):'<p>今天没有到达需要重新判断的卖点。买入当天收盘可决定下一交易日的开盘计划。</p>';
 $('trades').innerHTML=ord.length?table(['股票','成交时段起点','操作','股数','均价','费用及滑点','成交后现金','买入日','计划卖出'],ord.map(o=>[symbol(o[2]),stamp(o[1]),o[3]?(o[9]===2?'清仓':'部分卖出'):'买入',num(o[5],2),num(o[6],3),num(o[7]),num(o[8]),book.days[o[10]-data.start],when(o[11])])):'<p>当日没有模拟成交。</p>';
 const logic=[
 ['理念与战略',ideas[person()]],['模式','在前 2 至 10 个交易日收盘涨停、昨日未触板的股票里，找五分钟收阳、站上昨高且不低于当日成交均价的个股。'],
 ['环境判断',size?saleName(c)+'。检查 '+n+' 次，通过 '+pass+' 次。'+(k>=0?data.times[k]+' 上涨占比 '+pct(breadth,1).replace('+','')+'，市场均涨跌 '+pct(mean,2)+'，突破昨高占比 '+pct(breakout,1).replace('+','')+'。':''):'本季没有合格方案。'],
 ['择时',size?data.timing[tm]+'。环境通过后有候选的时点共 '+hits+' 个，首次净分为正时结束当天扫描。':'本季不再寻找开仓。'],
 ['择股',['昨日成交不低于 2 亿，板日五日涨幅高于 8%，当前涨跌幅在 −6% 至 +8.8% 之间，累计量至少为昨日的 4%。','主板，昨收相对前期涨停价的涨幅低于 6%，昨日十日涨幅低于 60%，当前涨跌幅在 −5.5% 至 +9.6% 之间。','主板，同业至少还有一只通过初筛。其他同行均涨幅领先市场且有一只涨幅至少 2%，本股涨跌幅在 −5% 至 +4.5% 之间。'][person()]+' 两个模型的净分按 36% 和 64% 混合，扣除 '+data.methods[r]+' 倍分差绝对值后加市场项。'+(open?'净分 '+pct(score)+'，同行均涨跌 '+pct(ind,2)+'。':'')],
 ['买点与仓位',open?`${data.times[k]} 收线 ${num(close)} 元，昨高 ${num(yHigh)} 元，较均价 ${pct(vwap,2)}。下一时段 ${stamp(k+1)} 尝试，开价偏差限制 1%。单笔预算上限 ${size}%，最多 ${cap} 只。实际状态为${data.states[v[5]]}。`:`单笔预算上限 ${size}%，周内回撤达 ${(stop/100).toFixed(2)}% 后暂停新买。今天未发出新买单。`],
 ['卖点',`${data.sales[b]}${open?'，本笔原计划为'+data.sales[e]:''}。${data.conditions[rule]}${rule?'最多续至买入后第 '+h+' 个交易日 14:30。':''} 计划与实际成交分开记录。跨日持仓按原买入日规则判断。`]
 ];
 $('logic').innerHTML=logic.map(([t,x])=>`<div><b>${t}</b>${x}</div>`).join('');
 sync()
}

function jump(d){day=d;dayView();sync('#day');$('day').scrollIntoView()}
function next(list){if(!list.length)return; jump(list.find(i=>i>day)??list[0])}
function match(){
 const m=paired.models[user],v=m.rules[matched],a=account('r'+matched),t=uncertainty.models[user][matched],range=t.ranges[1],f=a.flags;
 $('match').value=matched;
 $('concentration').innerHTML=tiles([['改变卖出 / 买入总数',v.changed+' / '+v.count],['增加 / 减少净收益',v.gains+' / '+v.losses],['合计净差额（元）',money(v.total)],['去掉最佳 5 笔（元）',money(t.drop5)]]);
 $('influence').innerHTML=`${data.conditions[matched]} 每笔平均净差为买入金额的 ${v.meanBp.toFixed(2)} 个基点。连续账户的周均收益差为 ${bp(t.delta)}。按相同 13 周区间成对重抽 10,000 次，中间 95% 的差值落在 ${bp(range[0])} 至 ${bp(range[1])} 之间。重抽结果仅用于检查历史波动。`;
 const method=$('sort').value;
 let ordered=v.rows.map((q,i)=>i);
 if(method!=='all')ordered=ordered.filter(i=>v.rows[i][11]).sort((i,j)=>(method==='best'?1:-1)*(v.rows[j][7]-v.rows[i][7]));
 $('pairs').innerHTML=table(['买入日','证券','原末次卖出','新末次卖出','原净损益','新净损益','净差额（元）','续持次数'],ordered.map(i=>{
  const b=m.buys[i],u=m.rules[0].rows[i],x=v.rows[i];
  return [`<button class="aslink" data-day="${book.days.indexOf(b.date)}">${b.date}</button>`,esc(b.name+' '+b.code),u[4]?'未平':u[2],x[4]?'未平':x[2],money(u[6]),money(x[6]),money(x[7]),x[10]]
 }));
 $('pairs').scrollTop=0;
 $('pairNote').textContent='点击买入日可查看原计划账户的成交依据。排序时只显示实际卖出结果有变化的交易。';
 $('forks').textContent=`「${data.styles[matched]}」实际开仓 ${f.entries} 次，较原计划少买 ${f.missed.length} 天，另有 ${f.extra.length} 天新增买入。这里的差异也包括周内暂停、整手数量与可用现金变化。`;
 const missing=[...f.missed,...f.extra].sort((a,b)=>a-b);
 $('lost').innerHTML=missing.length?table(['日期','当日首选','原计划','续持账户','续持账户当日可用现金¹'],missing.map(d=>[`<button class="aslink" data-day="${d}">${book.days[d]}</button>`,symbol(a.signals[d][8]),data.states[account('r0').daily[d][5]],data.states[a.daily[d][5]],num(a.daily[d][10])]))+'<p>¹ 尝试买入之前的现金。点击日期切换到对应续持方案。</p>':'<p>两个账户在相同日期开仓，成交股数仍可能不同。</p>';
 sync()
}
function planText(p){
 const [t,r,c,b,k,h,x,y,z]=p;
 if(!x)return '暂停开仓';
 return `${data.timing[t]}，模型分差扣 ${data.methods[r]} 倍，${saleName(c)}。${data.sales[b]}，${data.styles[k]}${k?'，最多到第 '+h+' 个交易日':''}。单笔 ${x<0?'动态调整':x+'%'}，最多持有 ${y} 只，周内回撤达 ${(z/100).toFixed(1)}% 停买。`
}
function test(){
 const v=summary(),acc=account();
 $('stressHead').textContent=data.modes[mode];
 $('stress').innerHTML=table(['情境','周均净收益','周均回撤','最大回撤','末 52 周周均','末 52 周回撤均值','清仓数','全期达标'],v.scenario.map(([r,dd,x,all,n,w,lr,ld],i)=>[data.scenes[i],ret(r),pct(dd),pct(x,2),ret(lr),pct(ld),n,r>=.018&&dd>=-.03?'是':'否']));
 const tags=Object.keys(data.modes);
 $('all').innerHTML=table(['方案','周均净收益','周均回撤','全程最大回撤','12 种情境最低周均','清仓数','末 52 周周均'],tags.map(t=>{
  const a=summary(t),s=a.stats;
  return [`<button class="aslink" data-mode="${t}">${data.modes[t]}</button>`,ret(s.ret),pct(s.dd),pct(s.mdd,2),ret(min(...a.scenario.map(v=>v[0]))),s.count,ret(s.lastRet)]
 }),tags.indexOf(mode));
 const q=book.quarters[mode]?mode:'walk';
 $('quarter').innerHTML='<p>'+data.modes[q]+'</p>'+table(['生效日期','训练起止','合格 / 测试','续持条件','期限','预算'],book.quarters[q].map(a=>[a.start,a.first+' — '+a.last,a.valid+' / '+a.tested,a.plan[6]?data.styles[a.plan[4]]:'停买',a.plan[4]?a.plan[5]+' 日':'—',a.plan[6]<0?'动态':a.plan[6]+'%']))
}
function freeze(){
 const exp=frozen.models[user],select=$('pick').value,q=exp.leaders[select],train=q.train[0],z=book.post;
 $('freezeHead').textContent=`${name()}全期事后检查 ${num(z.base+z.refine,0)} 组，至少清仓 72 笔、周均回撤合格的最高周均收益为 ${pct(z.highest.train[0][0])}。以下仅用前段选出参数，后 52 周由新账户验证。`;
 $('choice').textContent=planText(q.plan)+` 前段周均净收益 ${pct(train[0])}，周均回撤 ${pct(train[1])}。`;
 $('hold').innerHTML=table(['后段仓位方案','周均净收益','周均回撤','最大回撤','累计净收益','清仓笔数','达标'],q.variants.map((v,i)=>{
  const [r,dd,x,all,n]=v.metrics[0];return [frozen.methods[i],ret(r),pct(dd),pct(x,2),ret(all),n,r>=.018&&dd>=-.03?'是':'否']
 }));
 $('group').innerHTML=exp.all.length?`<h3>前段达标的 ${exp.all.length} 组参数，后段还有多少达标？</h3><p>按前段基准成交达标的参数全部保留，相近方案可能产生相同交易。表中盈利与回撤两列分别统计。</p><div class="scroll" tabindex="0">${table(['仓位方案','净盈利','回撤合格','两目标都达标','周均收益中位数'],exp.counts.map((z,i)=>[frozen.methods[i],z.positive,z.ddOK,z.hits,ret(z.median)]))}</div>`:'<p>本系统首段搜索无同时达标的参数。</p>';
}
function show(){
 nav();curve();dayView();match();test();freeze()
}
function choose(tag,d=day){
 mode=tag;day=d;
 if(/^r\d+$/.test(tag))matched=+tag.slice(1);
 show()
}
function error(e){
 $('status').textContent='资料读取失败，请刷新重试。'+e.message;$('status').hidden=false;console.error(e)
}
async function who(id,initial=false){
 const nextId=++loadId;
 $('status').textContent='正在读取 '+data.people[data.names.indexOf(id)]+' 的模拟交割与持仓记录…';$('status').hidden=false;
 if(!cache.has(id))cache.set(id,read(id));
 const pack=await cache.get(id);
 if(loadId!==nextId)return;
 book=pack;user=id;document.documentElement.dataset.who=id;
 if(initial){
  $('dates').innerHTML=options(book.days);
  day=book.days.indexOf(query.get('date'));
  if(day<0){
   const changes=account().reviews.filter(q=>q[14]===1);
   day=changes.length?changes.at(-1)[0]-data.start:book.days.length-1
  }
 }
 $('status').hidden=true;$('body').hidden=false;ready=true;show();
 if(initial&&/^#(day|trend|matched|test|freeze|files)$/.test(location.hash))$(location.hash.slice(1)).scrollIntoView()
}
async function main(){
 [data,paired,frozen,uncertainty]=await Promise.all(['summary','matched','freeze','uncertainty'].map(read));
 mode=Object.hasOwn(data.modes,query.get('mode'))?query.get('mode'):'r1';
 const fixed=/^r\d+$/.test(mode)?+mode.slice(1):1,rule=Number(query.get('rule'));
 matched=query.has('rule')&&Number.isInteger(rule)&&rule>=0&&rule<data.styles.length?rule:fixed;
 $('mode').innerHTML=options(data.modes);$('match').innerHTML=options(data.styles);
 $('mode').onchange=e=>choose(e.target.value);
 $('people').onclick=e=>{const id=e.target.closest('button')?.dataset.id;if(id)who(id).catch(error)};
 $('all').onclick=e=>{const t=e.target.closest('button')?.dataset.mode;if(t){choose(t);sync('#trend');$('trend').scrollIntoView()}};
 $('week').oninput=e=>{week=+e.target.value;curve()};
 $('older').onclick=()=>jump(day-1);$('newer').onclick=()=>jump(day+1);
 $('latest').onclick=()=>jump(722);$('dates').onchange=e=>jump(+e.target.value);
 $('nextReview').onclick=()=>next(account().reviews.filter(q=>q[14]===1).map(q=>q[0]-data.start));
 $('nextOpen').onclick=()=>next(account().orders.filter(q=>!q[3]).map(q=>q[0]-data.start));
 $('nextSkip').onclick=()=>next(account().flags.missed);
 $('match').onchange=e=>{matched=+e.target.value;match()};
 $('sort').onchange=match;$('pick').onchange=freeze;
 for(const key of ['pairs','lost'])$(key).onclick=e=>{
  const d=e.target.closest('button')?.dataset.day;if(d===undefined)return;
  const keep=matched;choose(key==='pairs'?'r0':'r'+matched,+d);matched=keep;match();sync('#day');$('day').scrollIntoView()
 };
 phone.addEventListener('change',()=>{if(ready)curve()});
 if(offline){
  $('downloads').innerHTML='<p>当前为离线版，全部账户与逐日模拟数据已内嵌。<a href="https://travelstocks.github.io/A-Share-Hub/frontier/paths/renew/#files">在线下载表格 ↗</a></p>';
  for(const a of document.querySelectorAll('header a'))a.href='https://travelstocks.github.io/A-Share-Hub/'+(a.classList.contains('brand')?'#masters':'frontier/')
 }else $('downloads').innerHTML=Object.entries({scenarios:'12 种成交情境',weekly:'逐周表现',daily:'逐日选股',fills:'模拟交割单',reviews:'续持记录',matched:'同笔对照',concentration:'收益集中度',freeze:'前后检验'}).map(([k,v])=>`<a download href="./${k}.csv">${v} CSV ↓</a>`).join('')+'<a download href="./audit.json">独立核对 JSON ↓</a>';
 await who(data.names.includes(query.get('id'))?query.get('id'):data.names[0],true)
}
main().catch(error)
})();
