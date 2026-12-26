'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {analyze}=require('../monitor/alerts.js');
const {status,gaps,summarize}=require('../monitor/brief.js');
const {highlight}=require('../monitor/pair.js');
const day='2026-12-25';
function make(stamp='1032'){
 const theme={id:'1',name:'数字经济',line:{1002:3307,1017:2684,1032:3684},money:{1002:667660000,1007:541360000,1012:363240000,1017:-138720000,1032:504320000}};
 const bank={id:'2',name:'银行',line:{1002:62,1017:69,1032:75},money:{1002:1560000,1017:54520000,1032:-4240000}};
 const d={day,stamp,sectors:[theme,bank],replay:true,stocks:[]};
 return {d,alerts:analyze({d}),journal:{},rows:[],events:[]};
}
test('the briefing compares two sectors and follows a divergence at the window boundary',()=>{
 const ctx=make(),p=highlight(ctx.d,[],15),items=summarize(ctx,15,[],p);
 assert.equal(p.a,'数字经济');assert.equal(p.b,'银行');
 assert.match(items[0].headline,/数字经济.*1000/);
 assert.match(items[0].detail,/10:17.*6.43/);assert.equal(items[1].view,'pair');
 assert.match(items[1].headline,/5876/);
 const early=make('1017');
 assert.ok(!summarize(early,15).some(r=>r.tag==='回流'));
});
test('do not assign a top ten across only 22 of 244 names; cutoff is inclusive at 80%',()=>{
 const ctx=make('1017');
 ctx.d.sectors.push(...Array.from({length:242},(_,i)=>({id:'x'+i,line:i<20?{1002:-10}:{}})));
 const a=analyze(ctx);
 assert.equal(a.ranking.ranked,22);assert.equal(a.ranking.total,244);
 assert.equal(a.coverage.loss,false);assert.equal(a.log.length,0);
 assert.ok(!a.byMinute['1017']?.includes('loss'));
 assert.equal(status({...ctx,alerts:a},{cloud:[],local:[]}).failed,true);
 ctx.d.sectors=ctx.d.sectors.slice(0,5);ctx.d.sectors.at(-1).line={};
 const b=analyze(ctx);
 assert.equal(b.ranking.enough,true);
 assert.ok(b.byMinute['1017'].includes('loss'));assert.equal(b.log.length,1);
});
test('missing intervals skip lunch, observation count excludes later minutes and earlier local days',()=>{
 assert.deepEqual(gaps(['1129','1130','1300','1301','1302'],['1301']),['11:29–11:30','13:00','13:02']);
 const ctx=make('0931');ctx.d.day='2026-12-28';
 ctx.journal={cloud:{byMinute:{'0930':'open','0932':'open'}}};
 const health=status(ctx,{cloud:['0930','0931','0932'],local:[]});
 assert.equal(health.entries.find(r=>r.name.startsWith('云端预警')).value,'1 / 2');
 assert.equal(health.entries.find(r=>r.name.startsWith('云端封单')).value,'2 / 2');
});
test('the briefing counts unique stocks and does not leak a future event from the same archive',()=>{
 const ctx=make('1017');
 ctx.events=['10:14:01','10:15:00','10:18:00'].map((time,j)=>({time,target:'stock',label:'炸板',title:'证券',value:j===2?'2':'1'}));
 const items=summarize(ctx,5,[{code:'2',name:'证券'}]);
 assert.equal(items.some(r=>r.view==='watch'),false);
 assert.match(items.find(r=>r.view==='queues').headline,/1 只炸板/);
});
