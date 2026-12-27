'use strict'
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
// A checked-out repository has sibling paths/execution and paths/quality. During
// research this file instead sits beside release/, one level below work/.
const local = path.basename(__dirname) === 'round12'
const root = process.env.EXECUTION_DIR || path.join(__dirname, local ? 'release' : '../frontier/paths/execution')
const previous = process.env.QUALITY_DIR || (local ? path.join(__dirname, '../round11/release') : path.join(root, '../quality'))
const r11 = JSON.parse(fs.readFileSync(path.join(previous, 'report.json'), 'utf8'))
const read = name => fs.readFileSync(path.join(root, name), 'utf8')
const json = stem => JSON.parse(read(stem + '.json').replace(/^\uFEFF/, ''))
const { days, env, models, timings } = json('report')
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

function checkStats(s, limit = .01) {
  assert.equal(s.weeks, 156)
  assert.ok(Object.values(s).every(Number.isFinite))
  assert.ok(s.worst <= s.dd && s.dd <= 0 && s.mdd <= s.worst + 1e-12)
  for (const x of [s.maxBuy, s.maxSell]) assert.ok(x >= 0 && x <= limit + 1e-12)
  assert.ok([0, 1].includes(s.open) && s.count >= 0 && s.fees >= 0)
}

const controls = ['prior','best','robust','compact']
const bands = [.0025,.005,.0075,.01,.015,.02,.03,.05]
const fixed = [0,1,2,3,4,5,8,11,17,22,25,29,35,41]
const dates = Array.from({length:12}, (_, i) => days.filter(d => quarter(d) === i))
const statuses = ['无信号','本季暂停','开仓','原仓未清','周内暂停','未等到买点',
  '停牌或开价触限','开价超出价带','可成交不足一手或最低数量','现金不足']
const accountKeys = ids.flatMap(id => Object.keys(models[id].accounts).map(tag => id + '-' + tag))
const oldAccount = (id,tag) => r11.models[id].accounts[tag]

test('交易日历、环境与第十一轮一致，所有账户均有成交表和独立复核', () => {
  sameKeys(models, ids)
  for (const id of ids) {
    assert.ok(Array.isArray(timings[id]) && timings[id].length >= 405)
    assert.ok(timings[id].every(x => typeof x === 'string' && x.trim()))
  }
  assert.equal(days.length, 723)
  assert.equal(dateIndex.size, days.length)
  assert.equal(days[0], '2024-01-02')
  assert.equal(days.at(-1), '2026-12-25')
  assert.deepEqual(days, r11.days)
  assert.deepEqual(env, r11.env)
  assert.equal(days.length, env.length)
  for (const [i,d] of days.entries()) {
    assert.equal(new Date(d).toISOString().slice(0,10), d)
    assert.ok(new Date(d).getUTCDay() % 6 && (!i || d > days[i-1]))
    assert.ok(env[i].length >= 4 && env[i].every(Number.isFinite))
  }
  assert.deepEqual(ledger.errors, {})
  sameKeys(ledger.accounts, accountKeys)
  assert.deepEqual(fs.readdirSync(root).filter(k => k.endsWith('-fills.csv')).sort(),
    accountKeys.map(k => k + '-fills.csv').sort())
})

function checkTrace(id, tag, account) {
  const q = account.quarters
  assert.equal(q.length, 12)
  q.forEach((x,i) => {
    assert.equal(x.start, dates[i][0])
    assert.equal(x.end, dates[i].at(-1))
    assert.ok(x.rule.length === 5 && x.rule.every(Number.isInteger))
    if (x.cutoff != null) {
      assert.equal(new Date(x.cutoff).toISOString().slice(0,10), x.cutoff)
      assert.ok(x.cutoff < x.start)
      if (x.first) assert.ok(x.first <= x.cutoff)
    }
    const [pool,trigger,band,exit,weight] = x.rule
    assert.ok(pool >= -1 && pool < 2768)
    assert.ok(trigger >= 0 && trigger < timings[id].length)
    if (tag === 'specific' && pool >= 0) assert.equal(trigger, 404)
    assert.ok(band >= 0 && band < bands.length)
    assert.ok(exit >= 0 && exit <= 5)
    assert.ok(weight >= 0 && weight < budgets.length)
    if ('weight' in x) near(x.weight, pool < 0 ? 0 : budgets[weight])
  })
}
// The first 14 specifications use fixed bars, followed by 390 ordinary
// conditions and a separate custom gate. The export supports time checks,
// but cannot reconstruct the first qualifying bar without the underlying tape.
function checkPlan(id, q, t, buy) {
  const [,trigger,,r] = q.rule, next = (t.day + 1) * 48
  assert.equal(t.confirm, t.entry)
  assert.ok(Number.isInteger(t.slot) && t.slot >= 0 && t.slot <= (trigger <= 404 ? 41 : 46))
  assert.equal(bar(t.entry), t.day * 48 + t.slot + 1)
  assert.ok(t.signal > 0 && t.amount > 0 && t.which.length > 0)
  if (trigger < fixed.length) assert.equal(t.slot, fixed[trigger])
  else if (trigger === 404) assert.ok(t.slot >= 1)
  else if (trigger < 404) {
    const code = trigger - fixed.length
    const deadline = [2,5,11,22,41][Math.floor(code / 6) % 5]
    assert.ok(t.slot <= deadline && (t.slot > 0 || code % 6 !== 0))
  }
  const conditional = r === 4 || (r === 5 && id === 'bibabu')
  if (conditional) {
    // A close-based exit cannot already be known when entering intraday.
    assert.equal(buy.planned, '')
    assert.equal(buy.earliest, '')
    const profit = t.close > t.price
    if (t.legs.length) assert.equal(t.test, Number(profit))
    assert.equal(t.plan, stamp(next + (profit ? (r === 4 ? 186 : 189) : 42)))
  } else {
    const clocks = [[0,42,90,186], [0], [42], [186], [], id === 'moon' ? [0,38,86,182] : [190]]
    assert.equal(t.test, -1)
    assert.equal(buy.planned, t.plan)
    assert.equal(buy.earliest, t.plan)
    assert.ok(clocks[r].some(k => stamp(next+k) === t.plan), t.plan)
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
  for (const [side,key] of [['B','clippedBuys'], ['S','clippedSells']])
    assert.equal(count(rows, r => r.side === side && +r.qty < +r.requested - 1e-5), audit[key])
  const fees = {commission:0, transfer:0, stamp:0, slippage:0}
  let cash = 1e5, basis, cost, pos = '', last = -1, ix = 0, nt = 0, leg = 0, imputed = 0
  let t, qty = 0, adjusted = 0, maxWeight = 0
  for (const [i, d] of days.entries()) {
    const [nav, balance, dd, holding, paused, candidate, status] = daily[i]
    assert.equal(paused, dd <= -.035)
    const [pool, trigger] = account.quarters[quarter(d)].rule
    assert.ok(statuses.includes(status), status)
    if (pool < 0) assert.equal(candidate, '')
    if (status === '未等到买点') assert.ok(candidate && trigger !== 0)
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
        checkPlan(id, q, t, row)
        basis = cash
        // Prior sales during this session can fund the new order. The opening
        // price is band-limited, but its full-bar VWAP may fall outside the band.
        const reserve = t.signal * (1 + bands[q.rule[2]])
        const observed = data.observations[i]
        const dynamic = q.feature != null
        if (dynamic) assert.equal(observed.passed,observed.observed>=observed.threshold)
        const locked = dynamic && observed.passed ? q.trueIndex : q.rule[4]
        near(t.weight,budgets[locked]); near(observed.weight,t.weight)
        assert.equal(t.slot,observed.slot)
        near(t.signal,observed.px)
        near(t.amount,observed.signalAmt)
        const budget = Math.min(cash * budgets[locked], cash - 6)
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
        assert.deepEqual([s.at,s.due,s.trigger,s.why,s.n,s.px,s.want,s.fee],
          [row.time,row.earliest,row.trigger,row.decision,n,price,want,+row.fee])
        assert.equal(row.trigger, '')
        assert.equal(s.why, '按期退出')
        assert.equal(row.earliest, t.plan)
        assert.ok(s.ref == null)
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
  if ('imputed' in account) assert.equal(imputed, account.imputed)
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
    return Math.abs(t.price / t.signal - 1) > bands[band] + 1e-8
  }), account.stats.gap)
  near(closed.reduce((x,t) => x + t.net, 0), audit.realized, 1e-6)
}


// These checks apply identically to the parent account and every stress run.
// Empty weeks stay in the denominator. Never substitute the stress return
// of a different baseline when computing changes in mean performance.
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
function sameStats(s, reference) {
  for (const k of Object.keys(reference)) near(s[k], reference[k], k === 'fees' ? 1e-6 : 1e-10)
}
function checkScenarios(a) {
  for (const k of ['buy','sell','both','reset']) assert.ok(a.scenario[k], k)
  for (const [k,scene] of Object.entries(a.scenario)) {
    checkSeries(scene, k === 'small' ? .005 : .01)
    const diff = scene.weekly.map(([r],i) => r - a.weekly[i][0])
    near(mean(diff), scene.stats.ret - a.stats.ret)
    if (k === 'normal') {
      sameStats(scene.stats, a.stats)
      assert.deepEqual(scene.weekly, a.weekly)
    }
    if (k === 'band') assert.equal(scene.stats.gap, 0)
  }
  const changes = a.weekly.map(([x],i) => {
    const ret = k => a.scenario[k].weekly[i][0]
    const buy = ret('buy') - x, sell = ret('sell') - x
    const interaction = ret('both') - x - buy - sell
    const reset = ret('reset') - ret('both')
    return [buy,sell,interaction,reset]
  })
  const [buy,sell,interaction,reset] = [0,1,2,3].map(j => mean(changes.map(row => row[j])))
  near(a.stats.ret + buy + sell + interaction, a.scenario.both.stats.ret)
  near(a.stats.ret + buy + sell + interaction + reset, a.scenario.reset.stats.ret)
}
function checkWeeks(daily, a, l) {
  checkSeries(a)
  const s = a.stats
  assert.equal(daily.length, days.length)
  assert.equal(count(daily, d => d[5]), a.signals)
  assert.equal(count(daily, d => statuses.slice(6).includes(d[6])), s.denied)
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
}

for (const id of ids) {
  const accounts = models[id].accounts
  test(id + ' 同日同池的候选不随买点、卖点和预算变化', () => {
    const picks = new Map(), triggers = new Map(), prices = new Map()
    for (const [tag,a] of Object.entries(accounts)) {
      const {daily,trades} = json(id + '-' + tag)
      for (const [i,row] of daily.entries()) {
        const [pool,signal] = a.quarters[quarter(days[i])].rule
        const key = i + '/' + pool
        if (picks.has(key)) assert.equal(row[5], picks.get(key), tag + ' ' + days[i])
        else picks.set(key, row[5])
        if (!row[5]) continue
        const route = i + '/' + row[5] + '/' + signal
        const waiting = row[6] === '未等到买点'
        if (triggers.has(route)) assert.equal(waiting, triggers.get(route))
        else triggers.set(route, waiting)
      }
      for (const t of trades) {
        const k = t.entry + '/' + t.code
        const quote = [t.signal, t.amount, t.price]
        if (prices.has(k)) assert.deepEqual(quote, prices.get(k))
        else prices.set(k, quote)
      }
    }
  })
  for (const tag of controls) test(id + ' ' + tag + ' 零等待复现第十一轮的账户、每日持仓与成交压力', () => {
    const b = oldAccount(id, tag)
    const expected = b.quarters.map(({rule:[p,r,w]}) => [p,0,3,r,w])
    const matching = Object.keys(accounts).filter(k =>
      JSON.stringify(accounts[k].quarters.map(q => q.rule)) === JSON.stringify(expected))
    const key = matching.find(k => k.toLowerCase().includes(tag)) || matching[0]
    assert.ok(key, id + ' ' + tag + ' 未找到第十一轮复现组')
    const a = accounts[key]
    sameStats(a.stats, b.stats)
    assert.equal(a.entries, b.entries)
    assert.equal(a.signals, b.signals)
    for (const [k,scene] of Object.entries(a.scenario)) {
      const stress = b.stress[k === 'both' ? 'delay' : k]
      if (stress) sameStats(scene.stats, stress)
    }
    assert.equal(a.weekly.length, b.weekly.length)
    for (const [i,pair] of a.weekly.entries()) {
      near(pair[0], b.weekly[i][0], 1e-11)
      near(pair[1], b.weekly[i][1], 1e-11)
    }
    const current = json(id + '-' + key)
    const old = JSON.parse(fs.readFileSync(path.join(previous, id + '-' + tag + '.json'), 'utf8'))
    for (const [i,row] of current.daily.entries()) {
      for (let j = 0; j < 3; j++) near(row[j], old.daily[i][j], j < 2 ? .000011 : 1e-11)
      assert.deepEqual(row.slice(3,7), old.daily[i].slice(3,7))
    }
  })
  for (const [tag,a] of Object.entries(accounts)) {
    const key = id + '-' + tag
    test(key + ' 触发与成交时序、T+1、现金费用、持仓和独立净值', () => {
      const l = ledger.accounts[key], data = json(key)
      checkTrace(id, tag, a)
      checkWeeks(data.daily, a, l)
      checkTrades(id, tag, data, a, l)
    })
    test(key + ' 各情景周收益、回撤与买卖延迟归因', () => checkScenarios(a))
  }
}


test('配对归因与真实的分时委托一致，重新核对每个订单情境',()=>{
 const attribution=json('attribution')
 for(const id of ids)for(const [tag,x] of Object.entries(models[id].accounts)){
  const key=id+'-'+tag,book=json(key),p=attribution.models[id].accounts[tag]
  for(const f of ['ret','dd']){
   const v=k=>x.scenario[k].stats[f],b=x.stats[f],z=p[f]
   near(z.buy.mean,(v('buy')-b+v('both')-v('sell'))/2)
   near(z.sell.mean,(v('sell')-b+v('both')-v('buy'))/2)
   near(z.buy.mean+z.sell.mean,v('both')-b)
   near(z.total.mean,v('both')-b)
   near(z.reset.mean,v('reset')-v('both'))
  }
  assert.equal(Object.keys(book.observations).length,x.signals)
  const totals={normal:0,buy:0,sell:0,both:0,reset:0}
  let confirmed=0
  for(const [k,r] of Object.entries(book.observations)){
   const i=Number(k),d=days[i],q=x.quarters[quarter(d)],row=book.daily[i]
   assert.ok(row[5]&&r.initial>0)
   if(q.feature!=null){
    assert.equal(r.passed,r.observed>=r.threshold)
    near(r.weight,r.passed?q.trueWeight:q.weight)
   }else near(r.weight,q.weight)
   if(r.slot===-1){assert.equal(row[6],'未等到买点');continue}
   confirmed++
   assert.equal(r.at,slots[r.slot+1]);assert.equal(r.later,slots[r.slot+2])
   for(const label of Object.keys(totals)){
    const [state,t]=r.scenes[label]
    const stale=['buy','both','reset'].includes(label),price=label==='reset'?r.refresh:r.px
    const open=stale?r.openingLate:r.openingNext
    if(state===5)assert.ok(Math.abs(open/price-1)>bands[q.rule[2]]+1e-8)
    if(!t){assert.notEqual(state,1);continue}
    totals[label]++;assert.equal(state,1)
    assert.equal(t[0],stale?r.later:r.at)
    assert.ok(price>0&&Math.abs(open/price-1)<=bands[q.rule[2]]+1e-8)
    assert.ok(t[1]>0 && t[2]>=100)
    if(t[3])assert.ok(t[3].slice(0,10)>d&&Number.isFinite(t[4]))
    if(label==='normal'){
      const event=book.trades.find(u=>u.day===i)
      near(t[1],event.price,.0000051);assert.equal(t[2],event.size)
      if(event.closed){near(event.net,t[4],.00501);assert.equal(event.legs.at(-1).at,t[3])}
    }
   }
  }
  assert.equal(confirmed,x.confirmed)
  for(const [label,n] of Object.entries(totals)){
   const s=label==='normal'?x.stats:x.scenario[label].stats
   assert.equal(n,s.count+s.open)
  }
 }
})
test('用已发布的真实数据渲染全部方案，切换常用情境并查看首末日',async()=>{
 const vm=require('node:vm'),src=local?__dirname:root
 const js=fs.readFileSync(path.join(src,'execution.js'),'utf8')
 const html=fs.readFileSync(path.join(src,'index.html'),'utf8')
 const elements=new Map(),errors=[],none=()=>{}
 const el=sel=>{
  if(!elements.has(sel)){
   if(/^#\w+$/.test(sel))assert.ok(html.includes('id="'+sel.slice(1)+'"'),sel)
   elements.set(sel,{value:'',dataset:{},classList:{add:none,toggle:none},querySelectorAll:()=>[],closest(){return this},setAttribute:none,removeAttribute:none})
  }
  return elements.get(sel)
 }
 const document={querySelector:el,querySelectorAll:()=>[],documentElement:el('html')}
 const ctx={document,URL,location:{href:'https://example.org/execution/',hash:''},
   history:{replaceState:none},AbortSignal,console:{error:e=>errors.push(e)},addEventListener:none,
   fetch:async(file)=>({ok:true,json:()=>json(file.slice(2,-5))})}
 vm.runInNewContext(js,ctx)
 const tick=()=>new Promise(resolve=>setImmediate(resolve))
 await tick()
 for(const id of ids){
  el('#systems').onclick({target:{closest:()=>({dataset:{id}})}})
  await tick()
  for(const tag of Object.keys(models[id].accounts)){
    el('#method').onchange({target:{value:tag}})
    await tick()
    assert.deepEqual(errors,[])
    assert.equal(el('#page').hidden,false)
    assert.ok(el('#bars12').innerHTML.includes('都晚并重算'))
    assert.ok(el('#downloads').innerHTML.includes(id+'-'+tag+'-fills.csv'))
    assert.ok(el('#quarters12').innerHTML.includes('2024-01-02'))
    el('#scope').value='all';el('#scope').onchange()
    for(const d of [0,360,722]){
      el('#day').onchange({target:{value:d}})
      assert.ok(el('#state').innerHTML.includes(days[d]))
    }
  }
 }
})
