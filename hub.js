(() => {
  'use strict';
  const $ = sel => document.querySelector(sel);
  const nav = [...document.querySelectorAll('nav a')];
  const views = new Map(nav.map(a => [a.dataset.view, a]));
  const root = new URL('./', location.href);
  const siteTitle = document.title;
  const home = $('#home');
  const workspace = $('#workspace');
  const direct = $('#direct');
  const loading = $('#loading');
  const problem = $('#problem');
  const snapshot = $('.closing');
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
      const last = days.filter(row => row?.complete === true && isDay(row.day)
        && metrics.every(key => Number.isSafeInteger(row[key]) && row[key]>=0)
        && row.resealed <= row.up).sort((a,b) => b.day.localeCompare(a.day))[0];
      if (!last) throw Error('incomplete archive');
      $('#asof').textContent = $('#asof').dateTime = last.day;
      for (const key of metrics) $('#'+key).textContent = last[key];
      const replay = $('#replay');
      replay.href = views.get('radar').href + '?date=' + last.day;
      replay.dataset.day = last.day;
      replay.setAttribute('aria-label','回看 '+last.day+' 收盘盘面');
      snapshot.hidden = false;
      refreshAfter = Date.now() + 300000;
    } catch {
      // All four links remain available even with no snapshot.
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
    const [id, day] = location.hash.slice(1).split('/');
    const key = views.has(id) ? id : 'home';
    const standalone = key === 'home';
    const archiveDay = key === 'radar' && isDay(day) ? day : '';
    const next = key + archiveDay;
    if (next === active && !force) return;
    const initial = active === null;
    if (!initial && active==='home') yBefore = window.scrollY;
    active = next;
    clearTimeout(timeout);
    frame?.remove();
    frame = null;
    const selected = views.get(key);
    for(const link of nav) {
      if (link === selected) link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    }
    document.title = standalone ? siteTitle : selected.textContent.trim() + ' · ' + siteTitle;
    home.hidden = !standalone;
    workspace.hidden = direct.hidden = standalone;
    document.body.classList.toggle('inside',!standalone);
    if (standalone) {
      if (!initial) {
        window.scrollTo(0,yBefore);
        (previousLink || selected).focus({preventScroll:true});
      }
      clock(); refreshClose();
      return;
    }
    const url = new URL(selected.href);
    if (archiveDay) url.searchParams.set('date',archiveDay);
    direct.href = $('#backup').href = url.href;
    direct.title = '在新标签页打开' + selected.textContent.trim();
    problem.hidden = true;
    loading.hidden = false;
    const app = frame = document.createElement('iframe');
    app.title = selected.textContent.trim();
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
    }
    app.addEventListener('load',ready);
    app.addEventListener('error',failed);
    workspace.prepend(app);
    if (!initial) selected.focus({preventScroll:true});
  }

  document.addEventListener('click',e => {
    const link = e.target.closest('a[data-view]');
    if (!link || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    const key = link.dataset.view;
    if (location.protocol === 'file:' && key !== 'home') return;
    e.preventDefault();
    if(!home.hidden) previousLink = link;
    const dest = new URL(root);
    if(key !== 'home') dest.hash = key + (link.dataset.day ? '/' + link.dataset.day : '');
    if(dest.href !== location.href) history.pushState(null,'',dest.href);
    render();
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
