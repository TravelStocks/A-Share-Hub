// Persist the six cumulative flow samples needed for 5, 15 and 30 minute comparisons.
const fs=require('node:fs'), path=require('node:path'), zlib=require('node:zlib');
const dir=path.join(__dirname,'impact-data'), base='https://travelstocks.github.io/A-Share-Market-Radar/history/';
const {bounds,switches}=require('./effect-model.js');
global.window=global;
require('./hub-curves.js');
const points=[...new Set([5,15,30].flatMap(n=>bounds('1500',n)))].sort();
const saved=p=>JSON.parse(fs.readFileSync(p,'utf8'));
async function get(file) {
  const r=await fetch(base+file,{signal:AbortSignal.timeout(18000)});
  if(!r.ok)throw Error('Feed returned HTTP '+r.status);
  let body=Buffer.from(await r.arrayBuffer());
  if(body[0]===31&&body[1]===139)body=zlib.gunzipSync(body);
  return JSON.parse(body);
}
async function collect() {
 const dates=(await get('index.json')).map(x=>x.day).filter(x=>/^\d{4}-\d\d-\d\d$/.test(x)).sort().reverse();
 const day=dates[0];
 if(!day)throw Error('Empty close calendar');
 const file=path.join(dir,'switch-'+day+'.json');
 const old=fs.existsSync(file)?saved(file):null;
 const {data}=await get(day+'.json.gz');
 if(data.day!==day||data.stamp!=='1500'||!data.sectors?.length)throw Error('No verified close');
 const frames=require('./build-frames.cjs'),sparse=frames.prepare(data);
 await HubCurves.fill(data);
 await require('./pulse-archive.cjs').writeClose(data,dir);
 frames.commit(data,sparse,dir,dates);
 const rows={};
 for(const s of data.sectors){
   if (!/^\d+$/.test(s.id) || !Number.isFinite(s.net)) continue;
   const values=points.map(t=>s.money?.[t]);
   if(values.every(Number.isFinite)&&values.at(-1)===s.net)rows[s.id]=values;
   else if(old?.day===day&&old.rows[s.id]?.at(-1)===s.net)rows[s.id]=old.rows[s.id];
 }
 const count=Object.keys(rows).length;
 console.log(day, count, 'of',data.sectors.length,'validated sectors',
   [5,15,30].map(n=>{const s=switches(data.sectors,'1500',n);return [n,s.into.length,s.out.length]}));
 if(!count||count<Object.keys(old?.rows||{}).length)throw Error('Flow coverage declined');
 fs.mkdirSync(dir,{recursive:true});
 fs.writeFileSync(file,JSON.stringify({day,points,rows})+'\n');
 const index=fs.readdirSync(dir).filter(x=>/^switch-\d{4}-\d\d-\d\d\.json$/.test(x)).map(x=>x.slice(7,-5)).sort().reverse();
 fs.writeFileSync(path.join(dir,'switch-days.json'),JSON.stringify(index)+'\n');
}
collect().catch(err=>{console.error(err);process.exitCode=1});
