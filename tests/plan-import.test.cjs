'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {parse}=require('../monitor/plan-import.js');
const day='2026-12-25',prev='2026-12-24',other='2026-12-23';
const record=(date,answers)=>({date,paper:{answers}});
const candidate=(code,name='',group='',date=prev)=>({code,name,group,date,kind:'watch'});

test('精确匹配前交易日，忽略其他日期、重复记录、同日和后续日期',()=>{
  const old={date:other,get paper(){throw Error('older record accessed')}};
  const future={date:day,get paper(){throw Error('same date accessed')}};
  const saved=record(prev,{lpStock:'600001'});
  assert.deepEqual(parse(day,prev,[],[old,future]),[]);
  assert.deepEqual(parse(day,prev,[],[old,saved,future]),[candidate('600001')]);
  assert.deepEqual(parse(day,prev,[],[saved,saved]),[]);
  assert.deepEqual(parse(day,day,[],[future]),[]);
  assert.deepEqual(parse(prev,day,[],[future]),[]);
  assert.deepEqual(parse(day,'',[],[saved]),[]);
});

test('仅候选名称和题材，代码去重，不解析金额、仓位、评语及其他答案',()=>{
  const answers={
    lpStock:'甲股（600001）、000002.SZ',lpTheme:'机器人概念',
    f66_0_1:'600001',f66_0_2:'光通信',f66_1_1:'BJ920005 乙股',
    f66_2_1:'300003.SZ 丙股',f66_2_2:'原文未明确',
    f66_3_1:'600000元,金额600000,SH000003,6666666,000004 股,300001买入,150000,600000.00',
    get f66_0_3(){throw Error('unrelated answer accessed')},
    get summaryExecution(){throw Error('execution accessed')},
    get f127(){throw Error('holding accessed')},
    get f66_4_1(){throw Error('unknown field accessed')}
  };
  assert.deepEqual(parse(day,prev,[],[record(prev,answers)]),[
    candidate('600001','甲股','机器人概念'),candidate('000002','','机器人概念'),
    candidate('920005','乙股'),candidate('300003','丙股')
  ]);
});

test('仅有股名时必须在传入的可见股票中精确唯一匹配，二波池没有日期且只在今日导入',()=>{
  const visible=[{name:'甲股份',code:'600001'},{name:'甲股份',code:'600001'},
    {name:'乙',code:'000011'},{name:'乙',code:'000012'},{name:'丙',code:'300011'}];
  const papers=[record(prev,{lpStock:'甲股份、乙、找不到、甲股',lpTheme:'机器人'})];
  const waves=[{name:'丙',get note(){throw Error('private note accessed')}},{name:'甲股份'}];
  assert.deepEqual(parse(day,prev,visible,papers,waves,day),[
    candidate('600001','甲股份','机器人'),candidate('300011','丙','','')
  ]);
  assert.deepEqual(parse(day,prev,visible,papers,waves,'2026-12-26'),[candidate('600001','甲股份','机器人')]);
  assert.deepEqual(parse(day,prev,[],papers,waves,day),[]);
});

test('页面加载不访问存储，点击后只读白名单键，读取失败返回空列表',()=>{
  const calls=[],keys=['daily-trading-workbench-v1','second-wave-watchlist-v1'];
  const src=fs.readFileSync(path.join(__dirname,'../monitor/plan-import.js'),'utf8');
  const win={localStorage:{getItem(k){calls.push(k);return k===keys[0]?JSON.stringify([record(prev,{lpStock:'600001'})]):'[]'}}};
  class Clock extends Date {static now(){return Date.parse(day+'T09:29:30+08:00')}}
  vm.runInNewContext(src,{window:win,Date:Clock});
  assert.deepEqual(calls,[]);
  assert.equal(win.PlanImport.read(day,day).length,0);
  assert.deepEqual(calls,[]);
  assert.equal(win.PlanImport.read(prev,other).length,0);
  assert.deepEqual(calls,[keys[0]]);
  assert.equal(win.PlanImport.read(day,prev)[0].code,'600001');
  assert.deepEqual(calls,[keys[0],...keys]);
  win.localStorage.getItem=()=>'{invalid';
  assert.equal(win.PlanImport.read(day,prev).length,0);
  Object.defineProperty(win,'localStorage',{get(){throw Error('blocked')}});
  assert.equal(win.PlanImport.read(day,prev).length,0);
});
