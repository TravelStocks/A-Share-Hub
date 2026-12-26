'use strict'
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const root = process.env.EXIT_DIR || path.join(__dirname, '../frontier/paths/exits')
const read = name => fs.readFileSync(path.join(root, name), 'utf8')
const json = stem => JSON.parse(read(stem + '.json').replace(/^\uFEFF/, ''))
const { days, modes, models, policies } = json('report')
const ledger = json('ledger')
const ids = ['moon', 'bibabu', 'laiqu']
const budgets = [.3, .4, .5, .6, .7, .75, .8, .85, .9, .95]
const mean = a => a.reduce((x, y) => x + y, 0) / a.length
const count = (a, f) => a.filter(f).length
const near = (x, y, tol = 1e-9) => assert.ok(Number.isFinite(x) && Number.isFinite(y) &&
  Math.abs(x - y) <= tol, String(x) + ' ≠ ' + y + ' (±' + tol + ')')
const sameKeys = (x, keys) => assert.deepEqual(Object.keys(x).sort(), [...keys].sort())
const dateIndex = new Map(days.map((d, i) => [d, i]))
const week = d => Math.floor((Date.parse(d) - Date.UTC(2024, 0, 1)) / 604800000)
const quarter = d => (+d.slice(0, 4) - 2024) * 4 + Math.floor((+d.slice(5, 7) - 1) / 3)
const slots = Array.from({length: 48}, (_, i) => {
  const min = 570 + i * 5 + (i >= 24 ? 90 : 0)
  return String(Math.floor(min / 60)).padStart(2, '0') + ':' + String(min % 60).padStart(2, '0')
})
function bar(time) {
  const day = dateIndex.get(time.slice(0, 10)), k = slots.indexOf(time.slice(11))
  assert.ok(day !== undefined && k >= 0 && time[10] === ' ', time)
  return day * 48 + k
}
function stamp(i) {
  return i >= days.length * 48 ? '样本期后' : days[Math.floor(i / 48)] + ' ' + slots[i % 48]
}

// Rebuild the ordinary grid independently. A fine-grid index instead encodes two clocks.
const rules = []
const early = [0, 1, 3, 6, 12, 42]
const stops = ['', '跌破开盘及均价', '跌破昨收及均价', '高点回撤 3.5%', '亏损 2%', '盈利后保护']
for (let s = 0; s < 6; s++) rules.push([0, 0, 42, s])
for (const t of [...early, 90, 186, 330])
  for (let s = 0; s < (t < 3 ? 1 : 6); s++) rules.push([1, t, t, s])
for (const g of [2, 3, 4, 5]) for (const a of early) for (const b of [42, 90, 186, 330])
  if (b > a) for (let s = 0; s < 6; s++) rules.push([g, a, b, s])
const fine = mode => mode === 'clock' || mode === 'near'
function decode(id, mode, index) {
  if (!fine(mode)) return rules[index]
  const a = Math.floor(index / 47), b = index % 47
  if (id === 'moon') return [0, a, b, 0]
  if (id === 'bibabu') return [3, a, b + 144, 0]
  return [1, a * 48 + b, a * 48 + b, 0]
}
test('日历、账户清单与 602 种卖点的索引对应', () => {
  assert.equal(days.length, 723)
  assert.equal(days[0], '2024-01-02')
  assert.equal(days.at(-1), '2026-12-25')
  days.forEach((d, i) => {
    assert.equal(new Date(d).toISOString().slice(0, 10), d)
    assert.ok(new Date(d).getUTCDay() % 6 && (!i || d > days[i-1]))
  })
  sameKeys(models, ids)
  for (const m of ['prior','ceiling','joint','safe','roll','freeze','branchBase','branch',
    'main','coarse','robust','clock','near']) assert.ok(modes[m])
  assert.deepEqual(ledger.errors, {})
  sameKeys(ledger.accounts, ids.flatMap(id => Object.keys(modes).map(k => id + '-' + k)))
  assert.equal(rules.length, 602)
  assert.equal(new Set(policies).size, 602)
  const when = n => (n < 48 ? '次日' : '第' + (1 + Math.floor(n / 48)) + '日') + ' ' + slots[n % 48]
  const gates = ['', '', '收盘封板', '收盘盈利', '收盘强势', '收盘守住均价']
  assert.deepEqual(policies, rules.map(([g, a, b, s]) => (g === 0 ? '按预测择期' :
    g === 1 ? when(a) : gates[g] + '则' + when(b) + '，否则' + when(a)) +
    (s ? '，' + stops[s] + '提前退出' : '')))
})

function interval(v) {
  assert.ok(v.length === 2 && v.every(Number.isFinite) && v[0] <= v[1])
}
function checkStats(s, limit = .01) {
  assert.equal(s.weeks, 156)
  assert.ok(Object.values(s).every(Number.isFinite))
  assert.ok(s.worst <= s.dd && s.dd <= 0 && s.mdd <= s.worst + 1e-12)
  for (const x of [s.maxBuy, s.maxSell]) assert.ok(x >= 0 && x <= limit + 1e-12)
  assert.ok([0, 1].includes(s.open) && s.count >= 0 && s.fees >= 0)
}
function checkTrace(id, mode, account) {
  const q = account.quarters, base = models[id].accounts.joint.quarters[0]
  assert.equal(q.length, 12)
  q.forEach((x, i) => {
    const dates = days.filter(d => quarter(d) === i)
    assert.equal(x.start, dates[0])
    assert.equal(x.end, dates.at(-1))
    assert.ok(x.description && x.rule.length === 3 && x.rule.every(Number.isInteger))
    const [pool, r, w] = x.rule
    assert.ok(w >= 0 && w < budgets.length)
    assert.equal(x.weight, pool < 0 ? 0 : budgets[w])
    assert.ok(r >= 0 && r < (fine(mode) ? (id === 'laiqu' ? 7 : 47) * 47 : 602))
    if (['safe','joint','roll','freeze'].includes(mode)) {
      assert.ok(x.first <= x.cutoff && x.cutoff < x.start)
      assert.equal(x.cutoff, i && mode !== 'freeze' ? q[i-1].end : '2023-12-29')
      assert.equal(x.tested, mode === 'roll' ? 602 : 11760)
      assert.ok(x.eligible >= 0 && x.eligible <= x.tested)
      assert.equal(pool < 0, x.eligible === 0)
      if (mode === 'freeze') assert.deepEqual({...x, start: base.start, end: base.end}, base)
      if (pool < 0) return assert.equal(x.train, null)
      assert.ok(pool === 0 || (pool >= 3 && pool < 26)) // exclude hindsight pools
      assert.ok(x.train.count >= 22 && x.train.dd >= -.04)
      if (mode === 'roll') assert.deepEqual([pool,w], [0,2])
      else assert.ok([0,2,4,6,8].includes(w) && [0,1,3].includes(rules[r][3]))
      if (mode === 'safe') assert.ok(w <= 4 && x.train.mdd >= -.2 && x.train.ret > 0)
    } else {
      assert.equal(x.cutoff, null)
      assert.deepEqual(x.rule, q[0].rule)
      assert.equal(x.description, q[0].description)
    }
    if (!fine(mode) && !mode.startsWith('branch')) assert.ok(x.description.includes(policies[r]))
  })
}

// Test plans against information available at the decision time. For a forecast the
// exported data gives the chosen date, not the raw scores used to pick its horizon.
function checkPlan(id, mode, q, t, buy) {
  const [g, a, b] = decode(id, mode, q.rule[1])
  const next = (t.day + 1) * 48
  assert.ok(t.which.length > 0 && t.signal > 0 && t.amount > 0)
  if (q.rule[0] === 0) assert.ok(t.which.includes({moon:'高位换手',bibabu:'低位首板预备',laiqu:'领涨股回踩'}[id]))
  if (g >= 2) {
    assert.equal(buy.planned, '')
    assert.equal(buy.earliest, '')
    const ok = [false, false, t.close >= t.limit - .001, t.close > t.price,
      t.close >= t.closeAvg && t.close >= t.price && t.close >= t.high * .985,
      t.close >= t.closeAvg][g]
    if (t.legs.length) assert.equal(t.test, Number(ok))
    assert.equal(t.plan, stamp(next + (ok ? b : a)))
  } else {
    assert.equal(t.test, -1)
    assert.equal(buy.planned, t.plan)
    assert.equal(buy.earliest, t.plan)
    const times = g === 0 ? [a,b,b+48,b+144] : [a]
    if (mode.startsWith('branch') && id === 'bibabu') times[0] = t.which.includes('弱开转强') ? 42 : 0
    if (mode.startsWith('branch') && id === 'laiqu') times[0] = 138
    assert.ok(times.some(k => t.plan === stamp(next + k)), t.plan)
  }
}

// Cash is reconstructed from actual amounts, including partial fills. Corporate
// actions can change share counts overnight, so compare those with the ledger.
function checkTrades(id, mode, data, account, audit) {
  const raw = read(id + '-' + mode + '-fills.csv')
  const hash = s => createHash('sha256').update(s).digest('hex')
  assert.ok([hash(raw), hash(raw.replace(/\r?\n/g, '\r\n'))].includes(audit.sha256))
  const lines = raw.replace(/^\uFEFF/, '').trimEnd().split(/\r?\n/)
  const fields = lines.shift().split(',')
  assert.deepEqual(fields, 'time code side requested qty price fee cash reason entryrule entry planned trigger decision earliest imputed'.split(' '))
  const rows = lines.map(line => {
    const cells = line.split(',')
    assert.equal(cells.length, fields.length)
    return Object.fromEntries(fields.map((f, i) => [f, cells[i]]))
  })
  const {daily, trades} = data
  assert.equal(trades.length, account.entries)
  assert.equal(trades.length, audit.buys)
  assert.equal(rows.length, audit.buys + audit.sells)
  const fees = {commission:0, transfer:0, stamp:0, slippage:0}
  let cash = 1e5, basis, cost, pos = '', last = -1, ix = 0, nt = 0, leg = 0, imputed = 0
  let t, qty = 0, adjusted = 0, maxWeight = 0
  for (const [i, d] of days.entries()) {
    const [nav, balance, dd, holding, paused, candidate, status] = daily[i]
    assert.equal(paused, dd <= -.035)
    assert.equal(!candidate, ['无信号','本季暂停'].includes(status))
    if (candidate) assert.ok(/^\d{6}$/.test(candidate) && data.names[candidate])
    let bought = false
    while (ix < rows.length && rows[ix].time.slice(0, 10) === d) {
      const row = rows[ix++], time = bar(row.time), buy = row.side === 'B'
      const n = +row.qty, want = +row.requested, price = +row.price, value = price * n
      assert.ok(time > last && price > 0 && n > 0 && want >= n && Number.isFinite(want))
      last = time
      assert.ok(['0','1'].includes(row.imputed))
      imputed += +row.imputed
      const commission = Math.max(5, .0003 * value), stampDuty = buy ? 0 : .0005 * value
      fees.commission += commission
      fees.transfer += .00001 * value
      fees.stamp += stampDuty
      fees.slippage += .001 * value
      const fee = commission + stampDuty + .00101 * value
      near(+row.fee, fee)
      if (buy) {
        assert.equal(pos, '')
        assert.equal(time % 48, 1)
        assert.equal(row.code, candidate)
        assert.equal(row.reason, '开仓')
        assert.equal(row.decision, '开仓')
        assert.equal(row.trigger, '')
        assert.equal(n % 100, 0)
        assert.equal(want % 100, 0)
        const q = account.quarters[quarter(d)]
        assert.ok(q.rule[0] >= 0)
        t = trades[nt++]
        assert.equal(t.day, i)
        assert.equal(t.entry, row.time)
        assert.equal(t.price, price)
        assert.equal(t.size, n)
        checkPlan(id, mode, q, t, row)
        basis = cash
        // A 09:30 liquidation updates both cash and equity before the 09:35 buy.
        assert.ok(want * t.signal * 1.01 * 1.00131 <= Math.min(cash * q.weight, cash - 6) + .0001)
        maxWeight = Math.max(maxWeight, value / cash)
        bought = true
        leg = cost = 0
        pos = t.code
        qty = n
      } else {
        assert.equal(row.side, 'S')
        assert.ok(pos && i > t.day)
        const s = t.legs[leg++], due = bar(row.earliest)
        assert.ok(due >= (t.day + 1) * 48 && due <= time)
        assert.equal(row.planned, t.plan)
        assert.deepEqual([s.at,s.due,s.trigger,s.why,s.n,s.px,s.want,s.fee],
          [row.time,row.earliest,row.trigger,row.decision,n,price,want,+row.fee])
        if (row.trigger) {
          const trigger = bar(row.trigger)
          assert.ok(trigger >= bar(t.entry) && trigger < due)
          assert.equal(due, Math.max(trigger + 1, (t.day + 1) * 48))
          assert.ok(t.plan === '样本期后' || due < bar(t.plan))
          if (s.ref) {
            assert.ok(id === 'laiqu' && mode === 'branch' && t.ref.some(r => r.code === s.ref.code))
            assert.ok(s.ref.price > 0 && s.ref.price < s.ref.level)
          } else assert.ok(Math.floor(trigger / 48) > t.day)
        } else {
          assert.equal(s.why, '按期退出')
          assert.equal(row.earliest, t.plan)
        }
        if (s.why !== '弱转强失败减半' && Math.abs(want - qty) > 1e-5) {
          adjusted++
          qty = want
        }
        qty -= n
        assert.ok(qty >= -1e-5)
        if (t.closed && leg === t.legs.length) {
          assert.equal(row.reason, '清仓')
          near(qty, 0, 1e-5)
          pos = ''
        } else {
          assert.equal(row.reason, '分批')
          assert.ok(qty > 0 && n % 100 === 0)
        }
      }
      assert.equal(t.code, row.code)
      assert.equal(t.entry, row.entry)
      assert.equal(account.quarters[quarter(days[t.day])].description, row.entryrule)
      cash += (buy ? -value : value) - fee
      cost += fee
      near(cash, +row.cash, 1e-6)
      assert.ok(cash >= 0)
      if (!pos) {
        near(cost, t.cost, 1e-6)
        near(cash - basis, t.net, 1e-6)
      }
    }
    assert.equal(bought, status === '开仓')
    assert.equal(holding, pos)
    near(balance, cash, .000006)
    if (!pos) near(nav, cash, .000006)
    else assert.ok(nav > balance)
  }
  assert.equal(ix, rows.length)
  assert.equal(nt, trades.length)
  assert.equal(imputed, account.imputed)
  assert.equal(Number(!!pos), audit.open)
  assert.ok(adjusted <= audit.adjustments)
  near(qty, audit.end_qty, 1e-5)
  if (pos) {
    assert.equal(t.closed, false)
    assert.equal(t.net, null)
    assert.equal(leg, t.legs.length)
    near(cost, t.cost, 1e-6)
  }
  for (const key in fees) near(fees[key], audit.costs[key], 1e-6)
  near(cash, audit.end_cash, 1e-6)
  near(maxWeight, account.stats.maxWeight)
  const closed = trades.filter(t => t.closed)
  assert.equal(closed.length, audit.trades)
  assert.equal(count(closed, t => t.net > 0), audit.wins)
  assert.equal(count(closed, t => t.legs.length > 1), account.stats.split)
  assert.equal(count(trades, t => Math.abs(t.price / t.signal - 1) > .01000001), account.stats.gap)
  assert.equal(count(trades, t => t.legs.some(s => s.trigger)), account.triggered)
  assert.equal(count(trades, t => t.legs.some(s => s.due < s.at)), account.delayed)
  near(closed.reduce((x,t) => x + t.net, 0), audit.realized, 1e-6)
}

function checkWeeks(daily, a, l) {
  const s = a.stats
  checkStats(s)
  for (const key of ['cost','delay','band','small','reserve','missing','intraday'])
    checkStats(a.stress[key], key === 'small' ? .005 : .01)
  assert.equal(daily.length, days.length)
  assert.equal(a.weekly.length, 156)
  assert.equal(a.annual.length, 3)
  assert.equal(count(daily, d => d[5]), a.signals)
  let nav = 1e5, yearStart = nav, cursor = 0
  for (const [w, [ret, dd]] of a.weekly.entries()) {
    const start = nav
    let low = 0
    while (cursor < days.length && week(days[cursor]) === w) {
      const row = daily[cursor], year = +days[cursor].slice(0,4)
      assert.ok(row[2] <= low && row[2] >= -1)
      low = row[2]
      nav = row[0]
      cursor++
      if (cursor === days.length || +days[cursor].slice(0,4) !== year) {
        near(nav / yearStart - 1, a.annual[year - 2024])
        yearStart = nav
      }
    }
    near(nav / start - 1, ret)
    near(low, dd)
  }
  assert.equal(cursor, days.length)
  near(nav, l.end_nav, .000006)
  const wr = a.weekly.map(x => x[0]), dd = a.weekly.map(x => x[1])
  near(mean(wr), s.ret)
  near(mean(dd), s.dd)
  near(Math.min(...dd), s.worst)
  near(Math.min(...wr), l.worstWeek)
  near(wr.reduce((x,y) => x * (1+y), 1) - 1, s.total)
  near(mean(daily.map(([n,c]) => 1-c/n)), s.exposure)
  near(Math.sqrt(mean(wr.map(x => (x-s.ret)**2))), s.vol)
  near([...wr].sort((x,y) => y-x).slice(2).reduce((x,y) => x+y, 0)/156, a.minusTwo)
  assert.equal(count(wr, x => x > 0), a.positive)
  assert.equal(count(wr, x => x === 0), a.inactive)
  assert.equal(count(wr, x => x >= .018), s.hits)
  assert.equal(count(dd, x => x < -.04), s.breaches)
  for (const k of ['weeks','ret','dd','worst','mdd','open','fees']) near(s[k], l[k], 1e-7)
  assert.equal(s.count, l.trades)
  assert.equal(a.winCount, l.wins)
  near(s.win, l.wins / Math.max(l.trades, 1))
  near(s.maxBuy, l.buy_max_rate)
  near(s.maxSell, l.sell_max_rate)
  near(s.total, l.cumulative)
  near(l.realized + l.openPnl, l.end_nav - 1e5, 1e-6)
  assert.ok(Object.values(l.maxErrors).every(x => x >= 0 && x < 1e-6))
}

for (const id of ids) {
  const {accounts, comparisons, analysis, timing} = models[id]
  test(id + ' 两组 602 个卖点配对、基准与同时区间', () => {
    sameKeys(accounts, Object.keys(modes))
    const groups = json(id + '-paired')
    sameKeys(groups, ['prior','ceiling'])
    for (const [name, {ref,rows,half,optimism}] of Object.entries(groups)) {
      assert.equal(rows.length, 602)
      assert.ok(Number.isFinite(half) && half > 0 && Number.isFinite(optimism))
      const expected = name === 'prior' ? [0,0,2] :
        {moon:[1,0,3],bibabu:[1,0,9],laiqu:[1,38,2]}[id]
      assert.deepEqual(accounts[name].quarters[0].rule, expected)
      assert.equal(ref, expected[1])
      near(rows[ref].ret, accounts[name].stats.ret)
      rows.forEach((r, i) => {
        interval(r.marginal)
        interval(r.joint)
        if (i === ref) assert.deepEqual(r.marginal, [0,0])
        near(r.delta, r.ret - rows[ref].ret)
        near(r.joint[0], r.delta - (i === ref ? 0 : half))
        near(r.joint[1], r.delta + (i === ref ? 0 : half))
      })
    }
    for (const [k, left] of Object.entries({branch:'branchBase',roll:'prior',clock:'coarse',joint:'prior',near:'coarse'})) {
      const x = comparisons[k]
      assert.equal(x.left, left)
      near(x.delta, accounts[k].stats.ret - accounts[left].stats.ret)
      interval(x.marginal)
      interval(x.joint)
      near(mean(x.joint), x.delta)
    }
  })
  test(id + ' 同池信号、网格与规则来源', () => {
    const selected = mode => json(id + '-' + mode).daily.map(row => row[5])
    for (const [a,b] of [['roll','prior'],['branch','branchBase'],['clock','coarse'],['near','coarse']])
      assert.deepEqual(selected(a), selected(b))
    const source = {main:analysis.main.raw, coarse:analysis.extra.raw, robust:analysis.extra.steady,
      clock:timing.raw, near:timing.neighborhood}
    for (const [k,v] of Object.entries(source)) {
      const x = accounts[k]
      assert.deepEqual(x.quarters[0].rule, v.rule)
      for (const [i, s] of [x.stats,x.stress.cost,x.stress.delay,x.stress.band,x.stress.small].entries())
        for (const key of ['ret','dd','mdd','count']) near(v.results[i][key], s[key])
    }
    const g = json(id + '-grid'), a = accounts.clock
    const [i,j] = g.top
    assert.equal(g.row.length, id === 'laiqu' ? 7 : 47)
    assert.deepEqual(g.col, slots.slice(0,47))
    assert.equal(i*47+j, a.quarters[0].rule[1])
    near(g.weight, a.quarters[0].weight)
    near(g.ret[i][j], a.stats.ret)
    near(g.risk[i][j], a.stats.dd)
    assert.equal(g.budgets.length, 66)
    g.budgets.forEach((b, n) => near(b.weight, (n+30)/100))
    near(g.budgets[Math.round(g.weight*100)-30].ret, a.stats.ret)
  })
  for (const mode of Object.keys(modes)) {
    const key = id + '-' + mode
    test(key + ' 参数时序、T+1、现金费用、独立对账与自然周收益', () => {
      const a = accounts[mode], l = ledger.accounts[key], data = json(key)
      checkTrace(id, mode, a)
      checkWeeks(data.daily, a, l)
      checkTrades(id, mode, data, a, l)
    })
  }
}
