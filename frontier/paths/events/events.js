'use strict';
(() => {
 const $=s=>document.querySelector(s);
 const ids=['moon','bibabu','laiqu'],names=['乌江望月','比巴卜作手','来去由心'];
 const labels=Object.fromEntries([...$('#method').options].map(o=>[o.value,o.text]));
 const tips={
   fixed:'每日只在 09:35 判断一次。错过条件或无法成交，当天不递补。',
   extend:'沿用 09:35 的形态、预算和退出条件，最多观察 12 次，取第一次有效信号。',
   flex:'每季选择观察区间，在区间内首次满足条件时尝试。不要求连续确认。',
   confirm:'同一只股票在相邻两个观察时点都呈现同一形态，才可参与排序。',
   adaptive:'每季同时比较固定早盘、多个时点和连续确认，采用历史评分最高的一组。',
   delay:'每季只从四种执行情景都盈利且训练期最大回撤不超过 20% 的组合中选取。',
   steady:'保留 09:35，重点考察此前两个半段中较弱一段及延迟五分钟的表现。',
   guard:'仅比较 30% 与 50% 预算，要求两个历史半段均盈利并通过延迟考验。'
 };
 const params=new URL(location.href).searchParams;
 let id=ids.includes(params.get('id'))?params.get('id'):'moon';
 let mode=Object.hasOwn(labels,params.get('mode'))?params.get('mode'):'fixed';
 let w=params.has('week')?Number(params.get('week')):-1;
 let metric='ret',data,pair,series,exits,signals,counter=0;
 const cache=new Map();
 function read(name){
   if(!cache.has(name))cache.set(name,fetch('./'+name+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{
     if(!r.ok)throw Error('HTTP '+r.status);return r.json();
   }).catch(e=>{cache.delete(name);throw e;}));
   return cache.get(name);
 }
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const today=(week,offset=0)=>new Date(Date.UTC(2024,0,1+7*week+offset)).toISOString().slice(0,10);
 const dates=i=>today(i)+' — '+(i===155?'12-25':today(i,6).slice(5));
 const num=x=>x.toLocaleString('zh-CN',{maximumFractionDigits:2});
 const pct=(v,d=2)=>(v>0?'+':'')+(100*v).toFixed(d)+'%';
 const tint=v=>v>0?'up':v<0?'down':'';
 const val=(v,d=2)=>`<b class="${tint(v)}">${pct(v,d)}</b>`;
 const cash=x=>`<b class="${tint(x)}">${x>0?'+':''}${num(x)}</b>`;
 const person=()=>names[ids.indexOf(id)];
 const file=(url,name)=>`<a class="link" href="./${url}" download>${name} ↓</a>`;
 function theme(t){
   document.documentElement.dataset.theme=t==='dark'?'dark':'light';
   $('meta[name=theme-color]').content=t==='dark'?'#141b1e':'#f8f7f3';
 }
 try{
   theme(localStorage.getItem('ashare-hub:theme'));
   if(self!==top){
     const outer=parent.document.documentElement;
     const mirror=()=>theme(outer.dataset.theme);
     mirror();new MutationObserver(mirror).observe(outer,{attributes:true,attributeFilter:['data-theme']});
   }
 }catch{}
 addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue);});
 function cards(){
   document.documentElement.dataset.who=id;
   $('#method').value=mode;$('#intro').textContent=tips[mode];
   $('#accounts').innerHTML=ids.map((x,i)=>{
     const a=data.models[x].cases[mode];
     return `<button data-id="${x}" aria-pressed="${id===x}"><span class="flex"><strong>${names[i]}</strong><small>${a.entries} 次开仓</small></span><span class="focus">${val(a.summary.ret,3)}<small>周均收益</small></span>
     <span class="flex"><small>周均回撤 <b>${pct(a.summary.dd)}</b></small><small>全程最大回撤 <b>${pct(a.summary.mdd)}</b></small></span></button>`;
   }).join('');
   $('#target').textContent='目标为周均收益 ≥ 1.8%，周均回撤 ≥ −4%。平均回撤不能代表单周的最大风险。';
   $('.brand').href='../../?who='+id;
   const holding=$('#holding');
   if(holding)holding.href='../holding/?id='+id;
 }
 function intensity(v){
   if(!v)return 'flat';
   return (v>0?'gain':'loss')+(Math.abs(v)<.018?1:Math.abs(v)<.04?2:3);
 }
 function heat(){
   const k=metric==='ret'?0:1;
   $('#heatTitle').textContent=person()+' · '+labels[mode];
   $('#heat').innerHTML=[2024,2025,2026].map(y=>{
     const cells=series.weeks.map((z,i)=>{
       if(!today(i).startsWith(y))return '';
       const title=dates(i)+'　周收益 '+pct(z[0])+'，周内回撤 '+pct(z[1]);
       return `<button class="${intensity(z[k])}" data-week="${i}" aria-label="${title}" title="${title}" aria-pressed="${w===i}"></button>`;
     }).join('');
     return `<div class="year"><span>${y}</span><div class="cells">${cells}</div></div>`;
   }).join('');
   const info=metric==='ret'?[['loss3','≤−4%'],['loss2',''],['loss1',''],['flat','0'],['gain1',''],['gain2',''],['gain3','≥4%']]:[['flat','0'],['loss1',''],['loss2',''],['loss3','≤−4%']];
   $('#scale').innerHTML=info.map(([cls,s])=>`<span><i class="${cls}"></i>${s}</span>`).join('');
   const s=data.models[id].cases[mode].summary;
   $('#hits').textContent=`${s.hits} 周收益达到 1.8%　${s.breaches} 周回撤超过 4%`;
   document.querySelectorAll('[data-show]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.show===metric)));
 }
 const lastBusy=()=>series.orders.at(-1)?.week??155;
 function show(i){
   if(!series)return;
   w=Number.isInteger(i)&&i>=0&&i<=155?i:lastBusy();
   const [ret,dd,signalCount,opened,,exitCount]=series.weeks[w];
   const wasOpen=!!$('.signalDays')?.open;
   const days=signals.filter(([date])=>date>=today(w)&&date<=today(w,6));
   const trades=series.orders.filter(q=>q.week===w);
   $('#prev').disabled=w===0;$('#next').disabled=w===155;
   $('#week').value=w;
   document.querySelectorAll('#heat button[aria-pressed=true]').forEach(b=>b.setAttribute('aria-pressed','false'));
   $('[data-week="'+w+'"]').setAttribute('aria-pressed','true');
   const plans=series.quarters.filter(q=>days.some(([day])=>q.first<=day&&q.end>=day));
   const rules=plans.map(q=>`<p><strong>${q.first.slice(0,4)} 年第 ${Math.ceil(+q.first.slice(5,7)/3)} 季度</strong>　${esc(q.description)}<small>只用 ${q.begin} 至 ${q.last} 的数据选参</small></p>`).join('');
   const rows=trades.map(t=>{
     const owner=signals.find(a=>a[0]===t.origin);
     const note=t.action==='开仓'?'信号价 '+t.signal.toFixed(2)+' 元 · 上涨占比 '+(100*t.breadth).toFixed(1)+'% · 实际仓位 '+(100*owner[12]).toFixed(1)+'%':esc(exits[series.id][series.orders.indexOf(t)])+' · 开仓于 '+t.origin;
     const setup=t.setup.map(j=>esc(data.models[id].patterns[j])).join('、');
     return `<div class="order"><div><b>${t.date.slice(5)}　${t.time}</b><small>${t.action} · 费用 ${num(t.fee)} 元</small></div>
       <div><b>${esc(t.name)}</b>　${t.code}<small>${setup}</small></div><div>${t.price.toFixed(4)} 元 × ${num(t.qty)} 股<small>${note}</small></div>
       <div>${t.net!==null?cash(t.net)+' 元':'占成交量 '+(100*t.share).toFixed(3)+'%'}<small>${t.net!==null?'整笔净盈亏':'五分钟区间'}</small></div></div>`;
   }).join('');
   const logs=days.map(([date,status,at,code,name,n,rank,env,change,group,volume,money,weight])=>{
     const detail=n?`${at} · ${esc(name)} ${code}，按「${esc(rank)}」在 ${n} 只候选中排第一。环境条件${env==='不限'?'不限':'为 '+esc(env)}。个股涨跌 ${pct(change)}，同行均涨幅相对市场 ${(100*group).toFixed(2)} 个百分点，同刻累计量比 ${num(volume)}，累计成交 ${num(money)} 亿元。${weight===null?'':'成交占权益 '+(100*weight).toFixed(1)+'%。'}`:code?`共观察 ${code} 次，其中 ${at} 次通过环境筛选。`:'没有满足训练要求的参数。';
     return `<div><strong>${date.slice(5)}　${esc(status)}</strong><p>${detail}</p></div>`;
   }).join('');
   $('#weekData').innerHTML=`<div class="weekSummary"><span>周收益 ${val(ret)}</span><span>周内回撤 <b>${pct(dd)}</b></span><span>信号 ${signalCount} 天</span><span>开仓 ${opened} 次</span><span>清仓 ${exitCount} 次</span></div>
   <div class="rules">${rules||'<p>本周没有交易日。</p>'}</div>
   ${rows||'<p class="empty">'+(days.length?(signalCount?'有候选信号，受仓位、周内暂停或成交条件影响，本周无成交。':'本周无符合所选方案的入场信号，也没有卖出成交。'):'本周全部休市，周收益和回撤均记为零。')+'</p>'}
   ${logs?`<details class="signalDays" ${wasOpen?'open':''}><summary>逐日选股与未开仓原因 · ${days.length} 个交易日</summary>${logs}</details>`:''}`;
   const url=new URL(location.href);
   for(const [k,v] of Object.entries({id,mode,week:w}))url.searchParams.set(k,v);
   history.replaceState(null,'',url);
 }
 function paired(){
   const a=pair[id];const c=data.models[id].cases;
   $('#pairName').textContent=person();
   const d=a.sample.extend;
   const line=[['later','09:35 后新增'],['missed','错过的 09:35 交易'],['restored','仅延长组在 09:35 买入'],['shared','两组都买入']].map(([k,label])=>{
     const v=a.groups[k]||{n:0,difference:0};
     return `<div><span>${label}<small>${v.n} 笔</small></span><strong>${cash(v.difference)} 元</strong></div>`;
   }).join('');
   $('#paired').innerHTML=`<div class="delta flex"><span>开仓 <b>${c.fixed.entries} → ${c.extend.entries}</b> 次</span><span>周均收益 ${val(c.fixed.summary.ret,3)} → ${val(c.extend.summary.ret,3)}</span><span>期末权益相差 ${cash(a.delta)} 元</span></div>
    <div class="breakdown">${line}</div>
    <p class="note">按开仓日配对。错过交易中，${a.reasons['missed原仓未清']||0} 次因原仓未清，${a.reasons['missed周内暂停']||0} 次因周内暂停，${a.reasons['missed下单约束']||0} 次因下单约束。共同交易也可能因可用资金和数量不同而产生盈亏差。</p>
    <p class="note">按周配对重采样的周均收益差（95% 区间）为 ${pct(d.paired[0],3)} 至 ${pct(d.paired[1],3)}。${d.paired[0]<=0&&d.paired[1]>=0?'区间跨过零，样本不足以断定哪种时机长期更好。':'此区间仅描述已观察的历史。'} ${file(id+'-pairs.csv','配对明细')}</p>`;
 }
 function details(){
   let pass=0;
   $('#compare').innerHTML=`<table><thead><tr><th>方案</th>${names.map(n=>'<th>'+n+'</th>').join('')}</tr></thead>
   <tbody>${Object.entries(labels).map(([v,n])=>`<tr class="${v===mode?'active':''}"><th scope="row"><button data-mode="${v}" aria-pressed="${v===mode}">${n}</button></th>${ids.map(p=>{
     const r=data.models[p].cases[v].summary;
     if(r.ret>=.018&&r.dd>=-.04)pass++;
     return '<td>'+val(r.ret,3)+'</td>';
   }).join('')}</tr>`).join('')}</tbody></table>`;
   $('#passing').textContent=pass+' / 24 个账户同时达标';
   const item=data.models[id],c=item.cases[mode],summary=c.summary;
   const ideas={
     moon:'优先看成交活跃的强势股，检查同行有无跟随，区分主动走强和冲高回落。',
     bibabu:'区分低位启动和接力修复，只有价格重新走强并留有成交空间才参与。',
     laiqu:'先看同业能否跑赢市场，再看领涨股回踩时能否守住关键价位。'
   };
   const rules=[['理念与战略',ideas[id]],['模式',item.patterns.join('、')+'。各形态的量价门槛见下方。'],['择时',tips[mode]],['择股',(id==='moon'?'沪深样本，含创业板和科创板。':'只看沪深主板。')+'前 21 个交易日有成交，昨收至少 2 元，近五日均额至少 5000 万元。按本季规则对通过筛选的候选排序，只取第一名。'],['买点','在已完成的五分钟线发出信号后，用下一时段的开价检查涨跌停和 ±1% 价带，再按该时段均价模拟。单只预算为权益的 30%、50%、70% 或 85%。未成交不递补。'],['卖点','开仓时锁定退出规则。次日定时卖出、跌破开盘价和日内均价退出，或持强跟随。每笔卖出最多使用该时段成交股数的 1%，余量顺延。'],['环境判断','按季度采用上涨占比、涨跌停数量、昨日封板股表现等条件之一，也可不限环境。周内回撤达到 3.5% 即暂停新开仓，已有持仓继续按原计划退出。']];
   $('#logic').innerHTML=`<summary>${person()} · 七项规则</summary><dl>${rules.map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
   const b=pair[id].sample[mode];
   const metrics=[['原成交',summary.ret],['晚五分钟',c.stress.delay.ret],['双倍滑点',c.stress.cost.ret],['均价也限幅',c.stress.band.ret],['成交上限减半',c.stress.small.ret],['最好两周记零',c.dropTwo]];
   $('#sensitivity').innerHTML=`<h3>${person()} · ${labels[mode]} · 周均收益</h3>
     <div class="stress">${metrics.map(([label,v])=>`<span><small>${label}</small>${val(v,3)}</span>`).join('')}</div>
     <p>周均收益的 95% 重采样区间为 ${pct(b.range[0],3)} 至 ${pct(b.range[1],3)}，最差一周的周内回撤为 ${pct(summary.worst)}。</p>
     <p>累计收益 ${val(summary.total)}。${c.annual.map((v,i)=>`${2024+i} 年 ${val(v)}`).join('　')}</p>
     <details><summary>事后筛选的边界</summary><p>从全期 ${num(item.post.tested)} 组选择，至少 72 次平仓、周均回撤合格的最高周均为 ${pct(item.post.best.outcomes[0].ret,3)}。这一规则在延迟五分钟下为 ${pct(item.post.best.outcomes[3].ret,3)}。${esc(item.post.best.description)}。</p><p>这是看过全期后的结果，不能视作当时可知的收益。</p></details>`;
   $('#evidence').innerHTML=`<h3>${person()} · 四类候选</h3><div class="profiles">${item.patterns.map((p,i)=>`<details><summary>${esc(p)} <span>${num(item.dayCoverage[i])} 天出现</span></summary><p>${esc(item.notes[i])}</p></details>`).join('')}</div>
   <div class="links"><strong>${person()} · ${labels[mode]}</strong>${['fills','daily','weeks'].map((s,i)=>file(id+'-'+mode+'-'+s+'.csv',['逐笔模拟','每日权益','自然周记录'][i])).join('')}</div>
   <div class="links"><strong>独立复核</strong>${file(id+'-'+mode+'-signals.json','每日信号')+file('exits.json','卖出原因')+file('prefix.json','信号抽查')+file('audit.json','账务核验')+file('report.json','全表与训练边界')}</div>`;
 }
 async function load(nextId=id,nextMode=mode,reset=false,scroll=false){
   const nonce=++counter;$('#notice').hidden=false;$('#notice').textContent='正在读取模拟记录…';
   try{
     const files=await Promise.all(['report','pairs',nextId+'-'+nextMode,'exits',nextId+'-'+nextMode+'-signals'].map(read));
     if(nonce!==counter)return;
     [data,pair,series,exits,signals]=files;
     if(series.weeks.length!==156||series.id!==nextId+'-'+nextMode||signals.length!==723||exits[series.id]?.length!==series.orders.length)throw Error('版本不匹配');
     id=nextId;mode=nextMode;
     cards();heat();show(reset?-1:w);paired();details();
     $('#content').hidden=false;$('#notice').hidden=true;
     if(location.hash==='#logic'&&!scroll){
     $('#logic').open=true;
     requestAnimationFrame(()=>$('#logic').scrollIntoView({block:'start'}));
   }
   if(scroll)$('.switchline').scrollIntoView({block:'start'});
   }catch(e){
     if(nonce!==counter)return;
     $('#content').hidden=true;$('#notice').hidden=false;
     $('#notice').innerHTML='无法读取完整回放数据。<button>重试</button>';
     $('#notice button').onclick=()=>{cache.clear();load(nextId,nextMode);};
     console.error(e);
   }
 }
 $('#week').innerHTML=Array.from({length:156},(_,i)=>`<option value="${i}">${dates(i)}</option>`).join('');
 $('#source').onclick=()=>{$('#logic').open=true;};
 $('#week').onchange=e=>show(+e.target.value);
 $('#prev').onclick=()=>show(w-1);$('#next').onclick=()=>show(w+1);
 $('#latest').onclick=()=>show(lastBusy());
 $('#worst').onclick=()=>{metric='dd';heat();show(series.weeks.reduce((a,v,i)=>v[1]<series.weeks[a][1]?i:a,0));};
 $('#accounts').onclick=e=>{const b=e.target.closest('[data-id]');if(b)load(b.dataset.id,mode);};
 $('#method').onchange=e=>load(id,e.target.value);
 $('#heat').onclick=e=>{const b=e.target.closest('[data-week]');if(b)show(+b.dataset.week);};
 $('#metric').onclick=e=>{const b=e.target.closest('[data-show]');if(b){metric=b.dataset.show;heat();}};
 $('#compare').onclick=e=>{const b=e.target.closest('[data-mode]');if(b)load(id,b.dataset.mode,false,true);};
 load();
})();
