'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const bridge=require('../bridge.js'),M=require('../dragon/model.js');
const base=path.join(__dirname,'../dragon/data');
const idx=JSON.parse(fs.readFileSync(path.join(base,'index.json')));
const days=idx.months.flatMap(month=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(base,month+'.json.gz')))));
// Keep the original gap in this regression case even if a dated list is later recovered.
const book=M.build({days:days.filter(d=>d.date!=='2026-10-14')},idx.calendar,'2026-12-25',60);
const ranks=M.rank(book,'buy','open','pool');
test('archived top 50 cohorts are exact, dated and separate from the weekend snapshot',()=>{
 for(const d of days){
   assert.equal(d.date,d.pool.day);
   assert.deepEqual(d.pool.rows.map(r=>r.rank),Array.from({length:50},(_,i)=>i+1));
   const stocks=new Set(d.pool.rows.map(r=>r.code));assert.equal(stocks.size,50);
   for(const id of Object.keys(d.boards))assert.ok(stocks.has(id));
 }
 assert.equal(book.days.at(-1).rows[0].code,'002086');
 assert.equal(require('../dragon/data/2026-12-27.json').pool.rows[0].code,'002104');
 assert.ok(!days.some(d=>d.date==='2026-12-27'));
});
test('60 trading days, missing popularity file is an actual gap, multi-day boards never enter estimates',()=>{
 assert.equal(book.ticks.length,60);assert.equal(book.days.length,59);
 assert.ok(book.ticks.includes('2026-10-14'));assert.ok(!book.days.some(d=>d.date==='2026-10-14'));
 assert.equal(book.events.length,854);
 assert.equal(book.days.at(-1).singles.length,15);
 assert.equal(book.days.at(-1).rows.filter(s=>s.board).length,17);
 assert.ok([...book.seats.values()].every(s=>s.events.every(e=>e.board.period===1)));
});
test('original disclosure is not counted twice, unknown sides are preserved',()=>{
 const e=book.events.find(e=>e.day==='2026-12-25'&&e.code==='002086');
 const m=e.members.filter(s=>s.name.includes('浙江互联网'));
 assert.equal(m.length,1);assert.equal(m[0].buy,108544531.98);assert.equal(m[0].sell,57975637);
 assert.ok(book.events.some(e=>e.members.some(s=>s.sell===null||s.buy===null)));
});
test('date-weighted matched excess excludes the stock and is distinct from raw return',()=>{
 const s=ranks.find(s=>s.name.includes('国信证券')&&s.name.includes('浙江互联网'));
 assert.equal(s.n,58);assert.equal(s.samples,307);assert.equal(s.pending,5);
 assert.ok(Math.abs(s.raw+3.2842)<.001);assert.ok(Math.abs(s.excess+2.4005)<.001);
 assert.equal(s.verdict,'负溢价迹象');
 const e=s.events.find(e=>e.ready.open&&Number.isFinite(e.q.open));
 const d=book.days.find(x=>x.date===e.day);
 const mean=M.mean(d.rows.filter(x=>x.code!==e.code).map(x=>x.q.open));
 assert.ok(Math.abs(M.metric(e,'open','pool').ref-mean)<.00001);
 assert.equal(M.metric(e,'open','market').ref,d.market.open);
 assert.equal(ranks.filter(s=>s.n>=15).length,38);
 assert.deepEqual(ranks.filter(s=>s.low>0).map(s=>s.name),['深股通专用']);
});
test('as-of date masks outcomes even after later filings, dates use trading calendar not available ranks',()=>{
 const cut=M.build({days},idx.calendar,'2026-12-18',20);
 const x=cut.days.at(-1).singles.find(e=>Number.isFinite(e.q.one));
 assert.ok(x);assert.equal(M.metric(x,'one','pool'),null);assert.equal(M.metric(x,'open','market'),null);
 assert.equal(cut.days.at(-2).singles[0].ready.three,false);
 assert.equal(cut.days.at(-4).singles[0].ready.three,true);
 assert.ok(cut.events.every(e=>e.day<='2026-12-18'));
 const empty=M.estimate([{info:{buy:10,sell:null},ready:{open:true},q:{},bench:{}}],'buy','open','pool');
 assert.equal(empty.missing,1);assert.equal(empty.n,0);assert.equal(empty.excess,null);
});
test('changes compare matched calendar slices, net buys and sales are exclusive',()=>{
 const row=M.shifts(book).find(x=>x.now.net*x.was.net<0);
 const seat=book.seats.get(row.id),trend=M.activity(seat,book);
 assert.equal(trend.width,10);assert.equal(trend.recent.from,'2026-12-14');
 assert.equal(trend.before.to,'2026-12-11');
 assert.ok(Math.abs(row.delta-trend.recent.net+trend.before.net)<.01);
 for(const a of trend.changes){assert.ok(a.from.net*a.to.net<0);assert.equal(a.from.code,a.to.code);assert.ok(a.from.day<a.to.day)}
 assert.equal(trend.timeline.filter(t=>!t.known).length,1);
});
test('hub navigation supports date and security, without exporting cohort mode to other views',()=>{
 const c=bridge.parse('#dragon/2026-12-27?stock=002104&mode=fixed');
 assert.equal(c.stock,'002104');assert.equal(c.mode,'fixed');
 assert.equal(bridge.target('https://example.org/dragon/','dragon',c).searchParams.get('date'),'2026-12-27');
 assert.ok(!bridge.route('monitor',c).includes('mode'));
});
