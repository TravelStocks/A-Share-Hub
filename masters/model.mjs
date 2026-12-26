// Dates are exchange-local day keys. A missing snapshot never means zero exposure.
export const isDay = v => typeof v==='string' && /^20\d\d-\d{2}-\d{2}$/.test(v)
  && Number.isFinite(Date.parse(v)) && new Date(v).toISOString().slice(0,10)===v;
export const desc = days => [...new Set(days.filter(isDay))].sort().reverse();
export const sim = Object.freeze({cash:100000,risk:.4,cap:12,used:0});
export const pct = n => Number.isFinite(n)?n.toFixed(1)+'%':'—';
export const number = n => Number.isFinite(n)?n.toFixed(2):'—';
export function marketReason(s,m){
  const stop=[];
  if(m.ratio<.28)stop.push('上涨占比 '+pct(m.ratio*100)+'，低于 28%');
  if(s.dt>Math.max(10,s.zt))stop.push('跌停 '+s.dt+' 家，超过 '+Math.max(s.zt,10)+' 家的警戒线');
  if(s.index.change<=-2)stop.push('上证指数跌幅达到 2%');
  if(m.seal<.38)stop.push('封板率低于 38%');
  if(!m.cap)return stop.join('；')||'市场数据不足，暂停新增';
  const metrics='上涨占比 '+pct(m.ratio*100)+'，封板率 '+pct(m.seal*100);
  if(m.cap===30)return metrics+'，涨停家数超过跌停的两倍';
  if(m.cap===20)return metrics+'，达到常规档，未满足积极档全部条件';
  return metrics+'，尚未同时达到 42% 和 50%';
}
export function moonDay(s,engine,now,archive=true){
  if(!isDay(s.day)||!Array.isArray(s.stocks)||s.index?.day!==s.day||
    ![s.up,s.down,s.zt,s.dt,s.broken,s.index.change,s.count].every(Number.isFinite)||
    new Set(s.stocks.map(q=>q.code)).size!==s.stocks.length||
    s.stocks.some(q=>q.day!==s.day||!/^\d{6}$/.test(q.code)||!q.factors?.every(Number.isFinite)||
      ![q.close,q.change,q.score,q.amount,q.avg].every(Number.isFinite)))throw Error('快照校验失败');
  const phase=engine.state(s,now,archive),m=engine.climate(s);
  const live=!archive&&phase==='盘中监测';
  const plans=engine.plans(s,sim,now,archive);
  const rows=s.stocks.map((q,i)=>{
    const p=plans[i],plan=p.shares>0,active=live&&p.actual>0;
    const blocked=(!m.cap?'市场暂停开仓':!p.gates[1][1]?'同组强度或评分不足':!p.gates[2][1]?'历史不足或均线条件未通过':
      !plan?'单笔额度不足最低模拟股数':!p.gates[4][1]?'贴近涨停，等待打开':live?p.status:'待下一交易日确认');
    const detail=[
      q.group+'组内有 '+q.peer+' 只强股（含达标本股），相对'+(q.proxy?'样本均值':'板块')+(q.rel>=0?'强 ':'弱 ')+number(Math.abs(q.rel))+' 个百分点。',
      '成交 '+number(q.amount)+' 亿元，日内均价 '+number(q.avg)+' 元，前五日均收 '+number(p.ma5)+' 元。'
    ];
    return {code:q.code,name:q.name,group:q.group,score:q.score,close:q.close,change:q.change,mode:p.mode,
      reason:blocked,detail,plan,active,shares:p.shares,size:p.size,actual:live?p.actual:null,actualSize:live?p.actualSize:null,
      lo:p.lo,hi:p.hi,stop:p.stop,sell1:p.sell1,sell2:p.sell2,carry:p.carry?.day,
      factors:q.factors,trace:q.trace,prev:q.prev,qualified:p.qualified,
      gates:p.gates.map(([label,passed],j)=>({label,pass:!live&&[3,5,6].includes(j)?null:passed}))};
  });
  return {key:'moon',day:s.day,stamp:s.stamp,market:s,rows,live,archive,phase,cap:m.cap,label:m.label,
    reason:marketReason(s,m),ratio:m.ratio,seal:m.seal,count:s.count,warnings:s.warnings||[]};
}
export function counts(d){
  if(!d)return null;
  return {watch:d.rows.length,plans:d.rows.filter(q=>q.plan).length,
    hits:d.live?d.rows.filter(q=>q.active).length:null};
}
export function compare(days,plansOnly=false){
  const rows=new Map();
  days.forEach((d,column)=>{
    for(const r of d?.rows||[]){
      if(plansOnly&&!r.plan)continue;
      if(!rows.has(r.code))rows.set(r.code,{code:r.code,name:r.name,group:r.group,items:days.map(()=>null),hits:0});
      const item=rows.get(r.code);
      item.items[column]=r;item.hits++;
    }
  });
  return [...rows.values()].sort((a,b)=>b.hits-a.hits);
}
export const builtIn={id:'moon',name:'乌江望月',kind:'公开资料建模',style:'强势回踩 · 均价收复',
  note:'从市场宽度和封板率确定仓位上限，再按方向、容量、相对强度、承接和延续性给个股打分。涨幅和连板状态决定观察哪种买点。',
  links:[['独立研究台',''],['交易逻辑','#rules'],['交割单研究','#trades'],['视频与原文','#library']].map(([title,hash])=>[title,'../../Wujiang-Moon/'+hash])};
// Optional local comparisons are inert data only. No script, URL or HTML is accepted.
const check=(ok,where)=>{if(!ok)throw Error('资料格式不符，请核对'+where)};
const string=(s,key,len=80)=>{check(typeof s==='string'&&s.trim()&&s.length<=len,key);return s.trim()};
const numeric=(n,key,min=0,max=100)=>{check(Number.isFinite(n)&&n>=min&&n<=max,key);return n};
export function readProfile(data,today,kind='本机导入'){
  check(data&&/^[a-z][a-z0-9_-]{0,31}$/.test(data.id)&&typeof data.id==='string'&&data.id!=='moon','策略编号');
  const name=string(data.name,'名称',20);
  check(!name.includes(builtIn.name),'名称（请勿覆盖内置策略）');
  const profile={id:data.id,name,style:string(data.style,'风格'),note:string(data.note,'方法说明',400),kind,links:[],days:new Map()};
  check(Array.isArray(data.days)&&data.days.length&&data.days.length<=250,'交易日列表');
  for(const d of data.days){
    check(isDay(d.day)&&d.day<=today&&!profile.days.has(d.day),'交易日期');
    check(Array.isArray(d.rows)&&d.rows.length<=100,'观察名单');
    const cap=numeric(d.cap,'总仓上限'),used=new Set();
    const rows=d.rows.map(q=>{
      check(typeof q.code==='string'&&q.code!=='000000'&&/^\d{6}$/.test(q.code)&&!used.has(q.code),'六位股票代码或重复行');used.add(q.code);
      const size=numeric(q.size??0,'单股上限',0,cap);
      const lo=q.lo==null?null:numeric(q.lo,'观察下沿',.01,1e6);
      const hi=q.hi==null?null:numeric(q.hi,'观察上沿',.01,1e6);
      check((lo===null&&hi===null&&!size)||(lo!==null&&hi!==null&&lo<=hi),'观察区间');
      return {name:string(q.name,'股票名称',24),code:q.code,group:string(q.group,'分组',30),mode:string(q.mode,'模式',30),
        reason:string(q.reason,'依据',300),score:q.score==null?null:numeric(q.score,'评分'),size,lo,hi,
        close:q.close==null?null:numeric(q.close,'收盘价',.01,1e6),change:q.change==null?null:numeric(q.change,'涨跌幅',-100,1e5),
        plan:size>0,active:false,actual:null,detail:[]};
    });
    profile.days.set(d.day,{key:data.id,day:d.day,label:string(d.label,'择时结论',16),cap,rows,archive:true,live:false,
      phase:kind,reason:string(d.reason,'择时依据',300),warnings:[]});
  }
  return profile;
}
export const sample={id:'research',name:'自定义研究',style:'填写策略风格',note:'填写方法及依据',days:[
  {day:'2026-12-25',label:'仅观察',cap:0,reason:'填写该日的择时条件',rows:[]}
],rowExample:{code:'六位代码',name:'证券名称',group:'方向',mode:'观察',reason:'将真实记录填入 rows 数组',size:0}};
