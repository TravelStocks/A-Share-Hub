'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {scan,highlight,detail,observation,delta,label,direction}=require('../monitor/pair.js');

const bucket=(name,money)=>({id:name,name,money});
const tech=bucket('数字经济',{'1002':667660000,'1017':-138720000,'1032':504320000});
const bank=bucket('银行',{'1002':1560000,'1017':54520000,'1032':-4240000});
const d={stamp:'1032',sectors:[tech,bank]};

test('12/25 两个板块先后反向，交叉改变时显示各自净额',()=>{
 assert.deepEqual(highlight({...d,stamp:'1017'}),{a:'银行',b:'数字经济',inflow:52960000,outflow:-806380000,minutes:15});
 assert.deepEqual(highlight(d),{a:'数字经济',b:'银行',inflow:643040000,outflow:-58760000,minutes:15});
 const row={days:[{n:100,rank:1,up:2,strength:700}]};
 assert.equal(label(observation(tech,d.stamp,15),row),'主线回流');
 assert.equal(label(observation(bank,d.stamp,15),row),'主线转出');
 assert.equal(label(observation(bank,d.stamp,15),{days:[null]}),'转出');
 assert.equal(label(observation(bank,d.stamp,15),{days:[...row.days,null,null,null,null,null]}),'转出');
});

test('自动组合优先双侧反转，次选净额绝对值较大的一对',()=>{
 const large=bucket('其他',{'1002':0,'1017':9e8,'1032':19e8});
 assert.equal(highlight({...d,sectors:[...d.sectors,large]}).a,'数字经济');
 assert.equal(highlight({...d,sectors:[bank,large]}).a,'其他');
 assert.equal(highlight({...d,sectors:[tech,large]}),null);
 assert.equal(highlight({...d,stale:'断开'}),null);
});

test('分时和时间轴不提前读取，缺失分钟切断持续时长',()=>{
 const a=bucket('甲',{}),b=bucket('乙',{});
 for(const i of [0,1,2,3,4,5,6,8,9]){
   a.money['10'+String(i).padStart(2,'0')]=i*1e6;
   b.money['10'+String(i).padStart(2,'0')]=-i*1e6;
 }
 const x=detail(a,b,'1006',5);
 assert.equal(x.active.minutes,1);assert.equal(x.active.start,'1005');
 assert.ok(x.values.every(arr=>arr.length===242&&arr.slice(37).every(n=>n===null)));
 assert.equal(detail(a,b,'1007',5).active,null);
 const y=detail(a,b,'1009',5);
 assert.equal(y.runs.length,2);assert.equal(y.active.minutes,1);
 assert.equal(direction(5e6,-5e6),1);assert.equal(direction(5e6,-4999999),0);
 assert.equal(direction(null,-9e8),null);
});

test('跨午休时不重复计时，分时保留 11:30 和 13:00 两笔',()=>{
 const map={'1124':0,'1125':1000,'1126':2000,'1129':6e6,'1130':7e6,'1300':8e6,'1301':9e6};
 const a=bucket('甲',map),b=bucket('乙',Object.fromEntries(Object.entries(map).map(([k,v])=>[k,-v])));
 const g=detail(a,b,'1301',5);
 assert.equal(g.active.minutes,2);
 assert.equal(g.values[0][120],6999000/1e8);
 assert.equal(g.values[0][121],7999000/1e8);
 assert.equal(delta(a,'1301',5),8998000);
 assert.equal(highlight({stamp:'1300',sectors:[a,b]},[],5).minutes,5);
 assert.equal(detail(a,b,'1130',5).values[1][121],null);
});

test('样本不足时停用自动配对，不用未来端点或另一个窗口替代',()=>{
 const missing=bucket('缺档',{}),half={...d,sectors:[tech,bank,missing]};
 assert.equal(scan(half).covered,2);assert.equal(highlight(half),null);
 assert.equal(highlight(d,[],5),null);assert.equal(highlight(d,[],10),null);
 assert.equal(highlight(d,[],30),null);
 assert.equal(highlight({...d,stamp:'0925'}),null);
 const a=bucket('甲',{'0930':0,'1000':1e7}),b=bucket('乙',{'0930':0,'1000':-2e7});
 assert.equal(highlight({stamp:'1000',sectors:[a,b]},[],30).outflow,-2e7);
 assert.equal(highlight({stamp:'1000',sectors:[a,b]},[],15),null);
});
