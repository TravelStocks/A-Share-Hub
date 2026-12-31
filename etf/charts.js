// Scales are in price, lots and CNY. Slots omit the midday recess.
const Charts = (() => {
  const blue = '#245efb',
    up = '#f23648',
    down = '#009876',
    gold = '#d98302',
    grid = '#e7edf6';
  const n = (v) => Number(v.toFixed(2)),
    valid = Number.isFinite;
  const line = (x, y, X, Y, c = grid, dash = '') =>
    `<path d="M${n(x)} ${n(y)}L${n(X)} ${n(Y)}" stroke="${c}" stroke-dasharray="${dash}"/>`;
  const text = (x, y, t, a = 'middle', c = '', size = 12) =>
    `<text x="${n(x)}" y="${n(y)}" text-anchor="${a}" style="font-size:${size}px;${c ? 'fill:' + c : ''}">${t}</text>`;
  const rect = (x, y, w, h, c, a = 1) =>
    `<rect x="${n(x)}" y="${n(y)}" width="${n(w)}" height="${n(Math.max(0, h))}" fill="${c}" opacity="${a}" rx=".35"/>`;
  const path = (xy, c, fill = 'none', width = 1.6) =>
    xy.length
      ? `<path d="M${xy.map((a) => a.map(n).join(' ')).join('L')}" stroke="${c}" stroke-width="${width}" fill="${fill}" stroke-linejoin="round"/>`
      : '';
  const circle = (x, y, c) => `<circle cx="${x}" cy="${y}" r="3.5" fill="${c}" stroke="white" stroke-width="1.5"/>`;
  const hue = (b) =>
    b.signal === '主动扫货' ? up : b.signal === '托底承接' ? '#cf701b' : b.signal === '主动砸盘' ? down : '#7e8a9b';
  const format = (v) =>
    v >= 1e8 ? +(v / 1e8).toFixed(2) + '亿' : v >= 1e4 ? +(v / 1e4).toFixed(1) + '万' : Math.round(v);
  const root = (w, h, s) => `<svg role="img" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${s}</svg>`;
  const scale = (el, mini = false, dual = false) => {
    const w = el.clientWidth,
      h = el.clientHeight;
    const l = mini ? 1 : w < 510 ? (dual ? 50 : 42) : 54,
      r = w - (mini ? 1 : w < 510 ? (dual ? 53 : 41) : 64),
      bottom = h - (mini ? 19 : 27);
    const x = (i) => l + ((r - l) * i) / 240;
    const ticks = mini ? [0, 120, 240] : w < 510 ? [0, 60, 120, 180, 240] : [0, 30, 60, 90, 120, 150, 180, 210, 240];
    const axis = (top, step = ticks) =>
      step
        .map(
          (i) =>
            line(x(i), top, x(i), bottom, grid, '3 3') +
            text(
              x(i),
              bottom + 17,
              i === 120 ? '11:30 / 13:00' : ETFModel.clock(i),
              i === 0 ? 'start' : i === 240 ? 'end' : 'middle',
              '',
              mini || w < 510 ? 10.5 : 12,
            ),
        )
        .join('');
    el.dataset.left = l;
    el.dataset.right = r;
    return { w, h, l, r, bottom, x, axis };
  };
  function price(el, f, period, byPrice, mini, marker) {
    const { w, h, l, r, bottom, x, axis } = scale(el, mini);
    if (w < 40 || h < 32) return;
    const bars = f.bars.filter((b) => valid(b.price) && b.price > 0),
      ev = bars.filter((b) => b.alert);
    if (!bars.length) {
      el.innerHTML = '<div class="blank">暂无对应分时行情</div>';
      return;
    }
    const top = 10,
      floor = bottom * 0.575,
      vt = mini ? 13 : floor + 34,
      base = f.prev || bars[0].price;
    const diff = Math.max(0.002, ...bars.map((b) => Math.abs(b.price - base))) * 1.07;
    const y = (v) => top + ((base + diff - v) / (2 * diff)) * (floor - top);
    const vmax = Math.max(1, ...bars.map((b) => b.volume)),
      z = (v) => bottom - ((bottom - vt) * v) / vmax;
    const bw = Math.max(0.7, ((r - l) / 240) * period * 0.78);
    let s = axis(mini ? 5 : top);
    const col = (b) => (!b.alert ? '#a4b9df' : byPrice ? (b.pct > 0 ? up : b.pct < 0 ? down : '#8b9bab') : hue(b));
    if (!mini) {
      for (let i = 0; i <= 4; i++) {
        const p = base + diff * (1 - i / 2),
          pct = (p / base - 1) * 100;
        s +=
          line(l, y(p), r, y(p), i === 2 ? '#9bb1e2' : grid, i === 2 ? '5 4' : '') +
          text(l - 7, y(p) + 4, p.toFixed(3), 'end') +
          text(
            r + 7,
            y(p) + 4,
            (pct > 0 ? '+' : '') + pct.toFixed(2) + '%',
            'start',
            i === 2 ? '' : pct > 0 ? up : down,
            w < 510 ? 10 : 12,
          );
      }
      const pts = bars.map((b) => [x(b.slot), y(b.price)]),
        last = pts.at(-1);
      const id = 'grad' + (el.closest('dialog') ? 'Big' : 'Home');
      s +=
        '<defs><linearGradient id="' +
        id +
        '" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#245efb" stop-opacity=".16"/><stop offset="1" stop-color="#245efb" stop-opacity=".02"/></linearGradient></defs>';
      s += path([...pts, [last[0], floor], [pts[0][0], floor]], 'none', 'url(#' + id + ')') + path(pts, blue);
      s +=
        path(
          bars.filter((b) => valid(b.avg) && b.avg > 0).map((b) => [x(b.slot), y(b.avg)]),
          '#f6991e',
          'none',
          1.3,
        ) + circle(...last, blue);
      for (let i = 0; i < 3; i++)
        s +=
          line(l, z((vmax * i) / 2), r, z((vmax * i) / 2)) +
          text(l - 6, z((vmax * i) / 2) + 4, format((vmax * i) / 2), 'end', '', w < 510 ? 10 : 12);
      if (marker != null) s += line(x(marker), top, x(marker), bottom, blue, '4 3');
    } else s += line(l, bottom, r, bottom) + line(l, vt + (bottom - vt) / 2, r, vt + (bottom - vt) / 2, grid, '3 3');
    for (const b of bars)
      s += rect(x(b.slot) - bw / 2, z(b.volume), bw, bottom - z(b.volume), col(b), b.alert ? 1 : 0.92);
    const placed = [];
    for (const b of [...ev].sort((a, b) => b.multiple - a.multiple)) {
      if (placed.length >= (mini ? 1 : 2)) break;
      const xx = Math.min(r - 23, Math.max(l + 23, x(b.slot))),
        yy = Math.max(12, z(b.volume) - 9);
      if (placed.some((u) => Math.abs(xx - u) < 65)) continue;
      placed.push(xx);
      if (!mini) s += circle(x(b.slot), y(b.price), col(b)) + rect(xx - 25, yy - 13, 50, 19, col(b), 0.11);
      s += text(xx, yy + 1, b.multiple.toFixed(1) + '×', 'middle', col(b), mini ? 11 : 12);
    }
    el.innerHTML = root(w, h, s);
  }
  function series(el, events, total) {
    const { w, h, l, r, x, bottom, axis } = scale(el, false, total);
    if (w < 80) return;
    const sums = Array.from({ length: 241 }, () => [0, 0, 0]);
    events.forEach((b) => (sums[b.slot][b.buyer ? 0 : b.signal === '主动砸盘' ? 1 : 2] += b.amount));
    const max = Math.max(1, ...sums.map((v) => v[0] + v[1] + v[2])),
      full = events.reduce((v, b) => v + b.amount, 0);
    const y = (v) => bottom - ((bottom - 10) * v) / max,
      levels = total ? 4 : 2;
    let s = axis(10, [0, 60, 120, 180, 240]),
      acc = 0;
    const xy = [];
    for (let i = 0; i <= levels; i++) {
      const yy = y((max * i) / levels);
      s += line(l, yy, r, yy, grid, '3 3') + text(l - 6, yy + 4, format((max * i) / levels), 'end', '', 11);
      if (total) s += text(r + 6, yy + 4, format((full * i) / levels), 'start', blue, 11);
    }
    const width = Math.max(1, (r - l) / 300);
    sums.forEach((vals, i) => {
      let z = 0;
      for (const [j, v] of vals.entries()) {
        if (v) s += rect(x(i) - width / 2, y(z + v), width, y(z) - y(z + v), [up, down, gold][j]);
        z += v;
      }
      if (z && i) xy.push([x(i), y((acc * max) / (full || 1))]);
      acc += z;
      xy.push([x(i), y((acc * max) / (full || 1))]);
    });
    if (total) {
      s +=
        '<defs><linearGradient id="sumFill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#245efb" stop-opacity=".13"/><stop offset="1" stop-color="#245efb" stop-opacity=".01"/></linearGradient></defs>';
      s +=
        path([...xy, [r, bottom], [l, bottom]], 'none', 'url(#sumFill)') +
        path(xy, blue, 'none', 2) +
        circle(...xy.at(-1), blue);
    }
    el.innerHTML = root(w, h, s);
  }
  function days(el, rows, stacked, current) {
    const w = el.clientWidth,
      h = el.clientHeight,
      step = (w - 56) / rows.length,
      bottom = h - 28;
    const max = Math.max(1, ...rows.map((d) => d.total)),
      y = (v) => bottom - ((bottom - 24) * v) / max;
    let s = '';
    for (let i = 0; i < 5; i++)
      s +=
        line(54, y((max * i) / 4), w, y((max * i) / 4), grid, '3 3') +
        text(47, y((max * i) / 4) + 4, format((max * i) / 4), 'end', '', 11);
    rows.forEach((d, i) => {
      const x = 55 + step * (i + 0.5);
      if (d.date === current) s += rect(x - step * 0.5, 0, step, bottom, blue, 0.05);
      if (d.date === '2026-12-15' && step > 35)
        s +=
          line(x - step / 2, 4, x - step / 2, bottom, gold, '3 3') +
          text(x - step / 2 + 2, 12, '样本切换', 'start', gold, 11);
      let t = 0;
      (stacked && d.parts ? d.parts : [d.total]).forEach((v, k) => {
        s += rect(
          x - step * 0.3,
          y(t + v),
          step * 0.6,
          y(t) - y(t + v),
          stacked && d.parts ? [up, down, gold][k] : blue,
          0.89,
        );
        t += v;
      });
      if (step > 56 || i % 3 === 0)
        s += text(x, bottom + 18, d.date.slice(5), 'middle', d.date === current ? blue : '', 11);
      if (step > 62 || d.date === current)
        s += text(x, y(d.total) - 7, format(d.total), 'middle', d.date === current ? blue : '', 11);
    });
    el.innerHTML = root(w, h, s);
  }
  return { price, series, days, hue };
})();
