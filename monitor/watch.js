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
 function quote(row,ctx,extra){
   const {d}=ctx,stamp=d.stamp,code=row.code;
   const s=ctx.stocks.find(s=>s.code===code);
   const prevStock=ctx.group?.all?.rows?.find(s=>s.code===code);
   const validLine=l=>l?.day===d.day&&l.code===code&&Array.isArray(l.points);
   const other=validLine(extra)?extra:null;
   const line=validLine(ctx.lines?.[code])?ctx.lines[code]:null;
   const points=new Map();
   for(const sheet of [other,line]){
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
   const prev=[line?.prev,other?.prev,prevStock?.prev].find(positive);
   const differs=positive(sample)&&positive(price)&&Math.round(price*100)!==Math.round(sample*100);
   if(positive(price)&&i>=0)points.set(stamp,price);
   const limit=s?.kind!=='down'&&positive(s?.limit)?s.limit:line?.limitUp??other?.limitUp;
   const pct=positive(price)&&positive(prev)?100*(price/prev-1):s?.pct??prevStock?.pct??null;
   const amount=s?.amount??other?.amounts?.[stamp]??null;
   const theme=s?.group||row.group||prevStock?.group||'';
   const sector=theme?ctx.sectors.find(x=>key(x.name)===key(theme)):null;
   const gap=positive(limit)&&positive(price)&&limit>=price?100*(limit/price-1):null;
   const speed=positive(price)&&positive(before)?100*(price/before-1):null;
   const event=ctx.events?.find(e=>e.target==='stock'&&e.value===code&&hm(e.time)<=stamp);
   const status=s?.kind==='up'?(s.count?'已回封':'涨停'):s?.kind==='broken'?'未回封':s?.kind==='down'?'跌停':
     valid(speed)&&Math.abs(speed)>=2?(speed>0?'快速上涨':'快速下跌'):positive(price)?'观察中':'暂无报价';
   return {...row,name:s?.name||prevStock?.name||row.name||other?.name||code,theme,price,pct,amount,speed,gap,sample:differs?sample:null,
     sector,stock:s,status,event,curve:times.map(t=>positive(points.get(t))&&positive(prev)?100*(points.get(t)/prev-1):null)};
 }
 const api={parseDay,normalize,parseCodes,quote,codeOK};
 if(node){module.exports=api;return}
 const store='hub:private-watch-v1',get=id=>document.getElementById(id),strip=get('watchStrip');
 const cache=new Map(),waiting=new Set();
 let ctx,root,doc=normalize({}),damaged=false,selection='',filter='all',message='',pending=[],active=0;
 try{doc=normalize(JSON.parse(localStorage.getItem(store)))}catch{damaged=true}
 const esc=v=>ctx.esc(v),tone=v=>v>0?'up':v<0?'down':'';
 const signed=v=>valid(v)?(v>0?'+':'')+v.toFixed(2)+'%':'—';
 const amt=v=>!valid(v)?'—':Math.abs(v)>=1e8?(v/1e8).toFixed(2)+' 亿':(v/1e4).toFixed(0)+' 万';
 const value=v=>'<b class="'+tone(v)+'">'+signed(v)+'</b>';
 const inList=c=>doc.list.find(s=>s.code===c);
 const known=()=>[...ctx.stocks,...ctx.group?.all?.rows||[]];
 const prior=r=>!!ctx.prevDay&&(r.next===ctx.prevDay||r.date===ctx.prevDay);
 function remember(){
   doc=normalize(doc);
   try{localStorage.setItem(store,JSON.stringify(doc));damaged=false}catch{damaged=true}
   update(ctx);
   if(root?.isConnected)paint();
 }
 function add(rows){
   let num=0;
   for(const row of rows){
     if(!codeOK(row.code)||inList(row.code))continue;
     const item=known().find(s=>s.code===row.code);
     doc.list.push({...row,name:row.name||item?.name,group:row.group||item?.group,date:row.date??ctx.d.day});
     selection=row.code;num++;
   }
   message=num?'已加入 '+num+' 只，重复项已跳过。':'未添加新股票，请检查代码或重复项。';
   if(num)filter='all';remember();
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
 function star(code){
   return '<button class="pick" data-pin-name="'+code+'">'+(inList(code)?'★ 已在监控池':'☆ 加入监控池')+'</button> ';
 }
 get('followTheme').onclick=()=>{if(ctx)toggleTheme(ctx.theme)};
 get('detail').addEventListener('click',e=>{
   const b=e.target.closest('[data-pin-name]');if(!b||!ctx)return;
   toggle(b.dataset.pinName);b.textContent=inList(b.dataset.pinName)?'★ 已在监控池':'☆ 加入监控池';
 });
 function lookup(){
   const day=ctx.d.day;
   pending=[];
   if(!dayOK(day)||!ctx.d.stamp||ctx.d.stamp<'0930')return;
   for(const {code} of doc.list){
     const id=day+code;
     if(waiting.has(id)||cache.get(id)?.until>Date.now())continue;
     const s=ctx.stocks.find(r=>r.code===code);
     if(ctx.lines[code]?.points?.length&&positive(s?.amount)&&s.limit&&s.kind!=='down')continue;
     pending.push({day,code,id,live:ctx.d.active});
   }
   pump();
 }
 function pump(){
   while(active<3&&pending.length){
     const {day,code,id,live}=pending.shift();
     if(waiting.has(id)||!inList(code))continue;
     active++;waiting.add(id);
     const sym=(/^(4|8|92)/.test(code)?'bj':code[0]==='6'?'sh':'sz')+code;
     fetch('https://web.ifzq.gtimg.cn/appstock/app/day/query?code='+sym,{cache:'no-store',signal:AbortSignal.timeout(6500),credentials:'omit',referrerPolicy:'no-referrer'})
       .then(r=>r.ok?r.json():null).then(data=>{
         const result=parseDay(data,day,code);
         if(cache.size>300)cache.delete(cache.keys().next().value);
         cache.set(id,{line:result,until:Date.now()+(live?19000:360000)});
       }).catch(()=>cache.set(id,{line:null,until:Date.now()+30000})).finally(()=>{
         waiting.delete(id);active--;pump();
         if(ctx?.d.day!==day)return;
         mini();if(root?.isConnected)paint();
       });
   }
 }
 const rows=()=>doc.list.map(s=>quote(s,ctx,cache.get(ctx.d.day+s.code)?.line));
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
   const pin=get('followTheme'),on=doc.themes.some(n=>key(n)===key(ctx.theme));
   pin.textContent=on?'★':'☆';pin.title=on?'取消关注题材':'关注当前题材';pin.setAttribute('aria-pressed',on);
   pin.disabled=!ctx.theme||ctx.theme==='未分类';
   if(!root?.isConnected)root=null;
   lookup();mini();
 }
 function paint(){
   const all=rows(),queue=QueueModel.analyze(ctx.d,ctx.tape||{ranks:new Map()},ctx.events||[]);
   const active=all.filter(s=>filter==='all'||s.kind===filter||filter==='prior'&&prior(s));
   const selected=active.find(s=>s.code===selection)||active[0];
   if(selected)selection=selected.code;
   const q=sel=>queue.rows.find(r=>r.code===sel);
   const help=damaged?'浏览器未能保存名单，刷新后可能丢失。':message;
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
   if(ds.wadd)return add([{code:ds.wadd,kind:get('watchGroup').value}]);
   if(ds.wremove)return toggle(ds.wremove);
   if(ds.wuntag)return toggleTheme(ds.wuntag);
   if(ds.wtopic)return ctx.inspect(ds.wtopic,'life');
   if(ds.wimport){
     const rows=PlanImport.read(ctx.d.day,ctx.prevDay,known());
     if(rows.length)return add(rows);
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
       '<form id="watchAdd" class="deskBar"><input type="search" id="watchInput" list="watchSuggestions" autocomplete="off" placeholder="股票代码或名称，可批量粘贴代码" aria-label="股票代码或名称" required><datalist id="watchSuggestions"></datalist>'+
       '<select id="watchGroup" aria-label="分组"><option value="watch">自选</option><option value="holding">持仓</option><option value="leader">龙头</option></select>'+
       '<button class="watchAdd">加入监控</button><button type="button" class="deskChip" data-wimport="1">导入上日预案</button><span role="status" id="watchHint"></span></form>'+
       '<div class="deskBar" id="watchBadges"></div><div class="deskTable" id="watchRows"></div><div id="watchDetail" hidden></div>'+
       '<div class="deskBar"><b>快速加入</b><div class="deskBar" id="watchQuick"></div></div>'+
       '<form id="watchTopicForm" class="deskBar"><h2>关注题材</h2><input type="search" id="watchTopic" list="watchSectors" autocomplete="off" placeholder="输入板块名称" aria-label="题材名称" required><datalist id="watchSectors"></datalist><button class="deskChip">＋ 关注</button></form>'+
       '<div id="watchTags"></div><div class="deskNote">名单只存在此浏览器，切换日期沿用当前分组。昨日关注包含上个交易日新增、标记和导入的预案股。点击导入才会读取同站工作台的上日预案和候选股，当天还会读取二波池。导入项归入自选，持仓请手动标记。<br>补充分时只向腾讯行情发送证券代码。回放只取所选日期和时刻已有的行情，缺报价显示 —。涨速按过去 5 个交易分钟计算，距涨停为从当前价涨至涨停价所需的涨幅。</div></section>';
     root=get('watchWorkspace');
     root.onclick=onClick;
     get('watchAdd').onsubmit=addStock;
     get('watchTopicForm').onsubmit=addTheme;
     get('watchInput').onfocus=get('watchTopic').onfocus=suggest;
     suggest();
   }
   paint();
 }
 function clear(){ctx=root=null;strip.hidden=true;pending=[]}
 window.DeskWatch={render,update,clear,star,summary:()=>doc.list.length+' 股 · '+doc.themes.length+' 题材'};
})();
