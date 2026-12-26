// The alert engine owns all signals. Keep form controls mounted between
// quotes so an unfinished threshold survives updates and replay scrubbing.
(() => {
  'use strict';
  const {rules,settings}=window.AlertModel;
  const keys=Object.keys(rules),states=new WeakMap();
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pageSize=50;
  const pressure=k=>!['heal','start'].includes(k);
  const formValues=cfg=>Object.fromEntries(keys.map(k=>[k,{on:cfg[k].on,n:String(cfg[k].n)}]));
  const initial=()=>({source:'',scope:'log',filter:'all',limit:pageSize,open:false,dirty:false});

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
    for(const button of root.querySelectorAll('[data-scope],[data-filter],[data-logsrc]')){
      button.onclick=()=>{
        if(button.dataset.logsrc){s.source=button.dataset.logsrc;s.filter='all'}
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
  function item(a,ctx,recent){
    const time=esc(a.time),theme=esc(a.theme),code=esc(a.code);
    const stamp=ctx.jump?'<button class="rkLink" data-risk-time="'+esc(a.stamp)+'" aria-label="回放至 '+time+'">'+time+'</button>':time;
    const stock=code&&ctx.openStock&&[...ctx.stocks,...ctx.previousRows].some(s=>s.code===a.code)?'<button class="rkLink" data-risk-code="'+code+'">个股 '+code+' →</button>':'';
    const sector=theme&&theme!=='未分类'&&theme!==code&&ctx.inspect?'<button class="rkLink" data-risk-theme="'+theme+'" aria-label="查看板块 '+theme+'">'+
      (code?theme:'查看板块')+' →</button>':'';
    return '<li><span class="rkTime'+(recent?' rkRecent':'')+'">'+stamp+'</span>'+
      '<span class="rkLabel '+(pressure(a.k)?'rkPressure':'rkPulse')+'">'+esc(a.label)+'</span>'+
      '<span class="rkText">'+esc(a.text)+(a.observed?'<small class="rkWhen">实测 '+esc(a.observed.slice(11,19))+' · 阈值 '+esc(a.threshold)+esc(rules[a.k][2])+'</small>':'')+'</span><span class="rkLinks">'+stock+sector+'</span></li>';
  }
  function showLog(s){
    const {ctx,root,filter,scope}=s,j=ctx.journal||{};
    const src=s.source||(j.local?.log?.length?'local':j.cloud?.minutes?'cloud':'model');
    const model=src==='model',alerts=model?ctx.alerts:j[src]||{},events=alerts[scope]||[];
    for(const b of root.querySelectorAll('[data-logsrc]')){
      const k=b.dataset.logsrc;
      b.setAttribute('aria-pressed',String(k===src));
      b.textContent=({local:'本机实测',cloud:'云端实测',model:'按当前规则重算'})[k]+' '+(k==='model'?ctx.alerts.log.length:j[k]?.log?.length||0);
    }
    const note=model?'按当前设置和可得分时重算，单独展示。保存规则不会改写实测记录。':
       (src==='local'?'此浏览器打开盘面时实际触发的提醒，含个人阈值。':'云端独立按默认阈值采集，通常约 15 分钟同步一次。')+
       (alerts.minutes?'已观察 '+alerts.minutes+' 分钟，最近 '+alerts.through.slice(0,2)+':'+alerts.through.slice(2)+'。缺失分钟不补造。':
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
    const covered=filter==='all'?keys.some(k=>(!model||ctx.config[k].on)&&alerts.coverage?.[k]):alerts.coverage?.[filter];
    const empty=!model&&!alerts.minutes?'该时段没有实测记录，可切换到按当前规则重算。':disabled?'规则已关闭，可在上方启用。':!covered?'当前缺少可监测样本，请展开规则查看覆盖情况。':
      (scope==='now'?'近 5 分钟':'截至当前时刻')+'没有符合筛选的信号。';
    const log=root.querySelector('.rkLog');
    const html=rows.length?'<ol>'+rows.slice(0,s.limit).map(a=>item(a,ctx,current.has(a.id))).join('')+'</ol>':
      '<p class="rkEmpty">'+empty+'</p>';
    if(s.html!==html){log.innerHTML=html;s.html=html}
    const more=root.querySelector('.rkMore');
    more.hidden=rows.length<=s.limit;
    if(!more.hidden)more.textContent='继续查看 · 余 '+(rows.length-s.limit)+' 条';
  }
  function render(el,ctx){
    let s=states.get(el);
    if(!s){s=initial();states.set(el,s)}
    s.ctx=ctx;
    const cfg=ctx.config,serialized=JSON.stringify(cfg);
    if(!s.root||!el.contains(s.root)){s.html=null;mount(el,s)}
    if(!s.dirty&&serialized!==s.saved)configure(s,formValues(cfg));
    s.saved=serialized;
    if(ctx.d?.day!==s.day){s.limit=pageSize;s.source='';s.day=ctx.d?.day}
    const {log=[],now=[],coverage={}}=ctx.alerts||{};
    const root=s.root,enabled=keys.filter(k=>cfg[k].on),available=enabled.filter(k=>coverage[k]);
    const current=now.filter(a=>pressure(a.k)).length;
    root.querySelector('.rkCounts').innerHTML='<span>当前规则 · 近 5 分钟 <b>'+now.length+'</b> 条</span>'+
      '<span class="gold">承压 '+current+'</span><span class="rkPositive">修复与启动 '+(now.length-current)+'</span>'+
      '<span class="dim">当日累计 '+log.length+' 条</span>';
    root.querySelector('.rkCoverage').textContent='已启用 '+enabled.length+'/'+keys.length+' · 可监测 '+available.length+' 项';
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
