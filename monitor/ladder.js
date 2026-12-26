// The previous close determines each cohort. Only today's still-sealed names advance.
(() => {
  'use strict';
  const dayOK = day => /^\d{4}-\d{2}-\d{2}$/.test(day);
  const known = s => Number.isInteger(s.boards) && s.boards > 0;

  function unique(rows) {
    const matched = new Map();
    for (const x of rows) {
      if (x.kind !== 'up' || x.st || /^\*?ST/i.test(x.name) || !/^\d{6}$/.test(x.code)) continue;
      if (!matched.has(x.code)) matched.set(x.code, x);
    }
    return [...matched.values()];
  }

  function byHeight(rows) {
    const map = new Map();
    for (const x of rows) if (known(x)) {
      if (!map.has(x.boards)) map.set(x.boards, []);
      map.get(x.boards).push(x);
    }
    return [...map].sort(([a], [b]) => a - b);
  }

  // If available, pass the original bundle too so a missing quote cannot lower yesterday's high.
  function analyze(sample, d, bundle) {
    const day = d.day;
    const stocks = unique(d.stocks || []);
    const today = byHeight(stocks).reverse().map(([boards,rows]) => ({boards,n:rows.length,rows}));
    const height = today[0]?.boards ?? (stocks.length ? null : 0);
    const valid = (!sample?.day || sample.day === day) &&
      (!bundle || (bundle.day === day && dayOK(bundle.prevDay) && bundle.prevDay < day));
    const up = valid ? sample?.up : null;
    const rows = unique(up?.rows || []).filter(s => Number.isFinite(s.pct));
    const total = up?.total ?? null;
    const previous = up && bundle?.rows ? unique(bundle.rows) : rows;
    const groups = byHeight(previous);
    const previousHeight = total !== previous.length || !previous.every(known)
      ? null : groups.at(-1)?.[0] ?? 0;

    function summarize(members, boards = null) {
      const n = members.length;
      const promoted = members.filter(s => s.ceiling).length;
      return {
        boards, n, rows:members, promoted, rate:n ? 100 * promoted / n : null,
        avg:n ? members.reduce((sum,s) => sum + s.pct, 0) / n : null,
        red:members.filter(s => s.pct > 0).length,
        floor:d.downMissing ? null : members.filter(s => s.floor).length
      };
    }

    const levels = groups.map(([boards,list]) => ({
      ...summarize(rows.filter(s => s.boards === boards), boards), total:list.length
    }));
    const failed = summarize(rows.filter(s => known(s) && s.boards >= 2 && !s.ceiling));
    const leaders = summarize(failed.rows.filter(s => s.boards === previousHeight), previousHeight);
    return {
      day,height,previousHeight,today,levels,total,all:summarize(rows),failed,leaders,
      unknown:stocks.filter(s => !known(s)),previousUnknown:previous.filter(s => !known(s))
    };
  }

  function summary(a) {
    const {day,height,total,all:{n,promoted,rate}} = a;
    const levels = a.levels.map(({boards,n,promoted,rate}) => ({boards,n,promoted,rate}));
    return {day,height,n,total,promoted,rate,levels};
  }

  // The selected day's observation replaces its archive instead of appending a duplicate.
  function trend(history, a) {
    if (!a || !dayOK(a.day)) return [];
    const saved = Object.entries(history || {})
      .filter(([day,row]) => dayOK(day) && day <= a.day && row?.day === day)
      .sort(([x],[y]) => x.localeCompare(y))
      .map(([,row]) => row);
    const same = saved.at(-1)?.day === a.day;
    if (same && a.total == null && !a.all.n) return saved.slice(-10);
    if (same) saved.pop();
    return [...saved.slice(-9),summary(a)];
  }

  const api = {analyze,summary,trend};
  if (typeof module !== 'undefined') module.exports = api;
  else window.Ladder = api;
})();
