'use strict';
const M = ETFModel,
  A = ETFMarket;
const $ = (id) => document.getElementById(id),
  $$ = (s) => [...document.querySelectorAll(s)];
const esc = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const valid = Number.isFinite,
  fmt = (v, n = 2) => (valid(v) ? v.toFixed(n) : '—'),
  pct = (v) => (valid(v) ? (v > 0 ? '+' : '') + v.toFixed(2) + '%' : '—');
const cash = (v) =>
  !valid(v)
    ? '—'
    : (v < 0 ? '−' : '') +
      (Math.abs(v) >= 1e8
        ? fmt(Math.abs(v) / 1e8) + '亿'
        : Math.abs(v) >= 1e4
          ? +(Math.abs(v) / 1e4).toFixed(1) + '万'
          : Math.round(Math.abs(v)) + '');
const hand = (v) =>
    !valid(v) ? '—' : (v >= 1e4 ? fmt(v / 1e4) + '万' : (+v.toFixed(1)).toLocaleString('zh-CN')) + '手',
  mult = (v) => (valid(v) ? fmt(v, 1) + '×' : '—');
const sum = (xs, k = 'amount') => xs.reduce((s, x) => s + (x[k] || 0), 0),
  group = (xs, k) => {
    const o = new Map();
    for (const x of xs) {
      if (!o.has(x[k])) o.set(x[k], []);
      o.get(x[k]).push(x);
    }
    return o;
  };
const tone = (x) => (x > 0 ? 'up' : x < 0 ? 'down' : ''),
  color = (x, s = pct(x)) => '<span class="' + tone(x) + '">' + s + '</span>';
const iconPaths = {
  pulse: 'M1 13h5l3-10 5 18 3-9h6',
  bars: 'M3 3v18h18M8 17v-6m5 6V5m5 12v-7',
  down: 'm2 6 7 7 4-4 9 9m-7 0h7v-7',
  history: 'M3 12a9 9 0 1 1 2 6M3 5v7h6m3-5v6l4 2',
  bank: 'M2 8 12 2l10 6H2zm3 4v6m5-6v6m4-6v6m5-6v6M2 22h20',
  reload: 'M4 11a8 8 0 0 1 14-5l3 3m0-6v6h-6m5 4a8 8 0 0 1-14 5l-3-3m0 6v-6h6',
  cal: 'M3 5h18v16H3zM8 2v6m8-6v6M3 11h18M8 15h1m4 0h1m-6 3h1',
  bell: 'M4 17h16l-2-3V9a6 6 0 0 0-12 0v5zM10 21h4',
  mute: 'M3 3l18 18M6 9v5l-2 3h12M10 3a6 6 0 0 1 8 6v4M10 21h4',
  settings: 'M3 6h6m4 0h8M3 12h11m4 0h3M3 18h4m4 0h10M10 3v6m6 0v6m-7 0v6',
  back: 'M4 11 12 4l8 7v10h-6v-7h-4v7H4z',
  star: 'm12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
  expand: 'M14 4h6v6m0-6-7 7m-3 9H4v-6m0 6 7-7',
  left: 'm15 5-7 7 7 7',
  right: 'm9 5 7 7-7 7',
  more: 'm5 9 7 7 7-7',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0zm-2 5 6 6',
  add: 'M12 4v16M4 12h16',
  grid: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  list: 'M8 6h13M8 12h13M8 18h13M3 6h1m-1 6h1m-1 6h1',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM9 9a3 3 0 1 1 4 3l-1 2m0 3v.2',
  close: 'M5 5l14 14M5 19 19 5',
  check: 'm4 12 5 5L20 6',
  signal:
    'M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0zM8 7a7 7 0 0 0 0 10m8-10a7 7 0 0 1 0 10M5 4a11 11 0 0 0 0 16M19 4a11 11 0 0 1 0 16',
  export: 'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',
};
const icon = (k, w = 16) =>
  '<svg class="ico" width="' +
  w +
  '" height="' +
  w +
  '" viewBox="0 0 24 24" aria-hidden="true"><path d="' +
  iconPaths[k] +
  '"/></svg>';
const btn = (k, v, s, cl = '', title = '') =>
  '<button class="' +
  cl +
  '" data-' +
  k +
  '="' +
  esc(v) +
  '"' +
  (title ? ' title="' + esc(title) + '" aria-label="' + esc(title) + '"' : '') +
  '>' +
  s +
  '</button>';
const act = (v, s, cl = '', title = '') => btn('act', v, s, cl, title);
const tabs = (key, labels, value, cl = 'tabs') =>
  '<div class="' +
  cl +
  '">' +
  Object.entries(labels)
    .map(([v, s]) =>
      btn(
        key,
        v,
        s,
        String(value) === v ? 'active' : '',
        key === 'layout' ? { grid: '卡片视图', list: '列表视图' }[v] : '',
      ),
    )
    .join('') +
  '</div>';
const select = (key, opts, value, label) =>
  '<select id="' +
  key +
  '" aria-label="' +
  label +
  '">' +
  Object.entries(opts)
    .map(
      ([k, v]) =>
        '<option value="' + esc(k) + '" ' + (String(value) === k ? 'selected' : '') + '>' + esc(v) + '</option>',
    )
    .join('') +
  '</select>';
const search = (id, q = '', placeholder = '搜索名称 / 代码') =>
  '<label class="search">' +
  icon('search') +
  '<input type="search" id="' +
  id +
  '" value="' +
  esc(q) +
  '" placeholder="' +
  placeholder +
  '" aria-label="' +
  placeholder +
  '"></label>';
const table = (headers, rows) =>
  '<div class="scroll"><table><thead><tr>' +
  headers.map((s) => '<th>' + s + '</th>').join('') +
  '</tr></thead><tbody>' +
  rows +
  '</tbody></table>' +
  (rows ? '' : '<div class="blank">当前条件下暂无记录</div>') +
  '</div>';
const tag = (s, c = '') => '<span class="tag ' + c + '">' + s + '</span>',
  tile = (k, v, s = '') =>
    '<div>' + k + '<strong>' + v + '</strong>' + (s ? '<small>' + s + '</small>' : '') + '</div>';
const dataKey = 'travel-etf-v1:',
  get = (k, d) => {
    try {
      return JSON.parse(localStorage.getItem(dataKey + k)) ?? d;
    } catch {
      return d;
    }
  },
  save = (k, v) => {
    try {
      localStorage.setItem(dataKey + k, JSON.stringify(v));
    } catch {}
  };
const params = new URLSearchParams(location.search),
  sections = {
    home: ['盘中监测', 'pulse'],
    summary: ['量能汇总', 'bars'],
    sell: ['主动卖出', 'down'],
    logs: ['异动记录', 'history'],
    held: ['公开持仓', 'bank'],
  };
let pool = [],
  added = get('extra', []),
  catalog,
  watch = new Set(get('watch', [])),
  settings = { ...M.defaults, ...get('rules', {}) },
  sound = false;
let tab = 'home',
  period = 1,
  fund = params.get('fund') || '588080',
  pinned = params.get('date') || '',
  marker = null,
  byPrice = false,
  quote = null;
let state,
  model,
  flow,
  serial = 0,
  loading = false,
  reason = '',
  audio,
  alerted = new Set(),
  toastTimer,
  tipSlot;
let news = 'recent',
  filter = 'all',
  query = '',
  index = 'all',
  order = 'amount',
  layout = 'grid',
  logFilter = 'all',
  summaryFilter = 'all',
  scope = 'all',
  side = 'all',
  probe = '',
  range = 'all',
  sort = 'time',
  salesMode = 'sell',
  salesWatch = false,
  salesSort = 'sell',
  stacked = true,
  trendData = [],
  trendToken = 0,
  breakdown = 'fund';
const holdings = {
  510180: [91.93, null, 91.93, 90.88],
  560010: [33.09, 58.77, 91.86, 89.43],
  510330: [44.15, 44.47, 88.62, 87.62],
  159919: [47.88, 39.09, 86.97, 86.08],
  512100: [34.92, 51.51, 86.43, 87.47],
  159845: [30.11, 56.04, 86.15, 93.66],
  510050: [50.81, 35.24, 86.05, 82.71],
  159629: [30.84, 54.52, 85.36, 79.18],
  510310: [41.54, 43.34, 84.88, 81.87],
  510300: [40.14, 42.62, 82.76, 78.17],
  510500: [43.2, 31.38, 74.58, 74.77],
  159915: [36.07, 17.96, 54.03, 42.42],
  512500: [47.26, null, 47.26, 51.05],
  159922: [44.32, null, 44.32, 48.43],
  588080: [22.92, 19.03, 41.95, 35.46],
  159901: [1.24, 33.94, 35.18, 30.67],
  515800: [null, 30.48, 30.48, 27.83],
  159952: [15.43, null, 15.43, 14.19],
  588050: [11.78, null, 11.78, 8.6],
  159977: [8.94, null, 8.94, 5.75],
  510100: [5.83, null, 5.83, 5.75],
};
const match = (f, q) =>
  !q || (f.code + f.name + (f.index || '') + (f.time || '')).toLowerCase().includes(q.toLowerCase().trim());
const nameCell = (f) => '<b>' + esc(f.name) + '</b><small>' + f.code + '</small>',
  meta = (c) => model.funds.find((f) => f.code === c),
  current = () => meta(fund) || model.funds[0];
const star = (f) =>
  btn(
    'star',
    f.code,
    icon('star', 17),
    'star ' + (watch.has(f.code) ? 'active' : ''),
    (watch.has(f.code) ? '取消自选 ' : '加入自选 ') + f.name,
  );
const changeTone = (b) => tone(b.pct) || 'gold';
const sign = (b) => (b.signal === '主动砸盘' ? 'down' : b.buyer ? 'up' : 'gold');
const keys = (b) => b.code + '-' + b.slot;
const periods = () => tabs('period', { 1: '1分钟', 5: '5分钟', 15: '15分钟' }, period, 'seg');
function toast(s) {
  clearTimeout(toastTimer);
  $('toast').textContent = s;
  $('toast').hidden = false;
  toastTimer = setTimeout(() => ($('toast').hidden = true), 3000);
}
function syncURL() {
  const u = new URL(location.href);
  u.search = '';
  const stock = /^\d{6}$/.test(params.get('stock')) ? params.get('stock') : '';
  if (pinned) u.searchParams.set('date', model.date);
  if (stock) u.searchParams.set('stock', stock);
  const code = fund === '588080' && !params.get('fund') ? '' : fund;
  if (code) u.searchParams.set('fund', code);
  history.replaceState(null, '', u);
  if (parent !== window)
    parent.postMessage({ type: 'etf:context', day: pinned ? model.date : '', fund: code, stock }, location.origin);
  $('return').href = '../#monitor' + (pinned ? '/' + model.date : '') + (stock ? '?stock=' + stock : '');
}
function header() {
  $('nav').innerHTML = Object.entries(sections)
    .map(([k, [n, i]]) => btn('tab', k, icon(i, 17) + n, tab === k ? 'active' : ''))
    .join('');
  for (const id of ['status', 'picker', 'reload']) $(id).hidden = tab === 'held';
  $('day').innerHTML = state.dates
    .map((d) => '<option ' + (model.date === d ? 'selected' : '') + '>' + d + '</option>')
    .join('');
  const live = !pinned && state.live;
  const time = ((live && quote?.time) || state.time || current().last || '').slice(0, 5);
  $('status').innerHTML =
    '<i class="' +
    (live ? 'active' : '') +
    '"></i>' +
    (pinned ? '历史回看' : live ? '交易中' : state.time < '15:00' ? '分时截至' : '已收盘') +
    ' ' +
    esc(time) +
    '<small>' +
    (live ? (quote ? '秒级报价' : '分钟行情') : state.archived ? '已归档' : '行情快照') +
    '</small>';
  $('sound').innerHTML = icon(sound ? 'bell' : 'mute', 18);
  $('sound').title = sound ? '关闭声音提醒' : '开启声音提醒';
  $('sound').setAttribute('aria-label', $('sound').title);
  const weekday = '日一二三四五六'[new Date(model.date + 'T12:00:00+08:00').getUTCDay()];
  $('notice').innerHTML =
    tab === 'held'
      ? ''
      : pinned
        ? '<div class="banner history">' +
          icon('history') +
          '正在回看 ' +
          model.date +
          ' 周' +
          weekday +
          '，当日有 ' +
          (state.days.length - 1) +
          ' 个历史交易日可作比较。' +
          act('latest', '返回最新') +
          '</div>'
        : live
          ? '<div class="banner" id="tape"></div>'
          : '';
  if (tab !== 'held' && (reason || state.note))
    $('notice').innerHTML += '<div class="banner">' + esc(reason || state.note) + '</div>';
  tape();
}
function tape() {
  if (!$('tape')) return;
  const q = quote?.funds[fund],
    f = current();
  if (!q || !f.bars.length) {
    $('tape').innerHTML = icon('signal') + '分时行情更新至 ' + esc(state.time) + ' · 等待最新报价';
    return;
  }
  const base = period === 1 ? f : M.build(state.days, [f], 1, settings).funds[0];
  const next = M.slot(base.last) + 1;
  if ($('spotPrice')) $('spotPrice').innerHTML = priceText(q.price, q.prev);
  const asOf = q.at.slice(0, 5);
  if (next > 240 || (asOf !== base.last && !(asOf === '13:00' && next === 121))) {
    $('tape').innerHTML =
      icon('signal') + '最新报价 ' + esc(q.at) + ' · 分时截至 ' + esc(base.last) + ' · 等待分时对齐';
    return;
  }
  const vol = Math.max(0, q.volume - base.volume),
    amount = Math.max(0, q.amount - base.amount);
  const sample = state.days
    .slice(1)
    .map((d) => d.funds[f.code]?.points?.[next]?.[2])
    .filter(valid)
    .sort((a, b) => a - b);
  const med = sample.length === 4 ? (sample[1] + sample[2]) / 2 : sample.length === 3 ? sample[1] : 0;
  const ratio = med ? vol / med : null;
  $('tape').innerHTML =
    '<strong class="row">' +
    icon('signal') +
    '最新报价 ' +
    esc(q.at) +
    '</strong><span>本分钟 <b>' +
    hand(vol) +
    '</b></span><span>成交 <b>' +
    cash(amount) +
    '</b></span><span>倍量 <b>' +
    mult(ratio) +
    '</b></span>' +
    (ratio >= settings.multiple && amount >= settings.amount * 1e4 ? tag('放量预警', 'up') : '') +
    '<span class="push">未收柱预估，暂不计入汇总</span>';
}
function priceText(p, prev) {
  const dx = valid(p) && prev ? p - prev : null;
  return (
    '<span class="price ' +
    tone(dx) +
    '"><strong>' +
    fmt(p, 3) +
    '</strong> ' +
    (dx > 0 ? '+' : '') +
    fmt(dx, 3) +
    ' ' +
    pct(valid(dx) ? (dx / prev) * 100 : null) +
    '</span>'
  );
}
function legend(labels) {
  return labels
    .map(([k, c, t]) => '<span><i class="' + (t ? 'line' : '') + '" style="background:' + c + '"></i>' + k + '</span>')
    .join('');
}
function chart(f) {
  const biggest = f.events.slice().sort((a, b) => b.volume - a.volume)[0],
    high = Math.max(0, ...f.events.map((b) => b.multiple));
  const key = marker != null ? f.bars.find((b) => b.slot === marker) : biggest;
  return (
    '<div class="panel mainChart"><div class="between"><div class="name">' +
    btn('act', 'pick', '<h1>' + esc(f.name) + '</h1>' + icon('more'), '', '切换 ETF，当前为 ' + f.name) +
    '<span class="muted">' +
    f.code +
    '</span>' +
    star(f) +
    '</div><div class="tools">' +
    periods() +
    act('expand', icon('expand', 18), 'zoom', '放大分时图') +
    '</div></div>' +
    '<div class="spot"><div id="spotPrice">' +
    priceText(f.price, f.prev) +
    '</div><span>成交额 <b>' +
    cash(f.amount) +
    '</b></span>' +
    act('columns', '<span>异动量柱 <b>' + f.events.length + ' 根</b></span>') +
    '<span>最高倍量 <b>' +
    (high ? '<span class="up">' + mult(high) + '</span>' : '—') +
    '</b></span></div>' +
    '<div class="legend">' +
    legend([
      ['分时', '#245efb', 1],
      ['均价 ' + fmt(f.bars.at(-1)?.avg, 3), '#f6991e', 1],
      ...(byPrice
        ? [
            ['上涨', '#f13747'],
            ['下跌', '#009876'],
            ['平盘', '#8c99ae'],
          ]
        : [
            ['扫货', '#f13747'],
            ['承接', '#cf701b'],
            ['分歧', '#7e8a9b'],
            ['砸盘', '#009876'],
          ]),
    ]) +
    '<small>成交量（手）</small>' +
    tabs('paint', { kind: '按行为/主买', price: '按收盘涨跌' }, byPrice ? 'price' : 'kind', 'seg') +
    '</div>' +
    '<div class="plot" data-plot="price" aria-label="分时图与成交量"></div><div class="under">' +
    (key
      ? btn(
          'detail',
          keys(key),
          icon('pulse') +
            (marker == null ? '最大异动柱' : '选中量柱') +
            ' <b>' +
            key.time +
            '</b>　成交 <b>' +
            cash(key.amount) +
            '</b><span class="wideOnly">　成交量 <b>' +
            hand(key.volume) +
            '</b></span>　放大 ' +
            '<span class="' +
            sign(key) +
            '">' +
            mult(key.multiple) +
            '</span>' +
            icon('right'),
        )
      : '<span class="push">暂未达到异动阈值，可点击图表查看成交明细</span>') +
    '</div></div>'
  );
}
let fold = true;
function ratioLine(pct) {
  if (!valid(pct)) return '<span class="ratioLine missing" aria-label="无有效方向样本"></span>';
  return (
    '<span class="ratioLine" role="img" aria-label="主买 ' +
    fmt(pct, 1) +
    '%，主卖 ' +
    fmt(100 - pct, 1) +
    '%"><i style="width:' +
    pct +
    '%"></i></span>'
  );
}
function syncLines(syncs) {
  return [...syncs]
    .map(([time, xs]) => {
      const rises = xs.filter((b) => b.pct > 0).length;
      const hue = tone(rises - xs.filter((b) => b.pct < 0).length) || 'gold';
      return btn(
        'time',
        time,
        '<time>' +
          time +
          '</time><i class="' +
          hue +
          '"></i><span><b>' +
          xs.length +
          ' 只 ETF 同步放量</b><small>上涨 ' +
          rises +
          ' 只 · ' +
          group(xs, 'index').size +
          ' 类指数</small></span><strong class="' +
          hue +
          '">合计 ' +
          cash(sum(xs)) +
          '</strong>',
        'newsLine',
      );
    })
    .join('');
}
function waveLines() {
  const batches = fold ? model.funds.flatMap((f) => M.waves(f.events, period)) : model.events.map((b) => [b]);
  const indices = group(model.events, 'slot');
  return batches
    .sort((a, b) => b.at(-1).slot - a.at(-1).slot || sum(b) - sum(a))
    .map((xs) => {
      const b = xs.at(-1),
        multi = xs.length > 1,
        d = M.direction(xs);
      const from = multi ? xs[0].time + '–' : '';
      const strongest = xs.reduce((peak, item) => (item.amount > peak.amount ? item : peak));
      const cross = xs.some((e) => e.synchronous && indices.get(e.slot).some((t) => t.index !== b.index));
      const tags =
        (holdings[b.code] ? tag('汇金曾持宽基', 'blue') : '') +
        (cross ? tag('跨宽基同步', 'blue') : '') +
        (xs.some((x) => x.weakSupport) ? tag('弱市承接', 'gold') : '');
      const sample = valid(d.pct)
        ? (multi ? '采样 ' + d.count + '/' + xs.length + '　' : '') + '主买 <b>' + fmt(d.pct, 1) + '%</b>'
        : strongest.average > strongest.prev
          ? '均价重心上移'
          : strongest.average < strongest.prev
            ? '均价重心下移'
            : '均价持平';
      const net = valid(d.pct) ? '样本净买 ' + color(d.net, (d.net > 0 ? '+' : '') + cash(d.net)) : '均价推断';
      const label = multi ? xs.length + ' 根 · 波段' : b.synchronous ? b.sync + ' 只同步' : '';
      return btn(
        'detail',
        keys(b),
        '<span class="row"><b>' +
          esc(b.name) +
          '</b><time class="push">' +
          from +
          b.time +
          '</time>' +
          tag(strongest.signal, sign(strongest)) +
          '</span>' +
          '<span class="row">成交 <b>' +
          cash(sum(xs)) +
          '</b> ' +
          (multi ? '最高' : '放量') +
          ' <b>' +
          mult(Math.max(...xs.map((x) => x.multiple))) +
          '</b><span class="blue push">' +
          label +
          ' ›</span></span>' +
          '<span class="row"><span>' +
          sample +
          '</span>' +
          ratioLine(d.pct) +
          '<span>' +
          net +
          '</span></span>' +
          (tags ? '<span class="row">' + tags + '</span>' : ''),
        'waveLine',
      );
    })
    .join('');
}
function coreCards() {
  const box = $('funds');
  box.className = 'coreCards';
  const reps = M.leaders(model.funds, holdings);
  const minutes = period === 1 ? model.funds : M.build(state.days, reps, 1, settings, flow).funds;
  box.innerHTML =
    '<p class="fine">每个指数优先展示汇金曾持且当日成交活跃的 ETF。主买占比按已收柱中有方向样本的估算手数计算。</p>' +
    reps
      .map((f) => {
        const d = M.direction(minutes.find((x) => x.code === f.code).bars);
        const peak = Math.max(0, ...f.events.map((x) => x.multiple));
        return btn(
          'code',
          f.code,
          '<span class="between"><b>' +
            esc(f.index) +
            '</b><strong>' +
            color(f.pct) +
            '</strong></span>' +
            '<small class="between">' +
            f.code +
            ' · ' +
            esc(f.name) +
            '<span>' +
            f.last +
            '　' +
            fmt(f.price, 3) +
            '</span></small>' +
            '<span class="between"><span>主买 <b>' +
            (valid(d.pct) ? fmt(d.pct, 1) + '%' : '—') +
            '</b></span><span>异动额 <b>' +
            (f.events.length ? cash(sum(f.events)) : '0元') +
            '</b></span><span>最高 <b>' +
            (peak ? mult(peak) : '—') +
            '</b></span></span>' +
            ratioLine(d.pct) +
            '<span class="spark" data-spark="' +
            f.code +
            '"></span>',
          'panel fund benchmark' + (fund === f.code ? ' selected' : ''),
          '查看 ' + f.index + ' ' + f.name + ' ' + f.code,
        );
      })
      .join('');
}
function newsBox() {
  const all = model.events,
    buys = all.filter((b) => b.clue),
    syncs = group(
      all.filter((b) => b.synchronous),
      'time',
    );
  const rows = news === 'buy' ? buys : all;
  return (
    '<section class="panel alerts"><div class="sideHead"><h3 class="row">' +
    icon('signal', 21) +
    '异动快讯</h3>' +
    (news === 'detail' ? act('fold', '波段折叠<i class="' + (fold ? 'on' : '') + '"></i>', 'fold push') : '') +
    btn('tab', 'logs', '全部记录' + icon('right', 14)) +
    '</div><div class="newsTabs row">' +
    [
      ['recent', '最新异动 ' + all.length],
      ['buy', '买入线索 ' + buys.length],
      ['sync', '同步放量 ' + syncs.size],
      ['detail', '详细异动提醒'],
    ]
      .map(([k, n]) => btn('news', k, n, news === k ? 'active' : ''))
      .join('') +
    '</div>' +
    '<div class="news">' +
    ((news === 'sync'
      ? syncLines(syncs)
      : news === 'detail'
        ? waveLines()
        : rows
            .map((b) =>
              btn(
                'detail',
                keys(b),
                '<time>' +
                  b.time +
                  '</time><i class="' +
                  changeTone(b) +
                  '"></i><span><b>' +
                  esc(b.name) +
                  '</b><small>成交 ' +
                  cash(b.amount) +
                  (b.synchronous ? ' · ' + b.sync + ' 只同步' : '') +
                  ' · ' +
                  (b.clue ? '买入线索' : b.pct > 0 ? '放量上涨' : b.pct < 0 ? '放量下跌' : '放量平盘') +
                  '</small></span><strong class="' +
                  changeTone(b) +
                  '">' +
                  mult(b.multiple) +
                  '</strong>',
                'newsLine',
              ),
            )
            .join('')) || '<div class="blank">暂无符合条件的异动</div>') +
    '</div>' +
    act(
      'rules',
      icon('info', 14) +
        (news === 'detail' ? '按方向样本估算主买与净买，无法确认交易身份' : '量价异动仅作线索，无法确认买方身份'),
      'disclaimer',
    ) +
    '</section>'
  );
}

function home() {
  const f = current(),
    indices = Object.fromEntries([...new Set(model.funds.map((f) => f.index))].map((k) => [k, k]));
  const counts = {
    all: pool.length + added.length,
    hot: model.funds.filter((f) => f.events.length).length,
    held: Object.keys(holdings).length,
    watch: watch.size,
  };
  const tabsData = {
    all: '全部 ' + counts.all,
    hot: '有异动 ' + counts.hot,
    held: '汇金曾持 ' + counts.held,
    watch: icon('star', 14) + '自选 ' + counts.watch,
  };
  return (
    '<div class="split">' +
    chart(f) +
    newsBox() +
    '</div><div class="cardsHead' +
    (layout === 'core' ? ' coreHead' : '') +
    '"><h3>ETF 监测池</h3>' +
    tabs('filter', tabsData, filter) +
    '<div class="tools push">' +
    search('query', query) +
    select('index', { all: '全部指数', ...indices }, index, '指数分类') +
    select(
      'order',
      {
        amount: '异动成交额',
        times: '异动次数',
        multiple: '最高倍量',
        recent: '最近异动',
        total: '成交额',
        pct: '涨跌幅',
        code: '基金代码',
      },
      order,
      '排序',
    ) +
    tabs('layout', { grid: icon('grid', 17), list: icon('list', 17), core: '核心 6 宽基' }, layout, 'seg') +
    act('add', icon('add', 18), 'outline', '管理监测池') +
    '</div></div><div id="funds"></div>'
  );
}
function cards() {
  if (layout === 'core') return coreCards();
  const rows = model.funds
    .filter(
      (f) =>
        match(f, query) &&
        (index === 'all' || f.index === index) &&
        (filter === 'all' ||
          (filter === 'hot' && f.events.length) ||
          (filter === 'held' && holdings[f.code]) ||
          (filter === 'watch' && watch.has(f.code))),
    )
    .map((f) => ({
      ...f,
      high: Math.max(0, ...f.events.map((b) => b.multiple)),
      trigger: sum(f.events),
      recent: f.events.at(-1),
    }));
  const value = (f) =>
    ({
      amount: f.trigger,
      times: f.events.length,
      multiple: f.high,
      recent: f.recent?.slot || 0,
      total: f.amount,
      pct: f.pct,
      code: -Number(f.code),
    })[order];
  rows.sort((a, b) => value(b) - value(a) || b.trigger - a.trigger);
  const box = $('funds');
  box.className = layout === 'list' ? 'panel tableBox' : 'funds';
  if (!rows.length) {
    box.innerHTML = '<div class="panel blank">当前筛选没有匹配的 ETF。' + act('clear', '清除筛选') + '</div>';
    return;
  }
  if (layout === 'list') {
    box.innerHTML = table(
      ['基金名称', '跟踪指数', '最新价', '涨跌幅', '成交额', '异动成交额', '最高倍量', '异动次数', '最近异动', '自选'],
      rows
        .map(
          (f) =>
            '<tr data-code="' +
            f.code +
            '"><td>' +
            nameCell(f) +
            '</td><td>' +
            esc(f.index) +
            '</td><td>' +
            fmt(f.price, 3) +
            '</td><td>' +
            color(f.pct) +
            '</td><td>' +
            cash(f.amount) +
            '</td><td>' +
            cash(f.trigger) +
            '</td><td>' +
            mult(f.high || null) +
            '</td><td>' +
            f.events.length +
            '</td><td>' +
            (f.recent?.time || '—') +
            '</td><td>' +
            star(f) +
            '</td></tr>',
        )
        .join(''),
    );
    return;
  }
  box.innerHTML = rows
    .map(
      (f) =>
        '<article class="fund ' +
        (fund === f.code ? 'selected' : '') +
        '" tabindex="0" role="button" data-code="' +
        f.code +
        '"><div class="row">' +
        star(f) +
        '<b>' +
        esc(f.name) +
        '</b><strong class="push">' +
        color(f.pct) +
        '</strong></div><div class="between meta"><span>' +
        f.code +
        ' · ' +
        esc(f.index) +
        '</span>成交 ' +
        cash(f.amount) +
        '</div><div class="spark" data-spark="' +
        f.code +
        '"></div><div class="under"><span>异动 <b>' +
        f.events.length +
        ' 次</b></span><span>最高 <b>' +
        mult(f.high || null) +
        '</b></span><span>最近 <b>' +
        (f.recent?.time || '—') +
        '</b></span></div></article>',
    )
    .join('');
}
const rangeSelect = () =>
  select(
    'range',
    { all: '全天', am: '上午', pm: '下午', open: '早盘 30 分钟', close: '尾盘 30 分钟' },
    range,
    '时间段',
  );
const inRange = (b) =>
  range === 'all' ||
  (range === 'am' && b.slot <= 120) ||
  (range === 'pm' && b.slot > 120) ||
  (range === 'open' && b.slot <= 30) ||
  (range === 'close' && b.slot > 210);
const qualify = (b, k) =>
  k === 'all' ||
  (k === 'buy' && b.clue) ||
  (k === 'sync' && b.synchronous) ||
  (k === 'streak' && b.streak > 1) ||
  (k === 'watch' && watch.has(b.code));
const selectedFund = (f) =>
  match(f, probe) &&
  (scope === 'all' ||
    (scope === 'held' && holdings[f.code]) ||
    (scope === 'watch' && watch.has(f.code)) ||
    scope === f.index);
function filterEvents(data = model) {
  if (tab === 'logs') return data.events.filter((b) => match(b, probe) && qualify(b, logFilter) && inRange(b));
  return data.events.filter(
    (b) => selectedFund(b) && inRange(b) && qualify(b, summaryFilter) && (side === 'all' || b.signal === side),
  );
}
const seriesLegend = legend([
  ['扫货及承接', '#f13747'],
  ['主动砸盘', '#009876'],
  ['放量分歧', '#d88402'],
]);
function stats(rows) {
  const byTime = [...group(rows, 'time').values()];
  return {
    n: byTime.length,
    sync: byTime.filter((a) => a.some((b) => b.synchronous)).length,
    funds: group(rows, 'code').size,
    amount: sum(rows),
    peak: byTime.slice().sort((a, b) => sum(b) - sum(a))[0],
    wide: byTime.slice().sort((a, b) => b.length - a.length)[0],
  };
}
const peakButton = (arr, name, wide = false) =>
  arr
    ? btn(
        'time',
        arr[0].time,
        name + ' <b>' + arr[0].time + '</b> ' + (wide ? arr.length + ' 只' : cash(sum(arr))) + icon('right', 12),
      )
    : '';
function summary() {
  const rows = filterEvents(),
    all = model.funds.filter(selectedFund),
    tot = sum(all.flatMap((f) => f.bars.filter(inRange))),
    st = stats(rows),
    buy = rows.filter((b) => b.clue);
  const identities = {
    all: '全监测池',
    held: '汇金曾持',
    watch: '仅自选',
    ...Object.fromEntries([...new Set(model.funds.map((f) => f.index))].map((k) => [k, k])),
  };
  const ranks = [...group(rows, 'index')].sort((a, b) => sum(b[1]) - sum(a[1]));
  const key = { fund: 'code', index: 'index', time: 'time' }[breakdown];
  const body = [...group(rows, key)]
    .sort((a, b) => sum(b[1]) - sum(a[1]))
    .map(
      ([k, list]) =>
        '<tr data-group="' +
        esc(k) +
        '"><td>' +
        (breakdown === 'fund' ? nameCell(list[0]) : esc(k)) +
        '</td><td>' +
        cash(sum(list)) +
        '</td><td>' +
        cash(sum(list.filter((b) => b.clue))) +
        '</td><td>' +
        list.length +
        '</td><td>' +
        mult(Math.max(...list.map((b) => b.multiple))) +
        '</td><td>' +
        cash(sum(list.filter((b) => b.signal === '主动砸盘'))) +
        '</td><td>' +
        fmt((sum(list) / st.amount) * 100, 1) +
        '%</td></tr>',
    )
    .join('');
  return (
    '<div class="intro"><div class="row"><h2>异动量能汇总</h2>' +
    act('rules', icon('info') + '计算口径', 'small') +
    '</div><div class="tools">' +
    periods() +
    rangeSelect() +
    '</div></div><div class="filters row"><div class="tools">' +
    tabs('summary', { all: '全部异动', buy: '买入线索', sync: '同步放量' }, summaryFilter) +
    select(
      'side',
      { all: '按行为', 主动扫货: '主动扫货', 托底承接: '托底承接', 主动砸盘: '主动砸盘', 放量分歧: '放量分歧' },
      side,
      '按行为',
    ) +
    '</div><div class="tools">' +
    search('probe', probe, '名称 / 代码') +
    select('scope', identities, scope, '范围') +
    act('clear', icon('reload'), 'muted', '重置筛选') +
    '</div></div>' +
    '<div class="metrics panel">' +
    tile(
      '异动成交额',
      '<span class="blue">' + cash(st.amount) + '</span>',
      '<span id="compare">同期对比计算中…</span>',
    ) +
    tile(
      '买入线索成交额',
      cash(sum(buy)),
      buy.length + ' 根 · 占异动 ' + (st.amount ? fmt((100 * sum(buy)) / st.amount, 1) + '%' : '—'),
    ) +
    tile(
      '触发异动的 ETF',
      st.funds + ' <span class="muted">/ ' + all.length + ' 只</span>',
      rows.length + ' 根 · ' + st.n + ' 个时刻',
    ) +
    '</div>' +
    '<div class="row fine">' +
    icon('pulse') +
    model.date +
    ' · 截至 ' +
    esc(state.time.slice(0, 5)) +
    ' · ' +
    st.sync +
    ' 个同步时段<div class="separator"></div>占区间成交额 ' +
    (tot ? fmt((st.amount / tot) * 100) + '%' : '—') +
    '<span class="push">线索金额已包含在异动成交额中，无法确认买方身份。</span></div>' +
    '<div class="split summary"><section class="panel"><h3 class="row">' +
    icon('pulse') +
    '分时异动成交额</h3><div class="legend">' +
    seriesLegend +
    legend([['累计', '#245efb', 1]]) +
    '<small class="push">元</small></div><div class="plot" data-plot="summary"></div><div class="under">' +
    peakButton(st.peak, '峰值') +
    peakButton(st.wide, '覆盖最广', true) +
    '</div></section>' +
    '<section class="panel"><div class="sideHead"><h3 class="row">' +
    icon('bars') +
    '指数贡献</h3>' +
    act('indices', '查看全部' + icon('right', 12)) +
    '</div><div class="rank">' +
    ranks
      .map(([k, ls], i) =>
        btn(
          'rank',
          k,
          '<span class="rankNo">' +
            (i + 1) +
            '</span><div><div class="row"><b>' +
            esc(k) +
            '</b><b class="push">' +
            cash(sum(ls)) +
            '</b><small>' +
            fmt((sum(ls) / st.amount) * 100, 1) +
            '%</small></div><div class="track"><i style="width:' +
            (sum(ls) / st.amount) * 100 +
            '%"></i></div></div>',
        ),
      )
      .join('') +
    '</div><div class="under">当前范围合计<b class="push">' +
    cash(st.amount) +
    '</b></div></section></div>' +
    '<section class="panel trend"><div class="between"><h3 class="row">' +
    icon('cal') +
    '每日异动成交额</h3>' +
    '<div class="row">' +
    tabs('stack', { parts: '堆叠分方向', total: '总额' }, stacked ? 'parts' : 'total', 'seg') +
    '<div class="turnDays">' +
    act('older', icon('left', 14), '', '较早交易日') +
    act('newest', '最新') +
    act('newer', icon('right', 14), '', '较新交易日') +
    '</div></div></div><div class="fine row"><span id="daySpan"></span><span class="push">' +
    period +
    ' 分钟柱 · 单柱 ≥ ' +
    settings.amount +
    ' 万元 · 放量 ≥ ' +
    settings.multiple +
    ' 倍</span></div><div class="plot" data-plot="days"></div></section>' +
    '<section class="panel space tableBox"><div class="panelHead"><h3>量能明细</h3>' +
    tabs('breakdown', { fund: '按 ETF', index: '按指数', time: '按时刻' }, breakdown, 'seg') +
    act('csv', icon('export') + '导出 CSV', 'outline') +
    '</div>' +
    table(['分类', '异动成交额', '买入线索', '量柱', '最高倍量', '主动砸盘', '金额占比'], body) +
    '</section>'
  );
}
function logs() {
  const all = stats(model.events),
    rows = filterEvents(),
    s = stats(rows);
  if (sort !== 'time') rows.sort((a, b) => b[sort] - a[sort]);
  return (
    '<div class="intro"><div><h2>异动记录</h2><p>' +
    model.date +
    ' · 覆盖 ' +
    model.funds.length +
    ' 只 ETF，' +
    all.funds +
    ' 只触发异动，共 ' +
    all.sync +
    ' 个同步时段。</p></div><div class="tools">' +
    periods() +
    act('csv', icon('export') + '导出 CSV', 'outline') +
    '</div></div>' +
    '<div class="panel tableBox"><div class="panelHead">' +
    tabs('logs', { all: '全部', buy: '买入线索', sync: '同步放量', streak: '连续异动', watch: '自选' }, logFilter) +
    '<div class="tools">' +
    search('probe', probe, '名称 / 代码 / 时分') +
    rangeSelect() +
    select('sort', { time: '时间优先', amount: '成交额优先', multiple: '倍量优先', sync: '同步优先' }, sort, '排序') +
    '</div></div>' +
    '<div class="recGraph"><div class="row"><h4 class="row">' +
    icon('bars') +
    '异动成交额</h4><div class="legend">' +
    seriesLegend +
    '</div><div class="push tools">' +
    peakButton(s.peak, '金额最高') +
    peakButton(s.wide, '数量最多', true) +
    '</div></div><div class="plot" data-plot="logs"></div><div class="small">按筛选结果合计，点击量柱可查看当时上榜的 ETF</div></div>' +
    table(
      [
        '时间',
        '基金名称',
        '量价信号',
        '柱内涨跌',
        '成交量',
        '同期中位',
        '放量倍数',
        '单柱成交额',
        '连续异动',
        '同步放量',
      ],
      rows
        .map(
          (b) =>
            '<tr data-detail="' +
            keys(b) +
            '"><td>' +
            b.time +
            '</td><td style="text-align:left">' +
            nameCell(b) +
            '</td><td>' +
            tag(b.signal + (b.clue ? ' · 买入线索' : ''), sign(b)) +
            '</td><td>' +
            color(b.pct) +
            '</td><td>' +
            hand(b.volume) +
            '</td><td>' +
            hand(b.base) +
            '</td><td><b>' +
            mult(b.multiple) +
            '</b></td><td>' +
            cash(b.amount) +
            '</td><td>' +
            (b.streak > 1 ? b.streak + ' 根' : '—') +
            '</td><td>' +
            (b.synchronous ? '<span class="blue">' + b.sync + ' 只</span>' : '—') +
            '</td></tr>',
        )
        .join(''),
    ) +
    '</div>'
  );
}
function held() {
  const body = Object.entries(holdings)
    .map(([code, values]) => ({ ...meta(code), values }))
    .filter((f) => f.code && match(f, probe))
    .sort((a, b) => b.values[2] - a.values[2])
    .map(
      (f) =>
        '<tr data-code="' +
        f.code +
        '"><td>' +
        nameCell(f) +
        '</td><td>' +
        esc(f.index) +
        '</td>' +
        f.values
          .map(
            (v, i) =>
              '<td>' + (i === 2 ? '<b>' : '') + (valid(v) ? fmt(v) + '%' : '—') + (i === 2 ? '</b>' : '') + '</td>',
          )
          .join('') +
        '<td class="blue">查看量柱</td></tr>',
    )
    .join('');
  const note = (i, t, p, url, s) =>
    '<section class="panel"><h4 class="row">' +
    icon(i, 18) +
    t +
    '</h4><p>' +
    p +
    '</p><a href="' +
    url +
    '" target="_blank" rel="noopener">' +
    s +
    ' ↗</a></section>';
  return (
    '<div class="intro"><div><h2>公开持仓</h2><p>对照 2025 年基金年报披露的中央汇金直接持仓和盘中异动。</p></div></div><div class="holdNotes">' +
    note(
      'bank',
      '公开增持公告',
      '中央汇金曾在 2023 年 10 月、2024 年 2 月和 2025 年 4 月披露买入或增持 ETF。公告未逐笔列明成交时间和基金代码。',
      'https://www2.xinhuanet.com/money/20250408/534f5e40067d499492e351867f3d0cd0/c.html',
      '查看公开报道',
    ) +
    note(
      'bars',
      '科创50ETF易方达',
      '2025 年末，汇金投资和汇金资管分别持有 22.92% 和 19.03%，合计 41.95%。年报持仓无法确认盘中交易者身份。',
      'https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-03-31/588080_20260331_9RCR.pdf#page=64',
      '查看年报第 64 页',
    ) +
    note(
      'cal',
      '数据口径',
      '只统计前十名持有人中两家汇金主体以自身名义直接持有的份额，不包含委托计划和其他机构。',
      'https://etf.sse.com.cn/fund/quertion/',
      '查看 ETF 交易规则',
    ) +
    '</div><div class="panel tableBox"><div class="panelHead"><h3>年报具名持仓　<small>21 只</small></h3>' +
    search('probe', probe) +
    '</div>' +
    table(['基金名称', '跟踪类别', '汇金投资', '汇金资管', '2025 年末合计', '2025 年中合计', '查看'], body) +
    '<p class="fine" style="padding:14px 22px">— 表示该期没有查到对应具名披露，无法推定为零。份额占比还受基金总份额变化影响。</p></div>'
  );
}
function sales() {
  const daily = quote?.date === model.date ? quote.funds : {};
  const rows = model.funds
    .filter((f) => match(f, probe) && (!salesWatch || watch.has(f.code)))
    .flatMap((f) => {
      const q = daily[f.code] || flow?.funds?.[f.code];
      if (!q || !valid(q.buy) || !valid(q.sell)) return [];
      const gross = q.sell + q.buy + (q.unknown || 0);
      return [{ code: f.code, name: f.name, ...q, net: q.sell - q.buy, ratio: gross ? (q.sell / gross) * 100 : 0 }];
    })
    .sort((a, b) => b[salesSort] - a[salesSort]);
  const ids = new Set(rows.map((r) => r.code));
  const events = (period === 1 ? model : M.build(state.days, activePool(), 1, settings, flow)).events.filter(
    (b) => ids.has(b.code) && valid(b.sell) && b.sell / (b.sell + b.buy + (b.unknown || 0)) > 0.5,
  );
  const sell = sum(rows, 'sell'),
    buy = sum(rows, 'buy'),
    unknown = sum(rows, 'unknown'),
    total = sell + buy + unknown;
  const time =
    rows
      .map((r) => r.at)
      .filter(Boolean)
      .sort()
      .at(-1) || '—';
  const cashY = (v) => (valid(v) ? cash(v) + '元' : '—');
  const rowData = rows
    .map(
      (f) =>
        '<tr data-sale="' +
        f.code +
        '"><td>' +
        nameCell(f) +
        '</td><td><b class="down">' +
        cashY(f.sell) +
        '</b></td><td>' +
        fmt(f.ratio, 1) +
        '%<div class="splitBar"><i style="width:' +
        f.ratio +
        '%"></i></div></td><td><b>' +
        color(-f.net, cashY(f.net)) +
        '</b></td><td>' +
        cashY(f.unknown) +
        '</td><td><b>' +
        cashY(f.buy) +
        '</b></td><td>' +
        esc(f.at) +
        '　›</td></tr>',
    )
    .join('');
  return (
    '<section class="panel sales"><div class="between"><div class="row"><h3 class="row">' +
    icon('down', 20) +
    '主动卖出</h3>' +
    tag('金额估算', 'down') +
    '</div><span class="small">' +
    model.date +
    ' · 最新 ' +
    time +
    ' · 覆盖 ' +
    rows.length +
    '/' +
    model.funds.length +
    ' 只</span></div>' +
    '<div class="metrics">' +
    tile(
      '当日累计卖出额',
      '<span class="down">' + (rows.length ? cashY(sell) : '—') + '</span>',
      '主动买入额 ' + (rows.length ? cashY(buy) : '—'),
    ) +
    tile(
      '卖出占比',
      total ? fmt((100 * sell) / total, 1) + '%' : '—',
      '未分类 ' + (rows.length ? cashY(unknown) : '—'),
    ) +
    tile('当日净卖出额', rows.length ? color(buy - sell, cashY(sell - buy)) : '—', '卖出额减买入额，负值为净买入') +
    tile('卖出异动', rows.length ? events.length + ' 次' : '—', group(events, 'code').size + ' 只 ETF 触发') +
    '</div><div class="under">' +
    icon('info') +
    '按内外盘手数比例和同期成交额估算。未分类金额计入总额，分钟采样可能缺失或错位。汇总随筛选变化。</div></section>' +
    '<section class="panel tableBox"><div class="panelHead">' +
    tabs('sales', { sell: '卖出排行', events: '卖出异动 ' + events.length }, salesMode, 'seg') +
    '<div class="tools">' +
    search('probe', probe) +
    act('only', salesWatch ? '✓ 仅自选' : '仅自选', 'outline ' + (salesWatch ? 'blue' : '')) +
    select(
      'salesSort',
      { sell: '累计卖出额 ↓', net: '净卖出额 ↓', ratio: '卖出占比 ↓', buy: '买入额 ↓' },
      salesSort,
      '排序',
    ) +
    '</div></div>' +
    (!flow && !Object.keys(daily).length
      ? '<div class="blank">该交易日暂无可核实的主动方向样本。</div>'
      : salesMode === 'sell'
        ? table(
            ['ETF · 点击查看分钟明细', '累计卖出额', '卖出占比', '净卖出额', '未分类', '累计买入额', '更新时间'],
            rowData,
          )
        : table(
            ['ETF', '时间', '卖出额', '卖出占比', '单柱成交额', '放量倍数'],
            events
              .map(
                (b) =>
                  '<tr data-sellbar="' +
                  keys(b) +
                  '"><td>' +
                  nameCell(b) +
                  '</td><td>' +
                  b.time +
                  '</td><td class="down">' +
                  cashY(b.sell) +
                  '</td><td>' +
                  fmt((100 * b.sell) / (b.buy + b.sell + (b.unknown || 0)), 1) +
                  '%</td><td>' +
                  cashY(b.amount) +
                  '</td><td>' +
                  mult(b.multiple) +
                  '</td></tr>',
              )
              .join(''),
          )) +
    '</section>'
  );
}
function modal(title, body, footer = '', cl = '') {
  const d = $('dialog');
  d.className = cl;
  d.innerHTML =
    '<div class="panelHead"><h3 id="modalTitle">' +
    esc(title) +
    '</h3>' +
    act('close', icon('close', 20), 'muted', '关闭') +
    '</div><div class="modalBody">' +
    body +
    '</div>' +
    (footer ? '<div class="actions">' + footer + '</div>' : '');
  if (!d.open) d.showModal();
  $('tip').hidden = true;
}
function settingsDialog(s = settings) {
  const labels = {
    multiple: ['最低放量倍数', 1.5, 100, '倍'],
    amount: ['单柱最低成交额', 100, 100000, '万元'],
    sync: ['同步放量门槛', 2, 10, '只'],
    sweep: ['主动扫货主买下限', 50, 100, '%'],
    dump: ['主动砸盘主买上限', 0, 50, '%'],
    support: ['托底承接最低成交额', 100, 100000, '万元'],
    fair: ['承接收盘价 / 单柱均价下限', 90, 105, '%'],
    weak: ['弱势逆势承接涨跌幅界限', -100, 0, '%'],
  };
  modal(
    '监测设置',
    '<p>成交量和成交额同时达标才标记异动。设置保存在本机，应用后立即重新计算。</p>' +
      Object.entries(labels)
        .map(
          ([k, [n, min, max, u]]) =>
            '<label class="setting row"><span><b>' +
            n +
            '</b><br><small>范围 ' +
            min +
            ' – ' +
            max +
            ' ' +
            u +
            '</small></span><input required class="push" type="number" step="' +
            (k === 'sync' ? 1 : 'any') +
            '" min="' +
            min +
            '" max="' +
            max +
            '" data-setting="' +
            k +
            '" value="' +
            s[k] +
            '"><span class="sub">' +
            u +
            '</span></label>',
        )
        .join('') +
      '<br>' +
      act('rules', '查看判定规则', 'blue'),
    act('defaults', icon('reload') + '恢复默认', 'sub') + act('apply', icon('check') + '应用设置', 'primary'),
    'narrow',
  );
}
function rules() {
  modal(
    '信号说明',
    '<h4>异动阈值</h4><p>单柱成交量除以最近 4 个交易日同期中位数，至少需 3 个有效样本。当前门槛为 ' +
      settings.multiple +
      ' 倍且成交不低于 ' +
      settings.amount +
      ' 万元。开盘和收盘集合竞价不计入。5、15 分钟分段在午休处断开，最后一段在 14:57 前结束。</p>' +
      '<h4>买入线索与同步放量</h4><p>同刻有 ' +
      settings.sync +
      ' 只及以上 ETF 异动，计入同步放量。主动扫货或托底承接同时达到该只数，或单柱达 10 倍及 1 亿元，将标记为买入线索。</p>' +
      '<h4>历史范围</h4><p>较早日期只有日汇总。默认日柱来自 <a href="https://etfwatch.vip.cpolar.cn/" target="_blank" rel="noopener">ETF 监测的公开汇总</a>，2026 年 12 月 14 日及以前按可比范围回算。修改筛选或阈值后，仅在分时样本足够的日期重算。</p><h4>行为与方向</h4><p>已分类成交中主买达到 ' +
      settings.sweep +
      '% 判断为扫货，不超过 ' +
      settings.dump +
      '% 且均价下移判断为砸盘。日内未上涨、成交至少 ' +
      settings.support +
      ' 万元且处于承接区间，收盘价达到柱均价的 ' +
      settings.fair +
      '% 时优先判定承接。缺少主买样本时按单柱均价和收价相对前价的位置推断。量价信号无法辨认具体买方。</p>' +
      '<h4>实际数据范围</h4><p>腾讯公开行情，盘中打开页面轮询最新报价和已完成分时，网络异常时保留已核验的记录。卖出额按内外盘手数和同期成交均价估算，净卖出为卖出减买入。分钟明细来自有限采样，可能缺失或错位，不能替代日累计。日档由云端采集，自选和监测设置仅保存在浏览器中。</p>',
    act('settings', '监测设置', 'blue') + act('close', '知道了', 'primary'),
  );
}
function saleDetail(code) {
  const f = meta(code),
    q = flow?.funds[code];
  modal(
    '主动卖出 · ' + f.name,
    '<p>' +
      model.date +
      '　' +
      code +
      '　仅列有采样的分钟。分钟之和不代表日累计。</p>' +
      table(
        ['时间', '估算卖出', '卖出占比', '估算买入', '未分类'],
        (q?.points || [])
          .slice()
          .reverse()
          .map(
            ([t, b, s, u]) =>
              '<tr><td>' +
              esc(t.slice(0, 2) + ':' + t.slice(2)) +
              '</td><td class="down">' +
              cash(s) +
              '</td><td>' +
              fmt((s / (b + s + u)) * 100, 1) +
              '%</td><td class="up">' +
              cash(b) +
              '</td><td>' +
              cash(u) +
              '</td></tr>',
          )
          .join(''),
      ),
    btn('code', code, '查看分时图', 'blue') + act('close', '关闭', 'primary'),
  );
}
function detail(code, slot) {
  const f = meta(code),
    b = f?.bars.find((x) => x.slot === slot);
  if (!b) return;
  fund = code;
  marker = slot;
  syncURL();
  const batch = M.waves(f.events, period).find((xs) => xs.includes(b)) || [],
    same = model.events.filter((v) => v.slot === slot);
  const sampled = batch.filter((x) => !x.fallback);
  const net = sampled.reduce((s, e) => s + e.buy - e.sell, 0);
  const h = holdings[code],
    pctBuy = valid(b.buyPct);
  const line = (a, c, d, v) =>
    '<div class="between fine"><span>' + a + ' <b>' + c + '</b></span><span>' + d + ' <b>' + v + '</b></span></div>';
  modal(
    '量柱明细',
    '<div class="between"><h3>' +
      nameCell(f) +
      '</h3>' +
      tag(b.alert ? b.signal : '普通量柱', b.alert ? sign(b) : '') +
      '</div><span class="small">' +
      model.date +
      '　' +
      (b.start !== b.time ? b.start + '–' : '') +
      b.time +
      ' · ' +
      period +
      ' 分钟柱</span>' +
      '<div class="metrics">' +
      tile('单柱成交额', cash(b.amount)) +
      tile('放量倍数', mult(b.multiple)) +
      tile('收盘价涨跌', color(b.pct)) +
      '</div>' +
      line('单柱均价', fmt(b.average, 5), '收盘价', fmt(b.price, 3)) +
      line('主买占比', pctBuy ? fmt(b.buyPct, 1) + '%' : '—', '主卖占比', pctBuy ? fmt(100 - b.buyPct, 1) + '%' : '—') +
      line('主动买入估算', cash(b.buy), '主动卖出估算', cash(b.sell)) +
      (b.fallback ? '<p class="small">缺少本柱的有效方向采样，行为按均价和收盘价推断。</p>' : '') +
      (batch.length > 1
        ? '<div class="pulse"><b>脉冲波段</b> ' +
          batch[0].time +
          '–' +
          batch.at(-1).time +
          ' · ' +
          batch.length +
          ' 根　合计 <b>' +
          cash(sum(batch)) +
          '</b>　方向样本 ' +
          sampled.length +
          ' 根 · 样本净买 ' +
          (sampled.length ? color(net, cash(net)) : '—') +
          '<div class="row">' +
          batch.map((x) => btn('detail', keys(x), x.time, x === b ? 'active' : '')).join('') +
          '</div></div>'
        : '') +
      line('单柱成交量', hand(b.volume), '同期中位数（' + b.count + ' 日）', hand(b.base)) +
      line('日内涨跌', color(b.dailyPct), '昨收', fmt(f.prev, 3)) +
      line('上一柱收盘价', fmt(b.prev, 3), '主买卖净额', pctBuy ? color(b.buy - b.sell, cash(b.buy - b.sell)) : '—') +
      '<div class="info"><b>判定依据</b><br>' +
      (b.weakSupport ? '日内跌幅达到弱市承接门槛。' : '') +
      (b.clue ? '触发买入线索。' : '') +
      (b.alert ? '达到当前成交额和倍量门槛。' : '未满足异动条件或处于集合竞价。') +
      (b.streak > 1 ? '连续 ' + b.streak + ' 根异动。' : '') +
      '当前门槛 ' +
      settings.multiple +
      ' 倍、' +
      settings.amount +
      ' 万元。' +
      (h ? '2025 年报汇金具名持仓合计 ' + fmt(h[2]) + '%。' : '') +
      '无法从成交额确认交易主体。</div>' +
      '<h4>同一时刻的异动　<small>' +
      same.length +
      ' 只 · 合计 ' +
      cash(sum(same)) +
      '</small></h4>' +
      same
        .map((x) =>
          btn(
            'detail',
            keys(x),
            esc(x.name) +
              '<b class="push ' +
              sign(x) +
              '">' +
              cash(x.amount) +
              '　' +
              mult(x.multiple) +
              '</b>' +
              icon('right'),
            'choice',
          ),
        )
        .join(''),
    '<a target="_blank" rel="noopener" href="https://gu.qq.com/' +
      (code[0] === '5' ? 'sh' : 'sz') +
      code +
      '">查看行情 ↗</a>' +
      act('locate', icon('bars') + '定位到分时图', 'primary'),
  );
  if (tab === 'home') homeUpdate();
}
function eventList(title, rows) {
  modal(
    title,
    rows.length
      ? rows
          .map((b) =>
            btn(
              'detail',
              keys(b),
              '<small>' +
                b.time +
                '</small>' +
                esc(b.name) +
                '<b class="push ' +
                sign(b) +
                '">' +
                cash(b.amount) +
                '　' +
                mult(b.multiple) +
                '</b>' +
                icon('right'),
              'choice',
            ),
          )
          .join('')
      : '<p>暂无对应量柱。</p>',
  );
}
function pickRows(add, q) {
  const list = add ? (q.trim() ? catalog.map(([code, name]) => ({ code, name })) : [...added, ...pool]) : model.funds;
  const rows = list.filter((x) => match(x, q));
  $('choices').innerHTML =
    rows
      .slice(0, 120)
      .map((f) => {
        const custom = added.some((v) => v.code === f.code),
          included = pool.some((v) => v.code === f.code);
        const key = add ? (custom ? 'remove' : included ? 'code' : 'include') : 'code';
        return btn(
          key,
          f.code,
          esc(f.name) +
            '<small>' +
            f.code +
            '</small><span class="push">' +
            (add ? (custom ? '移除' : included ? '默认监测' : '＋ 添加') : esc(f.index)) +
            '</span>',
          'choice ' + (fund === f.code ? 'selected' : ''),
        );
      })
      .join('') || '<div class="blank">未找到匹配的基金</div>';
}
async function picker(add = false) {
  if (add && !catalog) catalog = await fetch('catalog.json').then((r) => r.json());
  modal(
    add ? '管理监测池' : '切换 ETF',
    search(add ? 'catalog' : 'find') +
      (add
        ? '<p class="small">按名称或代码查找。手动添加的基金仅在当前浏览器更新，历史行情以可获得的分时为准。</p>'
        : '') +
      '<div id="choices"></div>',
    '',
    'narrow',
  );
  pickRows(add, '');
  $(add ? 'catalog' : 'find').focus();
}
function download() {
  const rows = filterEvents();
  if (!rows.length) return toast('没有符合条件的记录');
  const lines = [
    [
      '日期',
      '周期（分钟）',
      '结束时间',
      '基金名称',
      '代码',
      '信号',
      '成交量（手）',
      '同期中位（手）',
      '放量倍数',
      '单柱成交额（元）',
      '同步数',
      '连续根数',
      '买入线索',
      '主买占比%',
      '方向依据',
    ],
    ...rows.map((b) => [
      model.date,
      period,
      b.time,
      b.name,
      b.code,
      b.signal,
      b.volume,
      b.base,
      fmt(b.multiple, 3),
      fmt(b.amount),
      b.sync,
      b.streak,
      b.clue ? '是' : '否',
      fmt(b.buyPct),
      b.fallback ? '量价推断' : '采样',
    ]),
  ];
  const csv = lines
    .map((r) =>
      r
        .map(
          (x) =>
            '"' +
            String(x)
              .replace(/^[=+@-]/, "'$&")
              .replaceAll('"', '""') +
            '"',
        )
        .join(','),
    )
    .join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }));
  a.download = 'ETF异动-' + model.date + '-' + period + '分钟.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function activePool() {
  return [...pool, ...added];
}
function paint() {
  if (!model) return;
  for (const el of $$('[data-plot]')) {
    const type = el.dataset.plot;
    if (type === 'price') Charts.price(el, current(), period, byPrice, false, marker);
    else if (type === 'days') {
      if (trendData.length) showTrend();
    } else Charts.series(el, filterEvents(), type === 'summary');
  }
  for (const el of $$('[data-spark]')) Charts.price(el, meta(el.dataset.spark), period, byPrice, true);
}
let dailyArchive,
  trendAll = [],
  trendEnd = 0;
function showTrend(move) {
  const el = document.querySelector('[data-plot=days]');
  if (!el || !trendAll.length) return;
  const span = Math.max(4, Math.min(16, Math.floor((el.clientWidth - 55) / 65)));
  if (move === 'newest') trendEnd = trendAll.length;
  if (move === 'older') trendEnd -= span;
  if (move === 'newer') trendEnd += span;
  trendEnd = Math.min(trendAll.length, Math.max(span, trendEnd));
  trendData = trendAll.slice(Math.max(0, trendEnd - span), trendEnd);
  document.querySelector('[data-act=older]').disabled = trendEnd <= span;
  document.querySelector('[data-act=newer]').disabled = trendEnd === trendAll.length;
  Charts.days(el, trendData, stacked, model.date);
}
async function trend() {
  const token = ++trendToken;
  trendData = [];
  trendAll = [];
  const defaultScope =
    scope === 'all' &&
    range === 'all' &&
    summaryFilter === 'all' &&
    side === 'all' &&
    !probe &&
    !added.length &&
    Object.keys(M.defaults).every((k) => settings[k] === M.defaults[k]);
  // The public historical series contains daily totals, not the underlying tape.
  // Never apply custom thresholds or filters to pre-aggregated history.
  if (defaultScope && !dailyArchive) {
    try {
      dailyArchive = await fetch('daily.json').then((r) => r.json());
    } catch {}
  }
  if (token !== trendToken || tab !== 'summary') return;
  const saved = (defaultScope && dailyArchive?.[period === 1 ? 'rows' : 'rows' + period]) || [];
  const data = new Map(saved.map((r) => [r.date, r]));
  const calendar = state.calendar,
    prior = calendar[calendar.indexOf(model.date) + 1];
  const cutoff = state.days[0].closedUntil,
    partial = cutoff < 240;
  const needed = calendar.filter(
    (d, i) => state.dates.includes(d) && (!data.has(d) || d === model.date || (d === prior && partial)),
  );
  let compare;
  for (const d of needed) {
    if (tab !== 'summary' || token !== trendToken) return;
    const i = calendar.indexOf(d);
    const hist =
      d === model.date
        ? state.days
        : (await Promise.all(calendar.slice(i, i + 5).map((v) => A.day(v).catch(() => null)))).filter(Boolean);
    if (hist.length < 4 || hist[0]?.date !== d) continue;
    const result = d === model.date ? model : M.build(hist, activePool(), period, settings, await historicFlow(d));
    const records = filterEvents(result);
    if (d === prior && partial) compare = sum(records.filter((b) => b.slot <= cutoff));
    data.set(d, {
      date: d,
      total: sum(records),
      parts: [
        sum(records.filter((b) => b.buyer)),
        sum(records.filter((b) => b.signal === '主动砸盘')),
        sum(records.filter((b) => !b.buyer && b.signal !== '主动砸盘')),
      ],
    });
  }
  if (tab !== 'summary' || token !== trendToken) return;
  trendAll = [...data.values()].sort((a, b) => a.date.localeCompare(b.date));
  const prev = partial ? compare : data.get(prior)?.total;
  $('compare').innerHTML =
    prev && state.days.length >= 4
      ? '较 ' + prior.slice(5) + ' 同期　' + color((sum(filterEvents()) / prev - 1) * 100)
      : '暂无可比前日';
  $('daySpan').textContent = trendAll.length
    ? trendAll[0].date + ' 至 ' + trendAll.at(-1).date + ' · ' + trendAll.length + ' 个交易日'
    : '可比日期不足';
  trendEnd = trendAll.length;
  const i = trendAll.findIndex((d) => d.date === model.date);
  if (i >= 0 && i < trendAll.length - 4) trendEnd = i + 5;
  showTrend();
}
const flowCache = new Map();
async function historicFlow(date) {
  if (flowCache.has(date)) return flowCache.get(date);
  try {
    if (!flowCache.has('dates')) flowCache.set('dates', (await fetch('flows/index.json').then((r) => r.json())).days);
    if (!flowCache.get('dates').includes(date)) return null;
    const buf = new Uint8Array(await fetch('flows/' + date + '.json.gz').then((r) => r.arrayBuffer()));
    const doc =
      buf[0] === 31
        ? await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).json()
        : JSON.parse(new TextDecoder().decode(buf));
    flowCache.set(date, doc);
    return doc;
  } catch {
    return null;
  }
}
function homeUpdate() {
  const old = document.querySelector('.news')?.scrollTop || 0;
  $('view').innerHTML = home();
  cards();
  paint();
  document.querySelector('.news').scrollTop = old;
  tape();
}
function render() {
  if (!model) return;
  $('tip').hidden = true;
  header();
  syncURL();
  trendToken++;
  if (tab === 'home') homeUpdate();
  else {
    $('view').innerHTML = { held, sell: sales, logs, summary }[tab]();
    if (tab === 'summary')
      trend().catch(() => {
        if ($('compare')) $('compare').textContent = '同期数据暂不可用';
      });
    paint();
  }
}
function beep() {
  if (!audio || !sound) return;
  const tone = audio.createOscillator(),
    vol = audio.createGain(),
    t = audio.currentTime;
  tone.frequency.value = 760;
  vol.gain.setValueAtTime(0.055, t);
  vol.gain.exponentialRampToValueAtTime(0.0001, t + 0.24);
  tone.connect(vol).connect(audio.destination);
  tone.start(t);
  tone.stop(t + 0.25);
}
function calculate() {
  model = M.build(state.days, activePool(), period, settings, flow);
  if (!model.funds.some((f) => f.code === fund)) fund = model.funds[0].code;
}
async function load(date = '', auto = false) {
  if (auto && (loading || $('dialog').open || document.hidden || document.activeElement?.matches('input,select')))
    return;
  const id = ++serial;
  loading = true;
  $('reload').classList.add('blue');
  try {
    const data = await A.load(date, activePool());
    if (id !== serial) return;
    pinned = date;
    reason = '';
    quote = null;
    if (date && data.days[0].date !== date)
      reason = '没有 ' + date + ' 的完整分时，当前显示 ' + data.days[0].date + '。';
    state = data;
    flow = data.flow;
    marker = null;
    calculate();
    const stamps = new Set(model.events.map((e) => model.date + keys(e)));
    if (sound && auto && data.live && [...stamps].some((k) => !alerted.has(k))) beep();
    alerted = stamps;
    render();
  } catch (err) {
    if (id !== serial) return;
    if (!state && date) {
      return load('');
    }
    if (!state) $('view').innerHTML = '<div class="panel blank">暂未读到完整行情。' + act('refresh', '重试') + '</div>';
    else {
      toast('暂无新数据，保留上一次完整行情');
      header();
    }
    console.warn('ETF 分时暂不可用', err.message);
  } finally {
    if (id === serial) {
      loading = false;
      $('reload').classList.remove('blue');
    }
  }
}
let quoteBusy = false;
async function quotes() {
  if (!state?.live || pinned || document.hidden || quoteBusy || loading) return;
  quoteBusy = true;
  try {
    const q = await A.quotes(activePool());
    if (q.date === model.date && !pinned) {
      quote = q;
      tape();
      if (state.live) $('status').innerHTML = '<i class="active"></i>交易中 ' + esc(q.time) + '<small>秒级报价</small>';
      if (tab === 'sell' && !$('dialog').open && !document.activeElement?.matches('input,select'))
        $('view').innerHTML = sales();
    }
  } catch {
  } finally {
    quoteBusy = false;
  }
}

function reset() {
  query = probe = '';
  index = filter = side = scope = range = summaryFilter = logFilter = 'all';
  salesWatch = false;
}
function go(code, focus = null) {
  $('dialog').close();
  fund = code;
  marker = focus;
  tab = 'home';
  render();
  window.scrollTo(0, 0);
}
function inspect(el, x) {
  const pos = x - el.getBoundingClientRect().left,
    type = el.dataset.plot;
  if (type === 'days') return trendData[Math.floor(((pos - 55) / (el.clientWidth - 56)) * trendData.length)];
  const i = Math.max(
    0,
    Math.min(
      240,
      Math.round(((pos - Number(el.dataset.left)) * 240) / (Number(el.dataset.right) - Number(el.dataset.left))),
    ),
  );
  const bars = type === 'price' ? current().bars : filterEvents();
  let closest;
  for (const b of bars) if (!closest || Math.abs(b.slot - i) < Math.abs(closest.slot - i)) closest = b;
  return closest && Math.abs(closest.slot - i) <= (type === 'price' ? period : Math.max(2, period)) ? closest : null;
}
document.addEventListener('pointermove', (e) => {
  const g = e.target.closest('[data-plot]'),
    tip = $('tip');
  if (!g || $('dialog').open) {
    tip.hidden = true;
    return;
  }
  const b = inspect(g, e.clientX);
  if (!b) {
    tip.hidden = true;
    return;
  }
  const matching = b.date ? [] : filterEvents().filter((x) => x.slot === b.slot);
  tip.innerHTML =
    g.dataset.plot === 'days'
      ? b.date +
        '　' +
        cash(b.total) +
        (b.parts && stacked
          ? '<br>扫货及承接 ' +
            cash(b.parts[0]) +
            '<br>主动砸盘 ' +
            cash(b.parts[1]) +
            '<br>放量分歧 ' +
            cash(b.parts[2])
          : '') +
        (b.date < '2026-12-15' ? '<br>按当时的可比 ETF 范围回算' : '') +
        (!state.dates.includes(b.date) ? '<br>仅有日汇总' : '')
      : g.dataset.plot === 'price'
        ? '<b>' +
          b.time +
          '　' +
          fmt(b.price, 3) +
          '</b>　' +
          color(b.dailyPct) +
          '<br>均价 ' +
          fmt(b.avg, 3) +
          '　成交 ' +
          cash(b.amount) +
          '<br>成交量 ' +
          hand(b.volume) +
          '　倍量 ' +
          mult(b.multiple) +
          (b.alert ? '<br>' + tag(b.signal, sign(b)) : '')
        : '<b>' + b.time + '</b>　' + matching.length + ' 只　' + cash(sum(matching));
  tip.hidden = false;
  tip.style.left = Math.max(5, Math.min(innerWidth - tip.offsetWidth - 10, e.clientX + 15)) + 'px';
  tip.style.top = Math.max(5, Math.min(innerHeight - tip.offsetHeight - 8, e.clientY + 16)) + 'px';
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.target.matches('article[data-code]')) go(e.target.dataset.code);
});
document.addEventListener('click', async (e) => {
  const el = e.target.closest('button,[data-code],[data-detail],[data-group],[data-sale],[data-sellbar],[data-plot]');
  if (!el) return;
  const v = el.dataset,
    a = v.act;
  if (a === 'close') return $('dialog').close();
  if (a === 'refresh') return load(pinned);
  if (!model) return;
  if (v.tab) {
    tab = v.tab;
    probe = '';
    render();
    scrollTo(0, 0);
    return;
  }
  if (v.period || v.paint) {
    if (v.period) {
      period = Number(v.period);
      marker = null;
      calculate();
    } else byPrice = v.paint === 'price';
    const big = $('dialog').open;
    render();
    if (big) {
      modal(current().name, chart(current()), '', 'wide');
      paint();
    }
    return;
  }
  if (v.plot) {
    const b = inspect(el, e.clientX);
    if (!b) return;
    if (v.plot === 'days')
      return state.dates.includes(b.date) ? load(b.date) : toast(b.date + ' 仅收录了每日汇总，暂无分时档案');
    if (v.plot === 'price') return detail(b.code, b.slot);
    return eventList(
      b.time + ' · 同时刻异动',
      filterEvents().filter((x) => x.time === b.time),
    );
  }
  if (v.detail || v.sellbar) {
    if (v.sellbar && period !== 1) {
      period = 1;
      calculate();
    }
    const [code, slot] = (v.detail || v.sellbar).split('-');
    return detail(code, +slot);
  }
  if (v.code) return go(v.code);
  if (v.sale) return saleDetail(v.sale);
  if (v.star) {
    if (watch.has(v.star)) watch.delete(v.star);
    else watch.add(v.star);
    save('watch', [...watch]);
    render();
    return;
  }
  if (a === 'fold') {
    fold = !fold;
    render();
    return;
  }
  if (v.news) {
    news = v.news;
    render();
    document.querySelector('.news').scrollTop = 0;
    return;
  }
  if (v.time)
    return eventList(
      v.time + ' · 同时刻异动',
      (tab === 'home' ? model.events : filterEvents()).filter((b) => b.time === v.time),
    );
  if (v.group) {
    const key = { fund: 'code', index: 'index', time: 'time' }[breakdown];
    return eventList(
      v.group + ' · 异动明细',
      filterEvents().filter((b) => b[key] === v.group),
    );
  }
  if (v.rank) {
    scope = v.rank;
    render();
    return;
  }
  if (v.filter) filter = v.filter;
  if (v.layout) layout = v.layout;
  if (v.summary) summaryFilter = v.summary;
  if (['older', 'newer', 'newest'].includes(a)) return showTrend(a);
  if (v.stack) {
    stacked = v.stack === 'parts';
    $$('[data-stack]').forEach((el) => el.classList.toggle('active', el.dataset.stack === v.stack));
    showTrend();
    return;
  }
  if (v.breakdown) breakdown = v.breakdown;
  if (v.logs) logFilter = v.logs;
  if (v.sales) salesMode = v.sales;
  if (a === 'only') salesWatch = !salesWatch;
  if (a === 'clear') reset();
  if (a === 'latest') return load('');
  if (a === 'expand') {
    if ($('dialog').open) return $('dialog').close();
    modal(current().name, chart(current()), '', 'wide');
    paint();
    return;
  }
  if (a === 'columns') return eventList(current().name + ' · 异动量柱', current().events.slice().reverse());
  if (a === 'indices') {
    breakdown = 'index';
    render();
    document.querySelector('.tableBox').scrollIntoView({ block: 'center' });
    return;
  }
  if (a === 'status')
    return modal(
      '行情状态',
      '<p>交易日 ' +
        model.date +
        '，分时截至 ' +
        esc(state.time) +
        '。' +
        model.funds.filter((f) => f.bars.length).length +
        ' / ' +
        model.funds.length +
        ' 只 ETF 有行情。</p><p>' +
        esc(state.days[0].source || '腾讯公开分时') +
        '。方向金额为估算。未收完的量柱不计入汇总。</p>' +
        table(
          ['同期基准交易日', '覆盖基金'],
          state.days
            .slice(1)
            .map((d) => '<tr><td>' + d.date + '</td><td>' + Object.keys(d.funds).length + '</td></tr>')
            .join(''),
        ),
      act('rules', '信号说明', 'blue') + act('close', '关闭', 'primary'),
    );
  if (a === 'settings') return settingsDialog();
  if (a === 'defaults') return settingsDialog(M.defaults);
  if (a === 'rules') return rules();
  if (a === 'locate') return go(fund, marker);
  if (a === 'apply') {
    const fields = $$('[data-setting]');
    if (!fields.every((x) => x.reportValidity())) return;
    settings = Object.fromEntries(fields.map((x) => [x.dataset.setting, x.valueAsNumber]));
    save('rules', settings);
    $('dialog').close();
    calculate();
    toast('已按新阈值重算');
  }
  if (a === 'sound') {
    audio ??= new AudioContext();
    await audio.resume();
    sound = !sound;
    beep();
    toast(sound ? '已开启本次浏览的声音提醒' : '声音提醒已关闭');
  }
  if (a === 'csv') return download();
  if (a === 'pick' || a === 'add') {
    try {
      await picker(a === 'add');
    } catch {
      toast('未能读取 ETF 名录');
    }
    return;
  }
  if (v.include || v.remove) {
    if (v.include) {
      const [code, name] = catalog.find((x) => x[0] === v.include);
      added.push({ code, name, index: '手动添加' });
      fund = code;
    } else {
      added = added.filter((f) => f.code !== v.remove);
      watch.delete(v.remove);
      save('watch', [...watch]);
    }
    save('extra', added);
    $('dialog').close();
    reset();
    await load(pinned);
    return;
  }
  render();
});
document.addEventListener('change', (e) => {
  const k = e.target.id,
    v = e.target.value;
  if (k === 'day') return load(v);
  if (!e.target.matches('select')) return;
  if (k === 'range') range = v;
  if (k === 'side') side = v;
  if (k === 'scope') scope = v;
  if (k === 'salesSort') salesSort = v;
  if (k === 'order') order = v;
  if (k === 'sort') sort = v;
  if (k === 'index') index = v;
  render();
});
document.addEventListener('input', (e) => {
  const k = e.target.id,
    v = e.target.value;
  if (k === 'find' || k === 'catalog') return pickRows(k === 'catalog', v);
  if (k === 'query') {
    query = v;
    cards();
    paint();
  }
  if (k === 'probe' && !e.isComposing) {
    probe = v;
    const pos = e.target.selectionStart;
    render();
    $(k).focus({ preventScroll: true });
    $(k).setSelectionRange(pos, pos);
  }
});
let resizeTimer;
window.onresize = () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(paint, 80);
};
async function init() {
  $('cal').innerHTML = icon('cal');
  $('reload').innerHTML = icon('reload', 18);
  $('settings').innerHTML = icon('settings', 17) + '<span>监测设置</span>';
  $('return').innerHTML = icon('back', 17);
  pool = await fetch('funds.json').then((r) => r.json());
  added = added.filter((x) => /^[15]\d{5}$/.test(x.code) && !pool.some((f) => f.code === x.code));
  await load(pinned);
  quotes();
  setInterval(quotes, 3500);
  setInterval(() => {
    if (!pinned) load('', true);
  }, 60000);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !pinned) load('', true);
  });
}
init().catch((err) => {
  console.error(err);
  $('view').innerHTML = '<div class="panel blank">暂时无法读取监测池，请刷新页面再试。</div>';
});
