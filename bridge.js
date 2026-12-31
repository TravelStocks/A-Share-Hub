// Same-origin adapters for the three published dashboards. Only public display
// controls are used. No private watchlist, notes or trading plan is read.
(() => {
  'use strict';
  const tools = {monitor:'返回看板',radar:'盘面雷达',resonance:'题材共振雷达',etf:'国家队异动',dragon:'龙虎榜'};
  const supported = key => Object.hasOwn(tools,key);
  const dayOf = day => typeof day==='string' && /^\d{4}-\d{2}-\d{2}$/.test(day) &&
    Number.isFinite(Date.parse(day)) && new Date(day).toISOString().slice(0,10)===day ? day : '';
  const symbol = code => typeof code==='string' && /^\d{6}$/.test(code) ? code : '';
  function clean(input={}) {
    const theme=typeof input.theme==='string'?input.theme.trim():'';
    return {
      day:dayOf(input.day),
      ...(input.mode==='fixed'?{mode:'fixed'}:{}),
      ...(['migration','leaders','risk','compare','auction','life','watch','style'].includes(input.panel)?{panel:input.panel}:{}),
      ...(dayOf(input.day)&&typeof input.at==='string'&&/^(09[3-5]\d|10[0-5]\d|11[0-2]\d|1130|1[34][0-5]\d|1500)$/.test(input.at)?{at:input.at}:{}),
      theme:theme.length<=48 && !/[\x00-\x1f\x7f<>]/.test(theme)?theme:'',
      stock:symbol(input.stock), fund:symbol(input.fund),
      ...(symbol(input.stock)&&dayOf(input.report)&&input.report<=dayOf(input.day)?{report:input.report}:{}),
      pool:['up','down','broken','back'].includes(input.pool)?input.pool:''
    };
  }
  function parse(hash) {
    const [path,query]=hash.slice(1).split('?',2);
    const [key,day]=path.split('/');
    return supported(key)?clean({...Object.fromEntries(new URLSearchParams(query)),day}):null;
  }
  function route(key,context) {
    if(!supported(key))return '#monitor';
    const {day,...values}=clean(context);
    const args=new URLSearchParams();
    for(const [k,v] of Object.entries(values))if(v&&(key==='dragon'||(k!=='mode'&&k!=='report')))args.set(k,v);
    return '#'+key+(day?'/'+day:'')+(args.size?'?'+args:'');
  }
  function target(href,key,context) {
    const url=new URL(href);
    const {day,...values}=clean(context);
    if(day)url.searchParams.set('date',day);
    if(key==='etf'&&values.fund)url.searchParams.set('fund',values.fund);
    if(key==='etf'&&values.stock)url.searchParams.set('stock',values.stock);
    if(key==='dragon'&&values.mode)url.searchParams.set('mode',values.mode);
    if(key==='dragon'&&values.stock)url.searchParams.set('stock',values.stock);
    if(key==='dragon'&&values.report)url.searchParams.set('report',values.report);
    if(key==='monitor'){
      for(const [k,v] of Object.entries(values))if(v&&k!=='mode'&&k!=='report')url.searchParams.set(k,v);
    }
    if(key==='resonance'&&(values.theme||values.stock||values.pool))url.searchParams.set('view','market');
    return url;
  }
  const normalize = s => String(s||'').trim().replace(/概念$/,'').toLowerCase();
  function lookup(rows,theme) {
    const label = el => el.dataset.theme||el.dataset.topic;
    return rows.find(el=>label(el)===theme) || rows.find(el=>normalize(label(el))===normalize(theme));
  }
  function fundCode(row) {
    return symbol(row?.querySelector('td small')?.textContent.trim().split(' ')[0]);
  }
  function toolbar(bar) {
    const refs=[...bar.querySelectorAll('a[data-view]')];
    const note=document.createElement('span');
    note.id='boardContext';
    note.setAttribute('role','status');
    bar.querySelector('.market-links').append(note);
    return function show(key,c,message=''){
      for(const el of refs){
        const view=el.dataset.view;
        const otherDay=key==='dragon'&&view!=='dragon'&&dayOf(c?.report||c?.tradeDay);
        el.href=route(view,otherDay?{...c,day:otherDay}:c||{});
      }
      const labels=!c||key==='monitor'?[]:key==='dragon'?['盘后披露',c.stock].filter(Boolean):
        [c.day||'最新行情',...(key==='etf'?[c.fund]:[c.theme,c.stock]),c.at?'原站按日展示，回看板恢复 '+c.at.slice(0,2)+':'+c.at.slice(2):'',message];
      const text=labels.filter(Boolean).join(' · ');
      if(text!==note.textContent)note.textContent=text;
      note.title=text;
      note.dataset.warning=String(!!message);
    };
  }
  function attach(app,key,requested,update) {
    const doc=app.contentDocument,win=app.contentWindow;
    if(!doc||!win)return ()=>{};
    const $=s=>doc.querySelector(s);
    const all=s=>[...doc.querySelectorAll(s)];
    const own=new AbortController(), {signal}=own;
    let context=clean(requested),attempt=0,timer,warning='',settled=false;
    const report=(patch={},note='')=>{
      if(signal.aborted)return;
      context=clean({...context,...patch});
      if(warning===note&&!Object.keys(patch).length)return;
      warning=note;update(context,note);
    };
    function applyMarket() {
      const resonance=key==='resonance';
      if(!$('#date')?.textContent.trim() || !$(resonance?'#themes [data-theme]':'[data-stock],[data-theme]'))return false;
      if(context.day&&!$('#date').textContent.startsWith(context.day))return false;
      const warnings=[];
      if(context.theme){
        const rows=all(resonance?'#themes [data-theme],#market [data-theme]':'button[data-theme],button[data-topic]');
        const el=lookup(rows,context.theme);
        if(!el)warnings.push('原站暂无匹配题材');
        else if(!el.matches('[aria-pressed=true],.chosen'))el.click();
      }
      if(!resonance&&['back','broken'].includes(context.pool)){
        $('#tabs [data-tab="'+context.pool+'"]')?.click();
      }
      if(context.stock){
        let row=$(resonance?'#tb tr[data-code="'+context.stock+'"]':'button[data-stock^="'+context.stock+'-"]');
        // A stock may only have a secondary tag in the source's classification.
        if(resonance&&!row){
          const market=$('#market [data-theme="全市场"]');
          if(market&&!market.matches('[aria-pressed=true]')){
            market.click();
            row=$('#tb tr[data-code="'+context.stock+'"]');
            if(context.theme)warnings.push('已切至全市场查找个股');
          }
        }
        if(!row)warnings.push('原站当前名单无该股');
        else if(!row.matches('.active,.chosen'))row.click();
      }
      report({},warnings.join('，'));
      return true;
    }
    function applyEtf(){
      const date=dayOf($('#stamp')?.textContent.slice(0,10));
      if(!date&&!context.day)return false;
      if(context.day&&date!==context.day){
        // Only this browser's cached dates are available in the ETF app.
        if($('#mode')?.textContent==='历史回看'&&(date||attempt===0)){
          $('#mode').click();
          const option=$('#modalBody [data-mode="'+context.day+'"]');
          if(option)option.click();
          else $('#close')?.click();
        }
        if(!$('#stamp')?.textContent.startsWith(context.day)){
          if(!date)return false;
          report({},'浏览器未存该日，原站显示 '+date);
          return true;
        }
      }
      if(context.fund){
        const row=all('#summary tbody tr[data-row]').find(el=>fundCode(el)===context.fund);
        if(!row)report({},'当前无该 ETF 的异动记录');
        else row.querySelector('button')?.click();
      }
      return true;
    }
    function resolve() {
      if(settled||signal.aborted)return;
      if((key==='etf'?applyEtf():applyMarket())){settled=true;return}
      if(++attempt>=100){
        settled=true;report({},'行情未就绪，请在原站核对');
      } else timer=setTimeout(resolve,300);
    }
    // Wait only for the initial matching rows. A user's choice always wins.
    const cancel=()=>{settled=true;clearTimeout(timer)};
    const syncDate=()=>{
      const day=dayOf(new URL(win.location.href).searchParams.get('date'));
      if(day!==context.day)report({day,at:'',stock:'',pool:'',fund:''});
    };
    function clicked(e){
      if(!e.isTrusted)return;
      const el=e.target.closest('button,tr[data-code],tr[data-row],a[href]');
      if(!el)return;
      cancel();
      const d=el.dataset;
      if(key==='etf'){
        const code=symbol(d.fund)||fundCode(el.closest('tr[data-row]'));
        if(d.mode&&dayOf(d.mode))report({day:d.mode,at:'',fund:''});
        else if(el.id==='mode'&&el.textContent==='返回实时')report({day:'',fund:''});
        else if(code){
          const shownDay=dayOf($('#stamp')?.textContent.slice(0,10));
          report({fund:code,stock:'',day:context.day&&shownDay?shownDay:context.day});
        }
        return;
      }
      if(key==='resonance'){
        // The optional review mode has its own user-defined themes.
        if(el.id==='reviewView'){report({stock:'',theme:''});return}
        if($('#reviewView')?.getAttribute('aria-pressed')==='true')return;
        if(d.theme)return report({theme:d.theme==='全市场'?'':d.theme,stock:'',fund:''});
        const row=el.closest('tr[data-code]');
        const code=symbol(row?.dataset.code||d.code||d.stock);
        if(code)report({fund:'',stock:row?.classList.contains('active')?'':code});
        return;
      }
      if(d.theme||d.topic){
        const theme=d.theme||d.topic;
        report({theme:normalize($('#filter strong')?.textContent)===normalize(theme)?'':theme,stock:'',fund:''});
      } else if(d.clear)report({theme:'',stock:''});
      else if(d.tab)report({pool:d.tab,stock:'',fund:''});
      else if(d.stock||d.event)report({fund:'',stock:(d.stock||d.event).split('-')[0]});
      else if(el.id==='previous'||el.id==='next')queueMicrotask(()=>report({fund:'',stock:$('#stock .dim')?.textContent}));
    }
    doc.addEventListener('click',clicked,{capture:true,signal});
    doc.addEventListener('input',e=>{
      if(e.isTrusted&&(e.target.id==='query'||e.target.id==='filter')){
        cancel();if(key==='radar')report({stock:'',theme:''});
      }
    },{signal});
    let dates;
    if(key!=='etf'){
      if(key==='resonance'&&$('#date')){
        dates=new MutationObserver(syncDate);
        dates.observe($('#date'),{childList:true,subtree:true,characterData:true});
        win.addEventListener('popstate',syncDate,{signal});
      }
      syncDate();
    }
    if(key==='etf'?(context.fund||context.day):(context.theme||context.stock||context.pool))resolve();
    return ()=>{cancel();dates?.disconnect();own.abort()};
  }
  const api={supported,clean,parse,route,target,lookup,toolbar,attach};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else window.BoardBridge=api;
})();
