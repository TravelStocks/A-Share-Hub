const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
global.window=global;
require('./hub-etf.js');
const datesOK=d=>/^\d{4}-\d\d-\d\d$/.test(d);
const ticks=Array.from({length:242},(_,i)=>{
  const m=570+i+(i>120?89:0);return String(Math.floor(m/60)*100+m%60).padStart(4,'0');
});
function save(dir,day,extra={},etf={}){
  const file=path.join(dir,'frames-'+day+'.json.gz');
  const doc=fs.existsSync(file)?JSON.parse(zlib.gunzipSync(fs.readFileSync(file))):{day,ticks,extra:{},etf:{}};
  if(doc.day!==day||doc.ticks.join()!==ticks.join())throw Error('Bad saved date or scale');
  for(const [code,patch] of Object.entries(extra))doc.extra[code]={...doc.extra[code],...patch};
  for(const [code,r] of Object.entries(etf)){
    const old=doc.etf[code];if(!old||(!old.base5&&r.base5))doc.etf[code]=r;
  }
  const raw=Buffer.from(JSON.stringify(doc));
  if(!fs.existsSync(file)||!raw.equals(zlib.gunzipSync(fs.readFileSync(file)))){
    fs.writeFileSync(file,zlib.gzipSync(raw,{level:9}));
    console.log('Archived',day,Object.keys(doc.extra).length,'supplemented sectors and',Object.keys(doc.etf).length,'ETFs');
  }
}
function prepare(data){
  const sparse=new Map();
  for(const s of data.sectors){
    sparse.set(s.id,['money','line'].filter(k=>ticks.some(t=>!Number.isFinite(s[k]?.[t]))));
  }
  return sparse;
}
// Preserve only validated supplements to the Radar archive, avoiding duplicate curves.
function commit(data,sparse,dir,dates){
  const {day,stamp}=data;
  if(!datesOK(day)||stamp!=='1500'||!dates.includes(day))throw Error('No closing snapshot');
  fs.mkdirSync(dir,{recursive:true});
  const extra={};
  for(const s of data.sectors){
    if(!/^\d+$/.test(s.id))continue;
    for(const k of sparse.get(s.id)||[]){
      const values=ticks.map(t=>s[k]?.[t]);
      if(!values.every(Number.isFinite)||values.at(-1)!==(k==='money'?s.net:s.strength))continue;
      (extra[s.id]??={})[k]=values;
    }
  }
  for(const date of dates.filter(d=>datesOK(d)&&d<=day).sort().reverse().slice(0,5)){
    const etf=HubETF.archive(date);
    if(Object.keys(etf).length||date===day&&Object.keys(extra).length)save(dir,date,date===day?extra:{},etf);
  }
  // Repair older windows from the four actual preceding trading dates. Never
  // substitute a more recent session, even when a required file is missing.
  const calendar=[...new Set(dates.filter(datesOK))].sort().reverse();
  const saved=new Map();
  function read(date){
    const f=path.join(dir,'frames-'+date+'.json.gz');
    if(!saved.has(date)){
      const doc=fs.existsSync(f)?JSON.parse(zlib.gunzipSync(fs.readFileSync(f))):null;
      saved.set(date,doc?.day===date&&doc.ticks.join()===ticks.join()?doc.etf:null);
    }
    return saved.get(date);
  }
  for(const [i,date] of calendar.slice(0,10).entries()){
    const today=read(date);
    if(!today||!Object.values(today).some(s=>!s.base5))continue;
    const prior=calendar.slice(i+1,i+5).map(read);
    if(!HubETF.restore(today,prior))continue;
    save(dir,date,{},today);
    const f=path.join(dir,'curves-'+date+'.json');
    if(fs.existsSync(f)){
      const close=JSON.parse(fs.readFileSync(f));
      if(close.day!==date)continue;
      const merged=new Map((close.etf?.rows||[]).map(s=>[s.code,s]));
      const replay=HubETF.at(date,today,'1500');
      for(const r of replay.rows)if(!merged.has(r.code)||r.events!=null)merged.set(r.code,r);
      close.etf={...replay,rows:[...merged.values()]};
      fs.writeFileSync(f,JSON.stringify(close)+'\n');
    }
  }
  const index=fs.readdirSync(dir).filter(x=>/^frames-\d{4}-\d\d-\d\d\.json\.gz$/.test(x)).map(x=>x.slice(7,17)).sort().reverse();
  fs.writeFileSync(path.join(dir,'frame-days.json'),JSON.stringify(index)+'\n');
}
module.exports={prepare,commit,ticks};
