import {isDay} from './model.mjs';

// Session-local promise cache. Limit outstanding requests across rapid day changes.
const cache=new Map(),waiting=[];
let active=0;
async function limited(task){
  if(active<3)active++;
  else await new Promise(resolve=>waiting.push(resolve));
  try{return await task()}
  finally{
    if(waiting.length)waiting.shift()();
    else active--;
  }
}

const endpoint='https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param=';
const urlFor=(symbol,day,next)=>endpoint+symbol+',day,'+day+','+next+',3,';
const positive=n=>Number.isFinite(n)&&n>0;
const samePrice=(a,b)=>Math.abs(a-b)<.00001;
const failed=(code,reason,url='')=>({code,change:null,overlap:null,high:null,low:null,close:null,reason,url});

function bar(row){
  if(!Array.isArray(row)||!isDay(row[0]))throw Error('日线日期异常');
  const [open,close,high,low]=row.slice(1,5).map(Number);
  if(![open,close,high,low].every(positive)||low>Math.min(open,close)||high<Math.max(open,close))
    throw Error('日线价格异常');
  return {day:row[0],close,high,low};
}

async function readPair(symbol,day,next,today){
  const url=urlFor(symbol,day,next);
  if(cache.has(url))return cache.get(url);
  const job=limited(async()=>{
    let payload;
    try{
      const res=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:AbortSignal.timeout(8500)});
      if(!res.ok)throw Error();
      payload=await res.json();
    }catch{throw Error('日线暂不可用')}
    const data=payload?.data?.[symbol];
    // Never use the adjusted qfqday/hfqday series as a substitute.
    if(payload?.code!==0||!Array.isArray(data?.day))throw Error('缺少不复权日线');
    if(data.day.some(r=>!Array.isArray(r)||!isDay(r[0])))throw Error('日线日期异常');
    const rows=data.day.filter(r=>r[0]>=day&&r[0]<=next);
    if(rows.some(r=>r[0]>day&&r[0]<next))throw Error('归档间隔跨交易日');
    if(rows.length!==2||rows[0][0]!==day||rows[1][0]!==next)throw Error('两日行情不全');
    const pair=rows.map(bar);
    if(next===today){
      const qt=data.qt?.[symbol],stamp=qt?.[30];
      if(!/^\d{14}$/.test(stamp)||stamp.slice(0,8)!==today.replaceAll('-','')||stamp.slice(8)<'150000'
         ||!samePrice(+qt[3],pair[1].close))throw Error('今日收盘待确认');
    }
    return pair;
  });
  cache.set(url,job);
  try{return await job}
  catch(error){cache.delete(url);throw error}
}

export async function verifyDay(day,nextDay,rows){
  if(!rows.length)return [];
  const now=new Date(Date.now()+8*3600000).toISOString(),today=now.slice(0,10);
  const unavailable=(reason,url)=>rows.map(r=>failed(r.code,reason,url));
  if(!nextDay)return unavailable('暂无下一期归档');
  if(!isDay(day)||!isDay(nextDay)||nextDay<=day)return unavailable('归档日期异常');
  if(nextDay>today||nextDay===today&&now.slice(11,16)<'15:00')return unavailable('下一交易日未收盘');
  // A suspended stock can have consecutive bars even when archive days are
  // nonadjacent. Confirm the exchange calendar on an independent index first.
  const index='sh000001';
  try{await readPair(index,day,nextDay,today)}
  catch(e){return unavailable('交易日核对失败 · '+e.message,urlFor(index,day,nextDay))}
  return Promise.all(rows.map(async({code,close,lo,hi,boards})=>{
    if(typeof code!=='string'||!/^(60[0135]|688|00[0123]|30[01])\d{3}$/.test(code))return failed(code,'仅支持沪深 A 股');
    if(!positive(close))return failed(code,'缺少归档收盘价');
    const unpriced=positive(boards)&&lo==null&&hi==null;
    if(!unpriced&&(!positive(lo)||!positive(hi)||lo>hi))return failed(code,'缺少有效观察区间');
    const symbol=(code[0]==='6'?'sh':'sz')+code,url=urlFor(symbol,day,nextDay);
    try{
      const [from,to]=await readPair(symbol,day,nextDay,today);
      if(!samePrice(from.close,close))return failed(code,'归档收盘价不符',url);
      return {code,change:100*(to.close/from.close-1),overlap:unpriced?null:to.low<=hi&&to.high>=lo,
        high:to.high,low:to.low,close:to.close,reason:'',url};
    }catch(e){return failed(code,e.message,url)}
  }));
}
