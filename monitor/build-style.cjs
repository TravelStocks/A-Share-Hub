// Archive public Tencent index minutes independently of stock-pool coverage.
'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const {specs,parse,base}=require('./style.js');
const {times,validDay}=require('./cycle.js');
const dir=path.join(__dirname,'impact-data');
const read=(name,otherwise)=>fs.existsSync(path.join(dir,name))?JSON.parse(fs.readFileSync(path.join(dir,name),'utf8')):otherwise;
const write=(name,obj)=>fs.writeFileSync(path.join(dir,name),JSON.stringify(obj)+'\n');
const good=v=>Number.isFinite(v)&&v>0;
async function request(url){
 const r=await fetch(url,{signal:AbortSignal.timeout(15000),credentials:'omit'});
 if(!r.ok)throw Error('HTTP '+r.status);
 const b=Buffer.from(await r.arrayBuffer());
 return JSON.parse(b[0]===31&&b[1]===139?zlib.gunzipSync(b):b);
}
function five(day,series,bars){
 const n=bars?.findIndex?.(r=>r[0]===day);
 if(!validDay(day)||!Array.isArray(series)||!(n>0))return null;
 const open=+bars[n][1],close=+bars[n][2],prev=+bars[n-1][2];
 if(![open,close,prev].every(good)||!validDay(bars[n-1][0])||bars[n-1][0]>=day)return null;
 const prefix=day.replaceAll('-',''),prices=times.map(()=>null);
 prices[0]=open;
 for(const [time,,price] of series){
   if(!String(time).startsWith(prefix))continue;
   const i=times.indexOf(String(time).slice(8));
   if(i<1||i===121||(i>120?i-1:i)%5!==0||prices[i]!==null||!good(+price))return null;
   prices[i]=+price;
 }
 if(prices.filter(good).length!==49||prices[241]!==close)return null;
 return {prev,step:5,prices};
}
function pool(day,doc){
 const {data,minutes}=doc||{};
 if(data?.day!==day||data.stamp!=='1500'||!Array.isArray(data.stocks))throw Error('Bad stock archive '+day);
 const result={};
 for(const s of data.stocks){
   if(!/^\d{6}$/.test(s.code)||s.st||!good(s.price))continue;
   const line=minutes?.[s.code];
   const opening=line?.day===day&&line.code===s.code?line.points?.find(p=>p[0]==='09:30')?.[1]:null;
   result[s.code]={open:good(opening)?opening:null,close:s.price,cap:good(s.cap)?s.cap:null,boards:s.kind==='up'?s.boards:null};
 }
 return result;
}
async function run(){
 const days=[...new Set(read('index.json',[]).filter(validDay))].sort().reverse();
 if(!days.length)throw Error('No trading dates');
 const file=day=>'style-'+day+'.json';
 const archive={};
 for(const day of days.slice(0,10)){
   const prior=read(file(day),null);
   archive[day]=prior?.day===day?prior:{day,rows:{}};
 }
 const pools=read('style-pools.json',{});
 const jobs=specs.map(({id})=>async()=>{
   const days=Object.keys(archive);
   if(days.every(t=>archive[t].rows[id]?.step===1))return;
   try{
     const feed=(await request(base+'day/query?code='+id)).data[id];
     if(feed.qt?.[id]?.[2]!==id.slice(2))throw Error('Index identity mismatch');
     for(const raw of feed.data){
       const day=String(raw.date||'').replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3');
       if(!validDay(day)||!archive[day])continue;
       const row=parse(raw,day,raw.prec,true);
       if(row&&row.prices.filter(good).length>=Math.max(240,archive[day].rows[id]?.prices?.filter(good).length||0))
         archive[day].rows[id]=row;
     }
   }catch(e){console.warn(id,'minutes',e.message)}
   const missing=days.filter(t=>!archive[t].rows[id]);
   if(!missing.length)return;
   try{
     const [m,k]=await Promise.all([request('https://ifzq.gtimg.cn/appstock/app/kline/mkline?param='+id+',m5,,500'),
       request(base+'kline/kline?param='+id+',day,,,20')]);
     for(const day of missing){
       const row=five(day,m.data?.[id]?.m5,k.data?.[id]?.day);
       if(row)archive[day].rows[id]=row;
     }
   }catch(e){console.warn(id,'5m',e.message)}
 });
 for(const day of days.filter(t=>!pools[t])){
   jobs.push(async()=>{
     try{pools[day]=pool(day,await request('https://travelstocks.github.io/A-Share-Market-Radar/history/'+day+'.json.gz'))}
     catch(e){console.warn(day,'previous pool',e.message)}
   });
 }
 async function worker(){while(jobs.length)await jobs.shift()()}
 await Promise.all([worker(),worker(),worker()]);
 for(const [day,doc] of Object.entries(archive)){
   const rows=Object.fromEntries(specs.map(({id})=>[id,doc.rows[id]]).filter(([,s])=>s));
   const count=Object.keys(rows).length;
   if(count)write(file(day),{day,rows});
   console.log(day,'instruments',count,'1m',Object.values(rows).filter(r=>r.step===1).length,'pool',Object.keys(pools[day]||{}).length);
 }
 write('style-pools.json',Object.fromEntries(Object.entries(pools).sort(([a],[b])=>a.localeCompare(b))));
 if(!Object.keys(archive[days[0]].rows).length)throw Error('Current index data missing');
}
module.exports={five,pool};
if(require.main===module)run().catch(e=>{console.error(e.message);process.exitCode=1});
