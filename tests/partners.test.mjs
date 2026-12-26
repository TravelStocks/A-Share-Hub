import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {bi,lai,biDay,laiDays,readSnapshot,syncPartners,reserved} from '../masters/partners.mjs';
import {counts} from '../masters/model.mjs';
import * as views from '../masters/views.mjs';

const file=name=>JSON.parse(readFileSync(new URL('../masters/'+name,import.meta.url)));
const seed=file('snapshots.json'),date='2026-12-25',today='2026-12-26';
const raw=seed.bibabu[0];
const all=laiDays(seed.laiqu,today);
const biPlan=biDay(raw,today);
test('比巴卜只取观察样本，防守时不新增，不把前低和竞价参照当买卖价',()=>{
  assert.equal(biPlan.day,date);assert.equal(biPlan.target,'2026-12-28');
  assert.deepEqual(biPlan.rows.map(r=>r.code),['002104','002212','600293']);
  assert.deepEqual(counts(biPlan),{watch:3,plans:0,hits:null});
  assert.equal(biPlan.capLabel,'新增上限');assert.equal(biPlan.cap,0);
  assert.ok(biPlan.rows.every(r=>r.lo===null&&r.hi===null&&!r.stop&&r.actual===null));
  assert.equal(biDay({...raw,regime:'修复观察'},today).cap,20);
  assert.equal(biDay({...raw,regime:'修复观察',br:null},today).cap,0);
});
test('只解析原站 JSON 常量，拒绝附加脚本、无效日期或重复代码',()=>{
  const literal='const snapshot='+JSON.stringify(raw)+';';
  assert.equal(readSnapshot(literal).day,date);
  assert.throws(()=>readSnapshot(literal+'alert(1)'));
  for(const x of [{day:'2026-12-27'},{special:true},{next:date},{picks:[raw.picks[0],raw.picks[0]]}]){
    assert.throws(()=>biDay({...raw,...x},today));
  }
  assert.ok(reserved({id:'bibabu',name:'别名'}));
  assert.ok(reserved({id:'x',name:'来去由心复制'}));
});
test('来去由心按基准日对齐，区分次日预案和独立试算',()=>{
  assert.equal(all.size,6);
  assert.equal([...all.values()].flatMap(d=>d.rows).length,23);
  const d=all.get(date),q=d.rows[0];
  assert.equal(d.target,'2026-12-28');assert.equal(d.cap,15);
  assert.deepEqual([q.code,q.close,q.key,q.lo,q.hi,q.stop,q.sell2],['601872',15.36,15.69,15.70,16,15.45,22.98]);
  assert.deepEqual([q.shares,q.size,q.sell1,q.actual,q.active],[600,9.42,16.38,null,false]);
  assert.match(d.reason,/4001.14/);
  assert.equal(counts(all.get('2026-12-24')).plans,5);
  for(const bad of [{version:'V1'},{plans:[{...seed.laiqu.plans[0],date:'2026-12-18'}]}]){
    assert.throws(()=>laiDays({...seed.laiqu,...bad},today));
  }
});
test('两种形态同时出现时股票去重，保留两套价位',()=>{
  const p=structuredClone(seed.laiqu.plans[0]);p.above=true;
  p.items.push({...p.items[0],mode:'A'});
  const d=laiDays({...seed.laiqu,plans:[p]},today).get(p.source);
  assert.equal(d.rows.length,1);assert.equal(d.rows[0].variants.length,2);
  const html=views.inspector(d.rows[0],d);
  assert.match(html,/放量突破/);assert.match(html,/缩量回踩/);
});
test('22 条历史预案的收盘、日期、价格均与缓存一致，不提前核验未到期预案',()=>{
  const prices=file('prices.json');let n=0;
  for(const d of all.values()){
    if(d.target>today){assert.equal(prices[d.day],undefined);continue}
    assert.equal(prices[d.day].next,d.target);
    for(const r of d.rows){
      const [from,low,high,to]=prices[d.day].prices[r.code];
      assert.equal(from,r.close);assert.ok(low>0&&low<=to&&to<=high);n++;
    }
  }
  assert.equal(n,22);
});
test('发布数据暂不可用时回退至可追溯快照，恢复后自动读取原站',async t=>{
  let failed=true;
  t.mock.method(globalThis,'fetch',async url=>{
    if(url.pathname.endsWith('snapshots.json'))return Response.json(seed);
    if(failed)throw Error();
    if(url.pathname.endsWith('market.js'))return new Response('const snapshot='+JSON.stringify(raw)+';');
    return Response.json(seed.laiqu);
  });
  await syncPartners(today,true);
  assert.ok(bi.notice&&lai.notice);
  assert.equal(bi.days.size,1);assert.equal(lai.days.size,6);
  failed=false;
  await syncPartners(today,true);
  assert.ok(!bi.notice&&!lai.notice);
  for(const p of [bi,lai])for(const d of p.days.values()){
    const html=views.daily(p,d,[d],'')+views.why(p,d)+views.stockList(d,d.rows,'')+d.rows.map(q=>views.inspector(q,d)).join('');
    assert.doesNotMatch(html,/NaN|undefined|\[object Object\]/);
    assert.match(html,new RegExp(d.target));
  }
});
