// Run after build_effects.py. Never synthesize sessions from calendar dates.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const {sample} = require('./effect-model.js');
const {analyze,summary} = require('./ladder.js');

const dir = path.join(__dirname,'impact-data');
const target = path.join(dir,'ladder.json');
const base = 'https://travelstocks.github.io/A-Share-Market-Radar/history/';
const read = file => JSON.parse(fs.readFileSync(file,'utf8'));
async function get(name) {
  const res = await fetch(base + name,{signal:AbortSignal.timeout(25000)});
  if (!res.ok) throw Error(name + ' HTTP ' + res.status);
  const bytes = Buffer.from(await res.arrayBuffer());
  return JSON.parse(bytes[0] === 31 && bytes[1] === 139 ? zlib.gunzipSync(bytes) : bytes);
}

function collectDay(bundle, snap, expected) {
  if (bundle.day !== snap.day || bundle.stamp !== '1500' || snap.stamp !== '1500' ||
      !Array.isArray(snap.stocks) || !Number.isInteger(expected) || expected < 0)
    throw Error('Missing or inconsistent close');
  const members = sample(bundle, snap);
  if (!members || members.up.total == null) throw Error('Unverified previous session');
  const a = analyze(members, snap, bundle);
  const size = a.today.reduce((n,g) => n + g.n, a.unknown.length);
  if (size !== expected) throw Error('Closing pool differs from the index');
  return summary(a);
}

async function run() {
  const stored = fs.existsSync(target) ? read(target) : {};
  const jobs = [];
  const dates = read(path.join(dir,'index.json'));
  for (const day of dates) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw Error('Invalid session date');
    const bundle = read(path.join(dir,day + '.json'));
    if (day !== bundle.day || bundle.stamp !== '1500') throw Error(day + ' invalid bundle');
    const total = bundle.counts.up;
    if (total == null) continue;
    const old = stored[day];
    if (old?.day === day && old.total === total && old.n === total) continue;
    jobs.push(bundle);
  }
  if (!jobs.length) return console.log('No pending promotion data');
  const index = new Map((await get('index.json')).map(x => [x.day,x.up]));
  async function worker() {
    while (jobs.length) {
      const bundle = jobs.shift(), day = bundle.day;
      try {
        const {data} = await get(day + '.json.gz');
        const row = collectDay(bundle,data,index.get(day));
        if (stored[day]?.n > row.n) throw Error('Refusing a lower coverage count');
        stored[day] = row;
        console.log(day, row.promoted + '/' + row.n, 'promoted. Prior count', row.total);
      } catch (e) {
        console.error(day, e.message);
        process.exitCode = 1;
      }
    }
  }
  await Promise.all([worker(), worker(), worker()]);
  const entries = Object.entries(stored).sort(([x],[y]) => x.localeCompare(y));
  const content = JSON.stringify(Object.fromEntries(entries)) + '\n';
  if (entries.length && (!fs.existsSync(target) || fs.readFileSync(target,'utf8') !== content))
    fs.writeFileSync(target, content);
}

module.exports = {collectDay};
if (require.main === module) run().catch(e => {console.error(e);process.exitCode = 1});
