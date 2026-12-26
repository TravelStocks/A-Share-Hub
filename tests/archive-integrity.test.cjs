'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {run,verifySession}=require('../monitor/collect-tape.cjs');
const day='2026-12-28',frames={'1500':{'600000':100}};
const alerts={day,version:1,minutes:{'1500':'open,loss'},records:[]};
const input={day,mode:'pm',frames,alerts};
const env={GITHUB_REPOSITORY:'owner/test',GH_TOKEN:'dummy'};
const sleep=async()=>{};
function checks(doc,pool={day,frames}){
 const urls=[];
 async function request(url,opt){
   assert.equal(opt.method,'GET');urls.push(url);
   const data=url.includes('/alerts/')?doc:pool;
   return data?Response.json({sha:'a'.repeat(40),encoding:'base64',content:Buffer.from(JSON.stringify(data)).toString('base64')}):new Response('',{status:404});
 }
 return {sleep,request,env,log:()=>{},urls};
}
test('both branch files are read back after the final checkpoint',async()=>{
 const cfg=checks(alerts);
 await verifySession(input,cfg);
 assert.equal(cfg.urls.length,2);assert.ok(cfg.urls.every(v=>v.endsWith('?ref=intraday-data')));
});
test('the final audit fails even if tape was saved but the alert journal was not',async()=>{
 const cfg=checks(null);
 await assert.rejects(verifySession(input,cfg),/data: alerts/);
 assert.equal(cfg.urls.filter(v=>v.includes('/alerts/')).length,3);
 await assert.rejects(verifySession(input,checks({...alerts,minutes:{'1500':'open'}})),/data: alerts/);
 await assert.rejects(verifySession(input,checks(alerts,{day,frames:{}})),/data: tape/);
 await assert.rejects(verifySession({...input,alerts:{...alerts,records:[{id:'test'}]}},checks(alerts)),/data: alerts/);
});
test('failed observer leaves the primary snapshot intact but fails the scheduled job at verification',async()=>{
 const now=()=>Date.parse(day+'T15:00:21+08:00');
 let saved;
 await assert.rejects(run('pm',{now,sleep,read:async()=>({day,frame:frames['1500'],modified:now()}),write:async(_,data)=>{saved=data},
   log:()=>{},alerts:()=>({enqueue(){},finish(){throw Error('collector unavailable')}}),
   audit:payload=>verifySession(payload,checks(null))}),/data: alerts/);
 assert.deepEqual(saved,frames);
});
