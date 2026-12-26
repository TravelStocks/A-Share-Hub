import {isDay} from './model.mjs';

// Exchange holidays, in addition to weekends. Refresh with each annual notice.
// https://www.sse.com.cn/disclosure/dealinstruc/closed/
const closures={
  2026:[[101,103],[215,223],[404,406],[501,505],[619,621],[925,927],[1001,1007]],
  2027:[[101,103],[205,213],[403,405],[501,505],[609,609],[915,915],[1001,1007]]
};
function session(hm){
  if(hm>='0930'&&hm<'1130')return 1;
  if(hm>='1300'&&hm<'1500')return 2;
  return 0;
}
function current(ms){
  const local=new Date(ms+28800000),iso=local.toISOString(),day=iso.slice(0,10);
  const mmdd=100*(local.getUTCMonth()+1)+local.getUTCDate(),ranges=closures[local.getUTCFullYear()];
  if(!ranges||local.getUTCDay()%6===0||ranges.some(([a,b])=>mmdd>=a&&mmdd<=b))return null;
  const period=session(iso.slice(11,16).replace(':',''));
  return period?{day,period}:null;
}
const loadParser=async()=>(await import('../../Wujiang-Moon/feeds.mjs')).parseQT;

// Prices only. A snapshot is never converted into a hypothetical order or signal.
export async function watchQuotes(records,nowMs=Date.now(),getParser=loadParser){
  const out=new Map();
  try{
    const started=performance.now(),now=current(nowMs);
    if(!now)return out;
    const expected=new Map();
    for(const record of records){
      if(record?.target!==now.day||!isDay(record.day)||record.day>=record.target)continue;
      for(const {code,close} of record.rows||[]){
        if(typeof code!=='string'||!/^(60[0135]|688|00[0123]|30[01])\d{3}$/.test(code))continue;
        // A map keyed only by ticker must not conflate conflicting reference prices.
        if(!Number.isFinite(close)||close<=0||expected.has(code)&&expected.get(code)!==close)expected.set(code,null);
        else expected.set(code,close);
      }
    }
    const symbols=[...expected].filter(([,close])=>close!==null).map(([c])=>(c[0]==='6'?'sh':'sz')+c);
    if(!symbols.length)return out;
    const parseQT=await getParser(),quotes={};
    for(let i=0;i<symbols.length;i+=60){
      if(!current(nowMs+performance.now()-started))return new Map();
      const res=await fetch('https://qt.gtimg.cn/q='+symbols.slice(i,i+60).join(','),{
        signal:AbortSignal.timeout(7500),credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer'
      });
      if(!res.ok)return new Map();
      Object.assign(quotes,parseQT(new TextDecoder('gb18030').decode(await res.arrayBuffer())));
    }
    const checked=nowMs+Math.floor(performance.now()-started);
    if(current(checked)?.period!==now.period)return out;
    for(const symbol of symbols){
      const code=symbol.slice(2),q=quotes[symbol];
      if(q?.day!==now.day||q.code!==code||!/^([01]\d|2[0-3])[0-5]\d[0-5]\d$/.test(q.time)
        ||session(q.time.slice(0,4))!==now.period)continue;
      const time=q.time.slice(0,2)+':'+q.time.slice(2,4)+':'+q.time.slice(4);
      const age=checked-Date.parse(now.day+'T'+time+'+08:00');
      if(age<0||age>150000||![q.open,q.low,q.high,q.prev,q.close,q.change].every(Number.isFinite)
        ||q.low<=0||q.open<q.low||q.open>q.high||q.close<q.low||q.close>q.high
        ||Math.abs(q.prev-expected.get(code))>.00001||Math.abs(q.change-(q.close/q.prev-1)*100)>.03)continue;
      out.set(code,{price:q.close,change:q.change,time});
    }
    return out;
  }catch{return new Map()}
}
