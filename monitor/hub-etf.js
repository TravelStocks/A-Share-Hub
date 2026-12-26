// Eight fixed broad-market funds from ETF-Flow-Monitor. All amounts are yuan.
window.HubETF = (() => {
  'use strict';
  const sample = [
    ['510050', '上证50', '上证50ETF华夏'],
    ['510300', '沪深300', '沪深300ETF华泰柏瑞'],
    ['159352', '中证A500', 'A500ETF南方'],
    ['510500', '中证500', '中证500ETF南方'],
    ['512100', '中证1000', '中证1000ETF南方'],
    ['563300', '中证2000', '中证2000ETF华泰柏瑞'],
    ['159915', '创业板指', '创业板ETF易方达'],
    ['588000', '科创50', '科创50ETF华夏']
  ].map(([code, name, fullName]) => ({code, name, fullName}));
  const cnNow = () => new Date(Date.now() + 28800000).toISOString();
  const validDay = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
    Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0, 10) === d;
  const ticks = Array.from({length:241}, (_,i) => {
    const minute = 570 + i + (i > 120 ? 90 : 0);
    return String(Math.floor(minute / 60)).padStart(2, '0') + ':' + String(minute % 60).padStart(2, '0');
  });
  const median4 = values => {
    const sorted = values.sort((a,b) => a - b);
    return (sorted[1] + sorted[2]) / 2;
  };
  const source = '腾讯财经 · 宽基 ETF 分时';
  const cache = new Map(), pending = new Map();

  // Align the open, lunch break and close with ETF-Flow-Monitor. Ignore fixed-price
  // trading after 15:00, and the repeated morning close at 13:00.
  function parse(raw, prec) {
    const prices = [], volume = [], cents = [];
    for (const line of raw) {
      const [hm, p, n, a] = line.trim().split(/\s+/);
      if (!/^\d{2}[0-5]\d$/.test(hm)) throw Error('分时时间错误');
      if (hm < '0930' || hm > '1500' || (hm > '1130' && hm <= '1300')) continue;
      const i = prices.length, amount = Math.round(Number(a) * 100);
      const dv = +n - (volume[i-1] || 0), da = (amount - (cents[i-1] || 0)) / 100;
      if (hm !== ticks[i]?.replace(':','') || !Number.isFinite(+p) || +p < 0 ||
          (!+p && (+n || amount)) || !Number.isSafeInteger(+n) || !Number.isSafeInteger(amount) ||
          dv < 0 || da < 0 || Math.abs(da - dv*100*p) > Math.max(da*.3, +p*200)) {
        throw Error('分时缺失或量额错误');
      }
      prices.push(+p); volume.push(+n); cents.push(amount);
    }
    if (!prices.length) throw Error('无分时数据');
    return {prices, volume, cents, prec:Number.isFinite(+prec) && +prec > 0 ? +prec : null};
  }

  async function fetchDays(code, kind, today, prior, signal) {
    const symbol = (code[0] === '5' ? 'sh' : 'sz') + code;
    const url = 'https://web.ifzq.gtimg.cn/appstock/app/' + kind + '/query?code=' + symbol;
    const res = await fetch(url, {signal, cache:'no-store', credentials:'omit', referrerPolicy:'no-referrer'});
    if (!res.ok) throw Error('行情暂不可用');
    const payload = await res.json(), raw = payload.data?.[symbol]?.data;
    if (payload.code !== 0 || !raw) throw Error('ETF 分时响应异常');
    const days = kind === 'minute' ? new Map(prior) : new Map();
    for (const session of Array.isArray(raw) ? raw : [raw]) {
      const date = String(session.date).replace(/^(\d{4})(\d\d)(\d\d)$/, '$1-$2-$3');
      if (!validDay(date) || date > today || (kind === 'minute' ? date !== today : days.has(date)))
        throw Error('分时日期错误');
      const series = parse(session.data, session.prec ?? prior?.get(date)?.prec);
      if (kind === 'minute' && series.prices.length < prior.get(date).prices.length)
        throw Error('分钟行情回退');
      days.set(date, series);
    }
    return days;
  }

  async function fund(f, day, today, active, signal) {
    const key = f.code, old = cache.get(key);
    let days = old?.days;
    if (old?.today !== today || Date.now() >= old.until || !days?.has(day)) {
      const short = active && old?.today === today && days?.size === 5 && days.has(day);
      if (short) {
        try { days = await fetchDays(key, 'minute', today, days, signal); }
        catch { days = await fetchDays(key, 'day', today, null, signal); }
      } else days = await fetchDays(key, 'day', today, null, signal);
      const closed = days.get(today)?.prices.length === ticks.length;
      const ttl = closed ? 600000 : day === today ? 45000 : 300000;
      cache.set(key, {today, days, until:Date.now() + ttl});
    }
    const prices = days.get(day);
    if (!prices || (day < today && prices.prices.length !== ticks.length)) return null;
    const prior = [...days.keys()].filter(d => d < day).sort().slice(-4);
    const history = prior.map(d => days.get(d));
    const complete = history.length === 4 && history.every(s => s.prices.length === ticks.length);
    return {f, prices, history:complete ? history : null};
  }

  const diff = (values, i, n) => values[i] - (values[i-n] ?? 0);
  function row({f, prices:s, history}, i) {
    const price = s.prices[i], prev = s.prec;
    const pct = prev && price ? 100 * (price / prev - 1) : null;
    const amount5 = i >= 5 ? diff(s.cents, i, 5) / 100 : null;
    const base5 = history && i >= 5 ? median4(history.map(t => diff(t.cents, i, 5))) / 100 : null;
    const ratio5 = base5 > 0 ? amount5 / base5 : null;
    const alerts=[];
    let events = history ? 0 : null, lastEvent = null, eventAmount = history ? 0 : null;
    // Same 1-minute rule as ETF-Flow-Monitor, distinct from the 5-minute value ratio.
    if (history) for (let j=0; j<=i; j++) {
      const value = diff(s.cents, j, 1) / 100;
      if (value < 30000000) continue;
      const base = median4(history.map(t => diff(t.volume, j, 1)));
      if (base > 0 && diff(s.volume, j, 1) >= base * 5) {
        alerts.push({time:ticks[j],amount:value,ratio:diff(s.volume,j,1)/base});
        events++;
        lastEvent = ticks[j];
        eventAmount += value;
      }
    }
    return {...f, pct, price:price || null, amount:s.cents[i]/100, amount5, ratio5, base5,
      alerts, events, lastEvent, eventAmount, change5:i >= 5 && s.prices[i-5] && price ? 100*(price/s.prices[i-5]-1) : null};
  }

  async function query(day, live) {
    const clock = cnNow(), today = clock.slice(0,10), hm = clock.slice(11,16);
    const empty = reason => ({day, stamp:'', period:'', source, rows:[], total:sample.length, reason});
    if (!validDay(day) || day > today) return empty('交易日期无效');
    const active = live && day === today;
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 8500);
    const available = await Promise.allSettled(sample.map(f => fund(f, day, today, active, ctl.signal)));
    clearTimeout(timer);
    const results = available.flatMap(r => r.status === 'fulfilled' && r.value ? [r.value] : []);
    if (!results.length) return empty(available.some(r => r.status === 'fulfilled') ?
      '近五个交易日未覆盖该日完整分时' : 'ETF 分时暂不可用');
    const latest = Math.max(...results.map(s => s.prices.prices.length));
    const valid = results.filter(s => s.prices.prices.length >= latest-1);
    const i = Math.min(...valid.map(s => s.prices.prices.length-1),
      day === today ? ticks.filter(t => t <= hm).length-1 : ticks.length-1);
    if (i < 0) return empty('等待开市分时');
    return {day, stamp:ticks[i], period:i >= 5 ? ticks[i-5] + '–' + ticks[i] : '', source,
      rows:valid.map(f => row(f,i)), total:sample.length};
  }

  function load(day, live = false) {
    if (!pending.has(day))
      pending.set(day, query(day, live).finally(() => pending.delete(day)));
    return pending.get(day);
  }
  // Reuse the validated quotes already loaded by the closing job. Export only
  // per-minute inputs and the historical baselines available on that date.
  function archive(day) {
    const rows={};
    for(const f of sample){
      const days=cache.get(f.code)?.days,s=days?.get(day);
      if(!s||s.prices.length!==ticks.length||!(s.prec>0))continue;
      const history=[...days.keys()].filter(d=>d<day).sort().slice(-4).map(d=>days.get(d));
      const full=history.length===4&&history.every(h=>h.prices.length===ticks.length);
      rows[f.code]={prec:s.prec,prices:s.prices,cents:s.cents,volume:s.volume,
        base5:full?ticks.map((_,i)=>i<5?null:median4(history.map(h=>diff(h.cents,i,5)))/100):null,
        alerts:full?row({f,prices:s,history},ticks.length-1).alerts:null};
    }
    return rows;
  }
  function at(day,all,stamp){
    const i=ticks.indexOf(stamp==='1300'?'11:30':stamp.slice(0,2)+':'+stamp.slice(2));
    const rows=[];
    for(const f of sample){
      const s=all?.[f.code];
      if(i<0||!s||!Number.isFinite(s.prices?.[i])||!Number.isFinite(s.cents?.[i]))continue;
      const r=row({f,prices:s,history:null},i);
      if(s.base5&&s.alerts){
        r.base5=s.base5[i];
        r.ratio5=r.base5>0?r.amount5/r.base5:null;
        r.alerts=s.alerts.filter(e=>e.time<=ticks[i]);
        r.events=r.alerts.length;
        r.lastEvent=r.alerts.at(-1)?.time||null;
        r.eventAmount=r.alerts.reduce((sum,e)=>sum+e.amount,0);
      }
      rows.push(r);
    }
    return {day,stamp:ticks[i],period:i>=5?ticks[i-5]+'–'+ticks[i]:'',source:'腾讯财经 · 存档分时',
      rows,total:sample.length,reason:'该日未保存宽基 ETF 分时'};
  }
  function restore(all,prior){
    if(prior.length!==4)return 0;
    const valid=s=>s&&['prices','volume','cents'].every(k=>s[k]?.length===ticks.length&&
      s[k].every((n,i,a)=>Number.isFinite(n)&&n>=0&&(k==='prices'||!i||n>=a[i-1])));
    let count=0;
    for(const f of sample){
      const s=all?.[f.code],history=prior.map(a=>a?.[f.code]);
      if(!valid(s)||s.base5||!history.every(valid))continue;
      s.base5=ticks.map((_,i)=>i<5?null:median4(history.map(h=>diff(h.cents,i,5)))/100);
      s.alerts=row({f,prices:s,history},ticks.length-1).alerts;count++;
    }
    return count;
  }
  return {load,archive,at,restore};
})();
