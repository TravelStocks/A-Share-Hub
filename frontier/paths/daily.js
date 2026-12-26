'use strict';
(() => {
  const $=q=>document.querySelector(q);
  const authors=['乌江望月','比巴卜作手','来去由心'];
  const ids=['moon','bibabu','laiqu'];
  const methods={forward:'年度选参',vote2:'两票确认',vote3:'三票确认',floor:'高分筛选',refined:'分数细分'};
  const notes={
    forward:'每年用此前的行情选一套规则，每天在指定时刻检查候选和市场条件。',
    vote2:'同一时刻至少两种形态选中同一股才考虑入场。取当天第一次达成的信号。',
    vote3:'同一时刻至少三种形态选中同一股才考虑入场。不同形态可能使用同一模型。',
    floor:'按上一年底选定的门槛过滤首选股的综合分。综合分用于比较同批股票，不代表预期收益。',
    refined:'在前期分数分布内细分六档门槛，按前一年及更早的表现选择。分数仍只代表相对排序。'
  };
  const state=['未形成共识','环境未过','无候选','已有持仓','周内暂停','未成交','模拟开仓','分数未过'];
  const reasons=['','持有到期','分批止盈','触及止损或保护位','参照股破位','触及止盈线','开盘与均价失守'];
  const setups=['大额换手','强股分歧','加速再起','低位首冲','接力换手','反包修复','趋势过顶','强势回踩','板块补涨'];
  const parts=['强股成交与同业扩散','首板与转强接力','行业趋势与量价配合'];
  const strategy=[
    ['强股成交能否容纳资金，其他股票是否同步走强。','大额换手、强股分歧、加速再起。另测一亿元以上的成交容量与联动股回流。','沪深主板、创业板、科创板。比较成交放大、回升与同业扩散。','容量确认要求涨幅超过 2.5%，至少两只同行上涨 2% 且候选不低于日内均价。'],
    ['观察低位首次走强，以及回落后能否重新转强。','低位首冲、接力换手、反包修复。另测三步转强与早封助攻。','沪深主板。比较前期触板、开盘缺口、回升与量比。','三步转强依次检查上穿昨收、一根守稳、收阳突破此前分时高点。'],
    ['先观察行业与趋势，再判断个股是否有合适的突破或回踩机会。','趋势过顶、强势回踩、板块补涨。另测参照有效和首破确认。','沪深主板。比较五日高点、均线、同行及联动股表现。','首破确认要求首次收破五日高点，至少达到前五根均量的 1.3 倍，同时不低于日内均价。']
  ];
  const sellNotes={
    '次日首个开价':'次日 09:30 起卖出。',
    '次日09:40':'次日 09:40 起卖出。',
    '次日14:30':'次日 14:30 退出。买日收盘起检查 3% 止损。',
    '分批止盈':'浮盈 4.5% 且至少 200 股时减半，9% 清仓，至多计划持有三个交易日。',
    '分时转弱减仓':'次日及以后跌破开盘价与均价时先减仓，减仓后再失守则退出。',
    '双参照退出':'两只外部参照中任一跌破昨低，下一可卖时段退出。',
    '固定行业参照退出':'固定行业参照中任一外部股票跌破昨低，下一可卖时段退出。'
  };
  function guide(m,rule){
    const [idea,setup,pool,entry]=strategy[m];
    const items=[['理念与战略',idea],['模式',setup],['择时',rule?'当日观察时刻 '+rule[0]+'。':'依次检查四个时刻。今日未满足票数条件。'],['择股',pool],['买点示例',entry+' 具体形态以候选排序为准。'],['卖点',rule?sellNotes[rule[5]]:'持仓沿用开仓日的卖点。'],['环境判断',rule?rule[4]+'。':'各参与规则分别检查市场与板块条件。']];
    return `<details class="guide"><summary>七项策略规则</summary>${items.map(([k,v])=>`<p><strong>${k}</strong>　${safe(v)}</p>`).join('')}<a class="link" href="../?who=${ids[m]}#study">对照原型与早期实验 →</a></details>`;
  }
  const pct=(x,n=2,s=true)=>Number.isFinite(x)?(s&&x>0?'+':'')+(100*x).toFixed(x!==0&&Math.abs(x)*100<.5*10**(-n)?Math.min(5,n+2):n)+'%':'—';
  const num=v=>Number.isFinite(v)?v.toLocaleString('zh-CN',{maximumFractionDigits:2}):'—';
  const tint=v=>v>0?'up':v<0?'down':'';
  const value=(x,n=2)=>`<b class="${tint(x)}">${pct(x,n)}</b>`;
  const safe=x=>String(x??'').replace(/[&<>"']/g,z=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[z]));
  const svg=s=>`<svg aria-hidden="true"><use href="#${s}"/></svg>`;
  const file=(f,t)=>`<a download href="./${f}">${svg('save')}${t}</a>`;
  const params=new URL(location.href);
  let key=params.searchParams.get('mode')||'forward';
  if(!Object.hasOwn(methods,key))key='forward';
  let capped=params.searchParams.get('fill')!=='open';
  $('#execution').value=capped?'cap':'open';
  let rows=[],idx=0,list=[],info=null,days=[],historyData=null,seq=0;
  const cache=new Map();
  function theme(mode) {
    document.documentElement.dataset.theme=mode==='dark'?'dark':'light';
    $('meta[name=theme-color]').content=mode==='dark'?'#141b1e':'#f8f7f3';
  }
  try {
    theme(localStorage.getItem('ashare-hub:theme'));
    if(self!==top){
      const outer=parent.document.documentElement;
      const mirror=()=>theme(outer.dataset.theme);
      mirror();new MutationObserver(mirror).observe(outer,{attributes:true,attributeFilter:['data-theme']});
    }
  }catch{}
  addEventListener('storage',e=>{if(e.key==='ashare-hub:theme')theme(e.newValue);});
  function read(f) {
    if(!cache.has(f))cache.set(f,fetch('./'+f+'.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)}).then(r=>{
      if(!r.ok)throw Error('HTTP '+r.status);
      return r.json();
    }).catch(e=>{cache.delete(f);throw e;}));
    return cache.get(f);
  }
  const human=(r,c)=>safe(r.tickers[c]||c)+(c==='302132'?'（原代码 300114）':'');
  function card(r,m) {
    const d=r.days[idx],rule=r.library[d.rule],p=d.candidate;
    const move=d.trade,orders=d.sales||[];
    let tag=state[d.status];
    if(!move && orders.length)tag=orders.at(-1).kind;
    const name=d.held;
    const events=orders.map(s=>`<div><time>${s.time}</time><span>${s.kind} ${human(r,s.code)} · ${s.price.toFixed(capped?4:2)} 元 × ${num(s.qty)} 股
      ${s.kind==='清仓'?`<small>${reasons[s.why]}，整笔净盈亏 <b class="${tint(s.net)}">${num(s.net)} 元</b></small>`:''}</span></div>`);
    if(move)events.push(`<div><time>${rule[0]}</time><span>买入 ${human(r,p.code)} · ${move[0].toFixed(capped?4:2)} 元 × ${num(move[1])} 股<small>开仓占权益 ${pct(move[2],1,false)}，买入费用 ${num(move[3])} 元${move[4]>move[1]?'，余下 '+num(move[4]-move[1])+' 股撤销':''}</small></span></div>`);
    const decision=[
      '当天没有足够的形态在同一次收线选中同一只股票。',
      '当时的市场条件未满足要求，暂停这一次开仓。',
      '当时没有同时满足形态、范围和确认条件的股票。',
      '信号时尚有持仓，同一根卖出的资金不能用于开仓。',
      '本周从峰值回撤已达 3.5%，本周内不再新增。',
      d.why,
      '',
      '当时首选股的综合分 '+numScore(d.below)+'，低于本年门槛 '+numScore(d.floor)+'。'
    ][d.status];
    const matches=p?setups.slice(m*3,m*3+3).filter((s,i)=>p.flag&(1<<(m*3+i))).join('、'):'';
    return `<article class="panel decision" data-id="${ids[m]}">
      <div class="person flex"><div><h2>${authors[m]}</h2><small>${parts[m]}</small></div>
        <span class="tag ${move?'bought':orders.length?'sold':''}">${tag}</span></div>
      <div class="holding flex"><div><strong>${name?human(r,name):'收盘空仓'}</strong><small>${name?safe(name)+' · 持仓':orders.length?'已清仓':'无持仓'}</small></div>
        <div><b>${pct(d.weight,1,false)}</b><small>收盘仓位</small></div></div>
      <div class="decisionBody">
        ${rule?`<section><h3><i>01</i>市场判断 <time>${rule[0]}</time></h3>
          <p>${safe(d.market)} <b class="gate">${d.gate?'通过':'未通过'}</b></p>
          <p class="muted">门槛 · ${safe(rule[4])}</p></section>
          <section><h3><i>02</i>候选排序</h3>
          <p>${safe(rule[1])} · ${safe(rule[2])} · ${safe(rule[3])}</p>
          ${p?`<p>首选 <b>${human(r,p.code)}</b> · ${safe(p.code)}</p><p class="muted">${safe(matches)}，${p.ranked} 只中排第 1${d.votes?'，'+d.votes+' 票确认':''}。信号价 ${p.price.toFixed(2)} 元，涨跌 ${pct(p.ret)}。</p>`:''}
          ${d.status!==6?`<p class="explain">${safe(decision)}</p>`:''}</section>`:`<section><h3>本日未形成新信号</h3><p>${decision}</p></section>`}
        <section class="actual"><h3>${rule?'<i>03</i>':''}模拟成交</h3>
          ${events.length?`<div class="events">${events.join('')}</div>`:`<p>${d.held?'继续持有 '+human(r,d.held)+'，无买卖。':'保持空仓。'}</p>`}
          ${d.held?`<p class="muted">收盘持有 ${human(r,d.held)} · ${d.held}</p>`:''}
        </section>
        ${rule?`<p class="plan">当日新仓上限 ${pct(rule[6],0,false)}　退出 · ${rule[5]}</p>`:''}
        ${p?`<details><summary>查看选股依据</summary><dl>
          <div><dt>确认来源</dt><dd>${['','同行','联动股','同行和联动股'][p.mode]}</dd></div>
          <div><dt>同行相对市场</dt><dd>${pct(p.sectorR)}</dd></div>
          <div><dt>同行强股</dt><dd>${p.sectorStrong} 只</dd></div>
          <div><dt>联动股相对市场</dt><dd>${p.peerN?pct(p.peerR):'样本不足'}</dd></div>
          <div><dt>联动股中涨幅达 2%</dt><dd>${p.peerS} / ${p.peerN}</dd></div>
          <div><dt>前日换手率</dt><dd>${pct(p.turnover,2,false)}</dd></div>
          <div><dt>相对日内均价</dt><dd>${pct(p.away)}</dd></div>
          <div><dt>累计成交额</dt><dd>${Math.exp(p.cash).toFixed(2)} 亿元</dd></div>
          <div><dt>综合分 / 门槛</dt><dd>${numScore(p.blend)} / ${numScore(d.floor)}</dd></div>
        </dl></details>`:''}
        ${guide(m,rule)}
      </div>
      <div class="day-end flex"><span>当日收益 ${value(d.ret)}</span><span>权益 <b>${num(d.nav)}</b></span></div>
    </article>`;
  }
  function numScore(x){return Number.isFinite(x)?x.toFixed(5):'—';}
  function compare() {
    const year=(r,id)=>{
      const close=y=>r.days[days.findLastIndex(d=>d.startsWith(String(y)))].nav;
      return close(id)/(id===2024?100000:close(id-1))-1;
    };
    const keys=[['周均收益',r=>r.summary.ret],['周均回撤',r=>r.summary.dd],['最差周内回撤',r=>r.summary.worst],['全程最大回撤',r=>r.summary.mdd],['累计收益',r=>r.summary.cumulative],['平仓笔数',r=>r.summary.trades],
      ['周回撤超 4% 的周数',r=>r.summary.breaches],
      ...[2024,2025,2026].map(y=>[y+' 年收益',r=>year(r,y)]),
      ['开价整单 · 周均',r=>r.opening.ret],
      ...['双倍滑点','晚五分钟','四价平均','缩量约束','限量分批'].map((label,i)=>[label+' · 周均',r=>r.stress[i]?.ret])];
    $('#statsTable').innerHTML=`<table><thead><tr><th>指标</th>${authors.map(s=>'<th>'+s+'</th>').join('')}</tr></thead>
      <tbody>${keys.map(([s,fn],k)=>`<tr class="${k===10||k===7?'split':''}"><th scope="row">${s}</th>${rows.map(r=>`<td>${k===5||k===6?fn(r):k===0||k===4||k>=7?value(fn(r),k===4||(k>=7&&k<=9)?2:3):pct(fn(r),k===1?3:2)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    const n=rows.filter(r=>r.summary.ret>=.018 && r.summary.dd>=-.04).length;
    $('#verdict').textContent=methods[key]+' · '+(capped?'限量分批':'开价整单')+'　'+n+' / 3 套达到两项目标';
    $('#links').innerHTML=rows.map((r,i)=>`<div><strong>${authors[i]} · ${capped?'限量分批':'开价整单'}</strong>${['trades','daily','weeks'].map((s,k)=>file(r.id+(capped?'-cap':'')+'-'+s+'.csv',['交割','每日权益','周序列'][k])).join('')}</div>`).join('')+
      `<div><strong>验证记录</strong>${file('audit.json','账务')+file('partial.json','限量分批')+file('second.json','二次突破')}</div>`;
  }
  function constant(data) {
    const configs=ids.map(id=>info.models[id]);
    const bar=(label,v,max)=>`<div class="compareRow"><span>${safe(label)}</span><svg viewBox="0 0 120 12" preserveAspectRatio="none" aria-hidden="true">
      <path d="M60 0V12"/><rect class="${tint(v)}" x="${v<0?60+v/max*58:60}" y="2" width="${Math.abs(v)/max*58}" height="8" rx="1"/></svg>${value(v,3)}</div>`;
    const max=Math.max(...configs.flatMap(m=>Object.values(m.matched).map(x=>Math.abs(x.ret))));
    $('#controls').innerHTML=configs.map((m,i)=>`<div><h3>${authors[i]}</h3>
      <p class="muted">仅改变确认来源 · 周均收益</p>
      ${Object.entries(m.matched).slice(0,4).map(([s,v])=>bar(s,v.ret,max)).join('')}
      <details><summary>${['大额换手与容量确认','分三步确认转强','参照股和分批退出'][i]}</summary>
        ${m.specific.map(x=>`<p class="muted">${safe(x.name)}<br>平仓 ${x.result.trades} 笔，周均 ${value(x.result.ret,3)}</p>`).join('')}
        ${Object.entries(m.matched).slice(4).map(([s,v])=>`<p class="muted">在年度选参上仅改为${s}，周均 ${value(v.ret,3)}</p>`).join('')}
      </details></div>`).join('');
    $('#boundary').innerHTML=configs.map((x,i)=>`<p><strong>${authors[i]}</strong>　主实验枚举 ${num(x.hist.tried)} 组，${num(x.hist.nonempty)} 组有平仓。
      至少 72 笔且周均回撤达标的有 ${num(x.hist.valid)} 组，最高周均 ${pct(x.hist.top.ret,3)}。${x.extra?'允许创业板和科创板后，另测 '+num(x.extra.tried)+' 组，最高周均 '+pct(x.extra.top.ret,3)+'。':''}</p>`).join('')+
      '<p class="muted">以上使用全期收益反选，不能当作事前可得的绩效。实际开盘存在排队与成交量风险。</p>';
    const a=historyData.runs;
    {
      const cases=[['原开价与收线暂停',data.baseline],['仅增加 1% 限量',data.scenarios.cap_only],['高低点触发暂停',data.scenarios.old_lock_high],['整根风险与限量',data.scenarios.full_open_cap],['四价平均与限量',data.scenarios.participation],['成交均价与限量',data.scenarios.vwap_band],['仅约束开盘价带',data.scenarios.vwap_open]];
      $('#oldstress').innerHTML=`<p>上轮按全期表现挑出的案例，单股预算 85%。重新核对了 ${data.matched} 笔成交。各情景都用相同的历史信号，单独重算现金、费用和仓位。</p>
        <div class="oldtable"><table><thead><tr><th>成交假设</th><th>平仓</th><th>周均收益</th><th>周均回撤</th><th>全程最大回撤</th></tr></thead>
        <tbody>${cases.filter(([,r])=>r).map(([name,r])=>`<tr><th scope="row">${name}</th><td>${r.trades}</td><td>${value(r.ret,3)}</td><td>${pct(r.dd,3)}</td><td>${pct(r.mdd)}</td></tr>`).join('')}</tbody></table></div>
        <p class="muted">前三行分别以原信号重跑，首行回撤按原成交重估。后四行都计卖出时段的整根风险，按高低点暂停开仓，限量为五分钟成交股数的 1%。最后一行只在开盘核对买入价带，按该时段成交均价结算，允许越带。47 笔买入均价越带，实际最高仓位达到 87.39%。</p>
        <p>四价平均下有 ${data.scenarios.participation.above+data.scenarios.participation.below} 次均价超出信号价上下 1%。这一组即使拿掉成交量限制，周均仍为 ${pct(data.scenarios.ohlc4_no_cap.ret,3)}。更换计价方式影响了哪些交易能成交。</p>
        <div class="oldfiles">${file('oldstress.json','情景与仓位对照')}${file('oldstress-weeks.csv','逐周检验')}</div>`;
    }
    $('#second').innerHTML=`<p>严格条件下，首次突破平仓 ${a.first_strict.stats.count} 笔，周均 ${pct(a.first_strict.stats.ret,3)}。二次突破平仓 ${a.second_strict.stats.count} 笔，毛盈亏 ${num(a.second_strict.stats.gross_realized_yuan)} 元，扣费后 ${num(a.second_strict.stats.realized_yuan)} 元，周均 ${pct(a.second_strict.stats.ret,3)}。</p>
      <p class="muted">这项单独实验沿用前期主板候选和固定的 15% 单股上限。盘中先越过五日高点，收回关键价或以下，再在观察窗内放量突破。其余门槛不变。此组沿用五分钟收盘盯市，和上表的高低点回撤口径不同。</p>`;
  }
  function plot() {
    if (!rows.length||$('#stage').hidden) return;
    const g=$('#view'),w=g.clientWidth,h=g.clientHeight;
    if (!w||!h)return;
    const nav=rows.map(r=>r.days.map(d=>d.nav/100000));
    const all=nav.flat();const min=Math.min(.99,...all),max=Math.max(1.01,...all);
    const X=i=>42+i*(w-54)/(days.length-1);
    const Y=v=>10+(max-v)*(h-35)/(max-min);
    const px=X(idx);
    const ticks=[max,1,min].filter((v,i)=>i===1||Math.abs(Y(v)-Y(1))>15);
    let code=ticks.map(v=>`<line class="grid" x1="40" x2="${w-8}" y1="${Y(v)}" y2="${Y(v)}"/><text x="1" y="${Y(v)+4}">${v.toFixed(2)}</text>`).join('');
    for(const year of ['2024','2025','2026']){
      const i=days.findIndex(d=>d.startsWith(year));
      code+=`<text x="${X(i)}" y="${h-4}">${year}</text>`;
    }
    code+=nav.map((v,m)=>`<polyline class="line l${m}" points="${v.map((val,i)=>X(i).toFixed(1)+','+Y(val).toFixed(1)).join(' ')}"/>`).join('');
    code+=`<line class="cursor" x1="${px}" x2="${px}" y1="4" y2="${h-20}"/>`;
    code+=nav.map((v,m)=>`<circle class="l${m}" cx="${px}" cy="${Y(v[idx])}" r="3.5"/>`).join('');
    g.setAttribute('viewBox',`0 0 ${w} ${h}`);g.innerHTML=code;
  }
  function events() {
    const filters={all:()=>true,buy:a=>a.some(t=>t.trade),many:a=>a.filter(t=>t.trade).length>=2,sell:a=>a.some(t=>t.sales),pause:a=>a.some(t=>t.locked)};
    list=days.map((d,i)=>i).filter(i=>filters[$('#event').value](rows.map(r=>r.days[i])));
    if (!list.length){$('#event').value='all';list=days.map((d,i)=>i);}
  }
  function display(i) {
    if(!rows.length)return;
    idx=list.reduce((a,n)=>Math.abs(n-i)<Math.abs(a-i)?n:a,list[0]);
    const day=days[idx];
    const pos=list.indexOf(idx);
    $('#date').value=day;
    $('#weekday').textContent='周'+'日一二三四五六'[new Date(day+'T12:00:00').getDay()];
    $('#prevDay').disabled=!pos;$('#nextDay').disabled=pos===list.length-1;
    $('#cursor').value=idx;$('#cursor').setAttribute('aria-valuetext',day);
    $('#count').textContent=`${pos+1} / ${list.length} 日`;
    $('#keys').innerHTML=rows.map((r,i)=>`<span class="l${i}">${authors[i]} <b>${(r.days[idx].nav/100000).toFixed(3)}</b></span>`).join('');
    $('#decisions').innerHTML=rows.map(card).join('');
    const url=new URL(location.href);url.hash=day;url.searchParams.set('mode',key);url.searchParams.set('fill',capped?'cap':'open');
    history.replaceState(null,'',url);plot();
  }
  async function load(next=key,limited=$('#execution').value==='cap') {
    const nonce=++seq;
    const notice=$('#notice');notice.hidden=false;notice.textContent='正在载入三个模拟账户…';
    $('#stage').hidden=true;
    try {
      const files=await Promise.all(['index','second',...ids.map(k=>k+'-'+next),...(limited?ids.map(k=>k+'-'+next+'-cap'):[]),'oldstress'].map(read));
      if(nonce!==seq)return;

      key=next;capped=limited;info=files[0];historyData=files[1];days=info.days;
      rows=files.slice(2,5).map((r,i)=>{
        const account={...r,opening:r.summary};
        if(!capped)return account;
        const alternative=files[i+5];
        if(alternative.id!==r.id || alternative.days.length!==days.length)throw Error('成交记录不匹配');
        account.summary=r.stress[4];
        account.days=alternative.days.map((a,j)=>{
          const {trade,sales,why,...decision}=r.days[j];
          return {...decision,...a};
        });
        return account;
      });
      if(!rows.every(r=>r.days.length===days.length && r.stress.length===5))throw Error('结果不完整');
      const hash=location.hash.slice(1);
      const i=days.indexOf(hash);
      document.querySelectorAll('[data-key]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.key===key)));
      $('#introduction').textContent=notes[key]+(capped?' 每根五分钟线最多参与该时段成交量的 1%，按四价平均计价，时间为区间起点。':' 按下一根开价整单模拟，买量受信号根限制。')+' 曲线为收盘净值，初始值为 1。';
      $('#cursor').max=days.length-1;
      notice.hidden=true;$('#stage').hidden=false;
      events();display(i<0?days.length-1:i);compare();constant(files.at(-1));
    }catch(e){
      if(nonce!==seq)return;
      notice.hidden=false;$('#stage').hidden=true;
      notice.innerHTML='未能完整读取回放数据。<button type="button">重新读取</button>';
      notice.querySelector('button').onclick=()=>{cache.clear();load(next);};
      console.error(e);
    }
  }
  $('#switch').onclick=e=>{const b=e.target.closest('[data-key]');if(b)load(b.dataset.key);};
  $('#execution').onchange=()=>load();
  $('#event').onchange=()=>{events();display(list.at(-1));};
  $('#lastBuy').onclick=()=>{$('#event').value='buy';events();display(list.at(-1));};
  $('#last').onclick=()=>{$('#event').value='all';events();display(days.length-1);};
  $('#prevDay').onclick=()=>display(list[list.indexOf(idx)-1]??idx);
  $('#nextDay').onclick=()=>display(list[list.indexOf(idx)+1]??idx);
  $('#cursor').oninput=e=>display(Number(e.target.value));
  $('#cursor').onkeydown=e=>{
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
      e.preventDefault();display(list[list.indexOf(idx)+(e.key==='ArrowLeft'?-1:1)]??idx);
    }
  };
  $('#date').onchange=e=>{
    if(!e.target.value)return;
    const d=e.target.value;$('#event').value='all';events();
    display(Math.max(0,days.findLastIndex(v=>v<=d)));
  };
  new ResizeObserver(plot).observe($('#track'));
  load().then(()=>{
    if(params.searchParams.get('case')==='vwap'&&!$('#stage').hidden){
      requestAnimationFrame(()=>$('#weighted').scrollIntoView({block:'start'}));
    }
    if(params.searchParams.get('case')==='moon85'&&!$('#stage').hidden){
      const d=$('#oldstress').closest('details');
      d.open=true;
      requestAnimationFrame(()=>d.scrollIntoView({block:'start'}));
    }
  });
})();
