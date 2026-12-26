const test=require('node:test');
const assert=require('node:assert/strict');
const {clock,decode,validFrames,run,save,collectAuction}=require('../monitor/collect-tape.cjs');

const day='2026-12-28',friday='2026-12-25';
const frame={'600001':1250000,'600002':-1,'000003':null};
const stamp=(hm,date=day)=>Date.parse(date+'T'+hm+'+08:00');

// These are simulated clocks and in-memory transports. Tests do not contact GitHub.
function fixture(hm,date=day){
  let ms=stamp(hm,date);
  const calls=[],batches=[],frames={};
  const api={
    now:()=>ms,sleep:async n=>{ms+=n},log:()=>{},
    read:async()=>{
      calls.push(clock(ms).hm);
      return {day,frame,modified:ms-3000};
    },
    write:async(d,pending)=>{
      assert.equal(d,day);
      assert.ok(validFrames(pending));
      batches.push(Object.keys(pending).length);
      for(const [t,row] of Object.entries(pending)){
        assert.ok(!Object.hasOwn(frames,t));
        frames[t]=row;
      }
    }
  };
  return {api,calls,batches,frames};
}

test('同看板剔除 ST，区分炸板、封单为零和已封但无金额',()=>{
  const pool={result:'success',date:friday,list:[
    {code:'600001',name:'样本',etime:'09:40:03',fund:'1250000'},
    {code:'600002',name:'炸板',etime:'',lianban:'0',fund:100},
    {code:'000003',name:'已封',lianban:1,fund:''},
    {code:'000004',name:'零封单',etime:'10:23:00',fund:0},
    {code:'000005',name:' *ST样本',lianban:1,fund:1},
    {code:'000006',name:'st样本',lianban:1,fund:1},
    {code:'000007',name:'异常',lianban:1,fund:-1},
    {code:'bad',name:'无代码'}
  ]};
  assert.deepEqual(decode(pool),{day:friday,frame:{...frame,'000004':0,'000007':null}});
  assert.throws(()=>decode({...pool,result:'error'}));
  assert.throws(()=>decode({...pool,list:[{code:'1'}]}));
});

test('两场各采集 121 个可观察分钟，每 15 分钟保存，午休不采样',async()=>{
  for(const [mode,start,first,last] of [['am','09:13:02','0930','1130'],['pm','12:43:00','1300','1500']]){
    const {api,calls,batches,frames}=fixture(start);
    await run(mode,api);
    assert.deepEqual([calls[0],calls.at(-1),calls.length],[first,last,121]);
    assert.deepEqual(batches,[1,15,15,15,15,15,15,15,15]);
    assert.equal(Object.keys(frames).length,121);
  }
});

test('晚启动不补写，跨分钟响应与过期报价跳过，末尾不足 15 分钟也保存',async()=>{
  const {api,calls,frames,batches}=fixture('14:55:44');
  const read=api.read;
  api.read=async()=>{
    const sample=await read();
    if(calls.length===2)await api.sleep(41000);
    if(calls.length===4)sample.modified-=180000;
    return sample;
  };
  await run('pm',api);
  assert.deepEqual(calls,['1455','1456','1457','1458','1459','1500']);
  assert.deepEqual(Object.keys(frames),['1455','1457','1459','1500']);
  assert.deepEqual(batches,[1,3]);
});

test('只读探测、周末休市、交易时段已过与前一交易日旧池均不写入',async()=>{
  const probe=fixture('09:45:00');
  await run('probe',probe.api);
  assert.equal(probe.calls.length,1);
  assert.equal(probe.batches.length,0);
  for(const [hm,date] of [['09:30:00','2026-12-26'],['11:31:00',day],['08:00:00',day]]){
    const x=fixture(hm,date);
    await run('am',x.api);
    assert.deepEqual(x.calls,[]);
    assert.deepEqual(x.batches,[]);
  }
  const holiday=fixture('09:30:00');
  const read=holiday.api.read;
  holiday.api.read=async()=>({...await read(),day:friday});
  await run('am',holiday.api);
  assert.equal(holiday.calls.length,5);
  assert.equal(holiday.batches.length,0);
});

test('末分钟写入暂时失败可重试，保留之前未提交的帧',async()=>{
  const {api,frames}=fixture('11:29:00');
  const write=api.write;
  let attempts=0;
  api.write=async(...args)=>{
    if(++attempts<3)throw Error('simulated conflict');
    await write(...args);
  };
  await run('am',api);
  assert.equal(attempts,3);
  assert.deepEqual(Object.keys(frames),['1129','1130']);
});

const settings={GITHUB_REPOSITORY:'owner/repo',GH_TOKEN:'fixture'};
const indexPair={day,sh000001:{time:'092521',yuan:1234500,wan:123},sz399001:{time:'092522',yuan:6789000,wan:679}};
test('竞价只在 09:25 至开盘前实测，失败时仍按时采集封单',async()=>{
  for(const mode of ['valid','stale','late']){
    const {api,calls}=fixture(mode==='late'?'09:30:01':'09:13:02');
    let reads=0,writes=0;
    api.auction=(date,start,opts)=>collectAuction(date,start,{...opts,
      readIndex:async()=>{
        assert.ok(opts.now()>=stamp('09:25:00')&&opts.now()<stamp('09:30:00'));
        reads++;
        return mode==='valid'?indexPair:{...indexPair,day:friday};
      },
      publish:async q=>{
        assert.equal(q,indexPair);
        if(++writes===1)throw Error('transient');
      }});
    await run('am',api);
    assert.equal(calls[0],'0930');
    assert.equal(calls.length,121);
    assert.equal(writes,mode==='valid'?2:0);
    if(mode==='late')assert.equal(reads,0);
    if(mode==='valid')assert.equal(reads,1);
  }
});
test('竞价双指数独立归档，只能新建，不覆盖已有快照',async()=>{
  const writes=[];
  const req=async(url,options)=>{
    assert.ok(url.includes('/contents/auction/'+day+'.json'));
    if(options.method==='GET')return writes.length?Response.json({}):new Response(null,{status:404});
    writes.push(JSON.parse(options.body));
    return Response.json({});
  };
  await save(day,{},settings,req,indexPair);
  await save(day,{},settings,req,indexPair);
  assert.equal(writes.length,1);
  assert.equal(writes[0].branch,'intraday-data');
  assert.deepEqual(JSON.parse(Buffer.from(writes[0].content,'base64')),indexPair);
  await assert.rejects(save(friday,{},settings,req,indexPair),/Invalid auction/);
});
const sha='b'.repeat(40);
const encode=v=>Buffer.from(JSON.stringify(v)).toString('base64');
function remote(old){
  const writes=[];
  const request=async(url,options)=>{
    assert.ok(url.startsWith('https://api.github.com/repos/owner/repo/contents/tape/'+day+'.json'));
    if(options.method==='GET'){
      assert.ok(url.endsWith('?ref=intraday-data'));
      return old?Response.json({sha,encoding:'base64',content:encode(old)}):new Response(null,{status:404});
    }
    assert.equal(options.method,'PUT');
    const body=JSON.parse(options.body);
    writes.push({...body,content:JSON.parse(Buffer.from(body.content,'base64').toString('utf8'))});
    return Response.json({ok:true});
  };
  return {request,writes};
}

test('新建与追加只指向 intraday-data，重复执行不覆盖上午同一分钟',async()=>{
  const initial=remote(null);
  await save(day,{'0930':frame},settings,initial.request);
  const created=initial.writes[0];
  assert.equal(created.branch,'intraday-data');
  assert.equal(created.sha,undefined);
  assert.deepEqual(created.content,{day,frames:{'0930':frame}});
  const {request,writes}=remote(created.content);
  await save(day,{'0930':{'600001':-1}},settings,request);
  assert.equal(writes.length,0);
  await save(day,{'0930':{'600001':-1},'1300':frame},settings,request);
  assert.equal(writes[0].branch,'intraday-data');
  assert.equal(writes[0].sha,sha);
  assert.deepEqual(writes[0].content.frames,{'0930':frame,'1300':frame});
});

test('档案日期、交易时间和数值无效时拒绝覆盖',async()=>{
  const {request,writes}=remote({day:friday,frames:{'0930':frame}});
  await assert.rejects(save(day,{'1300':frame},settings,request),/invalid archive/);
  for(const invalid of [{'1131':frame},{'1259':frame},{'1501':frame},{'1310':{'000001':-2}}]){
    await assert.rejects(save(day,invalid,settings,request),/Invalid tape/);
  }
  assert.equal(writes.length,0);
});
