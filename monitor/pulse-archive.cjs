// Save five-minute curves and verified ETF events while the provider has them.
const fs=require('node:fs'),path=require('node:path'),{times}=require('./pulse-model.js');
global.window=global;
require('./hub-etf.js');
const load=f=>fs.existsSync(f)?JSON.parse(fs.readFileSync(f,'utf8')):null;
async function writeClose(data,dir){
 const {day,stamp,sectors}=data;
 if(!/^\d{4}-\d\d-\d\d$/.test(day)||stamp!=='1500')throw Error('Unverified session');
 const file=path.join(dir,'curves-'+day+'.json'), old=load(file);
 const points=times.filter((_,i)=>i%5===0),rows={};
 const fund=await HubETF.load(day,false).catch(()=>null);
 let etf=old?.etf??null;
 if(fund?.day===day&&fund.stamp==='15:00'&&fund.rows.length){
   const rank=f=>f.rows.reduce((v,r)=>v+1+(r.events!==null?10:0),0);
   if(!etf||rank(fund)>rank(etf))etf=fund;
 }
 for(const s of sectors){
   if(!/^\d+$/.test(s.id))continue;
   const row={};
   for(const [metric,anchor] of [['money',s.net],['line',s.strength]]){
     if(!Number.isFinite(anchor))continue;
     const prior=old?.rows?.[s.id]?.[metric],use=prior?.at(-1)===anchor;
     const vals=points.map((t,j)=>Number.isFinite(s[metric]?.[t])?s[metric][t]:use?prior[j]:null);
     if(vals.at(-1)===anchor&&vals.filter(Number.isFinite).length>=2)row[metric]=vals;
   }
   if(row.line||row.money)rows[s.id]=row;
 }
 if(!Object.keys(rows).length||Object.keys(rows).length<Object.keys(old?.rows||{}).length)throw Error('Partial curves');
 fs.mkdirSync(dir,{recursive:true});
 fs.writeFileSync(file,JSON.stringify({day,points,rows,etf})+'\n');
 const days=fs.readdirSync(dir).filter(x=>/^curves-\d{4}-\d\d-\d\d\.json$/.test(x)).map(x=>x.slice(7,-5)).sort().reverse();
 fs.writeFileSync(path.join(dir,'curve-days.json'),JSON.stringify(days)+'\n');
 console.log(day,'5-minute curves',Object.keys(rows).length,'ETF',etf?.rows?.length||0);
}
module.exports={writeClose};
