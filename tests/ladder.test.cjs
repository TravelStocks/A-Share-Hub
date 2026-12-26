'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {analyze,summary,trend} = require('../monitor/ladder.js');
const {sample} = require('../monitor/effect-model.js');
const {collectDay} = require('../monitor/build-ladder.cjs');
const day = '2026-12-25';
const prevDay = '2026-12-24';

function setup() {
  const rows = [
    {code:'000001',kind:'up',boards:1,prev:10,price:11},
    {code:'000002',kind:'up',boards:1,prev:10,price:9},
    {code:'000003',kind:'up',boards:2,prev:10,price:9.5},
    {code:'000004',kind:'up',boards:3,prev:10,price:9},
    {code:'000005',kind:'broken',boards:0,prev:10,price:11}
  ];
  const bundle = {day,prevDay,stamp:'1500',counts:{up:4,broken:1},rows};
  const stocks = [
    {code:'000001',kind:'up',boards:2},
    {code:'000002',kind:'down',boards:1},
    {code:'000003',kind:'broken',boards:0},
    {code:'000004',kind:'down',boards:1},
    {code:'000005',kind:'up',boards:1},
    {code:'000006',kind:'up',boards:5,st:true}
  ];
  return {bundle,d:{day,stamp:'1500',stocks}};
}

test('昨日梯队按昨日板数归组，晋级统计仅计当前封板', () => {
  const {bundle,d} = setup();
  d.stocks.push(d.stocks[0]);
  const a = analyze(sample(bundle,d),d,bundle);
  assert.equal(a.height,2);
  assert.equal(a.previousHeight,3);
  assert.deepEqual(a.today.map(x=>[x.boards,x.n]),[[2,1],[1,1]]);
  assert.deepEqual(a.levels.map(x=>[x.boards,x.n,x.promoted,x.rate,x.floor]),
    [[1,2,1,50,1],[2,1,0,0,0],[3,1,0,0,1]]);
  assert.equal(a.all.rate,25);
  assert.equal(a.failed.n,2);
  assert.equal(a.failed.avg.toFixed(2),'-7.50');
  assert.deepEqual(a.leaders.rows.map(x=>x.code),['000004']);
  assert.deepEqual(collectDay(bundle,d,2),summary(a));
});

test('缺少同日价格的昨日最高板不算晋级失败，不把次高板当最高板', () => {
  const {bundle,d} = setup();
  bundle.rows[3].price = null;
  d.downMissing = true;
  const s = sample(bundle,d);
  const a = analyze(s,d,bundle);
  assert.equal(a.previousHeight,3);
  assert.equal(a.leaders.n,0);
  assert.equal(a.all.n,3);
  assert.equal(a.total,4);
  assert.equal(a.all.floor,null);
  const last = a.levels.at(-1);
  assert.equal(last.total,1);
  assert.equal(last.n,0);
  assert.equal(last.avg,null);
  assert.equal(last.rate,null);
  assert.equal(analyze(s,d).previousHeight,null);
});

test('昨日和今日梯队分别处理缺失板数，缺少昨日数据不阻断今日名单', () => {
  const {bundle,d} = setup();
  d.stocks[0].boards = 0;
  bundle.rows[0].boards = 0;
  const a = analyze(sample(bundle,d),d,bundle);
  assert.equal(a.previousUnknown.length,1);
  assert.equal(a.unknown.length,1);
  assert.equal(a.levels[0].n,1);
  assert.equal(a.levels[0].promoted,0);
  const empty = analyze(null,d);
  assert.equal(empty.height,1);
  assert.equal(empty.all.rate,null);
  assert.equal(empty.total,null);
  assert.equal(empty.previousHeight,null);
  assert.equal(analyze(null,{...d,stocks:[]}).height,0);
});

test('收盘归档拒绝日期错配、未收盘、池数量异常', () => {
  const {bundle,d} = setup();
  assert.throws(()=>collectDay(bundle,{...d,day:prevDay},2));
  assert.throws(()=>collectDay(bundle,{...d,stamp:'1459'},2));
  assert.throws(()=>collectDay(bundle,d,3));
  assert.throws(()=>collectDay({...bundle,prevDay:day},d,2));
  assert.equal(analyze(sample(bundle,d),{...d,day:prevDay},bundle).all.n,0);
});

test('最近十个交易日截至所选日期，覆盖当日数据，短历史不填零', () => {
  const {bundle,d} = setup();
  const a = analyze(sample(bundle,d),d);
  const history = {};
  for (const n of [8,9,10,11,14,15,16,17,18,21,22,23,24,25,28]) {
    const date = '2026-12-' + String(n).padStart(2,'0');
    history[date] = {day:date,rate:0};
  }
  const points = trend(history,a);
  assert.equal(points.length,10);
  assert.equal(points[0].day,'2026-12-14');
  assert.equal(points.at(-1).day,day);
  assert.equal(points.at(-1).rate,25);
  assert.equal(history[day].rate,0);
  assert.equal(trend(null,a).length,1);
  assert.equal(trend(history,analyze(null,d)).at(-1).rate,0);
});

test('12 月 25 日梯队与已有样本的收盘晋级数据一致', () => {
  const stored = require('../monitor/impact-data/ladder.json')[day];
  assert.equal(stored.height,4);
  assert.equal(stored.n,62);
  assert.equal(stored.promoted,7);
  assert.deepEqual(stored.levels.map(x=>[x.boards,x.n,x.promoted]),[[1,54,4],[2,7,2],[3,1,1]]);
  assert.equal(stored.rate.toFixed(2),'11.29');
});
