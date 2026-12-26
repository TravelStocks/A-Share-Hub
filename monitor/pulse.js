(() => {
 'use strict';
 const $=id=>document.getElementById(id);
 const {flows,flowEvents,events,times,clock,idx}=PulseModel;
 const v=Number.isFinite;
 const esc=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const dec=(x,n=1)=>v(x)?x.toFixed(n):'—';
 const pct=(x,n=1)=>v(x)?dec(x,n)+'%':'—';
 const fraction=(a,b)=>b?pct(100*a/b):'—';
 const signed=(x,n=2)=>v(x)?(x>0?'+':'')+dec(x,n):'—';
 const money=n=>!v(n)?'—':Math.abs(n)>=1e8?signed(n/1e8)+'亿':signed(n/1e4,0)+'万';
 const color=n=>n>0?'up':n<0?'down':'';
 const tone=(n,s)=>'<b class="'+color(n)+'">'+s+'</b>';
 const change=n=>v(n)?tone(n,signed(n)+'%'):'—';
 const modal=$('pulse'),panel=$('pulseBody');
 const empty=t=>'<p class="pEmpty">'+esc(t)+'</p>';
 const ratio=a=>a.n?a.hit+'/'+a.n:'暂无完整窗口';
 const tools={ladder:'连板梯队',persist:'资金持续性',quality:'回封质量',events:'异动时间轴'};
 const filterNames={all:'全部',pool:'首封与跌停',open:'炸板与回封',flow:'连续资金',theme:'题材',etf:'ETF'};
 let d,lines,actions,sample,bundle,ladder,quality,flow,tape,flowLog=[],list=[],funds,history={};
 let queueModel,qualityView='results',queueGate='all';
 let view='ladder',bucket='levels',selectedLevel='',flowKind='in',sector='',gate='all',filter='all',code='',query='',timer;
 function button(action,value,text,pressed,css=''){
   return '<button type="button" class="'+css+'" data-act="'+action+'" data-val="'+esc(value)+'"'+
    (pressed==null?'':' aria-pressed="'+pressed+'"')+'>'+text+'</button>';
 }
 function options(action,labels,chosen){
   return '<div class="impactChoices">'+Object.entries(labels).map(([k,text])=>button(action,k,text,k===chosen)).join('')+'</div>';
 }
 function note(s){return '<p class="pNote">'+s+'</p>'}
 function title(a,b=''){return '<div class="pTitle"><b>'+esc(a)+'</b><span>'+b+'</span></div>'}
 function metrics(cells){
   return '<div class="pStats">'+cells.map(([name,num,small])=>'<div><span>'+name+'</span><strong>'+num+'</strong><small>'+small+'</small></div>').join('')+'</div>';
 }
 function table(labels,rows,kind='',msg='该条件下暂无记录'){
   return '<div class="pScroll '+kind+'"><table><thead><tr>'+labels.map(x=>'<th scope="col">'+x+'</th>').join('')+
    '</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(col=>'<td>'+col+'</td>').join('')+'</tr>').join('')+'</tbody></table>'+
    (!rows.length?empty(msg):'')+'</div>';
 }
 const stock=s=>button('stock',s.code,esc(s.name)+'<small>'+s.code+'</small>',null,'pLink');
 const theme=s=>button('theme',s,esc(s)+' ↗',null,'pLink');
 const minis={
  ladder:'M4 20h16M5 17v-4h3v4m3 0V9h3v8m3 0V4h3v13',
  persist:'M3 17l5-8 4 4 4-8 5 4M3 21h18',
  quality:'M3 6h18M3 10l6 8 6-8 3 2 3-4',
  events:'M5 4v16M9 5h11M9 12h7M9 19h10M3 5h4M3 12h4M3 19h4'
 };
 for(const [k,label] of Object.entries(tools)){
   $('impact').insertAdjacentHTML('beforeend','<button class="lens pLens" data-pulse="'+k+'" aria-haspopup="dialog"><span class="lensTitle"><i><svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+minis[k]+'"/></svg></i>'+label+'</span><span class="lensValue" id="quick-'+k+'"></span></button>');
   $('pulseTabs').insertAdjacentHTML('beforeend',button('page',k,label,false));
 }
 function compact(){
   const cell=(k,a,b)=>{$('quick-'+k).innerHTML='<span>'+a+'</span><span>'+b+'</span>'};
   const l=ladder,o=quality.overall;
   cell('ladder','最高 <b>'+(l.height??'—')+' 板</b>','晋级 <b>'+(l.all.n?l.all.promoted+'/'+l.all.n:'—')+'</b>');
   cell('persist',flow.rows.length?'连续流入 <b class="up">'+flow.into+'</b>':'等待 3 段',flow.rows.length?'流出 <b class="down">'+flow.out+'</b>':'每段 5 分');
   cell('quality','回封 <b>'+o.sealed+'/'+o.total+'</b>','5分内 <b>'+pct(o.windows[5].pct)+'</b>');
   cell('events','<b>'+(list[0]?.time.slice(0,5)||'—')+'</b>',list[0]?esc(list[0].title)+' · '+list[0].label:'暂无异动');
 }
 function trend(){
   const days=Ladder.trend(d.replay?Object.fromEntries(Object.entries(history).filter(([date])=>date<d.day)):history,ladder);
   const lbl=selectedLevel?selectedLevel+' 进 '+(+selectedLevel+1):'全部梯队';
   return title('晋级率走势',lbl+' · 最近 '+days.length+' / 10 个交易日')+
    '<div class="pTrend">'+days.map(day=>{
      const g=selectedLevel?day.levels.find(x=>x.boards===+selectedLevel):day;
      return button('date',day.day,'<b>'+pct(g?.rate)+'</b><i><em style="height:'+Math.min(100,g?.rate||0)+'%"></em></i><small>'+
       day.day.slice(5).replace('-','/')+'</small>',d.day===day.day);
    }).join('')+'</div>';
 }
 function showLadder(){
   const a=ladder,all=a.all;
   let s=metrics([
    ['今日最高',a.height!=null?a.height+' 板':'—',a.previousHeight?'昨日 '+a.previousHeight+' 板':'昨高暂缺'],
    ['总晋级率',pct(all.rate),all.n?all.promoted+' / '+all.n+' 家':'待核对昨收'],
    ['昨连板未续封',all.n?a.failed.n+' 家':'—','均涨跌 '+change(a.failed.avg)],
    ['昨日最高板未续封',a.previousHeight>=2?a.leaders.n+' 家':'—','均涨跌 '+change(a.leaders.avg)]]);
   s+=options('bucket',{levels:'晋级明细',today:'今日梯队',failed:'昨连板未续封',leaders:'昨最高板未续封'},bucket);
   if(bucket==='today'){
     s+=a.today.map(g=>'<div class="pTier"><b>'+g.boards+' 板 · '+g.n+' 家</b><div>'+g.rows.map(stock).join('')+'</div></div>').join('')||empty('尚无已确认的涨停股');
     if(a.unknown.length)s+=note('另有 '+a.unknown.length+' 家未取得连板高度。');
   }else if(bucket==='levels'){
     s+=table(['昨日梯队','晋级 / 可比','晋级率','平均涨跌','红盘','跌停'],a.levels.map(g=>[
      button('level',g.boards,g.boards+' 进 '+(g.boards+1),selectedLevel===String(g.boards),'pLink'),
      g.promoted+' / '+g.n,pct(g.rate),change(g.avg),g.red,g.floor??'—'
     ]),'','正在核对昨日名单或暂无有效报价');
     s+=trend();
     if(selectedLevel){
       const g=a.levels.find(x=>x.boards===+selectedLevel);
       if(g)s+=title('昨日 '+g.boards+' 板',button('level','','全部梯队',null,'pLink'))+names(g.rows);
     }else s+=note('点“1 进 2”等梯队可查看个股和对应走势。点击日期回看当日，今日晋级以当前仍封板为准。');
   }else s+=names(a[bucket].rows);
   return s+note('不含 ST。晋级率为昨日涨停股中今日仍涨停的家数除以可比家数。昨日涨停报价覆盖 '+all.n+' / '+(a.total??'—')+' 家。'+(a.previousUnknown.length?'板数缺失个股未参与分组。':''));
 }
 function names(rows){
   return table(['股票','昨日概念','昨板数','涨跌幅','今日状态'],[...rows].sort((a,b)=>b.boards-a.boards||b.pct-a.pct).map(x=>
    [stock(x),theme(x.group||'未分类'),x.boards,change(x.pct),x.ceiling?'晋级':x.floor?'跌停':'未封']),'','暂无符合条件的昨日涨停股');
 }
 function showFlow(){
   const f=flow;
   if(!f.points.length)return empty('需要 15 个交易分钟才能比较三段净额。午休不计入时长。');
   const rows=f.rows.filter(s=>flowKind==='all'||(flowKind==='in'?s.into:flowKind==='out'?s.out:flowKind==='switched'?s.into&&s.rotated:s.type===flowKind));
   let selected=rows.find(r=>String(r.id)===sector)||rows[0];
   if(selected)sector=String(selected.id);
   const metric=n=>f.rows.length?n+' 个':'—';
   return metrics([['持续流入',metric(f.into),'连续三段为正'],['流入加速',metric(f.speed),'逐段增加'],['流入衰减',metric(f.slow),'逐段减少'],['持续流出',metric(f.out),'连续三段为负']])+
    options('flow',{in:'持续流入',speed:'加速',slow:'衰减',out:'持续流出',switched:'转入后持续',all:'全部'},flowKind)+
    (selected?title(selected.name+' · '+selected.label,theme(selected.name))+'<div id="pDual" class="dual"></div>':'')+
    title('近 15 分钟 · '+f.points[0]+' – '+f.points[3],'可比 '+f.rows.length+' / '+f.total+' · 当前 '+rows.length)+
    table(['板块',...f.points.slice(1).map(t=>t+' 止'),'15 分净额','状态'],rows.map(s=>[
      button('line',s.id,esc(s.name),String(s.id)===sector,'pLink'),...s.legs.map(x=>tone(x,money(x))),tone(s.sum,money(s.sum)),s.label
    ]),'pFlows','当前没有符合条件的板块')+
    note('各列为截至标注时刻的 5 分钟主力净额，按 15 分钟净额绝对值排序。加速、衰减均为持续净流入的子集。“转入后持续”沿用相邻 15 分钟、两段绝对值均达 500 万的标准。每条曲线独立定标。');
 }
 const queueMoney=n=>!v(n)?'—':n>=1e8?dec(n/1e8,2)+' 亿':n<1e4?dec(n,0)+' 元':dec(n/1e4,1)+' 万';
 const queueMove=m=>v(m.change)?tone(m.change,signed(m.change,1)+'%'):'—';
 function queueTrace(x){
   const chart=QueueModel.chart(d,x,lines?.[x.code]);
   if(!chart)return note('分时不足，保留已核实的板池和开合记录。');
   const caption=chart.unit==='万'?'封单额 · 万元　'+x.observations+' 个可见样本，缺失处留空':'封单样本不足 · 改看分时相对涨停价，0% 表示触及涨停';
   return '<div class="qChart">'+note(caption)+'<div id="pSingle" class="chart"></div></div>';
 }
 function showQueues(){
   const model=queueModel;
   const gates={all:'全部 '+model.rows.length,warning:'明显衰减 '+(model.covered?model.warnings.length:'—'),
     sealed:'在封 '+model.sealed,broken:'已炸 '+(model.rows.length-model.sealed),back:'已回封',again:'多次开板'};
   const rows=model.rows.filter(r=>queueGate==='all'||(queueGate==='warning'?r.warnings.length:
     queueGate==='sealed'?r.sealed:queueGate==='broken'?!r.sealed:queueGate==='back'?r.sealed&&r.count>0:r.count>1));
   const x=rows.find(r=>r.code===code)||rows[0];
   let s=options('queueGate',gates,queueGate);
   const missing='暂无连续封单快照，无法判断衰减。已记录的封单额、分时和开合仍可查看。';
   s+=note((model.covered?'可比较 '+model.covered+' / '+model.sealed+' 家在封股。':missing)+
     ' 1、3、5 分钟封单额分别减少至少 '+[1,3,5].map(n=>model.limits[n]+'%').join('、')+'，任一触发即提示。仅比较连续在封、每分钟有金额的窗口。');
   if(!x)return s+empty(queueGate==='warning'&&!model.covered?'当前无可比较样本':'该条件下暂无记录');
   code=x.code;
   const picker='<select id="queuePick" aria-label="选择观察股">'+rows.map(r=>
     '<option value="'+r.code+'"'+(r===x?' selected':'')+'>'+esc(r.name)+' · '+r.code+'</option>').join('')+'</select>';
   const label=x.warnings.length?'<b class="gold">'+x.warnings.join(' / ')+' 分钟明显衰减</b>':
     !x.sealed?'<b class="down">已炸板</b>':x.count>0?'<b class="up">已回封</b>':'<b class="up">在封</b>';
   s+='<div class="qPick">'+picker+label+theme(x.group||'未分类')+button('stock',x.code,'查看分时 ↗',null,'pLink')+'</div>';
   s+=metrics([
     [d.stamp==='1500'?'收盘封单额':'当前封单额',queueMoney(x.current),x.sealed?'占流通市值 '+pct(x.floatPct,3):'已打开'],
     ['可见最大封单',queueMoney(x.peak),x.peakTime?x.peakTime+' · '+x.observations+' 个样本':'仅 '+x.observations+' 个金额样本'],
     ['封单 / 成交额',pct(x.amountPct,2),'按当时累计成交额'],
     ['最近回封恢复',pct(x.recovery?.pct),x.recovery?x.recovery.beforeTime+' → '+x.recovery.time:'缺少连续开合样本']
   ]);
   s+='<div class="qMoves">'+[1,3,5].map(n=>{
     const m=x.moves[n];
     return '<div'+(x.warnings.includes(n)?' class="qWarn"':'')+'><span>'+n+' 分钟变化</span><strong>'+queueMove(m)+'</strong><small>'+(v(m.delta)?money(m.delta):'无可比值')+'</small></div>';
   }).join('')+'</div>';
   if(x.recovery)s+=note('最近一次开板前 '+queueMoney(x.recovery.before)+' → 回封时 '+queueMoney(x.recovery.after)+'。恢复比例按两次封单额之比计算。');
   s+=queueTrace(x)+title('开合记录','开板 '+(Number.isInteger(x.count)?x.count:'—')+' 次 · 可见 '+x.opens.length+' 次');
   const canJump=actions.canJump();
   s+='<div class="qEvents">'+(x.sequence.map(e=>{
     const now=e.time.slice(0,5).replace(':','');
     const stamp=canJump&&e.i>=0?button('queueJump',now,e.time,null,'pLink'):e.time;
     return '<div><b class="'+(e.type==='炸板'?'down':'up')+'">'+e.type+'</b> '+stamp+
       '<small>'+esc(e.source)+(e.interval?' · 距上次开板 '+e.interval+' 分':'')+'</small></div>';
   }).join('')||note('未记录可核实的开合时点。'))+'</div>';
   s+=table(['个股','状态','当前封单','1 分变化','3 分变化','5 分变化','可见最大','占流通市值','占成交额','回封恢复','开板次数','最近两次间隔'],rows.map(r=>[
     button('trace',r.code,esc(r.name)+'<small>'+r.code+'</small>',r.code===code,'pLink'),
     r.warnings.length?'<b class="gold">明显衰减</b>':!r.sealed?'<b class="down">已炸</b>':r.count>0?'回封':'在封',
     queueMoney(r.current),...[1,3,5].map(n=>queueMove(r.moves[n])),queueMoney(r.peak),pct(r.floatPct,3),
     pct(r.amountPct,2),pct(r.recovery?.pct),Number.isInteger(r.count)?r.count:'—',
     r.opens.at(-1)?.interval?r.opens.at(-1).interval+' 分':'—'
   ]),'pQuality');
   return s+note('非 ST 涨停及炸板股。开合按可见记录合并，开板间隔按交易分钟计算。分钟内多次开合可能漏记。峰值至少需要 2 个金额样本。无数据保留为“—”。封单变化无法区分成交与撤单。');
 }
 function showQuality(){
   queueModel=QueueModel.analyze(d,tape,list);
   const warnings=queueModel.warnings.length;
   return options('qualityView',{results:'回封统计',queues:'封单衰减与炸板风险'+(warnings?' · '+warnings:'')},qualityView)+
     (qualityView==='queues'?showQueues():showReseals());
 }
 function showReseals(){
   const o=quality.overall;
   const rows=quality.rows.filter(r=>gate==='all'||(gate==='sealed'?r.sealed:gate==='near'?!r.sealed&&v(r.gap)&&r.gap<=1:gate==='again'?r.reopened:!r.sealed))
   .sort((a,b)=>(a.gap??Infinity)-(b.gap??Infinity)||b.count-a.count);
   const metric=[['板池回封率',pct(o.pct),o.sealed+' / '+o.total+' 家']];
   for(const t of [5,10,30]){
     const g=o.windows[t];
     metric.push([t+' 分内回封',pct(g.pct),ratio(g)+(g.pending?' · 未满 '+g.pending:'')]);
   }
   const g=o.stable10;
   let s=metrics(metric)+title('分钟可见开板 '+o.observed+' 家','有分时 '+o.lines+'/'+o.total+' 家')+
    '<div class="pNote">回封后再开 <b>'+o.reopened+' / '+o.back+' · '+fraction(o.reopened,o.back)+'</b>　回封后 10 分内未再开 <b>'+ratio(g)+' · '+pct(g.pct)+'</b></div>'+
    options('gate',{all:'全部',sealed:'已回封',broken:'未回封',near:'距板≤1%',again:'回封再开',groups:'题材排名'},gate);
   if(gate==='groups'){
     s+=table(['主概念','板池回封','回封率','5 分内','10 分内','30 分内'],quality.groups.map(x=>[
       theme(x.group),x.sealed+'/'+x.total,pct(x.pct),...[5,10,30].map(t=>pct(x.windows[t].pct))]));
   }else{
     const x=rows.find(r=>r.code===code)||rows[0];
     if(x){
       code=x.code;
       s+=title(x.name+' · '+x.group,button('stock',x.code,'查看分时 ↗',null,'pLink'))+
         '<div class="queueFacts">首封 '+esc(x.first||'—')+'　末封 '+esc(x.last||'—')+'　封单 '+(x.sealed&&v(x.fund)?dec(x.fund/1e4,0)+' 万':'—')+
         '　占总市值 '+pct(x.capPct,3)+'　占流通市值 '+pct(x.fundPct,3)+'　'+
         button('qualityView','queues','查看封单衰减 ↗',null,'pLink')+'</div>';
       const q=queueModel.rows.find(r=>r.code===x.code);
       if(q)s+=queueTrace(q);
     }
     s+=table(['个股','状态','开板次数','首次开板','首次回封','最近打开','距板涨幅','封单 / 总市值'],rows.map(x=>[
       button('trace',x.code,esc(x.name)+'<small>'+x.code+'</small>',x.code===code,'pLink'),x.sealed?'<b class="up">已回封</b>':'未回封',x.count,x.openedAt||'—',x.backAt||'—',v(x.openMinutes)?x.openMinutes+' 分':'—',pct(x.gap,2),pct(x.capPct,3)
     ]),'pQuality');
   }
   return s+note('板池按当前状态计数。时间和速度按分钟价可见的首次开板、首次回封统计，各窗口仅纳入观察满对应时长的股票，午休不计时。“最近打开”取最近一次开板至回封或最新分时的时长。分钟内开合可能漏记。');
 }
 function showEvents(){
   const found=list.filter(e=>(filter==='all'||e.category===filter)&&
     [e.title,e.text,e.value,e.label].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
   const icons={pool:'板',open:'封',theme:'题',flow:'资',etf:'基'};
   return options('filter',filterNames,filter)+
    '<div class="pSearch"><input type="search" id="eventFind" placeholder="搜索个股、板块、事件" aria-label="搜索异动" value="'+esc(query)+'"><span>'+found.length+' 条 · 时间倒序</span></div>'+
    '<div class="eventList pScroll">'+(found.map(e=>button('event',list.indexOf(e),
       '<time'+(actions.canJump()&&idx(e.time.slice(0,5).replace(':',''))>=0?' data-seek="'+e.time.slice(0,5).replace(':','')+'" title="回放到此刻"':'')+'>'+e.time+'</time><em class="'+e.tone+'">'+icons[e.category]+'</em><strong>'+esc(e.title)+'</strong><b class="'+e.tone+'">'+e.label+'</b><span>'+esc(e.text)+'</span><small>'+esc(e.source)+' ›</small>',null,'pEvent')).join('')||empty('没有符合条件的记录'))+'</div>'+
    note((actions.canJump()?'点蓝色时间回放到该分钟。':'')+'点异动查看个股、题材、资金或 ETF。首封、末封取板池时间，分钟价和封单快照显示可观察到的变化，同股同类同分钟合并。集中首封按同主概念 5 分钟内至少 3 家统计。每 5 分钟展示两侧新出现的连续三段同向、每段至少 500 万且合计幅度最大的一项。'+
    (funds?.rows?.some(x=>x.events!=null)?'':'当日暂无可比的 ETF 放量数据。'));
 }
 function paintFlow(){
   const el=$('pDual'),s=d.sectors.find(x=>String(x.id)===sector);if(!el||!s)return;
   const series=[['money','累计主力净额','blue',1e8,'亿'],['line','板块强度','gold',1,'']].map(([k,name,c,div,unit])=>{
      const data=times.map((time,i)=>i<=idx(d.stamp)&&v(s[k]?.[time])?s[k][time]/div:null),raw=data.filter(v);
      const lo=raw.length?Math.min(...raw):0,hi=raw.length?Math.max(...raw):1;
      return {data,name,c,div,unit,lo,hi,raw};
   });
   const w=Math.max(el.clientWidth,260),h=133,left=51,right=w-48,x=i=>left+(right-left)*i/240;
   let svg='';
   for(let j=0;j<3;j++)svg+='<path d="M'+left+' '+(11+j*48)+'H'+right+'" stroke="var(--line)" stroke-dasharray="3 3"/>';
   series.forEach(({data,c,div,lo,hi,raw},k)=>{
     if(!raw.length)return;
     const y=p=>hi===lo?59:107-96*(p-lo)/(hi-lo);
     for(const val of new Set([lo,hi]))svg+='<text x="'+(k?right+5:left-6)+'" y="'+(y(val)+4)+'" text-anchor="'+(k?'start':'end')+'" fill="var(--'+c+')">'+dec(val,div===1?0:2)+'</text>';
     let path='',prev=-20;
     const stride=data.some((n,i)=>v(n)&&i%5&&i!==idx(d.stamp))?1:5;
     data.forEach((p,i)=>{
       if(!v(p)||stride===5&&i%5&&i!==idx(d.stamp))return;
       path+=(i-prev<=stride?'L':'M')+dec(x(i))+' '+dec(y(p))+' ';prev=i;
     });
     svg+='<path d="'+path+'" fill="none" stroke="var(--'+c+')" stroke-width="1.8"/>';
   });
   for(const i of [0,120,240])svg+='<text x="'+x(i)+'" y="128" fill="var(--muted)" text-anchor="middle">'+(i===120?'11:30 / 13:00':clock(times[i]))+'</text>';
   el.innerHTML='<div class="pLegend"></div><svg viewBox="0 0 '+w+' '+h+'">'+svg+'<path stroke="var(--muted)" stroke-dasharray="2 3"/></svg>';
   const show=i=>{
     el.firstChild.innerHTML=clock(times[i])+series.map(({data,name,c,div,unit})=>'<b style="color:var(--'+c+')">'+name+' '+dec(data[i],div===1?0:2)+unit+'</b>').join('');
     el.lastChild.lastChild.setAttribute('d','M'+x(i)+' 10V109');
   };
   const end=idx(d.stamp);show(end);
   el.onpointerdown=el.onpointermove=e=>{
     const n=Math.max(0,Math.min(end,Math.round((e.clientX-el.getBoundingClientRect().left-left)*240/(right-left))));
     const i=v(series[0].data[n])?n:Math.min(end,Math.round(n/5)*5);show(i);
   };
   el.onpointerleave=()=>show(end);
 }
 function paintTrace(){
   if(!$('pSingle'))return;
   const x=queueModel?.rows.find(r=>r.code===code);
   const c=x&&QueueModel.chart(d,x,lines?.[code]);
   if(c)actions.plot('pSingle',[{name:c.label,v:c.points,c:c.c}],c.unit,c.precision,c.unit==='%');
 }
 function paint(keep=false){
   if(!modal.open)return;
   const y=keep?modal.scrollTop:0,prev=panel.querySelector('.pScroll'),top=keep?prev?.scrollTop:0,left=keep?prev?.scrollLeft:0;
   const active=document.activeElement,typing=active.id==='eventFind';
   const caret=typing?active.selectionStart:0,ds=active.dataset;
   $('pulseTabs').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.val===view));
   $('pulseTime').textContent=d.day+'　'+(d.stamp?clock(d.stamp):'');
   panel.innerHTML=({ladder:showLadder,persist:showFlow,quality:showQuality,events:showEvents})[view]();
   if(view==='persist')paintFlow();
   if(view==='quality')paintTrace();
   const scroll=panel.querySelector('.pScroll');
   if(scroll){scroll.scrollTop=top||0;scroll.scrollLeft=left||0}
   const bars=panel.querySelector('.pTrend');if(bars)bars.scrollLeft=bars.scrollWidth;
   modal.scrollTop=y;
   if(typing&&$('eventFind')){
     $('eventFind').focus({preventScroll:true});$('eventFind').setSelectionRange(caret,caret);
   }else if(keep&&ds?.act&&ds.act!=='event'){
     [...panel.querySelectorAll('button')].find(b=>b.dataset.act===ds.act&&b.dataset.val===ds.val)?.focus({preventScroll:true});
   }
 }
 function openQueues(selected=''){
   if(!d)return;
   view='quality';qualityView='queues';queueGate='all';gate='all';code=selected;
   if(!modal.open)modal.showModal();
   paint();
 }
 function choose(k){
   qualityView='results';queueGate='all';
   view=k;bucket='levels';selectedLevel='';gate=filter='all';query=code=sector='';flowKind='in';
   if(!modal.open)modal.showModal();paint();
 }
 function go(act,value,kind){
   if(act==='flow'){
     sector=value;flowKind='all';view='persist';paint();
     if(!flow.rows.some(r=>String(r.id)===value)){
       const x=d.sectors.find(s=>String(s.id)===value);
       if(x){modal.close();actions.theme(x.name)}
     }
   }else{modal.close();actions[act](value,kind)}
 }
 $('impact').addEventListener('click',e=>{
   const b=e.target.closest('[data-pulse]');if(d&&b)choose(b.dataset.pulse);
 });
 modal.addEventListener('click',e=>{
   if(e.target===modal||e.target.closest('#pulseClose')){modal.close();return}
   const btn=e.target.closest('[data-act]');if(!d||!btn)return;
   const {act,val}=btn.dataset;
   if(act==='page')return choose(val);
   const seek=e.target.closest('[data-seek]');
   if(seek&&actions.canJump()){modal.close();actions.seek(seek.dataset.seek);return}
   if(act==='event'){const item=list[+val];if(item)go(item.target,item.value,item.kind);return}
   if(['date','stock','theme','fund'].includes(act))return go(act,val);
   if(act==='flow'){flowKind=val;sector=''}
   if(act==='bucket')bucket=val;
   if(act==='level')selectedLevel=selectedLevel===val?'':val;
   if(act==='line')sector=val;
   if(act==='gate'){gate=val;code=''}
   if(act==='qualityView'){qualityView=val;queueGate='all'}
   if(act==='queueGate'){queueGate=val;code=''}
   if(act==='queueJump'&&actions.canJump()){modal.close();actions.seek(val);return}
   if(act==='trace')code=val;
   if(act==='filter')filter=val;
   paint(['line','trace'].includes(act));
 });
 modal.addEventListener('change',e=>{
   if(e.target.id==='queuePick'){code=e.target.value;paint(true);$('queuePick')?.focus({preventScroll:true})}
 });
 modal.addEventListener('input',e=>{if(e.target.id==='eventFind'){query=e.target.value;
   const tpl=document.createElement('template');tpl.innerHTML=showEvents();
   panel.querySelector('.eventList').replaceWith(tpl.content.querySelector('.eventList'));
   panel.querySelector('.pSearch span').textContent=tpl.content.querySelector('.pSearch span').textContent;}});
 window.addEventListener('resize',()=>{if(modal.open){paintFlow();paintTrace()}});
 function redraw(touched){
   list=events(d,quality,funds,flowLog,tape.events);
   actions.notify?.();
   compact();
   if(touched===view||view==='events'||!touched)paint(true);
 }
 function calcFlows(snap){
   if(d!==snap)return;
   flow=flows(d.sectors,d.stamp);
   flowLog=flowEvents(d.sectors,d.stamp);
   redraw('persist');
 }
 function refresh(snap,quotes,api){
   if(snap.day!==d?.day)clear();
   if(snap!==d)sample=bundle=funds=null;
   d=snap;lines=quotes;actions=api;
   PulseFeed.capture(snap);
   ladder=Ladder.analyze(sample,d,bundle);
   quality=Reseal.analyze(d,lines);
   tape=PulseFeed.series(d);
   flow=flows(d.sectors,d.stamp);
   flowLog=flowEvents(d.sectors,d.stamp);
   redraw();
   PulseFeed.history().then(value=>{
     if(d===snap&&value&&value!==history){history=value;if(view==='ladder')paint(true)}
   }).catch(()=>{});
   PulseFeed.loadTape(d).then(()=>{
     if(d!==snap)return;tape=PulseFeed.series(d);redraw('quality');
   }).catch(()=>{});
 }
 function refreshLines(snap){
   clearTimeout(timer);
   timer=setTimeout(()=>{if(d===snap){quality=Reseal.analyze(d,lines);redraw('quality')}},260);
 }
 function updateSample(snap,g,data){
   if(snap!==d)return;
   sample=g;bundle=data;ladder=Ladder.analyze(g,d,data);actions.notify?.();actions.sample(g?.up?.rows||[],g,ladder);compact();
   if(view==='ladder')paint(true);
 }
 function etf(snap,value){if(snap===d&&value.day===d.day){funds=value;redraw('events')}}
 function clear(){
   if(modal.open)modal.close();
   clearTimeout(timer);d=sample=bundle=funds=queueModel=null;list=[];flowLog=[];
 }
 function at(frame,group,api){
   d=frame.snap;lines=frame.lines;actions=api;sample=group;bundle=frame.bundle;funds=frame.etf;
   ladder=Ladder.analyze(group,d,bundle);
   quality=Reseal.analyze(d,lines);tape=PulseFeed.series(d);
   flow=flows(d.sectors,d.stamp);flowLog=flowEvents(d.sectors,d.stamp);redraw();
   if(!history[d.day])PulseFeed.history().then(value=>{if(value)history=value}).catch(()=>{});
   return ladder;
 }
 window.PulseUI={openQueues,refresh,refreshLines,calcFlows,updateSample,etf,clear,at,
   state:snap=>snap===d?{events:list,group:sample,ladder,quality,bundle,tape}:{} };
})();
