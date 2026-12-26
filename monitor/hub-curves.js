// The supplemental feed returns up to twenty undated curves at a time.
// Validate each batch against three full curves from that trading day.
(() => {
  'use strict';
  const endpoint = 'https://api.duanxianxia.com/req/getPlateChdata';
  const bars = [];
  for (let i = 555; i <= 900; ++i) {
    if (i > 690 && i < 780) continue;
    bars.push(String(Math.floor(i / 60) * 100 + i % 60).padStart(4, '0'));
  }
  const finite = Number.isFinite;
  const title = v => String(v || '').trim().replace(/概念$/, '');
  const attempts = new Map();
  function curve(raw, sector, day, times) {
    const entry = raw?.[sector.id];
    if (!entry || (entry.date && entry.date !== day) ||
        !entry.value || title(entry.name) !== title(sector.name)) return;
    const points = {};
    for (const t of times) {
      const v = entry.value[t];
      if (!(typeof v === 'number' || (typeof v === 'string' && v.trim())) || !finite(+v)) return;
      points[t] = +v;
    }
    return points;
  }
  async function batch(info, targets, signal) {
    const {type, key, anchors, day, times} = info;
    const codes = [...anchors, ...targets].map(s => s.id);
    const body = new URLSearchParams({type:String(type), plates:codes.join(',')});
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 5400);
    const cancel = () => ctl.abort();
    signal?.addEventListener('abort', cancel, {once:true});
    try {
      const response = await fetch(endpoint, {method:'POST', credentials:'omit', cache:'no-store',
        body, signal:ctl.signal});
      if (!response.ok) return;
      const json = await response.json();
      if (signal?.aborted || (json.date && json.date !== day)) return;
      // Supplemental net flows are rounded to 10,000 yuan.
      const tol = type === 1 ? 0 : 10001;
      for (const s of anchors) {
        const p = curve(json.series, s, day, times);
        if (!p || !times.every(t => Math.abs(p[t] - s[key][t]) <= tol)) return false;
      }
      for (const s of targets) {
        const p = curve(json.series, s, day, times);
        if (!p || times.some(t => finite(s[key][t]) && Math.abs(s[key][t] - p[t]) > tol)) continue;
        for (const t of times) if (!finite(s[key][t])) s[key][t] = p[t];
      }
      return true;
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', cancel);
    }
  }
  async function fill(snap, signal) {
    const {day, stamp, sectors} = snap;
    if (!/^\d{4}-\d\d-\d\d$/.test(day) || !bars.includes(stamp) || !sectors?.length) return snap;
    // Ignore the current, still changing minute during the trading session.
    const times = bars.filter(t => t < stamp || (t === '1500' && stamp === t));
    if (times.length < 18 || signal?.aborted) return snap;
    const now = Date.now();
    if (now - (attempts.get(day) || 0) < 120000) return snap;
    const jobs = [];
    for (const [key, type] of [['line',1],['money',2]]) {
      const valid = sectors.filter(s => /^\d+$/.test(s.id) && s[key] && finite(s[key][stamp]));
      const full = s => times.every(t => finite(s[key][t]));
      const anchors = valid.filter(s => full(s) && times.some(t => s[key][t] !== 0)).slice(0,3);
      const missing = valid.filter(s => !full(s));
      if (anchors.length !== 3 || !missing.length) continue;
      const info = {day, type, key, times, anchors};
      const first = missing.splice(0, 17);
      jobs.push(async () => {
        // A different day's response stops this metric after just one batch.
        if (!await batch(info, first, signal)) return;
        while (missing.length) {
          const next = missing.splice(0,17);
          jobs.push(() => batch(info, next, signal));
        }
      });
    }
    if (!jobs.length) return snap;
    attempts.set(day, now);
    async function worker() {
      while (jobs.length && !signal?.aborted && Date.now() - now < 22000) {
        try { await jobs.shift()(); } catch { /* Leave unavailable values missing. */ }
      }
    }
    await Promise.all([worker(),worker()]);
    return snap;
  }
  window.HubCurves = {fill};
})();
