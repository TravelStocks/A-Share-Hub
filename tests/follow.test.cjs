const {test}=require('node:test');
const assert=require('node:assert/strict');
const F=require('../monitor/follow.js'),J=require('../monitor/journal.js');
const {idx}=require('../monitor/pulse-model.js');

const day='2026-12-25',code='600001',theme='数字经济';
const a={day,k:'loss',stamp:'1017',id:'loss|801584|47',theme};
const sector={id:'801584',name:theme,line:{1017:2684,1022:3164,1032:3684,1047:4152,1500:3658},
 money:{1017:-138720000,1022:313650000,1032:504320000,1047:633010000,1500:133860649}};
const ctx=(stamp='1500',sectors=[sector])=>({d:{day,stamp,sectors}});
const read=(t,h,signal=a)=>F.at(ctx(t),signal,h);

test('12/25 10:17 主线分歧各窗口均从触发时起算，15分钟强度 +1000 净额 +6.43 亿',()=>{
 assert.deepEqual(read('1032',15),{stamp:'1032',state:'up',text:'强度 +1000 点 · 净额 +6.43 亿'});
 assert.equal(read('1500',5).text,'强度 +480 点 · 净额 +4.52 亿');
 assert.equal(read('1500',30).text,'强度 +1468 点 · 净额 +7.72 亿');
 assert.equal(read('1500','close').text,'强度 +974 点 · 净额 +2.73 亿');
});
test('游标后无结果，错日与未收到的记录不计样本，到达收盘才开放收盘列',()=>{
 assert.deepEqual(read('1031',15),{stamp:'1032',state:'pending'});
 assert.deepEqual(read('1459','close'),{stamp:'1500',state:'pending'});
 assert.equal(read('1016',5),null);
 assert.equal(read('1500',5,{...a,day:'2026-12-24'}),null);
 assert.equal(read('1017',5,{...a,observed:day+'T10:18:01+08:00'}),null);
 assert.equal(read('1018',5,{...a,observed:day+'T10:18:01+08:00'}).state,'pending');
 const c=ctx('1017');Object.defineProperty(c.d,'sectors',{get(){throw Error('premature read')}});
 assert.equal(F.at(c,a,30).state,'pending');
});
test('午休跳过，端点为 11:30 时不能偷看 13:00，尾盘无完整窗口不算持平',()=>{
 const line={1125:1,1130:2,1300:6,1305:8},c=ctx('1305',[{...sector,line,money:line}]);
 const at=(t,h)=>F.at(c,{...a,stamp:t},h);
 assert.equal(at('1125',5).text,'强度 +1 点 · 净额 +1 元');
 assert.equal(at('1130',5).text,'强度 +6 点 · 净额 +6 元');
 assert.equal(at('1300',5).text,'强度 +2 点 · 净额 +2 元');
 assert.equal(at('1125',15).stamp,'1310');
 assert.equal(read('1500',5,{...a,stamp:'1456'}).state,'late');
 assert.equal(read('1500','close',{...a,stamp:'1500'}).state,'late');
});
test('题材启动仅匹配唯一板块，主线分歧按原始 ID 找，值缺失不算零',()=>{
 const start={...a,k:'start',theme:theme+'概念',id:'start|数字经济|47'};
 assert.equal(read('1032',15,start).state,'up');
 assert.equal(read('1032',15,{...a,id:'loss|999|47'}).state,'missing');
 const clone={...sector,id:'999'};
 assert.equal(F.at(ctx('1032',[sector,clone]),start,15).state,'missing');
 assert.equal(F.at(ctx('1032',[sector,clone]),a,15).state,'up');
 for(const [flow,state] of [[null,'missing'],[0,'mixed'],[sector.money[1017],'flat'],[1,'up']]){
   const s={...sector,line:{1017:10,1032:flow===0?5:10},money:{1017:sector.money[1017],1032:flow}};
   assert.equal(F.at(ctx('1032',[s]),a,15).state,state);
 }
});
test('高标只使用同证同日精确分钟价，不拿收盘或最近价顶替，不接受冲突报价',()=>{
 const line={day,code,limitUp:11,points:[['10:17',10],['10:31',9],['10:32',11]]};
 const high={...a,k:'high',code};
 const readLine=patch=>F.at({...ctx(),lines:{[code]:{...line,...patch}}},high,15);
 assert.deepEqual(readLine({}),{stamp:'1032',state:'up',text:'股价 +10.00% · 触及涨停价'});
 for(const patch of [{day:'2026-12-24'},{code:'600002'},{points:line.points.slice(0,2)},{points:line.points.concat([['10:32',9]])}])
   assert.equal(readLine(patch).state,'missing');
});
function market(start,end){
 const c=ctx();
 c.d.trend={};
 for(const [k,j] of Object.entries({ZT:0,ZBJS:1,DT:2,SZ:3})){
   const arr=c.d.trend[k]=[];
   arr[idx('1017')+15]=start[j];arr[idx('1032')+15]=end[j];
 }
 c.benchmark=[];
 c.benchmark[idx('1017')]=3000;c.benchmark[idx('1032')]=3030;return c;
}
test('集中炸板、情绪降温和修复，封板率与跌停反向记分化，分母无效记缺失',()=>{
 for(const k of ['open','cool','heal']){
  const rate=end=>F.at(market([4,6,3],end),{...a,k},15);
  assert.deepEqual(rate([7,3,2]),{state:'up',stamp:'1032',text:'封板率 +30.00 个百分点 · 跌停 -1 家'});
  assert.equal(rate([3,7,4]).state,'down');
  assert.equal(rate([3,7,2]).state,'mixed');
  assert.equal(rate([4,6,3]).state,'flat');
  assert.equal(rate([0,0,3]).state,'missing');
  assert.equal(rate([5,5,null]).state,'missing');
 }
});
test('指数背离以上涨家数判定，指数仅对照，下午市场曲线有单独 13:00 槽',()=>{
 const c=market([0,0,0,1000],[0,0,0,890]);
 const split={...a,k:'split'};
 assert.deepEqual(F.at(c,split,15),{state:'down',stamp:'1032',text:'上涨 -110 家 · 上证 +1.00%'});
 c.d.trend.SZ[135]=1100;c.d.trend.SZ[136]=500;c.d.trend.SZ[141]=810;
 assert.equal(F.at(c,{...split,stamp:'1130'},5).state,'down');
 assert.equal(F.at(c,{...split,stamp:'1300'},5).state,'up');
});
test('统计只含当前已出现的记录，排除待观察、缺样本和时间不足',()=>{
 const out=F.analyze(ctx('1459'),[a,{...a,id:'loss|0|47'},{...a,stamp:'1445'},{...a,stamp:'1458'},{...a,stamp:'1500'}]);
 assert.deepEqual(out.counts,{up:1,down:0,mixed:0,flat:0,missing:1,pending:1,late:1});
 assert.equal(out.n,1);assert.equal(out.total,4);
});
test('按所选规则及近五分钟切片，全日曾有信号不说明该时段有监测',()=>{
 const doc=J.blank(day);
 doc.minutes={'0946':'loss','1000':'open','1001':'open','1014':'split','1016':'split,open','1018':'loss'};
 const x=J.asOf(doc,'1017');
 assert.equal(x.byMinute['1018'],undefined);
 assert.equal(x.coverage.loss,true);
 assert.deepEqual(J.windowAt(x,'1017','now','loss'),{total:5,minutes:0,missing:5,through:'',gaps:['10:13–10:17']});
 assert.equal(J.windowAt(x,'1017','log','loss').through,'0946');
 assert.deepEqual(J.windowAt(x,'1017','now','all'),{total:5,minutes:2,missing:3,through:'1016',gaps:['10:13','10:15','10:17']});
 assert.equal(J.windowAt(x,'1017','now','open').minutes,1);
 assert.equal(J.windowAt(x,'1017','now','split').minutes,2);
 assert.equal(J.windowAt(x,'0944','log','loss').total,0);
});
test('覆盖不提前读取午后数据，午休边界去重但规则分别计算',()=>{
 const x={byMinute:{1128:'open',1129:'open',1130:'open',1300:'open,high',1301:'open',1302:'open'}};
 assert.equal(J.windowAt(x,'1130','now','high').minutes,0);
 assert.equal(J.windowAt(x,'1300','now','high').minutes,1);
 assert.equal(J.windowAt(x,'1302','now','open').minutes,5);
 assert.equal(J.windowAt(x,'1302','now','all').missing,0);
 assert.equal(J.windowAt(x,'1500','log','all').total,241);
 assert.equal(J.windowAt(x,'0925','log','all').total,0);
});
