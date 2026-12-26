// Minute-end reconstruction. Never carry a stale observation across a gap.
// Limit prices are exchange-day constants. Membership, last seal, turnover,
// market caps and the total number of opens at the close are not intraday data.
(() => {
  'use strict';
  const valid = Number.isFinite;
  const positive = n => valid(n) && n > 0;
  const height = n => Number.isInteger(n) && n > 0;
  const cents = n => Math.round(n * 100);
  const allowed = s => s && typeof s.code==='string' && /^\d{6}$/.test(s.code) && !s.st && !/^\*?ST/i.test(s.name);
  const minutes = [];
  for(let m=570;m<=900;m++){
    if(m>690 && m<780)continue;
    minutes.push(String(Math.floor(m/60)*100+m%60).padStart(4,'0'));
  }
  const times = minutes.map(t=>t.slice(0,2)+':'+t.slice(2));
  const indices = new Map(times.map((t,i)=>[t,i]));

  function prior(rows, day){
    const list = Array.isArray(rows) ? rows : rows?.rows;
    if(!Array.isArray(list) || (rows.day && rows.day!==day) || (rows.prevDay && rows.prevDay>=day))
      return ()=>null;
    const pool = new Map(list.filter(x=>allowed(x)&&x.kind==='up').map(x=>[x.code,x.boards]));
    const complete = Array.isArray(rows) ? list.length>0 : pool.size===rows.counts?.up;
    return code => pool.has(code) ? (height(pool.get(code))?pool.get(code)+1:null) : complete?1:null;
  }

  function summary(stocks,source,missing=0){
    let up=0,broken=0,down=0,queues=0,levels=0;
    for(const s of stocks){
      if(!allowed(s))continue;
      if(s.kind==='up'){
        up++;
        if(valid(s.fund) && s.fund>=0)queues++;
        if(height(s.boards))levels++;
      }else if(s.kind==='broken')broken++;
      else if(s.kind==='down')down++;
    }
    const observed=up+broken;
    return {source,up,broken,down,touched:observed+missing,missing,observed,queues,levels};
  }

  function at(snapshot, lines, stamp, frames, priorRows, useClose=true){
    const end=minutes.indexOf(stamp), day=snapshot?.day;
    if(end<0 || !/^\d{4}-\d\d-\d\d$/.test(day) || !Array.isArray(snapshot?.stocks) ||
       (snapshot.stamp && stamp>snapshot.stamp)){
      return {stocks:[],events:[],coverage:summary([],'missing'),downMissing:true};
    }
    if(useClose && stamp==='1500' && snapshot.stamp==='1500'){
      const stocks=snapshot.stocks;
      return {stocks,events:snapshot.events||[],coverage:summary(stocks,'close'),downMissing:!!snapshot.downMissing};
    }

    const source=frames?.day && frames.day!==day ? null : frames?.frames||frames;
    const tape=minutes.slice(0,end+1).map(t=>source?.[t]);
    const boards=prior(priorRows,day),stocks=[],events=[];
    const unique=new Map(),excluded=new Set();
    for(const s of snapshot.stocks){
      if(!allowed(s)){if(s?.code)excluded.add(s.code);continue}
      if(!unique.has(s.code)||s.first)unique.set(s.code,s);
    }
    // A time-stamped queue can supply a missing pool member even without a price line.
    for(const code of Object.keys(tape[end]||{})){
      if(!unique.has(code)&&!excluded.has(code)&&/^\d{6}$/.test(code))unique.set(code,{code,name:code});
    }
    // A down stock's primary concept is picked by relative sector strength.
    // Do not import the closing winner when the minute's ranking was different.
    const key=t=>String(t||'').trim().replace(/概念$/,'').toLowerCase();
    const strengths=new Map((snapshot.sectors||[]).map(x=>[key(x.name),x.line?.[stamp]]));
    const strength=t=>valid(strengths.get(key(t)))?Math.abs(strengths.get(key(t))):-1;
    let missing=0,hasLowerQuotes=false;
    for(const s of unique.values()){
      const code=s.code,name=s.name||code;
      const raw=lines?.[code];
      const line=raw?.day===day && raw.code===code && Array.isArray(raw.points) ? raw : null;
      const upper=positive(line?.limitUp)?line.limitUp:
        s.kind!=='down'&&positive(s.limit)?s.limit:null;
      const lower=positive(line?.limitDown)?line.limitDown:
        s.kind==='down'&&positive(s.limit)?s.limit:null;
      const validFirst=/^09:2[5-9](?::[0-5]\d)?$/.test(s.first) ||
        (/^\d\d:\d\d(?::[0-5]\d)?$/.test(s.first)&&indices.has(s.first.slice(0,5)));
      const known=validFirst && s.first.slice(0,5)<=times[end] ? s.first : '';
      const prices=[];
      for(const point of line?.points||[]){
        if(!Array.isArray(point))continue;
        const [time,price]=point,i=indices.get(time);
        if(i==null || i>end)continue;
        const bad=!positive(price)||(upper&&cents(price)>cents(upper))||(lower&&cents(price)<cents(lower));
        prices[i]=(bad||(i in prices && prices[i]!==price))?null:price;
      }

      const tags=Array.isArray(s.tags)?s.tags.filter(t=>typeof t==='string'&&t):[];
      const group=(s.kind==='down'&&tags.length?tags.reduce((a,b)=>strength(b)>strength(a)?b:a):s.group)||tags[0]||'未分类';
      const event=(time,type,source='分钟重建')=>events.push({code,name,group,time,type,source});
      const base={code,name,st:false,group,tags,industry:s.industry||'',reason:'',
        amount:null,cap:null,floatCap:null,rebid:null,bidTime:null};
      const pct=p=>positive(p)&&positive(line?.prev)?100*(p/line.prev-1):null;

      let first='',last='',count=0,sealed=null,previous=null,lastKnown=null;
      let floor=false,floorLast='',priorFloor=null,floorOpens=0;
      let fund=null,price=null;
      for(let i=0;i<=end;i++){
        const t=times[i],amount=tape[i]?.[code];
        const measured=amount===null || amount===-1 || (valid(amount)&&amount>=0);
        const p=prices[i];
        const quote=positive(p);
        // Frames describe the pool at an actual observation within the minute.
        // If a quote disagrees, never attach the other state's price to the row.
        // The minute quote can precede a first seal timestamped to the second.
        // A lower price in that same minute is not proof of a subsequent opening.
        const firstNow=!first&&known&&known.slice(0,5)===t;
        const state=measured ? amount!==-1 : quote&&upper ? !!firstNow||cents(p)===cents(upper) : null;
        // A brief touch of the limit before an official first seal is not a seal.
        if(!first && ((known && known.slice(0,5)<=t)||measured||(!validFirst&&state===true))){
          first=known&&known.slice(0,5)<=t?known:t;
          event(first,'涨停',first===known?'板池':'分钟重建');
        }
        sealed=first?state:null;
        if(sealed!=null){
          if(!sealed && lastKnown!==false){
            count++;
            if(previous===true)event(t,'炸板');
          }
          if(sealed && previous!==true){
            // No exact return time can be inferred from a discontinuous series.
            const justOpened=lastKnown===null && (i===0 || first.slice(0,5)===t);
            last=previous===false?t:justOpened?first:'';
            if(previous===false)event(t,'回封');
          }
          lastKnown=sealed;
        }
        previous=sealed;
        floor=quote && lower && cents(p)===cents(lower) && state!==true;
        if(floor && !priorFloor){
          floorLast=i===0||priorFloor===false?t:'';
          if(floorLast)event(t,'跌停');
        }
        if(!floor && quote && priorFloor){
          floorOpens++;
          event(t,'翘板');
        }
        priorFloor=quote?!!floor:null;
        if(i===end){
          if(quote&&lower)hasLowerQuotes=true;
          fund=measured&&sealed?amount:null;
          price=sealed?upper:quote&&(!upper||cents(p)!==cents(upper))?p:null;
        }
      }
      if(first && sealed===null)missing++;
      if(sealed!==null){
        stocks.push({...base,kind:sealed?'up':'broken',first,last:sealed?last:'',limit:upper,
          count,price,pct:pct(price),fund,boards:sealed?boards(code):0});
      }
      if(floor)stocks.push({...base,kind:'down',first:'',last:floorLast,limit:lower,
        count:floorOpens,price:lower,pct:pct(lower),fund:null,boards:null});
    }
    // The source is ordered by information available only at the close.
    stocks.sort((a,b)=>b.last.localeCompare(a.last)||a.code.localeCompare(b.code));
    events.sort((a,b)=>b.time.localeCompare(a.time)||a.code.localeCompare(b.code));
    return {stocks,events,coverage:summary(stocks,'minute',missing),downMissing:!!snapshot.downMissing||!hasLowerQuotes};
  }
  const api={at};
  if(typeof module!=='undefined')module.exports=api;
  else window.ReplayStocks=api;
})();
