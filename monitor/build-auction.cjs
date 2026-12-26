// Rebuild missing opening observations from the dated market archives. A
// current quote or previous close is never used as a historical opening match.
'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const {archiveURL,validQuote,extract,merge}=require('./auction.js');
global.window=global;
require('./hub-curves.js');
const root='https://travelstocks.github.io/A-Share-Market-Radar/history/';
const pmURL='https://ds.duanxianxia.com/vendor/stockdata/pmlive.json';
const file=path.join(__dirname,'impact-data','auction.json');
const dayOK=d=>/^\d{4}-\d\d-\d\d$/.test(d);
const numeric=n=>(typeof n==='number'||typeof n==='string'&&n.trim())&&Number.isSafeInteger(+n)&&+n>=0?+n:null;
const fields=['SZ','XD','ZT','DT'];

async function read(url,timeout=14000){
  const response=await fetch(url,{credentials:'omit',signal:AbortSignal.timeout(timeout)});
  if(!response.ok)throw Error('HTTP '+response.status);
  let buf=Buffer.from(await response.arrayBuffer());
  if(buf[0]===31&&buf[1]===139)buf=zlib.gunzipSync(buf);
  return JSON.parse(buf);
}
function snapshot(day,d,pm,next,quote){
  if(!dayOK(day)||d?.day!==day||d.stamp!=='1500')throw Error('Mismatched market archive');
  const row=extract(d);
  if(!fields.every(k=>Number.isFinite(row.series[k][10])))throw Error('No 09:25 observation');
  if(pm?.date===day&&fields.every(k=>numeric(pm.now?.[k]?.[10])===row.series[k][10])){
    for(const k of ['JJFD','ZTJE']){
      const line=pm.now[k];
      if(Array.isArray(line))row.series[k]=row.series[k].map((v,i)=>i===10||k==='JJFD'?v??numeric(line[i]):null);
    }
  }
  // The following session's comparison carries the preceding auction's queue
  // as a scalar. Check the previous trading date, all four closing counts and
  // both auction counts. Its ZTJE is a closing total and is never imported.
  const c=next?.comparison;
  if(c&&next.prevDay===day&&next.day>day&&next.stamp==='1500'&&
    fields.every(k=>numeric(c[k])!==null&&numeric(c[k])===numeric(d.trend[k].at(-1)))&&
    numeric(c.JJYZ)===row.series.ZT[10]&&numeric(c.JJDT)===row.series.DT[10]){
    row.series.JJFD[10]??=numeric(c.JJFD);
  }
  if(validQuote(quote,day))row.quote=quote;
  return row;
}

async function run(){
  const doc=fs.existsSync(file)?JSON.parse(fs.readFileSync(file,'utf8')):{};
  const dates=(await read(root+'index.json')).map(s=>s.day).filter(dayOK).sort().reverse();
  if(!dates.length)throw Error('No trading sessions');
  const queue=dates.filter((day,i)=>!doc[day]||i===0||i<5&&(
    doc[day].series.JJFD[10]===null||!doc[day].quote&&day>='2026-12-28'));
  const pm=await read(pmURL).catch(()=>null);
  const cache=new Map();
  function market(day){
    const url=root+day+'.json.gz';
    if(!cache.has(day))cache.set(day,read(url,25000).catch(()=>read(url,30000)).then(r=>r.data));
    return cache.get(day);
  }
  for(const day of queue){
    try{
      const d=await market(day);
      if(d.day!==day||d.stamp!=='1500')throw Error('Invalid closing date or time');
      if(day===dates[0]&&Object.keys(doc[day]?.sectors||{}).length<d.sectors.length)
        await HubCurves.fill(d).catch(()=>{});
      const after=dates[dates.indexOf(day)-1];
      let next=null;
      if(after){
        const f=path.join(__dirname,'impact-data',after+'.json');
        const prior=fs.existsSync(f)?JSON.parse(fs.readFileSync(f,'utf8')):null;
        if(prior?.day===after&&prior.prevDay===day){
          const data=await market(after).catch(()=>null);
          if(data?.day===after)next={...data,prevDay:day};
        }
      }
      const quote=doc[day]?.quote||(day>='2026-12-28'?await read(archiveURL+day+'.json').catch(()=>null):null);
      const row=snapshot(day,d,pm,next,quote);
      doc[day]=merge(doc[day],row);
      console.log(day,'09:25',Object.keys(doc[day].sectors).length,'sectors,',doc[day].stocks.length,'names, index pair',!!doc[day].quote);
    }catch(e){console.error(day,e.message);process.exitCode=1}
  }
  const ordered=Object.fromEntries(Object.keys(doc).sort().map(k=>[k,doc[k]]));
  fs.mkdirSync(path.dirname(file),{recursive:true});
  fs.writeFileSync(file,JSON.stringify(ordered)+'\n');
}
module.exports={snapshot};
if(require.main===module)run().catch(e=>{console.error(e);process.exitCode=1});
