'use strict';
// All amounts are CNY, volumes are lots of 100 units and percentages are in points.
(function(root){
  const defaults=Object.freeze({multiple:8,amount:6000,sync:2,sweep:55,dump:45,support:10000,fair:99.9,weak:-0.5});
  const pad=x=>String(x).padStart(2,'0');
  const times=Array.from({length:241},(_,i)=>{
    const m=570+i+(i>120?90:0);
    return pad(Math.floor(m/60))+':'+pad(m%60);
  });
  const labels=new Map();
  times.forEach((s,i)=>{labels.set(s,i);labels.set(s.replace(':',''),i)});
  function slot(t){return labels.get(t)??-1}
  function clock(i){return times[i]??''}
  const valid=x=>Number.isFinite(x)&&x>=0;
  const pct=(a,b)=>a>0&&b>0?(a/b-1)*100:null;
  function median(values){
    if(values.length<3)return null;
    values.sort((a,b)=>a-b);
    return values.length===3?values[1]:(values[1]+values[2])/2;
  }

  // Bucket labels are minute-end times. Lunch separates the two trading sessions.
  function buckets(period){
    const bins=[[0,0]];
    for(const start of [1,121]){
      const limit=start===1?120:237;
      for(let i=start;i<=limit;i+=period)bins.push([i,Math.min(limit,i+period-1)]);
    }
    for(let i=238;i<=240;i+=period)bins.push([i,Math.min(240,i+period-1)]);
    return bins;
  }
  function tape(day){
    const rows=Array(241);
    let last=-1;
    for(const point of day?.points||[]){
      const [time,price,volume,amount]=point;
      const i=slot(time);
      if(i<0||!valid(price)||!valid(volume)||!valid(amount))continue;
      rows[i]=point;
      last=Math.max(last,i);
    }
    return {rows,last};
  }
  function samples(days,code){
    const start=Date.parse(days[0]?.date);
    const seen=new Set(),hist=[];
    for(const d of days.slice(1)){
      const age=start-Date.parse(d.date);
      if(!(age>0&&age<=21*86400000)||seen.has(d.date))continue;
      const h=tape(d.funds?.[code]);
      if(h.last!==240||!h.rows[0])continue;
      seen.add(d.date);
      hist.push(h.rows);
      if(hist.length===4)break;
    }
    return hist;
  }
  function volumes(history,begin,end){
    const result=[];
    for(const rows of history){
      let total=0;
      for(let i=begin;i<=end;i++){
        if(!rows[i]){total=null;break}
        total+=rows[i][2];
      }
      if(total!==null)result.push(total);
    }
    return result;
  }
  function flowTape(flow){
    const rows=Array(241);
    for(const p of flow?.points||[]){
      const i=slot(p[0]);
      if(i>=0&&valid(p[1])&&valid(p[2])&&valid(p[3]))rows[i]=p;
    }
    return rows;
  }
  function classify(bar,rules){
    const {buyPct,price,prev,average,dailyPct,amount}=bar;
    if(buyPct!==null){
      if(buyPct>=rules.sweep)return '主动扫货';
      if(dailyPct!==null&&dailyPct<=0&&amount>=rules.support*10000&&
         buyPct>=rules.dump&&average>0&&price>=average*rules.fair/100)return '托底承接';
      if(buyPct<=rules.dump&&prev>0&&average>0&&average<prev)return '主动砸盘';
    }else if(prev>0&&average>0){
      if(average>prev)return '主动扫货';
      if(average<prev&&price<prev)return '主动砸盘';
    }
    return '放量分歧';
  }
  function buildFund(meta,days,bins,rules,flow,cut){
    const {code,name,index}=meta;
    const current=days[0]?.funds?.[code];
    const {rows,last}=tape(current);
    const prev=current?.prev>0?current.prev:null;
    const history=samples(days,code),flows=flowTape(flow);
    const bars=[],events=[];
    let total=0,lots=0,prevPrice=prev,streak=0;
    for(const [begin,end] of bins){
      if(begin>last)break;
      const right=Math.min(last,end);
      let volume=0,amount=0,buy=0,sell=0,unknown=0,coverage=0,points=0;
      for(let i=begin;i<=right;i++){
        const row=rows[i];
        if(!row)continue;
        points++;volume+=row[2];amount+=row[3];
        const src=flows[i];
        if(src){coverage++;buy+=src[1];sell+=src[2];unknown+=src[3]}
      }
      total+=amount;lots+=volume;
      const price=rows[right]?.[1]||null;
      if(!price){prevPrice=null;streak=0;continue}
      const complete=points===end-begin+1&&end<=cut;
      const sample=volumes(history,begin,end);
      const base=median(sample),multiple=base>0?volume/base:null;
      const eligible=begin>=1&&end<=237&&base>0;
      const alert=eligible&&complete&&volume>0&&multiple>=rules.multiple&&amount>=rules.amount*10000;
      const buyPct=coverage===points&&buy+sell>0?100*buy/(buy+sell):null;
      const fallback=buyPct===null;
      if(begin===121)streak=0;
      streak=alert?streak+1:0;
      const bar={code,name,index,start:clock(begin),time:clock(right),slot:right,
        price,prev:prevPrice,volume,amount,average:volume?amount/volume/100:null,avg:lots?total/lots/100:null,
        pct:pct(price,prevPrice),dailyPct:pct(price,prev),base,count:sample.length,multiple,
        buyPct,fallback,buy:fallback?null:buy,sell:fallback?null:sell,unknown:coverage===points?unknown:null,
        eligible,complete,alert,sync:0,streak,clue:false};
      bar.signal=classify(bar,rules);
      bar.buyer=bar.signal==='主动扫货'||bar.signal==='托底承接';
      bar.weakSupport=bar.signal==='托底承接'&&bar.dailyPct<=rules.weak;
      if(alert)events.push(bar);
      bars.push(bar);prevPrice=price;
    }
    const price=bars.at(-1)?.price??null;
    return {...meta,prev,price,pct:pct(price,prev),amount:total,volume:lots,bars,events,last:clock(last),samples:history.length};
  }

  function build(days,funds,period=1,settings={},flows=null){
    const step=Number(period);
    if(![1,5,15].includes(step))throw RangeError('量柱周期可选 1、5 或 15 分钟');
    const rules={...defaults,...settings},bins=buckets(step);
    const date=days[0]?.date;
    const cutoff=days[0]?.closedUntil;
    const cut=cutoff==null?240:Number.isInteger(cutoff)?cutoff:slot(cutoff);
    const directions=flows?.date===date?flows?.funds:null;
    const rows=funds.map(meta=>buildFund(meta,days,bins,rules,directions?.[meta.code],cut));
    const events=rows.flatMap(f=>f.events).sort((a,b)=>b.slot-a.slot||b.amount-a.amount);
    const counts=Array(241).fill(0),buyers=Array(241).fill(0);
    for(const bar of events){
      counts[bar.slot]++;
      if(bar.buyer)buyers[bar.slot]++;
    }
    for(const bar of events){
      bar.sync=counts[bar.slot];
      bar.synchronous=bar.sync>=rules.sync;
      bar.buyCount=buyers[bar.slot];
      bar.clue=bar.buyer&&(bar.buyCount>=rules.sync||(bar.multiple>=10&&bar.amount>=100000000));
    }
    return {date,funds:rows,events,period:step,settings:rules};
  }
  // Allow one missed trading minute, never join the two sessions over lunch.
  function waves(events,period=1){
    const blocks=[];
    for(const e of events){
      const prev=blocks.at(-1)?.at(-1);
      if(!prev||e.code!==prev.code||e.slot<=prev.slot||e.slot-prev.slot>period+1||
          (prev.slot<=120&&e.slot>120))blocks.push([]);
      blocks.at(-1).push(e);
    }
    return blocks;
  }

  function direction(bars){
    const sampled=bars.filter(b=>b.complete&&!b.fallback&&b.buy+b.sell>0&&b.average>0);
    const buy=sampled.reduce((a,b)=>a+b.buy,0);
    const sell=sampled.reduce((a,b)=>a+b.sell,0);
    // Recover estimated traded units from per-minute CNY and minute VWAP.
    const bought=sampled.reduce((a,b)=>a+b.buy/b.average,0);
    const units=sampled.reduce((a,b)=>a+(b.buy+b.sell)/b.average,0);
    return {count:sampled.length,net:buy-sell,pct:units>0?100*bought/units:null};
  }

  function leaders(funds,holdings){
    return ['沪深300','上证50','中证500','中证1000','科创50','创业板指'].map(index=>
      funds.filter(f=>f.index===index&&f.bars.length)
        .sort((a,b)=>Number(!!holdings[b.code])-Number(!!holdings[a.code])||b.amount-a.amount)[0]
    ).filter(Boolean);
  }
  const api=Object.freeze({build,clock,slot,defaults,waves,direction,leaders});
  root.ETFModel=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
