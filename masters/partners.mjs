import {isDay,number,pct} from './model.mjs';

const biRoot='../../bibabu-trading-lab/',laiRoot='../../Laiquyouxin-Plan/';
export const bi={id:'bibabu',name:'比巴卜作手',kind:'V2 · 盘后预案',days:new Map(),
  style:'情绪修复 · 主动换手',note:'先识别情绪周期，再从主线中观察有换手的前排。防守和分歧日只跟踪，修复日再看竞价、同组联动、回踩和二次突破。公开预案按原站发布进度更新。',
  links:[['交易预案',biRoot+'plan.html'],['战法手册',biRoot+'guide.html'],['年度回测',biRoot+'report.html'],['研究站',biRoot]]};
export const lai={id:'laiqu',name:'来去由心',kind:'V3.2 · 盘后预案',days:new Map(),
  style:'行业强度 · 放量突破 / 缩量回踩',note:'先看沪深 300 与 20 日均线，再从强势行业寻找突破或回踩。原站盘后生成下一交易日预案，盘中需要手动检查市场、量价和参照股。',
  links:[['交易预案',laiRoot],['策略规则',laiRoot+'#rules'],['历史回测',laiRoot+'#review']]};
export const partners=[bi,lai];
export const reserved=p=>partners.some(q=>q.id===p.id||p.name.includes(q.name));
const valid=ok=>{if(!ok)throw Error('预案字段或日期异常')};
const code=k=>typeof k==='string'&&/^(60[0135]|00[0123]|30[01]|688)\d{3}$/.test(k);
const positive=n=>Number.isFinite(n)&&n>0;
const name=n=>typeof n==='string'&&n.trim()&&n.length<80;
const stock={active:false,actual:null,score:null,plan:false,size:0,lo:null,hi:null,change:null};
function record(key,day,target,today){
  valid(isDay(day)&&isDay(target)&&day<=today&&day<target);
  return {key,day,target,archive:true,phase:'盘后预案',warnings:[],live:false,rows:[]};
}
export function readSnapshot(text){
  // Extract only a JSON literal. Never execute an upstream script.
  const m=/^\s*const\s+snapshot\s*=\s*(\{[\s\S]*\})\s*;?\s*$/.exec(text);
  valid(m);return JSON.parse(m[1]);
}
export function biDay(b,today){
  const d=record('bibabu',b.day,b.next,today);
  valid(b.special===false&&['防守观察','修复观察','分歧观察','数据待核'].includes(b.regime));
  valid(Array.isArray(b.picks)&&b.picks.length<=3&&new Set(b.picks.map(x=>x[0])).size===b.picks.length);
  const [sh,,cy]=b.idx,adv=b.br?.[0],total=b.br?.reduce((s,n)=>s+n,0);
  valid([sh.l,sh.c,cy.c].every(positive)&&Number.isFinite(sh.pct)&&Number.isFinite(cy.pct));
  const ready=Array.isArray(b.br)&&b.br.length===3&&total>0&&[...b.br,b.dt,b.up,b.broken].every(n=>Number.isInteger(n)&&n>=0)&&b.regime!=='数据待核';
  const repair=ready&&b.regime==='修复观察';
  const ratio=ready?adv/total:null,prev=b.premium?.[0];
  const premium=Number.isFinite(prev?.[2])&&Number.isFinite(prev?.[3])?'昨涨停组开盘至收盘平均涨幅从 '+number(prev[2])+'% 变至 '+number(prev[3])+'%。':'';
  d.label=ready?b.regime:'数据待核';d.cap=repair?20:0;d.capLabel=repair?'总仓上限':'新增上限';
  d.reason=ready?'沪深上涨占比 '+pct(100*ratio)+'，涨停 '+b.up+' 家、跌停 '+b.dt+' 家。'+(repair?'进入修复观察，仍须盘中确认。':'未进入修复观察，暂停新增。'):'缺少关键数据，暂停新增。';
  d.metrics=[['沪深上涨占比',ready?pct(100*ratio):'—'],['涨停 / 跌停',ready?b.up+' / '+b.dt:'—'],['沪指前低',number(sh.l)],['单票限制','10%'],['周回撤暂停线','5%']];
  d.rules=[
    ['择时依据',d.reason+premium+' 这里的上涨占比包含平盘。直接沿用研究站情绪判定，只有修复观察日开放模拟。'],
    ['同步修复','09:45 核对沪指 '+number(sh.c)+' 与创业板 '+number(cy.c)+'。两者收复前收、上涨占比至少 50% 且跌停减少，再看换手与联动。'],
    ['轮动或风险扩散','两指数未同步收复前收时，沪指须守住 '+number(sh.l)+' 且跌停不增加，观察至少两只首板晋级并有换手板。沪指失守前低、跌停增加或最高板明显转弱时取消新增。'],
    ['仓位与退出','总仓不超 20%，单票不超 10%，压力风险预算不超权益的 0.35%。周内回撤触及 5% 暂停。每天只尝试一次。条件不全时不推算股数、买点或卖价。']
  ];
  d.rows=b.picks.map(([k,t,mode])=>{
    const q=b.pool[k];valid(code(k)&&q?.code===k&&[q.name,t,mode].every(name)&&[q.c,q.l,q.b].every(positive)&&Number.isFinite(q.pct)&&Number.isInteger(q.opens));
    const f=b.focus?.find(x=>x.name===t);
    return {...stock,code:k,name:q.name,group:t,mode,close:q.c,change:q.pct,boards:q.b,opens:q.opens,low:q.l,
      reason:repair?'待核对竞价与主动换手':'情绪门槛未通过，本期只观察',
      detail:[t+(Number.isInteger(f?.n)?'有 '+f.n+' 只涨停':'')+'，本股 '+q.b+' 连板，开板 '+q.opens+' 次。','核对竞价高于前收、金额有支撑，至少另两只同题材股主动走强。放量后回踩守住前收和分时均价，再突破首波高点，核查下一报价与公告。','下一可卖日若弱转强失败，按原预案减仓并核对分时均价和开盘价。前低仅作参照。']};
  });
  return d;
}
const lot=x=>Math.max(0,Math.floor(x/100+1e-9)*100);
// V3.2 empty-account example, using the lower bound for both the signal and the next open.
export function projection(s,p){
  const x=s.lower,n=100000,b=s.mode==='B',score=b?3:2,strong=score===3&&s.prevwide>=.5;
  const cap=p.weak?.15:strong?.60:.35,r=1.013*x-s.stop,rr=(s.target-1.003*x)/r;
  const validPrice=x<s.limit&&x>Math.round(s.prev*90)/100&&rr>=2-1e-8&&r>0&&
    (x-s.stop)/x>=.01-1e-8&&(x-s.stop)/x<=.05+1e-8&&(b||p.above);
  const budget=n*.0035*(b?1:.75)*(strong?1:.5);
  const base=lot(Math.min(budget/r,n*(b?.15:.12)/x,(n-5)/1.003/x));
  const shares=validPrice?lot(Math.min(base*(score===3&&!p.weak?3:2),n*.009/r,n*.016/r,n*cap/x,n*.20/x,(n-5)/1.003/x)):0;
  return {shares,size:Math.round(shares*x/n*10000)/100,plan:shares>0,sell1:shares>=200?Math.round((x+1.5*r)*100)/100:null,
    assumedScore:score,assumedCap:Math.round(cap*100)};
}
export function laiDays(book,today){
  valid(book.version==='V3.2'&&book.plans?.length&&Array.isArray(book.series)&&!book.error);
  const series=new Map(book.series.map(([day,close,ma])=>[day,{close,ma}]));
  const days=new Map();
  for(const p of book.plans){
    const d=record('laiqu',p.source,p.date,today),ix=series.get(p.source);
    valid(!days.has(p.source)&&!p.error&&[ix?.close,ix?.ma,p.maPrev,p.count].every(positive)&&
      [p.above,p.weak].every(v=>typeof v==='boolean')&&p.frame.length===48&&Array.isArray(p.items));
    const {close,ma}=ix;
    d.label=p.weak?'弱势防守':p.above?'均线上方':'均线下方';
    d.cap=p.weak?15:35;d.capDisplay=p.weak?'15%':'35% / 60%';
    d.reason='沪深 300 收于 '+number(close)+'，'+(p.above?'站上':'低于')+' 20 日均线 '+number(ma)+'。'+(p.weak?'均线低于五日前，只看放量突破。':p.above?'可查突破和回踩。':'暂停缩量回踩。');
    d.metrics=[['沪深 300',number(close)],['20 日均线',number(ma)],['五日前均线',number(p.maPrev)],['主板样本',p.count+' 只'],['启用形态',p.above?'突破 / 回踩':'放量突破']];
    d.rules=[
      ['市场环境',d.reason+' 均线下方且均线走低时上限 15%。常规上限 35%，非弱势、市场满分且昨日行业广度至少 50% 才可到 60%。'],
      ['行业与选股','先筛近三日跑赢沪深 300 的行业，再看强势股占比、成交额排名及个股相对强度。选最多三个领先行业，每行业最多三只。'],
      ['盘中确认','同一根五分钟收线核对指数代理涨幅非负、样本上涨占比至少 50%、同刻累计成交额比至少 1，各得 1 分。两组样本均至少 36 只。指数跌幅达 1.5% 或上涨占比不足 30% 暂停。'],
      ['风险约束','单笔风险不超过 0.9%，组合风险不超过 1.6%，单股不超过 20%，单行业不超过 25%。最多两只，每日最多新开一只。模拟按 10 万元空仓，信号价与下一开价同取下沿，市场仅达形态最低分。']
    ];
    const seen=new Map();
    for(const s of p.items){
      valid([s.code,s.leader,s.core].every(code)&&[s.name,s.theme,s.leaderName,s.coreName].every(name)&&['A','B'].includes(s.mode));
      valid([s.key,s.prev,s.lower,s.upper,s.stop,s.target,s.limit,s.prevwide].every(positive)&&s.lower<=s.upper&&s.stop<s.lower&&s.prevwide<=1);
      const b=s.mode==='B',est=projection(s,p);
      const row={...stock,...est,code:s.code,name:s.name,group:s.theme.replace(/^[A-Z]\d{2}/,''),mode:b?'放量突破':'缩量回踩',
        close:s.prev,key:s.key,lo:s.lower,hi:s.upper,stop:s.stop,sell2:s.target,wide:s.prevwide,
        reason:(b?'首次突破 ':'回踩收复 ')+number(s.key)+' 元，市场至少 '+est.assumedScore+' 分，待盘中复核',
        detail:['行业龙头 '+s.leaderName+'（'+s.leader+'），容量核心 '+s.coreName+'（'+s.core+'）。行业广度 '+pct(s.prevwide*100)+'。',
          b?'五分钟收盘首次上破关键位，站上日内均价，成交量至少为此前五根均量的 1.3 倍。':'上根缩量回踩昨日均价上下 1% 内，两根低点均守住失效位。本根突破前高和关键位，站上日内均价。',
          '10:05–11:25、13:15–14:30 核对信号。下一根开盘须在信号价至其上方 0.5% 内，避开涨跌停，止损距离 1%–5%，净盈亏比至少 2。',
          '买入当日仅预警。收盘达 1R 后下一交易日提高保护位，最迟买入后第三个交易日 14:30 退出。120 日高点为参考上限。']};
      if(!seen.has(s.code))seen.set(s.code,[]);
      valid(!seen.get(s.code).some(q=>q.mode===row.mode));seen.get(s.code).push(row);
    }
    // A security can have two patterns. Count it once and retain both sets of levels.
    d.rows=[...seen.values()].map(variants=>({...variants.find(r=>r.plan)||variants[0],variants}));
    days.set(d.day,d);
  }
  return days;
}

async function read(path,json=true){
  const r=await fetch(new URL(path,import.meta.url),{cache:'no-cache',credentials:'omit',signal:AbortSignal.timeout(8500)});
  if(!r.ok)throw Error();
  return json?r.json():r.text();
}
let fallback,updated=0;
export async function syncPartners(today,force=false){
  if(!force&&Date.now()-updated<240000)return;
  updated=Date.now();
  if(!fallback)fallback=read('./snapshots.json').catch(()=>null);
  const file=await fallback;
  await Promise.all(partners.map(async p=>{
    const parse=data=>p===bi?new Map(data.map(b=>{const d=biDay(b,today);return [d.day,d]})):laiDays(data,today);
    if(!p.days.size&&file){
      try{p.days=parse(file[p.id])}catch{}
    }
    try{
      const fresh=parse(p===bi?[readSnapshot(await read(biRoot+'market.js',false))]:await read(laiRoot+'data/plans.json'));
      if([...fresh.keys()].sort().at(-1)<[...p.days.keys()].sort().at(-1))throw Error();
      for(const [k,d] of fresh)p.days.set(k,d);
      p.notice='';
    }catch{
      p.notice=p.name+(p.days.size?'上游暂不可用，展示已核验的历史快照':'暂时没有可用预案');
    }
  }));
}
