// One snapshot per observed trading minute. Missing minutes stay missing.
// A manual run without a session only probes the public data feed.
'use strict';
const {setTimeout:wait}=require('node:timers/promises');
const {validQuote,readQuote}=require('./auction.js');
const minute=60_000;
const sessions={am:[570,690],pm:[780,900]};
const branch='intraday-data';
const feed='https://ds.duanxianxia.com/vendor/stockdata/ztlive_all.json';
const codeOK=c=>typeof c==='string'&&/^\d{6}$/.test(c);
const number=v=>(typeof v==='number'||typeof v==='string'&&v.trim())&&Number.isFinite(+v)?+v:null;
function clock(ms){
  const date=new Date(ms+8*3600000),iso=date.toISOString();
  return {day:iso.slice(0,10),hm:iso.slice(11,16).replace(':',''),weekday:date.getUTCDay()%6!==0};
}

// Match HubLive's sealed/unsealed rules. Missing fund data never means an open board.
function decode(doc){
  if(doc?.result!=='success'||!/^\d{4}-\d\d-\d\d$/.test(doc.date)||!Array.isArray(doc.list))
    throw Error('Malformed pool response');
  const frame={};
  for(const d of doc.list){
    const name=typeof d?.name==='string'?d.name.trim():'';
    if(!name||!codeOK(d.code)||/^\*?ST/i.test(name))continue;
    const sealed=/^\d\d:[0-5]\d:[0-5]\d$/.test(d.etime)||number(d.lianban);
    const amount=number(d.fund);
    frame[d.code]=!sealed?-1:amount!==null&&amount>=0?amount:null;
  }
  if(doc.list.length&&!doc.list.some(s=>codeOK(s?.code)))throw Error('Invalid security codes');
  return {day:doc.date,frame};
}

async function readFeed(){
  const r=await fetch(feed+'?t='+Date.now(),{signal:AbortSignal.timeout(10000),cache:'no-store'});
  if(!r.ok)throw Error('Pool HTTP '+r.status);
  const modified=Date.parse(r.headers.get('last-modified')||r.headers.get('date'));
  const doc=await r.json();
  return {...decode(doc),modified,doc};
}

const object=v=>v&&typeof v==='object'&&!Array.isArray(v);
function validFrames(frames){
  return object(frames)&&Object.entries(frames).every(([t,row])=>
    /^(?:09[3-5]\d|10[0-5]\d|11(?:[0-2]\d|30)|1[34][0-5]\d|1500)$/.test(t)&&object(row)&&
    Object.entries(row).every(([c,v])=>codeOK(c)&&(v===null||v===-1||Number.isFinite(v)&&v>=0)));
}

// Read the branch immediately before each write. A retry always re-reads its SHA.
// Existing snapshots win, including any saved by another run during a retry.
async function save(day,frames,env=process.env,request=fetch,auction=null,alerts=null,verify=false){
  const repo=env.GITHUB_REPOSITORY,token=env.GH_TOKEN;
  if(!token||!/^[\w.-]+\/[\w.-]+$/.test(repo))throw Error('Missing GitHub workflow settings');
  if(!/^\d{4}-\d\d-\d\d$/.test(day)||!validFrames(frames))throw Error('Invalid tape');
  const base='https://api.github.com/repos/'+repo;
  if(auction&&!validQuote(auction,day))throw Error('Invalid auction snapshot');
  if(alerts&&(alerts.day!==day||alerts.version!==1||!Array.isArray(alerts.records)||!object(alerts.minutes)))throw Error('Invalid alerts');
  const path='/contents/'+(alerts?'alerts':auction?'auction':'tape')+'/'+day+'.json';
  async function github(route,body){
    const res=await request(base+route,{
      headers:{Authorization:'Bearer '+token,Accept:'application/vnd.github+json','Content-Type':'application/json'},
      method:body?'PUT':'GET',body:body?JSON.stringify(body):undefined,
      signal:AbortSignal.timeout(10000),redirect:'error'
    });
    if(res.status===404&&route.startsWith(path+'?'))return null;
    if(!res.ok)throw Error('GitHub HTTP '+res.status);
    return res.json();
  }
  const file=await github(path+'?ref='+branch);
  if(auction){
    if(!file)await github(path,{branch,message:'Archive opening index quotes for '+day,
      content:Buffer.from(JSON.stringify(auction)+'\n').toString('base64')});
    return;
  }
  const Journal=alerts&&require('./journal.js');
  let prior=alerts?Journal.blank(day):{};
  if(file){
    if(!/^[0-9a-f]{40}$/.test(file.sha))throw Error('Missing archive revision');
    // The contents endpoint omits inline data when a busy session exceeds 1 MiB.
    const blob=file.encoding==='none'?await github('/git/blobs/'+file.sha):file;
    if(blob.encoding!=='base64')throw Error('Unknown archive encoding');
    const old=JSON.parse(Buffer.from(blob.content,'base64').toString('utf8'));
    if(alerts){
      if(old.day!==day||old.version!==1||!Array.isArray(old.records)||!object(old.minutes))throw Error('Invalid alert archive');
      prior=old;
    }else{
      if(old.day!==day||!validFrames(old.frames))throw Error('Refusing to overwrite invalid archive');
      prior=old.frames;
    }
  }
  if(verify){
    if(!file)throw Error('Archive absent');
    if(!alerts){
      if(!Object.keys(frames).length||Object.keys(frames).some(t=>!Object.hasOwn(prior,t)))throw Error('Missing tape minutes');
      return;
    }
    const seen=new Set(Journal.merge(prior,Journal.blank(day)).records.map(a=>a.id));
    if(!Object.keys(alerts.minutes).length||Object.entries(alerts.minutes).some(([t,k])=>
        k.split(',').some(rule=>!prior.minutes[t]?.split(',').includes(rule)))||
        alerts.records.some(a=>!seen.has(a.id)))throw Error('Missing alert observations');
    return;
  }
  if(alerts){
    const safe=Journal.merge(prior,Journal.blank(day));
    if(safe.records.length!==prior.records.length||Object.keys(safe.minutes).length!==Object.keys(prior.minutes).length)
      throw Error('Invalid prior alert records');
    const merged=Journal.merge(prior,alerts);
    if(merged.records.length===prior.records.length&&Object.keys(merged.minutes).every(t=>merged.minutes[t]===prior.minutes[t]))return;
    await github(path,{branch,sha:file?.sha,message:'Archive observed alerts for '+day,
      content:Buffer.from(JSON.stringify(merged)+'\n').toString('base64')});
    return;
  }
  if(Object.keys(frames).every(key=>Object.hasOwn(prior,key)))return;
  const data=JSON.stringify({day,frames:{...frames,...prior}})+'\n';
  await github(path,{branch,sha:file?.sha,message:'Archive board snapshots for '+day,
    content:Buffer.from(data).toString('base64')});
}

// Only accept same-day 09:25–09:29 index observations. Stop before the regular
// session so a failed quote or archive write cannot delay the first tape sample.
async function collectAuction(day,start,{now=Date.now,sleep=wait,log=console.log,
  readIndex=readQuote,publish=q=>save(day,{},process.env,fetch,q)}={}){
  const begin=start-5*minute+20000,stop=start-30000;
  if(now()<begin)await sleep(begin-now());
  let q;
  while(now()<stop){
    try{
      if(!q)q=await readIndex(day);
      if(validQuote(q,day)){
        if(now()>=start)break;
        await publish(q);
        log('Saved opening index quotes',day);
        return;
      }
      q=null;
    }catch(e){log('Opening observation skipped',e.message)}
    const delay=Math.min(30000,stop-now());
    if(delay>0)await sleep(delay);
  }
  log('No pre-open index pair saved',day);
}

async function run(mode,{now=Date.now,sleep=wait,read=readFeed,write=save,log=console.log,auction=null,alerts=null,audit=null}={}){
  if(mode==='probe'){
    const {day,frame}=await read();
    const values=Object.values(frame);
    log('Read-only feed check',day,values.length,'non-ST stocks,',values.filter(v=>v===-1).length,'open');
    return;
  }
  if(!Object.hasOwn(sessions,mode))throw Error('Expected probe, am or pm');
  const initial=now(),{day,weekday}=clock(initial);
  const midnight=Date.parse(day+'T00:00:00+08:00');
  const [start,end]=sessions[mode].map(m=>midnight+m*minute);
  const stop=end+minute;
  if(!weekday||initial>=stop||initial<start-30*minute){
    log('Outside scheduled session',day,mode);
    return;
  }
  if(mode==='am'&&auction&&initial<start)await auction(day,start,{now,sleep,log});
  let observer,writing=Promise.resolve();
  const collected={};
  if(alerts)try{
    observer=alerts(day,{now,log,publish:async doc=>{
      // Prefer the primary tape write when both files share a checkpoint.
      await writing.catch(()=>{});
      await save(day,{},process.env,fetch,null,doc);
    }});
  }catch(e){log('Alert observer unavailable',e.message)}
  const floor=t=>t-t%minute;
  let pending={},count=0,oldDays=0,next=start,checkpoint=start;
  async function flush(){
    if(!Object.keys(pending).length)return;
    await write(day,pending);
    log('Saved',day,mode,Object.keys(pending).length,'new observations');
    pending={};
  }
  while(now()<stop&&next<stop){
    const t=now(),target=Math.max(next,floor(t))+20_000;
    if(target>t)await sleep(target-t);
    const started=now();
    if(started>=stop)break;
    next=floor(started)+minute;
    try{
      const pool=await read();
      const {day:date,modified,frame}=pool;
      const received=now();
      if(date<day){
        // Weekday exchange holidays normally return the previous trading day.
        if(++oldDays>=5&&!count){log('No current trading day',day);return}
        continue;
      }
      oldDays=0;
      if(date!==day||received>=next||!Number.isFinite(modified)||
         received-modified>120000||modified-received>30000)throw Error('Stale or mismatched pool');
      if(!Object.keys(frame).length)continue;
      pending[clock(received).hm]=frame;
      if(audit)collected[clock(received).hm]=frame;
      count++;
      try{observer?.enqueue(pool,received)}catch(e){log('Alert observer unavailable',e.message)}
    }catch(e){
      log('Skipping',clock(started).hm,e.message);
    }
    if(started>=checkpoint&&Object.keys(pending).length){
      try{
        writing=flush();
        await writing;
        checkpoint=floor(started)+15*minute;
      }catch(e){
        log('Snapshot write pending retry',e.message);
      }
    }
  }
  // Retry transient errors or concurrent updates without replacing previous frames.
  for(let attempt=0;Object.keys(pending).length;attempt++){
    try{await flush()}
    catch(e){
      if(attempt>=2){if(audit)break;throw e}
      await sleep(3000*(attempt+1));
    }
  }
  writing=Promise.resolve();
  let result;
  try{result=await observer?.finish()}catch(e){log('Alert journal unavailable',e.message)}
  if(audit&&count)await audit({day,mode,frames:collected,alerts:result?.doc});
  log('Finished',day,mode,count,'observed minutes');
  if(!count&&oldDays===0)throw Error('No usable observations during this session');
}

// Check immutable observations against the branch, independently for both jobs.
async function verifySession({day,mode,frames,alerts},{env=process.env,request=fetch,sleep=wait,log=console.log}={}){
  const failures=[];
  for(const kind of ['tape','alerts']){
    for(let i=0;i<3;i++){
      try{
        if(kind==='alerts'&&!alerts)throw Error('Alert collector unavailable');
        await save(day,kind==='alerts'?{}:frames,env,request,null,kind==='alerts'?alerts:null,true);
        log('Verified',day,mode,kind,Object.keys(kind==='alerts'?alerts.minutes:frames).length,'minutes');
        break;
      }catch(e){
        if(i<2){await sleep(1800*(i+1));continue}
        failures.push(kind);
        log('::error::Unable to verify '+kind+' for '+day+' '+mode+': '+e.message);
      }
    }
  }
  if(!failures.length)return;
  if(env.RUNNER_TEMP&&env.GITHUB_ACTIONS==='true'){
    const fs=require('node:fs'),path=require('node:path');
    const dir=path.join(env.RUNNER_TEMP,'monitor-recovery');
    fs.mkdirSync(dir,{recursive:true});
    for(const k of failures){
      const data=k==='tape'?{day,frames}:alerts;
      if(data)fs.writeFileSync(path.join(dir,k+'-'+day+'-'+mode+'.json'),JSON.stringify(data)+'\n',{mode:0o600});
    }
  }
  throw Error('Unverified session data: '+failures.join(', '));
}

module.exports={clock,decode,validFrames,collectAuction,save,run,verifySession};
if(require.main===module)run(process.argv[2]||'probe',{auction:collectAuction,audit:verifySession,alerts:(...args)=>require('./collect-alerts.cjs').collector(...args)}).catch(e=>{
  console.error(e.message);
  process.exitCode=1;
});
