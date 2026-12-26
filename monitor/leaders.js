/* 同题材的已知触板先后、分时和联动。ctx 中的板池及昨日样本由主看板按时点提供。 */
(function(root){
'use strict';
const key=s=>String(s||'').trim().replace(/概念$/,'').toLowerCase();
const finite=Number.isFinite;
const positive=n=>finite(n)&&n>0;
const pad=n=>String(n).padStart(2,'0');
const clock=m=>pad(Math.floor(m/60))+':'+pad(m%60);
const esc=v=>String(v??'').replace(/[&<>"']/g,t=>({'&':'&amp;','<':'&lt;','>':'&gt;', '"':'&quot;',"'":'&#39;'}[t]));
const fmt=(n,unit='%')=>finite(n)?(n>0?'+':'')+n.toFixed(2)+unit:'—';
const tone=n=>n>0?'up':n<0?'down':'dim';
const height=s=>s.kind==='up'&&Number.isInteger(s.boards)&&s.boards>0?s.boards:0;
const board=n=>n?n+'板':'—';
const money=n=>positive(n)?n>=1e8?(n/1e8).toFixed(2)+'亿':Math.round(n/1e4)+'万':'—';

// Keep both noon ticks for the shared chart, but ignore the lunch recess in returns.
const ticks=Array.from({length:242},(_,i)=>clock(i<=120?570+i:780+i-121));
const slots=new Map(ticks.map((t,i)=>[t,i]));
function parse(t){
  const m=String(t||'').match(/^(\d\d):?([0-5]\d)(?::?([0-5]\d))?$/);
  if(!m)return null;
  const hm=m[1]+':'+m[2],slot=slots.get(hm),auction=hm>='09:15'&&hm<'09:30';
  if(!auction&&slot==null)return null;
  return {hm,time:hm+':'+(m[3]||'00'),slot,idx:auction?-1:slot>120?slot-1:slot};
}
const toSlot=(idx,afternoon=false)=>idx>120||idx===120&&afternoon?idx+1:idx;
function quotes(line,code,day,at){
  const prices=Array(242).fill(null);
  if(!line||!at||line.day&&line.day!==day||line.code&&line.code!==code)return {prices};
  for(const [t,p] of line.points||[]){
    const tick=parse(t);
    if(tick?.slot!=null&&tick.hm<=at.hm&&positive(p))prices[tick.slot]=p;
  }
  return {prices,prev:line.prev};
}
function change(row,start,end){
  const a=row.prices[start],b=row.prices[end];
  return positive(a)&&positive(b)?100*(b/a-1):null;
}
function pool(ctx){
  const d=ctx.d||{},at=parse(d.stamp),themes=new Map();
  const group=name=>{
    const k=key(name);
    if(!k||k==='未分类')return null;
    if(!themes.has(k))themes.set(k,{name,k,today:[],prior:[],down:[],sealed:0});
    return themes.get(k);
  };
  for(const s of ctx.stocks||d.stocks||[]){
    if(s.st||!at)continue;
    const first=parse(s.first);
    if(s.kind==='down'){
      if((parse(s.last)?.hm||'')<=at.hm)group(s.group)?.down.push(s);
      continue;
    }
    if(!['up','broken'].includes(s.kind)||first&&first.hm>at.hm)continue;
    const g=group(s.group);
    if(!g)continue;
    g.today.push(s);
    if(s.kind==='up')g.sealed++;
  }
  for(const s of ctx.group?.all?.rows||ctx.previousRows||[]){
    if(!s.st&&finite(s.pct))group(s.group)?.prior.push(s);
  }
  const choices=[...themes.values()].sort((a,b)=>b.sealed-a.sealed||b.today.length-a.today.length||
    b.prior.length-a.prior.length||a.name.localeCompare(b.name,'zh-CN'));
  const focus=ctx.theme?group(ctx.theme):choices[0];
  if(focus&&!choices.includes(focus))choices.unshift(focus);
  return {at,choices,theme:focus||{name:ctx.theme||'',k:'',today:[],prior:[],down:[],sealed:0}};
}
function summary(ctx){
  const {theme}=pool(ctx),top=Math.max(0,...theme.today.map(height));
  if(!theme.today.length)return theme.down.length?theme.down.length+'只跌停':'暂无触板';
  return (top?board(top)+' · ':'')+theme.sealed+'封'+(theme.today.length-theme.sealed)+'炸';
}

// Pulse can contain a precise pool event and its next-minute price confirmation.
function timeline(ctx,rows,at){
  const byCode=new Map(rows.map(r=>[r.code,r])),raw=[],out=[],last=new Map();
  function add(code,label,t,source){
    const row=byCode.get(code),tick=parse(t);
    if(!row||!tick||tick.hm>at.hm)return;
    if(row.first&&tick.time<row.first.time)return;
    raw.push({...tick,code,name:row.name,label,source});
  }
  for(const r of rows){
    add(r.code,'首封',r.first?.time,'板池');
    if(r.kind==='up'&&r.count>0)add(r.code,'回封',r.last,ctx.d.replay&&at.hm!=='15:00'?'分钟重建':'板池');
  }
  for(const e of ctx.events||[]){
    if(e.target==='stock'&&(!e.day||e.day===ctx.d.day)&&['炸板','回封'].includes(e.label))
      add(e.value,e.label,e.time,e.source||'事件');
  }
  raw.sort((a,b)=>a.time.localeCompare(b.time));
  for(const e of raw){
    const prev=last.get(e.code);
    if(prev&&e.label===prev.label&&
      (e.hm===prev.hm||e.idx-prev.idx<=1&&/分钟/.test(e.source+prev.source))){
      if(/分钟/.test(prev.source)&&!/分钟/.test(e.source))Object.assign(prev,e);
      continue;
    }
    out.push(e);
    last.set(e.code,e);
  }
  return out.sort((a,b)=>a.time.localeCompare(b.time));
}
function links(events,focus,rows,at,span){
  const own=events.filter(e=>e.code===focus.code);
  return own.map((event,i)=>{
    // End at a reversal. Without a reliable order within one minute we exclude that minute.
    const next=own[i+1],reversed=next&&next.idx<=event.idx+span;
    const stop=Math.min(event.idx+span,at.idx,reversed?next.idx-1:Infinity);
    const following=new Map();
    for(const e of events){
      if(e.code===focus.code||e.idx<=event.idx||e.idx>stop||following.has(e.code))continue;
      if((event.label==='炸板')===(e.label==='炸板'))following.set(e.code,e);
    }
    // Use members already touched at event time for the equal-weight peer change.
    const peers=rows.filter(r=>r.code!==focus.code&&r.first&&r.first.time<=event.time);
    const end=stop===at.idx?at.slot:toSlot(stop);
    const changes=stop>event.idx?peers.map(r=>change(r,event.slot,end)).filter(finite):[];
    return {event,followers:[...following.values()],observed:Math.max(0,stop-event.idx),reversed:!!reversed,
      peerCount:changes.length,peerMean:mean(changes)};
  }).reverse();
}
function mean(values){return values.length?values.reduce((x,y)=>x+y,0)/values.length:null}
function maxima(rows,score){
  const max=Math.max(0,...rows.map(score).filter(finite));
  return max>0?rows.filter(s=>score(s)===max):[];
}
function analyze(ctx,opts={}){
  const {at,choices,theme}=pool(ctx),span=[3,5,10].includes(opts.span)?opts.span:5;
  const prior=theme.prior.slice().sort((a,b)=>height(b)-height(a));
  const rows=theme.today.map(s=>{
    const q=quotes(ctx.lines?.[s.code],s.code,ctx.d.day,at);
    const validAmount=!(ctx.d.replay&&at.hm!=='15:00')&&positive(s.amount);
    return {...s,...q,first:parse(s.first),amount:validAmount?s.amount:null,
      move:change(q,toSlot(at.idx-span,at.slot>=121),at.slot),roles:[]};
  }).sort((a,b)=>(a.first?.time||'99').localeCompare(b.first?.time||'99')||a.code.localeCompare(b.code));
  const known=rows.filter(r=>r.first),first=known[0]?.first.time,last=known.at(-1)?.first.time;
  const top=maxima(rows,height),early=known.filter(r=>r.first.time===first);
  const large=maxima(rows,r=>r.amount),fast=maxima(rows,r=>r.move);
  const late=first!==last?known.filter(r=>r.first.time===last):[];
  const roles=[
    ['最高板',top,r=>board(height(r))],
    ['先锋',early,r=>r.first.time],
    ['容量',large,r=>money(r.amount)],
    ['弹性',fast,r=>fmt(r.move)],
    ['后排',late,r=>r.first.time]
  ];
  roles.forEach(([role,list])=>list.forEach(r=>r.roles.push(role)));
  const focus=rows.find(r=>r.code===opts.focus)||top[0]||early[0]||rows[0];
  const events=timeline(ctx,rows,at);
  const chain=focus?links(events,focus,rows,at,span):[];
  const peers=rows.filter(r=>r!==focus).map(r=>r.move).filter(finite);
  const compare=[...new Set([focus,...roles.map(([,list])=>list[0]),...rows])].filter(r=>r&&positive(r.prev)&&r.prices.some(positive)).slice(0,4);
  const chart=compare.map((r,i)=>({name:r.name,c:['blue','gold','violet','green'][i],
    v:r.prices.map(p=>positive(p)?100*(p/r.prev-1):null)}));
  return {choices,theme,at,span,rows,prior,roles,focus,chain,chart,peerMean:mean(peers),peerCount:peers.length,priorTop:maxima(prior,height)};
}

const selections=new WeakMap();
function render(el,ctx){
  const selection=selections.get(el)||{span:5};
  const id=ctx.d?.day+'|'+key(ctx.theme);
  if(selection.id!==id)Object.assign(selection,{id,focus:null});
  selections.set(el,selection);
  const model=analyze(ctx,selection);
  const {theme,rows,prior,roles,focus,span,choices,chain,chart,peerMean,peerCount}=model;
  const pick=(op,value,html,active,cls='deskChip',extra='')=>
    `<button class="${cls}" type="button" data-ld="${op}" data-ref="${esc(value)}"${active==null?'':' aria-pressed="'+active+'"'} ${extra}>${html}</button>`;
  const compactNumber=n=>`<span class="${tone(n)}">${fmt(n)}</span>`;
  const name=(s,yesterday=false)=>{
    const live=yesterday?(ctx.stocks||[]).find(x=>x.code===s.code):s;
    const canOpen=live||(ctx.previousRows||[]).some(x=>x.code===s.code);
    return canOpen?pick('stock',s.code,esc(s.name),null,'ldLink',`data-kind="${esc(live?.kind)}"`):esc(s.name);
  };
  const stamp=t=>{
    const tick=typeof t==='string'?parse(t):t;
    if(!tick||tick.hm>model.at?.hm)return '—';
    return ctx.jump&&tick.slot!=null?
      pick('jump',tick.hm.replace(':',''),esc(tick.time),null,'ldTime','title="回看这一分钟"'):esc(tick.time);
  };
  const groupSelect=choices.map((g,i)=>`<option value="${i}" ${g.k===theme.k?'selected':''}>${esc(g.name)} · ${g.sealed}封${g.today.length-g.sealed}炸</option>`).join('');
  const top=roles[0][1],formerly=model.priorTop;
  const currentName=s=>name(s);
  const topList=(list,old=false)=>list.length?`${board(height(list[0]))} ${list.slice(0,3).map(r=>name(r,old)).join('、')}${list.length>3?' 等'+list.length+'只':''}`:'—';
  const parts=[`<div class="ldPanel"><div class="deskBar">
    <select aria-label="切换题材" class="ldSelect" data-ld-theme>${groupSelect||'<option>暂无题材</option>'}</select>
    <span class="dim">观察窗口</span>
    ${[3,5,10].map(v=>pick('span',v,v+'分',v===span)).join('')}
    <span class="dim">${esc(model.at?.hm)} · ${theme.sealed} 封 / ${rows.length-theme.sealed} 炸 / ${ctx.d?.downMissing?'—':theme.down.length} 跌停</span>
  </div>
  <div class="ldHeight"><span>昨高 ${topList(formerly,true)}</span><span>今日在封最高 ${topList(top)}</span></div>`];
  if(theme.down.length)parts.push(`<div class="ldRisk"><b class="down">跌停</b> ${theme.down.map(currentName).join('、')}</div>`);
  if(focus){
    const roleDetails=['在封高度','最早首封','累计成交额','近'+span+'分涨幅','最晚首封'];
    parts.push(`<div class="ldRoles">${roles.map(([role,list,value],i)=>{
      const s=list.find(r=>r===focus)||list[0];
      const titles=`<span>${role} <small>${roleDetails[i]}</small></span>`;
      if(!s)return `<div>${titles}<b>—</b><small>${role==='弹性'&&rows.some(s=>finite(s.move))?'无正涨幅':role==='后排'?'无先后差':'暂无数据'}</small></div>`;
      const body=`${titles}<b>${esc(s.name)}${list.length>1?' 等'+list.length+'只':''}</b><small>${esc(value(s))}</small>`;
      return pick('focus',s.code,body,s===focus,'ldRole','title="以该股为联动观察对象"');
    }).join('')}</div>`);
    const diff=finite(focus.move)&&finite(peerMean)?focus.move-peerMean:null;
    const badges=chart.map(s=>`<span style="color:var(--${s.c})">● ${esc(s.name)}</span>`).join('');
    const selector=rows.map(s=>`<option value="${esc(s.code)}" ${s===focus?'selected':''}>${esc(s.name)} · ${s.kind==='broken'?'已炸':height(s)?board(height(s)):'在封'}</option>`).join('');
    const detail=chain.map(link=>{
      const {event:e,followers,observed,reversed}=link;
      const follow=followers.map(f=>`<span>${name(rows.find(r=>r.code===f.code))} ${stamp(f)} ${f.label}</span>`).join('');
      const summary=observed>0?
        (followers.length?(e.label==='炸板'?'随后炸板 ':'随后首封或回封 ')+followers.length+' 只':'未观察到同向事件'):'暂无后续窗口';
      return `<li>
        <div class="ldEvent"><strong class="${e.label==='炸板'?'down':'up'}">${e.label}</strong>
        ${stamp(e)} <small>${esc(e.source)}</small></div>
        <div><b>${summary}</b> <small>已观察 ${observed} 分${reversed?' · 至下次异动前':''}</small>
          ${follow?'<div class="ldFollowers">'+follow+'</div>':''}
          ${link.peerCount?`<div>当时已触板的另 ${link.peerCount} 只均涨跌 ${compactNumber(link.peerMean)}</div>`:''}
        </div></li>`;
    }).join('');
    parts.push(`<div class="deskBar"><b>观察股</b><select aria-label="切换观察股" class="ldSelect" data-ld-focus>${selector}</select>
      <span>近 ${span} 分 ${compactNumber(focus.move)}</span>
      <span>其余 ${peerCount} 只有效均值 ${compactNumber(peerMean)}</span>
      <b class="${tone(diff)}">${finite(diff)?'相差 '+fmt(diff,' 个百分点'):'暂无可比价差'}</b>
    </div>
    <div class="ldCompare">
      <div>
        <div class="ldTitle">相对昨收涨跌幅</div>
        <div class="deskBar ldLegend">${badges}</div>
        <div class="chart" id="leaderChart">${chart.length?'':'暂无同日分时'}</div>
      </div>
      <div>
        <div class="ldTitle">${name(focus)} 异动后 ${span} 分钟</div>
        <ol class="ldChain">${detail||'<li>未记录可核实的事件时刻</li>'}</ol>
      </div>
    </div>
    <p class="deskNote">竞价首封从 09:30 起计。联动只记随后交易分钟内、同题材其他股票的首次同向事件，按代码去重。观察股下一次异动所在分钟起另计。先后顺序不代表因果。${ctx.jump?'点击时间可回看。':''}</p>`);
    const heights=[...new Set(rows.map(height).filter(Boolean))].sort((a,b)=>b-a);
    const jumpHeight=heights.length>1?heights.map(n=>pick('focus',rows.find(r=>height(r)===n).code,board(n),height(focus)===n)).join(''):'';
    parts.push(`<div class="deskBar"><b>首封顺序</b>${jumpHeight?'<span class="dim">切换观察高度</span>'+jumpHeight:''}</div>
      <div class="deskTable"><table><thead><tr><th>个股</th><th>观察</th><th>角色</th><th>首封</th><th>状态</th><th>开板</th><th>近 ${span} 分</th><th>涨跌幅</th><th>成交额</th></tr></thead>
      <tbody>${rows.map(r=>`<tr class="${r===focus?'ldActive':''}">
        <td>${name(r)}</td><td>${pick('focus',r.code,r===focus?'观察中':'对照',r===focus)}</td>
        <td>${r.roles.join(' · ')||'—'}</td><td>${stamp(r.first)}</td>
        <td class="${r.kind==='broken'?'down':'up'}">${r.kind==='broken'?'已炸':height(r)?board(height(r)):'在封'}</td>
        <td>${Number.isInteger(r.count)?r.count+'次':'—'}</td>
        <td>${compactNumber(r.move)}</td><td>${compactNumber(r.pct)}</td><td>${money(r.amount)}</td></tr>`).join('')}</tbody></table></div>
      <p class="deskNote">今日仅比较非 ST 主概念下的触板股。每股可有多个角色，并列按首封时间、代码排序。累计成交额可用 ${rows.filter(r=>positive(r.amount)).length}/${rows.length}，近 ${span} 分两端有价 ${rows.filter(r=>finite(r.move)).length}/${rows.length}。分时优先展示观察股和各角色中有数据的至多 4 只。</p>`);
  }else parts.push(`<p class="deskNote">${esc(theme.name||'所选题材')} 暂无可比较的首封或炸板样本。</p>`);
  if(prior.length){
    parts.push(`<div class="deskBar"><b>昨日同题材触板股</b><span class="dim">有今日行情 ${prior.length} 只 · 单独观察</span></div>
      <div class="deskTable"><table><thead><tr><th>个股</th><th>昨日状态</th><th>当前状态</th><th>涨跌幅</th><th>高点回撤</th></tr></thead>
      <tbody>${prior.map(r=>{
        const current=(ctx.stocks||[]).filter(s=>s.code===r.code);
        const up=current.find(s=>s.kind==='up');
        const state=r.floor||current.some(s=>s.kind==='down')?'跌停':up&&height(up)?board(height(up)):r.ceiling||up?'在封':current.some(s=>s.kind==='broken')?'已炸':'未封';
        return `<tr><td>${name(r,true)}</td><td>${r.kind==='broken'?'已炸':board(height(r))}</td>
          <td>${state}</td><td>${compactNumber(r.pct)}</td>
          <td>${finite(r.retreat)?r.retreat.toFixed(2)+'%':'—'}</td></tr>`;
      }).join('')}</tbody></table></div>`);
  }
  const scroll=[...(el.querySelectorAll?.('.deskTable,.ldChain')||[])].map(x=>[x.scrollLeft,x.scrollTop]);
  el.innerHTML=parts.join('')+'</div>';
  el.querySelectorAll?.('.deskTable,.ldChain').forEach((x,i)=>{if(scroll[i])[x.scrollLeft,x.scrollTop]=scroll[i]});
  if(chart.length)ctx.plot?.('leaderChart',chart,'%',1,true);
  el.onchange=e=>{
    if(e.target.matches('[data-ld-theme]'))ctx.pickTheme?.(choices[e.target.value].name);
    if(e.target.matches('[data-ld-focus]')){
      selection.focus=e.target.value;
      render(el,ctx);
    }
  };
  el.onclick=e=>{
    const button=e.target.closest('[data-ld]');
    if(!button)return;
    const {ld,ref,kind}=button.dataset;
    if(ld==='stock')ctx.openStock?.(ref,kind||undefined);
    if(ld==='jump')ctx.jump?.(ref);
    if(ld==='focus'||ld==='span'){
      selection[ld]=ld==='span'?Number(ref):ref;
      render(el,ctx);
    }
  };
}
const api={summary,render,analyze};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(root)root.DeskLeaders=api;
})(typeof window!=='undefined'?window:null);
