'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {normalize,parseCodes,parseDay,quote}=require('../monitor/watch.js');
const day='2026-12-25',code='002104',row={code,group:'数字经济概念'};
const ctx=(stamp,stocks=[],lines={})=>({d:{day,stamp},lines,stocks,sectors:[{id:'1',name:'数字经济'}]});
const feed=()=>{
 const qt=[];qt[1]='恒宝股份';qt[2]=code;qt[4]='10';qt[30]='20261225150000';qt[47]='11';
 return {data:{sz002104:{qt:{sz002104:qt},data:[{date:'20261224',prec:1,data:['0930 1 1 20']},
   {date:'20261225',prec:10,data:['0930 10 1 50','0935 10.2 5 2000','0936 11 1 3000','1126 10 1 4000','1301 9 1 6000','1500 11 1 8000']}]}}};
};
test('watch accepts batches of valid share codes and never retains unrelated plan fields',()=>{
 assert.deepEqual(parseCodes('002104、600519, 002104 / 920111 00000000 512000'),[code,'600519','920111']);
 assert.deepEqual(normalize({list:[{...row,kind:'holding',note:'private'},{...row,kind:'leader'},null],themes:['数字经济概念','数字经济','']}),
   {list:[{...row,kind:'holding',date:'',next:'',name:''}],themes:['数字经济']});
 assert.equal(normalize({list:[{code,kind:'__proto__'}]}).list[0].kind,'watch');
});
test('Tencent feed is bound to the security and date, without using latest quotes for a prior day',()=>{
 assert.equal(parseDay(feed(),day,'600519'),null);
 assert.equal(parseDay(feed(),'2026-12-23',code),null);
 const old=parseDay(feed(),'2026-12-24',code);
 assert.equal(old.prev,1);assert.equal(old.limitUp,null);
 assert.deepEqual(old.points,[['09:30',1]]);
});
test('watch clips to the cursor, uses exact turnover in yuan and does not fill a missing quote',()=>{
 const line=parseDay(feed(),day,code);
 const q=quote(row,ctx('0935'),line);
 assert.equal(q.price,10.2);assert.equal(q.amount,2000);
 assert.equal(Math.round(q.speed),2);assert.equal(q.sector.id,'1');
 assert.equal(q.gap.toFixed(2),'7.84');
 assert.equal(q.curve[6],null);
 assert.equal(quote(row,ctx('0937'),line).price,null);
 assert.equal(quote(row,ctx('0935'),{...line,day:'2026-12-24'}).price,null);
 assert.equal(quote(row,ctx('0935'),{...line,code:'600519'}).price,null);
 assert.equal(quote(row,ctx('1301'),line).speed.toFixed(2),'-10.00');
});
test('a partial archive can be supplemented and the chart agrees with the intraminute pool price',()=>{
 const line=parseDay(feed(),day,code);
 const q=quote(row,ctx('0935',[{code,kind:'up',price:11,count:1,limit:11}],{[code]:{code,day,points:[['09:35',10.3]]}}),line);
 assert.equal(q.price,11);assert.equal(q.sample,10.3);assert.equal(q.status,'已回封');
 assert.equal(q.curve[5],q.pct);assert.equal(q.curve[0],0);
 assert.equal(q.speed.toFixed(2),'10.00');assert.equal(q.gap,0);
});
test('a lower bound is never interpreted as the upper bound',()=>{
 const c=ctx('0936',[{code,kind:'down',price:9,limit:9}]);
 assert.equal(quote(row,c).gap,null);
 assert.equal(quote(row,c,parseDay(feed(),day,code)).gap.toFixed(2),'22.22');
});
