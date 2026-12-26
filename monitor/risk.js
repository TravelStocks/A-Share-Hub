// The alert engine owns all signals. Keep form controls mounted between
// quotes so an unfinished threshold survives updates and replay scrubbing.
(() => {
  'use strict';
  const {rules,settings}=window.AlertModel;
  const Follow=window.AlertFollow;
  const {clock}=window.PulseModel;
  const horizons={5:'5 分钟',15:'15 分钟',30:'30 分钟',close:'收盘'};
  const sourceNames={local:'本机实测',cloud:'云端实测',model:'按当前规则重算'};
  const keys=Object.keys(rules),states=new WeakMap();
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pageSize=50;
  const pressure=k=>!['heal','start'].includes(k);
  const formValues=cfg=>Object.fromEntries(keys.map(k=>[k,{on:cfg[k].on,n:String(cfg[k].n)}]));
  const initial=()=>({source:'',scope:'log',filter:'all',horizon:15,limit:pageSize,open:false,dirty:false});

  function field(k){
    const [title,text,unit,def,min,max]=rules[k];
    return '<div class="rkRule" data-rule="'+k+'">'+
      '<div><label><input type="checkbox" name="'+k+'-on"> '+esc(title)+'</label><small></small></div>'+
      '<span class="rkRuleText">'+esc(text)+'</span>'+
      '<label class="rkLimit"><input type="number" inputmode="numeric" name="'+k+'-n" required step="1" min="'+min+'" max="'+max+
      '" aria-label="'+esc(title+'阈值，单位为'+unit)+'" title="可填 '+min+' 至 '+max+'，默认 '+def+'">'+esc(unit)+'</label></div>';
  }
  function configure(s,values){
    s.draft=values;
    for(const k of keys){
      const {on,n}=values[k];
      s.fields[k].check.checked=on;
      s.fields[k].input.value=n;
      s.fields[k].input.disabled=!on;
    }
    status(s);
  }
  function status(s){
    s.save.disabled=!s.dirty;
    s.undo.hidden=!s.dirty;
    s.dirtyText.hidden=!s.dirty;
    s.message.textContent=s.dirty?'保存后仅更新重算结果和之后的提醒。':s.notice||'保存后更新重算结果，保留已触发的实测记录。';
  }
  function apply(s,next,notice){
    s.dirty=false;s.notice=notice;
    const config=settings(next);
    s.saved=JSON.stringify(config);
    configure(s,formValues(config));
    s.ctx.setConfig(config);
  }
  function mount(el,s){
    el.innerHTML='<section class="rkPanel">'+
      '<div class="rkTop"><div class="rkCounts"></div>'+
      '<div class="deskBar"><button type="button" class="deskChip rkSound"></button><button type="button" class="deskChip rkFlash"></button></div></div>'+
      '<details class="rkDetails"><summary>规则与阈值 <span class="rkCoverage"></span><span class="gold rkDirty" hidden>未保存</span></summary>'+
      '<form><div class="rkFields">'+keys.map(field).join('')+'</div>'+
      '<div class="deskBar rkActions"><button type="submit" class="rkSave">保存规则</button>'+
      '<button type="button" class="deskChip rkUndo" hidden>撤销修改</button>'+
      '<button type="button" class="deskChip rkReset">恢复默认并保存</button>'+
      '<span class="deskNote rkMessage" role="status"></span></div></form></details>'+
      '<div class="deskBar rkSources" role="group" aria-label="预警记录来源">'+
      '<button type="button" class="deskChip" data-logsrc="local">本机实测</button>'+
      '<button type="button" class="deskChip" data-logsrc="cloud">云端实测</button>'+
      '<button type="button" class="deskChip" data-logsrc="model">按当前规则重算</button></div>'+
      '<p class="deskNote rkOrigin"></p>'+
      '<div class="rkHeading"><b>触发记录</b><div class="deskBar" role="group" aria-label="筛选时段">'+
      '<button type="button" class="deskChip" data-scope="log">当日累计</button>'+
      '<button type="button" class="deskChip" data-scope="now">近 5 分钟</button></div></div>'+
      '<div class="deskBar rkFilters" role="group" aria-label="筛选信号">'+
      ['all',...keys].map(k=>'<button type="button" class="deskChip" data-filter="'+k+'"></button>').join('')+'</div>'+
      '<details class="rkSample"><summary></summary><div class="rkWindows"></div><p class="deskNote">只统计当前来源和时段。每个交易分钟至少有一项可用即计入全部。午休不计时，11:30 和 13:00 合为一个交易分钟。各规则扣除开盘后的必要等待时间，未覆盖可能源于规则关闭、无标的、数据不全或采集未运行。</p></details>'+
      '<section class="rkOutcomes" aria-label="预警后续表现"><div class="rkHeading"><b>触发后表现</b>'+
      '<div class="deskBar" role="group" aria-label="观察到何时">'+Follow.horizons.map(h=>'<button type="button" class="deskChip" data-rk-horizon="'+h+'">'+horizons[h]+'</button>').join('')+'</div></div>'+
      '<div class="rkBreakdown"></div><details><summary>判断依据与样本口径</summary>'+
      '<div class="deskNote"><p>从每条信号的触发分钟起，比较同一交易日指定窗口的两个端点。午休不计时。按当前来源和筛选统计，每条信号算一次，同一对象可重复出现。实测时间和原始阈值保持不变，后续表现取当前可用分时，不能代表交易收益。</p>'+
      '<p>主线分歧、题材启动比较板块强度和累计净额的变化。集中炸板、情绪降温、情绪修复比较封板率与跌停家数，封板率取涨停占涨停和未回封总数的比例。跌停减少、其余指标上升为改善。一个改善、一个变差为分化，均不变为持平。</p>'+
      '<p>高标承压看该股分钟价变化。指数背离看上涨家数变化，上证涨跌幅供对照。改善记为修复或延续，变差记为恶化或转弱。待观察、缺样本、当日剩余时间不足的记录不计入可比数。切换回放时刻不会提前显示结果。</p></div></details></section>'+
      '<div class="rkLog"></div><button type="button" class="rkMore deskChip" hidden></button>'+
      '<p class="deskNote rkNote"></p></section>';
    const root=s.root=el.querySelector('.rkPanel'),find=selector=>root.querySelector(selector);
    const form=find('form'),details=find('details');
    s.save=find('.rkSave');s.undo=find('.rkUndo');s.message=find('.rkMessage');s.dirtyText=find('.rkDirty');
    details.open=s.open;
    details.ontoggle=()=>{s.open=details.open};
    s.fields=Object.fromEntries(keys.map(k=>[k,{check:form.elements[k+'-on'],input:form.elements[k+'-n'],badge:find('[data-rule="'+k+'"] small')}]));
    form.oninput=()=>{
      for(const k of keys){
        const {input,check}=s.fields[k];
        input.disabled=!check.checked;
        s.draft[k]={on:check.checked,n:input.value};
      }
      s.dirty=JSON.stringify(s.draft)!==JSON.stringify(formValues(s.ctx.config));
      s.notice='';status(s);
    };
    form.onsubmit=e=>{
      e.preventDefault();
      if(!s.dirty||!form.reportValidity())return;
      const next={};
      for(const k of keys){
        const {on,n}=s.draft[k];
        next[k]={on,n:!on&&!n?s.ctx.config[k].n:Number(n)};
      }
      apply(s,next,'已保存规则。');
    };
    s.undo.onclick=()=>{
      s.dirty=false;s.notice='已撤销修改。';
      configure(s,formValues(s.ctx.config));
    };
    find('.rkReset').onclick=()=>apply(s,settings(),'已恢复默认规则。');
    find('.rkSound').onclick=()=>s.ctx.toggleSound();
    find('.rkFlash').onclick=()=>s.ctx.toggleFlash();
    find('.rkMore').onclick=()=>{s.limit+=pageSize;showLog(s)};
    for(const button of root.querySelectorAll('[data-scope],[data-filter],[data-logsrc],[data-rk-horizon]')){
      button.onclick=()=>{
        if(button.dataset.logsrc){s.source=button.dataset.logsrc;s.filter='all'}
        if(button.dataset.rkHorizon)s.horizon=button.dataset.rkHorizon==='close'?'close':Number(button.dataset.rkHorizon);
        if(button.dataset.scope)s.scope=button.dataset.scope;
        if(button.dataset.filter)s.filter=button.dataset.filter;
        s.limit=pageSize;showLog(s);
      };
    }
    find('.rkLog').onclick=e=>{
      const button=e.target.closest('button');
      if(!button)return;
      const {riskTime,riskCode,riskTheme}=button.dataset;
      if(riskTime)s.ctx.jump?.(riskTime);
      else if(riskCode)s.ctx.openStock?.(riskCode);
      else if(riskTheme)s.ctx.inspect?.(riskTheme,'life');
    };
    configure(s,s.dirty?s.draft:formValues(s.ctx.config));
  }
  function resultCell(a,ctx,r){
    const {state,stamp,text}=r,positive=!pressure(a.k);
    const label=positive&&state==='up'?'延续':positive&&state==='down'?'转弱':Follow.label[state];
    const t=stamp?clock(stamp):'';
    const jump=ctx.jump&&t&&stamp<=ctx.d.stamp;
    const link=jump?'<button class="rkLink" data-risk-time="'+stamp+'" aria-label="查看 '+esc(a.time)+' 预警在 '+t+' 的后续表现">'+t+'</button>':t;
    return '<span class="rkResult" data-state="'+state+'"><span>'+link+' <b>'+label+'</b></span>'+
      (text?'<span>'+esc(text)+'</span>':'')+'</span>';
  }
  function item(a,ctx,recent,result){
    const time=esc(a.time),theme=esc(a.theme),code=esc(a.code);
    const stamp=ctx.jump?'<button class="rkLink" data-risk-time="'+esc(a.stamp)+'" aria-label="回放至 '+time+'">'+time+'</button>':time;
    const stock=code&&ctx.openStock&&[...ctx.stocks,...ctx.previousRows].some(s=>s.code===a.code)?'<button class="rkLink" data-risk-code="'+code+'">个股 '+code+' →</button>':'';
    const sector=theme&&theme!=='未分类'&&theme!==code&&ctx.inspect?'<button class="rkLink" data-risk-theme="'+theme+'" aria-label="查看板块 '+theme+'">'+
      (code?theme:'查看板块')+' →</button>':'';
    return '<li><span class="rkTime'+(recent?' rkRecent':'')+'">'+stamp+'</span>'+
      '<span class="rkLabel '+(pressure(a.k)?'rkPressure':'rkPulse')+'">'+esc(a.label)+'</span>'+
      '<span class="rkText">'+esc(a.text)+(a.observed?'<small class="rkWhen">实测 '+esc(a.observed.slice(11,19))+' · 阈值 '+esc(a.threshold)+esc(rules[a.k][2])+'</small>':'')+'</span>'+resultCell(a,ctx,result)+'<span class="rkLinks">'+stock+sector+'</span></li>';
  }
  function showSamples(s,alerts,model){
    const {root,ctx,scope,filter}=s;
    const values={};
    const when=scope==='now'?'近 5 分钟':'当日累计';
    const samples=root.querySelector('.rkSample');
    const html=['all',...keys].map(k=>{
      const w=values[k]=window.AlertJournal.windowAt(alerts,ctx.d.stamp,scope,k);
      const title=k==='all'?'任一规则':rules[k][0];
      const latest=w.through?'最近 '+clock(w.through):'无记录';
      const status=!w.total?'尚未到可比时段':model&&k!=='all'&&!ctx.config[k].on?'规则已关':
        w.missing?'未覆盖 '+w.missing+' 分钟 · '+w.gaps.join('、'):'时段完整';
      if(k===filter){
        samples.querySelector('summary').textContent=when+' · '+title+' · '+(model?'可重算 ':'实测 ')+w.minutes+'/'+w.total+
          ' 分钟 · '+latest+(w.missing?' · 未覆盖 '+w.missing+' 分钟':'')+'　查看明细';
      }
      return '<div'+(k===filter?' class="rkSelected"':'')+'><b>'+title+'</b><span>'+w.minutes+'/'+w.total+' 分钟</span>'+
        '<span>'+latest+'</span><span>'+esc(status)+'</span></div>';
    }).join('');
    const box=samples.querySelector('.rkWindows');
    if(s.sampleHTML!==html){box.innerHTML=html;s.sampleHTML=html}
    return values[filter];
  }
  function showBreakdown(s,report){
    const {root,horizon}=s,{counts,n,total}=report;
    for(const b of root.querySelectorAll('[data-rk-horizon]')){
      b.setAttribute('aria-pressed',String(b.dataset.rkHorizon===String(horizon)));
    }
    root.querySelector('.rkBreakdown').innerHTML='<b>可比 '+n+' / '+total+' 条</b>'+
      Object.entries(counts).filter(([k,v])=>v||['up','down'].includes(k)).map(([k,v])=>{
        const label=k==='up'?'修复或延续':k==='down'?'恶化或转弱':Follow.label[k];
        return '<span data-state="'+k+'">'+label+' <b>'+v+'</b></span>';
      }).join('');
  }
  function showLog(s){
    const {ctx,root,filter,scope}=s,j=ctx.journal||{};
    const src=s.source||(j.local?.log?.length?'local':j.cloud?.minutes?'cloud':'model');
    const model=src==='model',alerts=model?ctx.alerts:j[src]||{},events=alerts[scope]||[];
    const {log:all=[],now=[]}=alerts,currentPressure=now.filter(a=>pressure(a.k)).length;
    root.querySelector('.rkCounts').innerHTML='<span>'+sourceNames[src]+' · 近 5 分钟 <b>'+now.length+'</b> 条</span>'+
      '<span class="gold">承压 '+currentPressure+'</span><span class="rkPositive">修复与启动 '+(now.length-currentPressure)+'</span>'+
      '<span class="dim">当日累计 '+all.length+' 条</span>';
    for(const b of root.querySelectorAll('[data-logsrc]')){
      const k=b.dataset.logsrc;
      b.setAttribute('aria-pressed',String(k===src));
      b.textContent=sourceNames[k]+' '+(k==='model'?ctx.alerts.log.length:j[k]?.log?.length||0);
    }
    const note=model?'按当前设置和可得分时重算，单独展示。保存规则不会改写实测记录。':
       (src==='local'?'此浏览器打开盘面时实际触发的提醒，含个人阈值。':'云端独立按默认阈值采集，通常约 15 分钟同步一次。')+
       (alerts.minutes?'覆盖按实际观察时间计算，缺失分钟不补造。':
          src==='cloud'?(j.status||'该时点尚无云端记录。'):'当前时点前没有本机记录。');
    root.querySelector('.rkOrigin').textContent=note+(j.failed?' 本机存储不可用，新提醒可能仅保留在当前页面。':'');
    const current=new Set((alerts.now||[]).map(a=>a.id));
    const counts={all:events.length};
    for(const a of events)counts[a.k]=(counts[a.k]||0)+1;
    for(const button of root.querySelectorAll('[data-scope]'))button.setAttribute('aria-pressed',String(button.dataset.scope===scope));
    for(const button of root.querySelectorAll('[data-filter]')){
      const key=button.dataset.filter;
      button.setAttribute('aria-pressed',String(key===filter));
      button.textContent=key==='all'?'全部 '+events.length:rules[key][0]+' '+(!model||ctx.config[key].on?counts[key]||0:'已关');
    }
    const rows=events.filter(a=>filter==='all'||filter===a.k);
    const disabled=model&&(filter==='all'?keys.every(k=>!ctx.config[k].on):!ctx.config[filter].on);
    const w=showSamples(s,alerts,model);
    const report=Follow.analyze(ctx,rows,s.horizon);
    showBreakdown(s,report);
    const empty=disabled?'规则已关闭，可在上方启用。':!w.total?'当前尚未到该规则的可比时段。':
      !w.minutes?(model?'当前时段缺少可重算样本，请展开覆盖明细。':'该时段没有符合筛选的实测记录，可切换到按当前规则重算。'):
      (w.missing?'仅在已覆盖的 '+w.minutes+' 分钟内':scope==='now'?'近 5 分钟':'截至当前时刻')+'没有符合筛选的信号。';
    const log=root.querySelector('.rkLog');
    const html=report.total?'<ol>'+report.rows.slice(0,s.limit).map(({a,result})=>item(a,ctx,current.has(a.id),result)).join('')+'</ol>':
      '<p class="rkEmpty">'+empty+'</p>';
    if(s.html!==html){log.innerHTML=html;s.html=html}
    const more=root.querySelector('.rkMore');
    more.hidden=report.total<=s.limit;
    if(!more.hidden)more.textContent='继续查看 · 余 '+(report.total-s.limit)+' 条';
  }
  function render(el,ctx){
    let s=states.get(el);
    if(!s){s=initial();states.set(el,s)}
    s.ctx=ctx;
    const cfg=ctx.config,serialized=JSON.stringify(cfg);
    if(!s.root||!el.contains(s.root)){s.html=s.sampleHTML=null;mount(el,s)}
    if(!s.dirty&&serialized!==s.saved)configure(s,formValues(cfg));
    s.saved=serialized;
    if(ctx.d?.day!==s.day){s.limit=pageSize;s.source='';s.day=ctx.d?.day}
    const {coverage={}}=ctx.alerts||{};
    const root=s.root,enabled=keys.filter(k=>cfg[k].on),available=enabled.filter(k=>coverage[k]);
    root.querySelector('.rkCoverage').textContent='当前设置已启用 '+enabled.length+'/'+keys.length+' · 可监测 '+available.length+' 项';
    for(const k of keys){
      const {badge}=s.fields[k];
      badge.textContent=!cfg[k].on?'已关闭':coverage[k]?'可监测':k==='high'?'暂无标的':'待数据';
      badge.className=cfg[k].on&&!coverage[k]?'gold':'dim';
    }
    for(const [name,key,active] of [['声音','Sound',ctx.sound],['闪烁','Flash',ctx.flash]]){
      const button=root.querySelector('.rk'+key);
      button.setAttribute('aria-pressed',String(!!active));
      button.textContent=name+' · '+(active?'开':'关');
    }
    root.querySelector('.rkNote').textContent=(ctx.jump?'点击时间可回放至对应分钟。':'')+
      '蓝点表示近 5 个交易分钟的信号。同一规则对同一对象在 5 分钟内只记一次。声音和闪烁只提示实时新信号，刷新页面后需重新开启声音。';
    showLog(s);
  }
  window.DeskRisk={render};
})();
