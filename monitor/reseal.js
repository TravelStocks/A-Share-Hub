// The board pool supplies current status. Minute prices only describe transitions
// visible at minute resolution. Never infer an intraminute path from the final count.
(() => {
  'use strict';
  const positive=v=>Number.isFinite(v)&&v>0;
  const pct=(value,total)=>Number.isFinite(value)&&value>=0&&positive(total)?100*value/total:null;
  const cents=v=>Math.round(100*v);
  const session=new Map();
  for(let i=570;i<=900;i++){
    if(i>690&&i<780)continue;
    const time=String(Math.floor(i/60)).padStart(2,'0')+':'+String(i%60).padStart(2,'0');
    session.set(time,i-570-(i>=780?90:0)); // 11:30 and 13:00 share a trading minute.
  }
  function sameDayLine(d,s,line){
    return line&&line.code===s.code&&line.day===d.day&&/^\d{4}-\d\d-\d\d$/.test(d.day)&&
      Array.isArray(line.points)?line:null;
  }
  function trace(d,s,line,limit,events){
    const result={openedAt:null,backAt:null,lastOpenedAt:null,lastBackAt:null,
      minutes:null,openMinutes:null,reopened:null,asOf:null,elapsed:null,afterBack:null};
    if(!line||!positive(limit)||positive(line.limitUp)&&cents(line.limitUp)!==cents(limit))return result;
    const end=String(d.stamp||'').replace(/^(\d\d)(\d\d)$/,'$1:$2');
    if(!session.has(end))return result;

    const states=new Map(),ceiling=cents(limit);
    for(const point of line.points){
      if(!Array.isArray(point))continue;
      const [time,price]=point;
      if(!session.has(time)||time>end||time<(s.first||'').slice(0,5))continue;
      const firstNow=d.replay&&d.stamp!=='1500'&&time===(s.first||'').slice(0,5);
      const atLimit=positive(price)&&cents(price)<=ceiling?firstNow||cents(price)===ceiling:null;
      // Conflicting duplicates are a gap, not a pair of events.
      states.set(time,states.has(time)&&states.get(time)!==atLimit?null:atLimit);
    }
    let previous=null,first=null,last=null,previousMinute=null,secondOpen=null;
    for(const [time,minute] of session){
      const atLimit=states.get(time);
      if(atLimit==null)continue;
      if(previousMinute!==null&&minute-previousMinute>1){
        // A gap makes a duration/first return across it unknowable. Right-censor
        // the record at the last verified minute instead of counting a failure.
        if(first)break;
        previous=null;
      }
      result.asOf=time;
      previousMinute=minute;
      if(previous===true&&!atLimit){
        last={start:minute,end:null};
        if(!first){
          first=last;
          result.openedAt=time;
        }else if(secondOpen===null)secondOpen=minute;
        result.lastOpenedAt=time;
        result.lastBackAt=null;
        events.push({code:s.code,name:s.name,group:s.group,time,type:'炸板'});
      }else if(atLimit&&previous===false&&last&&last.end===null){
        last.end=minute;
        if(first===last)result.backAt=time;
        result.lastBackAt=time;
        events.push({code:s.code,name:s.name,group:s.group,time,type:'回封'});
      }
      previous=atLimit;
    }
    if(first){
      result.elapsed=previousMinute-first.start;
      result.minutes=(first.end??previousMinute)-first.start;
      result.openMinutes=(last.end??previousMinute)-last.start;
      if(first.end!==null){
        result.reopened=secondOpen!==null;
        result.afterBack=previousMinute-first.end;
        result.reopenMinutes=secondOpen!==null?secondOpen-first.end:null;
      }
    }
    return result;
  }

  // Use complete observation windows even for early successes, so recent events
  // cannot selectively enter the numerator while unresolved cases remain pending.
  function rate(rows,field,length,match){
    const mature=rows.filter(r=>r[field]>=length),n=mature.length;
    const hit=mature.filter(match).length;
    return {hit,n,pending:rows.length-n,pct:pct(hit,n)};
  }
  function summarize(rows){
    const opened=rows.filter(r=>r.openedAt);
    const back=opened.filter(r=>r.backAt);
    const sealed=rows.filter(r=>r.sealed).length;
    const windows={};
    for(const n of [5,10,30]){
      windows[n]=rate(opened,'elapsed',n,r=>r.backAt&&r.minutes<=n);
    }
    return {total:rows.length,sealed,broken:rows.length-sealed,pct:pct(sealed,rows.length),
      lines:rows.filter(r=>r.asOf).length,observed:opened.length,back:back.length,
      reopened:back.filter(r=>r.reopened).length,windows,
      stable10:rate(back,'afterBack',10,r=>r.reopenMinutes===null||r.reopenMinutes>10)};
  }

  function analyze(d,lines={}){
    const events=[],rows=[],byGroup=new Map(),seen=new Set();
    for(const s of d.stocks||[]){
      if(s.st||/^\*?ST/i.test(s.name)||!/^\d{6}$/.test(s.code)||seen.has(s.code))continue;
      const sealed=s.kind==='up'&&s.count>0;
      if(!sealed&&s.kind!=='broken')continue;
      seen.add(s.code);
      const group=s.group||'未分类';
      const line=sameDayLine(d,s,lines?.[s.code]);
      const limit=positive(s.limit)?s.limit:line?.limitUp;
      const gap=positive(limit)&&positive(s.price)&&s.price<=limit?(limit/s.price-1)*100:null;
      const row={...s,group,sealed,gap,limit:limit??null,
        fundPct:sealed?pct(s.fund,s.floatCap):null,capPct:sealed?pct(s.fund,s.cap):null,
        ...trace(d,{...s,group},line,limit,events)};
      rows.push(row);
      if(!byGroup.has(group))byGroup.set(group,[]);
      byGroup.get(group).push(row);
    }
    const groups=Array.from(byGroup,([group,list])=>({group,...summarize(list)}));
    groups.sort((a,b)=>b.pct-a.pct||b.total-a.total||a.group.localeCompare(b.group,'zh'));
    events.sort((a,b)=>b.time.localeCompare(a.time)||a.code.localeCompare(b.code));
    return {rows,groups,overall:summarize(rows),events};
  }
  if(typeof module!=='undefined')module.exports={analyze};
  else window.Reseal={analyze};
})();
