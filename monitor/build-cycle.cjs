// Incremental archive. Keep old dates for historical replay. The score
// calculation itself uses at most the 20 sessions preceding the viewed day.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const zlib=require('node:zlib');
const {times,fields,validDay}=require('./cycle.js');
const target=path.join(__dirname,'impact-data','cycle.json');
const base='https://travelstocks.github.io/A-Share-Market-Radar/history/';

async function get(file){
  const r=await fetch(base+file,{signal:AbortSignal.timeout(20000)});
  if(!r.ok)throw Error(file+' HTTP '+r.status);
  const body=Buffer.from(await r.arrayBuffer());
  return JSON.parse(body[0]===31&&body[1]===139?zlib.gunzipSync(body):body);
}
const count=x=>Number.isSafeInteger(x)&&x>=0;
function complete(row){
  return fields.every(k=>Array.isArray(row?.[k])&&row[k].length===times.length&&row[k].every(count));
}
function collect(day,snap,old){
  if(!validDay(day)||snap?.day!==day||snap.stamp!=='1500')throw Error('Invalid closing date');
  const row={};
  for(const k of fields){
    const raw=snap.trend?.[k];
    if(!Array.isArray(raw)||raw.length!==times.length+15)throw Error('Unexpected grid for '+k);
    row[k]=raw.slice(15).map((v,i)=>count(v)?v:count(old?.[k]?.[i])?old[k][i]:null);
  }
  if(!times.some((_,i)=>fields.every(k=>count(row[k][i]))))throw Error('No valid market summary');
  return row;
}
async function run(){
  const stored=fs.existsSync(target)?JSON.parse(fs.readFileSync(target,'utf8')):{};
  const index=await get('index.json');
  const dates=[...new Set(index.map(r=>r?.day).filter(validDay))];
  if(!dates.length)throw Error('Missing market summary dates');
  const jobs=dates.filter(day=>!complete(stored[day]));
  if(!jobs.length)return console.log('No pending market summary data');
  async function worker(){
    while(jobs.length){
      const day=jobs.shift();
      try{
        const {data}=await get(day+'.json.gz');
        const row=collect(day,data,stored[day]);
        stored[day]=row;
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
  const content=JSON.stringify(Object.fromEntries(order.map(day=>[day,stored[day]])))+'\n';
  if(fs.existsSync(target)&&fs.readFileSync(target,'utf8')===content)return;
  fs.mkdirSync(path.dirname(target),{recursive:true});
  fs.writeFileSync(target,content);
}
module.exports={collect,complete};
if(require.main===module)run().catch(e=>{console.error(e.message);process.exitCode=1});
