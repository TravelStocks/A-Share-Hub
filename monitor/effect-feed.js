(() => {
 'use strict';
 const cache = new Map(), pending = new Map(), path='./impact-data/';
 const dateOK=x=>/^\d{4}-\d\d-\d\d$/.test(x);
 const currentTime=()=>new Date(Date.now()+28800000).toISOString();
 const soft=p=>p.catch(()=>null);
 async function fetchRaw(url,encoding='json',timeout=6500){
   const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),timeout);
   try{
    const r=await fetch(url,{signal:ctl.signal,credentials:'omit',cache:'no-cache',referrerPolicy:'no-referrer'});
    if(!r.ok)throw Error('行情源连接失败');
    if(encoding==='json')return await r.json();
    const bytes=await r.arrayBuffer();
    if(encoding==='gz'){
      const text=new Uint8Array(bytes)[0]===31?await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text():new TextDecoder().decode(bytes);
      return JSON.parse(text);
    }
    return new TextDecoder(encoding).decode(bytes);
   }finally{clearTimeout(timer)}
 }
 function once(id,ttl,fn){
   const old=cache.get(id);
   if(old?.until>Date.now())return Promise.resolve(old.result);
   if(pending.has(id))return pending.get(id);
   const p=fn().then(result=>{
     if(result)cache.set(id,{result,until:Date.now()+ttl});
     return result;
   }).finally(()=>pending.delete(id));
   pending.set(id,p);
   return p;
 }
 function index(file){return once(file,180000,()=>fetchRaw(path+file))}
 async function saved(date,kind){
   const isFlow=kind==='switch';
   const dates=await index(isFlow?'switch-days.json':'index.json');
   if(!dates.includes(date))return null;
   const file=(isFlow?'switch-':'')+date+'.json';
   const doc=await once(file,3600000,()=>fetchRaw(path+file));
   if(doc?.day!==date)return null;
   if(isFlow)return doc;
   return doc.stamp==='1500'&&doc.prevDay<date&&Array.isArray(doc.rows)&&doc.counts?doc:null;
 }
 async function restoreFlow(snap){
   if(snap.stamp!=='1500')return;
   const pkg=await soft(saved(snap.day,'switch'));
   if(!pkg?.points||!pkg.rows)return;
   let changed=false;
   for(const sector of snap.sectors){
     const arr=pkg.rows[sector.id];
     if(!sector.money||!arr||arr.length!==pkg.points.length||arr.at(-1)!==sector.net)continue;
     for(let i=0;i<arr.length;i++){
       const t=pkg.points[i];
       if(/^\d{4}$/.test(t)&&Number.isFinite(arr[i])&&!Number.isFinite(sector.money[t])){sector.money[t]=arr[i];changed=true}
     }
   }
   return changed;
 }
 // Verify the previous trading day against actual index sessions, never a weekday guess.
 async function previousDay(day){
   const histories=await Promise.all(['sh000001','sz399001'].map(async sym=>{
     const resp=await soft(fetchRaw('https://web.ifzq.gtimg.cn/appstock/app/day/query?code='+sym));
     const rows=resp?.data?.[sym]?.data;
     if(!Array.isArray(rows))return null;
     const seq=[...new Set(rows.filter(r=>r.data?.length).map(r=>String(r.date)).filter(t=>/^\d{8}$/.test(t)))].sort();
     const i=seq.indexOf(day.replaceAll('-',''));
     return i>0?seq[i-1].replace(/(....)(..)(..)/,'$1-$2-$3'):null;
   }));
   const days=[...new Set(histories.filter(Boolean))];
   return days.length===1?days[0]:null;
 }
 function members(day,readClose){
   return once('members'+day,1800000,async()=>{
     const prevDay=await previousDay(day);
     if(!dateOK(prevDay)||prevDay>=day)throw Error('未能确认上一交易日');
     const previous=(await readClose(prevDay)).data;
     if(previous.day!==prevDay||previous.stamp!=='1500')throw Error('上一交易日档案不完整');
     const codes=new Set(),rows=[];
     for(const s of previous.stocks){
       if(!['up','broken'].includes(s.kind)||s.st||/^\*?ST/i.test(s.name)||!/^\d{6}$/.test(s.code)||codes.has(s.code))continue;
       codes.add(s.code);
       rows.push({code:s.code,name:s.name,kind:s.kind,boards:s.boards,group:s.group});
     }
     const up=rows.filter(s=>s.kind==='up').length;
     return {day,prevDay,rows,counts:{up,broken:rows.length-up}};
   });
 }
 const symbol=code=>(/^(4|8|92)/.test(code)?'bj':code[0]==='6'?'sh':'sz')+code;
 async function quotes(base,active){
   const result=new Map(),dayKey=base.day.replaceAll('-',''),syms=base.rows.map(s=>symbol(s.code));
   const now=currentTime().slice(11,16);
   const continuous=(now>='09:30'&&now<='11:30')||(now>='13:00'&&now<'15:00');
   let stamp='';
   const batches=[];
   for(let i=0;i<syms.length;i+=90)batches.push(syms.slice(i,i+90));
   await Promise.all(batches.map(async batch=>{
     const text=await soft(fetchRaw('https://qt.gtimg.cn/q='+batch.join(','),'gbk'));
     if(!text)return;
     for(const [,sym,data] of text.matchAll(/v_([a-z]{2}\d{6})="([^"]*)"/g)){
       const fields=data.split('~'), code=fields[2],at=fields[30]||'';
       if(!batch.includes(sym)||code!==sym.slice(2)||!at.startsWith(dayKey)||!/^\d{14}$/.test(at))continue;
       const tick=at.slice(8,10)+':'+at.slice(10,12)+':'+at.slice(12);
       const age=Date.now()-Date.parse(base.day+'T'+tick+'+08:00');
       if(!Number.isFinite(age)||age< -60000||active&&continuous&&age>180000)continue;
       if(!(Number(fields[6])>0)||at.slice(8,12)<'0925')continue;
       const price=+fields[3],prev=+fields[4],high=+fields[33];
       if(!(price>0&&prev>0))continue;
       result.set(code,{price,prev,high:high>=price?high:null,source:'tick',tick});
       if(tick>stamp)stamp=tick;
     }
   }));
   if(!result.size)throw Error('等待同日有效报价');
   return {...base,stamp:stamp.slice(0,5).replace(':',''),live:true,
     rows:base.rows.map(s=>({...s,...result.get(s.code)}))};
 }
 async function recent(base){
   const rows=base.rows.map(s=>({...s}));let i=0;
   const doc=await soft(fetchRaw('https://travelstocks.github.io/A-Share-Market-Radar/resonance/history/'+base.day+'.json.gz','gz',12000));
   const session=doc?.session;
   const known=session?.day===base.day&&session.prevDay===base.prevDay&&session.stamp==='15:00'?session.lines:{};
   async function worker(){
     while(i<rows.length){
       const s=rows[i++],m=known?.[s.code];
       if(m?.p?.length===242&&m.base>0&&m.p.every(p=>Number.isFinite(p)&&p>0)){
         Object.assign(s,{price:m.p[241],prev:m.base,high:Math.max(...m.p.filter(Number.isFinite)),source:'minute'});
         continue;
       }
       if(!window.RadarTencent)continue;
       const v=await soft(RadarTencent.minutes(s.code,base.day));
       if(v?.day!==base.day||v.code!==s.code||v.points?.length!==242||v.points?.at(-1)?.[0]!=='15:00')continue;
       Object.assign(s,{price:v.points.at(-1)[1],prev:v.prev,high:Math.max(...v.points.map(p=>p[1])),source:'minute'});
     }
   }
   await Promise.all([worker(),worker(),worker(),worker()]);
   return {...base,rows,stamp:'1500'};
 }
 async function load(d,readClose){
   const closed=d.stamp==='1500'&&!d.active;
   if(closed){
     const available=await soft(saved(d.day,'stocks'));
     if(available)return available;
   }
   const base=await members(d.day,readClose);
   if(d.day===currentTime().slice(0,10))return quotes(base,d.active);
   if(!closed)throw Error('缺少同日数据');
   return once('fallback'+d.day,300000,()=>recent(base));
 }
 window.ImpactFeed={load,restoreFlow};
})();
