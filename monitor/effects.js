(() => {
 'use strict';
 const $=id=>document.getElementById(id);
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const num=Number.isFinite;
 const fixed=(v,p=2)=>num(v)?v.toFixed(p):'—';
 const sign=v=>num(v)?(v>0?'+':'')+fixed(v):'—';
 const pct=v=>num(v)?sign(v)+'%':'—';
 const ratio=(a,b)=>b&&num(a)?(100*a/b).toFixed(1)+'%':'—';
 const tone=v=>v>0?'up':v<0?'down':'';
 const c=v=>'<b class="'+tone(v)+'">'+pct(v)+'</b>';
 const hm=t=>t?t.slice(0,2)+':'+t.slice(2,4):'—';
 const risk=s=>s.deep&&s.faded?'深跌回落':s.faded?'冲高回落':s.deep?'跌幅 ≥5%':s.ceiling?'涨停':s.red?'上涨':s.green?'下跌':'平盘';
 const label={gain:'赚钱效应',loss:'亏钱效应',switch:'资金切换'};
 const paths={gain:'M3 17l6-6 4 4L21 6m-7 0h7v7',loss:'M3 7l6 6 4-4 8 9m-7 0h7v-7',switch:'M3 6h3c6 0 6 12 12 12h3m-4-4 4 4-4 4M3 18h3c3 0 4-3 5-5m3-5c2-2 3-2 5-2h2m-4-4 4 4-4 4'};
 const bar=$('impact'),dlg=$('analysis'),body=$('analysisBody');
 let current=null,seq=0,bundle=null,sample=null,rotation=null,open='gain',kind='up',filter='',sort='pct',order=-1;
 let interval=15,threshold=5000000,side='both',problem='',linkSector;
 try{
  const saved=JSON.parse(localStorage.getItem('hub:rotation-v1'));
  if([5,15,30].includes(saved?.interval))interval=saved.interval;
  if([0,5000000,10000000,50000000].includes(saved?.threshold))threshold=saved.threshold;
 }catch{}
 const icons=Object.keys(label);
 function icon(k){
   return '<i><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[k]+'"/></svg></i>';
 }
 bar.innerHTML=icons.map(k=>'<button class="lens '+k+'" data-lens="'+k+'" aria-haspopup="dialog"><span class="lensTitle">'+icon(k)+label[k]+'</span><span class="lensValue" id="'+k+'Metric"></span><i class="arrow"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></i></button>').join('');
 $('analysisTabs').innerHTML=icons.map(k=>'<button data-lens="'+k+'">'+icon(k)+label[k]+'</button>').join('');
 function mini(a,b){return '<span>'+a+'</span><span>'+b+'</span>'}
 function compact(){
   if(!current)return;
   const s=sample?.up,r=sample?.all,b=sample?.broken;
   const absent=sample||problem?'暂缺同日样本':'核对中…';
   $('gainMetric').innerHTML=s?.n?mini('昨涨停 '+c(s.avg),'红盘 <b>'+s.red+'/'+s.n+'</b>'):'<span>'+absent+'</span>';
   $('lossMetric').innerHTML=r?.n?mini('昨炸板 '+c(b.avg),'跌幅 ≥5% <b class="down">'+r.deep+'/'+r.n+'</b>'):'<span>'+absent+'</span>';
   const t=rotation;
   $('switchMetric').innerHTML=t?.covered?mini('转入 <b class="up">'+t.into.length+'</b>　转出 <b class="down">'+t.out.length+'</b>',interval+' 分 · '+(threshold?threshold/1e4+'万':'不限额')):'<span>'+interval+' 分 · 等待可比区间</span>';
   bar.querySelector('.gain').title='昨日涨停股等权平均涨跌幅、今日上涨家数 / 有报价的昨日涨停股';
   bar.querySelector('.loss').title='昨日炸板未回封股等权平均涨跌幅、昨日全部触板股中跌幅至少 5% 的家数 / 可比数';
   bar.querySelector('.switch').title='相邻两个 '+interval+' 分钟内由净流出转为净流入及反向切换的板块数';
 }
 function tabs(attr,options,selected){
   return '<div class="impactChoices">'+options.map(([v,name])=>'<button data-'+attr+'="'+v+'" aria-pressed="'+(selected===v)+'">'+name+'</button>').join('')+'</div>';
 }
 function cells(items){
   return '<div class="summary">'+items.map(([title,value,extra])=>'<div><span>'+title+'</span><strong>'+value+'</strong><small>'+extra+'</small></div>').join('')+'</div>';
 }
 function head(column,name){
  return '<button data-field="'+column+'">'+name+(column===sort?(order>0?' ↑':' ↓'):'')+'</button>';
 }
 function empty(s){return '<div class="impactEmpty">'+esc(s)+'</div>'}
 function renderStocks(){
   if(!sample)return empty(problem||'正在核对上一交易日名单和今日报价…');
   const g=sample[kind],up=sample.up,broken=sample.broken,all=sample.all;
   const list=g.rows.filter(x=>!filter||x[filter]);
   const signOrder=(x,y)=>typeof x==='string'?x.localeCompare(y,'zh'):x-y;
   list.sort((a,b)=>a[sort]==null||b[sort]==null?Number(a[sort]==null)-Number(b[sort]==null):
      order*signOrder(a[sort],b[sort])||a.code.localeCompare(b.code));
   const size=v=>v.total==null?(v.n?v.n+' 家可比':'暂缺'):v.n+'/'+v.total;
   const chance=[
    ['昨涨停平均',c(up.avg),'样本 '+size(up)],
    ['红盘占比',ratio(up.red,up.n),up.n?up.red+' 涨 · '+up.flat+' 平 · '+up.green+' 跌':'样本不足'],
    ['今日再封涨停',up.n?up.ceiling+' 家':'—','连板率 '+ratio(up.ceiling,up.n)],
    ['昨炸板平均',c(broken.avg),broken.n?'红盘 '+broken.red+'/'+broken.n:'暂无可比报价']];
   const pain=[
    ['昨炸板平均',c(broken.avg),'样本 '+size(broken)],
    ['触板股跌幅 ≥5%',all.n?all.deep+' 家':'—','占昨日触板 '+ratio(all.deep,all.n)],
    ['冲高回落',all.faded==null?'—':all.faded+' 家','峰值可比 '+all.highs+' 家'],
    ['今日跌停',all.floor==null||!all.n?'—':all.floor+' 家','昨日触板 '+size(all)]];
   const cat=tabs('cohort',[['all','全部触板'],['up','昨涨停'],['broken','昨炸板']],kind);
   const flags=tabs('flag',open==='gain'?[['','全部'],['red','上涨'],['ceiling','再封涨停'],['green','下跌']]:
      [['','全部'],['deep','跌幅 ≥5%'],['faded','冲高回落'],['floor','跌停']],filter);
   const rows=list.map(s=>{
     const mark=s.floor?'跌停':s.ceiling?'涨停':risk(s);
     const status=s.kind==='broken'?'炸板':s.boards>=2?s.boards+' 板':'首板';
     return '<div class="impactRow quoteRow"><span title="'+esc(s.name)+'"><b>'+esc(s.name)+'</b><small>'+esc(s.code)+' · '+esc(status)+'</small><small class="phoneGroup">'+esc(s.group||'—')+'</small></span>'+
     '<span class="priorGroup" title="'+esc(s.group)+'">'+esc(s.group||'—')+'</span>'+
     '<span>'+c(s.pct)+'</span><span class="priorPeak">'+pct(s.peak)+'</span>'+
     '<span class="'+(s.retreat>=5?'down':'')+'">'+(num(s.retreat)?fixed(s.retreat)+'%':'—')+'</span>'+
     '<span class="priorState">'+mark+'</span></div>';
   }).join('');
   const denominator=(g.total==null&&g.n?g.n+' 家可比，名单不全':g.total==null?'名单暂缺':g.n+' / '+g.total+' 可比');
   const sub=problem||(all.total==null?(broken.total==null?'昨日炸板名单暂缺':'昨日涨停名单暂缺')+'，仅统计可核实样本。':g.total==null?'尚无可核实的上一交易日名单，缺失数据未按零计入。':
     g.n!==g.total?'未取得同日有效报价的个股不计入均值和占比。':'');
   const source=bundle.live?'盘中峰值取腾讯行情当日最高价。':'收盘档案以分钟最高价为峰值，仅有日线时回撤留空。';
   return cells(open==='gain'?chance:pain)+'<div class="impactControls">'+cat+flags+'</div>'+
    '<div class="samples">'+esc(bundle.prevDay)+' 名单 · '+denominator+'　筛选后 '+list.length+' 家</div>'+
    '<div class="impactHead quoteRow">'+head('name','个股')+'<span class="priorGroup">昨日概念</span>'+head('pct','涨幅')+'<span class="priorPeak">'+head('peak','峰值涨幅')+'</span>'+head('retreat','回撤')+'<span class="priorState">状态</span></div>'+
    '<div class="impactList">'+(rows||empty(g.total==null?'当前交易日没有该组名单':'没有符合条件的个股'))+'</div>'+
    '<p class="explain">'+(sub?'<strong>'+esc(sub)+'</strong> ':'')+
    '昨日触板含涨停及炸板未回封股，剔除 ST。涨跌幅按昨收等权计算。冲高回落指一度高于昨收，现价较峰值回落至少 5%。'+source+'</p>';
 }
 function yuan(value){
   if(!num(value))return '—';
   return '<b class="'+tone(value)+'">'+(value>0?'+':'−')+(Math.abs(value)>=1e8?fixed(Math.abs(value)/1e8)+'亿':fixed(Math.abs(value)/1e4,Math.abs(value)<100000?2:0)+'万')+'</b>';
 }
 function renderSwitch(){
   const r=rotation;
   const intervals=tabs('duration',[[5,'5 分'],[15,'15 分'],[30,'30 分']],interval);
   const thresholdOptions=tabs('limit',[[0,'不限额'],[5000000,'500 万'],[10000000,'1000 万'],[50000000,'5000 万']],threshold);
   const controls='<div class="impactControls">'+intervals+thresholdOptions+'</div>';
   if(!r?.times.length)return controls+empty('需要至少 '+2*interval+' 个连续交易分钟，可切换更短周期。');
   const [t0,t1,t2]=r.times.map(hm);
   const into=r.into[0],out=r.out[0];
   const summary=cells([
    ['转为净流入',r.covered?'<b class="up">'+r.into.length+' 个</b>':'—',into?'变化最大 '+esc(into.name):'暂无匹配'],
    ['转为净流出',r.covered?'<b class="down">'+r.out.length+' 个</b>':'—',out?'变化最大 '+esc(out.name):'暂无匹配'],
    ['前一段',t0+' – '+t1,'可比 '+r.covered+' / '+r.total],
    ['后一段',t1+' – '+t2,current.stamp==='1500'?'包含收盘竞价':'按交易分钟计算']
   ]);
   const list=side==='both'?r.entries:side==='in'?r.into:r.out;
   const rows=list.map(s=>
    '<button class="impactRow switchRow" data-jump="'+esc(s.id)+'" title="查看'+esc(s.name)+'的题材联动">'+
    '<span><b>'+esc(s.name)+'</b><small class="'+(s.inflow?'up':'down')+'">'+(s.inflow?'转入':'转出')+'</small></span>'+
    '<span>'+yuan(s.a)+'</span><span>'+yuan(s.b)+'</span><span>'+yuan(s.change)+'</span></button>').join('');
   return controls+summary+'<div class="impactControls">'+tabs('side',[['both','全部'],['in','转入'],['out','转出']],side)+
    '<span class="samples">按变化幅度排序 · 点击板块看联动</span></div>'+
    '<div class="impactHead switchRow"><span>板块</span><span>前段净额</span><span>后段净额</span><span>变化额</span></div>'+
    '<div class="impactList">'+(rows||empty(r.covered?'当前条件下没有板块转向':'缺少同日可比的板块分时'))+'</div>'+
    '<p class="explain">两个相邻时段的主力净额方向相反，且两段绝对值都达到所选门槛。变化额为后段减前段。跳过午休，净额为零或缺失时不判转向。不同板块可有重合，不能据此追踪同一笔资金。</p>';
 }
 function draw(keep=false){
   compact();
   if(!dlg.open)return;
   const scroll=keep?body.querySelector('.impactList')?.scrollTop:0;
   const focus=keep&&body.contains(document.activeElement)?document.activeElement.dataset:{};
   $('analysisTabs').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.lens===open));
   $('impactStamp').textContent=current.day+' '+hm(open==='switch'?current.stamp:bundle?.stamp||current.stamp);
   body.innerHTML=open==='switch'?renderSwitch():renderStocks();
   if(scroll&&body.querySelector('.impactList'))body.querySelector('.impactList').scrollTop=scroll;
   if(keep)for(const k of ['flag','cohort','limit','side','duration','field']){
     if(focus[k]!=null)body.querySelector('[data-'+k+'="'+focus[k]+'"]')?.focus({preventScroll:true});
   }
 }
 function choose(k){
   open=k;kind=k==='gain'?'up':'all';sort='pct';order=k==='gain'?-1:1;filter='';side='both';
   if(!dlg.open)dlg.showModal();
   draw();
 }
 function rotationData(){
   rotation=ImpactModel.switches(current.sectors,current.stamp,interval,threshold);
 }
 function click(e){
   const b=e.target.closest('button');
   if(!b||!current)return;
   const t=b.dataset;
   if(t.lens){choose(t.lens);return}
   if(t.cohort){kind=t.cohort;filter=''}
   if(t.flag!==undefined)filter=t.flag;
   if(t.field){order=sort===t.field?-order:t.field==='name'?1:-1;sort=t.field}
   if(t.duration||t.limit!==undefined){
    if(t.duration)interval=+t.duration;
    else threshold=+t.limit;
    try{localStorage.setItem('hub:rotation-v1',JSON.stringify({threshold,interval}))}catch{}
    rotationData();
   }
   if(t.side)side=t.side;
   if(t.jump){dlg.close();linkSector(t.jump);return}
   draw();
 }
 bar.addEventListener('click',click);
 dlg.addEventListener('click',e=>{if(e.target===dlg||e.target.closest('#impactClose'))dlg.close();else click(e)});
 function reset(){
   seq++;current=null;bundle=sample=rotation=null;problem='';
   bar.hidden=true;if(dlg.open)dlg.close();
 }
 function flows(d){
   if(current!==d)return;
   rotationData();if(open==='switch')draw(true);else compact();
 }
 async function update(d,readClose,jump,flowReady){
   if(current?.day!==d.day)reset();
   const token=++seq;
   current=d;linkSector=jump;bar.hidden=false;rotationData();draw(true);
   const flow=ImpactFeed.restoreFlow(d).then(changed=>{if(changed&&seq===token){flows(d);flowReady()}}).catch(()=>{});
   try{
     const result=await ImpactFeed.load(d,readClose);
     if(seq!==token)return;
     if(result.day!==d.day||result.prevDay>=d.day)throw Error('样本日期不匹配');
     sample=ImpactModel.sample(result,d);bundle=result;problem='';
   }catch(error){
     if(seq!==token)return;
     sample=bundle=null;problem=error.message==='等待同日有效报价'?error.message:'上一交易日的可比报价暂不可用';
   }
   window.PulseUI?.updateSample(d,sample,bundle);
   draw(true);await flow;
 }
 function at(snap,data,group,jump){
   seq++;current=snap;linkSector=jump;bar.hidden=false;
   bundle=data;sample=group;problem=data?'':'该时刻缺少上一交易日样本';
   rotationData();draw(true);
 }
 window.HubEffects={update,reset,flows,at};
})();
