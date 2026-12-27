'use strict'
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const local = path.basename(__dirname) === 'round13'
const root = process.env.RESCAN_DIR || path.join(__dirname, local ? 'release' : '../frontier/paths/rescan')
const read = name => fs.readFileSync(path.join(root, name), 'utf8')
const json = stem => JSON.parse(read(stem + '.json').replace(/^\uFEFF/, ''))
const { days, models, modes } = json('report')
const ledger = json('ledger')
const training = json('training')
const stability = json('stability')
const decomposition = json('decomposition')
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

function checkStats(s, limit = .01) {
  assert.equal(s.weeks, 156)
  assert.ok(Object.values(s).every(Number.isFinite))
  assert.ok(s.worst <= s.dd && s.dd <= 0 && s.mdd <= s.worst + 1e-12)
  for (const x of [s.maxBuy, s.maxSell]) assert.ok(x >= 0 && x <= limit + 1e-12)
  assert.ok([0, 1].includes(s.open) && s.count >= 0 && s.fees >= 0)
}


const rolling = {rotate:7776,locked:864,late:3456,constant:648,clock:9}
const research = ['high','steady','later','cautious']
const size = 5*3*6*6*18
const first = 4*3*6*6*18
const controls = {prior:[first,0],wait:[first,6],fresh:[first+6,0],pairWait:[size,6],pairFresh:[size+1,0]}
const tags = [...Object.keys(rolling), ...Object.keys(controls), ...research]
const keys = ids.flatMap(id => tags.map(tag => id + '-' + tag))
const clock = [0,1,2,3,5,8,11,17,22,29,38,44].map(i => slots[i+1])
const windows = [...clock.map((_,i) => [i]), [1,2,3,4], [2,3,4,5,6,7,8],
  [5,6,7,8,9,10], [9,10,11], [5,6,7,8], [0,2,4,6,8,10]]
const bands = [.0025,.005,.0075,.01,.015,.02,.03,.05]
const statuses = ['无信号','本季暂停','开仓','原仓未清','周内暂停',
  '停牌或开价触限','开价超出价带','可成交数量不足','现金不足']
const dates = Array.from({length:12}, (_,i) => days.filter(d => quarter(d) === i))
const fridays = Array.from({length:156}, (_,w) =>
  new Date(Date.UTC(2024,0,5 + 7*w)).toISOString().slice(0,10))
const valid = d => assert.equal(new Date(d).toISOString().slice(0,10), d)
const interval = a => assert.ok(a.length === 2 && a.every(Number.isFinite) && a[0] <= a[1])
function poolSpec(n) {
  // pattern, amount, market filter, ranking method, scan window
  if (n >= size) return [4,0,0,0,n === size ? 0 : 6]
  return [Math.floor(n/1944), Math.floor(n/648)%3, Math.floor(n/108)%6, Math.floor(n/18)%6, n%18]
}

test('三套模型、42 个账户、723 个交易日及独立账本完整', () => {
  sameKeys(models,ids)
  sameKeys(modes,tags)
  for (const id of ids) sameKeys(models[id].accounts,tags)
  assert.equal(keys.length,42)
  assert.equal(days.length,723)
  assert.equal(days[0],'2024-01-02')
  assert.equal(days.at(-1),'2026-12-25')
  for (const [i,d] of days.entries()) {
    valid(d)
    assert.ok(new Date(d).getUTCDay()%6 && (!i || d > days[i-1]))
  }
  assert.deepEqual(ledger.errors,{})
  sameKeys(ledger.accounts,keys)
  sameKeys(stability.accounts,keys)
  assert.deepEqual(fs.readdirSync(root).filter(f => f.endsWith('-fills.csv')).sort(),
    keys.map(k => k + '-fills.csv').sort())
  const m = stability.meta
  assert.deepEqual([m.start,m.end,m.days,m.weeks,m.initial,m.target,m.blockWeeks],
    [days[0],days.at(-1),days.length,156,1e5,.018,4])
  assert.equal(m.closedWeeks,156-new Set(days.map(week)).size)
  for (const y of ['2024','2025','2026'])
    assert.equal(m.annualWeeks[y], count(fridays,d => d.startsWith(y)))
})

test('训练标签留出七个交易日，16 个季度的样本与五项模型记录一致', () => {
  const {features,gain,history,events,usable,censored,immature,evaluated} = training
  assert.equal(features.length, new Set(features).size)
  assert.equal(gain.length,5)
  for (const a of gain) assert.ok(a.length === features.length && a.every(x => Number.isFinite(x) && x >= 0))
  assert.equal(events, usable+censored+immature)
  assert.equal(history.length,16)
  assert.equal(evaluated,history.slice(4).reduce((n,q) => n+q.test,0))
  for (const [i,q] of history.entries()) {
    const {first,last,labelsThrough,fromDay,through,pool,sample,test} = q
    for (const d of [first,last,labelsThrough,fromDay,through]) valid(d)
    assert.equal(quarter(first),i-4)
    assert.equal(quarter(last),i-4)
    assert.ok(fromDay <= through && through < labelsThrough && labelsThrough < first && first < last)
    if (i) assert.equal(labelsThrough,history[i-1].last)
    assert.ok(pool <= usable && sample >= Math.min(240000,pool) && sample <= pool && test > 0)
    if (i < 4) continue
    assert.equal(first,dates[i-4][0])
    assert.equal(last,dates[i-4].at(-1))
    const start = dateIndex.get(first)
    if (start >= 8) {
      assert.equal(dateIndex.get(labelsThrough),start-1)
      assert.equal(dateIndex.get(through),start-8)
    }
    if (start >= 500) assert.ok(dateIndex.get(fromDay) >= start-500)
  }
})

function checkQuarter(tag, account) {
  assert.equal(account.quarters.length,12)
  for (const [i,q] of account.quarters.entries()) {
    assert.equal(q.start,dates[i][0])
    assert.equal(q.end,dates[i].at(-1))
    assert.ok(q.rule.length === 5 && q.rule.every(Number.isInteger))
    const [pool,delay,band,exit,weight] = q.rule
    const [shape,amount,climate,rank,u] = poolSpec(pool)
    if (tag in rolling) {
      assert.equal(q.cutoff,i ? dates[i-1].at(-1) : training.history[3].last)
      assert.ok(q.begin <= q.cutoff && q.cutoff < q.start)
      const index = dateIndex.get(q.start)
      if (index >= 360) assert.equal(q.begin,days[index-360])
      assert.equal(q.grid,rolling[tag])
      assert.ok(Number.isInteger(q.eligible) && q.eligible >= 0 && q.eligible <= q.grid)
      if (!q.eligible) {
        assert.equal(q.score,null)
        assert.deepEqual(q.rule,[-1,0,3,5,2])
        assert.equal(q.weight,0)
        continue
      }
      assert.ok(Number.isFinite(q.score))
      assert.ok([0,1,4].includes(shape) && [0,2].includes(amount) && [0,2,4].includes(climate))
      assert.ok([0,1,3,5].includes(rank) && [0,2,4,6,9,11,12,14,17].includes(u))
      assert.ok(pool >= 0 && pool < size && !delay && band === 3)
      assert.ok([0,1,4,5].includes(exit) && [2,4,6].includes(weight))
      if (tag === 'locked') assert.equal(u,0)
      if (tag === 'late') assert.ok([6,9,11,14].includes(u))
      if (['constant','clock'].includes(tag)) assert.deepEqual([exit,weight],[5,2])
      if (tag === 'clock') assert.equal(pool-u, first)
    } else {
      assert.equal(q.cutoff,null)
      assert.deepEqual(q.rule,account.quarters[0].rule)
      if (tag in controls) assert.deepEqual(q.rule,[...controls[tag],3,5,2])
      else {
        assert.ok(pool >= 0 && pool < size && !delay && [1,3].includes(band))
        assert.ok(exit >= 0 && exit < 8 && [0,2,4,6,8,9].includes(weight))
        if (tag === 'later') assert.ok(Math.min(...windows[u]) >= 5)
        if (tag === 'cautious') assert.ok(weight <= 4)
      }
    }
    near(q.weight,budgets[weight])
  }
}

function checkSignals(id, tag, a, data) {
  const counts = {}
  assert.equal(Object.keys(data.observations).length,a.signals)
  for (const [i,d] of days.entries()) {
    const row = data.daily[i]
    const [candidate,status,early,late] = row.slice(5)
    for (const code of [candidate,early,late,row[3]]) if (code) assert.match(code,/^\d{6}$/)
    counts[status] = (counts[status] || 0)+1
    const q = a.quarters[quarter(d)]
    const [pool,delay,band,exit,weight] = q.rule
    const snap = data.observations[i]
    assert.equal(!!snap,!!candidate)
    assert.equal(status === '本季暂停',pool < 0)
    if (tag in controls) {
      const pick = ['prior','wait','pairWait'].includes(tag) ? early : late
      assert.equal(candidate, tag.startsWith('pair') && !(early && late) ? '' : pick)
    }
    if (!candidate) continue
    assert.equal(snap.length,11)
    const [at,submit,which,signal,open,up,avg,amount,weight0,width,target] = snap
    const [shape,f,c,,win] = poolSpec(pool)
    const u = clock.indexOf(at)
    assert.ok(u >= 0 && windows[win].includes(u))
    if (delay) assert.ok(u === 0 && delay === 6)
    assert.equal(submit,clock[delay || u])
    const names = training.features.slice(58+ids.indexOf(id)*4,62+ids.indexOf(id)*4)
    assert.ok(which.length && which.every(x => names.includes(x)))
    if (shape < 4) assert.ok(which.includes(names[shape]))
    assert.ok(up >= [0.55,0.55,0.45,0.45,0.50,0.60][c]-.000001 && up <= 1)
    if ([0,1,5].includes(c)) assert.ok(avg <= (c === 1 ? .02 : .0125)+1e-7)
    if (f === 2 && !delay) assert.ok(amount >= 1200)
    assert.ok(signal >= 0 && open >= 0 && amount >= 0)
    near(weight0,budgets[weight])
    near(width,bands[band])
    assert.ok(exit === 0 ? [0,1,2,3].includes(target) : target === -1)
    if (status === '开仓') {
      assert.ok(signal > 0 && open > 0 && Math.abs(open/signal-1) <= width+1e-8)
    }
    if (status === '开价超出价带') assert.ok(Math.abs(open/signal-1) > width+1e-8)
  }
  assert.deepEqual(counts,a.counts)
}
function checkPlan(q,t,buy,snap) {
  const [,,which,,,,,,weight,,horizon] = snap
  assert.equal(t.entry,days[t.day]+' '+snap[1])
  assert.deepEqual(t.which,which)
  near(t.weight,weight)
  const exit = q.rule[3], next = (t.day + 1)*48
  // The two rules based on the close have no known deadline on the purchase bar.
  const possible = [[ [0,42,90,186][horizon] ],[0],[42],[186],[42,186],[138],[0,186],[90]][exit]
  if ([4,6].includes(exit)) {
    assert.equal(buy.planned,'')
    assert.equal(buy.earliest,'')
    if (!t.legs.length) return
  } else {
    assert.equal(buy.planned,t.plan)
    assert.equal(buy.earliest,t.plan)
  }
  assert.ok(possible.some(k => stamp(next+k) === t.plan),t.plan)
}

function checkTrades(id, mode, data, account, audit) {
  const raw = read(id + '-' + mode + '-fills.csv')
  const hash = s => createHash('sha256').update(s).digest('hex')
  assert.ok([hash(raw), hash(raw.replace(/\r?\n/g, '\r\n'))].includes(audit.sha256))
  const lines = raw.replace(/^\uFEFF/, '').trimEnd().split(/\r?\n/)
  const fields = lines.shift().split(',')
  assert.deepEqual(fields, 'time code side requested qty price fee cash reason entryrule entry planned earliest imputed'.split(' '))
  const rows = lines.map(line => {
    const cells = line.split(',')
    assert.equal(cells.length, fields.length)
    return Object.fromEntries(fields.map((f, i) => [f, cells[i]]))
  })
  const {daily, trades} = data
  assert.equal(trades.length, account.entries)
  assert.equal(trades.length, audit.buys)
  assert.equal(rows.length, audit.buys + audit.sells)
  for (const [side,key] of [['B','clippedBuys'], ['S','clippedSells']])
    assert.equal(count(rows, r => r.side === side && +r.qty < +r.requested - 1e-5), audit[key])
  const fees = {commission:0, transfer:0, stamp:0, slippage:0}
  let cash = 1e5, basis, cost, pos = '', last = -1, ix = 0, nt = 0, leg = 0, imputed = 0
  let t, qty = 0, adjusted = 0, maxWeight = 0
  for (const [i, d] of days.entries()) {
    const [nav, balance, dd, holding, paused, candidate, status] = daily[i]
    assert.equal(paused, dd <= -.035)
    const [pool] = account.quarters[quarter(d)].rule
    assert.ok(statuses.includes(status), status)
    if (pool < 0) assert.equal(candidate, '')
    assert.equal(!candidate, ['无信号','本季暂停'].includes(status))
    if (candidate) assert.ok(/^\d{6}$/.test(candidate))
    let bought = false
    const lockedAtOpen = i > 0 && week(days[i-1]) === week(d) && daily[i-1][4]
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
        assert.ok(!lockedAtOpen)
        assert.equal(pos, '')
        assert.equal(row.code, candidate)
        assert.equal(row.reason, '开仓')
        assert.equal(n % 100, 0)
        assert.equal(want % 100, 0)
        const q = account.quarters[quarter(d)]
        assert.ok(q.rule[0] >= 0)
        t = trades[nt++]
        assert.equal(t.day, i)
        assert.equal(t.entry, row.time)
        assert.equal(t.price, price)
        assert.equal(t.size, n)
        checkPlan(q, t, row, data.observations[i])
        basis = cash
        // Prior sales during this session can fund the new order. The opening
        // price is band-limited, but its full-bar VWAP may fall outside the band.
        const reserve = data.observations[i][3] * (1 + bands[q.rule[2]])
        const budget = Math.min(cash * t.weight, cash - 6)
        assert.ok(want * reserve * 1.00131 <= budget + .0001)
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
        assert.deepEqual([s.at,s.n,s.px,s.fee], [row.time,n,price,+row.fee])
        assert.equal(row.earliest, t.plan)
        if (Math.abs(want - qty) > 1e-5) {
          assert.ok(leg === 1 || t.legs[leg-2].at.slice(0,10) < d)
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
      const description = account.quarters[quarter(days[t.day])].description
      if (description) assert.equal(description, row.entryrule)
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
  assert.equal(count(trades, t => {
    const band = account.quarters[quarter(days[t.day])].rule[2]
    return Math.abs(t.price / data.observations[t.day][3] - 1) > bands[band] + 1e-8
  }), account.stats.gap)
  near(closed.reduce((x,t) => x + t.net, 0), audit.realized, 1e-6)
}


// Natural calendar weeks, including weeks with no transactions or no sessions.
function checkSeries(a, limit = .01) {
  const {stats:s,weekly} = a
  checkStats(s, limit)
  assert.equal(weekly.length, 156)
  for (const pair of weekly) {
    assert.ok(pair.length === 2 && pair.every(Number.isFinite))
    assert.ok(pair[0] > -1 && pair[1] >= -1 && pair[1] <= 0)
  }
  const wr = weekly.map(x => x[0]), dd = weekly.map(x => x[1])
  near(mean(wr), s.ret)
  near(mean(dd), s.dd)
  near(Math.min(...dd), s.worst)
  near(wr.reduce((x,y) => x * (1+y), 1) - 1, s.total)
  near(Math.sqrt(mean(wr.map(x => (x-s.ret)**2))), s.vol)
  assert.equal(count(wr, x => x >= .018), s.hits)
  assert.equal(count(dd, x => x < -.04), s.breaches)
  assert.ok(Number.isInteger(s.count) && s.win >= 0 && s.win <= 1)
  near(s.win * s.count, Math.round(s.win * s.count))
  assert.ok(s.exposure >= 0 && s.exposure <= 1)
}

function checkWeeks(daily, a, l, baseline, z) {
  checkSeries(a)
  const s = a.stats
  assert.equal(daily.length, days.length)
  assert.equal(count(daily, d => d[5]), a.signals)
  assert.equal(count(daily, d => statuses.slice(5).includes(d[6])), s.denied)
  const reconstructed = []
  let nav = 1e5, cursor = 0
  for (const [w, [ret, dd]] of a.weekly.entries()) {
    const start = nav
    let low = 0
    while (cursor < days.length && week(days[cursor]) === w) {
      const row = daily[cursor++]
      assert.ok(row[2] <= low && row[2] >= -1)
      low = row[2]
      nav = row[0]
    }
    reconstructed.push(nav / start - 1)
    near(nav / start - 1, ret)
    near(low, dd)
  }
  assert.equal(cursor, days.length)
  near(nav, l.end_nav, .000006)
  near(Math.min(...a.weekly.map(x => x[0])), l.worstWeek)
  near(mean(daily.map(([n,c]) => 1-c/n)), s.exposure)
  for (const k of ['weeks','ret','dd','worst','mdd','open','fees']) near(s[k], l[k], 1e-7)
  assert.equal(s.count, l.trades)
  near(s.win, l.wins / Math.max(l.trades, 1))
  near(s.maxBuy, l.buy_max_rate)
  near(s.maxSell, l.sell_max_rate)
  near(s.total, l.cumulative)
  near(l.realized + l.openPnl, l.end_nav - 1e5, 1e-6)
  assert.ok(Object.values(l.maxErrors).every(x => x >= 0 && x < 1e-6))

  const wr = reconstructed
  const [maxError,worst] = [Math.max(...wr.map((v,i) => Math.abs(v-a.weekly[i][0]))), Math.min(...wr)]
  assert.equal(z.weeks,156)
  near(maxError,z.maxWeeklyError,1e-12)
  near(mean(wr),z.ret)
  near(worst,z.worst)
  assert.equal(fridays[wr.indexOf(worst)],z.worstFriday)
  near(mean([...wr].sort((x,y) => x-y).slice(0,-5)),z.minusFive)
  for (const y of ['2024','2025','2026']) near(mean(wr.filter((_,i) => fridays[i].startsWith(y))),z.annual[y])
  interval(z.ci95)
  interval(z.delta95)
  assert.ok(z.hitRate >= 0 && z.hitRate <= 1)
  near(z.hitRate*stability.meta.draws,Math.round(z.hitRate*stability.meta.draws))
  near(z.delta,s.ret-baseline.stats.ret)
  if (a === baseline) assert.deepEqual(z.delta95,[0,0])
}

function pairedControls(id, model) {
  const {curve,accounts} = model
  const reference = json(id+'-prior')
  let common = 0, different = 0
  for (const row of reference.daily) {
    if (row[7] && row[8]) {
      common++
      if (row[7] !== row[8]) different++
    }
  }
  const early = count(reference.daily,row => row[7])
  const late = count(reference.daily,row => row[8])
  assert.equal(accounts.prior.signals,early)
  assert.equal(accounts.wait.signals,early)
  assert.equal(accounts.fresh.signals,late)
  assert.equal(accounts.pairFresh.signals,common)
  assert.equal(accounts.pairWait.signals,common)
  assert.deepEqual(curve.map(t => t.at),clock)
  for (const row of curve) {
    assert.equal(row.common + row.added, row.days)
    assert.equal(row.common + row.lost, early)
    assert.ok(row.days <= days.length && row.events >= row.days)
    assert.ok(row.new >= 0 && row.new <= row.events)
    assert.ok(row.different >= 0 && row.different <= row.common)
    assert.ok(row.fresh.count + row.fresh.open <= row.days)
    assert.ok(row.wait.count + row.wait.open <= early)
    for (const k of ['wait','fresh']) checkStats(row[k])
  }
  assert.equal(curve[0].new,0)
  assert.equal(curve[0].different,0)
  assert.equal(curve[0].common,early)
  assert.equal(curve[6].days,late)
  assert.equal(curve[6].common,common)
  assert.equal(curve[6].different,different)
  for (const k of ['wait','fresh']) {
    assert.deepEqual(curve[0][k],accounts.prior.stats)
    assert.deepEqual(curve[6][k],accounts[k].stats)
  }
  const poolDays = new Map(), quotes = new Map()
  const left = json(id+'-wait'), right = json(id+'-fresh')
  for (const [tag,a] of Object.entries(accounts)) {
    const data = json(id+'-'+tag)
    for (const [i,row] of data.daily.entries()) {
      const [, , , , ,pick,,open,late] = row
      assert.deepEqual([open,late],reference.daily[i].slice(7,9))
      const [pool] = a.quarters[quarter(days[i])].rule
      const k = i+'/'+pool
      const event = data.observations[i]
      const selection = [pick,event?.[0]]
      if (poolDays.has(k)) assert.deepEqual(selection,poolDays.get(k))
      else poolDays.set(k,selection)
      if (!event) continue
      if (tag === 'pairWait') assert.deepEqual(event,left.observations[i])
      if (tag === 'pairFresh') assert.deepEqual(event,right.observations[i])
      if (tag === 'wait') {
        const early = reference.observations[i]
        // Wait keeps the original pattern and market reading. Its reference
        // price comes from the later bar, not the 09:35 stock selection.
        assert.deepEqual([event[0],event[2],event[5],event[6]],[early[0],early[2],early[5],early[6]])
      }
      const stockTime = [i,pick,event[1]].join('/')
      const quote = [event[3],event[4],event[7]]
      if (quotes.has(stockTime)) assert.deepEqual(quote,quotes.get(stockTime))
      else quotes.set(stockTime,quote)
    }
  }
}

function screen(id) {
  const {accounts,grid} = models[id]
  const {books,n,qualified,joint,allQualified,allJoint} = grid
  assert.equal(n,books*8*6*2)
  assert.ok(books <= size && books >= 1)
  assert.ok(n >= qualified && qualified >= joint && joint >= allJoint && allJoint >= 0)
  assert.ok(qualified >= allQualified && allQualified >= allJoint)
  const met = s => s.count >= 72 && s.dd >= -.04
  const tested = a => [a.stats,...['buy','sell','both','reset'].map(k => a.scenario[k])]
  assert.equal(accounts.high.stats.ret >= .018,joint > 0)
  assert.equal(tested(accounts.steady).every(s => s.ret >= .018),allJoint > 0)
  for (const tag of research) {
    const cases = tested(accounts[tag])
    assert.ok(met(cases[0]))
    assert.ok(cases[0].ret <= accounts.high.stats.ret + 1e-12)
    if (tag !== 'high') assert.ok(cases.every(met))
    if (tag === 'cautious') assert.ok(cases.every(s => s.mdd >= -.20))
    if (cases.every(met)) assert.ok(Math.min(...cases.map(s => s.ret)) <=
      Math.min(...tested(accounts.steady).map(s => s.ret))+1e-12)
  }
}

function decompose(id) {
  const {method:m,models:parts} = decomposition
  assert.deepEqual([m.days,m.weeks,m.block,m.prior,m.size],[days.length,156,4,0,7])
  assert.deepEqual([m.first,m.last],[days[0],days.at(-1)])
  assert.deepEqual(m.bits,{timing:1,band:2,size:4})
  const {rows,shapley,delta,checks} = parts[id]
  assert.equal(rows.length,8)
  for (const [i,r] of rows.entries()) {
    assert.equal(i,r.mask)
    assert.deepEqual(r.active,Object.keys(m.bits).filter(k => m.bits[k]&i))
    checkSeries(r)
  }
  for (const [tag,index] of [['prior',0],['size',7]]) {
    const c = checks[tag], s = rows[index].stats
    near(c.maxStatsError,0)
    near(c.maxWeeklyError,0)
    assert.equal(c.daily,days.length)
    assert.equal(c.entries,s.count+s.open)
    assert.equal(c.scenarios.length,12)
    assert.ok(c.signals >= c.entries)
  }
  assert.equal(checks.prior.signals,checks.size.signals)
  for (const key of ['ret','dd']) {
    interval(delta[key+'95'])
    near(delta[key],rows[7].stats[key]-rows[0].stats[key])
    let sum = 0
    for (const [name,bit] of Object.entries(m.bits)) {
      // Independent subset formula for 3-player Shapley values.
      let effect = 0
      for (let mask=0; mask<8; mask++) if (!(mask&bit)) {
        const weight = mask === 0 || (mask|bit) === 7 ? 1/3 : 1/6
        effect += weight * (rows[mask|bit].stats[key]-rows[mask].stats[key])
      }
      near(shapley[name][key],effect)
      interval(shapley[name][key+'95'])
      sum += effect
    }
    near(sum,delta[key])
  }
}

for (const id of ids) {
  const model = models[id]
  test(id+' 早盘与 10:30 交集、锁股与重选、逐时点事件', () => pairedControls(id,model))
  test(id+' 事后筛选的成交和回撤门槛、单情景与五情景目标', () => screen(id))
  test(id+' 第十二轮八个组合的周序列与三因素归因', () => decompose(id))
  for (const tag of tags) {
    const key = id+'-'+tag
    test(key+' 选参时序、信号、递延、T+1、逐笔资金、独立账本与稳定性', () => {
      const a = model.accounts[tag], l = ledger.accounts[key], z = stability.accounts[key]
      const data = json(key)
      checkQuarter(tag,a)
      checkSignals(id,tag,a,data)
      checkTrades(id,tag,data,a,l)
      assert.equal(z.prior,id+'-prior')
      checkWeeks(data.daily,a,l,model.accounts.prior,z)
      sameKeys(a.scenario,['buy','sell','both','reset','resetBuy','ten','tenReset','lateCost',
        'cost','small','band','reserve'])
      for (const [label,s] of Object.entries(a.scenario)) {
        checkStats(s,label==='small' ? .005 : .01)
        assert.ok(s.count+s.open <= a.signals)
        if (label === 'band') assert.equal(s.gap,0)
      }
    })
  }
}

test('时点图按重选减等待展示，两组配对差来自相同周序列',()=>{
 const changes=json('changes').models
 const src=fs.readFileSync(path.join(local?__dirname:root,'rescan.js'),'utf8')
 assert.match(src,/difference=r\.fresh\[axis\]-r\.wait\[axis\]/)
 assert.match(src,/pp\(difference\)/)
 for(const id of ids){
  const a=models[id].accounts
  const prev=decomposition.models[id].rows
  for(const [t,diff] of Object.entries(changes[id])){
   const [x,y]=t.split('-')
   const ref=y==='adaptive'?prev[7]:y==='previous'?prev[0]:a[y]
   for(const field of ['ret','dd']){
    near(diff[field],a[x].stats[field]-ref.stats[field])
    const [lo,hi]=diff[field+'95']
    assert.ok(Number.isFinite(lo)&&Number.isFinite(hi)&&hi>=lo)
   }
  }
 }
})
test('当时截面核对无差异，补充模拟的信号计数与样本门槛独立',()=>{
 const p=json('prefix'),a=json('laiqu-reference')
 assert.equal(p.mismatches,0)
 assert.equal(p.dueChecked,training.evaluated)
 assert.equal(p.marketChecks,723*12)
 for(const id of ids){
  assert.equal(p.models[id].common,models[id].curve[6].common)
  assert.equal(p.models[id].different,models[id].curve[6].different)
  assert.equal(p.models[id].newAt1030,models[id].curve[6].new)
 }
 assert.equal(Object.keys(a.accounts).length,4)
 for(const q of Object.values(a.accounts)){
  assert.equal(q.weekly.length,156)
  near(q.stats.ret,mean(q.weekly.map(w=>w[0])))
  near(q.stats.dd,mean(q.weekly.map(w=>w[1])))
  assert.equal(q.decisions.length,q.coverage.peers.days)
  assert.equal(q.stats.count+q.stats.open,q.entries)
 }
})
