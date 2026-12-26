// 09:15–09:25 only. No 09:30 proxy for the opening match, even on replay.
(() => {
  'use strict';
  const follow=typeof module==='object'&&module.exports?require('./auction-follow.js'):window.AuctionFollow;
  const ticks=Array.from({length:11},(_,i)=>'09'+(15+i));
  const keys=['SZ','XD','ZT','DT','JJFD','ZTJE'];
  const finite=Number.isFinite;
  const number=v=>(typeof v==='number'||typeof v==='string'&&v.trim())&&finite(+v)?+v:null;
  const count=v=>Number.isSafeInteger(number(v))&&+v>=0?+v:null;
  const time=i=>'09:'+(15+i);
  const dayOK=day=>/^\d{4}-\d\d-\d\d$/.test(day);
  const archiveURL='https://raw.githubusercontent.com/TravelStocks/A-Share-Hub/intraday-data/auction/';
  const quoteURL='https://qt.gtimg.cn/q=sh000001,sz399001';

  // Both quotes must show the requested date and a post-match, pre-open time.
  // The amount in yuan must agree with the provider's rounded 10,000-yuan field.
  function validQuote(q,day){
    return dayOK(day)&&q?.day===day&&['sh000001','sz399001'].every(symbol=>{
      const v=q[symbol];
      return /^092[5-9][0-5]\d$/.test(v?.time)&&finite(v.yuan)&&v.yuan>0&&
        finite(v.wan)&&v.wan>0&&Math.abs(v.yuan-v.wan*1e4)<=10001;
    });
  }
  function parseQuote(raw,day){
    const q={day};
    for(const [,symbol,data] of raw.matchAll(/v_(sh000001|sz399001)="([^"]+)"/g)){
      const f=data.split('~'),stamp=f[30];
      if(f[2]!==symbol.slice(2)||!/^\d{14}$/.test(stamp)||stamp.slice(0,8)!==day.replaceAll('-',''))continue;
      q[symbol]={time:stamp.slice(8),yuan:number(f[35]?.split('/')[2]),wan:number(f[37])};
    }
    return validQuote(q,day)?q:null;
  }
  async function readQuote(day,request=fetch){
    const r=await request(quoteURL,{signal:AbortSignal.timeout(5000),cache:'no-store',credentials:'omit'});
    if(!r.ok)throw Error('Index HTTP '+r.status);
    return parseQuote(new TextDecoder('gb18030').decode(await r.arrayBuffer()),day);
  }
  function cutoff(d){
    const updated=d.updated?.startsWith(d.day+'T')?d.updated.slice(11,16).replace(':',''):'';
    let t=String(d.stamp||updated).replace(':','').slice(0,4);
    if(updated&&updated<t)t=updated;
    return !/^\d{4}$/.test(t)||t<'0915'?-1:t>='0925'?10:ticks.indexOf(t);
  }
  // Keep only the fields observable at the opening match. The final pool can
  // identify some 09:25 names, but it cannot reconstruct every opening order.
  function extract(d){
    if(!dayOK(d.day))throw Error('Invalid auction day');
    const end=cutoff(d);
    const series=Object.fromEntries(keys.map(k=>[k,ticks.map((_,i)=>{
      if(i>end||(i<10&&['ZT','DT','ZTJE'].includes(k)))return null;
      return count(d.trend?.[k]?.[i]);
    })]));
    const sectors={};
    for(const s of d.sectors||[]){
      if(!s.name||!s.line)continue;
      const points=ticks.map((t,i)=>i>end?null:number(s.line[t]));
      if(points.some(finite))sectors[s.name]=points;
    }
    const stocks=[];
    if(end===10)for(const s of d.stocks||[]){
      if(!/^\d{6}$/.test(s.code)||!s.name||s.st||/^\*?ST/i.test(s.name))continue;
      const up=['up','broken'].includes(s.kind)&&s.first==='09:25:00';
      if(!up&&!(s.kind==='down'&&s.last==='09:25:00'))continue;
      stocks.push({code:s.code,name:s.name,side:up?'up':'down',group:s.group||s.tags?.[0]||'未分类'});
    }
    stocks.sort((a,b)=>b.side.localeCompare(a.side)||a.code.localeCompare(b.code));
    return {day:d.day,series,sectors,total:d.sectors?.length||0,stocks};
  }

  function merge(a,b){
    if(!a||a.day!==b.day)return b;
    const join=(x,y)=>ticks.map((_,i)=>y?.[i]??x?.[i]??null);
    const series=Object.fromEntries(keys.map(k=>[k,join(a.series[k],b.series[k])]));
    const sectors={...a.sectors};
    for(const [k,v] of Object.entries(b.sectors))sectors[k]=join(sectors[k],v);
    const stocks=['up','down'].flatMap(side=>{
      const x=a.stocks.filter(s=>s.side===side),y=b.stocks.filter(s=>s.side===side);
      return y.length>=x.length?y:x;
    });
    const out={day:b.day,series,sectors,total:Math.max(a.total,b.total),stocks};
    if(validQuote(a.quote,b.day))out.quote=a.quote;
    else if(validQuote(b.quote,b.day))out.quote=b.quote;
    return out;
  }

  let archive={},loading=null,retry=0;
  const quotes=new Map(),tries=new Map();
  async function json(url){
    const r=await fetch(url,{credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(6000)});
    if(!r.ok)throw Error('Archive HTTP '+r.status);
    return r.json();
  }
  async function load(d){
    const day=d?.day;
    if(!dayOK(day))return;
    if(!loading&&Date.now()>=retry){
      retry=Date.now()+300000;
      loading=json('./impact-data/auction.json').then(data=>{archive=data})
        .catch(()=>{retry=Date.now()+30000}).finally(()=>{loading=null});
    }
    const stamp=d.updated?.startsWith(day+'T')?d.updated.slice(11,16):'';
    const live=stamp>='09:25'&&stamp<'09:30'&&!d.replay;
    const reads=[loading];
    if(cutoff(d)===10&&!quotes.has(day)&&!archive[day]?.quote&&day>='2026-12-28'&&Date.now()>(tries.get(day)||0)){
      tries.set(day,Date.now()+(live?9000:180000));
      const use=q=>{if(validQuote(q,day))quotes.set(day,q)};
      if(live)reads.push(readQuote(day).then(use).catch(()=>{}));
      else reads.push(json(archiveURL+day+'.json').then(use).catch(()=>{}));
    }
    await Promise.all(reads);
  }

  function model(d){
    const end=cutoff(d),today=extract(d);
    const row=end===10?merge(archive[d.day],today):today;
    const q=row.quote||quotes.get(d.day);
    if(end===10&&validQuote(q,d.day))row.quote=q;
    const last=ticks.findLastIndex((_,i)=>i<=end&&finite(row.series.SZ[i])&&finite(row.series.XD[i]));
    return {...row,end,last};
  }
  const fmt=v=>finite(v)?String(v):'—';
  const sign=v=>finite(v)?(v>0?'+':'')+v:'—';
  const money=v=>finite(v)?(v/1e8).toFixed(2)+' 亿':'—';
  const tone=v=>v>0?'up':v<0?'down':'dim';
  const delta=(a,b)=>finite(a)&&finite(b)?a-b:null;
  // Select the previous five sessions first. Missing values in a metric
  // cannot push its comparison window back to an older, better-covered day.
  function compare(m,i,history={},book=archive){
    const days=[...new Set([...Object.keys(history||{}),...Object.keys(book)])]
      .filter(day=>dayOK(day)&&day<m.day).sort().slice(-5);
    const prior=days.map(day=>book[day]?.day===day?book[day].series:null);
    const specs=[
      ['净上涨家数',s=>delta(s?.SZ?.[i],s?.XD?.[i]),'强于同期','弱于同期'],
      ['涨停封单额',s=>s?.JJFD?.[i],'封单放大','封单缩小'],
      ['涨停股成交额',s=>i===10?s?.ZTJE?.[i]:null,'成交额放大','成交额缩小']
    ];
    return specs.map(([name,value,above,below])=>{
      const values=prior.map(value).filter(finite).sort((a,b)=>a-b);
      const n=values.length,j=Math.floor(n/2),now=value(m.series);
      const median=n<3?null:n%2?values[j]:(values[j-1]+values[j])/2;
      const diff=delta(now,median);
      const signal=n<3?'样本不足':!finite(now)?'当时缺数':diff>0?above:diff<0?below:'与同期持平';
      return {name,n,now,median,diff,signal};
    });
  }
  function comparisonRow(m,i,history){
    const items=compare(m,i,history).map(({name,n,median,diff,signal},k)=>{
      const base=finite(median)?' · 中位 '+(k?money(median):sign(median)+' 家'):'';
      const change=!finite(diff)||diff===0?'':!k?' '+sign(diff)+' 家':
        median>0?' '+(diff>0?'+':'')+(100*diff/median).toFixed(1)+'%':'';
      return '<div><span>'+name+' · '+n+' 日'+base+'</span><b class="'+tone(diff)+'">'+signal+change+'</b></div>';
    });
    return '<section class="auctionCompare"><div><strong>'+time(i)+' 同期观察</strong>'+
      '<span>前 5 个交易日同分钟 · 至少 3 日可比</span></div>'+items.join('')+'</section>';
  }
  function summary({d}){
    if(!d)return '等待数据';
    const {series:a,last,end}=model(d);
    if(end<0)return '等待竞价';
    if(last<0)return '竞价暂缺';
    const net=a.SZ[last]-a.XD[last];
    return (last===10?'':'试')+(net===0?'涨跌持平':(net>0?'涨多':'跌多')+Math.abs(net)+'家');
  }
  function chart(s,end,focus){
    const x=i=>43+49*i,top=Math.max(500,...s.SZ,...s.XD);
    const y=v=>132-112*v/top;
    let html='<svg viewBox="0 0 556 165" role="img" aria-label="09:15 至 09:25 上涨和下跌家数变化">';
    for(const n of [0,Math.round(top/2),top]){
      html+='<path stroke="var(--line)" d="M43 '+y(n)+'H533"/><text x="36" y="'+(y(n)+4)+'" text-anchor="end">'+n+'</text>';
    }
    for(const i of [0,5,10])html+='<text x="'+x(i)+'" y="154" text-anchor="middle">'+time(i)+'</text>';
    html+='<path stroke="var(--muted)" stroke-dasharray="3 4" d="M'+x(focus)+' 9V132"/>';
    for(const k of ['SZ','XD']){
      const color=k==='SZ'?'var(--red)':'var(--green)';
      let path='',marks='';
      for(let i=0;i<=end;i++){
        const v=s[k][i];
        if(!finite(v))continue;
        path+=(finite(s[k][i-1])?'L':'M')+x(i)+' '+y(v);
        marks+='<circle fill="'+color+'" cx="'+x(i)+'" cy="'+y(v)+'" r="'+(i===focus?5:2.6)+'"><title>'+time(i)+' '+(k==='SZ'?'上涨':'下跌')+v+' 家</title></circle>';
      }
      html+='<path d="'+path+'" stroke="'+color+'" fill="none" stroke-width="2.5"/>'+marks;
    }
    return html+'</svg>';
  }
  function render(el,ctx){
    const {d,esc}=ctx,m=model(d),{end,series:s}=m;
    if(el.dataset.auctionDay!==d.day){
      el.dataset.auctionDay=d.day;
      delete el.dataset.auctionTick;
      delete el.dataset.auctionSort;
      delete el.dataset.afFilter;
      delete el.dataset.afAll;
    }
    el.onclick=null;
    const after=el.dataset.auctionMode==='follow';
    const tabs=follow?'<div class="deskBar" role="group" aria-label="选择竞价观察阶段">'+
      [['match','集合竞价'],['follow','开盘承接']].map(([k,title])=>'<button type="button" class="deskChip" data-auction-mode="'+k+
        '" aria-pressed="'+((k==='follow')===after)+'">'+title+'</button>').join('')+'</div>':'';
    const switchMode=mode=>{el.dataset.auctionMode=mode;render(el,ctx)};
    if(after&&follow)return follow.render(el,ctx,m,tabs,()=>switchMode('match'));
    if(end<0){
      el.innerHTML=tabs+'<p class="deskNote">等待 09:15 集合竞价。</p>';
      el.onclick=e=>{if(e.target.closest('[data-auction-mode="follow"]'))switchMode('follow')};
      return;
    }
    const i=Math.min(end,number(el.dataset.auctionTick)??(end===10?10:Math.max(0,m.last)));
    const up=s.SZ[i],down=s.XD[i],net=delta(up,down),done=i===10;
    const q=done?m.quote:null;
    const total=q?q.sh000001.yuan+q.sz399001.yuan:null;
    const tile=(name,val,help,cls='')=>'<div><span>'+name+'</span><b class="'+cls+'">'+val+'</b><small>'+help+'</small></div>';
    const chip=(prop,v,title,active)=>'<button type="button" class="deskChip" data-auction-'+prop+'="'+v+'" aria-pressed="'+active+'">'+title+'</button>';
    const queue=s.JJFD[i];
    const stamp=t=>t.slice(0,2)+':'+t.slice(2,4)+':'+t.slice(-2);
    const dataTime=q?'沪 '+stamp(q.sh000001.time)+' · 深 '+stamp(q.sz399001.time):'';
    const list=m.stocks.filter(r=>done&&['up','down'].includes(r.side));
    const rows=Object.entries(m.sectors).filter(([,v])=>finite(v[i])).map(([name,v])=>{
      const start=i>5?5:0;
      return {name,start:i?v[start]:null,strength:v[i],change:i?delta(v[i],v[start]):null};
    });
    const key=i&&el.dataset.auctionSort||'strength';
    const rank=r=>key==='strength'?r.strength:key==='rise'?r.change:-r.change;
    const ordered=rows.filter(r=>key==='strength'||finite(r.change)).sort((a,b)=>rank(b)-rank(a)||a.name.localeCompare(b.name,'zh'));
    const tag=name=>typeof ctx.inspect==='function'&&name!=='未分类'?
      '<button type="button" class="auctionLink" data-auction-sector="'+esc(name)+'">'+esc(name)+'</button>':esc(name);
    const sorted=ordered.slice(0,10).map(r=>'<tr><td>'+tag(r.name)+'</td><td>'+fmt(r.start)+'</td><td class="'+tone(r.strength)+'">'+r.strength+'</td><td class="'+tone(r.change)+'">'+sign(r.change)+'</td></tr>').join('');
    const stockRows=['up','down'].map(side=>{
      const names=list.filter(r=>r.side===side);
      const all=s[side==='up'?'ZT':'DT'][i];
      return '<section><strong class="'+side+'">'+(side==='up'?'涨停':'跌停')+' '+names.length+' / '+fmt(all)+' 家</strong><div class="auctionNames">'+
        (names.map(r=>'<div><b>'+esc(r.name)+'</b> <small class="dim">'+r.code+'</small><br>'+tag(r.group)+'</div>').join('')||'<span class="dim">暂无可核实名单</span>')+'</div></section>';
    }).join('');
    let html='<div class="auctionPane"><div class="deskBar"><strong>'+d.day+' · '+time(i)+(done?' 定价':' 试撮合')+'</strong>'+
      [0,5,10].filter(j=>j<=end).map(j=>chip('tick',j,time(j),j===i)).join('')+
      (end<10?chip('tick','live','跟随最新',!el.dataset.auctionTick):'')+
      (m.last>=0&&m.last<end?'<span class="gold">涨跌家数更新至 '+time(m.last)+'</span>':'')+'</div>';
    html+='<div class="deskTiles">'+
      tile('上涨 / 下跌','<span class="up">'+fmt(up)+'</span> / <span class="down">'+fmt(down)+'</span>',!finite(net)?'暂无同分钟数据':net===0?'涨跌家数相同':(net>0?'上涨':'下跌')+'多 '+Math.abs(net)+' 家')+
      tile('涨停 / 跌停',done?'<span class="up">'+fmt(s.ZT[i])+'</span> / <span class="down">'+fmt(s.DT[i])+'</span>':'待定价','短线侠家数')+
      tile('涨停封单额',money(queue),done?'09:25 竞价封单':'试撮合挂单，可变化')+
      tile('涨停股成交额',money(s.ZTJE[i]),'仅涨停股，不含其他股票')+
      tile('沪深指数成交合计',money(total),dataTime||(done?'缺少开盘前实测快照':'等待 09:25 定价'))+'</div>';
    html+=comparisonRow(m,i,ctx.history);
    html+='<div class="auctionGrid"><div><div class="deskBar"><strong>竞价走势</strong><span class="up">上涨</span><span class="down">下跌</span><span class="dim">单位 · 家</span></div>'+
      chart(s,end,i)+'<div class="auctionTicks">'+ticks.slice(0,end+1).map((t,j)=>chip('tick',j,t.slice(-2),i===j)).join('')+'</div>'+
      '<p class="deskNote">点选分钟查看当时数据。09:25 前为试撮合，封单是挂单金额，不能计作成交。'+
      (q?'腾讯行情上证指数与深证成指的成交额相加，统计范围与全市场不同。':'沪深合计只采用 09:25 至 09:29 的双指数快照，缺失时留空。')+'</p>'+
      (done?'<strong>09:25 可核实个股</strong><p class="deskNote">非 ST 样本。涨停按首次封板时间，跌停按池内记录时间。开板离池等情况可能缺名，分母为原始家数。</p>'+stockRows:'<p class="deskNote">09:25 定价后查看可核实个股。</p>')+
      '</div><div><div class="deskBar"><strong>板块强度</strong>'+[['strength','强度'],['rise','走强'],['fall','走弱']].slice(0,i?3:1).map(([v,t])=>chip('sort',v,t,key===v)).join('')+
      '</div><p class="deskNote">有记录 '+rows.length+' / '+m.total+' 个板块 · 按所选指标排序，最多显示 10 个</p>'+
      (sorted?'<div class="deskTable"><table><thead><tr><th>板块</th><th>'+(i?time(i>5?5:0):'基准')+'</th><th>'+time(i)+'</th><th>变化</th></tr></thead><tbody>'+sorted+'</tbody></table></div>':'<p class="deskNote">暂无可比较的板块数据。</p>')+
      '</div></div></div>';
    el.innerHTML=tabs+html;
    el.onclick=e=>{
      const b=e.target.closest('button');
      if(!b||!el.contains(b))return;
      if(b.dataset.auctionMode==='follow')return switchMode('follow');
      const {auctionTick:t,auctionSort:sort,auctionSector:sector}=b.dataset;
      if(sector)return ctx.inspect(sector,'life');
      if(t==='live')delete el.dataset.auctionTick;
      else if(t!==undefined)el.dataset.auctionTick=t;
      else if(sort)el.dataset.auctionSort=sort;
      else return;
      render(el,ctx);
    };
  }
  const api={load,summary,render,extract,merge,parseQuote,validQuote,readQuote,archiveURL,model,compare};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else window.DeskAuction=api;
})();
