// Compare two observed cash-flow series. Overlapping baskets must not be summed.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {idx,clock,times}=node?require('./pulse-model.js'):window.PulseModel;
 const grid=node?require('./cycle.js').times:window.MarketCycle.times;
 const {strong,key}=node?require('./rotation.js'):window.Rotation;
 const ok=Number.isFinite,gate=5e6,windows=[5,15,30];
 const alias=s=>String(s.id);
 const resolve=(sectors,n)=>sectors.find(s=>s.name===n)||sectors.find(s=>key(s.name)===key(n));
 function delta(s,t,n){
   const i=idx(t),now=s?.money?.[t],before=s?.money?.[times[i-n]];
   return i>=n&&ok(now)&&ok(before)?now-before:null;
 }
 const sign=v=>!ok(v)?null:v>=gate?1:v<=-gate?-1:0;
 function observation(s,t,n){
   const i=idx(t),v=delta(s,t,n),previous=i>=2*n?delta(s,times[i-n],n):null;
   const side=sign(v);
   return {s,v,previous,side,flip:!!side&&side===-sign(previous)};
 }
 // Prefer reversals on both sides. Within a side, the largest absolute
 // flow also maximises the smaller leg of any opposite pair.
 function scan(d,n=15){
   const sectors=d.sectors||[],end=idx(d.stamp);
   const list=sectors.map(s=>observation(s,d.stamp,n));
   const total=list.length,covered=list.filter(o=>ok(o.v)).length;
   const enough=total>0&&covered>=total*.8;
   const bySize=(x,y)=>Math.abs(y.v)-Math.abs(x.v)||alias(x.s).localeCompare(alias(y.s));
   const ins=list.filter(o=>o.side===1).sort(bySize),outs=list.filter(o=>o.side===-1).sort(bySize);
   const a=ins.find(o=>o.flip),b=outs.find(o=>o.flip);
   const pair=!d.stale&&enough&&ins.length&&outs.length?(a&&b?[a,b]:[ins[0],outs[0]]):null;
   return {pair,ins,outs,total,covered,enough,end};
 }
 function highlight(d,rows,minutes=15){
   if(!d||d.stale||!windows.includes(minutes))return null;
   const {pair}=scan(d,minutes);
   if(!pair)return null;
   const [x,y]=pair;
   return {a:x.s.name,b:y.s.name,inflow:x.v,outflow:y.v,minutes};
 }
 function direction(x,y){
   if(!ok(x)||!ok(y))return null;
   return sign(x)&&sign(x)===-sign(y)?sign(x):0;
 }
 // A change in direction or any unobserved rolling endpoint ends a run.
 // 11:30 and 13:00 can have different observations but zero elapsed time.
 function detail(a,b,stamp,n){
   const values=[[],[]],runs=[];
   let active=null,valid=0,eligible=0;
   for(const t of grid){
     const visible=t<=stamp,raw=[a,b].map(s=>visible?delta(s,t,n):null);
     raw.forEach((x,i)=>values[i].push(ok(x)?x/1e8:null));
     if(!visible||idx(t)<n)continue;
     eligible++;
     const side=direction(...raw);
     if(side!==null)valid++;
     if(!side){active=null;continue}
     if(!active||active.side!==side){
       active={start:t,side};
       runs.push(active);
     }
     Object.assign(active,{end:t,x:raw[0],y:raw[1],minutes:idx(t)-idx(active.start)});
   }
   return {values,runs,active,valid,eligible};
 }
 function label(o,r){
   if(!ok(o.v))return '缺少端点';
   if(!o.side)return '未达门槛';
   const m=r?.days?.slice(-5).some(strong);
   if(o.flip)return o.side===1?(m?'主线回流':'转入'):(m?'主线转出':'转出');
   return o.side>0?'净流入':'净流出';
 }
 if(node){module.exports={delta,scan,highlight,detail,observation,label,direction};return}

 const state={day:'',wide:false,n:15,manual:null,scroll:0};
 function open(firstName,secondName,day,minutes=15){
   Object.assign(state,{day,wide:true,n:windows.includes(minutes)?minutes:15,manual:[firstName,secondName],scroll:0});
 }
 const amount=v=>!ok(v)?'—':(v>0?'+':v<0?'−':'')+
   (Math.abs(v)>=1e8?(Math.abs(v)/1e8).toFixed(2)+' 亿':Math.abs(v)>=1e4?(Math.abs(v)/1e4).toFixed(0)+' 万':Math.abs(v).toFixed(0)+' 元');
 const money=v=>'<b class="'+(v>0?'up':v<0?'down':'')+'">'+amount(v)+'</b>';
 const len=r=>r.minutes?'持续 '+r.minutes+' 分钟':'单点';
 function render(el,ctx){
   if(!el)return;
   const {d,esc,rows}=ctx,sectors=d.sectors||[],t=d.stamp;
   if(state.day!==d.day)Object.assign(state,{day:d.day,manual:null,scroll:0});
   const {n,wide,manual}=state,scanNow=scan(d,n);
   const {covered,total,enough,end,pair,ins,outs}=scanNow;
   const list=manual?manual.map(x=>resolve(sectors,x)):pair?.map(x=>x.s);
   const complete=list?.every(Boolean)&&alias(list[0])!==alias(list[1]);
   const selected=complete?list:[], names=selected.map(s=>s.name);
   const tech=resolve(sectors,'数字经济'),bank=resolve(sectors,'银行');
   const role=(a,b)=>a===tech&&b===bank;
   const sectorsWithValues=selected.map(s=>observation(s,t,n));
   const cover='<span class="deskNote'+(!enough&&end>=n?' gold':'')+'">可比 '+covered+'/'+total+'</span>';
   const unavailable=manual?'请选择两个不同板块':d.stale?'行情延迟，暂停自动配对':end<n?'等待开盘满 '+n+' 分钟':!enough?'可比板块不足八成，暂停自动配对':'当前未找到双向达标的组合';
   const summary=complete?sectorsWithValues.map(o=>'<span>'+esc(o.s.name)+' '+money(o.v)+'</span>').join(''):'<span class="deskNote">'+unavailable+'</span>';
   const mode=manual?'手动':'自动';
   el.innerHTML='<button type="button" class="fpHead" data-pair-toggle aria-expanded="'+wide+'"><strong>双板块资金对照</strong>'+
     '<span class="dim">'+mode+' · '+n+' 分</span>'+summary+cover+'<span class="fpArrow">'+(wide?'收起 ▴':'展开 ▾')+'</span></button>';
   if(wide){
     const choose=sectors.slice().sort((x,y)=>x.name.localeCompare(y.name,'zh'));
     const preset=!!(tech&&bank);
     const part=document.createElement('div');
     part.className='fpPanel';
     const chip=(v,act,on,disabled=false)=>'<button type="button" class="deskChip" data-pair-do="'+act+'" aria-pressed="'+!!on+'"'+(disabled?' disabled':'')+'>'+v+'</button>';
     const option=i=>'<label><i class="fpDot"></i>板块'+(i?'乙':'甲')+'<select aria-label="板块'+(i?'乙':'甲')+'" data-pair-pos="'+i+'">'+
       '<option value="" disabled'+(list?.[i]?'':' selected')+'>请选择板块</option>'+
       choose.map((s,j)=>'<option value="'+j+'"'+(list?.[i]===s?' selected':'')+'>'+esc(s.name)+'</option>').join('')+'</select></label>';
     const focus=resolve(sectors,ctx.theme);
     const opposite=focus&&observation(focus,t,n).side;
     const other=!d.stale&&enough&&opposite?(opposite>0?outs:ins)[0]?.s:null;
     const controls='<div class="deskBar">'+windows.map(p=>chip(p+' 分',p,p===n)).join('')+
       chip('自动配对','auto',!manual)+chip('科技与防御','tech',preset&&manual&&role(...selected),!preset)+
       (focus&&other?chip('对照当前题材 · '+esc(focus.name),'focus',false):'')+'</div>'+
       '<div class="fpControls">'+option(0)+chip('交换','swap',false,!complete)+option(1)+
       '<span class="deskNote">近 '+n+' 分净流入达标 '+ins.length+' 个 · 净流出达标 '+outs.length+' 个</span></div>';
     part.innerHTML=controls;
     el.append(part);
     if(complete){
       const [a,b]=selected,g=detail(a,b,t,n),[x,y]=sectorsWithValues;
       const way=direction(x.v,y.v);
       const changed=way&&x.flip&&y.flip;
       const msg=way===null?'缺少同窗数据':changed?'流入与流出对调':way?'反向变化':
         x.side&&y.side?'同向变化':'未达到反向门槛';
       const badge='<span class="themeBadge '+(way?'gold':'dim')+'">'+msg+(g.active?' · '+len(g.active):'')+'</span>';
       const tile=(o,i)=>{
         const r=rows.find(q=>String(q.id)===alias(o.s));
         return '<div class="fpTile"><div><i class="fpDot"></i><strong>'+esc(o.s.name)+'</strong><small>'+label(o,r)+'</small></div>'+
           money(o.v)+'<small>上一段 '+n+' 分 '+amount(o.previous)+'</small></div>';
       };
       const trail=g.runs.slice().reverse().map(r=>{
         const start=clock(r.start),end=clock(r.end);
         const when=r.start===r.end?start:start+'–'+end;
         const tag=ctx.jump?'button':'div';
         const attr=ctx.jump?' type="button" data-pair-jump="'+r.end+'" title="回放至 '+end+'"':'';
         return '<'+tag+attr+'><time>'+when+'</time><span>'+len(r)+'</span>'+money(r.x)+money(r.y)+'</'+tag+'>';
       }).join('');
       const block=document.createElement('div');
       block.className='fpGrid';
       block.innerHTML='<div class="fpSeries"><div class="fpTiles">'+sectorsWithValues.map(tile).join('')+'</div>'+
        '<div class="deskBar"><b>滚动 '+n+' 分钟净额 · 亿</b>'+badge+'</div>'+
        '<div id="flowPairPlot" class="chart"></div></div>'+
        '<div class="fpList"><div class="deskBar"><b>反向变化时间轴</b><span class="deskNote">可比时点 '+g.valid+'/'+g.eligible+(ctx.jump?' · 点击回放':'')+'</span></div>'+
        '<div class="fpRow"><span>时段</span><span>时长</span><span>甲 · 末值</span><span>乙 · 末值</span></div>'+
        '<div class="fpTrail">'+(trail||'<p class="deskNote">'+(g.valid?'尚未出现达标的反向组合。':'等待两个板块的同窗样本。')+'</p>')+'</div></div>';
       part.append(block);
       const trailEl=block.querySelector('.fpTrail');
       trailEl.scrollTop=state.scroll;
       trailEl.onscroll=()=>{if(el.isConnected)state.scroll=trailEl.scrollTop};
       ctx.plot('flowPairPlot',selected.map((s,i)=>({name:s.name,c:i?'gold':'blue',v:g.values[i]})),'',2,true);
     }else part.insertAdjacentHTML('beforeend','<p class="deskNote">'+(manual?'请分别选择两个板块。':unavailable+'。也可手动选择两个板块。')+'</p>');
     part.insertAdjacentHTML('beforeend','<p class="deskNote fpRule">两侧区间净额方向相反且各至少 500 万元才计入时间轴。按交易分钟滚动，连续达标从首个时点计时，缺样中断。自动优先选择较前一等长区间双双反转的组合，再取两侧净额绝对值最大的板块。'+
       '近 5 日曾活跃的题材转入或转出会标记为主线。科技与防御用数字经济、银行示例。题材可能重叠，反向变化无法证明同一笔资金转移。</p>');
     el.onchange=e=>{
       const i=e.target.dataset.pairPos;
       if(i===undefined)return;
       const s=choose[e.target.value];
       if(!s)return;
       const next=[list?.[0]?.name||'',list?.[1]?.name||''];
       if(next[1-i]===s.name)next[1-i]=next[i];
       next[i]=s.name;
       state.manual=next;state.scroll=0;
       render(el,ctx);
       el.querySelector('[data-pair-pos="'+i+'"]')?.focus({preventScroll:true});
     };
     part.onclick=e=>{
       const b=e.target.closest('button');
       if(!b)return;
       const {pairDo:act,pairJump:at}=b.dataset;
       if(at&&ctx.jump){
         state.manual=names;
         return ctx.jump(at);
       }
       if(act==='swap')state.manual=names.slice().reverse();
       else if(act==='auto')state.manual=null;
       else if(act==='tech'&&preset)state.manual=[tech.name,bank.name];
       else if(act==='focus'&&focus&&other)state.manual=[focus.name,other.name];
       else if(windows.includes(+act))state.n=+act;
       else return;
       state.scroll=0;render(el,ctx);
       el.querySelector('[data-pair-do="'+act+'"]')?.focus({preventScroll:true});
     };
   }
   el.querySelector('[data-pair-toggle]').onclick=()=>{
     state.wide=!wide;render(el,ctx);
     el.querySelector('[data-pair-toggle]').focus({preventScroll:true});
   };
 }
 window.DeskPair={render,highlight,open};
})();
