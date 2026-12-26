const {test}=require('node:test');
const assert=require('node:assert/strict');
const {build}=require('../monitor/collect-alerts.cjs');
const {times,clock}=require('../monitor/pulse-model.js');
const {decode}=require('../monitor/collect-tape.cjs');
const journal=require('../monitor/journal.js');

test('a one-minute sector feed delay preserves both the signal time and the first observation',()=>{
 const day='2026-12-28',doc={date:day,result:'success',list:[{name:'测试',code:'600000',ftime:'09:30:10',etime:'09:30:10',lianban:1,fund:1e7}]};
 const sample=build(day),log=journal.blank(day);
 for(let i=0;i<=15;i++){
   const stamp=times[i],observed=day+'T'+clock(times[i+1])+':22+08:00';
   const plate={date:day,plates:[['123','测试',1200-i*50,3e8-i*1e7]],series:{123:{value:{[stamp]:1200-i*50}}}};
   const x=sample({...decode(doc),doc},{plate},observed);
   if(x.delayed)journal.capture(log,x.delayed.d,x.delayed.result,{},observed);
 }
 assert.equal(journal.asOf(log,'0945').log.length,0);
 const a=journal.asOf(log,'0946');
 assert.equal(a.log.length,1);
 assert.equal(a.log[0].stamp,'0945');
 assert.equal(a.log[0].observed.slice(11,19),'09:46:22');
 assert.equal(a.coverage.loss,true);
});
