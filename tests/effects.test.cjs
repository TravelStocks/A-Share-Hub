'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { bounds, switches, sample } = require('../monitor/effect-model.js');

const day = '2026-12-25';
const prevDay = '2026-12-24';
const stock = (code, price, fields = {}) => ({ code, kind: 'up', prev: 100, price, ...fields });
const snapshot = { day, stocks: [] };
const bundle = (rows, counts = {}) => ({ day, prevDay, rows, counts });

test('集合竞价和未满两段时不计算，午休不占用交易分钟', () => {
  for (const [t, n] of [['0925', 5], ['0939', 5], ['0959', 15], ['1029', 30],
    ['1131', 5], ['1259', 5], ['1501', 5], ['1500', 10]]) {
    assert.deepEqual(bounds(t, n), [], t);
  }
  assert.deepEqual(bounds('0940', 5), ['0930', '0935', '0940']);
  assert.deepEqual(bounds('1000', 15), ['0930', '0945', '1000']);
  assert.deepEqual(bounds('1030', 30), ['0930', '1000', '1030']);
  assert.deepEqual(bounds('1300', 5), ['1120', '1125', '1300']);
  assert.deepEqual(bounds('1301', 5), ['1121', '1126', '1301']);
  assert.deepEqual(bounds('1305', 5), ['1125', '1130', '1305']);
  assert.deepEqual(bounds('1315', 15), ['1115', '1130', '1315']);
  assert.deepEqual(bounds('1500', 30), ['1400', '1430', '1500']);
});

test('资金切换按相邻增量异号、两段均达门槛、变化绝对额降序判定', () => {
  const m = 1_000_000;
  const sector = (id, a, b) => ({
    id, name: id, money: { 1430: 100*m, 1445: 100*m+a, 1500: 100*m+a+b }
  });
  const rows = [
    sector('edge', -5*m, 5*m), sector('firstSmall', 5*m-1, -20*m),
    sector('secondSmall', 20*m, 1-5*m), sector('out', 9*m, -11*m),
    sector('in', -15*m, 7*m), sector('same', -8*m, -10*m),
    sector('zeroA', 0, 10*m), sector('zeroB', -10*m, 0)
  ];
  const r = switches(rows, '1500');
  assert.deepEqual(r.times, ['1430', '1445', '1500']);
  assert.deepEqual(r.entries.map(x => [x.id, x.change]), [['in',22*m], ['out',-20*m], ['edge',10*m]]);
  assert.deepEqual(r.into.map(x => x.id), ['in', 'edge']);
  assert.deepEqual(r.out.map(x => x.id), ['out']);
  assert.equal(r.covered, rows.length);
  assert.equal(switches(rows, '1500', 15, 0).entries.length, 5);
  assert.equal(switches(rows, '1500', 15, 10*m).entries.length, 0);
});

test('缺任一端点的板块排除在可比数外，实际为零的累计金额仍可参与', () => {
  const rows = [null, NaN, undefined, Infinity, '0', 0].map((value, id) =>
    ({ id, name: String(id), money: { 1450: 1e7, 1455: value, 1500: 1e7 } }));
  rows.push({ id: 'missing' });
  const r = switches(rows, '1500', 5);
  assert.equal(r.total, 7);
  assert.equal(r.covered, 1);
  assert.equal(r.into.length, 1);
  assert.equal(switches(rows, '0935', 5).covered, 0);
});

test('档案日期须等于看板日期，前一交易日须早于当日', () => {
  assert.equal(sample(null, snapshot), null);
  for (const [date, prior] of [[prevDay, '2026-12-23'], [day, day], [day, '2026-12-28'], [day, undefined]]) {
    assert.equal(sample({ ...bundle([]), day: date, prevDay: prior }, snapshot), null);
  }
});

test('按证券代码去重并去除 ST、非触板股、无效价格和停牌缺报', () => {
  const r = sample(bundle([
    stock('000001', 110), stock('000001', 80, { kind: 'broken' }),
    stock('000002', 70, { st: true }), stock('000003', 73, { kind: 'down' }),
    stock('000004', null), stock('000005', 0), stock('000006', 110, { prev: 0 }),
    stock('000007', Infinity), stock('abc', 101), stock('000008', 100),
    stock('000009', 90, { kind: 'broken' })
  ], { up: 6, broken: 1 }), snapshot);
  assert.deepEqual(r.all.rows.map(x => x.code), ['000001', '000008', '000009']);
  assert.deepEqual([r.all.n, r.all.total, r.up.n, r.broken.n], [3, 7, 2, 1]);
  assert.deepEqual([r.all.red, r.all.green, r.all.flat], [1, 1, 1]);
  assert.ok(Math.abs(r.all.avg) < 1e-9);
  assert.equal(r.broken.highs, 0);
  assert.equal(r.broken.faded, null);
  const missing = sample(bundle([]), snapshot);
  assert.equal(missing.all.avg, null);
  assert.equal(missing.all.total, null);
});

test('深跌以昨收为基准，冲高回撤以正涨幅的日内高点为基准，包含 5% 边界', () => {
  const r = sample(bundle([
    stock('000001', 95, { high: 100 }), stock('000002', 104.5, { high: 110 }),
    stock('000003', 104.51, { high: 110 }), stock('000004', 95.01, { high: 94 }),
    stock('000005', 94, { high: null }), stock('000006', 90, { high: 101 })
  ]), snapshot);
  assert.deepEqual(r.all.rows.filter(s => s.deep).map(s => s.code), ['000001', '000005', '000006']);
  assert.deepEqual(r.all.rows.filter(s => s.faded).map(s => s.code), ['000002', '000006']);
  assert.equal(r.all.highs, 4);
  assert.equal(r.all.rows[3].retreat, null);
  assert.ok(Math.abs(r.all.rows[1].retreat - 5) < 1e-9);
});

test('涨跌停按当日股票池核对，缺跌停池应标记未知', () => {
  const pool = bundle([stock('000001', 110), stock('000002', 90), stock('000003', 120, { kind: 'broken' })]);
  const snap = { day, stocks: [{ code: '000003', kind: 'up' }, { code: '000002', kind: 'down' }] };
  const r = sample(pool, snap);
  assert.deepEqual([r.up.ceiling, r.up.floor, r.broken.ceiling, r.all.ceiling, r.all.floor], [0,1,1,1,1]);
  assert.equal(sample(pool, { ...snap, downMissing: true }).all.floor, null);
});

test('12 月 25 日真实样本回归，昨封、昨炸、全部触板分别等权', () => {
  const doc = require('../monitor/impact-data/2026-12-25.json');
  assert.equal(doc.prevDay, prevDay);
  const result = sample(doc, snapshot);
  for (const [group, n, avg, red, green, deep, faded] of [
    ['up', 62, '-1.4280', 21, 41, 21, 30],
    ['broken', 23, '-3.6169', 6, 17, 9, 4],
    ['all', 85, '-2.0203', 27, 58, 30, 34]
  ]) {
    const g = result[group];
    assert.deepEqual([g.n, g.total, g.avg.toFixed(4), g.red, g.green, g.deep, g.faded],
      [n, n, avg, red, green, deep, faded], group);
  }
});

test('12 月 25 日 15:00 资金切换回归，含收盘竞价', () => {
  const doc = require('../monitor/impact-data/switch-2026-12-25.json');
  assert.equal(doc.day, day);
  const sectors = Object.entries(doc.rows).map(([id, amounts]) => ({
    id, name: id, money: Object.fromEntries(doc.points.map((t, i) => [t, amounts[i]]))
  }));
  for (const [n, into, out] of [[5, 13, 2], [15, 10, 6], [30, 21, 1]]) {
    const result = switches(sectors, '1500', n, 5_000_000);
    assert.deepEqual([result.covered, result.into.length, result.out.length], [242, into, out]);
  }
  const r = switches(sectors, '1500', 15);
  assert.deepEqual([r.into[0].id, r.into[0].change], ['801807', 310412095]);
  assert.deepEqual([r.out[0].id, r.out[0].change], ['801001', -361376891]);
});
