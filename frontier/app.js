'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const doc = document.documentElement;
  const ids = ['moon', 'bibabu', 'laiqu'];
  const target = {ret: .018, dd: -.03};
  const periods = [
    ['full','全期'], ['train','2024 训练'], ['valid','2025 验证'],
    ['test','2026 样本外'], ['stress','双倍滑点'], ['base','默认参数'], ['cap','原仓位上限对照']
  ];
  const perPage = 8;
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c]);
  const fmt = new Intl.NumberFormat('zh-CN');
  const numeric = n => Number.isFinite(n);
  const int = n => numeric(n) ? fmt.format(n) : '—';
  const percent = (n, plus=false) => numeric(n)
    ? (plus && n > 0 ? '+' : '') + (100*n).toFixed(n !== 0 && Math.abs(n) < .00005 ? 4 : 2) + '%' : '—';
  const price = n => numeric(n) ? n.toLocaleString('zh-CN', {minimumFractionDigits:2, maximumFractionDigits:4}) : '—';
  const tone = n => numeric(n) && n !== 0 ? (n > 0 ? 'up' : 'down') : '';
  const svg = id => '<svg aria-hidden="true"><use href="#' + id + '"/></svg>';
  const isTest = date => String(date).startsWith('2026-');
  let data, who, model, period = 'full', page = 0, subset = [], chart = [], controls = null;
  const frame = self !== top;
  doc.classList.toggle('embedded', frame);
  const themeKey = 'ashare-hub:theme';
  const applyTheme = key => {
    doc.dataset.theme = key === 'dark' ? 'dark' : 'light';
    $('meta[name="theme-color"]').content = key === 'dark' ? '#141b1e' : '#f8f7f3';
  };
  try {
    applyTheme(localStorage.getItem(themeKey));
    if (frame) {
      const outer = parent.document.documentElement;
      const mirror = () => applyTheme(outer.dataset.theme);
      mirror();
      new MutationObserver(mirror).observe(outer, {attributes:true, attributeFilter:['data-theme']});
    }
  } catch { /* Default light theme in restricted frames. */ }
  addEventListener('storage', e => { if (e.key === themeKey) applyTheme(e.newValue); });

  function spark(curve) {
    const series = (curve || []).map(v => v[1]).filter(numeric);
    if (series.length < 2) return '';
    const low = Math.min(...series), high = Math.max(...series);
    const points = series.map((value,i) => (1 + 88*i/(series.length-1)).toFixed(1) + ',' +
      (low === high ? 16 : 29 - 26*(value-low)/(high-low)).toFixed(1)).join(' ');
    return `<svg viewBox="0 0 90 32" class="spark" aria-hidden="true"><polyline points="${points}"/></svg>`;
  }
  function modelNav() {
    $('#people').innerHTML = ids.filter(id=>data.models[id]).map(id => {
      const item = data.models[id], value = item.stats?.full?.ret;
      return `<button type="button" data-id="${id}" aria-pressed="false">
        <span class="identity"><b>${esc(item.name)}</b><small>${esc(item.subtitle.replace('行业强度与量价确认','行业与量价确认'))}</small></span>
        ${spark(item.curve)}
        <span class="preview"><small>全期周均收益</small><b class="${tone(value)}">${percent(value,true)}</b></span>
      </button>`;
    }).join('');
  }
  function choose(id) {
    who = ids.includes(id) && data.models[id] ? id : ids.find(k=>data.models[k]);
    model = data.models[who];
    if (frame) parent.postMessage({type:'frontier:who', who}, location.origin);
    doc.dataset.who = who;
    const timing = $('#timing');
    if (timing) timing.href = './paths/events/?id=' + who;
    const selection = $('#selection');
    if (selection) selection.href = './paths/selection/?id=' + who;
    const exits = $('#exits');
    if (exits) exits.href = './paths/exits/?id=' + who;
    const quality = $('#quality');
    if (quality) quality.href = './paths/quality/?id=' + who;
    const execution = $('#execution');
    if (execution) execution.href = './paths/execution/?id=' + who;
    const rescan = $('#rescan');
    if (rescan) rescan.href = './paths/rescan/?id=' + who;
    const portfolio = $('#portfolio');
    if (portfolio) portfolio.href = './paths/portfolio/?id=' + who;
    const trim = $('#trim');
    if (trim) trim.href = './paths/trim/?id=' + who;
    const industry = $('#industry');
    if (industry) industry.href = './paths/industry/?id=' + who;
    const stable = $('#stable');
    if (stable) stable.href = './paths/stable/?id=' + who;
    const session = $('#session');
    if (session) session.href = './paths/session/?id=' + who;
    const edge = $('#edge');
    if (edge) edge.href = './paths/edge/?id=' + who;
    const pulse = $('#pulse');
    if (pulse) pulse.href = './paths/pulse/?id=' + who;
    const relay = $('#relay');
    if (relay) relay.href = './paths/relay/?id=' + who;
    const holdStudy = $('#holdStudy');
    if (holdStudy) holdStudy.href = './paths/hold/?id=' + who;
    const returnStudy = $('#returnStudy');
    if (returnStudy) returnStudy.href = './paths/return/?id=' + who;
    const breakStudy = $('#breakStudy');
    if (breakStudy) breakStudy.href = './paths/break/?id=' + who;
    const renewStudy = $('#renewStudy');
    if (renewStudy) renewStudy.href = './paths/renew/?id=' + who;
    const feedbackStudy = $('#feedbackStudy');
    if (feedbackStudy) feedbackStudy.href = './paths/feedback/?id=' + who;
    const choiceStudy = $('#choiceStudy');
    if (choiceStudy) choiceStudy.href = './paths/choice/?id=' + who;
    const followStudy = $('#followStudy');
    if (followStudy) followStudy.href = './paths/follow/?id=' + who;
    const gapStudy = $('#gapStudy');
    if (gapStudy) gapStudy.href = './paths/gap/?id=' + who;
    const voteStudy = $('#voteStudy');
    if (voteStudy) voteStudy.href = './paths/vote/?id=' + who;
    const reclaimStudy = $('#reclaimStudy');
    if (reclaimStudy) reclaimStudy.href = './paths/reclaim/?id=' + who;
    const consensusStudy = $('#consensusStudy');
    if (consensusStudy) consensusStudy.href = './paths/consensus/?id=' + who;
    const approachStudy = $('#approachStudy');
    if (approachStudy) approachStudy.href = './paths/approach/?id=' + who;
    const kinshipStudy = $('#kinshipStudy');
    if (kinshipStudy) kinshipStudy.href = './paths/kinship/?id=' + who;
    const switchStudy = $('#switchStudy');
    if (switchStudy) switchStudy.href = './paths/switch/?id=' + who;
    document.title = model.name + ' · 高手策略回测 · TravelStocks';
    $('#people').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.id===who)));
    $('#model').textContent = model.name + ' · ' + model.subtitle;
    $('#query').value = '';
    $('#tested').textContent = numeric(model.tested) ? '已测试 ' + int(model.tested) + ' 组参数' : '';
    $('#stats tbody').innerHTML = periods.map(([key,label]) => {
      const s = model.stats[key] || {};
      return `<tr data-key="${key}"><th scope="row">${label}</th><td>${int(s.weeks)}</td>
        <td class="${tone(s.ret)}">${percent(s.ret,true)}</td><td>${percent(s.dd)}</td>
        <td>${percent(s.worst)}</td><td>${percent(s.mdd)}</td>
        <td class="${tone(s.total)}">${percent(s.total,true)}</td><td>${int(s.count)}</td><td>${percent(s.count ? s.win : null)}</td></tr>`;
    }).join('');
    $('#dimensions').innerHTML = (model.dimensions || []).map((d,i) =>
      `<section class="dimension"><h3><span>${String(i+1).padStart(2,'0')}</span>${esc(d.name)}</h3>
       <p><strong>原版研究笔记</strong>${esc(d.original)}</p>
       <p><strong>量化替代规则</strong>${esc(d.rule)}</p></section>`).join('') ||
       '<p class="intro">暂未提供策略笔记。</p>';
    $('#fileScope').textContent = model.name + ' · 全期数据';
    $('#downloads').innerHTML = [
      [who+'-daily.csv','每日权益'], [who+'-weeks.csv','周序列'], [who+'-trades.csv','交易明细'], [who+'-test-trades.csv','留出期交易'], [who+'-trials.csv','参数实验'], ['sensitivity.csv','仓位压力测试'], ['rolling/coverage.csv','分时覆盖'], ['method.md','回测方法']
    ].map(([name,title]) =>
      `<a download href="./${name}">${svg('download')}${title} <small>${name.split('.').pop().toUpperCase()}</small></a>`).join('');
    $('#notes').innerHTML = [...(data.notes || []), ...(Array.isArray(model.notes) ? model.notes : [])]
      .map(item => '<li>' + esc(item) + '</li>').join('');
    window.renderRolling?.(who,model.rolling);
    window.renderStudy?.(who);
    switchPeriod(period);
  }
  function gap(actual, goal, isRisk) {
    if (!numeric(actual)) return '数据不足';
    const delta = actual - goal;
    if (delta === 0) return '恰好达标';
    const text = delta > 0 ? (isRisk ? '余量 ' : '高出 ') : (isRisk ? '超限 ' : '还差 ');
    const pp = Math.abs(delta*100);
    return text + (pp < .005 ? '<0.005' : pp.toFixed(2)) + ' 个百分点';
  }
  function switchPeriod(next) {
    period = next;
    const test = period==='test';
    const s = model.stats[period] || {};
    const meets = numeric(s.ret) && numeric(s.dd) && s.ret >= target.ret && s.dd >= target.dd;
    const assessment = !numeric(s.ret) || !numeric(s.dd) ? '数据不足' : meets ? '两项目标均达标' :
      s.ret < target.ret && s.dd < target.dd ? '两项目标均未达标' :
      s.ret < target.ret ? '收益未达标' : '回撤超限';
    $('#period').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.period===period)));
    $('#scope').textContent = (test?'2026 样本外':'全期模拟') + ' · ' + int(s.weeks) + ' 周 · ' + assessment;
    const {full, test: held, cap} = model.stats;
    const fixed = x => (x>0?'+':'') + (100*x).toFixed(Math.abs(x)<.00005 ? 4 : 3) + '%';
    const insight = $('#insight');
    insight.textContent = '全期周均 ' + fixed(full.ret) + '，2026 年样本外周均 ' + fixed(held.ret)
      + '。' + (held.ret < 0 ? '样本外出现亏损。' : '')
      + '按原仓位上限重算，全期周均 ' + fixed(cap.ret) + '。';
    const fields = [
      ['周均收益',percent(s.ret,true),'目标 ≥ 1.80%',gap(s.ret,target.ret,false),tone(s.ret)],
      ['周均回撤',percent(s.dd),'目标 ≥ −3.00%',gap(s.dd,target.dd,true),''],
      ['累计收益',percent(s.total,true),'已平仓 '+int(s.count)+' 笔','胜率 '+percent(s.count ? s.win : null),tone(s.total)],
      ['最大回撤',percent(s.mdd),'最差周内回撤',percent(s.worst),'']
    ];
    $('#metrics').innerHTML = fields.map(([label,value,a,b,c]) =>
      `<div><span>${label}</span><b class="${c}">${value}</b><small>${esc(a)}</small><small>${esc(b)}</small></div>`).join('');
    $('#stats').querySelectorAll('[data-key]').forEach(t=>t.classList.toggle('active',t.dataset.key===period));
    const testRun = test && Array.isArray(model.testCurve);
    const series = testRun ? model.testCurve : (model.curve || []);
    chart = series.filter(row => numeric(row[1]) && numeric(row[2]) && (!test || isTest(row[0])));
    const origin = testRun ? '样本外从净值 1 独立起算。' :
      test ? '图中截取全期曲线的 2026 年片段，统计指标按样本外独立起算。' : '全期初始净值为 1。';
    $('.caption span').textContent = origin+'图中按日取点，最大回撤按盘中净值计算。';
    const input = $('#scrub');
    input.max = Math.max(0, chart.length-1);
    input.value = input.max;
    $('#zone').hidden = test || !chart.some(r=>isTest(r[0]));
    drawPlot();
    $('#filterScope').textContent = !test ? '全期平仓记录' :
      Array.isArray(model.testTrades) ? '2026 样本外独立回测 · 已平仓' : '全期交易中于 2026 年平仓的记录';
    filterTrades();
  }

  // Both lanes use the same trading-day cursor and the values supplied by the selected run.
  function drawPlot() {
    const plot = $('#plot'), box = $('#chart'), input = $('#scrub');
    const n = chart.length;
    controls = null;
    $('#emptyPlot').hidden = !!n;
    for (const el of [plot,input,$('#point')]) el.hidden = !n;
    if (!n || !box.clientWidth) return;
    const w = box.clientWidth, h = box.clientHeight, narrow = w < 580;
    const left = 54, right = w-10, span = right-left;
    const top = 15, mid = Math.round(h*.59), zero = mid+26, bottom = h-31;
    const nav = chart.map(r=>r[1]), risk = chart.map(r=>r[2]);
    const lo = Math.min(...nav), hi = Math.max(...nav);
    const padding = Math.max(.0001, (hi-lo)*.07, hi === lo ? .01 : 0);
    const low = lo-padding, high=hi+padding;
    const floor = Math.min(-.001, ...risk);
    const X = i=>left+(n === 1 ? .5 : i/(n-1))*span;
    const Y = v=>mid-(v-low)/(high-low)*(mid-top);
    const D = v=>zero+v/floor*(bottom-zero);
    const points = (v,y) => v.map((a,i)=>X(i).toFixed(2)+','+y(a).toFixed(2)).join(' ');
    const rule = (y,text,base=false) => `<path class="grid${base?' base':''}" d="M ${left} ${y} H ${right}"/>
      <text x="${left-8}" y="${y+4}" text-anchor="end">${esc(text)}</text>`;
    const start = chart.findIndex(r=>isTest(r[0]));
    const shade = start>0 ? `<rect class="testZone" x="${X(start)}" y="5" width="${right-X(start)}" height="${bottom-5}"/>` : '';
    const yTicks = Array.from({length:5},(_,i)=>{
      const v = low + (high-low)*i/4;
      return rule(Y(v),v.toFixed(high-low<.05 ? 3 : 2));
    }).join('');
    const count = Math.min(n, Math.max(2,Math.floor(span/(narrow ? 115 : 132))));
    const dates = Array.from({length:count}, (_,k)=>{
      const i = Math.round((n-1)*k/Math.max(1,count-1));
      const align = count===1 ? 'middle' : k===0 ? 'start' : k===count-1 ? 'end' : 'middle';
      return `<text x="${X(i)}" y="${h-6}" text-anchor="${align}">${esc(chart[i][0])}</text>`;
    }).join('');
    const dd = points(risk,D);
    plot.setAttribute('viewBox', '0 0 '+w+' '+h);
    plot.innerHTML = `${shade}${yTicks}${rule(zero,'0%',true)}${rule(bottom,percent(floor))}
      <polyline class="navline" points="${points(nav,Y)}"/>
      <polygon class="riskfill" points="${X(0)},${zero} ${dd} ${X(n-1)},${zero}"/>
      <polyline class="riskline" points="${dd}"/>${dates}
      <g id="cursor"><line y1="${top}" y2="${bottom}"/><circle class="navdot" r="4"/><circle class="riskdot" r="3.5"/></g>`;
    controls = {X,Y,D, left,right};
    reveal(+input.value);
  }
  function reveal(i) {
    if (!controls || !chart[i]) return;
    const [date,nav,dd] = chart[i];
    const {X,Y,D} = controls;
    $('#cursor').setAttribute('transform', 'translate('+X(i)+' 0)');
    $('.navdot').setAttribute('cy',Y(nav));
    $('.riskdot').setAttribute('cy',D(dd));
    $('#point').innerHTML = `<time>${esc(date)}</time><span>净值 ${nav.toFixed(4)}</span><span>回撤 ${percent(dd)}</span>`;
    $('#scrub').setAttribute('aria-valuetext',date+'，净值 '+nav.toFixed(4)+'，回撤 '+percent(dd));
  }
  function pointer(e) {
    if (!controls) return;
    const rect = $('#chart').getBoundingClientRect();
    const x = (e.clientX - rect.left - controls.left) / (controls.right - controls.left);
    const i = Math.round(Math.min(1,Math.max(0,x))*(chart.length-1));
    $('#scrub').value = i;
    reveal(i);
  }
  $('#scrub').addEventListener('input',e=>reveal(+e.target.value));
  $('#chart').addEventListener('pointermove',pointer);
  $('#chart').addEventListener('pointerdown', e => {
    if (!controls) return;
    $('#scrub').focus({preventScroll:true});
    $('#chart').setPointerCapture(e.pointerId);
    pointer(e);
  });
  new ResizeObserver(()=>{if (chart.length) drawPlot();}).observe($('#chart'));

  function filterTrades() {
    const query = $('#query').value.trim().toLowerCase();
    const order = $('#sort').value;
    const ledger = period === 'test' && Array.isArray(model.testTrades) ? model.testTrades : (model.trades || []);
    subset = ledger.filter(t=>t.exit && (period!=='test'||isTest(t.exit)) &&
      (t.code+' '+t.name).toLowerCase().includes(query));
    subset.sort((a,b) => {
      if (order==='best'||order==='worst') {
        if (numeric(a.net)!==numeric(b.net)) return numeric(a.net) ? -1 : 1;
        if (numeric(a.net) && a.net!==b.net) return (a.net-b.net)*(order==='best'?-1:1);
      }
      return String(a.exit).localeCompare(String(b.exit))*(order==='earliest'?1:-1);
    });
    page=0;
    renderTrades();
  }
  function renderTrades() {
    const n = subset.length, start = page*perPage, end = Math.min(n,start+perPage);
    const current = subset.slice(start,end);
    const head = '<div class="tradeHead"><span>标的</span><span>买入时间与价格</span><span>卖出时间与价格</span><span>仓位</span><span>单笔净收益</span></div>';
    $('#trades').innerHTML = !n ? '<p class="empty">没有符合当前条件的平仓记录。</p>' : head + current.map(t=>
      `<article class="trade">
        <h3>${esc(t.name)}<small>${esc(t.code)}</small></h3>
        <div class="buy"><small><em>买入 </em>${esc(t.entry)}</small>${price(t.buy)}</div>
        <div class="sell"><small><em>卖出 </em>${esc(t.exit)}</small>${price(t.sell)}</div>
        <div class="weight"><em>仓位 </em>${percent(t.weight)}</div>
        <b class="net ${tone(t.net)}"><em>净收益 </em>${percent(t.net,true)}</b>
        <p><span>信号</span> ${esc(t.signal||'未记录')}　<span>退出</span> ${esc(t.reason||'未记录')}</p>
      </article>`).join('');
    $('#range').textContent = n ? (start+1)+'–'+end+' / 共 '+int(n)+' 笔' : '0 笔';
    $('#page').textContent = (n ? page+1 : 0)+' / '+Math.ceil(n/perPage);
    $('#prev').disabled = page===0;
    $('#next').disabled = end>=n;
  }
  function turn(delta) {
    page += delta;
    renderTrades();
    $('#ledger').scrollIntoView({block:'start'});
  }
  $('#prev').onclick = () => turn(-1);
  $('#next').onclick = () => turn(1);
  $('#query').oninput = filterTrades;
  $('#sort').onchange = filterTrades;
  $('#period').onclick = event => {
    const choice = event.target.closest('button');
    if (choice) switchPeriod(choice.dataset.period);
  };
  $('#people').onclick = event=>{
    const choice = event.target.closest('button');
    if (!choice || choice.dataset.id===who) return;
    const url = new URL(location.href);
    url.searchParams.set('who',choice.dataset.id);
    url.hash = '';
    if (frame) history.replaceState(null,'',url);
    else history.pushState(null,'',url);
    choose(choice.dataset.id);
  };
  const currentID = ()=>new URL(location.href).searchParams.get('who');
  addEventListener('popstate',()=>{
    if (data && (currentID() || 'moon')!==who) choose(currentID());
  });
  async function load() {
    $('#retry').hidden=true;
    $('#notice').textContent='正在核对策略与时间范围…';
    try {
      const response = await fetch('./results.json?v=rolling1',{cache:'no-cache',signal:AbortSignal.timeout(30000)});
      if (!response.ok) throw new Error('HTTP '+response.status);
      const result = await response.json();
      if (!ids.some(k=>result.models?.[k]?.stats?.full)) throw new Error('Missing models');
      data=result;
      $('#coverage').textContent = data.start+' 至 '+data.end+' · '+int(data.days)+' 个交易日 · '+int(data.bars)+' 条行情';
      modelNav();
      $('#content').hidden=false;
      choose(currentID());
      $('#loading').hidden=true;
      if (['#files','#rules','#ledger','#rolling','#study'].includes(location.hash)) $(location.hash).scrollIntoView();
    } catch (error) {
      console.error(error);
      $('#coverage').textContent='回测数据暂不可用';
      $('#content').hidden=true;
      $('#loading').hidden=false;
      $('#retry').hidden=false;
      $('#notice').textContent='未能读取回测结果。请确认本站的 results.json 可用后重试。';
    }
  }
  $('#retry').onclick=load;
  load();
})();
