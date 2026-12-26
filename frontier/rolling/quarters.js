(() => {
  'use strict';
  const patterns = {
    moon: ['早盘板块扩散', '容量股缩量承接', '午后板块换挡'],
    bibabu: ['低位首板晋级', '一字定向与换手助攻', '多头均线回踩'],
    laiqu: ['缩量回踩昨均价', '放量首破五日高点', '参照股加速后再启动']
  };
  const items = [
    ['ret','周均收益'], ['dd','周均回撤'], ['worst','最差周内回撤'],
    ['mdd','全程最大回撤'], ['total','累计收益'], ['count','平仓笔数']
  ];
  const dimensions = ['理念与战略','模式','择时','择股','买点','卖点','环境判断'];
  const settings = [['setup','入选模式'],['gate','筛选条件'],['exit','退出条件'],['position','仓位管理']];
  const ids = ['previous','rule','learn'];
  const labels = {previous:'上版固定参数', rule:'滚动规则', learn:'模型辅助'};
  const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c]);
  const isNum = Number.isFinite;
  const fmt = n => isNum(n) ? n.toLocaleString('zh-CN') : '—';
  const pct = (n, signed=false) => !isNum(n) ? '—' :
    (signed && n>0 ? '+' : '') + (n*100).toFixed(n && Math.abs(n) < .00005 ? 4 : 3)+'%';
  const color = v => isNum(v) && v !== 0 ? (v>0?'up':'down') : '';
  const download = '<svg aria-hidden="true"><use href="#download"/></svg>';
  const quarterName = q => String(q).replace(/^(\d{4})Q([1-4])$/, '$1 年第 $2 季度');
  // Keep the chosen quarter when comparing traders or toggling the selection method.
  let variant = 'rule', quarter = '';
  function cell(v, key) {
    const n = v.stats?.[key], signed = key==='ret' || key==='total';
    return `<td class="${signed ? color(n) : ''}">${key==='count' ? fmt(n) : pct(n,signed)}</td>`;
  }
  function comparison(list) {
    const name = v => esc(v.name || labels[v.id]);
    const wide = `<table class="qr-wide" aria-label="全期模拟表现对比">
      <thead><tr><th scope="col">全期方案</th>${items.map(([,title])=>'<th scope="col">'+title+'</th>').join('')}</tr></thead>
      <tbody>${list.map(v=>`<tr data-qr-row="${v.id}"><th scope="row">${name(v)}</th>${items.map(([k])=>cell(v,k)).join('')}</tr>`).join('')}</tbody></table>`;
    const compact = `<table class="qr-narrow" aria-label="全期模拟表现对比">
      <thead><tr><th scope="col">全期指标</th>${list.map(v=>`<th scope="col" data-qr-row="${v.id}">${name(v)}</th>`).join('')}</tr></thead>
      <tbody>${items.map(([k,title])=>`<tr><th scope="row">${title}</th>${list.map(v=>cell(v,k)).join('')}</tr>`).join('')}</tbody></table>`;
    return '<div class="qr-table">'+wide+compact+'</div>';
  }
  function detail(q) {
    const fields = settings.map(([key,label])=>
      `<div><dt>${label}</dt><dd>${esc(q[key] || '未提供')}</dd></div>`).join('');
    return `<div class="qr-proof">
        <p><strong>历史选参</strong>${esc(q.span)} 至  ${esc(q.asOf || '—')}，${fmt(q.trainCount)} 笔平仓<br>
          周均收益 <b>${pct(q.trainRet,true)}</b>　周均回撤 <b>${pct(q.trainDd)}</b></p>
        <p><strong>当季结果</strong>${esc(quarterName(q.q))}<br>
          季度收益 <b class="${color(q.ret)}">${pct(q.ret,true)}</b>　平仓 <b>${fmt(q.count)}</b> 笔</p>
      </div>
      <dl class="qr-config">${fields}</dl>`;
  }
  function tile(q, i, max) {
    const h = isNum(q.ret) ? 18*Math.abs(q.ret)/max : 0;
    const rect = !h ? '' : `<rect x="14" y="${q.ret>0 ? 20-h : 20}" width="22" height="${h}" rx="1.5"/>`;
    const label = esc(quarterName(q.q)+'，季度收益 '+pct(q.ret,true));
    return `<button type="button" data-qr-at="${i}" aria-label="${label}" aria-pressed="false" aria-controls="qr-detail">
      <span>${esc(q.q)}</span>
      <svg aria-hidden="true" class="${color(q.ret)}" viewBox="0 0 50 40">
        <path d="M0 20h50"/>${rect}
      </svg>
      <b class="${color(q.ret)}">${pct(q.ret,true)}</b>
    </button>`;
  }

  window.renderRolling = function renderRolling(who, rolling) {
    const host = document.getElementById('rolling');
    if (!host) return;
    host.hidden = true;
    host.onclick = null;
    host.onkeydown = null;
    host.replaceChildren();
    if (!Object.hasOwn(patterns,who) || !Array.isArray(rolling?.variants)) return;
    const list = ids.map(id=>rolling.variants.find(v=>v?.id===id)).filter(Boolean);
    if (!list.length) return;
    const walk = list.filter(v=>v.id!=='previous');
    const choices = walk.map(v=>({ ...v, quarters:(Array.isArray(v.quarters) ? v.quarters : [])
      .filter(q=>q?.q).slice().sort((a,b)=>String(a.q).localeCompare(String(b.q))) }));
    if (!choices.some(v=>v.id===variant)) variant = choices[0]?.id || 'rule';
    const titles = Array.isArray(rolling.patterns) && rolling.patterns.length===3 ? rolling.patterns : patterns[who];
    const rules = Array.isArray(rolling.rules) ? rolling.rules : [];
    const compare = choices.map(v=>
      `<button type="button" data-qr-id="${v.id}" aria-pressed="false">${esc(v.name || labels[v.id])}</button>`).join('');
    const files = choices.map(v=> ['trades','weeks'].map(type=>
      `<a download href="./rolling/${who}-${v.id}-${type}.csv">${download}${esc(v.name||labels[v.id])} · ${type==='trades'?'交易':'周序列'}</a>`).join('')).join('');
    host.setAttribute('aria-labelledby','qr-title');
    host.innerHTML = `
      <div class="sectionhead flex">
        <h2 id="qr-title">按季度滚动模拟</h2>
        <span class="qr-limit">历史模拟 · 无独立留出期</span>
      </div>
      <p class="intro">每季只用之前的数据选参，再记录当季表现。上方净值图和下方分期表均为固定参数版。滚动版的逐笔交易和周序列可在本栏下载。</p>
      ${comparison(list)}
      <p class="qr-note">单边滑点从 0.10% 提高到 0.20% 后，${walk.map(v=>esc(v.name)+'的全期周均收益为 '+pct(v.stress?.ret,true)).join('，')}。</p>
      <div class="qr-explorer" ${choices.length?'':'hidden'}>
        <div class="flex">
          <h3>逐季查看 <small id="qr-length"></small></h3>
          <div class="qr-toggle" role="group" aria-label="季度模拟方案">${compare}</div>
        </div>
        <div id="qr-grid" role="group" aria-label="选择季度查看参数及模拟结果"></div>
        <div id="qr-detail" aria-live="polite" aria-atomic="true"></div>
      </div>
      <details class="qr-rules">
        <summary><strong>本轮策略拆解</strong><span>${titles.map(esc).join(' · ')}</span><svg aria-hidden="true"><use href="#chevron"/></svg></summary>
        <dl>${dimensions.map((label,i)=>`<div><dt>${label}</dt><dd>${esc(rules[i] || '未提供')}</dd></div>`).join('')}</dl>
      </details>
      ${rolling.note ? `<p class="qr-note">${esc(rolling.note)}</p>` : ''}
      <div class="qr-files">${files}<a download href="./rolling/method.md">${download}滚动模拟方法</a></div>`;
    const get = selector=>host.querySelector(selector);
    let rows = [];
    function show(index, moveFocus=false) {
      if (!rows[index]) return;
      quarter = rows[index].q;
      host.querySelectorAll('[data-qr-at]').forEach((button,i)=>{
        button.setAttribute('aria-pressed',String(i===index));
        button.tabIndex = i===index ? 0 : -1;
        if (moveFocus && i===index) button.focus();
      });
      get('#qr-detail').innerHTML = detail(rows[index]);
    }
    function choose(id) {
      const chosen = choices.find(v=>v.id===id);
      if (!chosen) return;
      variant = id;
      rows = chosen.quarters;
      host.querySelectorAll('[data-qr-id]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.qrId===id)));
      host.querySelectorAll('[data-qr-row]').forEach(b=>b.classList.toggle('qr-current',b.dataset.qrRow===id));
      get('#qr-length').textContent = rows.length ? rows.length+' 季' : '';
      const grid = get('#qr-grid');
      if (!rows.length) {
        grid.replaceChildren();
        get('#qr-detail').textContent='暂未提供这个方案的季度数据。';
        return;
      }
      const max = Math.max(.00001,...rows.map(q=>isNum(q.ret) ? Math.abs(q.ret) : 0));
      grid.innerHTML=rows.map((q,i)=>tile(q,i,max)).join('');
      const index = rows.findIndex(q=>q.q===quarter);
      show(index===-1 ? rows.length-1 : index);
    }
    host.onclick = e=>{
      const b = e.target.closest('button');
      if (!b) return;
      if (b.hasAttribute('data-qr-at')) show(Number(b.dataset.qrAt));
      else if (b.hasAttribute('data-qr-id')) choose(b.dataset.qrId);
    };
    host.onkeydown = e=>{
      if (!e.target.matches('button[data-qr-at]')) return;
      const i = Number(e.target.dataset.qrAt);
      const moves = {Home:0, End:rows.length-1, ArrowLeft:i-1, ArrowRight:i+1, ArrowUp:i-1, ArrowDown:i+1};
      if (!Object.hasOwn(moves,e.key)) return;
      e.preventDefault();
      show(Math.max(0,Math.min(rows.length-1,moves[e.key])),true);
    };
    choose(variant);
    host.hidden=false;
  };
})();
