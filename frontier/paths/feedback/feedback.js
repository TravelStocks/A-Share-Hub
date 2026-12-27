'use strict';
(()=>{
const $=s=>document.getElementById(s), esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const query=new URLSearchParams(location.search),offline=!!window.embedded27,phone=matchMedia('(max-width:660px)');
const pct=(x,d=3)=>(x>0?'+':'')+(100*x).toFixed(d)+'%', num=(x,d=2)=>Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d});
const cash=x=>(x>0?'+':'')+num(x),color=(x,txt)=>`<span class="${x>0?'pos':x<0?'neg':''}">${txt}</span>`,ret=x=>color(x,pct(x)),money=x=>color(x,cash(x));
const bp=x=>(x*10000).toFixed(2)+' 基点',arr=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)),max=Math.max,min=Math.min;
const option=(x,i)=>`<option value="${i}">${esc(x)}</option>`,options=obj=>Object.entries(obj).map(([t,n])=>option(n,t)).join('');
const table=(cols,rows,active=-1)=>rows.length?'<table><thead><tr>'+cols.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+rows.map((r,i)=>`<tr class="${i===active?'active':''}">${r.map((x,j)=>j?'<td>'+x+'</td>':'<th scope="row">'+x+'</th>').join('')}</tr>`).join('')+'</tbody></table>':'<p>本次选择没有对应记录。</p>';
const tiles=rows=>rows.map(([t,n])=>`<div><span>${t}</span><strong>${n}</strong></div>`).join('');
const read=async key=>{
 let bytes;
 if(offline){bytes=Uint8Array.from(atob(window.embedded27[key]),x=>x.charCodeAt(0))}
 else {const r=await fetch('./'+key+'.json.gz');if(!r.ok)throw Error(key+' '+r.status);bytes=new Uint8Array(await r.arrayBuffer())}
 if(bytes[0]===31&&bytes[1]===139)return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
 return JSON.parse(new TextDecoder().decode(bytes))
};
let data,probe,comp,env,impact,book,user,mode,day,matched,slot=0,week=155,ready=false,loadId=0;
const cache=new Map(), person=()=>data.names.indexOf(user), name=()=>data.people[person()], account=(tag=mode)=>book.accounts[tag],summary=(tag=mode)=>data.models[user][tag];
const symbol=j=>{const a=book.symbols[j];return a?esc(a[1]+' '+a[0]):'—'};
const saleName=c=>data.climates[c];
const stamp=k=>{const v=570+k*5+(k>=24?90:0);return String(Math.floor(v/60)).padStart(2,'0')+':'+String(v%60).padStart(2,'0')};
const when=t=>{const s=book.days[Math.floor(t/48)-data.start];return s?s+' '+stamp(t%48):'样本期后'};
const ideas=['从有成交承接的前期强势股中，找休整后再度走强的机会。','观察主板涨停股经过分歧后的修复，限制近期涨幅和追高幅度。','只在同行同步走强时确认突破，观察个股是否还有跟随者。'];
const official=['按计划卖出','满足条件，续持','条件未达，卖出','到达期限，卖出','行情缺失，提交卖单'];
function sync(section){
 if(offline)return;
 const q=new URLSearchParams({id:user,mode,date:book.days[day],rule:String(matched),at:String(slot)});
 history.replaceState(null,'','?'+q+(section||location.hash))
}
function nav(){
 $('mode').value=mode;$('match').value=matched;
 $('dates').value=day;
 $('prev').href=(offline?'https://travelstocks.github.io/A-Share-Hub/frontier/paths/':'../')+'renew/?id='+user;
 $('people').innerHTML=data.names.map((id,i)=>{
  const v=data.models[id][mode].stats;
  return `<button data-id="${id}" aria-pressed="${user===id}"><span><b>${data.people[i]}</b><br><small><span>周均回撤 </span>${pct(v.dd,2)}</small></span><span><strong>${ret(v.ret)}</strong><br><small>周均净收益</small></span></button>`
 }).join('');
 document.title=name()+' · 短线环境与入场时机';
}
function curve(){
 const data0=summary('f0'),v=summary(),stats=v.stats;
 $('title').textContent=name()+' · '+data.modes[mode];
 const fixed=/^f\d+$|^reduce|^drop/.test(mode);
 const tag=fixed?explain(account().plan[day][2]):book.quarters[mode]?'只使用此前数据确定本季度的交易条件，现金和持仓跨季度连续。':'全期事后筛选或追加研究，已看过本区间结果。请同时检查最大回撤和后 52 周。';
 $('why').textContent=tag+' '+(stats.ret>=.018&&stats.dd>=-.03?'基准历史数字同时达到 1.8% 和 −3% 的目标，不能推断未来表现。':'周均收益与回撤未同时达到目标。');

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
 $('weekRead').innerHTML=`${data.fridays[week]} 当周　净值 <b>${values[1][week+1].toFixed(4)}</b>　周收益 ${ret(v.weekly[week][0])}　周内回撤 ${pct(v.weekly[week][1])}　上轮同期收益 ${ret(data0.weekly[week][0])}`;
}
function dayView(){
 const a=account(),v=a.daily[day],i=data.start+day,signal=a.signals[day],p=a.plan[day],date=book.days[day];
 const [tm,r,c,b,rule,h,size,cap,stop]=p;
 const [n,pass,hits,k,breadth,mean,above,breakout,j,age,score,e,yHigh,close,move,vwap,ind,group,amount,vol]=signal;
 const open=signal.length>8;
 slot=k>=0?k:0;marketView();
 const ord=a.orders.filter(o=>o[0]===i),rev=a.reviews.filter(o=>o[0]===i);
 $('dates').value=day;$('older').disabled=day===0;$('newer').disabled=day===book.days.length-1;
 $('nextSkip').disabled=!a.flags.missed.length;
 $('nextReview').disabled=!a.flags.kept;
 $('nextOpen').disabled=!a.flags.entries;
 const positions=[11,14,17].filter(z=>v[z]>=0).map(z=>symbol(v[z])+' '+num(v[z+1],2)+' 股');
 $('today').innerHTML=`<h3>${date}　${open?symbol(j)+' · '+data.times[k]+' · ':''}${decision(day)}</h3><p>收盘权益 ${num(v[0])} 元　现金 ${num(v[1])} 元　周内已发生回撤 ${pct(v[2])}　${v[4]?'已暂停本周新开仓':''}</p><p>收盘持仓　${positions.length?positions.join('　/　'):'空仓'}</p>`;
 $('story').innerHTML=rev.length?rev.map(q=>{
  const [d,bar,t,buy,rule,orig,dest,price,cost,level,avg,peak,lmt,w,reason]=q;
  return `<h3>${symbol(t)} · ${bar===47?'15:00':stamp(bar+1)}　${official[reason]}</h3><p>${book.days[buy-data.start]} 买入，执行「${data.styles[rule]}」。${data.conditions[rule]}原定 ${when(orig)}。${reason===1?'下次计划 '+when(dest)+'。':'挂单后如受限或成交不足，余量继续排队。'}</p><p>收线 ${num(price)} 元 · 持仓成本 ${num(cost,3)} 元 · 浮动收益 ${ret(price/cost-1)} · 均价 ${num(avg,3)} 元 · 突破位 ${num(level)} 元 · 观察期高点 ${num(peak)} 元 · 涨停价 ${num(lmt)} 元 · 市场上涨占比 ${pct(w,1).replace('+','')}${bar===47?'（14:45）':''}</p>`
 }).join(''):'<p>今天没有到达需要重新判断的卖点。买入当天收盘可决定下一交易日的开盘计划。</p>';
 $('trades').innerHTML=ord.length?table(['股票','成交时段起点','操作','股数','均价','费用及滑点','成交后现金','买入日','计划卖出'],ord.map(o=>[symbol(o[2]),stamp(o[1]),o[3]?(o[9]===2?'清仓':'部分卖出'):'买入',num(o[5],2),num(o[6],3),num(o[7]),num(o[8]),book.days[o[10]-data.start],when(o[11])])):'<p>当日没有模拟成交。</p>';
 const logic=[
 ['理念与战略',ideas[person()]],['模式','在前 2 至 10 个交易日收盘涨停、昨日未触板的股票里，找五分钟收阳、站上昨高且不低于当日成交均价的个股。'],
 ['环境判断',size?explain(c)+' 按'+(a.action==='scan'?'本条件':'上轮条件')+'检查 '+n+' 次，通过 '+pass+' 次。'+(k>=0?data.times[k]+' 涨幅超过 1 基点的占比 '+pct(breadth,1).replace('+','')+'，市场均涨跌 '+pct(mean,2)+'，突破昨高占比 '+pct(breakout,1).replace('+','')+'。':''):'本季没有合格方案。'],
 ['择时',size?data.timing[tm]+'。环境通过后有候选的时点共 '+hits+' 个，首选净分为正时结束当天扫描。':'本季不再寻找开仓。'],
 ['择股',['昨日成交不低于 2 亿，板日五日涨幅高于 8%，当前涨跌幅在 −6% 至 +8.8% 之间，累计量至少为昨日的 4%。','主板，昨收相对前期涨停价的涨幅低于 6%，昨日十日涨幅低于 60%，当前涨跌幅在 −5.5% 至 +9.6% 之间。','主板，同业至少还有一只通过初筛。其他同行均涨幅领先市场且有一只涨幅至少 2%，本股涨跌幅在 −5% 至 +4.5% 之间。'][person()]+' 两个模型的净分按 36% 和 64% 混合，扣除 '+data.methods[r]+' 倍分差绝对值后加市场项。'+(open?'净分 '+pct(score)+'，同行均涨跌 '+pct(ind,2)+'。':'')],
 ['买点与仓位',open?`${data.times[k]} 收线 ${num(close)} 元，昨高 ${num(yHigh)} 元，较均价 ${pct(vwap,2)}。下一时段 ${stamp(k+1)} 尝试，开价偏差限制 1%。单笔预算上限 ${size}%，最多 ${cap} 只。实际状态为${data.states[v[5]]}。`:`单笔预算上限 ${size}%，周内回撤达 ${(stop/100).toFixed(2)}% 后暂停新买。今天未发出新买单。`],
 ['卖点',`${data.sales[b]}${open?'，本笔原计划为'+data.sales[e]:''}。${data.conditions[rule]}${rule?'最多续至买入后第 '+h+' 个交易日 14:30。':''} 计划与实际成交分开记录。跨日持仓按原买入日规则判断。`]
 ];
 $('logic').innerHTML=logic.map(([t,x])=>`<div><b>${t}</b>${x}</div>`).join('');
 sync()
}

function jump(d){day=d;dayView();sync('#day');$('day').scrollIntoView()}
function next(list){if(!list.length)return; jump(list.find(i=>i>day)??list[0])}
function explain(c){
 return (c===0||c===1||c===2||c===27?'':'保留 45% 上涨门槛。')+data.explain[c]+([3,4,5,32].includes(c)?' 专属条件为'+data.special[person()]:'')
}
function accepted(d,t,g){return Math.floor(env.passes[user][d][t]/2**g)%2===1}
function decision(d){
 const a=account(),gate=a.plan[d][2],base=account('f0').signals[d];
 const changed=a.action!=='scan'&&base.length>8&&!accepted(d,base[3],gate);
 return changed&&a.action==='drop'?'环境未通过，取消原信号':(changed?'预算减半，':'')+data.states[a.daily[d][5]]
}
function marketView(){
 const a=account(),v=env.values[day],p=a.plan[day],g=p[2],q=a.signals[day],base=account('f0').signals[day];
 const ok=accepted(day,slot,g),checked=data.scans[p[0]].includes(slot),after=q[3]>=0&&slot>q[3],row=v[slot],c=env.original[day][slot];
 const idea=explain(g);
 const suffix=!p[6]?'本季暂停开仓':!checked?'未安排扫描':after?'当天扫描已结束':ok?'环境通过':'环境未通过';
 $('clock').value=slot;
 $('sample').innerHTML=`${book.days[day]}　<span class="accent">${data.times[slot]} 收线</span>　${suffix}`;
 $('signal').textContent=q.length>8?'定位首选':'定位末次扫描';$('signal').disabled=q[3]<0;
 const ar=val=>pct(val,2).replace('+','');
 const details=`原口径上涨占比 ${ar(c)}，高于昨收占比 ${ar(row[0][4])}。${g===21&&slot>=3?'昨封板组均涨幅由 '+pct(v[slot-3][1][1],2)+' 变为 '+pct(row[1][1],2)+'。':''}`;
 $('gate').innerHTML=`<b>${data.climates[g]}</b>　${idea} ${details} ${slot>q[3]&&q[3]>=0?'此时数据只作回放，不参与此前决策。':'浅色曲线是此后行情，下方显示全天交割。'}`;
 $('groups').innerHTML=table(['组别','有效股','平均涨幅','相对开盘','开盘缺口','上涨占比','跌幅 ≥ 5%','当前封板','累计成交（亿）'],row.map((r,i)=>[`<b class="g${i}">${env.groups[i]}</b>`,r[0],ret(r[1]),ret(r[3]),ret(r[2]),ar(r[4]),ar(r[6]),Math.round(r[9]*r[0]),num(r[11],1)]));
 const poor=row[0][0]<.9*v[0][0][0];
 $('gap').textContent=poor?'当前有效股票不足首根的九成，市场比例可能失真。请查阅行情覆盖核查。':book.days[day]==='2024-09-27'?'当日部分沪股存在大面积行情缺段。':'';
 const W=phone.matches?388:1010,H=phone.matches?224:222,L=52,R=W-11,B=H-26;
 const x=k=>L+k*(R-L)/44;
 const order=[1,2,3,4],colors=['var(--gold)','var(--blue)','var(--plum)','var(--teal)'];
 const all=v.flatMap(s=>order.map(j=>s[j][1]));
 const low=min(-.001,...all),high=max(.001,...all),y=r=>9+(high-r)*(B-9)/(high-low);
 let html=arr(5,i=>{const f=low+(high-low)*i/4;return `<line class="grid" x1="${L}" x2="${R}" y1="${y(f)}" y2="${y(f)}"/><text x="0" y="${y(f)+4}">${pct(f,1)}</text>`}).join('');
 html+=`<line stroke="var(--minor)" opacity=".5" x1="${L}" x2="${R}" y1="${y(0)}" y2="${y(0)}"/>`;
 for(const l of [0,11,23,35,44])html+=`<text text-anchor="${l===44?'end':l===0?'start':'middle'}" x="${x(l)}" y="${H-7}">${data.times[l]}</text>`;
 html+=`<line class="pointer" x1="${x(slot)}" x2="${x(slot)}" y1="5" y2="${B}"/>`;
 for(const [i,g0] of order.entries()){
  const line=(k,h,opacity)=>`<polyline stroke="${colors[i]}" fill="none" opacity="${opacity}" points="${v.slice(k,h).map((s,j)=>x(k+j)+','+y(s[g0][1])).join(' ')}"/>`;
  html+=line(0,slot+1,1)+line(slot,45,.24)+`<circle cx="${x(slot)}" cy="${y(row[g0][1])}" fill="${colors[i]}" r="3.4"/>`
 }
 $('breadth').innerHTML=`<svg role="img" aria-label="四个昨日分组平均涨幅，浅色为所选时刻之后的行情" viewBox="0 0 ${W} ${H}">${html}</svg>`;
 $('breadth').onclick=e=>{const r=$('breadth').getBoundingClientRect();slot=max(0,min(44,Math.round(((e.clientX-r.left)*W/r.width-L)*44/(R-L))));marketView();sync()}
}

function match(){
 const a=comp.models[user],t=a.filters[matched];
 $('match').value=matched;
 const tag=['09:35','09:40 至 10:00','10:05 至 11:30','13:05 至 14:45','全天'];
 const pair=x=>x.n?bp(x.mean/10000):'—';
 $('periods').innerHTML=table(['信号时段','前段平仓','前段平均贡献','末段平仓','末段平均贡献','末段盈利笔数','末段净损益（元）'],tag.map((v,i)=>{
  const [p,q]=a.period.map(y=>y[i]);return [v,p.n,pair(p),q.n,pair(q),q.positive,money(q.pnl)]
 }));
 $('requirement').textContent=explain(matched);
 $('actions').innerHTML=table(['处理','周均净收益','周均回撤','末 52 周周均','末段周均回撤','少买天数','新增买入日','换股或换时点'],t.cases.map((z,i)=>{
  const modeId=i===0?'f'+matched:z.action+matched;const v=z.metrics[0];
  return [Object.hasOwn(data.modes,modeId)?`<button class="aslink" data-mode="${modeId}">${comp.how[i]} ↗</button>`:comp.how[i],ret(v[0]),pct(v[1]),ret(v[6]),pct(v[7]),z.less,z.extra,z.flipped]
 }));
 const shifted=a.controls[matched];
 if(shifted){
  const alt=shifted.slice(1).map(v=>v[0]).sort((a,b)=>a-b);
  $('placebo').innerHTML=`只将附加条件换成提前 1 到 60 个交易日的同刻判断，仍使用当天的股票和原广度。当天重选周均 ${ret(shifted[0][0])}，错开日期后中位数 ${ret((alt[29]+alt[30])/2)}。当天结果超过 ${alt.filter(z=>z<shifted[0][0]).length} 组。各组高度相关，此比较只作诊断。`;
 }else $('placebo').textContent='这项对照直接比较账户结果。附加条件和时间筛选的效果可能不同。';
 $('blocked').textContent=`以下是被当前条件挡住的 ${t.failed.length} 笔原始买入，按原净损益由低到高排列。点击日期回放当时情况。`;
 const rows=t.failed.map(i=>a.base[i]).sort((a,b)=>a.pnl-b.pnl);
 $('removed').innerHTML=table(['日期','当时选股','收线','买入均价','原净损益','状态'],rows.map(v=>[`<button class="aslink" data-day="${v.d}" data-slot="${v.slot}">${book.days[v.d]}</button>`,esc(v.name+' '+v.code),data.times[v.slot],num(v.price,3),money(v.pnl),v.closed?'已清仓':'按期末估值']));
 $('removed').scrollTop=0;sync()
}
function riskView(){
 const z=impact.models[user][mode],p=z.top[0],v=account(),worst=v.daily.reduce((k,d,i)=>d[2]<v.daily[k][2]?i:k,0);
 $('leader').innerHTML=p?`以相对开仓前权益的贡献排序。最大一笔 <button class="aslink" data-day="${p[0]}">${book.days[p[0]]} ${esc(p[2])}</button>，净损益 ${money(p[3])} 元。最深周内回撤 <button class="aslink" data-day="${worst}">${book.days[worst]} ${pct(v.stats.worst,2)}</button>。以下事后取消指定买入，保留全部交易日并重新计算现金和后续交易。`:'本方案没有已清仓交易。';
 $('impact').innerHTML=table(['重算方式','周均净收益','周均回撤','全程最大回撤','末 52 周周均','清仓数'],z.tests.map((x,i)=>[impact.tests[i],ret(x[0][0]),pct(x[0][1]),pct(x[0][2]),ret(x[0][6]),x[0][4]]))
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
 const q=book.quarters[mode]?mode:'joint';
 $('quarter').innerHTML='<p>'+data.modes[q]+'</p>'+table(['生效日期','训练起止','合格 / 测试','市场条件','续持条件','期限','预算'],book.quarters[q].map(a=>[a.start,a.first+' — '+a.last,a.passed+' / '+a.number,data.climates[a.plan[2]],a.plan[6]?data.styles[a.plan[4]]:'停买',a.plan[4]?a.plan[5]+' 日':'—',a.plan[6]<0?'动态':a.plan[6]+'%']))
}
function freeze(){
 const p=probe.models[user],train=p.trainHits,full=p.fullHits,raw=book.post;
 const paths=x=>new Set(x.map(v=>v.digest)).size;
 const passes=a=>a[0]>=.018&&a[1]>=-.03;
 $('history').innerHTML=`${name()}主搜索检查 ${num(raw.base+raw.refine,0)} 组，基准成交周均收益最高 ${ret(raw.highest.train[0][0])}，同时达到两项目标的参数有 ${full.length} 组，实际交易路径 ${paths(full)} 条。${full.length?'12 种情境全部达标的有 '+full.filter(v=>v.qualify===12).length+' 组。':''}`;
 const cur=book.holdout[$('pick').value],t=cur.train[0];
 $('choice').textContent=planText(cur.plan)+' 前段周均收益 '+pct(t[0])+'，周均回撤 '+pct(t[1])+'。';
 $('hold').innerHTML=table(['后段情境','周均净收益','周均回撤','最大回撤','累计收益','清仓笔数','达标'],cur.hold.metrics.map((z,i)=>[data.scenes[i],ret(z[0]),pct(z[1]),pct(z[2]),ret(z[3]),z[4],passes(z)?'是':'否']));
 $('cohort').textContent=train.length?`前段达标的 ${train.length} 组参数对应 ${paths(train)} 条交易路径。后段原仓位基准成交下，${train.filter(b=>b.test[0][0]>0).length} 组盈利，${train.filter(b=>b.test[0][1]>=-.03).length} 组回撤合格，${train.filter(b=>passes(b.test[0])).length} 组同时达标。`:'此系统前段没有同时达标的参数。';
 $('compareThree').innerHTML=table(['系统','周均净收益','周均回撤','最大回撤','末 52 周周均','12 种达标数'],data.names.map((id,i)=>{
  const q=probe.models[id].rows[0],z=q.metrics[0];return [data.people[i],ret(z[0]),pct(z[1]),pct(z[2]),ret(z[6]),q.pass12]
 }),person());
 const filter=$('factor').value;
 $('factorNote').textContent='只改变所选变量，其他入场、卖出和账户规则保持不变。各组均为追加研究，不构成独立验证。';
 const items=[p.rows[0],...p.rows.filter(x=>x.category===filter)];
 $('sensitivity').innerHTML=table(['方案','周均收益','周均回撤','末 52 周周均','12 种最低周均','12 种达标数'],items.map((q,i)=>{
  const z=q.metrics[0];return [i?esc(q.setting):'对照',ret(z[0]),pct(z[1]),ret(z[6]),ret(min(...q.metrics.map(r=>r[0]))),q.pass12]
 }),0);
}

function show(){
 nav();curve();dayView();match();test();riskView();freeze()
}
function choose(tag,d=day){
 mode=tag;day=d;
 if(/^f\d+$/.test(tag))matched=+tag.slice(1);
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
   const changes=account().orders.filter(q=>q[3]===0);
   day=changes.length?changes.at(-1)[0]-data.start:book.days.length-1
  }
 }
 $('status').hidden=true;$('body').hidden=false;ready=true;show();
 if(initial&&query.has('at')){const k=Number(query.get('at'));if(Number.isInteger(k)&&k>=0&&k<45){slot=k;marketView();sync()}}
 if(initial&&/^#(day|trend|matched|test|freeze|files)$/.test(location.hash))$(location.hash.slice(1)).scrollIntoView()
}
async function main(){
 [data,probe,comp,env,impact]=await Promise.all(['summary','probe','comparison','intraday','impact'].map(read));
 mode=Object.hasOwn(data.modes,query.get('mode'))?query.get('mode'):'joint';
 const fixed=/^f\d+$/.test(mode)?+mode.slice(1):3,rule=Number(query.get('rule'));
 matched=query.has('rule')&&Number.isInteger(rule)&&rule>=0&&rule<data.climates.length?rule:fixed;
 $('mode').innerHTML=['joint','walk','noFlow','morning','defense','consistent','highest','floor','balanced','cross','tight',...Object.keys(data.modes).filter(v=>v.startsWith('f')&&v!=='floor'||v.startsWith('drop')||v.startsWith('reduce'))].map(t=>option(data.modes[t],t)).join('');
 $('match').innerHTML=options(data.climates);
 $('factor').innerHTML=[...new Set(probe.models.moon.rows.slice(1).map(z=>z.category))].map(k=>option(k,k)).join('');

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
 $('factor').onchange=freeze;$('pick').onchange=freeze;
 const seek=k=>{slot=k;marketView();sync('#day')};
 $('clock').oninput=e=>seek(+e.target.value);$('signal').onclick=()=>seek(max(0,account().signals[day][3]));
 $('morning').onclick=()=>seek(0);$('open30').onclick=()=>seek(5);
 $('removed').onclick=e=>{const b=e.target.closest('button');if(!b)return;choose('f'+matched,+b.dataset.day);seek(+b.dataset.slot);$('day').scrollIntoView()};
 $('leader').onclick=e=>{const b=e.target.closest('button');if(b)jump(+b.dataset.day)};
 $('actions').onclick=$('all').onclick;

 phone.addEventListener('change',()=>{if(ready)curve()});
 if(offline){
  $('downloads').innerHTML='<p>离线版已内嵌所有账户以及环境与成交记录。<a href="https://travelstocks.github.io/A-Share-Hub/frontier/paths/feedback/#files">在线下载表格 ↗</a></p>';
  for(const a of document.querySelectorAll('header a'))a.href='https://travelstocks.github.io/A-Share-Hub/'+(a.classList.contains('brand')?'#masters':'frontier/')
 }else{
  $('downloads').innerHTML=Object.entries({scenarios:'成交情境',weekly:'逐周净值变化',daily:'逐日决策',fills:'模拟交割单',reviews:'续持检查',actions:'环境条件对比',slots:'分时贡献',removed:'条件未通过的交易',lagged:'错开日期',qualifiers:'达标方案检验',sensitivity:'单项调整',impact:'去掉极端交易'}).map(([k,v])=>`<button data-csv="${k}">${v} CSV ↓</button>`).join('')+'<a download href="./audit.json">账户复核 JSON ↓</a><a download href="./verify.json">行情复核 JSON ↓</a>';
  $('downloads').onclick=async e=>{
   const b=e.target.closest('button');if(!b)return;
   const key=b.dataset.csv,title=b.textContent;b.disabled=true;b.textContent='准备中…';
   try{
    const response=await fetch('./'+key+'.csv.gz');if(!response.ok)throw Error('读取失败');
    let raw=new Uint8Array(await response.arrayBuffer());
    if(raw[0]===31&&raw[1]===139)raw=new Uint8Array(await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    const a=document.createElement('a'),url=URL.createObjectURL(new Blob([raw],{type:'text/csv;charset=utf-8'}));
    a.href=url;a.download='第27轮_'+title.split(' CSV')[0]+'.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);b.textContent=title;
   }catch(err){b.textContent='下载失败，点击重试';b.dataset.error=err.message}
   finally{b.disabled=false}
  }
 }

 await who(data.names.includes(query.get('id'))?query.get('id'):data.names[0],true)
}
main().catch(error)
})();
