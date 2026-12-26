'use strict'
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const root = process.env.PATHS_DIR || path.join(__dirname, '..', 'frontier', 'paths')
const read = name => fs.readFileSync(path.join(root, name), 'utf8').replace(/^\uFEFF/, '').trim()
const json = id => JSON.parse(read(id + '.json'))
// These exports contain dates, codes and numbers only.
function csv(id) {
  const [header, ...rows] = read(id + '.csv').split(/\r?\n/).map(line => line.split(','))
  return rows.map(row => {
    assert.equal(row.length, header.length, id)
    return Object.fromEntries(header.map((key, i) => [key, row[i]]))
  })
}
const { days: dates, models } = json('index')
const strategies = ['moon', 'bibabu', 'laiqu']
const variants = ['forward', 'floor', 'refined', 'vote2', 'vote3']
const near = (x, y, tol = 1e-8) => assert.ok(Number.isFinite(x) && Number.isFinite(y) && Math.abs(x - y) <= tol, x + ' vs ' + y)
const stamp = day => Date.parse(day + 'T00:00:00Z')
const start = stamp('2024-01-01')
const week = day => Math.floor((stamp(day) - start) / 604800000)

test('交易日、年度训练和每周行业联动的可见边界', () => {
  assert.deepEqual([dates.length, dates[0], dates.at(-1)], [723, '2024-01-02', '2026-12-25'])
  const linked = csv('links')
  const firstDays = new Set()
  for (const [i, d] of dates.entries()) {
    assert.equal(new Date(stamp(d)).toISOString().slice(0, 10), d)
    assert.ok((!i || d > dates[i-1]) && new Date(stamp(d)).getUTCDay() % 6)
    if (!i || week(d) !== week(dates[i-1])) firstDays.add(d)
  }
  for (const {weekStart, first, last, stocks, meanSimilarity} of linked) {
    assert.ok(first < last && last < weekStart && +stocks > 0 && Math.abs(+meanSimilarity) <= 1)
    if (weekStart >= dates[0]) assert.ok(firstDays.delete(weekStart), weekStart)
  }
  assert.equal(firstDays.size, 0)
  const training = json('training')
  assert.deepEqual(training.map(t => t.year), [2023, 2024, 2025, 2026])
  for (const t of training) {
    assert.ok(t.featuresBegin < t.lastSignal && t.lastSignal < t.lastTarget && t.lastTarget < t.firstTest)
    if (t.year >= 2024) assert.equal(t.firstTest, dates.find(d => d.startsWith(t.year)))
  }
})

for (const strategy of strategies) for (const variant of variants) {
  const id = strategy + '-' + variant
  test(id + ' 逐日净值、交易、周回撤和五项压力', () => {
    const a = json(id), s = a.summary
    assert.equal(a.id, id)
    assert.deepEqual(s, models[strategy].results[variant])
    const daily = csv(id + '-daily'), trades = csv(id + '-trades'), weeks = csv(id + '-weeks')
    assert.deepEqual(daily.map(d => d.date), dates)
    assert.equal(a.days.length, dates.length)
    for (const t of a.training || json(strategy + '-voters')) {
      const first = dates.find(d => d.startsWith(t.year))
      assert.ok(t.asof < first)
      if (a.training) assert.equal(t.effective, first)
    }
    const ends = Array.from({length: 156}, () => ({dd:0, closeDD:0}))
    let nav = 100000, cash = nav, position = null, bought = 0, trimmed = 0, sold = 0, fees = 0
    for (const [i, d] of daily.entries()) {
      const row = a.days[i], day = d.date, w = ends[week(day)]
      near(row.nav, +d.nav, .00501)
      near(row.ret, +d.nav / nav - 1, 5.01e-7)
      near(row.weight, 1 - d.cash / d.nav, 5.01e-7)
      near(row.dd, +d.dd, 5.01e-7)
      assert.ok(+d.dd <= w.dd && +d.closeDD <= w.closeDD && +d.dd <= +d.closeDD && +d.cash >= 0)
      assert.equal(row.locked, +d.dd <= -.035)
      assert.equal(row.locked, !!+d.paused)
      assert.equal(row.candidate?.code || '', d.topCode)
      assert.equal(row.status, +d.status)
      nav = w.nav = +d.nav
      w.dd = +d.dd
      w.closeDD = +d.closeDD
      let last = ''
      for (const sale of row.sales || []) {
        const field = sale.kind === '减仓' ? 'trim' : 'exit'
        assert.equal(sale.code, position.code)
        assert.equal(position[field], day + ' ' + sale.time)
        assert.ok(position.entry.slice(0,10) < day && sale.time > last)
        last = sale.time
        near(sale.price, +position[field+'Price'])
        near(sale.qty, +position[field+'Qty'], .0051)
        const fee = +position[field+'Fee']
        fees += fee
        cash += sale.price * +position[field+'Qty'] - fee
        if (field === 'trim') trimmed++
        else {
          near(sale.net, +position.net, .00501)
          assert.equal(sale.why, +position.reason)
          position = null
          sold++
        }
      }
      assert.equal(!!row.trade, row.status === 6)
      if (row.trade) {
        assert.ok(!position && row.gate && row.candidate)
        position = trades[bought++]
        const [time,,,,,,budget] = a.library[row.rule]
        assert.ok(last < time && position.entry === day + ' ' + time)
        assert.equal(position.code, row.candidate.code)
        if (variant.startsWith('vote')) assert.ok(row.votes >= +variant.at(-1))
        const [price, qty, weight, cost] = row.trade
        near(price, +position.price)
        near(qty, +position.qty)
        near(weight, +position.weight, 5.01e-7)
        near(cost, +position.cost, .00501)
        assert.ok(qty > 0 && qty % 100 === 0 && weight <= budget && Math.abs(price / row.candidate.price - 1) <= .010001)
        cash -= price * qty + +position.cost
        fees += +position.cost
      }
      near(+d.cash, cash, .01)
      assert.equal(d.holding, position?.code || '')
      assert.equal(row.held, position?.code || null)
    }
    assert.deepEqual([bought, sold, trimmed, bought-sold], [trades.length, s.trades, s.half, s.open])
    near(fees, s.fees, .01)
    near(nav/100000-1, s.cumulative)
    assert.equal(weeks.length, 156)
    let previous = 100000
    for (const [i, w] of weeks.entries()) {
      assert.equal(stamp(w.monday), start + i*604800000)
      const end = ends[i]
      near(+w.ret, (end.nav ?? previous)/previous-1)
      near(+w.dd, end.dd)
      near(+w.closeDD, end.closeDD)
      previous = end.nav ?? previous
    }
    for (const field of ['ret','dd','closeDD']) near(s[field], weeks.reduce((n,w) => n + +w[field],0)/weeks.length)
    near(s.worst, Math.min(...weeks.map(w => +w.dd)))
    assert.equal(a.stress.length, 5)
    for (const m of [s, ...a.stress]) {
      assert.equal(m.weeks, 156)
      assert.ok(m.mdd <= m.worst && m.worst <= m.dd && m.dd <= m.closeDD && m.closeDD <= 0 && Number.isFinite(m.ret))
      assert.equal(m.attempts-m.denied, m.trades+m.open)
    }
    const cap = a.stress[4]
    for (const side of ['buy','sell']) {
      assert.equal(cap[side+'_over_1pct'], 0)
      assert.ok(cap[side+'_max_rate'] > 0 && cap[side+'_max_rate'] <= .01 + 1e-12)
    }
    near(cap.end_nav/100000-1, cap.cumulative)
    assert.equal(cap.entries, cap.trades+cap.open)
  })
}

for (const strategy of strategies) for (const variant of variants) {
  const id = strategy + '-' + variant, cap = id + '-cap'
  test(cap + ' 限量逐笔回款、日期与年周净值', () => {
    const base = json(id), s = base.stress[4], overlay = json(cap)
    const daily = csv(cap+'-daily'), fills = csv(cap+'-trades'), weeks = csv(cap+'-weeks')
    assert.equal(overlay.id, id)
    assert.deepEqual(daily.map(d => d.date), dates)
    assert.equal(overlay.days.length, dates.length)
    assert.equal(weeks.length, s.weeks)
    const ends = weeks.map(() => ({dd:0, closeDD:0}))
    const totals = {entries:0, trades:0, wins:0, sell_fills:0, sell_partial_fills:0, buy_clipped:0,
      denied:0, paused_days:0, adjustments:0, split_liquidations:0, half:0, refs:0}
    let cash = 100000, nav = cash, yearNav = cash, fees = 0, qty = 0, i = 0, prev = '', position
    let pnl = 0, clips = 0, maxBuy = 0, maxSell = 0, exposure = 0
    for (const [t, d] of daily.entries()) {
      const day = d.date, a = overlay.days[t], b = base.days[t], w = ends[week(day)]
      assert.equal(a.status, +d.status)
      assert.equal(a.status === 6, !!a.trade)
      if (a.status === 5) { assert.ok(a.why && b.candidate); totals.denied++ }
      let sales = 0, buys = 0
      while (fills[i]?.bar_start.startsWith(day+' ')) {
        const f = fills[i++], n = +f.executed, left = +f.remaining_position, value = n*f.price
        const buy = f.side === '买', rate = n/f.bar_volume
        assert.ok(prev <= f.bar_start && f.bar_start < f.bar_end && f.bar_end.startsWith(day))
        assert.ok(n > 0 && n <= +f.requested && left >= 0 && rate > 0 && rate <= .01 + 1e-12)
        near(rate, +f.participation, 1e-12)
        near(+f.fee, Math.max(5,value*.0003) + value*(buy ? .00101 : .00151), 1e-6)
        fees += +f.fee
        if (buy) {
          assert.ok(!position && a.trade && b.gate && b.candidate?.code === f.code)
          const [price, amount, weight, charge, requested] = a.trade
          const rule = base.library[b.rule]
          assert.equal(f.signal_time, day+' '+rule[0])
          assert.ok(f.signal_time === f.order_time && f.order_time === f.bar_start && f.intent_time === f.order_time)
          near(+f.signal_price, b.candidate.price)
          assert.ok(Math.abs(price/f.signal_price-1) <= .010001 && weight <= rule[6])
          assert.ok(n === amount && n%100 === 0 && n >= (f.code.startsWith('68') ? 200 : 100))
          assert.equal(requested, +f.requested)
          near(price, +f.price)
          near(charge, +f.fee, .00501)
          near(weight, value/cash, 5.01e-7)
          maxBuy = Math.max(maxBuy, rate)
          pnl = -value - Number(f.fee)
          cash += pnl
          position = f
          clips = 0
          buys++
          totals.entries++
          totals.buy_clipped += +(n < requested)
          near(left, n)
        } else {
          assert.ok(f.side === '卖' && position?.code === f.code && position.signal_time === f.signal_time)
          assert.ok(f.signal_time.slice(0,10) < day && (n%100 === 0 || !left))
          const sale = a.sales[sales++]
          assert.equal(f.bar_start, day+' '+sale.time)
          assert.equal(f.code, sale.code)
          assert.equal(sale.kind, left ? '减仓' : '清仓')
          near(sale.qty, n, .00501)
          near(sale.price, +f.price)
          near(sale.fee, +f.fee, .00501)
          // The export has no adjustment factors. Only allow overnight changes
          // in units and reconcile their count with the recorded adjustments.
          if (Math.abs(qty-n-left) > 1e-5) {
            assert.ok(prev.slice(0,10) < day)
            totals.adjustments++
          }
          cash += value - f.fee
          pnl += value - f.fee
          maxSell = Math.max(maxSell, rate)
          totals.sell_fills++
          totals.sell_partial_fills += +(n < +f.requested)
          if (f.cause === '减仓') totals.half += +(n === +f.requested)
          else clips++
          if (!left) {
            near(sale.net, pnl, .00501)
            position = null
            totals.trades++
            totals.wins += +(pnl > 0)
            totals.split_liquidations += +(clips > 1)
            totals.refs += +(f.cause === '参照破位')
          }
        }
        assert.equal(+f.trade, totals.entries)
        near(cash, +f.cash, .0001)
        prev = f.bar_end
        qty = left
      }
      assert.equal(sales, a.sales?.length || 0)
      assert.equal(buys, +(a.status === 6))
      assert.equal(d.holding, position?.code || '')
      assert.equal(a.held, position?.code || null)
      near(cash, +d.cash, .0001)
      if (!position) near(cash, +d.nav, .0001)
      near(a.nav, +d.nav, .00501)
      near(a.ret, d.nav/nav-1, 5.01e-8)
      near(+d.weight, 1-cash/d.nav)
      near(a.weight, +d.weight, 5.01e-7)
      near(a.dd, +d.dd, 5.01e-7)
      assert.ok(cash >= 0 && +d.dd <= w.dd && +d.closeDD <= w.closeDD && +d.dd <= +d.closeDD)
      assert.equal(a.locked, +d.dd <= -.035)
      assert.equal(a.locked, !!+d.paused)
      totals.paused_days += +a.locked
      exposure += +d.weight
      nav = w.nav = +d.nav
      w.dd = +d.dd
      w.closeDD = +d.closeDD
      yearNav *= 1+a.ret
      if (!dates[t+1]?.startsWith(day.slice(0,4))) {
        near(yearNav/nav, 1, .000015) // Daily JSON returns are rounded to seven decimals.
        yearNav = nav
      }
    }
    assert.equal(i, fills.length)
    for (const [key, count] of Object.entries(totals)) assert.equal(count, s[key], key)
    near(nav, s.end_nav, .0001)
    near(cash, s.end_cash, .0001)
    near(qty, s.end_qty)
    near(fees, s.fees, .0001)
    near(exposure/daily.length, s.exposure)
    near(maxBuy, s.buy_max_rate)
    near(maxSell, s.sell_max_rate)
    let previous = 100000
    for (const [j, w] of weeks.entries()) {
      const end = ends[j], last = end.nav ?? previous
      assert.equal(stamp(w.monday), start + j*604800000)
      near(+w.ret, last/previous-1)
      near(+w.dd, end.dd)
      near(+w.closeDD, end.closeDD)
      previous = last
    }
    for (const field of ['ret','dd','closeDD']) near(s[field], weeks.reduce((n,w) => n + +w[field],0)/weeks.length)
    near(s.worst, Math.min(...weeks.map(w => +w.dd)))
    near(s.worstWeek, Math.min(...weeks.map(w => +w.ret)))
    near(s.cumulative, weeks.reduce((v,w) => v*(1+Number(w.ret)),1)-1)
  })
}

test('乌江旧案例及九项独立复测，逐周核实收益、回撤和复合权益', () => {
  const old = json('oldstress')
  assert.equal(old.matched, 179)
  assert.ok(old.maxWeekError < 1e-8)
  const all = csv('oldstress-weeks')
  assert.equal(all.length, 1560)
  const cases = { baseline: old.baseline, ...old.scenarios }
  assert.equal(Object.keys(cases).length, 10)
  for (const [key, stats] of Object.entries(cases)) {
    const rows = all.filter(x => x.scenario === key)
    assert.equal(rows.length, 156)
    rows.forEach((x, i) => {
      assert.equal(week(x.monday), i)
      assert.ok(+x.highLowDd <= +x.closeDd + 1e-10)
    })
    for (const [field, metric] of [['ret','ret'],['closeDd','closeDd'],['highLowDd','dd']]) {
      near(rows.reduce((s,x)=>s+Number(x[field]), 0)/156, stats[metric])
    }
    near(rows.reduce((s,x)=>s*(1+Number(x.ret)), 1)-1, stats.total)
    near(Math.min(...rows.map(x=>+x.highLowDd)),stats.worst)
  }
  assert.equal(old.scenarios.vwap_open.filledAbove + old.scenarios.vwap_open.filledBelow,47)
  assert.equal(old.budgets.length,9)
  assert.ok(old.budgets.every(x=>x.ret<.018 || x.dd<-.04))
  assert.deepEqual(old.budgets[4],old.scenarios.participation)
})

test('压力检验和回放使用同一份统计，源文件指纹可以校验', () => {
  const crypto = require('node:crypto')
  const raw = json('partial')
  const second = json('second')
  const old = json('oldstress')
  const check = (name, hash) => assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root, 'engine', name))).digest('hex'), hash)
  for (const f of ['engine.py','choices.py']) check(f,raw.hashes[f])
  check('oldstress/oldstress.py',old.sha256['oldstress.py'])
  for (const key of strategies) for (const method of variants)
    assert.deepEqual(json(key+'-'+method).stress[4],raw.accounts[method][key].participation)
  assert.equal(second.runs.second_strict.stats.count,54)
  near(second.runs.second_strict.stats.realized_yuan,-849.22,.01)
  near(strategies.reduce((total,k)=>total+models[k].hist.tried+(models[k].extra?.tried||0),0),422400)
  assert.ok(strategies.every(k=>models[k].hist.passes===0 && !(models[k].extra?.passes)))
})
