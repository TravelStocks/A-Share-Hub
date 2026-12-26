// Shared, DOM-free calculations. Percent units for stocks, yuan for flows.
(() => {
  'use strict';
  const valid = Number.isFinite;
  const ticks = Array.from({length:241},(_,i)=>{
    const m = 570+i+(i>120?90:0);
    return String(100*Math.floor(m/60)+m%60).padStart(4,'0');
  });

  function bounds(stamp,period) {
    const i = stamp==='1300'?120:ticks.indexOf(stamp);
    return [5,15,30].includes(period) && i>=2*period ?
      [ticks[i-2*period],ticks[i-period],stamp] : [];
  }

  function switches(sectors,stamp,period=15,minimum=5000000) {
    const times=bounds(stamp,period), entries=[];
    let covered=0;
    if (times.length) for (const sector of sectors) {
      const [x,y,z]=times.map(t=>sector.money?.[t]);
      if (![x,y,z].every(valid)) continue;
      covered++;
      const a=y-x,b=z-y;
      if (!(a<0&&b>0 || a>0&&b<0) || Math.min(Math.abs(a),Math.abs(b))<minimum) continue;
      entries.push({id:sector.id,name:sector.name,a,b,change:b-a,inflow:b>0});
    }
    entries.sort((a,b)=>Math.abs(b.change)-Math.abs(a.change)||a.name.localeCompare(b.name,'zh'));
    return {times,entries,covered,total:sectors.length,into:entries.filter(v=>v.inflow),out:entries.filter(v=>!v.inflow)};
  }

  // Missing prices, suspended names and ST are never zero-return samples.
  function sample(bundle,snap) {
    if (!bundle || bundle.day!==snap.day || !(bundle.prevDay<snap.day)) return null;
    const up=new Set(snap.stocks.filter(x=>x.kind==='up').map(x=>x.code));
    const down=new Set(snap.stocks.filter(x=>x.kind==='down').map(x=>x.code));
    const seen=new Set(),rows=[];
    for(const s of bundle.rows){
      if(s.st || !['up','broken'].includes(s.kind) || !/^\d{6}$/.test(s.code) || seen.has(s.code) ||
         !valid(s.prev)||!valid(s.price)||s.prev<=0||s.price<=0)continue;
      seen.add(s.code);
      const pct=(s.price/s.prev-1)*100;
      const peak=valid(s.high)&&s.high>=s.price ? (s.high/s.prev-1)*100 : null;
      const retreat=peak===null ? null : 100*(1-s.price/s.high);
      rows.push({...s,pct,peak,retreat,red:s.price>s.prev,green:s.price<s.prev,deep:pct<=-5+1e-8,
        faded:peak>0 && retreat>=5-1e-8,ceiling:up.has(s.code),floor:down.has(s.code)});
    }
    function group(kind){
      const members=kind==='all'?rows:rows.filter(s=>s.kind===kind),n=members.length;
      const count=field=>members.filter(s=>s[field]).length;
      const totals=bundle.counts;
      const total=kind==='all'?(valid(totals.up)&&valid(totals.broken)?totals.up+totals.broken:null):totals[kind];
      const highs=members.filter(s=>valid(s.peak)).length;
      return {kind,rows:members,n,total,avg:n?members.reduce((v,s)=>v+s.pct,0)/n:null,
        red:count('red'),green:count('green'),flat:n-count('red')-count('green'),ceiling:count('ceiling'),
        floor:snap.downMissing?null:count('floor'),deep:count('deep'),highs,faded:highs?count('faded'):null};
    }
    return {up:group('up'),broken:group('broken'),all:group('all')};
  }
  const exports={sample,bounds,switches};
  if(typeof module!=='undefined') module.exports=exports;
  else window.ImpactModel=exports;
})();
