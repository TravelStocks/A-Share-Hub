import {builtIn,desc,isDay,readProfile,sample} from './model.mjs';
import {MoonStore,cn} from './source.mjs';
import * as view from './views.mjs?v=2';
import {partners,reserved,syncPartners} from './partners.mjs';
import {watchQuotes} from './quotes.mjs';
import {verifyDay} from './outcomes.mjs?v=2';

const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)],esc=view.esc;
const moon=new MoonStore(),storageKey='travelstocks:masters:v1';
const dialog=$('#dialog');
const params=new URL(location.href).searchParams;
const readLocal=()=>{try{return JSON.parse(localStorage.getItem(storageKey))||[]}catch{return []}};
let inputs=[],profiles=[builtIn,...partners],noticeTimer,official=[];
async function loadCatalog(){
  try {
    const files=await fetch('./catalog.json',{cache:'no-cache',signal:AbortSignal.timeout(5000)}).then(r=>r.json());
    if(!Array.isArray(files)||!files.length)return;
    const updated=files.map(raw=>readProfile(raw,cn().day,'研究归档'));
    if(new Set(updated.map(p=>p.id)).size!==updated.length)throw Error();
    official=updated;
    applyProfiles(inputs.filter(raw=>!official.some(p=>p.id===raw.id||p.name===raw.name)),false);
    if(ready)update();
  }catch{note('扩展策略目录暂不可用')}
}
function note(message){
  $('#toast').textContent=message;clearTimeout(noticeTimer);
  noticeTimer=setTimeout(()=>$('#toast').textContent='',3600);
}
function applyProfiles(files,persist){
  const list=[...official,...files.map(raw=>readProfile(raw,cn().day))];
  if(list.some(reserved))throw Error("请勿使用已接入策略的名称或编号");
  if(files.length>12||new Set(list.map(p=>p.id)).size!==list.length||new Set(list.map(p=>p.name)).size!==list.length)
    throw Error('请使用不同的策略名称和编号，本机最多导入 12 套');
  if(persist)localStorage.setItem(storageKey,JSON.stringify(files));
  inputs=files;profiles=[builtIn,...partners,...list];
}
try{applyProfiles(readLocal(),false)}catch{note('本机资料读取失败，保留内置模型')}
let profile=partners.find(p=>p.id===params.get('strategy'))||builtIn,tab=['compare','review','library'].includes(params.get('view'))?params.get('view'):'desk',day=isDay(params.get('date'))?params.get('date'):'',pinned=!!day;
let mode='',filter='all',query='',selected='',onlyPlans=false,pair=false;
let busy=false,renderToken=0,nextAt=0,ready=false,readError='',lastLive='';
const dates=p=>p===builtIn?moon.dates:desc([...p.days.keys()]);
const read=(p,date)=>p===builtIn?moon.read(date):p.days.get(date);
const allDays=()=>desc(profiles.flatMap(dates));
const chosenDays=()=>tab==='compare'&&profiles.length>1&&!pair?allDays():dates(profile);
const status=d=>!d?'无记录':d.live?'盘中监测':d.temporary?'收盘待归档':d.key!=='moon'?d.phase:d.archive?'收盘归档':d.phase;
function chooseDate(){
  const list=chosenDays();
  if(!pinned||!day)day=list[0]||'';
}
function recent(days,limit=6){
  const i=days.indexOf(day);
  if(i<0)return days.slice(0,limit);
  return days.slice(Math.max(0,i-limit+1),Math.max(i+1,limit));
}
function resetList(){query='';selected='';filter='all';mode=''}
function setDate(value){
  pinned=!!value;day=value||'';resetList();
  if(!pinned)nextAt=0;
  update();
}
function switchTo(p,date,code){
  profile=p;tab='desk';pinned=!!date;day=date||'';resetList();selected=code||'';
  update();window.scrollTo(0,0);
}
function openModal(body){
  dialog.innerHTML='<button class="close simple" aria-label="关闭">×</button>'+body;
  dialog.querySelector('.close').onclick=()=>dialog.close();
  dialog.showModal();
}
dialog.onclick=e=>{if(e.target===dialog&&e.clientX<dialog.getBoundingClientRect().left)dialog.close()};
function statusHeader(d){
  if(window===top){
    const u=new URL(location.href);
    if(partners.includes(profile))u.searchParams.set('strategy',profile.id);else u.searchParams.delete('strategy');
    if(pinned&&day)u.searchParams.set('date',day);else u.searchParams.delete('date');
    if(tab==='desk')u.searchParams.delete('view');else u.searchParams.set('view',tab);
    if(u.href!==location.href)history.replaceState(null,'',u);
  }else{
    parent.postMessage({type:'masters:date',day:pinned?day:'',strategy:partners.includes(profile)?profile.id:''},location.origin);
  }
  const list=chosenDays(),ix=list.indexOf(day);
  $('#state').textContent=tab==='library'?profiles.length+' 套策略':status(d);
  $('#state').classList.toggle('live',!!d?.live);
  const stamp=d?.stamp?d.stamp.slice(0,2)+':'+d.stamp.slice(2)+' 北京时间':'';
  const stampText=tab==='compare'&&!pair?'按同一基准日对照，另列预案适用日':d?.target?d.day.slice(5)+' 收盘 → '+d.target+' 预案'+(d.target<cn().day?' · 历史只读':d.target===cn().day?' · 今日适用':' · 尚未到期'):[pinned?'日期已固定':'',stamp,d?.live?'约 30 秒轮询':d?.archive&&!pinned?'按交易日查看模型决策':''].filter(Boolean).join(' · ');
  $('#sub').textContent=tab==='library'?'按策略查阅逻辑、数据来源与可用记录':'已接入 '+profiles.length+' 套策略'+(stampText?'　/　'+stampText:'');
  $('#day').innerHTML=(!list.includes(day)&&day?'<option selected>'+day+'</option>':'')+list.map(k=>'<option '+(k===day?'selected':'')+'>'+k+'</option>').join('');
  $('#prev').disabled=ix<0||ix>=list.length-1;
  $('#next').disabled=ix<=0;
  $('#latest').classList.toggle('following',!pinned);
  $('.toolbar').hidden=tab==='library';
  $('#refresh').disabled=busy;
  $('#export').disabled=!d&&tab!=='compare';
  $('#export').title=tab==='compare'?'导出同日各策略或相邻两期记录':'导出所选日期的完整观察名单';
  all('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tab===tab));
  const showSwitch=profiles.length>1&&tab!=='library'&&(tab!=='compare'||pair);
  $('#switcher').innerHTML=showSwitch?'<select aria-label="选择策略" id="master">'+profiles.map(p=>'<option value="'+p.id+'" '+(p===profile?'selected':'')+'>'+esc(p.name)+'</option>').join('')+'</select>':
      tab==='library'?'':'<button class="simple link" data-do="library">'+(profiles.length===1?'管理策略':'已接入 '+profiles.length+' 套')+' ↗</button>';
  if(showSwitch)$('#master').onchange=e=>{profile=profiles.find(p=>p.id===e.target.value);resetList();if(!dates(profile).includes(day))pinned=false;update()};
  const messages=[readError||moon.error,...partners.map(p=>p.notice)];
  if(d?.target&&d.target<cn().day&&tab==='desk'&&dates(profile)[0]===d.day)messages.push('原站最新预案适用日已过，等待后续发布。');
  if(tab!=='library'&&profile===builtIn&&d?.warnings.length)messages.push(...d.warnings);
  if(tab!=='library'&&d&&d.phase==='行情延迟')messages.push('行情时标过期，已停止分配模拟仓位');
  if(tab!=='library'&&moon.missing.size)messages.push('部分交易日归档缺失，缺失值不按零仓统计。');
  const feedback=$('#feedback');
  feedback.textContent=messages.filter(Boolean).join('　·　');feedback.hidden=!feedback.textContent;
}
function refreshList(d){
  if(!$('#stocks')||!d)return;
  const list=d.rows.filter(q=>(!mode||(q.variants||[q]).some(v=>v.mode===mode))&&(filter==='all'||q.plan===(filter==='plan'))
    &&[q.name,q.code,q.group].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
  const q=list.find(q=>q.code===selected)||list[0];
  selected=q?.code||'';
  all('[data-filter]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.filter===filter));
  $('#resultCount').textContent=(mode||query)?'匹配 '+list.length+' 只':'';
  $('#stocks').innerHTML=view.stockList(d,list,selected);
  $('#detail').innerHTML=view.inspector(q,d);
}
let priorPrices=null;
async function check(d,next){
  if((d.key==='moon'||d.key==='laiqu')&&next){
    const cache=await (priorPrices??=fetch('./prices.json?v=2').then(r=>r.json()).catch(()=>({})));
    const saved=cache[d.day];
    if(saved?.next===next&&d.rows.every(q=>saved.prices[q.code]?.[0]===q.close)){
      return d.rows.map(q=>{
        const [from,low,high,close]=saved.prices[q.code],symbol=(q.code[0]==='6'?'sh':'sz')+q.code;
        return {code:q.code,low,high,close,change:100*(close/from-1),overlap:(q.variants||[q]).some(v=>low<=v.hi&&high>=v.lo),
          url:'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param='+symbol+',day,'+d.day+','+next+',3,'};
      });
    }
  }
  const verified=await verifyDay(d.day,next,d.rows);
  return verified.map((r,i)=>r.overlap==null||!d.rows[i].variants?r:{...r,overlap:d.rows[i].variants.some(v=>r.low<=v.hi&&r.high>=v.lo)});
}
function draw(){
  const d=read(profile,day),root=$('#surface'),token=++renderToken;
  const focus=document.activeElement?.id==='query',pos=focus?$('#query').selectionStart:0;
  statusHeader(d);
  const history=recent(dates(profile)).map(k=>read(profile,k)).filter(Boolean);
  if(tab==='library'){root.innerHTML=view.library(profiles,dates);return}
  if(tab==='compare'){
    root.innerHTML=view.comparison(profiles,profile,day,dates(profile)[dates(profile).indexOf(day)+1],read,onlyPlans,pair);
    $('#onlyPlans').onchange=e=>{onlyPlans=e.target.checked;draw()};return;
  }
  if(!d){root.innerHTML=view.lineup(profiles,profile,day,read)+view.noDay(profile,day||'暂无数据');return}
  if(tab==='review'){
    root.innerHTML=view.review(profile,history,day);
    const next=dates(profile)[dates(profile).indexOf(day)-1];
    const now=cn();
    const verifiedNext=d.target?(d.target<now.day||d.target===now.day&&now.hm>='1500'?d.target:null):
      next&&read(profile,next)?.archive&&!read(profile,next)?.temporary?next:null;
    $('#audit').innerHTML=view.audit(d,verifiedNext,null);
    if(verifiedNext&&d.archive&&d.rows.length)check(d,verifiedNext).then(results=>{
      if(token===renderToken)$('#audit').innerHTML=view.audit(d,verifiedNext,results);
    }).catch(()=>{if(token===renderToken)$('#audit').textContent='暂时无法核验次日行情。'});
    return;
  }
  if(!d.rows.some(q=>(q.variants||[q]).some(v=>v.mode===mode)))mode='';
  root.innerHTML=view.lineup(profiles,profile,day,read)+view.daily(profile,d,history.slice().reverse(),mode);
  $('#query').value=query;
  if(focus){$('#query').focus({preventScroll:true});$('#query').setSelectionRange(pos,pos)}
  $('#query').oninput=e=>{query=e.target.value;refreshList(d)};
  $('#mode').onchange=e=>{mode=e.target.value;refreshList(d)};
  refreshList(d);
}
async function update(){
  chooseDate();
  const at=day;
  if(moon.dates.includes(at)){
    if(!moon.read(at))$('#surface').innerHTML='<section class="panel empty">正在读取 '+at+' 的归档…</section>';
    const targets=recent(moon.dates);
    const i=moon.dates.indexOf(at);
    await Promise.all([...targets,moon.dates[i+1],moon.dates[i-1]].map(k=>moon.load(k)));
  }
  if(at===day)draw();
}
async function sync(force=false){
 if(busy)return;
 busy=true;readError='';$('#refresh').disabled=true;
 try{
   const updatePlans=syncPartners(cn().day,force).then(async()=>{
     if(!ready&&partners.includes(profile)&&profile.days.size)await update();
     const records=partners.flatMap(p=>[...p.days.values()]).filter(r=>r.target===cn().day);
     const quotes=await watchQuotes(records);
     for(const r of records)for(const q of r.rows)q.quote=quotes.get(q.code);
   });
   const [origin,plans]=await Promise.allSettled([moon.refresh(force),updatePlans]);
   if(plans.status==='rejected')note('盘后预案同步暂不可用');
   if(origin.status==='rejected')throw origin.reason;
 }catch{readError='乌江望月的行情暂不可用，已暂停该策略的实时判断。';moon.current=null}
 finally{
   busy=false;ready=true;nextAt=Date.now()+(cn().poll?30000:240000);$('#refresh').disabled=false;
   await update();
 }
}
function download(name,data,type){
 const url=URL.createObjectURL(new Blob([data],{type})),a=document.createElement('a');
 a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
}
function csv(){
 const src=tab==='compare'?(profiles.length>1&&!pair?profiles.map(p=>[p,day]):[[profile,day],[profile,dates(profile)[dates(profile).indexOf(day)+1]]]):[[profile,day]];
 const rows=[['策略','数据类型','基准日','预案日','时标','择时','仓位口径','上限','择时依据','证券代码','名称','方向','评分','模式','条件计划','单票独立模拟比例%','本轮新增股数','观察下沿','观察上沿','失效价','减仓参考','退出参考或120日高点','决策依据','测算口径']];
 for(const [p,key] of src){
  const d=read(p,key);
  if(!d){if(key)rows.push([p.name,'无该日记录',key]);continue}
  const prefix=[p.name,status(d),d.day,d.target,d.stamp,d.label,d.capLabel||'总仓上限',d.capDisplay||d.cap+'%',d.reason];
  if(!d.rows.length)rows.push(prefix);
  for(const q of d.rows.flatMap(r=>r.variants||[r]))rows.push([...prefix,q.code,q.name,q.group,q.score,q.mode,q.plan?'是':'否',q.size,q.actual,q.lo,q.hi,q.stop,q.sell1,q.sell2,q.reason+' '+q.detail.join(''),d.key==='laiqu'?'10万空仓，按区间下沿和最低市场分试算，未确认':d.key==='bibabu'?'原站观察清单，待人工确认':'研究模拟']);
 }
 const field=x=>{
    const value=String(x??'');
    const risky=typeof x==='string'&&(/^\s*[=+@-]/.test(x)||/^0\d{5}$/.test(x));
    return '"'+(risky?"'":'')+value.replaceAll('"','""')+'"';
 };
 download('高手策略研究-'+day+'.csv','\ufeff'+rows.map(r=>r.map(field).join(',')).join('\r\n'),'text/csv;charset=utf-8');
}
$('#prev').onclick=()=>setDate(chosenDays()[chosenDays().indexOf(day)+1]);
$('#next').onclick=()=>setDate(chosenDays()[chosenDays().indexOf(day)-1]);
$('#latest').onclick=()=>{setDate('');sync(true)};
$('#day').onchange=e=>setDate(e.target.value);
$('#refresh').onclick=()=>sync(true);
$('#export').onclick=csv;
$('#import').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;
 try{
   if(file.size>1024*1024)throw Error('每份本机资料上限 1 MB');
   const data=JSON.parse((await file.text()).replace(/^\ufeff/,''));
   applyProfiles([...inputs,data],true);
   profile=profiles.at(-1);day=dates(profile)[0];pinned=true;tab='compare';pair=false;resetList();update();
   note('已导入 '+profile.name+'，仅保存在本机');
 }catch(e){note(e instanceof SyntaxError?'无法解析 JSON 文件':e.message)}
};
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||b.disabled)return;
 const a=b.dataset;
 if(a.tab){tab=a.tab;if(tab==='compare'&&!pair&&partners.includes(profile)&&profile.days.has(day)&&day!==allDays()[0])pinned=true;update();return}
 if(a.same){
   const p=profiles.find(p=>p.id===a.same);
   switchTo(p,!pinned&&dates(p)[0]===day?'':day);return
 }
 if(a.profile){switchTo(profiles.find(p=>p.id===a.profile));return}
 if(a.jump){const [id,k,code]=a.jump.split('|');switchTo(profiles.find(p=>p.id===id),k,code);return}
 if(a.day){setDate(a.day);return}
 if(a.filter){filter=a.filter;refreshList(read(profile,day));return}
 if(a.stock){
   selected=a.stock;refreshList(read(profile,day));
   if(matchMedia('(max-width: 900px)').matches)$('#detail').scrollIntoView({block:'start'});
   return;
 }
 const cmd=a.do;
 if(!cmd)return;
 if(cmd==='why')openModal(view.why(profile,read(profile,day)));
 if(cmd==='back')$('.stocks').scrollIntoView({block:'start'});
 if(cmd==='recent'){setDate('');sync(true)}
 if(cmd==='import')$('#import').click();
 if(cmd==='sample')download('策略格式样例.json',JSON.stringify(sample,null,2),'application/json');
 if(cmd==='library'||cmd==='review'){tab=cmd;update()}
 if(cmd==='pair'){pair=!pair;update()}
 if(cmd.startsWith('remove:')){
   const id=cmd.slice(7),target=profiles.find(p=>p.id===id);
   if(target&&target.kind==='本机导入'&&confirm('从本机移除「'+target.name+'」的导入记录？')){
     applyProfiles(inputs.filter(x=>x.id!==id),true);profile=builtIn;pinned=false;resetList();update();
   }
 }
});
function tick(){
 if(!ready||document.hidden)return;
 const activeDate=moon.current?.day===day;
 for(const p of partners){
   for(const d of p.days.values()){
     let clear=false;
     for(const q of d.rows)if(q.quote&&(!cn().poll||d.target!==cn().day||
       Date.now()-Date.parse(d.target+'T'+q.quote.time+'+08:00')>150000)){
       delete q.quote;clear=true;
     }
     if(clear&&p===profile&&d.day===day&&tab==='desk')refreshList(d);
   }
 }
 if(activeDate&&tab!=='library'){
   const d=moon.live;
   const tag=JSON.stringify([d?.phase,d?.rows.map(q=>[q.actual,q.reason])]);
   if(tag!==lastLive){lastLive=tag;draw()}
 }
 if(!busy&&Date.now()>nextAt&&(!pinned||activeDate||day===cn().day||partners.some(p=>p.days.get(day)?.target===cn().day))&&tab!=='library')sync();
}
document.addEventListener('visibilitychange',tick);
setInterval(tick,3000);
loadCatalog();
sync(true);
