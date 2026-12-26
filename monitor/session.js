(() => {
 'use strict';
 const $=id=>document.getElementById(id);
 const {times,clock,stampOf}=Replay;
 const valid=Number.isFinite;
 const fmt=(x,n=1)=>valid(x)?x.toFixed(n):'—';
 const sign=(x,n=1)=>valid(x)?(x>0?'+':'')+fmt(x,n):'—';
 const value=(n,unit)=>valid(n)?fmt(n,unit==='家'?0:1)+unit:'—';
 const tint=x=>x>0?'up':x<0?'down':'';
 const modal=$('sessionDetail'),body=$('sessionPanel'),seek=$('seek'),bar=$('transport');
 const phaseTone=score=>!valid(score)?'flat':score>=60?'up':score<=40?'down':'flat';
 let api,d,reference,summary,history=null,engine=null,position=0,rate=1,timer=null,serial=0,shown='cycle';
 function paintPhase(){
   if(!d)return;
   summary=MarketCycle.analyze(d,history||{});
   const m=summary;
   $('phase').textContent=!history?'基准暂缺':m.phase;
   $('phase').className=phaseTone(m.score);
   $('phaseScore').textContent=valid(m.score)?fmt(m.score)+' 分'+(m.provisional?' · 试算':''):history?m.n+' 日':'';
   $('cycleBtn').title=m.reason+' · 参考 '+m.n+' 个交易日';
   if(modal.open)draw();
 }
 function historyFor(day){
   const token=serial;
   Replay.history().then(doc=>{
     if(token!==serial||d?.day!==day)return;
     history=doc;paintPhase();
   }).catch(()=>{});
 }
 function attach(snap,latest){
   d=snap;reference=null;
   $('sessions').hidden=false;
   const replayDate=d.replay?d.day:latest;
   $('replayToggle').disabled=!replayDate;
   $('replayToggle').lastElementChild.textContent=d.replay?'退出回放':replayDate&&replayDate!==d.day?'回放 '+replayDate.slice(5):'历史回放';
   $('replayToggle').dataset.date=replayDate||'';
   $('replayToggle').title=d.replay?'回到该日收盘盘面':replayDate?'回放 '+replayDate:'暂无可回放档案';
   paintPhase();
   if(!d.replay)historyFor(d.day);
 }
 function observe(snap,g,ladder){
   if(snap!==d)return;
   reference={g,ladder};
   if(modal.open)draw();
 }
 function pause(){
   if(timer&&engine)api.save();
   clearTimeout(timer);timer=null;
   $('run').setAttribute('aria-label',position===241?'重新播放':'播放');
   $('run').title=position===241?'重新播放':'播放，每秒推进 '+rate+' 个交易分钟';
   $('run').querySelector('path').setAttribute('d','M7 4 20 12 7 20Z');
 }
 function reset(){
   engine=null;pause();serial++;d=summary=reference=null;
   if(modal.open)modal.close();
   $('sessions').hidden=bar.hidden=true;document.documentElement.removeAttribute('data-replay');
 }
 function move(i){
   if(!engine)return;
   position=Math.max(0,Math.min(241,i));
   const stamp=times[position];
   const frame=engine.frame(stamp);
   api.show(frame);
   seek.value=position;
   seek.setAttribute('aria-valuetext',clock(stamp));
   seek.style.setProperty('--done',100*position/241+'%');
   $('jumpTime').value=clock(stamp);
   $('stepBack').disabled=position===0;$('stepNext').disabled=position===241;
   $('coverageBtn').firstChild.textContent='板块 '+d.sectors.filter(s=>valid(s.net)).length+'/'+d.sectors.length;
   for(const b of $('marks').querySelectorAll('button'))b.classList.toggle('currentMark',b.dataset.minute===stamp);
   if(position===241||!timer){pause();if(!seek.matches(':active'))api.save()}
 }
 function play(){
   if(!engine)return;
   if(timer){pause();return}
   if(position===241)move(0);
   const token=serial;
   function next(){
     if(token!==serial||!engine||document.hidden||document.querySelector('dialog[open]')){pause();return}
     const started=performance.now();
     move(position+1);
     if(position<241&&timer)timer=setTimeout(next,Math.max(10,1000/rate-(performance.now()-started)));
   }
   timer=setTimeout(next,1000/rate);
   $('run').setAttribute('aria-label','暂停');$('run').title='暂停';
   $('run').querySelector('path').setAttribute('d','M6 5h4v14H6zM14 5h4v14h-4z');
 }
 function jump(stamp){
   const i=times.indexOf(stamp);if(i===-1)return;
   pause();if(modal.open)modal.close();
   if(engine)move(i);
   else if(d&&$('replayToggle').dataset.date)api.choose($('replayToggle').dataset.date,stamp);
 }
 async function start(archive,at,prevDay){
   const token=serial;
   const [game,doc]=await Promise.all([Replay.load(archive,prevDay),Replay.history()]);
   if(token!==serial)return;
   engine=game;history=doc;
   document.documentElement.dataset.replay='on';
   bar.hidden=false;
   move(times.indexOf(at));
 }
 function metrics(){
   const {g,ladder:a}=reference||{},t=g?.up;
   const breadth=summary.metrics.find(t=>t.key==='breadth');
   const rise=d.trend?.SZ?.[times.indexOf(d.stamp)+15];
   const items=[
     ['上涨家数',value(rise,'家'),'涨跌中占 '+value(breadth?.value,'%')],
     ['昨涨停溢价',valid(t?.avg)?sign(t.avg,2)+'%':'—','可比 '+(t?.n??'—')+' 家'],
     ['连板晋级率',valid(a?.all.rate)?fmt(a.all.rate)+'%':'—',a?.all.n?a.all.promoted+' / '+a.all.n+' 家':'样本不足'],
     ['今日最高板',a?.height?a.height+' 板':'—',a?.previousHeight?'昨日 '+a.previousHeight+' 板':'昨日高度暂缺']
   ];
   return '<div class="cycleExtras">'+items.map(([label,val,sub])=>'<div><span>'+label+'</span><b>'+val+'</b><small>'+sub+'</small></div>').join('')+'</div>';
 }
 function showCycle(){
   const m=summary,s=phaseTone(m.score);
   const ready=valid(m.score),duration=m.n+' 个历史交易日';
   const sample=m.days.length?m.days[0]+' 至 '+m.days.at(-1):'暂无更早档案';
   const rows=m.metrics.map(x=>{
     const frac=valid(x.rank)?'<div class="rankMeter"><i style="width:'+x.rank+'%"></i></div>'+fmt(x.rank):'—';
     const delta=valid(x.delta)?sign(x.delta,x.unit==='家'?0:1)+(x.unit==='%'?' 点':''):'—';
     return '<tr><th>'+x.name+(x.inverse?'<small>反向</small>':'')+'</th><td>'+value(x.value,x.unit)+'</td><td class="'+tint(x.inverse?-x.delta:x.delta)+'">'+delta+'</td><td>'+value(x.percentile,'%')+'</td><td>'+frac+'</td></tr>';
   }).join('');
   const archived=$('replayToggle').dataset.date===d.day;
   return '<section class="phaseBox"><div><b class="'+s+'">'+(history?m.phase:'基准暂缺')+'</b><strong>'+(ready?fmt(m.score)+'<small> / 100</small>':'—')+'</strong>'+
     (ready&&m.provisional?'<span class="provisional">试算</span>':'')+'</div><div><b class="'+tint(m.change)+'">近 15 分钟 '+sign(m.change)+' 分</b>'+
     '<p>'+(history?m.reason:'未取得历史基准，保留当日指标')+'。</p></div></section>'+
     (ready?'<div class="curveTitle"><b>日内情绪分</b><span id="phaseRead"></span></div><div id="cyclePlot"></div>':'')+
     '<p class="fine">以下按市场分钟汇总，收盘顶部按非 ST 个股统计，家数可能不同。</p><div class="cycleTable"><table><thead><tr><th>评分指标</th><th>当前</th><th>15 分变化</th><th>历史分位</th><th>强弱分</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
     '<p class="fine">按 '+duration+'的同一分钟比较，'+sample+'。封板率、上涨占比的变化按百分点计算。'+(m.n<3?'前序交易日不足 3 日，暂不判定周期。':m.n<10?'样本不足 10 日，阶段仅供观察。':'')+'</p>'+
     '<div class="curveTitle"><b>个股与梯队</b><span>辅助观察</span></div>'+metrics()+
     '<details><summary>如何计算情绪周期</summary><p>取此前最多 20 个交易日同一分钟，缺项日期剔除。分位为低于当前的样本比例，数值相同时计一半。涨停、封板率和上涨占比取正向分位，跌停取 100 减分位。四项等权。封板率按涨停除以涨停与未回封合计，上涨占比按上涨除以上涨与下跌合计。</p>'+
     '<p>按顺序判断，≤15 为冰点，≥85 为高潮。15 分钟前 ≤40 且上升至少 10 分为修复，15 分钟前 ≥60 且回落至少 10 分为分歧。其余 ≤40 为退潮，≥60 为发酵。中间区间若单项分差达到 50 分为分歧，其余为中性。</p>'+
     '<p>采用短线侠同期汇总。收盘顶部采用非 ST 个股池，回放采用分钟汇总，三者的覆盖和采样时刻可能有差异。阶段描述当前样本的相对位置，不预测后续走势。</p></details>'+
     (ready&&archived?'<p class="fine">点击曲线上已出现的时间点，可将整张看板切到该分钟。</p>':'');
 }
 function showCoverage(){
   const c=d.coverage, f=reference?.g?.all, present=k=>d.sectors.filter(s=>valid(s[k])).length;
   const fund=api.funds();
   const cells=[
    ['资金净额',present('net')+' / '+d.sectors.length+' 个板块'],
    ['板块强度',present('strength')+' / '+d.sectors.length+' 个板块'],
    ['触板状态',c.observed+' / '+c.touched+' 家'],
    ['触板股中已封',c.up+' 家'],
    ['涨停股有封单',c.queues+' / '+c.up+' 家'],
    ['涨停股有板高',c.levels+' / '+c.up+' 家'],
    ['昨日触板行情',f?f.n+' / '+(f.total??'名单不全')+' 家':'暂无可比样本'],
    ['宽基 ETF', (fund?.rows.length??0)+' / 8 只']
   ];
   return '<div class="coverageGrid">'+cells.map(([k,x])=>'<div>'+k+'<b>'+x+'</b></div>').join('')+'</div>'+
    '<p>当前为 '+(d.stamp==='1500'?'当日收盘档案':'分钟回放')+'。顶部家数取短线侠该分钟汇总。个股按存档分时和可得的封单快照还原，有首封时间时以它为起点，首封同一分钟的低价不单独计为开板。分钟回封为可见估计，同一分钟内多次开合可能漏记。跌停明细只覆盖有分时的样本。汇总和逐股统计可能不同。</p>'+
    '<p>板数由上一交易日名单推算，题材归类沿用当日档案。快照没有覆盖的封单，以及盘中无法核实的市值和成交额留空。收盘前只使用当时可见的价格和异动。个股、板块的存档范围受当日收盘名单限制。</p>'+
    '<p>1× 每秒推进一个交易分钟，5× 和 10× 依次加速，11:30 后跳至 13:00。使用左右方向键可在进度条上逐分钟调整。联动原站按日展示，返回看板保留时间。</p>';
 }
 function graph(){
   const el=$('cyclePlot');if(!el)return;
   const points=MarketCycle.series(d,history),last=times.indexOf(d.stamp);
   const width=Math.max(250,el.clientWidth),w=width-48;
   const x=i=>30+w*(i>120?i-1:i)/240,y=n=>121-1.08*n;
   let shape='',pen=false;
   points.forEach((n,i)=>{
     if(!valid(n)){pen=false;return}
     shape+=(pen?'L':'M')+x(i).toFixed(1)+' '+y(n).toFixed(1)+' ';pen=true;
   });
   let grid='';
   for(const n of [0,15,40,60,85,100])grid+='<path d="M30 '+y(n)+'h'+w+'" stroke="var(--line)" stroke-dasharray="4 3"/><text x="24" text-anchor="end" y="'+(y(n)+3)+'">'+n+'</text>';
   for(const i of [0,120,241])grid+='<text text-anchor="middle" x="'+x(i)+'" y="140">'+(i===120?'11:30 / 13:00':clock(times[i]))+'</text>';
   el.innerHTML='<svg viewBox="0 0 '+width+' 145" role="img" aria-label="情绪分日内走势"><rect x="30" y="13" width="'+w+'" height="16" fill="var(--red)" opacity=".08"/><rect x="30" y="105" width="'+w+'" height="16" fill="var(--green)" opacity=".08"/>'+grid+'<path d="'+shape+'" fill="none" stroke="var(--blue)" stroke-width="2" stroke-linejoin="round"/><line y1="12" y2="121" stroke="var(--tone)" stroke-dasharray="3 3"/><circle fill="var(--blue)" r="3.6"/></svg>';
   function hit(e){
     const p=Math.round((e.clientX-el.getBoundingClientRect().left-30)*240/w);
     return p<0||p>240?-1:p===120&&valid(points[121])?121:p>120?p+1:p;
   }
   function readout(i){
     const dot=el.querySelector('circle'),cursor=el.querySelector('line');
     dot.setAttribute('cx',x(i));dot.setAttribute('cy',y(points[i]));
     cursor.setAttribute('x1',x(i));cursor.setAttribute('x2',x(i));
     const p=MarketCycle.analyze(d,history,times[i]);
     $('phaseRead').textContent=clock(times[i])+'　'+p.phase+'　'+fmt(p.score)+' 分';
   }
   readout(last);
   el.onpointermove=e=>{const i=hit(e);if(valid(points[i]))readout(i)};
   el.onpointerleave=()=>readout(last);
   if($('replayToggle').dataset.date===d.day){
     el.classList.add('canSeek');el.onclick=e=>{const i=hit(e);if(valid(points[i]))jump(times[i])};
   }
 }
 function draw(){
   if(!d||!modal.open)return;
   const expanded=body.querySelector('details')?.open,top=modal.scrollTop;
   $('sessionTitle').textContent=shown==='cycle'?'市场情绪周期':'回放数据覆盖';
   $('sessionStamp').textContent=d.day+'　'+(d.stamp?clock(d.stamp):'');
   body.innerHTML=shown==='cycle'?showCycle():showCoverage();
   if(expanded&&body.querySelector('details'))body.querySelector('details').open=true;
   graph();modal.scrollTop=top;
 }
 function open(which){
   pause();shown=which;modal.showModal();draw();
 }
 $('cycleBtn').onclick=()=>open('cycle');
 $('coverageBtn').onclick=()=>open('coverage');
 $('sessionClose').onclick=()=>modal.close();
 modal.addEventListener('click',e=>{if(e.target===modal)modal.close()});
 window.addEventListener('resize',()=>{if(modal.open)graph()});
 $('replayToggle').onclick=()=>engine?api.choose(d.day,''):jump('0930');
 seek.oninput=()=>{pause();move(+seek.value)};seek.onchange=()=>api.save();
 $('jumpTime').onchange=e=>{
   const t=stampOf(e.target.value);
   if(times.includes(t))jump(t);
   else{e.target.value=clock(times[position]);e.target.setCustomValidity('请选择 09:30–11:30 或 13:00–15:00。');e.target.reportValidity();e.target.setCustomValidity('')}
 };
 $('stepBack').onclick=()=>{pause();move(position-1)};
 $('stepNext').onclick=()=>{pause();move(position+1)};
 $('run').onclick=play;
 bar.addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;
   const {minute,rate:speed}=b.dataset;
   if(minute)jump(minute);
   if(speed){
     rate=+speed;const running=!!timer;pause();
     for(const el of bar.querySelectorAll('[data-rate]'))el.setAttribute('aria-pressed',el===b);
     if(running)play();
   }
 });
 document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
 document.addEventListener('pointerdown',e=>{if(timer&&!bar.contains(e.target))pause()},true);
 document.addEventListener('keydown',e=>{if(timer&&e.key==='Escape')pause()});
 window.SessionDesk={init:a=>{api=a},start,reset,attach,observe,pause,jump,
   canJump:()=>!!d&&$('replayToggle').dataset.date===d.day};
})();
