(() => {
 'use strict';
 const $=id=>document.getElementById(id),M=Dragon,ok=Number.isFinite;
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const tone=x=>!ok(x)||Math.abs(x)<.00001?'':x>0?'up':'down';
 const number=(v,n=2)=>ok(v)?v.toFixed(n):'—';
 const pct=(v,unit='%')=>!ok(v)?'—':(v>=.005?'+':'')+number(v)+unit;
 const money=(v,plus=false)=>!ok(v)?'—':(plus&&v>0?'+':'')+(Math.abs(v)>=1e8?number(v/1e8)+'亿':Math.abs(v)>=1e4?number(v/1e4,1)+'万':number(v,0));
 const color=(v,t=pct(v))=>'<b class="'+tone(v)+'">'+t+'</b>';
 const cash=v=>color(v,money(v,true));
 const cut=s=>s.replace(/股份有限公司|有限责任公司|证券营业部$|有限公司/g,'');
 const day=s=>s?s.slice(5).replace('-','/'):'—';
 const empty=s=>'<p class="empty">'+esc(s)+'</p>';
 const tag=(text,cl='')=>'<span class="tag '+cl+'">'+esc(text)+'</span>';
 const outcome=r=>tag(r.verdict,r.low>0?'up':r.high<0?'down':'');
 const options=obj=>Object.entries(obj).map(([v,t])=>'<option value="'+esc(v)+'">'+esc(t)+'</option>').join('');
 const btn=(k,v,t,on=false)=>'<button data-'+k+'="'+esc(v)+'" aria-pressed="'+on+'">'+t+'</button>';
 const tile=(k,v,n='')=>'<div><small>'+k+'</small><strong>'+v+'</strong>'+(n?'<small>'+n+'</small>':'')+'</div>';
 const table=(heads,body,foot='')=>'<table><thead><tr>'+heads.map(n=>'<th>'+n+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody>'+foot+'</table>';
 const params=new URLSearchParams(location.search);
 let mode='daily',asof=params.get('date'),selected='',code=params.get('stock')||'',side='buy',h='open',base='pool';
 let view=code?'pool':'study',tab='premium',order='n',desc=true,focusDay='',focusCode='',showAll=false;
 let report=params.get('report')||'',detail,reports=[];
 let index,daily,book,doc,ranked=[],visible=[],current,serial=0,warn='';
 let following=!asof&&!report,available,checking=false;
 const cache=new Map();
 function theme(){
   try{
     const root=parent===window?null:parent.document.documentElement;
     document.documentElement.dataset.theme=root?.dataset.theme||localStorage.getItem('ashare-hub:theme')||'light';
   }catch{}
 }
 theme();
 if(parent!==window)try{new MutationObserver(theme).observe(parent.document.documentElement,{attributes:true,attributeFilter:['data-theme']})}catch{}
 async function read(file,manifest=index){
   const version=file==='index.json'?Math.floor(Date.now()/60000):manifest?.versions?.[file]||'';
   const r=await fetch('data/'+file+'?v='+encodeURIComponent(version),{cache:'no-cache',credentials:'omit',signal:AbortSignal.timeout(20000)});
   if(!r.ok)throw Error('未能读取 '+file);
   if(!file.endsWith('.gz'))return r.json();
   const a=new Uint8Array(await r.arrayBuffer());
   if(a[0]===31&&a[1]===139)return new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
   return JSON.parse(new TextDecoder().decode(a));
 }
 function isLive(){
   return following&&mode==='daily'&&!(view==='pool'&&report&&report!==doc.latest);
 }
 function updateLabel(error=false){
   const last=available.rolling.at(-1),live=isLive(),label=$('latest');
   label.hidden=!last;
   label.setAttribute('aria-pressed',live);
   label.textContent=live?'跟随最新':('查看最新 · '+day(last));
   label.title=live?'已开启自动更新，点击立即检查':'打开最新交易日并自动更新';
   const status=$('updateStatus'),updated=available.updatedAt?.slice(0,16).replace('T',' ');
   const text=live?'跟随最新':'历史回看 · 日期已固定';
   status.dataset.stale=String(error);
   status.textContent=error?'检查更新失败，已保留当前数据，稍后自动重试。':
     text+'　最新交易日 '+last+'　北京时间每天 17:00 起更新'+(updated?'　数据更新于 '+updated:'');
 }
 async function archive(v){
   const records=(await Promise.all(v.months.map(t=>read(t+'.json.gz',v)))).flat();
   if(records.length!==v.rolling.length||records.some((r,i)=>r.date!==v.rolling[i]))throw Error('逐日名单与索引不同步');
   return records;
 }
 async function checkUpdate(manual=false){
   if(!index||!doc||$('ready').hidden||checking||(!manual&&document.hidden))return;
   const seq=serial;
   checking=true;
   try{
     const fresh=await read('index.json');
     const last=fresh.rolling.at(-1);
     if(!last||last<available.rolling.at(-1)||seq!==serial)return;
     available=fresh;
     const changed=last!==index.rolling.at(-1)||fresh.updatedAt!==index.updatedAt;
     if(manual||(changed&&isLive())){
       // Stage and validate downloads first so a partial deployment cannot blank the open board.
       const next=changed||!daily?await archive(fresh):daily;
       if(seq!==serial||(!manual&&!isLive()))return;
       index=fresh;daily=next;cache.clear();following=true;mode='daily';report='';
       if(asof!==last)$('stocks').scrollTop=0;
       await load(last);
     }else updateLabel();
   }catch(err){
     if(seq===serial)updateLabel(true);
     console.warn('龙虎榜更新暂不可用',err);
   }finally{checking=false}
 }
 function context(){
   const url=new URL(location.href);
   const stock=view==='pool'?code:'';
   url.search='';
   const pinned=isLive()?'':asof;
   if(pinned)url.searchParams.set('date',pinned);
   if(stock)url.searchParams.set('stock',stock);
   const chosen=stock&&report&&report!==doc.latest?report:'';
   if(chosen)url.searchParams.set('report',chosen);
   if(mode==='fixed')url.searchParams.set('mode','fixed');
   history.replaceState(null,'',url);
   updateLabel();
   if(parent!==window)parent.postMessage({type:'dragon:context',day:pinned,tradeDay:doc.latest,stock,mode,report:chosen},location.origin);
 }
 async function load(requested){
   const seq=++serial;
   $('loading').hidden=false;$('ready').hidden=true;
   try{
     const choices=mode==='daily'?index.rolling.slice().reverse():index.snapshots.map(x=>x.day);
     const found=choices.includes(requested);
     asof=found?requested:choices.find(t=>t<requested)||choices[0];
     warn=requested&&!found?'未收录 '+requested+' 的名单，已切换至 '+asof+'。':'';
     if(mode==='fixed'){
       if(!cache.has(asof))cache.set(asof,await read(asof+'.json'));
       if(seq!==serial)return;
       doc=cache.get(asof);
       if(doc.pool.day!==asof)throw Error('快照日期不一致');
     }else{
       if(!daily)daily=await archive(index);
       if(seq!==serial)return;
       doc={days:daily,latest:asof};
     }
     $('mode').value=mode;$('dateLabel').textContent=mode==='daily'?'截至':'快照';
     $('date').innerHTML=options(Object.fromEntries(choices.map(t=>[t,t])));
     $('date').value=asof;
     $('listDate').innerHTML=$('date').innerHTML;$('listDate').value=asof;
     $('listNav').hidden=mode==='fixed';
     $('listPrev').disabled=$('listDate').selectedIndex===choices.length-1;
     $('listNext').disabled=$('listDate').selectedIndex===0;
     focusDay=focusCode='';showAll=false;
     $('ready').hidden=false;
     rebuild();
     $('loading').hidden=true;
   }catch(err){if(seq===serial)failure(err)}
 }
 function failure(err){
   console.error(err);$('ready').hidden=true;$('loading').hidden=false;
   $('loading').innerHTML='暂时无法完整读取龙虎榜档案。<button id="retry">重新加载</button>';
   $('retry').onclick=()=>location.reload();
 }
 function rebuild(){
   book=M.build(doc,index.calendar,doc.latest,+$('span').value);
   current=book.days.at(-1);
   if(!current||current.date!==doc.latest)throw Error('未找到对应交易日');
   const missing=book.ticks.filter(d=>!book.days.some(x=>x.date===d));
   const p=current.pool;
   const scope=mode==='fixed'?'<strong>固定名单回看</strong> · '+asof+' '+esc(p.at)+' 名单回看至 '+doc.latest+'，含事后选样偏差。':
     '<strong>每日名单</strong> · '+(p.url?.startsWith('https://www.qiangzhige.com/')?'同花顺历史转载，发文 '+esc(p.at)+'，截榜时刻未核实。':'同花顺近 24 小时榜，采集于 '+esc(p.at)+'。');
   $('scope').innerHTML='<span>'+esc(warn)+scope+'</span><span>'+book.ticks[0]+' 至 '+book.ticks.at(-1)+' · 覆盖 '+book.days.length+'/'+book.ticks.length+' 日 '+
     (missing.length?tag('缺档 '+missing.map(day).join('、'),'gold'):'')+'</span>';
   $('scope').classList.toggle('warn',!!warn||mode==='fixed');
   const src=p.url&&/^https:\/\/www\.qiangzhige\.com\/news\/[a-z0-9-]+\.html$/.test(p.url)?'<a target="_blank" rel="noopener" href="'+esc(p.url)+'">当日历史转载 ↗</a>':'';
   $('foot').innerHTML='<a href="https://eq.10jqka.com.cn/frontend/thsTopRank/index.html" target="_blank" rel="noopener">同花顺热榜 ↗</a>'+src+
     '<a href="https://data.eastmoney.com/stock/tradedetail.html" target="_blank" rel="noopener">东方财富龙虎榜 ↗</a><span>行情 · 腾讯前复权日线</span><span>盘后披露，未上榜不等于未交易。仅供研究。</span>';
   if(code&&!current.rows.some(x=>x.code===code)){
     $('scope').prepend(document.createTextNode(code+' 不在本期前 50，已切换至名单内个股。'));code=report='';
   }
   chooseView();
 }
 function chooseView(){
   $('study').hidden=view!=='study';$('pool').hidden=view!=='pool';$('moves').hidden=view!=='moves';
   for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed',b.dataset.view===view);
   refresh();context();
 }
 function refresh(){
   $('direction').innerHTML=Object.entries(M.sides).map(([k,t])=>btn('side',k,t,side===k)).join('');
   ranked=M.rank(book,side,h,base);
   const group=$('group').value;
   ranked=ranked.filter(r=>group==='all'||r.channel===(group==='channel'));
   const studied=ranked.filter(r=>r.n>=15),positive=studied.filter(r=>r.low>0).length;
   const n=Object.keys(current.rows.reduce((x,e)=>{if(e.board)x[e.code]=true;return x},{})).length;
   $('stats').innerHTML=tile('观察池 · '+day(current.date),current.rows.length+' <em>只</em>','当日上榜 '+n+' 只 · 单日榜 '+current.singles.length+' 只')+
     tile('单日榜样本',book.events.length+' <em>股次</em>',new Set(book.events.map(e=>e.code)).size+' 只股票 · '+book.days.length+' 个有榜日')+
     tile('可评估席位',studied.length+' <em>/ '+ranked.length+'</em>',M.sides[side]+' · 至少 15 个有效日')+
     tile('正溢价迹象',color(positive,positive)+' <em>席</em>',M.horizons[h]+' · 对照'+M.benchmarks[base])+
     tile('负溢价迹象',color(-1,studied.filter(r=>r.high<0).length)+' <em>席</em>','区间跨零 '+studied.filter(r=>r.low<=0&&r.high>=0).length+' 席');
   $('export').textContent=view==='pool'?'导出名单 ↓':'导出明细 ↓';
   if(view==='study')renderList();else if(view==='moves')renderMoves();else renderPool();
 }


 function renderList(){
   const q=$('search').value.toLowerCase().trim();
   visible=ranked.filter(r=>(!$('qualified').checked||r.n>=15)&&(!q||[...r.aliases].some(x=>(x+cut(x)).toLowerCase().includes(q))||r.events.some(e=>e.code.includes(q)||e.name.toLowerCase().includes(q))));
   visible.sort((a,b)=>!ok(a[order])||!ok(b[order])?Number(ok(b[order]))-Number(ok(a[order])):(a[order]-b[order])*(desc?-1:1));
   const r=visible.find(x=>x.id===selected)||visible[0];
   if(r?.id!==selected){selected=r?.id||'';focusDay=focusCode=''}
   $('size').textContent=visible.length+' 席';
   const head=(k,t)=>btn('sort',k,t+(order===k?(desc?' ↓':' ↑'):''),order===k);
   $('list').innerHTML=visible.length?table(['披露席位',head('n','天 / 次'),head('raw','涨跌'),head('excess','超额'),head('win','跑赢率')],
     visible.map(s=>'<tr data-seat="'+esc(s.id)+'" class="'+(s.id===selected?'chosen':'')+'"><td>'+
     '<button title="'+esc(s.name)+'" data-seat="'+esc(s.id)+'">'+esc(cut(s.name))+'</button><small>'+ (s.channel?'汇总通道 · ':'')+'净额 '+cash(s.net)+'</small></td>'+
     '<td>'+s.n+' <small>/ '+s.samples+'</small></td><td>'+color(s.raw)+'</td><td>'+color(s.excess,pct(s.excess,'') )+'<small>'+outcome(s)+'</small></td>'+
     '<td>'+(ok(s.win)?number(s.win,0)+'%':'—')+'</td></tr>').join('')):empty('没有匹配席位，请更改关键词或筛选条件。');
   renderFocus(r);
 }
 const link=(e,text)=>'<a target="_blank" rel="noopener" href="https://data.eastmoney.com/stock/lhb,'+e.day+','+e.code+'.html">'+text+' ↗</a>';
 function premium(r){
   const range=ok(r.low)?number(r.low)+' 至 '+number(r.high)+' 个百分点':'至少 15 个有效日后判断';
   const all=Object.entries(M.horizons).map(([k,title])=>({k,title,...M.estimate(r.events,side,k,base)}));
   const size=Math.max(.01,...all.map(s=>Math.abs(s.excess||0)));
   return '<div class="tiles">'+tile('平均涨跌',color(r.raw))+tile('基准涨跌',color(r.ref))+tile('平均超额',color(r.excess,pct(r.excess,''))+' <em>点</em>')+tile('跑赢天数占比',ok(r.win)?number(r.win,1)+'%':'—')+'</div>'+
    '<div class="finding">'+outcome(r)+'<div><strong>95% 估计区间　'+range+'</strong><small>'+r.samples+' 个有效股次，按 '+r.n+' 个交易日等权 · 待到期 '+r.pending+' · 缺数据 '+r.missing+'</small></div></div>'+
    '<div class="caption">各窗口超额对照 <small>百分点 · 点击切换</small></div><div class="horizons">'+all.map(x=>
      '<button data-h="'+x.k+'" aria-pressed="'+(x.k===h)+'"><span>'+x.title+'</span><div class="track">'+
      '<i class="'+tone(x.excess)+'" style="width:'+Math.abs((x.excess||0)*48/size)+'%"></i></div>'+
      color(x.excess,pct(x.excess,''))+'<small>'+x.n+' 日</small></button>').join('')+'</div>'+
    '<p class="note">席位披露后才知道名单。超额为涨跌幅与基准的百分点差，区间未做多重比较校正。'+(r.channel?'此项为汇总通道，不能识别单一交易者。':'同一营业部可能服务不同的投资者。')+'</p>'+
    '<div class="caption">最近'+M.sides[side]+'记录 '+btn('tab','trades','全部明细 ›')+'</div>'+records(r.events.filter(e=>M.signed(e.info,side)).slice(-5).reverse(),true);
 }
 function records(events,short=false){
   if(!events.length)return empty('这一时段没有匹配的上榜记录。');
   return '<div class="scroll">'+table(['交易日','股票 · 排名',...(short?[]:['买入','卖出']),'披露净额',M.horizons[h],'超额 · 点'],
     events.map(e=>{
       const v=M.metric(e,h,base);
       return '<tr><td>'+day(e.day)+'</td><td>'+link(e,esc(e.name))+' <small>#'+e.rank+'</small></td>'+
        (short?'':'<td>'+money(e.info.buy)+'</td><td>'+money(e.info.sell)+'</td>')+'<td>'+cash(e.net)+'</td><td>'+
        (e.ready[h]?color(e.q[h]):'待到期')+'</td><td>'+color(v?.diff,pct(v?.diff,''))+'</td></tr>';
     }).join(''))+'</div>';
 }
 function timeline(a){
   const peak=Math.max(1,...a.timeline.map(t=>Math.max(t.buy,t.sell)));
   return '<div class="caption">披露买卖节奏 <small><b class="up">上方买入</b> · <b class="down">下方卖出</b> · 点击看明细</small></div>'+
    '<div class="tape">'+a.timeline.map(t=>{
      const title=t.date+'　'+(!t.known?'名单缺档':!t.all.length?'未见上榜':'披露买入 '+money(t.buy)+'，卖出 '+money(t.sell));
      return '<button data-oneday="'+t.date+'" title="'+title+'" aria-label="'+title+'" '+(!t.all.length?'disabled':'')+
       ' class="'+(!t.known?'gap':'')+'"><i style="height:'+t.buy*47/peak+'%"></i><i style="height:'+t.sell*47/peak+'%"></i></button>';
    }).join('')+'</div><div class="axis"><span>'+a.timeline[0].date+'</span><span>灰色斜纹为缺档 · 单边峰值 '+money(peak)+'</span><span>'+day(a.timeline.at(-1).date)+'</span></div>';
 }
 function timing(r){
   const a=M.activity(r,book),x=a.recent,y=a.before;
   if(!a.width)return empty('切换到较晚的日期以比较两个时段。');
   const rate=v=>ok(v)?number(v,1)+'%':'—';
   const line=(t,k,f=v=>v)=>'<tr><td>'+t+'</td><td>'+(y.n?f(y[k]):'—')+'</td><td>'+(x.n?f(x[k]):'—')+'</td></tr>';
   const label=b=>day(b.from)+'–'+day(b.to);
   const top=arr=>arr.map(t=>esc(t[0])+' ×'+t[1]).join('、')||'—';
   return timeline(a)+'<div class="caption">近 '+a.width+' 个交易日对比前期 <small>仅计本池单日披露</small></div>'+
    '<div class="scroll">'+table(['指标',label(y),label(x)],
      '<tr><td>上榜日 / 覆盖日</td><td>'+y.active+' / '+y.n+'</td><td>'+x.active+' / '+x.n+'</td></tr>'+
      line('披露买入','buy',moneyFmt)+line('披露卖出','sell',moneyFmt)+line('披露净额','net',cash)+
      line('净买日沪深 300 均涨幅','market',v=>color(v))+line('净买股平均人气名次','rank',v=>number(v,1))+
      line('净买股当日均涨幅','up',v=>color(v))+line('净买前 5 日累计均涨幅','speed',v=>color(v))+
      line('净买股当日涨 ≥5% 占比','strong',rate)+line('净卖股当日均涨幅','exit',v=>color(v)))+'</div>'+
    '<div class="topics"><p>前期偏好　'+top(y.primary)+'</p><p>近期偏好　'+top(x.primary)+'</p></div>'+
    '<div class="caption">同股方向变化 <small>相邻两次有方向的披露</small></div>'+
    (a.changes.length?'<div class="scroll">'+table(['个股','前次','前次净额','后次','后次净额'],a.changes.map(({from:f,to:t})=>'<tr><td>'+link(t,esc(t.name))+'</td><td>'+day(f.day)+'</td><td>'+cash(f.net)+'</td><td>'+day(t.day)+'</td><td>'+cash(t.net)+'</td></tr>').join(''))+'</div>':empty('尚无同一股票的方向反转。'))+
    '<p class="note">题材取榜单首个标签，按净买股次计数。涨幅取日线，前 5 日截至上榜前一交易日。上榜间隔内的持仓和交易时刻无法从公开数据判断。</p>';
 }
 function moneyFmt(n){return money(n)}


 function tradeSelection(s){
   return s.events.filter(e=>(!focusDay||e.day===focusDay)&&(!focusCode||e.code===focusCode)).slice().reverse();
 }
 function trades(r){
   const rows=tradeSelection(r),dates=Object.fromEntries([...new Set(r.events.map(e=>e.day))].reverse().map(t=>[t,t]));
   const codes=Object.fromEntries(r.events.map(e=>[e.code,e.name+' · '+e.code]));
   return '<div class="row tradeSelect"><select aria-label="上榜日期" id="tradeDay">'+options({'':'全部上榜日期',...dates})+'</select>'+
    '<select aria-label="上榜股票" id="tradeCode">'+options({'':'全部股票'})+options(codes)+'</select><small>'+rows.length+' 条</small>'+btn('reset','yes','清除')+'</div>'+
    records(showAll?rows:rows.slice(0,40))+(rows.length>40&&!showAll?btn('more','yes','显示全部 '+rows.length+' 条'):'')+
    '<p class="note">两侧金额均按披露统计，未披露的一侧显示 —。可点击股票名核对原始上榜原因与买卖席位。导出包含当前筛选的双向明细。</p>';
 }
 function renderFocus(r){
   if(!r){$('focus').innerHTML=empty('请选择一个有样本的席位。');return}
   $('focus').innerHTML='<div class="name"><h2>'+esc(r.name)+'</h2>'+tag(r.channel?'汇总通道':'席位 '+r.id)+'</div>'+
     (r.aliases.size>1?'<details class="aliases"><summary>同一编号有 '+r.aliases.size+' 个披露名称</summary>'+esc([...r.aliases].join(' / '))+'</details>':'')+
     '<div class="row subNav">'+Object.entries({premium:'溢价验证',timing:'择时择股',trades:'买卖明细'}).map(([k,n])=>btn('tab',k,n,tab===k)).join('')+'</div>'+
     (tab==='premium'?premium(r):tab==='timing'?timing(r):trades(r));
   if(tab==='trades'){$('tradeDay').value=focusDay;$('tradeCode').value=focusCode}
 }
 function moveRows(){
   const sort=$('moveOrder').value,q=$('moveQuery').value.trim().toLowerCase();
   return M.shifts(book).filter(x=>(!q||(x.name+cut(x.name)).toLowerCase().includes(q)||[...x.last,...x.past].some(e=>(e.code+e.name).toLowerCase().includes(q)))&&
     (sort==='abs'||(sort==='turn'?x.now.net*x.was.net<0:sort==='in'?x.delta>0:x.delta<0)))
     .sort((a,b)=>sort==='in'?b.delta-a.delta:sort==='out'?a.delta-b.delta:Math.abs(b.delta)-Math.abs(a.delta));
 }
 function renderMoves(){
   const width=Math.min(10,Math.floor(book.ticks.length/2)),rows=moveRows(),name=v=>v?esc(v[0])+'<small>'+cash(v[1])+'</small>':'—';
   const range=ds=>day(ds[0])+'–'+day(ds.at(-1))+'（'+ds.filter(x=>book.days.some(r=>r.date===x)).length+' / '+ds.length+' 日）';
   $('moveNote').textContent=width?'前期 '+range(book.ticks.slice(-2*width,-width))+'　近期 '+range(book.ticks.slice(-width))+'。仅比较观察池内单日披露，未上榜的时段按披露合计 0 参与差额，不代表未交易。点击席位查看择时与个股转向。':'可比时间不足';
   $('moveTable').innerHTML=rows.length?table(['营业部或通道','方向','前期净额','近期净额','变化额','近期买入','近期卖出','上榜天数','近期净买最多','近期净卖最多'],
    rows.map(x=>'<tr><td>'+btn('moveseat',x.id,esc(cut(x.name)))+'</td><td>'+tag(x.change,tone(x.delta))+'</td><td>'+(x.was.days?cash(x.was.net):'—')+'</td><td>'+(x.now.days?cash(x.now.net):'—')+'</td><td>'+cash(x.delta)+'</td><td>'+(x.now.days?money(x.now.buy):'—')+'</td><td>'+(x.now.days?money(x.now.sell):'—')+'</td><td>'+x.was.days+' → '+x.now.days+'</td><td>'+name(x.enter)+'</td><td>'+name(x.exit)+'</td></tr>').join('')):empty('没有匹配的席位变化。');
 }
 function renderPool(){
   const rows=current.rows.filter(e=>!$('only').checked||e.board);
   if(!rows.some(x=>x.code===code)){
     code=rows.find(x=>x.board?.period===1)?.code||rows[0]?.code||'';
     report='';
   }
   $('poolDay').textContent=(mode==='fixed'?current.date+' · ':'')+rows.length+' 只';
   $('stocks').innerHTML=rows.length?table(['人气','个股','当日涨跌','榜单','披露净额'],rows.map(e=>
    '<tr data-pick="'+e.code+'" class="'+(code===e.code?'chosen':'')+'"><td>'+e.rank+'</td><td><button data-pick="'+e.code+'">'+esc(e.name)+'</button><small>'+e.code+'</small></td><td>'+color(e.q.today)+'</td><td>'+
    (e.board?tag(e.board.period===1?'单日':e.board.period?e.board.period+' 日':'特殊',e.board.period===1?'blue':'gold'):'—')+'</td><td>'+
    (e.members.length?cash(M.sum(e.members.map(M.net))):'—')+'</td></tr>').join('')):empty('该日榜内暂无龙虎榜股票。');
   const stock=rows.find(x=>x.code===code);
   reports=stock?M.reports(doc,book,code):[];
   renderDetail();
 }
 function renderDetail(){
   const stock=current.rows.find(x=>x.code===code);
   if(!stock){
     detail=null;report='';
     $('stockDetail').innerHTML=empty('可取消「仅上榜」查看完整人气名单。');return;
   }
   const missing=report&&report!==stock.day&&!reports.some(x=>x.day===report);
   const e=detail=reports.find(x=>x.day===report)||stock;
   report=e.day;
   const b=e.board,old=e.day!==stock.day,inWindow=e.day>=book.ticks[0];
   const earlier=reports.find(x=>x.day<e.day);
   const later=reports.filter(x=>x.day>e.day).at(-1);
   const period=x=>x.board.period===1?'单日榜':x.board.period?x.board.period+' 日累计':'特殊披露';
   const dates=stock.board?reports:[stock,...reports];
   const dateOptions=dates.map(x=>'<option value="'+x.day+'"'+(x.day===e.day?' selected':'')+'>'+x.day+' · '+(x.board?period(x):'未上榜')+'</option>').join('');
   const go=(x,text)=>'<button data-report="'+(x?.day||'')+'"'+(x?'':' disabled')+'>'+text+'</button>';
   const info=mode==='fixed'?'快照人气第 '+e.rank+' 名':'当日人气第 '+e.rank+' 名';
   const pick='<div class="reportPicker row"><label>上榜日期<select id="reportDate"'+(!reports.length?' disabled':'')+'>'+dateOptions+'</select></label>'+
     '<div class="dateNav">'+go(earlier,'上一榜')+go(later,'下一榜')+'</div>'+
     (old?go(stock,'返回 '+day(stock.day)):'')+'</div>';
   const inf=e.members.map(s=>'<tr><td title="'+esc(s.name)+'">'+(b.period===1&&inWindow?btn('studyseat',s.key,esc(cut(s.name))+'&nbsp;›'):esc(cut(s.name)))+'</td><td>'+money(s.buy)+'</td><td>'+money(s.sell)+'</td><td>'+cash(M.net(s))+'</td></tr>').join('');
   const totals=e.members.length?'<tfoot><tr><td>披露合计</td>'+['buy','sell'].map(k=>'<td>'+money(e.members.some(s=>ok(s[k]))?M.sum(e.members.map(s=>s[k]||0)):null)+'</td>').join('')+'<td>'+cash(M.sum(e.members.map(M.net)))+'</td></tr></tfoot>':'';
   const seats=inf?'<div class="scroll seatTable">'+table(['席位','买入','卖出','披露净额'],inf,totals)+'</div>':empty('没有可拆分的营业部交易金额。');
   const caption='<div class="caption reportTitle"><span>'+e.day+' · '+(b?period(e):'未上榜')+'</span>'+
     (b?'<span>'+(inf?'<button id="reportCsv">导出当日席位</button>':'')+link(e,'核对来源')+'</span>':'')+'</div>';
   const none='<div class="noReport">'+(reports.length?'该股当天未上榜。'+go(reports[0],'查看上一次上榜 · '+reports[0].day+' ›'):'截至该日，当前名单口径下没有该股的上榜记录。')+'</div>';
   const singles=reports.filter(x=>x.day>=book.ticks[0]&&x.board.period===1).length;
   const chips=reports.map(x=>btn('report',x.day,x.day+(x.board.period===1?'':' · '+period(x)),x.day===e.day)).join('');
   $('stockDetail').innerHTML='<div class="name"><h2>'+esc(e.name)+'　'+e.code+'</h2>'+tag(info,'blue')+'</div>'+
    '<div class="topics">'+esc((e.themes||[]).join(' · '))+'</div>'+pick+
    (missing?'<p class="note">未找到指定披露，已返回名单日。</p>':'')+
    '<div class="tiles">'+tile('当日涨跌',color(e.q.today))+tile('前 5 日涨跌',color(e.q.prior))+tile('成交额',money(e.q.amount))+tile('披露净额',e.members.length?cash(M.sum(e.members.map(M.net))):'—')+'</div>'+
    caption+(b?'<p class="note">'+esc(b.reason)+(b.period===1?'':'。此为累计或特殊披露，不计入单日统计。')+(!inWindow?' 该日早于当前统计窗口。':'')+'</p>'+seats:none)+
    (chips?'<div class="caption">历史上榜 · '+reports.length+' 次<small>区间单日榜 '+singles+' 次 · '+(mode==='fixed'?'按固定名单回看':'仅限当日进入前 50')+'</small></div><div class="chips">'+chips+'</div>':'')+
    '<p class="note">买卖榜交叉披露已去重，缺失侧留空。披露净额仅覆盖已公布的席位。</p>';
 }
 function showReport(day,focus){
   report=day;renderDetail();context();
   if(focus==='chip')$('stockDetail').scrollIntoView({block:'start'});
   else $(focus)?.focus({preventScroll:true});
 }
 function download(oneReport=false){
   const focus=ranked.find(s=>s.id===selected);
   const head=['名单口径','名单日期','交易日','代码','名称','人气名次','席位编号','席位','买入元','卖出元','披露净额元','上榜周期','对照','窗口','涨跌%','超额百分点'];
   const lines=[oneReport?[...head.slice(0,12),'上榜原因']:head];
   function add(e,s){
     const result=e.board?.period===1?M.metric(e,h,base):null;
     lines.push([mode==='daily'?'逐日':'固定',mode==='daily'?e.day:asof,e.day,e.code,e.name,e.rank,s?.key,s?.name,s?.buy,s?.sell,s?M.net(s):null,e.board?.period,M.benchmarks[base],M.horizons[h],e.ready[h]?e.q[h]:null,result?.diff]);
   }
   if(oneReport){
     for(const s of detail.members)lines.push([mode==='daily'?'逐日':'固定',mode==='daily'?detail.day:asof,detail.day,detail.code,detail.name,detail.rank,s.key,s.name,s.buy,s.sell,M.net(s),detail.board.period,detail.board.reason]);
   }else if(view==='study'&&focus){
     const events=tab==='trades'?tradeSelection(focus):focus.events;
     for(const e of events)if(tab!=='premium'||M.signed(e.info,side))add(e,e.info);
   }else if(view==='moves'){
     for(const s of moveRows())for(const e of [...s.last,...s.past])add(e,e.info);
   }else if(view==='pool')for(const e of current.rows){
     if($('only').checked&&!e.board)continue;
     if(!e.members.length)add(e,null);
     for(const s of e.members)add(e,s);
   }
   if(lines.length<2)return;
   const cell=v=>'"'+((typeof v==='string'&&/^\s*[=+@-]/.test(v)?"'":'')+String(v??'')).replaceAll('"','""')+'"';
   const text=lines.map(a=>a.map(cell).join(',')).join('\r\n');
   const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\uFEFF'+text],{type:'text/csv;charset=utf-8'}));
   a.download='龙虎榜-'+(oneReport?detail.day+'-'+detail.code:asof+'-'+(view==='study'?cut(focus.name):'人气50'))+'.csv';
   a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
 }
 function scroll(id){if(innerWidth<=960)$(id).scrollIntoView({block:'start'})}
 function selectSeat(id,timingView=false){
   selected=id;focusDay=focusCode='';showAll=false;
   if(view!=='study'){
     side='both';$('search').value='';$('group').value='all';$('qualified').checked=false;
     tab=timingView?'timing':'premium';view='study';chooseView();
     $('list').querySelector('.chosen')?.scrollIntoView({block:'nearest'});
   }else renderList();
   scroll('focus');
 }
 document.addEventListener('click',e=>{
   const b=e.target.closest('button,[data-seat],[data-pick]');if(!b)return;
   const v=b.dataset;
   if(v.view){view=v.view;chooseView()}
   if(v.side){side=v.side;refresh()}
   if(v.sort){desc=order===v.sort?!desc:true;order=v.sort;renderList()}
   if(v.seat||v.studyseat)selectSeat(v.seat||v.studyseat);
   if(v.h){h=v.h;$('horizon').value=h;refresh()}
   if(v.moveseat)selectSeat(v.moveseat,true);
   if(v.pick){code=v.pick;report='';renderPool();context();scroll('stockDetail')}
   if(v.report)showReport(v.report,b.closest('.chips')?'chip':'reportDate');
   if(b.id==='reportCsv')download(true);
   if(v.tab||v.oneday||v.more||v.reset){
     if(!v.more){focusDay=v.oneday||'';focusCode='';showAll=false}else showAll=true;
     tab=v.tab||'trades';renderFocus(visible.find(s=>s.id===selected));
   }
 });
 $('study').onchange=e=>{
   if(e.target.id==='tradeCode'||e.target.id==='tradeDay'){
     focusDay=$('tradeDay').value;focusCode=$('tradeCode').value;showAll=false;
     renderFocus(visible.find(r=>r.id===selected));
   }
 };
 $('stockDetail').onchange=e=>{if(e.target.id==='reportDate')showReport(e.target.value,'reportDate')};
 function changeDate(day){
   following=false;report='';$('stocks').scrollTop=0;
   load(day);
 }
 $('mode').onchange=()=>{mode=$('mode').value;following=mode==='daily';code=report='';load()};
 $('date').onchange=$('listDate').onchange=e=>changeDate(e.target.value);
 $('listPrev').onclick=()=>changeDate($('listDate').options[$('listDate').selectedIndex+1].value);
 $('listNext').onclick=()=>changeDate($('listDate').options[$('listDate').selectedIndex-1].value);
 $('span').onchange=()=>{focusDay=focusCode='';rebuild()};
 $('search').oninput=()=>{renderList();$('list').scrollTop=0};
 $('moveOrder').onchange=renderMoves;
 $('moveQuery').oninput=renderMoves;
 $('only').onchange=()=>{renderPool();context()};
 $('horizon').innerHTML=options(M.horizons);
 $('base').innerHTML=options(M.benchmarks);
 $('filters').onchange=()=>{h=$('horizon').value;base=$('base').value;refresh()};
 $('help').onclick=()=>$('guide').showModal();$('dismiss').onclick=()=>$('guide').close();
 $('export').onclick=()=>download();
 $('latest').onclick=()=>checkUpdate(true);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkUpdate()});
 setInterval(()=>checkUpdate(),90000);
 read('index.json').then(v=>{
   index=available=v;
   if(params.get('mode')==='fixed'||!v.rolling.length)mode='fixed';
   return load(asof);
 }).catch(failure);
})();
