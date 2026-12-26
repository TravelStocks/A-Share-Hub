// Intraday comparisons use the same observation time for every trading day.
// History is indexed from 09:30, the live market feed includes 15 auction slots.
(() => {
  'use strict';
  const node=typeof module==='object'&&module.exports;
  const cycle=node?require('./cycle.js'):window.MarketCycle;
  const {times,validDay,alignTrend,marketFields}=cycle;
  const valid=Number.isFinite;
  const metrics=[
    ['DPLN','两市成交','亿',0],['ZHULI','主力净额','亿',2],
    ['ZTBX','昨涨停溢价','%',2],['ZT','涨停','家',0],['DT','跌停','家',0],
    ['ZBJS','未回封','家',0],['FB','封板率','%',2],
    ['SZ','上涨','家',0],['XD','下跌','家',0],['breadth','上涨占比','%',2]
  ].map(([key,label,unit,digits])=>({key,label,unit,digits}));
  const state=new WeakMap();
  const diff=(a,b)=>valid(a)&&valid(b)?a-b:null;
  const mean=xs=>xs.length?xs.reduce((sum,v)=>sum+v,0)/xs.length:null;

  function value(row,key,i){
    if(i<0)return null;
    const x=row?.[key]?.[i];
    if(key==='ZHULI')return valid(x)?x/1e4:null;
    if(key==='DPLN')return valid(x)&&x>=0?x:null;
    if(key==='ZTBX')return valid(x)&&row.ZTN?.[i]>0?x:null;
    if(key==='FB'||key==='breadth'){
      const a=value(row,key==='FB'?'ZT':'SZ',i);
      const b=value(row,key==='FB'?'ZBJS':'XD',i);
      return valid(a)&&valid(b)&&a+b>0?100*a/(a+b):null;
    }
    return Number.isSafeInteger(x)&&x>=0?x:null;
  }

  function inputs({d,group,history={},prevDay}){
    const day=d?.day,index=validDay(day)?times.indexOf(d.stamp):-1;
    const dated=index<0?[]:Object.keys(history||{}).filter(k=>validDay(k)&&k<day).sort();
    const prev=index<0?null:prevDay==null?dated.at(-1)??null:validDay(prevDay)&&prevDay<day?prevDay:null;
    // Leave a hole for a missing previous session. Do not relabel an older
    // observation as yesterday, or extend a five-day window to replace it.
    const days=prev?[...dated.filter(k=>k<prev).slice(-19),prev]:[];
    const today={};
    for(const key of marketFields){
      const series=d?.trend?.[key];
      const raw=d?.replay?series:alignTrend(key,series);
      today[key]=Array.isArray(raw)?raw.slice(15,16+index):[];
    }
    for(const key of ['ZTBX','ZTN']){
      const saved=history?.[day]?.[key];
      today[key]=Array.isArray(saved)?saved.slice(0,index+1):[];
    }
    const g=group?.up;
    if(index>=0&&g){
      const n=g.n??g.rows?.length;
      today.ZTBX[index]=valid(g.avg)&&n>0?g.avg:null;
      today.ZTN[index]=n||0;
    }
    return {index,day,prev,days,today,yesterday:history?.[prev]};
  }

  function model(ctx,selected='DPLN'){
    const {index,day,prev,days,today,yesterday}=inputs(ctx);
    const rows=metrics.map(spec=>{
      const {key}=spec,now=value(today,key,index),prior=value(yesterday,key,index);
      const points=days.map(day=>value(ctx.history?.[day],key,index));
      const recent=points.slice(-5).filter(valid),all=points.filter(valid);
      return {...spec,now,prior,delta:diff(now,prior),avg5:mean(recent),n5:recent.length,avg20:mean(all),n20:all.length};
    });
    const active=rows.find(r=>r.key===selected)??rows[0];
    const line=row=>times.map((_,i)=>i<=index?value(row,active.key,i):null);
    const lines=[
      {name:'当日',c:'blue',v:line(today)},
      {name:'昨日',c:'gold',v:line(yesterday)}
    ];
    return {index,day,prev,days,rows,active,lines,n:today.ZTN[index],priorN:yesterday?.ZTN?.[index]};
  }

  function summary(ctx){
    const {index,today,yesterday}=inputs(ctx);
    const delta=diff(value(today,'DPLN',index),value(yesterday,'DPLN',index));
    if(!valid(delta))return index<0?'待开盘':'暂无同期';
    return '较昨 '+(delta>0?'+':'')+delta.toFixed(0)+'亿';
  }
  function format(v,spec,change=false,average=false){
    if(!valid(v))return '—';
    const digits=average?Math.max(1,spec.digits):spec.digits;
    const rounded=Number(v.toFixed(digits));
    const signed=change||['ZHULI','ZTBX'].includes(spec.key);
    const text=rounded.toLocaleString('en-US',{minimumFractionDigits:digits,maximumFractionDigits:digits});
    return (signed&&rounded>0?'+':'')+text+(change&&spec.unit==='%'?' 个百分点':spec.unit);
  }
  const tone=v=>v>0?'up':v<0?'down':'dim';
  function render(el,ctx){
    const key=state.get(el)??'DPLN';
    const {index,day,prev,days,rows,active:a,lines,n,priorN}=model(ctx,key);
    if(index<0){
      el.innerHTML='<p class="deskNote">暂无可对照的交易分钟。开盘后从 09:30 开始记录。</p>';
      return;
    }
    const focus=el.contains(el.ownerDocument.activeElement)?el.ownerDocument.activeElement?.dataset?.compareMetric:null;
    const left=el.querySelector('.deskTable')?.scrollLeft||0;
    const time=times[index].slice(0,2)+':'+times[index].slice(2);
    const samples=count=>key==='ZTBX'&&count>0?' · '+count+' 家':'';
    const tile=(label,text,sub)=>'<div><span>'+label+'</span><b>'+text+'</b><small>'+sub+'</small></div>';
    function gap(v,baseline){
      const delta=diff(v,baseline);
      return valid(delta)?'<span class="'+tone(delta)+'">'+format(delta,a,true,true)+'</span>':'暂无可比';
    }
    function averageTile(period,avg,count){
      return tile('近 '+period+' 日均 · '+count+'/'+period+' 日',format(avg,a,false,true),
        (valid(avg)&&valid(a.now)?'较均值 ':'')+gap(a.now,avg));
    }
    const chips=rows.map(r=>'<button type="button" class="deskChip" data-compare-metric="'+r.key+
      '" aria-pressed="'+(key===r.key)+'">'+r.label+'</button>').join('');
    const body=rows.map(r=>'<tr'+(key===r.key?' style="background:var(--active)"':'')+'><th scope="row">'+r.label+'</th>'+
      '<td>'+format(r.now,r)+'</td><td>'+format(r.prior,r)+'</td><td class="'+tone(r.delta)+'">'+format(r.delta,r,true)+'</td>'+
      '<td>'+format(r.avg5,r,false,true)+'</td><td class="dim">'+r.n5+'/5</td>'+
      '<td>'+format(r.avg20,r,false,true)+'</td><td class="dim">'+r.n20+'/20</td></tr>').join('');
    el.innerHTML='<div class="deskBar" role="group" aria-label="选择对照指标">'+chips+'</div>'+
      '<div class="deskTiles">'+
      tile('当日 · '+time+samples(n),format(a.now,a),valid(a.delta)?'较昨 <span class="'+tone(a.delta)+'">'+format(a.delta,a,true)+'</span>':'暂无可比')+
      tile('昨日 · '+time+samples(priorN),format(a.prior,a),prev||'暂无前日档案')+
      averageTile(5,a.avg5,a.n5)+averageTile(20,a.avg20,a.n20)+'</div>'+
      '<div class="deskBar"><b>'+a.label+' · '+a.unit+'</b><span style="color:var(--blue)">━ 当日 '+day.slice(5)+'</span>'+
      '<span class="gold">━ 昨日 '+(prev?.slice(5)||'—')+'</span></div>'+
      '<div class="chart" id="compareTrend" style="height:210px;flex:none"></div>'+
      '<p class="deskNote">'+(days.length?'以 '+time+' 的记录对照，近 20 日窗口内有 '+days.length+
      ' 个交易日。':'暂无更早交易日档案。')+'均值只计有数据的交易日，缺失记为 —。两条线均截至选定分钟。</p>'+
      '<div class="deskTable"><table aria-label="各指标同分钟对照"><thead><tr><th>指标</th><th>当日</th><th>昨日</th><th>较昨</th>'+
      '<th>近 5 日均</th><th>样本</th><th>近 20 日均</th><th>样本</th></tr></thead><tbody>'+body+'</tbody></table></div>'+
      '<p class="deskNote">昨涨停溢价是上个交易日涨停且有可比价格的非 ST 股的平均涨跌幅。'+
      '封板率为涨停家数占涨停及未回封总数的比例，上涨占比只计涨跌家数。13:00 的累计成交额沿用 11:30 数值。</p>';
    el.querySelector('.deskTable').scrollLeft=left;
    for(const button of el.querySelectorAll('[data-compare-metric]')){
      button.onclick=()=>{
        state.set(el,button.dataset.compareMetric);
        render(el,ctx);
      };
      if(focus===button.dataset.compareMetric)button.focus({preventScroll:true});
    }
    ctx.plot('compareTrend',lines,'',a.digits,true);
  }
  const api={model,summary,render};
  if(node)module.exports=api;
  else window.DeskCompare=api;
})();
