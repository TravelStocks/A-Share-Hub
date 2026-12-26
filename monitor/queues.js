// One observed, non-negative amount per trading minute. -1 means open,
// null means sealed with an unknown amount and undefined means unobserved.
(() => {
  'use strict';
  const node=typeof module==='object'&&module.exports;
  const {times,idx,clock}=node?require('./pulse-model.js'):window.PulseModel;
  const valid=Number.isFinite;
  const amount=n=>valid(n)&&n>=0;
  const pct=(a,b)=>amount(a)&&valid(b)&&b>0?100*a/b:null;
  const limits={1:30,3:40,5:50};
  const minute=t=>String(t||'').slice(0,5).replace(':','');
  const hhmmss=t=>t.length===5?t+':00':t;
  const visible=(t,stamp)=>/^\d\d:[0-5]\d(?::[0-5]\d)?$/.test(t)&&minute(t)<=stamp&&
    (idx(minute(t))>=0||minute(t)>='0925'&&minute(t)<'0930');

  function transitions(d,s,samples,events){
    const raw=[];
    function add(type,time,source){
      if(!visible(time,d.stamp)||minute(time)<minute(s.first))return;
      if(type!=='首封'&&s.first&&hhmmss(time)<hhmmss(s.first))return;
      raw.push({type,time:hhmmss(time),source,i:idx(minute(time))});
    }
    add('首封',s.first,'板池');
    if(s.kind==='up'&&s.count>0&&s.last!==s.first)add('回封',s.last,d.replay&&d.stamp!=='1500'?'分钟重建':'板池');
    for(const e of events)add(e.label,e.time,e.source||'盘口');
    for(let i=1;i<samples.length;i++){
      const a=samples[i-1],b=samples[i];
      if(a===undefined||b===undefined||(a===-1)===(b===-1))continue;
      add(b===-1?'炸板':'回封',clock(times[i]),'封单快照');
    }
    // A quoted pool change may be confirmed by the next minute close. Count
    // an additional opening only when an intervening reseal was observed.
    raw.sort((a,b)=>a.time.localeCompare(b.time));
    const sequence=[];
    for(const e of raw){
      const last=sequence.at(-1);
      if(last?.type===e.type){
        if(e.i-last.i<=1&&/分钟|快照/.test(last.source)&&!/分钟|快照/.test(e.source))sequence[sequence.length-1]=e;
        continue;
      }
      sequence.push(e);
    }
    let prev=null;
    for(const e of sequence){
      if(e.type!=='炸板'||e.i<0)continue;
      if(prev!==null&&e.i>prev)e.interval=e.i-prev;
      prev=e.i;
    }
    return sequence;
  }

  function analyze(d,tape={},events=[]){
    const end=idx(d.stamp),rows=[],byCode=new Map(),seen=new Set();
    for(const e of events){
      if(e.target!=='stock'||!['炸板','回封'].includes(e.label)||e.day&&e.day!==d.day)continue;
      if(!byCode.has(e.value))byCode.set(e.value,[]);
      byCode.get(e.value).push(e);
    }
    for(const s of d.stocks||[]){
      if(!['up','broken'].includes(s.kind)||s.st||/^\*?ST/i.test(s.name)||!/^\d{6}$/.test(s.code)||seen.has(s.code))continue;
      if(s.first&&minute(s.first)>d.stamp)continue;
      seen.add(s.code);
      const sealed=s.kind==='up';
      const raw=(!tape.day||tape.day===d.day)&&tape.ranks?.get(s.code)||[];
      const samples=times.map((t,i)=>{
        const p=raw[i];
        return i<=end&&t>=minute(s.first)&&(p===-1||p===null||amount(p))?p:undefined;
      });
      // Lunch shares one chart index. A morning sample is not an afternoon snapshot.
      const current=sealed&&amount(s.fund)?s.fund:
        sealed&&end>=0&&d.stamp!=='1300'&&amount(samples[end])?samples[end]:null;
      if(end>=0&&d.stamp!=='1300')samples[end]=sealed?current:-1;
      const sequence=transitions(d,s,samples,byCode.get(s.code)||[]);
      const opens=sequence.filter(e=>e.type==='炸板');
      const counts=samples.filter(amount);
      const peak=counts.length>=2?Math.max(...counts):null;
      const peakTime=peak==null?null:clock(times[samples.indexOf(peak)]);
      const moves={},warnings=[];
      for(const n of [1,3,5]){
        const start=end-n,base=samples[start];
        const comparable=sealed&&d.stamp!=='1300'&&start>=0&&base>0&&
          samples.slice(start,end+1).every(amount)&&
          !sequence.some(e=>e.type!=='首封'&&e.i>start);
        const delta=comparable?current-base:null;
        const change=comparable?100*delta/base:null;
        moves[n]={delta,change};
        if(comparable&&change<=-limits[n])warnings.push(n);
      }
      // Pair the final observed return with the last sealed minute before
      // that same break. Never fill a hole or borrow an earlier recovery.
      let recovery=null;
      if(sealed&&d.stamp!=='1300'){
        const last=samples.lastIndexOf(-1),back=last+1;
        let first=last;
        while(first>0&&samples[first-1]===-1)first--;
        if(first>0&&samples[first-1]>0&&amount(samples[back])&&
          !sequence.some(e=>e.i>back||e.i===back&&e.type==='炸板')){
          recovery={before:samples[first-1],after:samples[back],time:clock(times[back]),
            beforeTime:clock(times[first-1]),pct:pct(samples[back],samples[first-1])};
        }
      }
      const intradayReplay=d.replay&&d.stamp!=='1500';
      rows.push({...s,current,sequence,opens,peak,peakTime,moves,warnings,recovery,sealed,
        samples,observations:counts.length,comparable:valid(moves[1].change),
        floatPct:intradayReplay?null:pct(current,s.floatCap),amountPct:intradayReplay?null:pct(current,s.amount)});
    }
    rows.sort((a,b)=>Number(!!b.warnings.length)-Number(!!a.warnings.length)||Number(b.sealed)-Number(a.sealed)||
      Number(b.comparable)-Number(a.comparable)||(b.count||0)-(a.count||0)||(b.current||0)-(a.current||0)||a.code.localeCompare(b.code));
    return {rows,warnings:rows.filter(s=>s.warnings.length),covered:rows.filter(s=>s.comparable).length,
      sealed:rows.filter(s=>s.sealed).length,limits};
  }

  function chart(d,row,line){
    if(row.observations>=2){
      const points=row.samples.map(x=>amount(x)?x/1e4:null);
      points.splice(121,0,null);
      return {points,label:'封单额',unit:'万',precision:0,c:'red'};
    }
    if(!line||line.code!==row.code||line.day!==d.day||!Array.isArray(line.points))return null;
    const limit=row.limit||line.limitUp;
    if(!valid(limit)||limit<=0||line.limitUp>0&&Math.round(100*line.limitUp)!==Math.round(100*limit))return null;
    const points=Array(242).fill(null);
    for(const point of line.points){
      if(!Array.isArray(point))continue;
      const [t,p]=point;
      if(!visible(t,d.stamp)||!valid(p)||p<=0||p>limit)continue;
      const k=minute(t),i=idx(k);
      if(i>=0)points[i+(k>='1300'?1:0)]=100*(p/limit-1);
    }
    if(!points.some(valid))return null;
    return {points,label:'相对涨停价',unit:'%',precision:2,c:'blue'};
  }

  const api={analyze,chart,limits};
  if(node)module.exports=api;else window.QueueModel=api;
})();
