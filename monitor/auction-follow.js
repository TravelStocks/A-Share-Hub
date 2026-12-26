// Opening-auction follow-through. All checkpoints use the same-day market
// snapshot, and observations later than the cursor are never ranked or read.
(() => {
  'use strict';
  const node=typeof module==='object'&&module.exports;
  const {clock,idx,times:market}=node?require('./pulse-model.js'):window.PulseModel;
  const checkpoints=['0930','0935','0945','1000'];
  const sessions=[...market.slice(0,121),'1300',...market.slice(121)];
  const finite=Number.isFinite;
  const amount=v=>finite(v)?(v>0?'+':'')+(v/1e8).toFixed(2):'—';
  const tone=v=>v>0?'up':v<0?'down':'dim';
  const kinds=['继续走强','分歧回流','持续偏弱','弱转强','盘中新启动'];
  const shortReasons=[
    '竞价及开盘各检查点均在前列，当前强度高于竞价。',
    '竞价在前列，开盘曾偏弱，当前重回前列且累计净额高于最近偏弱点。',
    '竞价在前列，当前与上一检查点均偏弱。',
    '竞价强度为负，当前进入前列且累计净额为正。',
    '竞价强度非负但不在前列，09:30 仍未进前列，之后进入前列且累计净额为正。'
  ];
  const focused=p=>p.strength>0&&p.rank<=Math.ceil(p.n*.1);
  const weak=p=>p.strength<=0||p.rank>Math.ceil(p.n*.2);
  function classify(path){
    const base=path[0],current=path.at(-1);
    if(!base||!current||path.length<2||path.some(p=>!p||!finite(p.strength)))return '缺档';
    if(path.some(p=>!p.enough))return '覆盖不足';
    if(focused(base)){
      const prior=path.slice(1,-1);
      if(weak(current)&&prior.length&&weak(prior.at(-1)))return kinds[2];
      if(focused(current)){
        const dip=prior.findLast(weak);
        if(dip){
          if(!finite(current.net)||!finite(dip.net))return '资金缺档';
          return current.net>dip.net?kinds[1]:'回流待证';
        }
        if(current.strength>base.strength&&prior.every(focused))return kinds[0];
        return '仍在前列';
      }
      return '开盘分歧';
    }
    if(focused(current)){
      if(!finite(current.net))return '资金缺档';
      if(current.net<=0)return '流入待证';
      if(base.strength<0)return kinds[3];
      if(!focused(path[1]))return kinds[4];
      return '开盘转强';
    }
    return '观察';
  }

  function ranked(rows,t,total){
    const active=rows.map(r=>r.points[t]).filter(p=>finite(p.strength)).sort((a,b)=>b.strength-a.strength);
    const n=active.length,enough=n>=40&&n>=.8*total;
    let rank=0;
    active.forEach((p,i)=>{
      if(!i||p.strength!==active[i-1].strength)rank=i+1;
      Object.assign(p,{rank,n,enough});
    });
    return {n,enough,flows:active.filter(p=>finite(p.net)).length};
  }
  function openingStocks(ctx,m,ticks,stamp){
    const {d,lines={},tape}=ctx;
    const livePool=d.stamp===stamp&&(!d.stale&&(d.active||d.coverage?.source==='minute')||stamp==='1500');
    const pool=new Map((d.stocks||[]).filter(s=>s.kind==='up'||s.kind==='broken').map(s=>[s.code,s]));
    const names=m.stocks.filter(s=>s.side==='up');
    const end=sessions.indexOf(stamp);
    return names.map(s=>{
      const raw=lines[s.code],member=pool.get(s.code);
      const q=raw?.day===d.day&&raw.code===s.code?raw:null;
      const limit=q?.limitUp||member?.limit;
      const cap=finite(limit)&&limit>0?Math.round(limit*100):null;
      const prices=new Map();
      for(const p of q?.points||[]){
        if(!Array.isArray(p)||!/^\d\d:\d\d$/.test(p[0]))continue;
        const t=p[0].replace(':','');
        if(t<'0930'||t>stamp||!cap)continue;
        const cents=finite(p[1])?Math.round(p[1]*100):null;
        const conflict=prices.has(t)&&prices.get(t)!==cents;
        prices.set(t,conflict||!cents||cents<0||cents>cap?null:cents);
      }
      const ranks=tape?.day&&tape.day!==d.day?null:tape?.ranks?.get?.(s.code);
      const states={};
      let opened='',resealed='',observed=0;
      for(let i=0;i<=end;i++){
        const t=sessions[i],price=prices.get(t);
        // PulseFeed's 241-tick grid omits 13:00. Never reuse 11:30 there.
        const measured=t==='1300'?undefined:ranks?.[i>120?i-1:i];
        let status=measured===-1?false:measured===null||finite(measured)&&measured>=0?true:
          finite(price)?price===cap:null;
        if(t===stamp&&livePool&&member)status=member.kind==='up';
        if(status!==null)observed++;
        if(status===false&&!opened)opened=t;
        if(status===true&&opened&&!resealed)resealed=t;
        if(ticks.includes(t))states[t]=status===null?'缺档':!status?'已打开':opened?'已回封':'封板';
      }
      // The current pool may identify a short opening missed by minute prices.
      // Its count gives no opening time and is never copied to earlier ticks.
      if(livePool&&member?.kind==='up'&&member.count>0)states[stamp]='已回封';
      return {...s,states,opened,resealed,observed,n:end+1,status:states[stamp],available:!!member};
    });
  }

  function analyze(ctx,m){
    const {d}=ctx;
    const wall=d.updated?.startsWith(d.day+'T')?d.updated.slice(11,16).replace(':',''):'';
    const stamp=wall&&wall<d.stamp?wall:d.stamp;
    if(!sessions.includes(stamp)||m?.day!==d.day||m.end!==10)return null;
    const ticks=checkpoints.filter(t=>t<=stamp);
    if(!ticks.includes(stamp))ticks.push(stamp);
    // Beyond the opening half-hour use a five-minute check to distinguish a
    // late reversal from an opening trend. Surface that checkpoint in the table.
    if(stamp>'1005'){
      const p=market[idx(stamp)-5];
      if(!ticks.includes(p))ticks.splice(-1,0,p);
    }
    const byName=new Map((d.sectors||[]).filter(s=>s.name).map(s=>[s.name,s]));
    const names=[...new Set([...Object.keys(m.sectors),...byName.keys()])];
    const total=Math.max(m.total||0,names.length);
    const rows=names.map(name=>{
      const s=byName.get(name),points={'0925':{strength:m.sectors[name]?.[10]}};
      for(const t of ticks)points[t]={strength:s?.line?.[t],net:s?.money?.[t]};
      return {name,points,base:points['0925'],now:points[stamp]};
    });
    const ordered=['0925',...ticks];
    const coverage=Object.fromEntries(ordered.map(t=>[t,ranked(rows,t,total)]));
    for(const r of rows)r.state=classify(ordered.map(t=>r.points[t]));
    const stocks=openingStocks(ctx,m,ticks,stamp);
    return {rows,ticks,stamp,coverage,stocks,total,expected:m.series?.ZT?.[10]};
  }

  function render(el,ctx,m,tabs,back){
    const result=analyze(ctx,m),{esc,jump}=ctx;
    const action=(key,value,label,on)=>'<button type="button" class="deskChip" data-af-'+key+'="'+value+'" aria-pressed="'+on+'">'+label+'</button>';
    const frame=t=>typeof jump==='function'?
      '<button type="button" class="auctionLink afJump" title="回放 '+clock(t)+'" data-af-jump="'+t+'">'+clock(t)+'</button>':clock(t);
    const theme=name=>typeof ctx.inspect==='function'&&name&&name!=='未分类'?
      '<button type="button" class="auctionLink" data-af-theme="'+esc(name)+'">'+esc(name)+'</button>':esc(name);
    const {afFilter='',afSort='base',afAll=''}=el.dataset;
    const old=el.querySelector?.('.afRules')?.open;
    el.onclick=e=>{
      const button=e.target.closest('button');
      if(!button||!el.contains(button))return;
      const b=button.dataset;
      if(b.auctionMode==='match')return back();
      if(!result)return;
      if(b.afJump&&sessions.includes(b.afJump)&&b.afJump<=result.stamp)return jump?.(b.afJump);
      if(b.afTheme)return ctx.inspect?.(b.afTheme,'life');
      if(b.afStock)return ctx.openStock?.(b.afStock);
      if(b.afFilter!==undefined){el.dataset.afFilter=b.afFilter;el.dataset.afAll=''}
      else if(b.afSort)el.dataset.afSort=b.afSort;
      else if(b.afMore!==undefined)el.dataset.afAll=afAll?'':'1';
      else return;
      render(el,ctx,m,tabs,back);
    };
    if(!result){
      el.innerHTML=tabs+'<p class="deskNote">等待 09:30 开盘后首个可用的交易分钟。竞价阶段暂不判断开盘承接。</p>';
      return;
    }
    const {rows,ticks,coverage,total,stamp,stocks,expected}=result;
    const times=['0925',...ticks];
    const chosen=rows.filter(r=>!afFilter||r.state===afFilter||afFilter==='other'&&!kinds.includes(r.state));
    const sortValue=r=>afSort==='net'?r.now.net:afSort==='now'?r.now.strength:r.base.strength;
    const score=r=>finite(sortValue(r))?sortValue(r):-Infinity;
    chosen.sort((a,b)=>score(b)-score(a)||(a.now.rank||Infinity)-(b.now.rank||Infinity)||a.name.localeCompare(b.name,'zh'));
    const active=rows.filter(r=>kinds.includes(r.state)).length;
    const initial=coverage['0925'].enough?rows.filter(r=>finite(r.base.strength)&&focused(r.base)):[];
    const comparable=initial.filter(r=>r.now.enough&&finite(r.now.strength));
    const held=comparable.filter(r=>focused(r.now)).length;
    const count=status=>stocks.filter(s=>s.status===status).length;
    const current=stocks.length-count('缺档');
    const tile=(label,value,note)=>'<div><span>'+label+'</span><b>'+value+'</b><small>'+note+'</small></div>';
    const covered=times.every(t=>coverage[t].enough);
    let html=tabs+'<div class="deskTiles">'+
      tile('竞价强势板块',coverage['0925'].enough?initial.length:'—','09:25 强度覆盖 '+coverage['0925'].n+' / '+total)+
      tile('竞价强势板块承接率',comparable.length?(100*held/comparable.length).toFixed(1)+'%':'—',
        comparable.length?'当前仍在前列 '+held+' / '+comparable.length+' 个可比板块':'当前无可比板块')+
      tile('竞价涨停股仍封板',current?count('封板')+count('已回封')+' / '+current:'—','当前可核实 '+current+' 家，含回封')+
      tile('已打开 / 已回封',current?count('已打开')+' / '+count('已回封'):'—','按当前板池或当分钟记录')+'</div>';
    const chip=(value,title,n)=>action('filter',value,title+' '+n,afFilter===value);
    html+='<div class="deskBar">'+chip('','全部',rows.length)+
      kinds.map(k=>chip(k,k,rows.filter(r=>r.state===k).length)).join('')+chip('other','其他',rows.length-active)+'</div>';
    if(!covered)html+='<p class="deskNote gold">'+times.filter(t=>!coverage[t].enough).map(t=>clock(t)+' 仅 '+coverage[t].n+' / '+total).join('，')+' 个板块有强度记录。只展示样本内排名，暂不判定承接类型。</p>';
    html+='<div class="deskBar"><strong>板块承接</strong>'+
      [['base','竞价排名'],['now','当前排名'],['net','当前净额']].map(([k,label])=>action('sort',k,label,k===afSort)).join('')+
      '<span class="deskNote">表头为强度覆盖。上行显示排名和强度，下行为累计净额（亿）'+(jump?' · 点时间回放':'')+'</span></div>';
    const title=t=>'<th>'+(t===stamp?'当前 ':'')+(t==='0925'?'09:25':frame(t))+
      '<small class="dim">'+coverage[t].n+' / '+total+'</small></th>';
    const cell=(r,t)=>{
      const p=r.points[t];
      return '<td>'+(p.rank?'<b class="'+(focused(p)?'up':'')+'">#'+p.rank+'</b> <span class="dim">'+p.strength+'</span>':'—')+
        (t==='0925'?'':'<small class="'+tone(p.net)+'">'+amount(p.net)+'</small>')+'</td>';
    };
    const body=chosen.slice(0,afAll?undefined:15).map(r=>{
      const color=r.state===kinds[2]?'down':kinds.includes(r.state)?'up':r.state==='开盘分歧'?'gold':'dim';
      return '<tr><td>'+theme(r.name)+'<small class="'+color+'">'+r.state+'</small></td>'+times.map(t=>cell(r,t)).join('')+'</tr>';
    }).join('');
    html+='<div class="deskTable afTable afSectors"><table aria-label="竞价后强度排名与累计资金净额"><thead><tr><th>板块 / 状态</th>'+
      times.map(title).join('')+'</tr></thead><tbody>'+body+'</tbody></table>'+
      (body?'':'<p class="deskNote">当前没有符合此分类的板块。</p>')+'</div>';
    if(chosen.length>15)html+='<div class="deskBar">'+action('more','1',afAll?'收起至前 15 个':'显示全部 '+chosen.length+' 个板块',!!afAll)+'</div>';
    html+='<details class="rollRules afRules"'+(old?' open':'')+'><summary>承接类型如何判断</summary>'+
      '<p class="deskNote">按表头时间逐点对照。10:05 后增加当前前 5 个交易分钟的检查点。排名取当时有记录的板块，强度相同并列。每列至少 40 个且覆盖达 80% 才判定。强度为正且排名前 10% 视为前列，非正或排名在前 20% 之外视为偏弱。净额为该时刻的累计值，缺失用 — 表示。</p>'+
      '<ul>'+kinds.map((k,i)=>'<li><b>'+k+'</b>　'+shortReasons[i]+'</li>').join('')+'</ul></details>';
    const names=stocks.map(s=>{
      const title=s.available&&ctx.openStock?'<button type="button" class="auctionLink" data-af-stock="'+s.code+'">'+esc(s.name)+'</button>':esc(s.name);
      const status=t=>'<td class="'+(s.states[t]==='已打开'?'down':s.states[t]==='缺档'?'dim':'up')+'">'+s.states[t]+'</td>';
      return '<tr><td>'+title+'<small class="dim">'+s.code+'</small></td><td>'+theme(s.group)+'</td>'+
        ticks.map(status).join('')+'<td>'+(s.opened?frame(s.opened):'—')+' / '+(s.resealed?frame(s.resealed):'—')+
        '</td><td>'+s.observed+' / '+s.n+'</td></tr>';
    }).join('');
    html+='<div class="deskBar"><strong>竞价涨停股</strong><span class="deskNote">09:25 可核实 '+stocks.length+' / '+(finite(expected)?expected:'—')+' 家 · 仅非 ST</span></div>'+
      (names?'<div class="deskTable afTable"><table aria-label="竞价涨停股开板和回封轨迹"><thead><tr><th>个股</th><th>题材</th>'+
        ticks.map(t=>'<th>'+(t===stamp?'当前 ':'')+frame(t)+'</th>').join('')+
        '<th>首见打开 / 回封</th><th>可核实分钟</th></tr></thead><tbody>'+names+'</tbody></table></div>':
        '<p class="deskNote">暂无首次封板时间为 09:25 的可核实个股。</p>')+
      '<p class="deskNote">当前状态优先取同日板池。历史检查点优先取实测封单快照，其次对比同分钟价格和涨停价。首见时间只标记观测到的分钟，可能漏掉分钟内的短暂开板。板池确认回封但缺少分钟证据时，首见时间留空。</p>';
    el.innerHTML=html;
  }
  const api={analyze,classify,kinds,render};
  if(node)module.exports=api;
  else window.AuctionFollow=api;
})();
