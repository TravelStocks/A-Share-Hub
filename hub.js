(() => {
  'use strict';
  const $ = sel => document.querySelector(sel);
  const nav = [...document.querySelectorAll('nav a[data-view]')];
  const sections = new Map();
  for (const link of nav) {
    const related = link.dataset.related?.split(' ') || [];
    for (const key of [link.dataset.view, ...related]) sections.set(key, link);
  }
  const marketHome = sections.get('monitor');
  const marketTabs = $('#marketTabs');
  const tools = [...marketTabs.querySelectorAll('a[data-view]')];
  let inMarket = false, closeTimer;
  function showTools(open) {
    clearTimeout(closeTimer);
    marketTabs.hidden = !open && !inMarket;
    marketTabs.classList.toggle('floating', !inMarket);
    marketHome.setAttribute('aria-expanded',String(!marketTabs.hidden));
    if (!marketTabs.hidden && !inMarket) {
      marketTabs.style.setProperty('--left',Math.max(8, marketHome.getBoundingClientRect().left - 14)+'px');
    }
  }
  function dismissTools() {
    clearTimeout(closeTimer);
    closeTimer = setTimeout(() => {
      if (!marketTabs.contains(document.activeElement)) showTools(false);
    },140);
  }
  marketHome.addEventListener('pointerenter',e => { if(e.pointerType==='mouse') showTools(true); });
  marketHome.addEventListener('pointerleave',dismissTools);
  marketTabs.addEventListener('pointerenter',()=>clearTimeout(closeTimer));
  marketTabs.addEventListener('pointerleave',dismissTools);
  marketTabs.addEventListener('focusout',dismissTools);
  marketHome.addEventListener('keydown',e => {
    if(e.key!=='ArrowDown')return;
    e.preventDefault();
    showTools(true);
    (marketTabs.querySelector('[aria-current]')||tools[0]).focus();
  });
  document.addEventListener('keydown',e => {
    if(e.key==='Escape'&&!marketTabs.hidden&&!inMarket){
      if(marketTabs.contains(document.activeElement))marketHome.focus();
      showTools(false);
    }
  });
  document.addEventListener('pointerdown',e => {
    if(!inMarket&&!marketTabs.contains(e.target)&&!marketHome.contains(e.target))showTools(false);
  });
  const entries = [...document.querySelectorAll('.item-link[data-view]')];
  const views = new Map(entries.map(a => [a.dataset.view, {
    href:a.href, title:a.querySelector('strong').textContent.trim()
  }]));
  views.set('home', {href:'./', title:'总览'});
  const root = new URL('./', location.href);
  const siteTitle = document.title;
  const home = $('#home');
  const workspace = $('#workspace');
  const direct = $('#direct');
  const backtest = $('#frontier');
  const researchers = ['moon','bibabu','laiqu'];
  function researchLink(key, who) {
    backtest.hidden = ![...researchers, 'masters', 'frontier'].includes(key);
    backtest.href = key === 'frontier' ? '#' + who : '#frontier/' + who;
    backtest.textContent = key === 'frontier' ? '原版策略' : '策略回测';
  }
  window.addEventListener('message', e => {
    if (e.origin !== location.origin || !frame || e.source !== frame.contentWindow ||
        e.data?.type !== 'frontier:who' || location.hash.split('/')[0] !== '#frontier' ||
        !researchers.includes(e.data.who)) return;
    const who = e.data.who;
    researchLink('frontier',who);
    const url = new URL(views.get('frontier').href);
    url.searchParams.set('who',who);
    direct.href = $('#backup').href = url.href;
    active = 'frontier' + who;
    history.replaceState(null,'','#frontier/' + who);
  });
  const bridge = window.BoardBridge;
  const links = bridge.toolbar(marketTabs);
  let detach, context;
  function updateContext(key, selected, note='') {
    context=bridge.clean(selected);
    const tradeDay=key==='dragon' && context.mode==='fixed' && bridge.clean({day:selected.tradeDay}).day;
    links(key,tradeDay?{...context,tradeDay}:context,note);
    const hash=bridge.route(key,context);
    active=hash.slice(1);
    if(location.hash!==hash)history.replaceState(null,'',hash);
    direct.href=$('#backup').href=bridge.target(views.get(key).href,key,context).href;
  }
  const loading = $('#loading');
  const problem = $('#problem');
  const snapshot = $('.closing');
  const catalog = $('#apps');
  const switcher = $('#switcher');
  const browse = $('#browse');
  const query = $('#query');
  const groups = [...catalog.querySelectorAll('.collection')];
  const normalize = value => value.toLowerCase().replace(/[\s./_-]+/g,'');
  const items = [...catalog.querySelectorAll('.item')].map(row => {
    const key = row.querySelector('.item-link').dataset.view;
    const keywords = normalize([row.closest('.collection').querySelector('h3').textContent,
      sections.get(key)?.textContent, row.textContent, row.dataset.aliases, row.querySelector('.code').title, key].join(' '));
    return {row, keywords};
  });

  function filter() {
    const needle = normalize(query.value);
    for (const {row,keywords} of items) row.hidden = !keywords.includes(needle);
    for (const group of groups) group.hidden = !group.querySelector('.item:not([hidden])');
    $('#empty').hidden = groups.some(g => !g.hidden);
  }
  query.closest('label').hidden = false;
  query.addEventListener('input',filter);
  $('#reset').onclick = () => { query.value = ''; filter(); query.focus(); };
  // Reuse the same directory in the launcher so the home page and every
  // branch always agree, including when an application is added later.
  browse.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (!home.hidden) {
      if (location.hash === '#apps') catalog.scrollIntoView();
      return;
    }
    event.preventDefault();
    query.value = '';
    filter();
    switcher.showModal();
    switcher.scrollTop = 0;
    $('#dismiss').focus({preventScroll:true});
  };
  $('#dismiss').onclick = () => switcher.close();
  switcher.addEventListener('click',e => {
    if(e.target === switcher) switcher.close();
  });
  const dayPattern = /^\d{4}-\d{2}-\d{2}$/;
  const isDay = day => typeof day === 'string' && dayPattern.test(day) &&
    Number.isFinite(Date.parse(day)) && new Date(day).toISOString().slice(0,10) === day;

  const theme = $('#theme');
  function applyTheme(dark) {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    theme.querySelector('use').setAttribute('href', dark ? '#sun' : '#moon');
    theme.title = dark ? '切换浅色模式' : '切换深色模式';
    theme.setAttribute('aria-label',theme.title);
    $('meta[name="theme-color"]').content = dark ? '#141b1e' : '#f8f7f3';
  }
  applyTheme(document.documentElement.dataset.theme === 'dark');
  theme.hidden = false;
  theme.onclick = () => {
    applyTheme(document.documentElement.dataset.theme !== 'dark');
    try { localStorage.setItem('ashare-hub:theme',document.documentElement.dataset.theme); } catch {}
  };

  // Keep the board's selected day bookmarkable in the surrounding workspace.
  window.addEventListener('message', e => {
    if (e.origin !== location.origin || !frame || e.source !== frame.contentWindow ||
        !['monitor:visible','monitor:context','monitor:date','masters:date','dragon:context','etf:context'].includes(e.data?.type)) return;
    const board = e.data.type.split(':')[0];
    if (location.hash.slice(1).split(/[/?]/)[0] !== board) return;
    if(e.data.type==='monitor:visible'){
      context=bridge.clean(e.data);
      links(board,context);
      return;
    }
    if (board==='monitor'||board==='dragon'||board==='etf')return updateContext(board,e.data);
    const day = isDay(e.data.day) ? e.data.day : '';
    const strategy = board==='masters' && ['bibabu','laiqu'].includes(e.data.strategy) ? e.data.strategy : '';
    active = board + day + strategy;
    if(board === 'masters') researchLink(board,strategy || 'moon');
    const href = new URL(views.get(board).href);
    if (day) href.searchParams.set('date', day);
    if (strategy) href.searchParams.set('strategy',strategy);
    direct.href = $('#backup').href = href.href;
    history.replaceState(null,'', '#' + board + (day ? '/' + day : '') + (strategy ? '/' + strategy : ''));
  });

  const dateFormat = new Intl.DateTimeFormat('zh-CN', {
    timeZone:'Asia/Shanghai', year:'numeric', month:'long', day:'numeric', weekday:'short'
  });
  const timeFormat = new Intl.DateTimeFormat('zh-CN', {
    timeZone:'Asia/Shanghai', hourCycle:'h23', hour:'2-digit', minute:'2-digit', second:'2-digit'
  });
  function clock() {
    if (home.hidden || document.hidden) return;
    const now = new Date();
    $('#date').textContent = dateFormat.format(now).replace('周','  周');
    $('#date').dateTime = now.toISOString();
    $('#time').textContent = timeFormat.format(now);
  }
  clock();
  $('.time').hidden = false;
  setInterval(clock,1000);

  // The count of stocks that resealed is a subset of the limit-up count.
  const metrics = ['up','resealed','broken','down'];
  let refreshAfter = 0;
  async function refreshClose() {
    if (home.hidden || document.hidden || Date.now() < refreshAfter) return;
    refreshAfter = Date.now() + 60000;
    const cancel = new AbortController();
    const timer = setTimeout(() => cancel.abort(),7000);
    try {
      const url = new URL('history/index.json',views.get('radar').href);
      const res = await fetch(url,{signal:cancel.signal, cache:'no-cache', credentials:'omit'});
      if (!res.ok) throw Error('archive unavailable');
      const days = await res.json();
      // Missing intraday traces do not invalidate the four verified closing counts.
      const last = days.filter(row => row && isDay(row.day)
        && metrics.every(key => Number.isSafeInteger(row[key]) && row[key]>=0)
        && row.resealed <= row.up).sort((a,b) => b.day.localeCompare(a.day))[0];
      if (!last) throw Error('incomplete archive');
      $('#asof').textContent = $('#asof').dateTime = last.day;
      snapshot.title = last.complete ? '当日收盘数据' : '当日家数可用，部分分时或附加字段缺失';
      for (const key of metrics) $('#'+key).textContent = last[key];
      const replay = $('#replay');
      replay.href = '#monitor/' + last.day;
      replay.dataset.day = last.day;
      replay.setAttribute('aria-label','回看 '+last.day+' 收盘盘面');
      snapshot.hidden = false;
      refreshAfter = Date.now() + 300000;
    } catch {
      // All applications remain available even with no snapshot.
      snapshot.hidden = !$('#asof').dateTime;
    } finally {
      clearTimeout(timer);
      home.classList.remove('pending');
    }
  }

  // Only load the selected application. The original GitHub Pages origin retains
  // its own browser storage. No personal entries are read by the portal.
  let active = null;
  let frame = null;
  let timeout;
  let previousLink = null;
  let yBefore = 0;
  function render(force = false) {
    const [id, day, choice] = location.hash.slice(1).split('?')[0].split('/');
    const key = views.has(id) ? id : 'home';
    const standalone = key === 'home';
    const archiveDay = ['radar','monitor','masters'].includes(key) && isDay(day) ? day : '';
    const strategy = key==='masters' && ['bibabu','laiqu'].includes(choice||day) ? choice||day : '';
    const who = researchers.includes(key) ? key : key === 'frontier' && researchers.includes(day) ? day : strategy || 'moon';
    const incoming = bridge.parse(location.hash);
    const next = incoming?bridge.route(key,incoming).slice(1):key + archiveDay + strategy + (key === 'frontier' ? who : '');
    if (switcher.open) switcher.close();
    if (next === active && !force) return;
    const initial = active === null;
    if (!initial && active==='home') yBefore = window.scrollY;
    active = next;
    context = incoming;
    detach?.();
    detach = null;
    links(key,context);
    clearTimeout(timeout);
    frame?.remove();
    frame = null;
    const selected = views.get(key);
    const shortcut = standalone ? $('#brand') : sections.get(key);
    inMarket = shortcut === marketHome;
    showTools(false);
    for(const link of [$('#brand'),...nav,...entries,...tools]) {
      if (link.dataset.view === key) link.setAttribute('aria-current','page');
      else if (link === shortcut) link.setAttribute('aria-current','location');
      else link.removeAttribute('aria-current');
    }
    document.title = standalone ? siteTitle : selected.title + ' · ' + siteTitle;
    const host = standalone ? $('#directory') : switcher;
    if (catalog.parentNode !== host) host.append(catalog);
    if (standalone) browse.removeAttribute('aria-haspopup');
    else browse.setAttribute('aria-haspopup','dialog');
    home.hidden = !standalone;
    workspace.hidden = direct.hidden = standalone;
    researchLink(key,who);
    document.body.classList.toggle('inside',!standalone);
    document.body.classList.toggle('etf-workspace',key==='etf');
    if (standalone) {
      if (query.value) { query.value = ''; filter(); }
      if (!initial) {
        if (location.hash === '#apps') catalog.scrollIntoView();
        else window.scrollTo(0,yBefore);
        const back = previousLink?.getClientRects().length ? previousLink : $('#brand');
        back.focus({preventScroll:true});
      }
      clock(); refreshClose();
      return;
    }
    const url = incoming?bridge.target(selected.href,key,context):new URL(selected.href);
    if (key === 'frontier') url.searchParams.set('who',who);
    if (archiveDay) url.searchParams.set('date',archiveDay);
    if (strategy) url.searchParams.set('strategy',strategy);
    direct.href = $('#backup').href = url.href;
    direct.title = '在新标签页打开' + selected.title;
    problem.hidden = true;
    loading.hidden = false;
    const app = frame = document.createElement('iframe');
    app.title = selected.title;
    app.allow = 'fullscreen';
    app.src = url.href;
    // Keep the header and the standalone link usable on slow or failed loads.
    function failed() {
      if (app !== frame) return;
      loading.hidden = true;
      problem.hidden = false;
    }
    timeout = setTimeout(failed,20000);
    function ready() {
      if (app !== frame) return;
      if (url.origin === location.origin) {
        try {
          const doc = app.contentDocument;
          if (!doc || doc.title.startsWith('Page not found') || !doc.body) return failed();
        } catch { return failed(); }
      }
      clearTimeout(timeout);
      problem.hidden = loading.hidden = true;
      if(incoming&&key!=='monitor'&&key!=='dragon'&&key!=='etf'){
        detach?.();
        if(url.origin!==location.origin){
          links(key,context,'跨站预览仅支持原站链接');
          return;
        }
        try {
          if(app.contentWindow.location.pathname!==url.pathname){
            links(key,context,'原站已切换页面');return;
          }
          detach=bridge.attach(app,key,context,(selection,note)=>{
            if(app===frame)updateContext(key,selection,note);
          });
        } catch { links(key,context,'请在原站手动选择'); }
      }
    }
    app.addEventListener('load',ready);
    app.addEventListener('error',failed);
    workspace.prepend(app);
    const activeTool = tools.find(a=>a.dataset.view===key);
    if (!initial) (activeTool || (shortcut?.getClientRects().length ? shortcut : browse)).focus({preventScroll:true});
  }

  document.addEventListener('click',e => {
    const link = e.target.closest('a[data-view]');
    if (!link || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    const key = link.dataset.view;
    if (location.protocol === 'file:' && key !== 'home') return;
    e.preventDefault();
    if(!home.hidden && key !== 'home') previousLink = link;
    const dest = new URL(root);
    if(context&&bridge.supported(key))dest.hash=bridge.route(key,context);
    else if(key !== 'home') dest.hash = key + (link.dataset.day ? '/' + link.dataset.day : '');
    if(dest.href !== location.href) history.pushState(null,'',dest.href);
    render();
    if (key === 'home') {
      if (query.value) { query.value = ''; filter(); }
      window.scrollTo(0,0);
      $('#brand').focus({preventScroll:true});
    }
  });
  $('#retry').onclick = () => render(true);
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  window.addEventListener('popstate',() => render());
  window.addEventListener('hashchange',() => render());
  document.addEventListener('visibilitychange',() => { clock(); refreshClose(); });
  setInterval(refreshClose,60000);
  home.classList.add('pending');
  render();
})();
