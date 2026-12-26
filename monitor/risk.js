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
  const initial=()=>({scope:'log',filter:'all',limit:pageSize,open:false,dirty:false});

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
    s.message.textContent=s.dirty?'保存后按新阈值重算当日记录。':s.notice||'修改后点击保存，按新阈值重算当日记录。';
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
    for(const button of root.querySelectorAll('[data-scope],[data-filter]')){
      button.onclick=()=>{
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
    const stock=code&&ctx.openStock?'<button class="rkLink" data-risk-code="'+code+'">个股 '+code+' →</button>':'';
    const sector=theme&&theme!=='未分类'&&theme!==code&&ctx.inspect?'<button class="rkLink" data-risk-theme="'+theme+'" aria-label="查看板块 '+theme+'">'+
      (code?theme:'查看板块')+' →</button>':'';
    return '<li><span class="rkTime'+(recent?' rkRecent':'')+'">'+stamp+'</span>'+
      '<span class="rkLabel '+(pressure(a.k)?'rkPressure':'rkPulse')+'">'+esc(a.label)+'</span>'+
      '<span class="rkText">'+esc(a.text)+'</span><span class="rkLinks">'+stock+sector+'</span></li>';
  }
  function showLog(s){
    const {ctx,root,filter,scope}=s,alerts=ctx.alerts||{},events=alerts[scope]||[];
    const current=new Set((alerts.now||[]).map(a=>a.id));
    const counts={all:events.length};
    for(const a of events)counts[a.k]=(counts[a.k]||0)+1;
    for(const button of root.querySelectorAll('[data-scope]'))button.setAttribute('aria-pressed',String(button.dataset.scope===scope));
    for(const button of root.querySelectorAll('[data-filter]')){
      const key=button.dataset.filter;
      button.setAttribute('aria-pressed',String(key===filter));
      button.textContent=key==='all'?'全部 '+events.length:rules[key][0]+' '+(ctx.config[key].on?counts[key]||0:'已关');
    }
    const rows=events.filter(a=>filter==='all'||filter===a.k);
    const disabled=filter==='all'?keys.every(k=>!ctx.config[k].on):!ctx.config[filter].on;
    const covered=filter==='all'?keys.some(k=>ctx.config[k].on&&alerts.coverage?.[k]):alerts.coverage?.[filter];
    const empty=disabled?'规则已关闭，可在上方启用。':!covered?'当前缺少可监测样本，请展开规则查看覆盖情况。':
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
    if(ctx.d?.day!==s.day){s.limit=pageSize;s.day=ctx.d?.day}
    const {log=[],now=[],coverage={}}=ctx.alerts||{};
    const root=s.root,enabled=keys.filter(k=>cfg[k].on),available=enabled.filter(k=>coverage[k]);
    const current=now.filter(a=>pressure(a.k)).length;
    root.querySelector('.rkCounts').innerHTML='<span>近 5 分钟 <b>'+now.length+'</b> 条</span>'+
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
