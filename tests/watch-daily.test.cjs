'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const D=require('../monitor/watch-daily.js');
const {quote}=require('../monitor/watch.js');
const {times}=require('../monitor/cycle.js');
const day='2026-12-24',next='2026-12-25',code='002104';
const sample={name:'恒宝股份',code,kind:'watch',group:'数字经济'};
const doc=(kind='watch',next='')=>({list:[{...sample,kind,next}],themes:['数字经济']});
const at=(at,source='live')=>({at,source,observed:day+'T'+D.clock(at)+':22+08:00'});
test('daily membership, themes, group, notes, next and removal project at cursor, not the current list',()=>{
 const book=D.blank(day);
 assert.equal(D.sync(book,doc(),at('1017')),true);
 assert.equal(D.sync(book,doc(),at('1018')),false);
 assert.equal(D.sync(book,doc('holding',day),at('1019')),true);
 assert.equal(D.annotate(book,code,'看开板',at('1020')),true);
 D.sync(book,{list:[],themes:[]},at('1021'));
 D.sync(book,doc('leader'),at('1023'));
 const earlier=D.project(book,'1016');
 assert.equal(earlier.list.length,0);assert.deepEqual(earlier.themes,[]);
 const first=D.project(book,'1017');
 assert.equal(first.list[0].at,'1017');assert.deepEqual(first.themes,['数字经济']);
 assert.equal(first.list[0].kind,'watch');assert.equal(first.list[0].note,'');
 assert.equal(D.project(book,'1019').list[0].next,day);
 assert.equal(D.project(book,'1020').list[0].note,'看开板');
 assert.equal(D.project(book,'1021').list.length,0);
 const last=D.project(D.restore(JSON.parse(JSON.stringify(book)),day),'1500');
 assert.equal(last.all.length,2);assert.equal(last.all[0].removed,'1021');
 assert.equal(last.list[0].kind,'leader');assert.equal(last.list[0].note,'');
 assert.deepEqual(D.restore(book,next),D.blank(next));
});
test('legacy list is never reinterpreted as a dated journal, replay additions remain identified',()=>{
 const old=doc('holding');
 const book=D.restore(old,day);assert.deepEqual(book,D.blank(day));
 assert.equal(D.sync(book,old,at('1200')),false);
 D.sync(book,old,at('1017','manual'));
 assert.equal(D.project(book,'1017').list[0].source,'manual');
 assert.equal(D.annotate(book,code,'before',at('1000')),false);
 assert.equal(D.project(book,'1016').events.length,0);
});
test('price samples retain gaps and avoid later prices at historical cursors',()=>{
 const archive=D.blank(day);
 D.cacheQuote(archive,{code,prev:10,samples:[10,11,9.9,10.2],amount:123},'0932','up');
 const stored=D.asLine(archive,code,'0931');
 assert.deepEqual(stored.points,[['09:30',10],['09:31',11]]);
 const q=quote(sample,{d:{day,stamp:'0931'},stocks:[],lines:{},sectors:[]},null,stored);
 assert.equal(q.price,11);assert.equal(q.curve[2],null);
 assert.equal(D.asLine(archive,code,'1500').points.length,3);
 assert.equal(D.asLine(archive,code,'1500').amounts['1500'],undefined);
 const m=D.performanceOf({at:'0931'},q,'0931');
 assert.equal(Math.round(m.highest),10);assert.equal(m.draw,0);assert.equal(m.since,null);
 const p=quote(sample,{d:{day:next,stamp:'0931'},stocks:[],lines:{},sectors:[]},null,stored);
 assert.equal(p.price,null);
});
test('observed peak precedes trough, preopen uses 09:30, and return from watch is separate from daily return',()=>{
 const samples=[10,9,11,10.45];samples[241]=10.8;
 const q={samples,prev:10,price:10.8};
 const m=D.performanceOf({at:'0932',priceAt:10.7},q,'1500');
 assert.equal(m.open,0);assert.equal(Math.round(m.draw),-10);assert.equal(Math.round(m.highest),10);
 assert.equal(m.base,10.7);assert.equal(m.since.toFixed(2),'0.93');assert.equal(Math.round(m.close),8);
 assert.equal(m.count,5);assert.equal(m.expected,242);
 assert.equal(D.performanceOf({at:'0925'},q,'1500').base,10);
 assert.equal(D.performanceOf({at:'0934'},q,'1500').since,null);
 assert.equal(D.performanceOf({at:'1500'},q,'1500').since,null);
 assert.equal(D.performanceOf({at:'0931'},q,'0932').close,null);
});
test('next day needs an exact previous session and a verified closing sample',()=>{
 const prevPool={day:next,prevDay:day,stamp:'1500',rows:[{code,price:11,prev:10}]};
 assert.equal(Math.round(D.nextReturn(day,next,prevPool,code)),10);
 assert.equal(D.nextReturn(day,next,{...prevPool,prevDay:'2026-12-23'},code),null);
 assert.equal(D.nextReturn(day,next,{...prevPool,stamp:'1459'},code),null);
 assert.equal(D.nextReturn(day,next,{...prevPool,rows:[]},code,{code,day,prev:10,points:[['15:00',11]]}),null);
 assert.equal(Math.round(D.nextReturn(day,next,{...prevPool,rows:[]},code,{code,day:next,prev:10,points:[['15:00',11]]})),10);
});
test('review includes only related alerts during membership and deduplicates the same event, preserving source',()=>{
 const row={...sample,at:'1017',removed:'1021',source:'manual',note:'test'};
 const event={id:'a',stamp:'1017',theme:'数字经济概念',label:'主线分歧'};
 const ctx={d:{day,stamp:'1023'},journal:{local:{log:[event]}},alerts:{log:[event,{...event,id:'b',stamp:'1016'},{...event,id:'c',code:'000001'},
   {...event,id:'d',stamp:'1022'},{...event,id:'e',day:next},{...event,id:'f',stamp:'1018',code}]}};
 const signals=D.warnings(row,row.group,ctx);
 assert.deepEqual(signals.map(s=>s.tag),['本机','重算']);
 const text=D.draft(day,ctx.d.stamp,[{row,q:{name:sample.name},metrics:{},auction:'—',signals}],[],'');
 assert.match(text,/10:17 补记/);assert.match(text,/主线分歧（本机）/);assert.match(text,/备注　test/);
 assert.doesNotMatch(text,/2026-12-25/);
});
test('the journal never auto-archives a historical selection, an idle close, a stale snapshot or lunchtime timewarp',()=>{
 const ctx={d:{day,stamp:'1017',active:true}},now=at('1017').observed;
 assert.equal(D.liveAt(ctx,now),true);assert.equal(D.liveAt(ctx,at('1018').observed),true);
 for(const field of ['isHistory','archived'])assert.equal(D.liveAt({...ctx,[field]:true},now),false);
 for(const patch of [{replay:true},{day:next},{stale:'delayed'},{active:false},{stamp:'1015'},{stamp:'1018'}]){
   assert.equal(D.liveAt({d:{...ctx.d,...patch}},now),false);
 }
 assert.equal(D.liveAt({d:{...ctx.d,stamp:'1130'}},at('1300').observed),false);
});
test('switching from the current watchlist to replay does not clone or mutate personal groups',()=>{
 const vm=require('node:vm'),fs=require('node:fs');
 const store='hub:private-watch-v1',raw=JSON.stringify(doc('holding')),storage={
   getItem(k){return this[k]||null},setItem(k,v){this[k]=v},[store]:raw
 };
 const nodes={watchStrip:{},followTheme:{setAttribute(){}},detail:{addEventListener(k,f){this[k]=f}}};
 const window={WatchDaily:D,MarketCycle:{times},addEventListener(){}};
 const sandbox={window,document:{getElementById:key=>nodes[key]},localStorage:storage,
   setTimeout:()=>1,clearTimeout(){},AbortSignal,fetch:()=>new Promise(()=>{}),confirm:()=>true};
 vm.runInNewContext(fs.readFileSync(require.resolve('../monitor/watch.js'),'utf8'),sandbox);
 const c={d:{day,stamp:'1017',replay:true},isHistory:true,stocks:[],sectors:[],lines:{},esc:String};
 const w=window.DeskWatch;
 w.update(c);assert.equal(w.brief().length,0);
 assert.match(w.star(code),/补记/);
 assert.equal(storage[store],raw);
 w.update({...c,d:{day,stamp:'1500'},isHistory:false});
 assert.equal(w.brief().length,1);
 assert.deepEqual(Object.keys(w.brief()[0]).sort(),['code','name']);
 w.clear();assert.equal(w.brief().length,0);
 assert.equal(storage[store],raw);assert.equal(storage['hub:private-watch-day:v1:'+day],undefined);
 w.update(c);
 const button={dataset:{pinName:'600000'}};
 nodes.detail.click({target:{closest:()=>button}});
 assert.equal(w.brief()[0].code,'600000');
 assert.equal(storage[store],raw);
 const archive=JSON.parse(storage['hub:private-watch-day:v1:'+day]);
 assert.equal(archive.log[0].source,'manual');assert.equal(archive.log[0].at,'1017');
 w.update({...c,d:{...c.d,stamp:'1016'}});assert.equal(w.brief().length,0);
 w.update(c);assert.equal(w.brief()[0].code,'600000');
 w.update({...c,d:{...c.d,day:next}});assert.equal(w.brief().length,0);
});
test('a delayed live observation is hidden in replay until the observation minute',()=>{
 const archive=D.blank(day);
 D.sync(archive,doc(),{...at('1017'),observed:at('1018').observed});
 assert.equal(D.project(archive,'1017',true).list.length,0);
 assert.equal(D.project(archive,'1018',true).list.length,1);
});
