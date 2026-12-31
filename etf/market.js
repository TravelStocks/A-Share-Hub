'use strict';
// Dates, session boundaries and quote timestamps refer to Asia/Shanghai.
(function(root){
  const {slot,clock}=root.ETFModel;
  const fileCache=new Map(), recent=new Map(), extra=new Map(), pending=new Map();
  const manifests=new Map(), samples=new Map();
  const china=()=>new Date(Date.now()+28800000).toISOString();
  const valid=d=>/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
  const iso=d=>String(d).replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3');
  const codeOf=c=>(c.startsWith('5')?'sh':'sz')+c;
  const codes=funds=>[...new Set(funds.map(f=>String(f.code)).filter(c=>/^[15]\d{5}$/.test(c)))];
  const desc=arr=>[...new Set(arr.filter(valid))].sort().reverse();
  const seconds=t=>t.slice(0,2)+':'+t.slice(2,4)+':'+t.slice(4,6);
  function closed(t){
    // Tencent can already supply a partial 14:54 minute at 14:53:47.
    const hhmm=t.slice(0,5);
    if(hhmm<'09:30')return -1;
    if(hhmm>='15:00')return 240;
    if(hhmm>='11:30'&&hhmm<='13:00')return 120;
    return slot(hhmm);
  }
  function session(isoTime){
    const t=isoTime.slice(11,19),dow=new Date(isoTime).getUTCDay();
    return dow>=1&&dow<=5&&((t>='09:30:00'&&t<='11:30:10')||(t>='13:00:00'&&t<='15:00:10'));
  }
  async function get(url,kind='json',timeout=9000){
    const cancel=new AbortController(),timer=setTimeout(()=>cancel.abort(),timeout);
    try{
      const res=await fetch(url,{signal:cancel.signal,cache:'no-cache',credentials:'omit',referrerPolicy:'no-referrer'});
      if(!res.ok)throw Error('HTTP '+res.status);
      if(kind==='json')return await res.json();
      const raw=new Uint8Array(await res.arrayBuffer());
      if(kind==='quote')return new TextDecoder('gbk').decode(raw);
      if(raw[0]===31&&raw[1]===139){
        const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'));
        return await new Response(stream).json();
      }
      return JSON.parse(new TextDecoder().decode(raw));
    }finally{clearTimeout(timer)}
  }
  function once(key,fn){
    if(!pending.has(key))pending.set(key,fn().finally(()=>pending.delete(key)));
    return pending.get(key);
  }
  function index(kind){
    const old=manifests.get(kind);
    if(old?.expiry>Date.now())return Promise.resolve(old.value);
    return once(kind,async()=>{
      try{
        const data=await get(kind+'/index.json?v='+Math.floor(Date.now()/60000),'json',5500);
        if(!Array.isArray(data.days))throw Error('分时档案索引无效');
        const value={days:desc(data.days),calendar:desc(data.calendar||data.days)};
        manifests.set(kind,{value,expiry:Date.now()+30000});
        return value;
      }catch(err){if(old)return old.value;throw err}
    });
  }
  function read(kind,d){
    const current=kind==='flows'&&d===china().slice(0,10);
    const key=kind+'/'+d+'.json.gz'+(current?'?v='+Math.floor(Date.now()/60000):'');
    if(fileCache.has(key))return Promise.resolve(fileCache.get(key));
    return once(key,async()=>{
      const doc=await get(key,'gzip');
      if(doc.date!==d||!doc.funds||typeof doc.funds!=='object')throw Error('归档日期不一致');
      if(fileCache.size>=42)fileCache.delete(fileCache.keys().next().value);
      fileCache.set(key,doc);
      return doc;
    });
  }
  async function day(d){
    if(!valid(d))return null;
    const manifest=await index('data');
    const base=manifest.days.includes(d)?await read('data',d):recent.get(d);
    if(!base)return null;
    const overlay=extra.get(d);
    return overlay?{...base,funds:{...overlay,...base.funds}}:base;
  }
  // Convert cumulative exchange turnover to one-minute CNY and traded lots.
  function parseMinute(row,prev,limit){
    const points=[];
    let volume=0,cents=0;
    for(const line of row.data){
      const [stamp,pr,vol,money]=line.trim().split(/\s+/);
      const i=slot(stamp);
      if(i<0)continue;
      if(i>limit)break;
      const price=+pr,v=+vol,c=Math.round(money*100);
      const dv=v-volume;
      // Closing auctions occasionally correct prior turnover by less than a lot.
      // If total lots are unchanged, the closing minute has no new trades.
      const da=i===240&&dv===0&&Math.abs(c-cents)<price*10000?0:(c-cents)/100;
      if(i!==points.length||!Number.isFinite(price)||price<0||!Number.isSafeInteger(v)||!Number.isSafeInteger(c)||
        dv<0||da<0||(!price&&(v||c))||Math.abs(da-dv*price*100)>Math.max(da*.30,price*200))throw Error('ETF 分时量价不一致');
      points.push([stamp,price,dv,da]);volume=v;cents=c;
    }
    if(!points.length||!(prev>0))throw Error('ETF 分时尚未发布');
    return {prev,points};
  }
  function minuteData(code,full,today){
    const key=codeOf(code),mode=full?'day':'minute';
    return once(key+mode,async()=>{
      const result=await get('https://web.ifzq.gtimg.cn/appstock/app/'+mode+'/query?code='+key,'json',4500);
      const src=result.data?.[key],rows=src?.data;
      if(result.code!==0||!rows)throw Error('ETF 分时不可用');
      const output={};
      for(const row of Array.isArray(rows)?rows:[rows]){
        const d=iso(row.date);
        if(!valid(d)||d>today||output[d])continue;
        const q=src.qt?.[key];
        const prev=Number(row.prec??(iso(q?.[30]?.slice(0,8))===d?q?.[4]:0));
        try{
          const item=parseMinute(row,prev,d===today?closed(china().slice(11,16)):240);
          if(d===today||item.points.length===241)output[d]=item;
        }catch{/* Skip malformed sessions; the other trading days may still be useful. */}
      }
      if(!Object.keys(output).length)throw Error('ETF 行情没有有效分钟');
      return output;
    });
  }
  async function pool(items,fn){
    let next=0;
    await Promise.all(Array.from({length:Math.min(8,items.length)},async()=>{
      while(next<items.length){
        const item=items[next++];
        try{await fn(item)}catch{/* Failures are reflected in the reported coverage. */}
      }
    }));
  }
  function split(volume,b,s,amt){
    if(![volume,b,s].every(v=>Number.isSafeInteger(v)&&v>=0)||b+s>volume+1||!Number.isFinite(amt)||amt<0||(!volume&&amt))return null;
    const scale=Math.max(volume,b+s,1),total=Math.round(amt*100);
    const buy=Math.round(total*(b/scale)),both=Math.round(total*((b+s)/scale));
    return [buy/100,(both-buy)/100,(total-both)/100];
  }
  async function quotes(allFunds){
    const requested=codes(allFunds),stamp=china(),today=stamp.slice(0,10);
    const chunks=[];
    for(let i=0;i<requested.length;i+=75)chunks.push(requested.slice(i,i+75));
    const rows=[];
    await pool(chunks,async chunk=>{
      const names=chunk.map(codeOf).join(',');
      const text=await once('qt:'+names,()=>get('https://qt.gtimg.cn/q='+names,'quote',5000));
      for(const match of text.matchAll(/v_(sh|sz)(\d{6})="([^"]*)"/g)){
        const [,prefix,code,line]=match,a=line.split('~');
        if(!chunk.includes(code)||codeOf(code)!==prefix+code||a[2]!==code||a[61]?.trim()!=='ETF'||!/^\d{14}$/.test(a[30]))continue;
        const date=iso(a[30].slice(0,8)),at=seconds(a[30].slice(8));
        const ts=Date.parse(date+'T'+at+'+08:00');
        const price=+a[3],prev=+a[4],volume=+a[6],outer=+a[7],inner=+a[8];
        const [,lots,money]=a[35].split('/'),amount=+money,parts=split(volume,outer,inner,amount);
        if(!parts||!(price>0&&prev>0&&volume>0)||!valid(date)||date>today||!Number.isFinite(ts)||
          at<'09:30:00'||ts>Date.now()+15000||Date.now()-ts>15*86400000||volume!==+lots||!(Math.abs(+a[57]*10000-amount)<=1))continue;
        const [buy,sell,unknown]=parts;
        const quote={price,prev,volume,amount,buy,sell,unknown,at};
        rows.push({code,date,quote});
        // Estimate only actual adjacent one-minute observations, never fill a gap.
        const old=samples.get(code),edge=Math.round(ts/60000)*60000;
        if(Math.abs(edge-ts)>8000||old&&ts<=old.ts)continue;
        const sample={date,ts,edge,outer,inner,amount,volume,points:old?.date===date?old.points:[]};
        if(old?.date===date&&edge-old.edge===60000&&ts-old.ts>=54000&&ts-old.ts<=66000){
          const t=new Date(edge+28800000).toISOString().slice(11,16).replace(':','');
          const deltas=split(volume-old.volume,outer-old.outer,inner-old.inner,amount-old.amount);
          if(deltas&&slot(t)>0&&(!sample.points.length||t>sample.points.at(-1)[0]))sample.points.push([t,...deltas]);
        }
        if(old?.edge!==edge||Math.abs(edge-ts)<Math.abs(edge-old.ts))samples.set(code,sample);
      }
    });
    const date=desc(rows.map(x=>x.date))[0];
    if(!date)throw Error('腾讯 ETF 报价暂不可用');
    const funds={};let time='';
    for(const item of rows)if(item.date===date){
      funds[item.code]=item.quote;
      if(time<item.quote.at)time=item.quote.at;
    }
    return {date,time,funds};
  }

  async function flows(target,current){
    let saved=null;
    try{
      const meta=await index('flows');
      if(meta.days.includes(target))saved=await read('flows',target);
    }catch{/* Directional estimates are optional and must not hide prices. */}
    const q=await current;
    if(!q||q.date!==target)return saved;
    const funds={...saved?.funds};
    for(const [code,row] of Object.entries(q.funds)){
      const prior=funds[code];
      if(prior&&prior.at>=row.at)continue;
      const {buy,sell,unknown,at}=row;
      const tape=new Map((prior?.points||[]).map(p=>[p[0],p]));
      const sample=samples.get(code);
      if(sample?.date===target)for(const p of sample.points)if(!tape.has(p[0]))tape.set(p[0],p);
      funds[code]={buy,sell,unknown,at,points:[...tape.values()].sort((a,b)=>a[0].localeCompare(b[0]))};
    }
    return {date:target,source:'腾讯财经内外盘 · 按成交手数占比估算',funds};
  }
  const remote=new Map();
  async function refresh(list,manifest,today,requested){
    const latest=manifest.days[0];
    const fetched=new Map(),start=Date.now();
    // One full history confirms the preceding session. Fetch only today's tape
    // for the other standard funds when the four prior archives are present.
    const probe=list[0],history=new Set(manifest.days);
    const add=(code,data)=>{
      for(const [d,item] of Object.entries(data)){
        if(!fetched.has(d))fetched.set(d,{});
        fetched.get(d)[code]=item;
      }
    };
    const getRows=async(code,full)=>{
      const old=remote.get(code);
      if(old?.today===today&&Date.now()<old.until&&(!full||old.full))return old.value;
      let value=await minuteData(code,full,today);
      if(old?.today===today&&old.value[today]?.points.length>value[today]?.points.length)value[today]=old.value[today];
      const ttl=value[today]?.points.length===241||requested&&requested<today?180000:25000;
      remote.set(code,{today,value,full,until:Date.now()+ttl});
      return value;
    };
    let snap=null;
    try{snap=await getRows(probe,true);add(probe,snap)}catch{}
    const anchor=desc(Object.keys(snap||{}));
    const same=anchor[0]===today&&anchor.length>=5&&anchor.slice(1,5).every(d=>history.has(d));
    const base=latest?await day(latest).catch(()=>null):null;
    if(!requested&&anchor[0]===latest&&latest<today&&!session(china())&&list.every(c=>base?.funds[c]))return;
    await pool(list.filter(c=>c!==probe||!snap),async code=>{
      if(Date.now()-start>14500)return;
      const full=!same||!base?.funds[code]||!!requested&&requested<today;
      let data;
      try{data=await getRows(code,full)}
      catch{if(full)throw Error('分时暂缺');data=await getRows(code,true)}
      add(code,data);
    });
    for(const [d,rows] of fetched){
      if(history.has(d)){
        const prior=extra.get(d)||{};
        extra.set(d,{...prior,...rows});
        continue;
      }
      const old=recent.get(d);
      const combined={...old?.funds};
      const cutoff=d===today?closed(china().slice(11,16)):240;
      for(const [code,row] of Object.entries(rows)){
        const points=row.points.slice(0,cutoff+1);
        if(points.length&&(combined[code]?.points.length||0)<=points.length)combined[code]={prev:row.prev,points};
      }
      if(Object.keys(combined).length)recent.set(d,{date:d,funds:combined,source:'腾讯财经 · ETF 分时'});
    }
  }
  async function load(requestedDate,allFunds){
    const list=codes(allFunds);
    if(!list.length)throw Error('未选择有效 ETF');
    const now=china(),today=now.slice(0,10),hm=now.slice(11,16);
    const requested=valid(requestedDate)?requestedDate:'';
    const meta=await index('data');
    const last=meta.days[0],messages=[];
    const current=!requested||requested===today;
    const afterOpen=hm>='09:30'&&new Date(now).getUTCDay()%6!==0;
    const needLatest=current&&(!last||last<today)&&(afterOpen||Date.parse(today)-Date.parse(last)>86400000);
    const liveQuote=needLatest?quotes(allFunds).catch(()=>null):Promise.resolve(null);
    const existing=requested||last;
    if(needLatest||(requested&&!meta.days.includes(requested)&&requested>last&&requested<=today)){
      await refresh(list,meta,today,requested);
    }else if(existing&&meta.days.includes(existing)){
      const archived=await day(existing);
      const custom=list.filter(code=>!archived.funds[code]);
      if(custom.length&&Date.parse(today)-Date.parse(existing)<1500000000)await refresh(custom,meta,today,existing);
    }
    const dates=desc([...meta.days,...recent.keys()]).filter(d=>d<=today);
    const target=requested&&dates.includes(requested)?requested:requested?dates.find(d=>d<=requested)||dates[0]:dates[0];
    if(!target)throw Error('暂无已核验的 ETF 行情');
    if(requested&&target!==requested)messages.push('未收录 '+requested+'，当前展示 '+target);
    if(!requested&&afterOpen&&target<today)messages.push('今日分时尚未取得，展示最近交易日');
    const active=target===today&&session(now);
    const calendar=desc([...meta.calendar,...dates]).filter(d=>d<=target).slice(0,5);
    const flowPromise=flows(target,liveQuote);
    const loaded=await Promise.all(calendar.map(d=>day(d).catch(()=>null)));
    const head=loaded[0];
    if(!head)throw Error('暂时无法读取 '+target+' 分时档案');
    const cut=target===today?closed(hm):240;
    const funds={};let latest=-1,available=0;
    for(const code of list){
      const row=head.funds[code];if(!row)continue;
      const points=row.points.slice(0,cut+1);
      if(!points.length)continue;
      latest=Math.max(latest,slot(points.at(-1)[0]));
      funds[code]={prev:row.prev,points};available++;
    }
    if(!available)throw Error('所选 ETF 暂无该交易日的分时数据');
    if(available<list.length)messages.push('分时覆盖 '+available+'/'+list.length+' 只');
    if(loaded.filter(Boolean).length<5)messages.push('前四个交易日分时档案未完全覆盖');
    const days=[{...head,funds,closedUntil:latest},...loaded.slice(1).filter(Boolean)];
    return {days,dates,calendar:desc([...meta.calendar,...dates]),archived:meta.days.includes(target),flow:await flowPromise,live:active,note:messages.join('。'),time:clock(latest)+':00'};
  }
  root.ETFMarket=Object.freeze({load,quotes,day});
})(globalThis);
