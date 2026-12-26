'use strict'
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
// A checked-out repository has sibling paths/quality and paths/exits. During
// research this file instead sits beside release/, one level below work/.
const local = path.basename(__dirname) === 'round11'
const root = process.env.QUALITY_DIR || path.join(__dirname, local ? 'release' : '../frontier/paths/quality')
const previous = process.env.EXIT_DIR || (local ? path.join(__dirname, '../round10/release') : path.join(root, '../exits'))
const r10 = JSON.parse(fs.readFileSync(path.join(previous, 'report.json'), 'utf8'))
const read = name => fs.readFileSync(path.join(root, name), 'utf8')
const json = stem => JSON.parse(read(stem + '.json').replace(/^\uFEFF/, ''))
const { days, env, models } = json('report')
const training = json('training')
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

const names = {moon:'高位换手', bibabu:'低位首板预备', laiqu:'领涨股回踩'}
const anchor = {moon:[324,5,3], bibabu:[1956,5,9], laiqu:[540,5,2]}
const tags = Object.keys(models.moon.accounts)
const dates = Array.from({length:12}, (_, i) => days.filter(d => quarter(d) === i))
const validDate = d => assert.equal(new Date(d).toISOString().slice(0,10), d)
test('三套模型的账户、日历和市场环境对齐，不漏验成交表', () => {
  sameKeys(models, ids)
  assert.ok(tags.includes('prior') && tags.includes('clock'))
  assert.deepEqual(days, r10.days)
  assert.deepEqual(env, r10.env)
  assert.equal(days.length, 723)
  assert.equal(env.length, days.length)
  assert.equal(days[0], '2024-01-02')
  assert.equal(days.at(-1), '2026-12-25')
  days.forEach((d,i) => {
    validDate(d)
    assert.ok(new Date(d).getUTCDay() % 6 && (!i || d > days[i-1]))
    assert.ok(env[i].length >= 4 && env[i].every(Number.isFinite))
  })
  for (const id of ids) sameKeys(models[id].accounts, tags)
  const keys = ids.flatMap(id => tags.map(tag => id + '-' + tag))
  assert.deepEqual(ledger.errors, {})
  sameKeys(ledger.accounts, keys)
  assert.deepEqual(fs.readdirSync(root).filter(k => k.endsWith('-fills.csv')).sort(),
    keys.map(k => k + '-fills.csv').sort())
})

test('滚动训练的五个目标、样本覆盖与七个交易日的标签隔离', () => {
  const {quarters,n,complete,features,targets} = training
  assert.deepEqual(targets, ['late','weak','loss','gain','sensitive'])
  assert.equal(features.length, 146)
  assert.equal(new Set(features).size, features.length)
  assert.ok(features.every(k => typeof k === 'string' && k && !targets.includes(k)))
  assert.ok(Number.isInteger(n) && Number.isInteger(complete) && n >= complete && complete > 0)
  assert.equal(quarters.length, 16)
  let live = 0
  for (const [i,q] of quarters.entries()) {
    const {firstTrain, lastTrain, lastLabel, start, end, train} = q
    for (const d of [firstTrain,lastTrain,lastLabel,start,end]) validDate(d)
    assert.equal(quarter(start), i - 4)
    assert.equal(quarter(end), i - 4)
    assert.ok(firstTrain <= lastTrain && lastTrain < lastLabel && lastLabel < start && start < end)
    if (i) assert.equal(lastLabel, quarters[i-1].end)
    assert.ok(Number.isInteger(train) && train > 0 && train <= complete)
    assert.ok(Number.isInteger(q.live) && q.live > 0)
    live += q.live
    if (i < 4) continue
    assert.equal(start, dates[i-4][0])
    assert.equal(end, dates[i-4].at(-1))
    const begin = dateIndex.get(start)
    if (begin >= 8) {
      assert.equal(dateIndex.get(lastLabel), begin - 1)
      assert.equal(dateIndex.get(lastTrain) + 7, dateIndex.get(lastLabel))
    }
    if (begin >= 500) assert.ok(dateIndex.get(firstTrain) >= begin - 500)
  }
  assert.ok(live + quarters[0].train <= n)
})

function checkTrace(id, mode, account) {
  const q = account.quarters
  assert.equal(q.length, 12)
  q.forEach((x, i) => {
    assert.equal(x.start, dates[i][0])
    assert.equal(x.end, dates[i].at(-1))
    assert.ok(x.description && x.rule.length === 3 && x.rule.every(Number.isInteger))
    const [pool, r, w] = x.rule
    if (x.cutoff != null) {
      validDate(x.cutoff)
      assert.ok(x.cutoff < x.start)
      if (x.first != null) assert.ok(x.first <= x.cutoff)
      assert.equal(x.cutoff, training.quarters[mode === 'freeze' ? 4 : i + 4].lastLabel)
      if (mode === 'freeze') assert.deepEqual(x.rule, models[id].accounts.walk.quarters[0].rule)
      if (pool >= 0) {
        assert.ok([0,1,3,4].includes(r) && [1,2,3].includes(w))
        assert.ok(x.train.count >= 22 && x.train.dd >= -.04)
        if (mode === 'guard') assert.ok(x.train.mdd >= -.20 && x.train.ret > 0)
      }
    }
    if (mode === 'prior') assert.deepEqual(x.rule, [0,0,2])
    if (mode === 'clock') assert.deepEqual(x.rule, anchor[id])
    if (pool < 0) return assert.equal(x.weight, 0)
    if (pool >= 2592) {
      assert.ok(pool < 2768 && x.books[0] < 2592 && x.books[1] < 2592)
      assert.equal(x.books[0] % 12, x.books[1] % 12)
      assert.equal(Math.floor(x.books[0]/108),Math.floor(x.books[1]/108))
      assert.notEqual(x.books[0],x.books[1])
    }
    assert.ok(pool < 2768 && r >= 0 && r < 6 && w >= 0 && w < budgets.length)
    near(x.weight, budgets[w])
  })
}
// Clocks 0 and 5 (moon) use forecast horizons. The export records only the
// chosen horizon. Its date must belong to the four possible deadlines.
function checkPlan(id, mode, q, t, buy) {
  const [pool,r] = q.rule, next = (t.day + 1) * 48
  const settings = Math.floor((q.books?.[0] ?? pool) / 108)
  const floor = (id === 'moon' ? [1200,8000,12000] : [1200,2000,3000])[Math.floor(settings / 4) % 3]
  assert.ok(t.which.length > 0 && t.signal > 0 && t.amount >= floor && t.amount > 0)
  if (settings < 12) assert.ok(t.which.includes(names[id]))
  const conditional = r === 4 || (r === 5 && id === 'bibabu')
  if (conditional) {
    // A close-based exit cannot already be known when entering at 09:35.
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
    const [pool] = account.quarters[quarter(d)].rule
    if (pool < 0) assert.equal(status, '本季暂停')
    if (candidate) {
      const [up, avg, , ma] = env[i]
      // Published market fields are rounded to seven decimal places.
      const e = 1e-7
      const regime = [up >= .55-e && avg < .0125+e, up >= .55-e && avg < .02+e,
        ma > -e && up >= .45-e, up >= .60-e && avg < .0125+e]
      assert.ok(pool >= 0 && regime[Math.floor((account.quarters[quarter(d)].books?.[0] ?? pool)/108)%4])
    }
    assert.equal(!candidate, ['无信号','本季暂停'].includes(status))
    if (candidate) assert.ok(/^\d{6}$/.test(candidate) && data.names[candidate])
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
        assert.equal(row.trigger, '')
        assert.equal(s.why, '按期退出')
        assert.equal(row.earliest, t.plan)
        assert.equal(s.ref, null)
        if (Math.abs(want - qty) > 1e-5) {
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
  assert.equal(count(daily, d => ['停牌或开价触限','开价超出价带','可成交不足一手或最低数量','现金不足'].includes(d[6])), s.denied)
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
  for (const tag of ['prior','clock']) test(id + '-' + tag + ' 逐周复现第十轮同名账户', () => {
    const a = models[id].accounts[tag], b = r10.models[id].accounts[tag]
    assert.equal(a.weekly.length, b.weekly.length)
    for (const [i,pair] of a.weekly.entries()) {
      assert.equal(pair.length, 2)
      near(pair[0], b.weekly[i][0], 1e-11)
      near(pair[1], b.weekly[i][1], 1e-11)
    }
    for (const [k, s] of Object.entries({stats:a.stats, ...a.stress})) {
      const baseline = k === 'stats' ? b.stats : b.stress[k]
      for (const field of Object.keys(baseline)) near(s[field], baseline[field], field === 'fees' ? 1e-6 : 1e-9)
    }
  })
  for (const tag of Object.keys(models[id].accounts)) {
    const key = id + '-' + tag
    test(key + ' 逐笔成交、持仓与 T+1、费用、净值、压力和独立复算', () => {
      const a = models[id].accounts[tag], l = ledger.accounts[key], data = json(key)
      checkTrace(id, tag, a)
      checkWeeks(data.daily, a, l)
      checkTrades(id, tag, data, a, l)
    })
  }
}


test('所有系统与方案按真实导出字段渲染，并提供独立的下载与成交入口', async () => {
  const vm = require('node:vm')
  const src = local ? __dirname : root
  const js = fs.readFileSync(path.join(src,'quality.js'),'utf8')
  const html = fs.readFileSync(path.join(src,'index.html'),'utf8')
  const elements = new Map(), errors = [], none = () => {}
  const el = sel => {
    if (!elements.has(sel)) {
      if (/^#\w+$/.test(sel)) assert.ok(html.includes('id="'+sel.slice(1)+'"'),sel)
      elements.set(sel,{value:'',dataset:{},classList:{add:none,toggle:none},getContext:none,clientWidth:0,
        closest(){return this},setAttribute:none,removeAttribute:none})
    }
    return elements.get(sel)
  }
  const document = {querySelector:el, querySelectorAll:()=>[], documentElement:el('html')}
  const ctx = { document,URL,location:{href:'https://example.org/quality/',hash:''},
    history:{replaceState:none},AbortSignal,console:{error:e=>errors.push(e)},addEventListener:none,
    ResizeObserver:class {observe(){}},fetch:async(file)=>({ok:true,json:()=>json(file.slice(2,-5))}) }
  vm.runInNewContext(js,ctx)
  const tick=()=>new Promise(resolve=>setImmediate(resolve))
  await tick()
  for (const id of ids) {
    el('#systems').onclick({target:{closest:()=>({dataset:{id}})}})
    await tick()
    for (const tag of Object.keys(models[id].accounts)) {
      el('#method').onchange({target:{value:tag}})
      await tick()
      assert.deepEqual(errors,[])
      assert.equal(el('#page').hidden,false)
      assert.match(el('#howMany').textContent,/124,416/)
      assert.ok(el('#downloads').innerHTML.includes(id+'-'+tag+'-fills.csv'))
      assert.ok(el('#quarters11').innerHTML.includes('2024-01-02'))
      el('#scope').value='all'
      el('#scope').onchange()
      for(const d of [0,360,722]) {
        el('#day').onchange({target:{value:d}})
        assert.ok(el('#snapshot').innerHTML.includes(days[d]))
      }
    }
  }
})
test('逐日首选、递补、市场开关和信号数相符，两组递补与放弃递补配对无其他改动',()=>{
  const paired=json('pairs')
  for(const id of ids){
    const m=models[id]
    assert.equal(m.analysis.tested,124416)
    assert.equal(m.analysis.met[0],0)
    for(const [tag,a] of Object.entries(m.accounts)){
      const data=json(id+'-'+tag)
      assert.equal(data.why.length,723)
      let switches=0, bought=0
      for(const [i,r] of data.why.entries()){
        const [n,yes,orig,first,second]=r
        const daily=data.daily[i]
        if(!yes||!n||n<0){assert.equal(daily[5],''); continue}
        assert.ok(data.names[orig] && data.names[first[0]])
        for(const row of [first,second].filter(Boolean)){
          assert.equal(row[2].length,5)
          assert.ok(row[2].every(t=>t===-1||t>=0&&t<=1))
          assert.ok(row[3].every(Number.isFinite))
          assert.equal(row[7].length,5)
        }
        if(second)assert.equal(first[1],false)
        if(second?.[1]){switches++;if(daily[6]==='开仓')bought++}
        assert.equal(daily[5],first[1]?first[0]:second?.[1]?second[0]:'')
      }
      assert.equal(a.flow.switched,switches)
      assert.equal(a.signals,a.flow.ranked-a.flow.rejected+switches)
      if(!['retry','compact'].includes(tag))continue
      const p=paired[id][tag]
      assert.equal(p.dates,switches)
      assert.equal(p.buys,bought)
      const control=m.accounts[p.base]
      near(p.mean,a.stats.ret-control.stats.ret)
      a.quarters.forEach((q,i)=>assert.deepEqual(control.quarters[i].rule,[q.books?.[0]??q.rule[0],...q.rule.slice(1)]))
    }
  }
})
