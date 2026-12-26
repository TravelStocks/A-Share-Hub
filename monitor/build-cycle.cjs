// Incremental archive. Keep old dates for historical replay. The score
// calculation itself uses at most the 20 sessions preceding the viewed day.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const zlib=require('node:zlib');
const {times,fields,marketFields,alignTrend,validDay}=require('./cycle.js');
const {sample}=require('./effect-model.js');
const {priorAt}=require('./replay.js');
const target=path.join(__dirname,'impact-data','cycle.json');
const base='https://travelstocks.github.io/A-Share-Market-Radar/history/';

async function get(file){
  const r=await fetch(base+file,{signal:AbortSignal.timeout(20000)});
  if(!r.ok)throw Error(file+' HTTP '+r.status);
  const body=Buffer.from(await r.arrayBuffer());
  return JSON.parse(body[0]===31&&body[1]===139?zlib.gunzipSync(body):body);
}
const count=x=>Number.isSafeInteger(x)&&x>=0;
const usable=(k,v)=>k==='ZHULI'?Number.isFinite(v):k==='DPLN'?Number.isFinite(v)&&v>=0:count(v);
function complete(row){
  return marketFields.every(k=>Array.isArray(row?.[k])&&row[k].length===times.length&&row[k].every(v=>usable(k,v)));
}
function collect(day,snap,old){
  if(!validDay(day)||snap?.day!==day||snap.stamp!=='1500')throw Error('Invalid closing date');
  const row={};
  for(const k of marketFields){
    const raw=alignTrend(k,snap.trend?.[k]);
    const aligned=raw.length===times.length+15;
    if(!aligned&&fields.includes(k))throw Error('Unexpected grid for '+k);
    row[k]=times.map((_,i)=>{
      const v=aligned?raw[15+i]:null;
      return usable(k,v)?v:usable(k,old?.[k]?.[i])?old[k][i]:null;
    });
  }
  if(!times.some((_,i)=>fields.every(k=>count(row[k][i]))))throw Error('No valid market summary');
  return row;
}
// Reuse the replay stock pool and sampling rules. Only the final observation
// may use the closing file; a missing minute is never filled from the close.
function premium(day,prior,replay){
  const ZTBX=times.map(()=>null),ZTN=times.map(()=>0);
  if(!validDay(day)||prior?.day!==day||prior.stamp!=='1500'||!Array.isArray(prior.rows))return {ZTBX,ZTN};
  const snap={day,stocks:[]},pool={...prior,counts:prior.counts||{}};
  for(const [i,t] of times.entries()){
    const group=sample(priorAt(day,pool,replay,t),snap)?.up;
    if(!group?.n)continue;
    ZTBX[i]=Number(group.avg.toFixed(6));
    ZTN[i]=group.n;
  }
  return {ZTBX,ZTN};
}
function local(name){
  const file=path.join(path.dirname(target),name+'.json');
  return fs.existsSync(file)?JSON.parse(fs.readFileSync(file,'utf8')):null;
}
async function run(){
  const stored=fs.existsSync(target)?JSON.parse(fs.readFileSync(target,'utf8')):{};
  const index=await get('index.json');
  const dates=[...new Set(index.map(r=>r?.day).filter(validDay))];
  if(!dates.length)throw Error('Missing market summary dates');
  const jobs=dates.filter(day=>!complete(stored[day]));
  async function worker(){
    while(jobs.length){
      const day=jobs.shift();
      try{
        const {data}=await get(day+'.json.gz');
        const row=collect(day,data,stored[day]);
        stored[day]={...stored[day],...row};
        console.log(day,complete(row)?'complete':'partial');
      }catch(e){
        console.error(day,e.message);
        process.exitCode=1;
      }
    }
  }
  await Promise.all([worker(),worker()]);
  if(!Object.keys(stored).length)throw Error('No market history available');
  const order=Object.keys(stored).sort();
  for(const day of order){
    const row=stored[day];
    if(!validDay(day)||times.every((_,i)=>Number.isFinite(row.ZTBX?.[i])&&row.ZTN?.[i]>0))continue;
    const extra=premium(day,local(day),local('replay-'+day));
    for(const [i] of times.entries()){
      if(!extra.ZTN[i]&&Number.isFinite(row.ZTBX?.[i])&&row.ZTN?.[i]>0){
        extra.ZTBX[i]=row.ZTBX[i];
        extra.ZTN[i]=row.ZTN[i];
      }
    }
    Object.assign(row,extra);
  }
  const content=JSON.stringify(Object.fromEntries(order.map(day=>[day,stored[day]])))+'\n';
  if(fs.existsSync(target)&&fs.readFileSync(target,'utf8')===content)return;
  fs.mkdirSync(path.dirname(target),{recursive:true});
  fs.writeFileSync(target,content);
}
module.exports={collect,complete,premium};
if(require.main===module)run().catch(e=>{console.error(e.message);process.exitCode=1});
