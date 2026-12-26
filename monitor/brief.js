// The summary is a projection of the visible window, including replay.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,clock,idx}=node?require('./pulse-model.js'):window.PulseModel;
 const {analyze}=node?require('./queues.js'):window.QueueModel;
 const grid=[...times.slice(0,121),'1300',...times.slice(121)];
 const valid=Number.isFinite;
 const hm=t=>String(t||'').slice(0,5).replace(':','');
 const money=n=>(n>0?'+':n<0?'−':'')+(Math.abs(n)>=1e8?(Math.abs(n)/1e8).toFixed(2)+' 亿':(Math.abs(n)/1e4).toFixed(0)+' 万');
 const sign=n=>(n>0?'+':'')+Math.round(n);
 function gaps(ticks,have){
   const set=new Set(have),out=[];
   let start='',last='';
   function flush(){if(start)out.push(clock(start)+(last===start?'':'–'+clock(last)));start=''}
   for(const t of ticks){
     if(t==='1300')flush();
     if(set.has(t)){flush();continue}
     start||=t;last=t;
   }
   flush();return out;
 }
 function status(ctx,tape,now=Date.now()){
   const {d,etf,journal,alerts}=ctx;
   const {stamp='',day,sectors=[]}=d;
   const pre=stamp<'0930',n=idx(stamp),total=sectors.length;
   const ticks=grid.slice(0,grid.indexOf(stamp)+1),entries=[];
   const add=(name,value,detail,level='ok')=>entries.push({name,value,detail,level});
   const strength=sectors.filter(s=>valid(s.line?.[stamp])).length;
   const net=sectors.filter(s=>valid(s.money?.[stamp])).length;
   const rank=alerts.ranking;
   const level=c=>!total||c<total*.8?'bad':c===total?'ok':'part';
   const ratio=c=>total?c+' / '+total:'缺数据';
   add('板块强度',ratio(strength),'所选时刻有强度值的板块。',level(strength));
   add('板块资金',ratio(net),'所选时刻有累计净额的板块。缺失值不计入排名。',level(net));
   if(rank){
     const full=rank.valid===rank.leaders;
     add('主线分歧',rank.enough?(rank.valid?'可核对 '+rank.valid+' / '+rank.leaders:'暂无可比'):'暂停判断',
       clock(rank.t)+' 起点强度覆盖 '+rank.ranked+' / '+rank.total+'。'+(!rank.enough?'覆盖不足 80%，跳过此窗口。':
       '强度为正的前十板块中，'+rank.valid+' 个有完整的四个净额点和期末强度。'),!rank.enough?'bad':!rank.leaders?'idle':full?'ok':'part');
   }else add('主线分歧','—',ctx.config?.loss?.on===false?'本机规则已关闭。':'等待满 15 个交易分钟。','idle');
   const et=etf?.day===day?hm(etf.stamp):'';
   const e=et&&et<=stamp?etf.rows?.length||0:0;
   const etn=etf?.total||8;
   add('宽基 ETF',e+' / '+etn,e?'分时截至 '+clock(et)+'。':'暂无该时点的分时。',pre?'idle':e===etn&&idx(et)===n?'ok':'part');
   const stocks=(d.stocks||[]).filter(s=>s.kind==='up'&&!s.st);
   const amounts=stocks.filter(s=>valid(s.fund)&&s.fund>=0).length;
   add('封单金额',stocks.length?amounts+' / '+stocks.length:'—','当前非 ST 涨停样本，有金额不代表有连续快照。',!stocks.length?'idle':amounts<stocks.length?'part':'ok');
   const through=ticks.at(-1);
   function monitor(name,arr,started,cloud){
     const have=ticks.filter(t=>arr.includes(t)),last=have.at(-1);
     const lag=cloud&&d.active?20:0;
     const due=ticks.filter(t=>idx(t)<=n-lag);
     const missing=gaps(due,have);
     let label=started?have.length+' / '+ticks.length:'未启用';
     let detail=!started?'该日期早于云端留档。':!through?'等待开盘。':(last?'最近 '+clock(last)+'。':'尚无可核实记录。')+
       (missing.length?'缺 '+missing.slice(0,6).join('、')+(missing.length>6?' 等 '+missing.length+' 段':'')+'。':'')+
       (lag?'盘中预留 20 分钟同步时间。':'');
     if(!through)label='—';
     add(name,label,detail,!started||!through?'idle':missing.length&&!last?'bad':missing.length?'part':!last?'idle':'ok');
   }
   const started=day>='2026-12-28';
   monitor('云端封单 · 分钟',tape.cloud,started,true);
   monitor('云端预警 · 分钟',Object.keys(journal.cloud?.byMinute||{}),started,true);
   monitor('本机预警 · 分钟',Object.keys(journal.local?.byMinute||{}),true,false);
   if(!journal.local?.minutes)entries.at(-1).level='idle';
   if(started&&/暂时无法/.test(journal.status||''))add('预警同步','连接异常','本次读取失败，已保留最近可用记录。','bad');
   if(journal.failed)add('浏览器存储','写入异常','本机记录可能随刷新丢失。','bad');
   const seconds=Math.floor((now-Date.parse(d.updated))/1000);
   if(d.active&&!d.replay&&Number.isFinite(seconds)&&seconds>=0){
     add('最近取数',seconds+' 秒前','浏览器刷新时间与上游行情时标可能有差异。',seconds>90?'bad':seconds>35?'part':'ok');
   }
   if(d.stale)add('行情时标','有延迟',String(d.stale),'bad');
   const failed=entries.some(x=>x.level==='bad');
   const partial=entries.some(x=>x.level==='part');
   const label=failed?'有缺口':partial?'部分可用':pre?'竞价中':'已核对';
   return {entries,total,strength,net,failed,partial,label,enough:total>0&&strength>=.8*total&&net>=.8*total};
 }

 function summarize(ctx,span,watch=[],pair=null){
   const {d,alerts,events=[],rows=[]}=ctx;
   const end=idx(d.stamp),items=[];
   const add=(tag,headline,detail,view,theme='')=>items.push({tag,headline,detail,view,theme});
   if(end<0){
     add('竞价','等待开盘后的连续报价','竞价期间可先看强势板块与竞价涨停名单。','auction');
     return items;
   }
   const near=t=>idx(t)>=0&&idx(t)>end-span&&t<=d.stamp;
   const recent=alerts.log.filter(e=>near(e.stamp));
   const names=new Map(watch.map(s=>[s.code,s.name]));
   if(names.size){
     const queue=analyze(d,ctx.tape||{ranks:new Map()},events);
     const warn=queue.warnings.filter(s=>names.has(s.code));
     if(warn.length)add('关注',warn.length+' 只关注股封单衰减',warn.slice(0,5).map(x=>x.name+' · '+x.warnings.join('/')+' 分钟').join('，'),'watch');
   }
   const movements=events.filter(e=>e.target==='stock'&&near(hm(e.time)));
   const my=movements.filter(e=>names.has(e.value)).sort((a,b)=>b.time.localeCompare(a.time));
   if(my.length)add('关注',my[0].title+' '+my[0].label+' · '+my[0].time.slice(0,5),'区间内关注股共 '+my.length+' 次异动，点击查看监控池。','watch');
   // Follow only the most recent divergence of each sector, using the exact minute.
   const seen=new Set(),recoveries=[];
   for(const a of alerts.log){
     if(a.stamp>d.stamp||idx(a.stamp)<end-span||idx(a.stamp)<0)continue;
     if(a.k!=='loss'||seen.has(a.theme))continue;
     seen.add(a.theme);
     const s=d.sectors?.find(s=>s.name===a.theme);
     const values=[s?.line?.[a.stamp],s?.line?.[d.stamp],s?.money?.[a.stamp],s?.money?.[d.stamp]];
     if(!values.every(valid))continue;
     const delta=values[1]-values[0],flow=values[3]-values[2];
     if(a.stamp!==d.stamp&&delta>=100&&flow>=5e6)recoveries.push({a,delta,flow});
   }
   if(recoveries.length){
     const {a,delta,flow}=recoveries.sort((x,y)=>y.flow-x.flow)[0];
     add('回流',a.theme+'分歧后强度回升 '+sign(delta)+' 点',
       clock(a.stamp)+' 触发分歧至今，净额 '+money(flow)+'。按当前阈值重算。','risk');
   }
   if(pair&&pair.minutes===span&&pair.inflow>0&&pair.outflow<0)
     add('对流',pair.a+' '+money(pair.inflow)+'，'+pair.b+' '+money(pair.outflow),
       '两板块同期净额反向变化，无法据此追踪同一笔资金。','pair');
   const map=new Map();
   for(const e of movements)if(e.label==='首封'&&e.text&&e.text!==e.value&&e.text!=='未分类'){
     if(!map.has(e.text))map.set(e.text,new Set());
     map.get(e.text).add(e.value);
   }
   const burst=[...map].sort((a,b)=>b[1].size-a[1].size)[0];
   if(burst&&burst[1].size>=2)add('题材',burst[0]+' 新增 '+burst[1].size+' 只首封','按主概念和股票代码去重。点击查看龙头与跟风股。','leaders',burst[0]);
   const count=label=>new Set(movements.filter(e=>e.label===label).map(e=>e.value)).size;
   const opens=count('炸板'),backs=count('回封');
   if(opens||backs)add('封板',opens+' 只炸板，'+backs+' 只回封','区间内两类事件分别按个股去重，同一股票可同时计入。','queues');
   const k=end-span,i=end+(d.stamp>='1300'?1:0);
   const from=k>120?k+1:k;
   const trend=d.trend?.SZ||[];
   if(k>=0&&valid(trend[i+15])&&valid(trend[from+15])){
     const diff=trend[i+15]-trend[from+15];
     add('广度','上涨家数 '+sign(diff)+' 家',clock(times[k])+' 至 '+clock(d.stamp)+'，上涨家数由 '+trend[from+15]+' 变为 '+trend[i+15]+'。','compare');
   }
   if(recent.length)add('预警',recent.length+' 条规则信号，最近为'+recent[0].label,clock(recent[0].stamp)+' '+recent[0].text+'。依据可用分时重算。','risk');
   const field=span===5?'a':span===15?'b':'c';
   const f=rows.filter(x=>valid(x[field])&&Math.abs(x[field])>=5e6).sort((a,b)=>Math.abs(b[field])-Math.abs(a[field]))[0];
   if(f&&!pair&&rows.filter(x=>valid(x[field])).length>=.8*d.sectors.length)add('资金',f.name+' 区间净额 '+money(f[field]),'当前 '+rows.filter(x=>valid(x[field])).length+' 个可比板块中，净额绝对值最大。','migration',f.name);
   if(!items.length)add('盘面','暂未发现可核实的区间变化','查看各项数据截至时间和缺失区间。','health');
   return items;
 }
 if(node){module.exports={status,gaps,summarize};return}
 const $=id=>document.getElementById(id),modal=$('dailyPanel'),main=$('dailyContent');
 let ctx,screen='brief',span=15,items=[],health,pair,elapsed;
 function model(){
   health=status(ctx,PulseFeed.coverage(ctx.d.day,ctx.d.stamp));
   pair=health.enough?DeskPair.highlight(ctx.d,ctx.rows,span):null;
   items=summarize(ctx,span,DeskWatch.brief(),pair);
   if(!health.enough&&idx(ctx.d.stamp)>=0)items.unshift({tag:'覆盖',headline:'板块数据不足，暂停全市场对流判断',detail:'当前强度 '+health.strength+' / '+health.total+'，净额 '+health.net+' / '+health.total+'。',view:'health'});
   if(ctx.d.stale)items.unshift({tag:'延迟',headline:'行情有延迟，以下为最后一次可用盘面',detail:String(ctx.d.stale),view:'health'});
 }
 function label(){
   const e=$('healthOpen');
   e.dataset.state=health.failed?'bad':health.partial?'part':'ok';
   $('healthLine').textContent=health.label;
   e.title='强度 '+health.strength+' / '+health.total+' · 净额 '+health.net+' / '+health.total;
   const top=items.slice(0,2).map(x=>x.headline).join('　·　');
   $('briefLine').textContent=(idx(ctx.d.stamp)>=0?'近 '+span+' 分　':'')+top;
   $('briefOpen').title=top;
 }

 function paint(){
   if(!ctx||!modal.open)return;
   const esc=ctx.esc;
   $('briefTime').textContent=ctx.d.day+'　'+(ctx.d.stamp?clock(ctx.d.stamp):'—');
   $('briefTab').setAttribute('aria-pressed',screen==='brief');
   $('healthTab').setAttribute('aria-pressed',screen==='health');
   const scroll=main.scrollTop;
   if(screen==='brief'){
     main.innerHTML='<div class="deskBar"><b>最近变化</b>'+[5,15,30].map(t=>'<button class="deskChip" data-span="'+t+'" aria-pressed="'+(t===span)+'">'+t+' 分钟</button>').join('')+'</div>'+
       '<div class="briefEvents">'+items.map((x,i)=>'<button data-eventidx="'+i+'"><span>'+esc(x.tag)+'</span><div><strong>'+esc(x.headline)+'</strong><small>'+esc(x.detail)+'</small></div><b>›</b></button>').join('')+'</div>'+
       '<p class="deskNote">按所选时刻可见的最近 '+span+' 个交易分钟汇总。回流取分歧后强度回升至少 100 点、净流入至少 500 万元的板块中净流入最多者。封单衰减显示当前 1、3、5 分钟信号。缺失时段不推算，点击任一行查看详情。</p>';
   }else{
     main.innerHTML='<div class="healthList">'+health.entries.map(x=>'<div data-state="'+x.level+'"><span><i></i>'+esc(x.name)+'</span><strong>'+esc(x.value)+'</strong><small>'+esc(x.detail)+'</small></div>').join('')+'</div>'+
       '<p class="deskNote">此处按实际采样点计数，11:30 与 13:00 分开显示，预警规则按交易分钟计算时两者合并。云端按默认规则采集，约每 15 分钟同步。本机仅统计开启看板期间，预警覆盖表示当分钟至少有一条规则可核对。点击下方查看各规则的缺口。</p>'+
       '<button class="deskChip" data-gorisk>查看预警覆盖 ›</button>';
   }
   main.scrollTop=scroll;
 }
 function open(which){
   if(!ctx)return;
   screen=which;model();label();
   if(!modal.open)modal.showModal();
   main.scrollTop=0;paint();
 }
 $('briefTab').onclick=$('briefOpen').onclick=()=>open('brief');
 $('healthTab').onclick=$('healthOpen').onclick=()=>open('health');
 $('briefClose').onclick=()=>modal.close();
 modal.onclick=e=>{if(e.target===modal)modal.close()};
 main.onclick=e=>{
   const el=e.target.closest('button');if(!ctx||!el)return;
   if(el.dataset.span){span=+el.dataset.span;model();label();paint();return}
   const x=el.hasAttribute('data-gorisk')?{view:'risk'}:items[+el.dataset.eventidx];
   if(!x)return;
   if(x.view==='health')return open('health');
   modal.close();
   if(x.view==='queues')return ctx.openQueues();
   if(x.view==='pair'&&pair){
     DeskPair.open(pair.a,pair.b,ctx.d.day,span);
     return ctx.navigate('migration');
   }
   if(x.theme)return ctx.inspect(x.theme,x.view);
   ctx.navigate(x.view);
 };
 function update(data){
   ctx=data;model();label();paint();$('briefStrip').hidden=false;
   if(!elapsed)elapsed=setInterval(()=>{
     if(ctx?.d.active&&!document.hidden){
       health=status(ctx,PulseFeed.coverage(ctx.d.day,ctx.d.stamp));
       label();if(screen==='health')paint();
     }
   },10000);
 }
 function clear(){
   ctx=null;clearInterval(elapsed);elapsed=null;
   if(modal.open)modal.close();$('briefStrip').hidden=true;
 }
 window.DeskBrief={update,clear};
})();
