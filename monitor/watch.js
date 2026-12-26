// Private lists live only in this browser. Only a public security symbol goes
// to the price feed. Do not serialise a watch group or holding into the route.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times}=node?require('./cycle.js'):window.MarketCycle;
 const valid=Number.isFinite,positive=v=>valid(v)&&v>0;
 const codeOK=c=>typeof c==='string'&&/^(?:00[0-3]|30[01]|60[0135]|68[89]|[48]\d\d|92\d)\d{3}$/.test(c);
 const dayOK=d=>/^\d{4}-\d\d-\d\d$/.test(d||'');
 const clock=t=>t.slice(0,2)+':'+t.slice(2);
 const hm=t=>t.replace(':','').slice(0,4);
 const key=v=>String(v||'').trim().replace(/概念$/,'').toLowerCase();
 const groups={watch:'自选',holding:'持仓',leader:'龙头'};
 const clean=v=>typeof v==='string'?v.trim().slice(0,40):'';
 function normalize(data){
   const names=new Map(),themes=new Map();
   for(const s of Array.isArray(data?.list)?data.list:[]){
     if(!codeOK(s?.code)||names.has(s.code))continue;
     names.set(s.code,{code:s.code,name:clean(s.name),group:clean(s.group),kind:Object.hasOwn(groups,s.kind)?s.kind:'watch',
       date:dayOK(s.date)?s.date:'',next:dayOK(s.next)?s.next:''});
   }
   for(const n of Array.isArray(data?.themes)?data.themes:[])if(clean(n))themes.set(key(n),clean(n));
   return {list:[...names.values()],themes:[...themes.values()]};
 }
 function parseCodes(v){
   return [...new Set((String(v).match(/(?<!\d)\d{6}(?!\d)/g)||[]).filter(codeOK))];
 }
 function parseDay(result,day,code){
   const symbol=(/^(4|8|92)/.test(code)?'bj':code[0]==='6'?'sh':'sz')+code;
   const doc=result?.data?.[symbol],date=day.replaceAll('-','');
   const raw=(Array.isArray(doc?.data)?doc.data:[doc?.data]).find(r=>String(r?.date)===date);
   if(!codeOK(code)||!dayOK(day)||!raw||!Array.isArray(raw.data))return null;
   const q=doc.qt?.[symbol]||[],same=q[2]===code&&String(q[30]).slice(0,8)===date;
   const prev=positive(+raw.prec)?+raw.prec:same&&positive(+q[4])?+q[4]:null;
   const points=[],amounts={};
   for(const line of raw.data){
     const [t,p,,a]=String(line).trim().split(/\s+/);
     if(!times.includes(t)||!positive(+p))continue;
     points.push([clock(t),+p]);if(a&&valid(+a)&&+a>=0)amounts[t]=+a;
   }
   return {code,day,prev,points,amounts,name:clean(q[1]),limitUp:same&&positive(+q[47])?+q[47]:null};
 }
 function quote(row,ctx,extra,stored){
   const {d}=ctx,stamp=d.stamp,code=row.code;
   const s=ctx.stocks.find(s=>s.code===code);
   const prevStock=ctx.group?.all?.rows?.find(s=>s.code===code);
   const validLine=l=>l?.day===d.day&&l.code===code&&Array.isArray(l.points);
   const other=validLine(extra)?extra:null;
   const line=validLine(ctx.lines?.[code])?ctx.lines[code]:null;
   const points=new Map();
   for(const sheet of [validLine(stored)?stored:null,other,line]){
     for(const p of sheet?.points||[]){
       if(!Array.isArray(p)||typeof p[0]!=='string'||!positive(p[1]))continue;
       const t=hm(p[0]);
       if(t<=stamp&&times.includes(t))points.set(t,p[1]);
     }
   }
   const i=times.indexOf(stamp);
   const j=i-(i>120?1:0)-5,before=points.get(times[j>120?j+1:j]);
   const sample=points.get(stamp);
   const price=[s?.price,sample,prevStock?.price].find(positive)??null;
   const prev=[line?.prev,other?.prev,prevStock?.prev,validLine(stored)?stored.prev:null].find(positive);
   const differs=positive(sample)&&positive(price)&&Math.round(price*100)!==Math.round(sample*100);
   if(positive(price)&&i>=0)points.set(stamp,price);
   const limit=s?.kind!=='down'&&positive(s?.limit)?s.limit:line?.limitUp??other?.limitUp??(validLine(stored)?stored.limitUp:null);
   const pct=positive(price)&&positive(prev)?100*(price/prev-1):s?.pct??prevStock?.pct??null;
   const amount=s?.amount??other?.amounts?.[stamp]??(validLine(stored)?stored.amounts?.[stamp]:null)??null;
   const theme=s?.group||row.group||prevStock?.group||'';
   const sector=theme?ctx.sectors.find(x=>key(x.name)===key(theme)):null;
   const gap=positive(limit)&&positive(price)&&limit>=price?100*(limit/price-1):null;
   const speed=positive(price)&&positive(before)?100*(price/before-1):null;
   const event=ctx.events?.find(e=>e.target==='stock'&&e.value===code&&hm(e.time)<=stamp);
   const status=s?.kind==='up'?(s.count?'已回封':'涨停'):s?.kind==='broken'?'未回封':s?.kind==='down'?'跌停':
     valid(speed)&&Math.abs(speed)>=2?(speed>0?'快速上涨':'快速下跌'):positive(price)?'观察中':'暂无报价';
   return {...row,name:s?.name||prevStock?.name||row.name||other?.name||(validLine(stored)&&stored.name)||code,theme,price,prev,limitUp:limit,samples:times.map(t=>points.get(t)??null),pct,amount,speed,gap,sample:differs?sample:null,
     sector,stock:s,status,event,curve:times.map(t=>positive(points.get(t))&&positive(prev)?100*(points.get(t)/prev-1):null)};
 }
 const api={parseDay,normalize,parseCodes,quote,codeOK};
 if(node){module.exports=api;return}
 const store='hub:private-watch-v1',get=id=>document.getElementById(id),strip=get('watchStrip');
 const cache=new Map(),waiting=new Set();
 let ctx,root,doc=normalize({}),damaged=false,selection='',filter='all',message='',pending=[],active=0;
 try{doc=normalize(JSON.parse(localStorage.getItem(store)))}catch{damaged=true}
 const Daily=window.WatchDaily,prefix='hub:private-watch-day:v1:';
 let current=doc,archive,dayView=false,projected,modeKey='',dirty=false,saveTimer,days=[],archiveFailed=false,nextInfo,loadingNext='',noteTarget='',draftKey='';
 const observed=()=>new Date(Date.now()+28800000).toISOString().slice(0,19)+'+08:00';
 const live=()=>Daily.liveAt(ctx,observed());
 const historical=()=>!!(ctx.d.replay||ctx.isHistory);
 const dated=()=>dayView||live();
 const after=()=>dayView&&!ctx.d.replay&&ctx.d.stamp==='1500'&&dayOK(ctx.nextDay)&&ctx.nextDay>ctx.d.day?ctx.nextDay:'';
 function flush(){
   clearTimeout(saveTimer);saveTimer=null;
   if(!dirty||!archive)return;
   try{
     localStorage.setItem(prefix+archive.day,JSON.stringify(archive));dirty=archiveFailed=false;
     if(!days.includes(archive.day))days=[archive.day,...days].sort().reverse();
   }catch{archiveFailed=true}
 }
 window.addEventListener('pagehide',flush);
 function changeDay(day){
   if(archive?.day===day)return;
   flush();dirty=archiveFailed=false;archive=Daily.blank(day);nextInfo=null;loadingNext='';
   try{
     const raw=localStorage.getItem(prefix+day);
     if(raw)archive=Daily.restore(JSON.parse(raw),day);
     days=Object.keys(localStorage).filter(k=>k.startsWith(prefix)).map(k=>k.slice(prefix.length)).filter(dayOK).sort().reverse();
   }catch{archiveFailed=true}
 }
 function point(s){
   const {day,stamp}=ctx.d;
   return quote(s,ctx,cache.get(day+s.code)?.line,Daily.asLine(archive,s.code,stamp));
 }
 function contextOf(origin=''){
   const {stamp:at}=ctx.d,prices={};
   for(const s of doc.list)if(!projected.list.some(p=>p.code===s.code))prices[s.code]=point(s).price;
   return {at,observed:observed(),source:live()?'live':'manual',origin,prices};
 }
 function project(){
   projected=Daily.project(archive,ctx.d.stamp,historical());
   doc=dayView?normalize(projected):current;
 }
 function saveDay(origin){
   if(!dated())return;
   if(Daily.sync(archive,doc,contextOf(origin))){dirty=true;flush()}
   project();
 }
 function captureQuotes(){
   if(!dated()||!projected.all.length)return;
   const {d}=ctx;
   const names=window.DeskAuction?.model(d)?.stocks||[];
   for(const r of projected.all){
     const q=point(r);
     if(Daily.cacheQuote(archive,q,d.stamp,names.find(x=>x.code===r.code)?.side))dirty=true;
   }
   if(dirty&&!saveTimer)saveTimer=setTimeout(flush,600);
 }
 function loadNext(){
   const next=after(),day=ctx.d.day;
   if(!next||!projected.all.length||loadingNext===next||!dayOK(next))return;
   loadingNext=next;
   fetch('./impact-data/'+next+'.json',{credentials:'omit',signal:AbortSignal.timeout(8000)})
    .then(r=>r.ok?r.json():null).then(info=>{
      if(ctx?.d.day!==day)return;
      nextInfo=info;if(after()===next&&root?.isConnected)paint();
    }).catch(()=>{if(ctx?.d.day===day)loadingNext=''});
 }
 const esc=v=>ctx.esc(v),tone=v=>v>0?'up':v<0?'down':'';
 const signed=v=>valid(v)?(v>0?'+':'')+v.toFixed(2)+'%':'—';
 const amt=v=>!valid(v)?'—':Math.abs(v)>=1e8?(v/1e8).toFixed(2)+' 亿':(v/1e4).toFixed(0)+' 万';
 const value=v=>'<b class="'+tone(v)+'">'+signed(v)+'</b>';
 const inList=c=>doc.list.find(s=>s.code===c);
 const known=()=>[...ctx.stocks,...ctx.group?.all?.rows||[]];
 const prior=r=>!!ctx.prevDay&&(r.next===ctx.prevDay||r.date===ctx.prevDay);
 function remember(origin=''){
   doc=normalize(doc);
   if(!dayView||live()){
     current=doc;
     try{localStorage.setItem(store,JSON.stringify(doc));damaged=false}catch{damaged=true}
   }
   saveDay(origin);
   update(ctx);
   window.DeskBrief?.update(ctx);
   if(root?.isConnected)paint();
 }
 function add(rows,origin='手动加入'){
   let num=0;
   for(const row of rows){
     if(!codeOK(row.code)||inList(row.code))continue;
     const item=known().find(s=>s.code===row.code);
     doc.list.push({...row,name:row.name||item?.name,group:row.group||item?.group,date:row.date??ctx.d.day});
     selection=row.code;num++;
   }
   message=num?'已加入 '+num+' 只，重复项已跳过。':'未添加新股票，请检查代码或重复项。';
   if(num)filter='all';remember(origin);
 }
 function toggle(code){
   const cur=inList(code);
   if(!cur)return add([{code,kind:'watch'}]);
   if(cur.kind==='holding'&&!confirm('从监控池移除这只持仓标记？'))return;
   doc.list=doc.list.filter(s=>s!==cur);message='已移出监控池';remember();
 }
 function toggleTheme(name){
   if(!name||name==='未分类')return;
   const t=doc.themes.find(s=>key(s)===key(name));
   if(t)doc.themes=doc.themes.filter(s=>s!==t);else doc.themes.push(name);
   message=t?'已取消关注题材':'已关注 '+name;remember();
 }
 function starLabel(code){
   const manual=ctx&&dayView&&!live();
   return inList(code)?(manual?'★ 已在日档':'★ 已在监控池'):(manual?'☆ 补记到日档':'☆ 加入监控池');
 }
 function star(code){
   return '<button class="pick" data-pin-name="'+code+'">'+starLabel(code)+'</button> ';
 }
 get('followTheme').onclick=()=>{if(ctx)toggleTheme(ctx.theme)};
 get('detail').addEventListener('click',e=>{
   const b=e.target.closest('[data-pin-name]');if(!b||!ctx)return;
   toggle(b.dataset.pinName);b.textContent=starLabel(b.dataset.pinName);
 });
 function lookup(){
   const day=ctx.d.day;
   pending=[];
   if(!dayOK(day)||!ctx.d.stamp||ctx.d.stamp<'0930')return;
   for(const {code} of (dated()?projected.all:doc.list)){
     const id=day+code;
     if(waiting.has(id)||cache.get(id)?.until>Date.now()&&(!after()||cache.get(id)?.nextDay===after()))continue;
     const s=ctx.stocks.find(r=>r.code===code);
     if(!after()&&ctx.lines[code]?.points?.length&&positive(s?.amount)&&s.limit&&s.kind!=='down')continue;
     pending.push({day,code,id,live:ctx.d.active,nextDay:after()});
   }
   pump();
 }
 function pump(){
   while(active<3&&pending.length){
     const {day,code,id,live,nextDay}=pending.shift();
     if(waiting.has(id)||!inList(code)&&!projected.all.some(r=>r.code===code))continue;
     active++;waiting.add(id);
     const sym=(/^(4|8|92)/.test(code)?'bj':code[0]==='6'?'sh':'sz')+code;
     fetch('https://web.ifzq.gtimg.cn/appstock/app/day/query?code='+sym,{cache:'no-store',signal:AbortSignal.timeout(6500),credentials:'omit',referrerPolicy:'no-referrer'})
       .then(r=>r.ok?r.json():null).then(data=>{
         const result=parseDay(data,day,code);
         if(cache.size>300)cache.delete(cache.keys().next().value);
         cache.set(id,{line:result,nextDay,next:nextDay?parseDay(data,nextDay,code):null,until:Date.now()+(live?19000:360000)});
       }).catch(()=>cache.set(id,{line:null,nextDay,until:Date.now()+30000})).finally(()=>{
         waiting.delete(id);active--;pump();
         if(ctx?.d.day!==day)return;
         if(nextDay!==after())lookup();
         captureQuotes();mini();if(root?.isConnected)paint();
       });
   }
 }
 const rows=()=>doc.list.map(point);
 function mini(){
   const a=rows();
   strip.hidden=!a.length&&!doc.themes.length;
   if(strip.hidden)return;
   strip.innerHTML='<button data-see="">★ 重点监控 '+a.length+' 股 · '+doc.themes.length+' 题材</button>'+
     a.slice(0,7).map(s=>'<button data-see="'+s.code+'">'+esc(s.name)+' '+value(s.pct)+'</button>').join('')+
     doc.themes.slice(0,5).map(n=>'<button data-watchtopic="'+esc(n)+'">'+esc(n)+'</button>').join('');
 }
 strip.onclick=e=>{
   const b=e.target.closest('button');if(!b||!ctx)return;
   if(b.dataset.watchtopic)return ctx.inspect(b.dataset.watchtopic,'life');
   selection=b.dataset.see;filter='all';ctx.navigate('watch');
 };
 function update(data){
   ctx=data;
   const keyMode=ctx.d.day+'|'+historical();
   if(keyMode!==modeKey){
     modeKey=keyMode;dayView=historical();selection=message=noteTarget='';filter='all';
   }
   changeDay(ctx.d.day);project();
   if(live()){doc=current;saveDay('当日首见')}
   captureQuotes();loadNext();
   const pin=get('followTheme'),on=doc.themes.some(n=>key(n)===key(ctx.theme));
   pin.textContent=on?'★':'☆';pin.title=on?'取消关注题材':'关注当前题材';pin.setAttribute('aria-pressed',on);
   pin.disabled=!ctx.theme||ctx.theme==='未分类';
   if(!root?.isConnected)root=null;
   lookup();mini();
 }
 function setView(mode){
   flush();dayView=mode==='archive';selection=message=noteTarget='';filter='all';
   if(get('watchInput'))get('watchInput').value='';
   update(ctx);paint();
 }
 function addNote(e){
   e.preventDefault();
   if(!dated()||!selection)return;
   if(Daily.annotate(archive,selection,get('watchNote').value,contextOf())){
     dirty=true;flush();project();noteTarget='';message='备注已存入本机日档。';paint();
   }
 }
 async function copyDraft(){
   const area=get('watchCopy'),msg=get('watchCopyHint');
   try{
     await navigator.clipboard.writeText(area.value);
     msg.textContent='已复制。可在盘后复盘中自行粘贴。';
   }catch{
     area.focus();area.select();msg.textContent='已选中草稿，请手动复制。';
   }
 }
 function eventText(e){
   const at=Daily.clock(e.at),tag=e.source==='manual'?'补记':'本机';
   const action=e.op==='themes'?'题材 '+(e.names.join('、')||'已清空'):
     e.op==='add'?'加入 '+groups[e.kind]+' · '+e.origin:
     e.op==='remove'?'移除':e.op==='note'?'备注 '+(e.text||'已清空'):
     '更新为'+groups[e.kind]+(e.next===ctx.d.day?' · 下日关注':'');
   return at+'　'+tag+'　'+(e.code?e.code+'　':'')+action+'　·　记录于 '+String(e.observed||'').slice(0,19).replace('T',' ');
 }
 function paintDaily(selected){
   const {day,stamp}=ctx.d,next=after();
   const select=get('watchDates');
   const opts='<option value="">过往日档（'+days.length+'）</option>'+days.map(day=>'<option>'+day+'</option>').join('');
   if(select.dataset.signature!==opts){select.dataset.signature=opts;select.innerHTML=opts}
   for(const b of root.querySelectorAll('[data-wmode]'))b.setAttribute('aria-pressed',String(dayView===(b.dataset.wmode==='archive')));
   const auto=live();
   get('watchModeHint').textContent=auto?'今日实测 · 首次看到时建档，实时变更自动保存。':
     dayView?'按所选时点还原。此处手动变更标为补记，只存当日日档。':'当前名单搭配所选日期行情，不能代表当时的关注记录。';
   get('watchAdd').querySelector('.watchAdd').textContent=dayView&&!auto?'补记到日档':'加入监控';
   get('watchArchive').hidden=!dayView;
   const row=selected&&projected.list.find(r=>r.code===selected.code);
   get('watchNoteBox').hidden=!dated()||!row;
   const target=row&&dated()?[day,row.code,row.at,row.note,dayView].join('|'):'';
   if(target!==noteTarget){
     noteTarget=target;get('watchNote').value=target?row.note:'';
   }
   if(!dayView)return;
   const items=projected.all.map(row=>{
     const q=point(row),metrics=Daily.performanceOf(row,q,stamp);
     const saved=archive.quotes[row.code];
     const auction=stamp<'0925'?'待定':saved?.auction==='up'?'竞价涨停':saved?.auction==='down'?'竞价跌停':'—';
     const signals=Daily.warnings(row,q.theme,ctx),ext=cache.get(day+row.code);
     const fallback=next&&ext?.nextDay===next?ext.next:null;
     const result=next?Daily.nextReturn(day,next,nextInfo,row.code,fallback):null;
     const following=result??(next&&saved?.nextDay===next?saved.following:null);
     if(valid(result)&&saved&&(saved.nextDay!==next||saved.following!==result)){
       saved.nextDay=next;saved.following=result;dirty=true;if(!saveTimer)saveTimer=setTimeout(flush,600);
     }
     return {row,q,metrics,auction,signals,following};
   });
   const closed=stamp==='1500',table=get('watchReport'),left=table.scrollLeft;
   const stat=items.length+' 段关注 · '+items.filter(x=>x.row.source==='manual').length+' 段补记';
   get('watchCounts').textContent=day+'　'+stat;
   table.innerHTML=items.length?'<table><thead><tr><th>关注记录</th><th>时点 / 基准价</th><th>竞价</th><th>09:30</th><th>最高涨幅</th><th>最大回撤</th><th>关注至'+(closed?'收盘':'当前')+'</th><th>收盘涨幅</th><th>次日涨幅</th><th>样本</th><th>相关预警</th><th>备注</th></tr></thead><tbody>'+
     items.map(({row:r,q,metrics:m,auction,signals,following})=>{
       const label=Daily.clock(r.at)+(r.source==='manual'?' 补记':r.corrected?' 首见 · 含补记':' 首见')+(r.removed?' · '+Daily.clock(r.removed)+' 移除':'');
       return '<tr><th>'+esc(q.name)+' <small>'+r.code+' · '+groups[r.kind]+'</small></th>'+
       '<td>'+label+'<br>'+(positive(m.base)?m.base.toFixed(2):'—')+'</td><td>'+auction+'</td><td>'+value(m.open)+'</td><td>'+value(m.highest)+'</td><td>'+value(m.draw)+'</td>'+
       '<td>'+value(closed?m.since:m.now)+'</td><td>'+value(m.close)+'</td><td>'+value(following)+(next?'<small>'+next.slice(5)+'</small>':'')+'</td>'+
       '<td>'+m.count+'/'+m.expected+'</td><td>'+(signals.map(a=>esc(Daily.alertText(a))).join('<br>')||'—')+'</td><td>'+esc(r.note||'—')+'</td></tr>';
     }).join('')+'</tbody></table>':'<div class="watchEmpty">此时点前没有个股日档。可输入代码补记，或选择其他日期。已移除个股的记录会保留。</div>';
   table.scrollLeft=left;
   get('watchTrace').textContent=projected.events.map(eventText).join('\n')||'该时点暂无变更记录。';
   const draft=Daily.draft(day,stamp,items,projected.themes,next);
   get('watchDraft').hidden=!items.length&&!projected.themes.length;
   if(draftKey!==draft||get('watchCopy').value!==draft){
     draftKey=draft;get('watchCopy').value=draft;get('watchCopyHint').textContent='';
   }
 }
 function paint(){
   const all=rows(),queue=QueueModel.analyze(ctx.d,ctx.tape||{ranks:new Map()},ctx.events||[]);
   const active=all.filter(s=>filter==='all'||s.kind===filter||filter==='prior'&&prior(s));
   const selected=active.find(s=>s.code===selection)||active[0];
   if(selected)selection=selected.code;
   const q=sel=>queue.rows.find(r=>r.code===sel);
   paintDaily(selected);
   const help=archiveFailed?'本机日档读写失败，请检查站点存储空间。':damaged?'浏览器未能保存名单，刷新后可能丢失。':message;
   get('watchHint').textContent=help;
   get('watchBadges').innerHTML=Object.entries({all:'全部',...groups,prior:'昨日关注'}).map(([k,v])=>
      '<button data-showwatch="'+k+'" class="deskChip" aria-pressed="'+(filter===k)+'">'+v+' '+
      all.filter(s=>k==='all'||k===s.kind||k==='prior'&&prior(s)).length+'</button>').join('');
   const body=get('watchRows'),offset=body.scrollLeft;
   body.innerHTML=active.length?'<table><thead><tr><th>个股</th><th>分组</th><th>最新价</th><th>涨跌幅</th><th>5 分涨速</th><th>成交额</th><th>距涨停</th><th>题材 · 强度排名</th><th>状态</th><th>操作</th></tr></thead><tbody>'+
     active.map(s=>'<tr class="'+(s.code===selection?'watchOn':'')+'"><th><button data-wpick="'+s.code+'">'+esc(s.name)+' <small>'+s.code+'</small></button></th>'+
       '<td>'+groups[s.kind]+'</td><td>'+(positive(s.price)?s.price.toFixed(2):'—')+'</td><td>'+value(s.pct)+'</td><td>'+value(s.speed)+'</td><td>'+amt(s.amount)+'</td><td>'+(valid(s.gap)?s.gap.toFixed(2)+'%':'—')+'</td>'+
       '<td>'+(s.theme?'<button data-wtopic="'+esc(s.theme)+'">'+esc(s.theme)+' · '+(ctx.rows.find(x=>x.id===String(s.sector?.id))?.rank||'—')+'</button>':'—')+'</td>'+
       '<td class="'+(q(s.code)?.warnings.length?'gold':'')+'">'+(q(s.code)?.warnings.length?'封单衰减':s.status)+'</td><td><button data-wremove="'+s.code+'">移除</button></td></tr>').join('')+'</tbody></table>':
     '<div class="watchEmpty">'+(all.length?'此分组暂无股票。':'输入股票代码，或从下方当日名单选择。也可以在个股详情页点「加入监控池」。')+'</div>';
   body.scrollLeft=offset;
   const chosen=get('watchDetail');
   if(selected){
     const s=selected,queueRow=q(s.code);
     chosen.hidden=false;
     chosen.innerHTML='<div class="deskBar"><h2>'+esc(s.name)+'</h2>'+value(s.pct)+
       Object.entries(groups).map(([k,n])=>'<button class="deskChip" aria-pressed="'+(s.kind===k)+'" data-wkind="'+k+'">'+n+'</button>').join('')+
       '<button class="deskChip" aria-pressed="'+(s.next===ctx.d.day)+'" data-wnext="1">'+(s.next===ctx.d.day?'已标记下日关注':'标记下日关注')+'</button>'+
       (s.stock?'<button class="deskChip" data-wdetail="1">个股详情 ↗</button>':'')+
       (queueRow?'<button class="deskChip" data-wqueue="1">封单追踪 ↗</button>':'')+'</div>'+
       '<div id="watchPlot" class="chart"></div>'+(s.sample?'<div class="deskNote">该分钟内价格有变化。表格和曲线末点采用板池价 '+s.price.toFixed(2)+'，分时采样价为 '+s.sample.toFixed(2)+'。</div>':'')+'<div class="deskBar"><span>最近异动　'+(s.event?esc(s.event.time+' '+s.event.label):'—')+'</span><span>封单 '+amt(queueRow?.current)+'</span>'+
       '<span>5 分变化 '+value(queueRow?.moves[5]?.change)+'</span><span>题材净额 '+amt(s.sector?.net)+'</span></div>';
     ctx.plot('watchPlot',[{name:s.name,c:'blue',v:s.curve}],'%',1,true);
   }else{chosen.hidden=true;chosen.innerHTML=''}
   get('watchTags').innerHTML=doc.themes.map(n=>{
     const r=ctx.rows.find(x=>key(x.name)===key(n));
     return '<div><button data-wtopic="'+esc(n)+'"><b>'+esc(n)+'</b>　'+(r?'第 '+r.rank+' 名 · '+r.stage+' · 15 分 '+amt(r.b):'暂无同日数据')+'</button> <button data-wuntag="'+esc(n)+'" aria-label="取消关注'+esc(n)+'">×</button></div>';
   }).join('')||'<span class="deskNote">可关注板块，也可以在盘面全景「题材共振」旁点击 ☆。</span>';
   get('watchQuick').innerHTML=ctx.stocks.filter(s=>!inList(s.code)&&codeOK(s.code)).slice(0,8)
      .map(s=>'<button class="deskChip" data-wadd="'+s.code+'">＋ '+esc(s.name)+'</button>').join('');
 }

 function suggest(){
   const names=new Map(known().filter(s=>codeOK(s.code)&&s.name).map(s=>[s.code,s.name]));
   get('watchSuggestions').innerHTML=Array.from(names,([c,n])=>'<option value="'+c+'">'+esc(n)+'</option>').join('');
   get('watchSectors').innerHTML=ctx.sectors.map(s=>'<option value="'+esc(s.name)+'"></option>').join('');
 }
 function onClick(e){
   const b=e.target.closest('button');if(!b||!ctx)return;
   const ds=b.dataset;
   if(ds.wmode)return setView(ds.wmode);
   if(ds.wcopy)return copyDraft();
   if(ds.wadd)return add([{code:ds.wadd,kind:get('watchGroup').value}]);
   if(ds.wremove)return toggle(ds.wremove);
   if(ds.wuntag)return toggleTheme(ds.wuntag);
   if(ds.wtopic)return ctx.inspect(ds.wtopic,'life');
   if(ds.wimport){
     const rows=PlanImport.read(ctx.d.day,ctx.prevDay,known());
     if(rows.length)return add(rows,'导入预案');
     message='未找到能识别的上日预案。请在同一浏览器填写工作台预案，或直接输入代码。';return paint();
   }
   if(ds.wpick){selection=ds.wpick;return paint()}
   if(ds.showwatch){filter=ds.showwatch;return paint()}
   const s=inList(selection);
   if(!s)return;
   if(ds.wkind&&Object.hasOwn(groups,ds.wkind)){s.kind=ds.wkind;filter='all';message='已归入'+groups[ds.wkind];return remember()}
   if(ds.wnext){s.next=s.next===ctx.d.day?'':ctx.d.day;message=s.next?'已标记，下个交易日可在「昨日关注」查看。':'已取消标记';return remember()}
   if(ds.wdetail)return ctx.openStock(selection);
   if(ds.wqueue)return ctx.openQueues(selection);
 }
 function addStock(e){
   e.preventDefault();
   const input=get('watchInput'),name=input.value.trim();
   let codes=parseCodes(name);
   if(!codes.length){
     const matches=new Set(known().filter(s=>s.name===name&&codeOK(s.code)).map(s=>s.code));
     if(matches.size===1)codes=[...matches];
   }
   if(!codes.length){message='请输入六位股票代码，或从提示中选择个股。';paint();return}
   add(codes.map(code=>({code,kind:get('watchGroup').value})));input.value='';
 }
 function addTheme(e){
   e.preventDefault();const input=get('watchTopic'),n=key(input.value);
   const name=n&&ctx.sectors.find(s=>key(s.name)===n)?.name;
   if(!name){message='请从题材候选中选择板块。';return paint()}
   input.value='';
   if(doc.themes.some(x=>key(x)===n)){message='已在关注题材中。';return paint()}
   toggleTheme(name);
 }
 function render(el,data){
   ctx=data;
   if(!root?.isConnected||!el.contains(root)){
     el.innerHTML='<section id="watchWorkspace">'+
       '<div class="deskBar"><button class="deskChip" data-wmode="current">当前名单</button><button data-wmode="archive" class="deskChip">当日日档</button>'+
       '<select id="watchDates" aria-label="选择本机日档"></select><span id="watchModeHint" class="deskNote"></span></div>'+
       '<form id="watchAdd" class="deskBar"><input type="search" id="watchInput" list="watchSuggestions" autocomplete="off" placeholder="股票代码或名称，可批量粘贴代码" aria-label="股票代码或名称" required><datalist id="watchSuggestions"></datalist>'+
       '<select id="watchGroup" aria-label="分组"><option value="watch">自选</option><option value="holding">持仓</option><option value="leader">龙头</option></select>'+
       '<button class="watchAdd">加入监控</button><button type="button" class="deskChip" data-wimport="1">导入上日预案</button><span role="status" id="watchHint"></span></form>'+
       '<div class="deskBar" id="watchBadges"></div><div class="deskTable" id="watchRows"></div><div id="watchDetail" hidden></div>'+
       '<form id="watchNoteBox" class="deskBar" hidden><input id="watchNote" maxlength="240" autocomplete="off" placeholder="写下关注理由、验证条件或盘中想法" aria-label="当前个股备注"><button class="deskChip">保存备注</button></form>'+
       '<section id="watchArchive" hidden><div class="deskBar"><h2>当日日档</h2><span id="watchCounts"></span></div>'+
       '<div class="deskTable" id="watchReport"></div>'+
       '<details><summary>分组、标记与备注记录</summary><pre id="watchTrace"></pre></details>'+
       '<details id="watchDraft"><summary>本机复盘草稿</summary><textarea id="watchCopy" rows="9" readonly aria-label="本机复盘草稿"></textarea>'+
       '<div class="deskBar"><button type="button" data-wcopy="1" class="deskChip">复制草稿</button><a class="deskChip" target="_blank" rel="noopener noreferrer" href="https://travelstocks.github.io/daily-trading-workbench/">打开盘后复盘 ↗</a><span id="watchCopyHint" role="status"></span></div></details>'+
       '<div class="deskNote">最高涨幅相对昨收，最大回撤取当日可见分钟价从前高到后续低点的最大跌幅。样本列为已取得点数 / 应有点数。09:30 是分钟采样，竞价仅标记可验证的涨跌停。关注基准取首见时点价格，盘前缺价时取 09:30。移除后仍追踪至收盘。次日涨幅按次日昨收计算，仅在退出分钟回放且次日已归档后展示。预警只列关注期间同股或同题材信号，实测优先，缺项用 — 表示。</div></section>'+
       '<div class="deskBar"><b>快速加入</b><div class="deskBar" id="watchQuick"></div></div>'+
       '<form id="watchTopicForm" class="deskBar"><h2>关注题材</h2><input type="search" id="watchTopic" list="watchSectors" autocomplete="off" placeholder="输入板块名称" aria-label="题材名称" required><datalist id="watchSectors"></datalist><button class="deskChip">＋ 关注</button></form>'+
       '<div id="watchTags"></div><div class="deskNote">名单、日档和备注只保存在本机此浏览器，清理站点数据后会丢失。实时监测时按日自动存档，关闭页面期间无本机记录，旧名单不会自动倒填。点击「当日日档」可查记录和复盘草稿。昨日关注包含上个交易日新增、标记和导入的预案股。点击导入才会读取同站工作台的上日预案和候选股，当天还会读取二波池。导入项归入自选，持仓请手动标记。<br>补充分时只向腾讯行情发送证券代码。回放只取所选日期和时刻已有的行情，缺报价显示 —。涨速按过去 5 个交易分钟计算，距涨停为从当前价涨至涨停价所需的涨幅。</div></section>';
     root=get('watchWorkspace');noteTarget='';
     root.onclick=onClick;
     get('watchNoteBox').onsubmit=addNote;
     get('watchDates').onchange=e=>{
       const date=e.target.value;e.target.value='';
       if(!date||!days.includes(date))return;
       if(date===ctx.d.day&&!ctx.d.replay)return setView('archive');
       flush();modeKey='';ctx.chooseWatchDay?.(date);
     };
     get('watchAdd').onsubmit=addStock;
     get('watchTopicForm').onsubmit=addTheme;
     get('watchInput').onfocus=get('watchTopic').onfocus=suggest;
     suggest();
   }
   paint();
 }
 function clear(){flush();modeKey='';ctx=root=null;strip.hidden=true;pending=[]}
 window.DeskWatch={render,update,clear,star,brief:()=>ctx?rows().map(({code,name})=>({code,name})):[],summary:()=>doc.list.length+' 股 · '+doc.themes.length+' 题材'};
})();
