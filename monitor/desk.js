(() => {
 'use strict';
 const $=id=>document.getElementById(id),ok=Number.isFinite;
 const labels={overview:'盘面全景',watch:'重点监控',migration:'资金迁移',leaders:'龙头跟风',risk:'风险预警',compare:'同期对照',auction:'集合竞价',life:'主线生命周期',style:'市场风格'};
 const paths={
   overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
   watch:'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z',
   style:'M3 21h18M5 16V9h3v7H5zm6 0V3h3v13h-3zm6 0v-5h3v5z',
   migration:'M3 7h17m-5-5 5 5-5 5M21 17H4m5-5-5 5 5 5',
   leaders:'M3 19h18M3 6l5 6 4-9 4 9 5-6-2 10H5Z',
   risk:'M3 18h18l-2-4V9a7 7 0 0 0-14 0v5ZM10 21h4',
   compare:'M3 20h18M6 16V8m6 8V3m6 13v-5',
   auction:'M6 18a9 9 0 1 1 12 0M3 21h18M12 5v6l4 2',
   life:'M2 13h5l3-9 4 16 3-11 2 4h3'
 };
 const nav=$('deskNav'),page=$('deskPage'),body=$('deskBody'),bar=$('deskSignal');
 const initial=new URLSearchParams(location.search).get('panel');
 let view=Object.hasOwn(labels,initial)?initial:'overview';
 const pref='hub:monitor-risk-v1';
 let saved;
 try{saved=JSON.parse(localStorage.getItem(pref))}catch{}
 let config=AlertModel.settings(saved?.config),flash=saved?.flash!==false,sound=false,audio=null;
 let ctx,history={},book={},cached,until=0,index=[],nextIndex=0,loading=false,loaded=null;
 let sort='b',asc=false,filt='',query='',stage='',picked='',daySeen='',seen=new Set(),quiet='',manual=!!initial;
 const icons=k=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
 nav.innerHTML=Object.keys(labels).map(k=>'<button data-viewkey="'+k+'">'+icons(k)+'<span>'+labels[k]+'</span><small></small></button>').join('');
 const buttons=Object.fromEntries([...nav.children].map(b=>[b.dataset.viewkey,b]));
 const component=()=>({style:window.DeskStyle,watch:window.DeskWatch,compare:window.DeskCompare,leaders:window.DeskLeaders,risk:window.DeskRisk,auction:window.DeskAuction})[view];
 const sign=(n,p=0)=>ok(n)?(n>0?'+':'')+n.toLocaleString('en-US',{maximumFractionDigits:p,minimumFractionDigits:p}):'—';
 const tint=n=>!ok(n)||!n?'':n>0?'up':'down';
 const cell=(n,scale=1,p=0)=>'<span class="'+tint(n)+'">'+sign(ok(n)?n/scale:null,p)+'</span>';
 const money=n=>cell(n,1e8,2);
 const esc=s=>ctx.esc(s);
 const chip=(key,value,label,on=false)=>'<button class="deskChip" data-'+key+'="'+esc(value)+'" aria-pressed="'+on+'">'+esc(label)+'</button>';
 const key=Rotation.key;
 const mood=x=>['启动','主线启动','主线回流','二波','高潮','发酵','转入','持续流入','加速流入'].includes(x)?'up':
   ['转出','退潮','集中撤退','持续流出'].includes(x)?'down':['分歧','资金与强度背离'].includes(x)?'gold':'dim';
 const badge=x=>'<span class="themeBadge '+mood(x)+'">'+esc(x)+'</span>';
 const stamp=d=>d.day+'　'+(d.stamp?d.stamp.slice(0,2)+':'+d.stamp.slice(2):'待更新');
 function backTop(){page.scrollTop=0;if(innerWidth<=1080)nav.scrollIntoView({block:'start'})}
 function navigate(next){
   if(!ctx||!Object.hasOwn(labels,next))return;
   if(view!==next){query=filt=stage=sort='';asc=false}
   view=next;manual=true;paint(true);ctx.save();backTop();
   if(next==='overview')document.dispatchEvent(new Event('desk:overview'));
 }
 function inspect(name,next){
   if(!ctx)return;
   picked=key(name);ctx.pickTheme(name);ctx.theme=name;
   stage=query=filt='';
   navigate(next);
 }
 nav.addEventListener('click',e=>{const b=e.target.closest('button');if(b)navigate(b.dataset.viewkey)});
 $('deskBack').onclick=()=>navigate('overview');
 function remember(){try{localStorage.setItem(pref,JSON.stringify({config,flash}))}catch{}}
 function beep(){
   if(!sound||!audio)return;
   const tone=audio.createOscillator(),gain=audio.createGain(),t=audio.currentTime;
   tone.type='sine';tone.frequency.value=785;gain.gain.setValueAtTime(.001,t);
   gain.gain.exponentialRampToValueAtTime(.075,t+.014);gain.gain.exponentialRampToValueAtTime(.001,t+.21);
   tone.connect(gain);gain.connect(audio.destination);tone.start(t);tone.stop(t+.22);
 }
 function toggleSound(){
   try{
     if(!audio)audio=new AudioContext();
     audio.resume().catch(()=>{});sound=!sound;beep();
   }catch{sound=false;window.alert('当前浏览器不支持声音提醒')}
   refresh();
 }
 function signal(){
   const {alerts:a,d}=ctx;
   const live=d.active&&!d.replay&&!d.stale&&d.day===new Date(Date.now()+28800000).toISOString().slice(0,10);
   const fresh=live&&a.now.find(e=>!seen.has(e.id)&&e.i===PulseModel.idx(d.stamp));
   if(live)for(const e of a.now)seen.add(e.id);
   const latest=a.now[0];
   bar.hidden=!live||!latest||quiet===latest.id||view==='risk';
   if(!bar.hidden){
     bar.innerHTML='<button data-alerts>近 5 分钟 '+a.now.length+' 条　<b>'+latest.time+' '+latest.label+'</b>　'+esc(latest.text)+' ›</button><button data-mute aria-label="收起这组预警">×</button>';
   }
   if(fresh&&!document.hidden){
     if(flash)for(const el of [buttons.risk,bar]){el.classList.remove('riskFlash');void el.offsetWidth;el.classList.add('riskFlash')}
     beep();
   }
 }
 bar.onclick=e=>{if(e.target.closest('[data-mute]')){quiet=ctx.alerts.now[0]?.id;bar.hidden=true}else navigate('risk')};
 function refresh(){
   if(!ctx)return;
   const d=ctx.d;
   const benchmark=(d.active?index:book.index?.[d.day])||[];
   Object.assign(ctx,{config,sound,flash,history,inspect,toggleSound,benchmark,
     toggleFlash:()=>{flash=!flash;remember();refresh()},
     setConfig:value=>{config=AlertModel.settings(value);remember();refresh()}});
   ctx.rows=Rotation.scan(d,book);
   const riskEvents=ctx.archived&&d.stamp==='1500'?AlertJournal.closeEvents(ctx,PulseFeed.framesFor(d.day)):ctx.events;
   ctx.alerts=AlertModel.analyze({...ctx,events:riskEvents},config);
   ctx.journal=AlertJournal.record(d,ctx.alerts,config);
   ctx.navigate=navigate;
   ctx.openQueues=code=>PulseUI.openQueues(code);
   DeskWatch.update(ctx);
   DeskBrief.update(ctx);
   signal();
   const best=ctx.rows.filter(r=>ok(r.b)&&r.b>0).sort((a,b)=>b.b-a.b)[0];
   const a=ctx.alerts;
   const subs={overview:d.replay?'分钟回放':d.status,migration:best?best.name+' '+sign(best.b/1e8,2)+' 亿':'等待 15 分钟',
     life:'活跃 '+ctx.rows.filter(Rotation.strong).length+' 个',risk:'近 5 分 '+a.now.length+' 条'};
   for(const [k,c] of Object.entries({watch:window.DeskWatch,style:window.DeskStyle,auction:window.DeskAuction,compare:window.DeskCompare,leaders:window.DeskLeaders})){
     try{subs[k]=c?.summary(ctx)||''}catch(e){console.error(k,e)}
   }
   for(const [k,b] of Object.entries(buttons)){
     b.querySelector('small').textContent=subs[k]||'';
     b.title=labels[k]+' · '+(subs[k]||'');
   }
   buttons.risk.classList.toggle('hot',a.now.length>0);
   buttons.risk.dataset.total=String(a.now.length);
   paint(false);
 }
 function paint(reset){
   if(!ctx)return;
   nav.hidden=false;
   const show=view!=='overview';
   document.documentElement.toggleAttribute('data-desk',show);
   for(const [k,b] of Object.entries(buttons))b.setAttribute('aria-pressed',k===view);
   page.hidden=!show;
   if(view==='risk')bar.hidden=true;
   if(!show){body.replaceChildren();return}
   $('deskTitle').textContent=labels[view];
   $('deskDate').textContent=stamp(ctx.d);
   if(reset){body.replaceChildren();body.onclick=body.oninput=body.onchange=body.oncompositionend=null}
   const sc=page.scrollTop;
   const old=[...body.querySelectorAll('.deskTable')].map(el=>[el.scrollLeft,el.scrollTop]);
   if(view==='migration'||view==='life')drawRotation();
   else component()?.render(body,ctx);
   if(!reset){
     page.scrollTop=sc;
     body.querySelectorAll('.deskTable').forEach((el,i)=>{if(old[i]){el.scrollLeft=old[i][0];el.scrollTop=old[i][1]}});
   }
 }
 async function historyFor(d){
   if(!cached||Date.now()>until){
     until=Date.now()+180000;
     cached=fetch('./impact-data/rotation.json',{cache:'no-cache',credentials:'omit',signal:AbortSignal.timeout(12000)})
       .then(r=>r.ok?r.json():null).catch(()=>{until=Date.now()+15000;return null});
   }
   for(const source of [window.DeskStyle,window.DeskAuction,window.AlertJournal]){
     Promise.resolve().then(()=>source?.load?.(d)).then(()=>{
       if(ctx?.d.day===d.day)refresh();
     }).catch(e=>console.warn('专题数据暂不可用',e));
   }
   const results=await Promise.allSettled([cached,Replay.history()]);
   book=results[0].value||book;history=results[1].value||history;
   if(ctx?.d.day===d.day)refresh();
 }
 async function readIndex(d){
   if(!d.active||d.stale||d.replay||loading||Date.now()<nextIndex||d.stamp<'0930')return;
   loading=true;nextIndex=Date.now()+40000;
   try{
     const res=await fetch('https://web.ifzq.gtimg.cn/appstock/app/minute/query?code=sh000001',{cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(7500)});
     const data=(await res.json()).data.sh000001.data;
     if(ctx?.d.day!==d.day||data.date!==d.day.replaceAll('-',''))return;
     const row=[];
     for(const raw of data.data){
       const [t,v]=raw.trim().split(/\s+/);if(t==='1300')continue;
       if(t!==PulseModel.times[row.length]||!ok(+v)||+v<=0)return;
       row.push(+v);
     }
     if(row.length>=index.length){index=row;refresh()}
   }catch{}finally{loading=false}
 }
 function update(data){
   if(ctx?.theme!==data.theme) picked='';
   ctx=data;
   const d=ctx.d;
   if(!manual&&view==='auction'&&d.active&&d.stamp>='0930')view='overview';
   if(d.day!==daySeen){
     seen.clear();quiet='';daySeen=d.day;index=[];nextIndex=0;
     if(!manual&&d.active&&d.status==='集合竞价')view='auction';
   }
   if(loaded!==d){
     const old=loaded;
     loaded=d;
     if(!d.replay||!old||old.day!==d.day)historyFor(d);
     readIndex(d);
   }
   refresh();
 }
 function clear(){
   DeskBrief.clear();DeskWatch.clear();ctx=loaded=null;body.replaceChildren();body.onclick=body.oninput=body.onchange=body.oncompositionend=null;bar.hidden=page.hidden=nav.hidden=true;
   document.documentElement.removeAttribute('data-desk');
 }
 window.MonitorDesk={update,clear,panel:()=>view==='overview'?'':view};


 function drawRotation(){
   const rows=ctx.rows,life=view==='life';
   const focus=document.activeElement?.id==='themeQuery',caret=focus?$('themeQuery').selectionStart:0;
   const focusRow=rows.find(r=>key(r.name)===(picked||key(ctx.theme)));
   const options=life?['启动','发酵','高潮','分歧','退潮','二波','活跃','观察','样本不足']:
     ['主线启动','主线回流','加速流入','持续流入','转入','转出','资金与强度背离','集中撤退','持续流出'];
   const test=(r,k)=>!k||(life?r.stage===k:r.tags.includes(k));
   const current=life?stage:filt;
   let html='<div class="deskBar rollBar"><input type="search" placeholder="查题材" aria-label="按名称或代码筛选题材" id="themeQuery" value="'+esc(query)+'">'+
     chip('filterby','','全部 '+rows.length,!current)+options.map(k=>chip('filterby',k,k+' '+rows.filter(r=>test(r,k)).length,current===k)).join('')+'</div>';
   if(!rows.length){body.innerHTML='<p class="deskNote">当前时点没有可核实的板块强度数据。</p>';return}
   const chosen=rows.filter(r=>test(r,current)&&(!query||key(r.name).includes(key(query))||r.id.includes(query)));
   const cols=life?{rank:'排名',strength:'强度',up:'涨停',broken:'未封',height:'板高',count:'近 5 日活跃',net:'净额 / 亿'}:
     {a:'5 分',b:'15 分',c:'30 分',move:'5 分强度Δ',long:'15 分强度Δ',net:'全天 / 亿'};
   const field=Object.hasOwn(cols,sort)?sort:life?'rank':'b',direction=field===sort?asc:field==='rank';
   chosen.sort((a,b)=>!ok(a[field])||!ok(b[field])?Number(ok(b[field]))-Number(ok(a[field])):
     (a[field]-b[field])*(direction?1:-1)||a.rank-b.rank);
   const heading=Object.entries(cols).map(([k,label])=>'<th><button data-orderby="'+k+'">'+label+(k===field?(direction?' ↑':' ↓'):'')+'</button></th>').join('');
   const selected=chosen.includes(focusRow)?focusRow:chosen[0]||focusRow||rows[0];
   const line=r=>'<tr data-choose="'+esc(r.id)+'" class="'+(r.id===selected.id?'rollOn':'')+'"><th><button data-choose="'+esc(r.id)+'">'+esc(r.name)+'</button></th>'+
     Object.keys(cols).map(k=>'<td>'+(['a','b','c','net'].includes(k)?money(r[k]):['long','move'].includes(k)?cell(r[k]):
       k==='count'?r.days.slice(-5).filter(x=>x&&x.n>=40).length?r.count+' / '+r.days.slice(-5).filter(x=>x&&x.n>=40).length:'—':
       k==='height'&&!r.height?'—':r[k])+'</td>').join('')+
     '<td>'+(life?badge(r.stage):r.tags.length?r.tags.map(badge).join(' '):'—')+'</td></tr>';
   const r=selected;
   const table='<section class="rollList"><div class="deskBar"><b>'+ (life?'题材阶段':'资金变化 · 亿元')+'</b><span class="deskNote">匹配 '+chosen.length+' 个 · '+
     (life?'强度排名 '+rows.length+'/'+ctx.sectors.length:'15 分钟可比 '+rows.filter(x=>ok(x.b)).length+'/'+ctx.sectors.length)+'</span></div>'+
     '<div class="deskTable"><table><thead><tr><th>板块</th>'+heading+'<th>状态</th></tr></thead><tbody>'+chosen.map(line).join('')+'</tbody></table>'+
     (!chosen.length?'<p class="deskNote">没有匹配项，可切换筛选或清空搜索。</p>':'')+'</div></section>';
   let side='<aside class="rollSide"><div class="deskBar"><h2>'+esc(r.name)+'</h2>'+badge(r.stage)+'<span class="dim">强度第 '+r.rank+' 名</span></div><p class="deskNote">'+r.reason+'。涨停 '+r.up+' 家，未封 '+r.broken+' 家。</p>'+
     '<div class="deskBar">'+chip('viewtheme','leaders','查看龙头跟风 ↗')+chip('viewtheme',life?'migration':'life',life?'看资金迁移 ↗':'看生命周期 ↗')+'</div>';
   if(life){
     const hist=r.days.concat(r),names=r.dates.concat(ctx.d.day);
     side+='<div class="deskTable"><table><thead><tr><th>交易日</th><th>阶段</th><th>强度</th><th>涨 / 炸</th><th>净额 / 亿</th></tr></thead><tbody>'+
       hist.map((s,i)=>'<tr><td>'+names[i].slice(5)+(i===hist.length-1?' · 当前':'')+'</td>'+
         (s?'<td>'+badge(Rotation.phase(s,hist.slice(0,i))[0])+'</td><td>'+s.strength+'</td><td>'+s.up+' / '+s.broken+'</td><td>'+money(s.net)+'</td>':'<td colspan="4">缺档</td>')+'</tr>').reverse().join('')+
       '</tbody></table></div>';
   }else{
     side+='<div class="deskTiles">'+r.legs.map((v,i)=>'<div><span>'+(r.points[i]?r.points[i]+'–'+r.points[i+1]:'等待区间')+'</span><b>'+money(v)+'</b><small>净额 · 亿</small></div>').join('')+'</div>'+
       '<div class="deskBar"><b>当日累计净额</b><span>'+money(r.net)+' 亿</span></div><div class="chart" id="migrationCurve"></div>'+
       '<div class="deskBar"><b>板块强度</b><span>'+r.strength+'</span></div><div class="chart" id="strengthCurve"></div>';
   }
   const note=life?'当前阶段按所选时点和前序收盘记录计算。强度为正、排名前 10% 且主概念至少 2 家涨停视为活跃，少于 40 个可比板块时不判阶段。':
     '金额为同板块区间累计净额之差。题材成分有重叠，流入流出无法证明同一笔资金的去向。点击板块查看连续三个 5 分钟区间。';
   const detail=life?'二波要求前期活跃、上日非活跃、当前再度活跃且净流入。高潮要求前三且涨停至少 5 家、未封不超过一半。连续活跃且家数和强度均未下降为发酵。新进入活跃为启动。近期活跃但退出前列、涨停不足 2 家且资金流出为退潮。近期走弱、开板承压或流出时可标记分歧。过去记录逐日计算，盘中结果会变化。':
     '连续三段每段至少 500 万同向为持续，逐段递增为加速。相邻两个 15 分钟区间正负切换且均达 500 万为转入或转出，近 5 日活跃题材转入记为主线回流。15 分钟净额变动至少 500 万、强度变动至少 100 点且方向相反为资金与强度背离。同向走强且由非活跃进入活跃为主线启动。流出至少 3000 万且强度下降至少 300 点为集中撤退。';
   html+='<p class="deskNote">'+note+'</p><div class="rollGrid">'+table+side+'</aside></div><details class="rollRules"><summary>查看判定条件</summary><p class="deskNote">'+detail+'</p></details>';
   const expanded=body.querySelector('.rollRules')?.open;
   body.innerHTML=(life?'':'<section id="flowPair"></section>')+html;if(expanded)body.querySelector('.rollRules').open=true;
   if(!life){
     DeskPair.render($('flowPair'),ctx);
     const sector=ctx.sectors.find(s=>String(s.id)===r.id);
     const curve=(k,scale)=>Replay.times.map(t=>t<=ctx.d.stamp&&ok(sector?.[k]?.[t])?sector[k][t]/scale:null);
     ctx.plot('migrationCurve',[{name:r.name,c:'blue',v:curve('money',1e8)}],'',2,true);
     ctx.plot('strengthCurve',[{name:r.name,c:'gold',v:curve('line',1)}],'',0,true);
   }
   body.oninput=e=>{if(e.target.id==='themeQuery'&&!e.isComposing){query=e.target.value;drawRotation()}};
   body.oncompositionend=e=>{if(e.target.id==='themeQuery'){query=e.target.value;drawRotation()}};
   body.onclick=e=>{
     if(e.target.closest('#flowPair'))return;
     const btn=e.target.closest('button,tr[data-choose]');if(!btn)return;
     const ds=btn.dataset;
     if(ds.viewtheme)return inspect(r.name,ds.viewtheme);
     if(ds.choose){
       const sel=rows.find(s=>s.id===ds.choose);
       if(sel){picked=key(sel.name);ctx.pickTheme(sel.name);if(innerWidth<1070)body.querySelector('.rollSide').scrollIntoView({block:'nearest'})}
       return;
     }
     if(ds.orderby){asc=sort===ds.orderby?!asc:ds.orderby==='rank';sort=ds.orderby}
     if(ds.filterby!==undefined){if(life)stage=ds.filterby;else filt=ds.filterby}
     drawRotation();
   };
   if(focus){$('themeQuery').focus({preventScroll:true});$('themeQuery').setSelectionRange(caret,caret)}
 }
})();
