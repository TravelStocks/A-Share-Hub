const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib');
const {archive}=require('./rotation.js');
const {times}=require('./pulse-model.js');
const dir=path.join(__dirname,'impact-data'),file=path.join(dir,'rotation.json');
const base='https://travelstocks.github.io/A-Share-Market-Radar/history/';
const indexUrl='https://web.ifzq.gtimg.cn/appstock/app/day/query?code=sh000001';
async function read(url){
  try{return await once(url)}catch{return once(url)}
}
async function once(url){
  const res=await fetch(url,{signal:AbortSignal.timeout(18000),credentials:'omit'});
  if(!res.ok)throw Error('HTTP '+res.status);
  let b=Buffer.from(await res.arrayBuffer());
  if(b[0]===31&&b[1]===139)b=z.gunzipSync(b);
  return JSON.parse(b);
}
function parse(session){
  const day=String(session?.date).replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3');
  if(!/^\d{4}-\d\d-\d\d$/.test(day))return null;
  const prices=[];
  for(const line of session.data||[]){
    const [t,p]=line.trim().split(/\s+/);
    if(t==='1300')continue;
    if(t!==times[prices.length]||!Number.isFinite(+p)||+p<=0)return null;
    prices.push(+p);
  }
  return prices.length===241?{day,prices}:null;
}
async function run(){
  const doc=fs.existsSync(file)?JSON.parse(fs.readFileSync(file,'utf8')):{sectors:{},index:{}};
  const dates=(await read(base+'index.json')).map(r=>r.day).filter(t=>/^\d{4}-\d\d-\d\d$/.test(t)).sort().reverse();
  if(!dates.length)throw Error('No market dates');
  const queue=dates.filter(t=>!doc.sectors[t]||t===dates[0]);
  async function worker(){
    while(queue.length){
      const day=queue.shift();
      try{
        const {data}=await read(base+day+'.json.gz');
        if(data.day!==day)throw Error('Wrong day');
        const rows=archive(data);
        if(Object.keys(rows).length>=Object.keys(doc.sectors[day]||{}).length)doc.sectors[day]=rows;
      }catch(e){console.error(day,e.message);process.exitCode=1}
    }
  }
  await Promise.all([worker(),worker()]);
  try{
    const result=await read(indexUrl);
    for(const entry of result.data.sh000001.data){
      const session=parse(entry);
      if(session&&dates.includes(session.day))doc.index[session.day]=session.prices;
    }
  }catch(e){console.warn('Shanghai index unavailable',e.message)}
  for(const k of ['sectors','index'])doc[k]=Object.fromEntries(Object.entries(doc[k]).sort(([a],[b])=>a.localeCompare(b)));
  fs.mkdirSync(dir,{recursive:true});
  fs.writeFileSync(file,JSON.stringify(doc)+'\n');
  console.log('Sector dates',Object.keys(doc.sectors).length,'Shanghai index dates',Object.keys(doc.index).length);
}
module.exports={parse};
if(require.main===module)run().catch(e=>{console.error(e);process.exitCode=1});
