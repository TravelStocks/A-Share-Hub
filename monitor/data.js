// Adapted from TravelStocks/A-Share-Market-Radar online/market.js (2e531cab3fab).
// Shared quotes/plates/Eastmoney adapters load from that project's Pages site.
/* Static site adapter. Every visitor reads the public feeds directly. */
(() => {
  'use strict';

  const east = window.RadarEast, tencent = window.RadarTencent;
  const safe = (promise, fallback = null) => promise.catch(() => fallback);
  const num = x => (typeof x === 'number' || (typeof x === 'string' && x.trim())) &&
    Number.isFinite(+x) ? +x : null;
  const codeOK = c => typeof c === 'string' && /^\d{6}$/.test(c);
  const time = s => /^\d\d:[0-5]\d:[0-5]\d$/.test(s) ? s : '';
  const text = s => typeof s === 'string' ? s.trim() : '';
  const themeKey = s => text(s).replace(/概念$/, '').toLowerCase();
  const isST = s => /^\*?ST/i.test(s);
  const minutesOf = t => 60 * Number(t.slice(0, 2)) + Number(t.slice(2));
  const sessionKey = 'A-Share-Market-Radar.frames.v1';

  function clock() {
    const cn = new Date(Date.now() + 8 * 3600000), iso = cn.toISOString();
    const hm = iso.slice(11, 16).replace(':', '');
    const active = cn.getUTCDay() % 6 !== 0 &&
      ((hm >= '0915' && hm <= '1131') || (hm >= '1259' && hm <= '1502'));
    const near = (hm >= '0900' && hm < '0915') || (hm >= '1255' && hm < '1259');
    return {today:iso.slice(0, 10), hm, time:iso.slice(11, 19), active,
      updated:iso.slice(0, 19) + '+08:00', next:active ? 10 : near ? 30 : 90};
  }

  async function read(url, asText = false) {
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), asText ? 12000 : 5800);
    try {
      const r = await fetch(url, {credentials:'omit', cache:'no-store', signal:ctl.signal});
      if (!r.ok) throw Error('HTTP ' + r.status);
      return await (asText ? r.text() : r.json());
    } finally {
      clearTimeout(timer);
    }
  }

  function feed(name) {
    const host = name.startsWith('plate') ? 'api' : 'ds';
    return read('https://' + host + '.duanxianxia.com/vendor/stockdata/' + name + '.json');
  }

  function eventsFor(snap, old, now, downOK) {
    const id = s => s.code + s.kind;
    const prior = new Map((old.stocks || []).map(s => [id(s),s]));
    const current = new Set(snap.stocks.map(id));
    const events = [...(old.events || [])];
    const live = snap.active && old.day === snap.day && !snap.stale;
    function add(s, at, type) {
      if (at) events.push({code:s.code, name:s.name, time:at, group:s.group, type});
    }
    for (const s of snap.stocks) {
      const before = prior.get(id(s));
      if (before && before.count === s.count && before.last === s.last) continue;
      if (s.kind === 'broken') {
        if (live) add(s, now.time, '炸板');
      } else add(s, s.last || s.first, s.kind === 'down' ? '跌停' : s.count ? '回封' : '涨停');
    }
    if (live && downOK) {
      for (const s of prior.values()) {
        if (s.kind === 'down' && !current.has(id(s))) add(s, now.time, '翘板');
      }
    }
    return events.sort((a,b) => b.time.localeCompare(a.time)).slice(0,90);
  }

  // Store observed queues only. Skip the lunch break when looking back 5 minutes.
  let history;
  function observed(snap, now) {
    if (!history) {
      try { history = JSON.parse(sessionStorage.getItem(sessionKey)); } catch {}
    }
    if (history?.day !== snap.day || !history.frames) history = {day:snap.day, frames:{}};
    const frames = history.frames;
    const m = snap.day === now.today ? minutesOf(now.hm) : 900;
    const index = m >= 900 ? 240 : m >= 780 ? m - 660 : Math.min(120, m - 570);
    const inSession = (m >= 570 && m <= 690) || (m >= 780 && m <= 900);
    if (snap.active && inSession && !snap.stale) {
      frames[index] = snap.stocks.filter(s => s.kind === 'up').map(s => [s.code,s.group,s.st,s.fund]);
      for (const k of Object.keys(frames)) if (k < index - 16 || k > index) delete frames[k];
      try { sessionStorage.setItem(sessionKey, JSON.stringify(history)); } catch {}
    }
    const k = index - 5, prior = k + (k <= 120 ? 570 : 660);
    const at = k < 0 ? '' : String(Math.floor(prior / 60)*100 + prior%60).padStart(4,'0');
    const rows = frames[k];
    return {at, method:Array.isArray(rows) ? 'observed' : 'none', rows:rows || []};
  }

  function assemble(stocks, zt, zb, dt, tags, quotes, old, sectors, day) {
    const prior = new Map(), down = new Map(), result = [];
    for (const s of old.stocks || []) (s.kind === 'down' ? down : prior).set(s.code, s);
    for (const [code,d] of stocks) {
      const sealed = !!(time(d.etime) || num(d.lianban));
      const ext = (sealed ? zt : zb)?.[code] || {}, q = quotes[code] || {};
      const labels = [...new Set([d.plate, ...text(d.concept).split('+')].map(text).filter(Boolean))];
      const price = num(d.price), name = text(d.name);
      result.push({code,name,kind:sealed ? 'up' : 'broken',st:isST(name),tags:labels,
        group:labels[0] || '未分类',reason:text(d.ztyy),price,pct:num(d.zf),
        first:time(d.ftime),last:time(d.etime),
        count:Math.max(num(d.zhaban) || 0,num(ext.zbc) || 0,sealed ? 0 : 1),
        limit:sealed ? price : (num(ext.ztp) / 1000 || q.up || null),
        cap:num(ext.tshare) || q.cap || prior.get(code)?.cap || null,
        floatCap:num(ext.ltsz) || q.float_cap || prior.get(code)?.floatCap || null,
        amount:num(ext.amount) ?? num(d.amount),fund:num(d.fund) ?? num(ext.fund),
        boards:num(d.lianban) || 0,industry:text(ext.hybk)});
    }
    const strengths = new Map(sectors.map(s => [themeKey(s.name),Math.abs(s.strength || 0)]));
    const strength = label => strengths.get(themeKey(label)) ?? -1;
    if (!dt) result.push(...down.values());
    for (const [code,d] of Object.entries(dt || {})) {
      const labels = tags[code] || down.get(code)?.tags || [];
      const group = labels.slice().sort((a,b) => strength(b) - strength(a))[0];
      const industry = text(d.hybk), name = text(d.n), price = num(d.p) / 1000 || null;
      const t = String(d.lbt || '').padStart(6,'0');
      result.push({code,name,kind:'down',st:isST(name),tags:labels,
        tagSource:(archivedLabels?.day === day && archivedLabels.sources[code]) ||
          east.tagSource(code, day) || down.get(code)?.tagSource || (labels.length ? '东方财富 · 同日概念' : null),
        group:group || (industry ? industry + ' · 行业' : '未分类'),reason:'',price,pct:num(d.zdp),
        first:'',last:d.lbt ? time(t.slice(0,2)+':'+t.slice(2,4)+':'+t.slice(4)) : '',
        count:num(d.oc),limit:price,cap:num(d.tshare),floatCap:num(d.ltsz),
        amount:num(d.amount),fund:num(d.fund),boards:num(d.days),industry});
    }
    return result;
  }

  let archivedLabels;
  // The live page can display Friday's close over the weekend. Preserve the
  // memberships that were captured on that trading day before asking F10.
  async function closingLabels(day) {
    if (archivedLabels?.day === day && Date.now() < archivedLabels.until) return archivedLabels.names;
    const names = {}, sources = {};
    const saved = await safe(window.RadarHistory.read(day));
    for (const s of saved?.data.stocks || []) {
      if (s.kind !== 'down' || !s.tags?.length) continue;
      names[s.code] = s.tags;
      sources[s.code] = s.tagSource || '当日收盘档案';
    }
    archivedLabels = {day, names, sources, until:Date.now() + (saved ? 3600000 : 180000)};
    return names;
  }

  async function downLabels(dt,day) {
    if (!dt || !Object.keys(dt).length) return {};
    const known = day < clock().today && window.RadarHistory ? await closingLabels(day) : {};
    const pending = Object.keys(dt).filter(c => !known[c]);
    return {...known, ...await east.concepts(pending, day)};
  }

  async function refresh(previous) {
    const feed1 = safe(feed('platelive_1')), feed2 = safe(feed('platelive_2'));
    const marketStats = safe(feed('pmlive'));
    const z = await safe(feed('ztlive_all')), day = z?.date, start = clock();
    if(start.active&&start.hm<'0930'&&(day!==start.today||z?.result!=='success'||!Array.isArray(z.list))){
      const pm=await marketStats;
      if(pm?.date===start.today&&Array.isArray(pm.now?.SZ)){
        const trend={},end=minutesOf(start.hm)-555;
        for(const [k,series] of Object.entries(pm.now))if(Array.isArray(series))trend[k]=series.slice(0,end+1).map(num);
        const [a,b]=await Promise.all([feed1,feed2]);
        let sectors=[];
        if(a?.date===start.today)try{sectors=(await window.RadarPlates.plates(a,b,{}))?.sectors||[]}catch{}
        return {day:start.today,stamp:start.hm,stocks:[],sectors,trend,status:'集合竞价',active:true,
          updated:start.updated,next:10,downMissing:true,events:[],auctionOnly:true,
          warnings:['竞价汇总已更新，今日个股池尚未就绪']};
      }
    }
    if (z?.result !== 'success' || !Array.isArray(z.list) || !/^\d{4}-\d\d-\d\d$/.test(day)
        || day > start.today || day < previous?.day) throw Error('行情日期或内容异常');
    const old = previous?.day === day && !previous.archive ? previous : {};
    const rows = new Map(z.list.filter(d => codeOK(d?.code)).map(d => [d.code,d]));
    if (z.list.length && !rows.size) throw Error('股票代码格式异常');
    const plates = safe(Promise.all([feed1,feed2]).then(([a,b]) =>
      a?.date === day ? window.RadarPlates.plates(a,b,old) : null));
    const dtJob = safe(east.pool('DT',day));
    const tagsJob = safe(dtJob.then(pool => downLabels(pool,day)), {});
    const [zt,zb] = await Promise.all(['ZT','ZB'].map(k => safe(east.pool(k,day))));
    const need = [...rows.keys()].filter(c => (!zt?.[c] && !zb?.[c]) ||
      (day === start.today && start.active && (!rows.get(c).etime || +rows.get(c).zhaban || +zt?.[c]?.zbc)));
    const [dt,tags,quotes,sector,pm] = await Promise.all([
      dtJob,tagsJob,safe(tencent.quotes(need,day),{}),plates,marketStats
    ]);
    const warnings = [];
    const {sectors=[],stamp='',rankCovered=false,rankAt=''} = sector || (old.auctionOnly?{}:old);
    if (!sector) warnings.push('板块行情暂缺' + (sectors.length ? '，保留同日上次结果' : ''));
    else if ((await feed2)?.date !== day) warnings.push('板块资金分时暂缺');
    if (!zt || !zb) warnings.push('东方财富部分字段暂缺，市值优先用同日腾讯行情补充');
    if (!dt) warnings.push('跌停池暂缺' + (old.stocks ? '，保留同日上次结果' : ''));
    const stocks = assemble(rows,zt,zb,dt,tags,quotes,old,sectors,day);
    if (stocks.some(s => s.kind === 'down' && !s.tags.length)) warnings.push('部分跌停股缺少概念，已注明行业');
    const now = clock(), current = day === now.today, hm = now.hm;
    if (!rows.size && old.stocks?.some(s => s.kind !== 'down') && hm > '0932') throw Error('股票池意外为空');
    const trend = {};
    for (const k of ['ZT','DT','ZBJS','FB','DPLN','ZHULI','SZ','XD','JJYZ','JJFD','ZTJE']) {
      if (pm?.date === day && Array.isArray(pm.now?.[k])) trend[k] = pm.now[k].map(num);
    }
    const statsOK = Object.keys(trend).length > 0;
    if (!statsOK) warnings.push('市场汇总暂缺');
    const active = current && now.active;
    let stale = now.active && !current ? '暂未取得今日行情，显示上一交易日' : '';
    if (active && stamp && minutesOf(hm) - minutesOf(stamp) -
        (hm >= '1259' && stamp <= '1130' ? 90 : 0) > 3) stale = '板块时标落后，请留意行情延迟';
    let status = active && hm < '1500' ? '交易中' : '已收盘';
    if (current && hm >= '1131' && hm < '1300') status = '午间休市';
    if (current && hm < '0930') status = hm < '0915' ? '盘前' : '集合竞价';
    const auction=current&&now.active&&hm<'0930';
    if(auction)for(const k of Object.keys(trend))trend[k]=trend[k].slice(0,minutesOf(hm)-554);
    const snap = {day,stamp:auction?hm:stamp,stocks,sectors,rankAt,rankCovered,status,stale,active,warnings,
      downMissing:!dt && !stocks.some(s => s.kind === 'down'),
      trend:statsOK ? trend : old.trend || {},comparison:statsOK ? pm.last_now || {} : old.comparison || {},
      updated:now.updated, serverTime:now.updated, next:now.next};
    snap.events = eventsFor(snap,old,now,!!dt);
    snap.pool5 = observed(snap,now);
    return tencent.reseal(snap,old,quotes);
  }

  window.HubLive = {refresh};
})();
