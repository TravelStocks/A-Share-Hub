// The source's market-summary grid has 15 auction slots before 09:30.
// Both 11:30 and 13:00 are observations, with zero trading time between them.
(() => {
  'use strict';
  const times = [];
  for (let m=570; m<=900; m++) {
    if (m>690 && m<780) continue;
    times.push(String(Math.floor(m/60)*100 + m%60).padStart(4,'0'));
  }
  const fields = ['ZT','DT','ZBJS','SZ','XD'];
  const marketFields = [...fields,'DPLN','ZHULI'];
  // The raw turnover feed skips 13:00 even as it grows in a live session.
  // Keep 11:30 cumulative turnover for that slot without advancing to 13:01.
  // Fully expanded archives and replay frames already include both ticks.
  function alignTrend(key,raw){
    if(!Array.isArray(raw))return [];
    if(key!=='DPLN'||raw.length<136||raw.length>=times.length+15)return raw;
    return [...raw.slice(0,136),raw[135],...raw.slice(136)];
  }
  const definitions = [
    {key:'ZT',name:'涨停',unit:'家',inverse:false},
    {key:'DT',name:'跌停',unit:'家',inverse:true},
    {key:'FB',name:'封板率',unit:'%',inverse:false},
    {key:'breadth',name:'上涨占比',unit:'%',inverse:false}
  ];
  const validDay = d => typeof d==='string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
    Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10)===d;
  const present = Number.isFinite;
  function before(i) {
    const j=i-(i>120?1:0)-15;
    return j<0 ? -1 : j+(j>120?1:0);
  }
  function values(trend,i) {
    if(i<0)return [null,null,null,null];
    const [up,down,open,rising,falling]=fields.map(k=>{
      const value=trend?.[k]?.[i];
      return Number.isSafeInteger(value)&&value>=0?value:null;
    });
    // Derive the ratios from the same tick. The provider's independent FB
    // series can differ from the counts observed during that minute.
    const ratio=(a,b)=>a!==null&&b!==null&&a+b>0?100*a/(a+b):null;
    return [up,down,ratio(up,open),ratio(rising,falling)];
  }
  function session(snap,history,stamp) {
    const i=times.indexOf(stamp),limit=times.indexOf(snap?.stamp);
    const valid=validDay(snap?.day)&&i>=0&&i<=limit;
    const dates=valid?Object.keys(history||{}).filter(day=>validDay(day)&&day<snap.day)
      .sort().slice(-20):[];
    return {index:valid?i:-1,dates,trend:snap?.trend,history};
  }
  function point(input,i) {
    const current=values(input.trend,i<0?-1:i+15);
    const days=[],samples=[];
    if(i>=0)for(const day of input.dates){
      const row=values(input.history[day],i);
      if(row.every(present)){days.push(day);samples.push(row)}
    }
    const n=samples.length;
    const metrics=definitions.map((spec,k)=>{
      const value=current[k];
      let percentile=null,rank=null;
      if(n>=3&&present(value)){
        // An equal observation gets half credit, including repeated zeros.
        const count=samples.reduce((sum,row)=>sum+(row[k]===value?0.5:row[k]<value?1:0),0);
        percentile=100*count/n;
        rank=spec.inverse?100*(n-count)/n:percentile;
      }
      return {...spec,value,n,percentile,rank};
    });
    const score=metrics.every(m=>present(m.rank))?metrics.reduce((sum,m)=>sum+m.rank,0)/4:null;
    return {days,n,metrics,score};
  }

  function describe(score,previous,change,metrics){
    if(score<=15)return ['冰点','综合分不高于 15，处于历史同期低位'];
    if(score>=85)return ['高潮','综合分达到 85，处于历史同期高位'];
    if(present(change)&&previous<=40&&change>=10)
      return ['修复','15 分钟前不高于 40，现已回升至少 10 分'];
    if(present(change)&&previous>=60&&change<=-10)
      return ['分歧','15 分钟前达到 60，现已回落至少 10 分'];
    if(score<=40)return ['退潮','综合分不高于 40，市场强度偏低'];
    if(score>=60)return ['发酵','综合分达到 60，市场强度偏高'];
    const ranks=metrics.map(m=>m.rank);
    if(Math.max(...ranks)-Math.min(...ranks)>=50)
      return ['分歧','综合分居中，各指标强弱分相差至少 50 分'];
    return ['中性','综合分介于 40 与 60 之间，各指标强弱分差小于 50 分'];
  }

  function analyze(snap,history,stamp=snap?.stamp){
    const input=session(snap,history,stamp),i=input.index,j=before(i);
    const {score,metrics,n,days}=point(input,i);
    const earlier=point(input,j),previous=earlier.score;
    const comparable=days.join(',')===earlier.days.join(',');
    const change=present(previous)&&present(score)&&comparable ? score-previous : null;
    metrics.forEach((m,k)=>{
      m.prev=earlier.metrics[k].value;
      m.delta=present(m.prev)&&present(m.value)?m.value-m.prev:null;
    });
    const [phase,reason]=i<0 ? ['暂无数据','尚未取得该交易分钟的汇总']
      : n<3 ? ['样本不足','至少需要 3 个更早交易日的同分钟数据']
      : score===null ? ['暂无数据','同分钟的市场汇总不完整']
      : describe(score,previous,change,metrics);
    return {day:snap?.day,stamp,phase,score,previous,previousStamp:times[j]??null,
      change,n,days,provisional:n<10,reason,metrics};
  }

  function series(snap,history,stamp=snap?.stamp){
    const input=session(snap,history,stamp);
    return times.map((_,i)=>i<=input.index?point(input,i).score:null);
  }
  const api={analyze,series,times,fields,marketFields,alignTrend,validDay};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else window.MarketCycle=api;
})();
