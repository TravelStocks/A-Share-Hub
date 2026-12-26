import {number,pct,counts} from './model.mjs';
import {bi,lai} from './partners.mjs';

const safe=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const link=([title,url])=>'<a href="'+safe(url)+'" target="_blank" rel="noopener noreferrer">'+safe(title)+' ↗</a>';
const val=(title,n)=>'<div><small>'+safe(title)+'</small><strong>'+safe(n)+'</strong></div>';
const band=q=>number(q.lo)+' – '+number(q.hi);
export const capText=d=>d.capDisplay||d.cap+'%';
export const capName=d=>d.capLabel||'总仓上限';
export const planDate=d=>d.target?d.target.slice(5).replace('-','/')+' 预案':d.live?'盘中监测':'收盘观察';
export function planRules(p,d){
  return '<h2>'+p.name+' · '+d.target+' 预案</h2><p>依据 '+d.day+' 收盘数据</p>'+
    d.rules.map(([title,detail])=>'<h3>'+safe(title)+'</h3><p>'+safe(detail)+'</p>').join('')+
    '<div class="line">'+p.links.slice(0,2).map(link).join('')+'</div>';
}
export function planMetrics(d){
  return '<section class="market panel">'+d.metrics.map(([title,n])=>val(title,n)).join('')+'</section>';
}
export function scenarios(d){
  return '<article class="panel trail scene"><div class="spread"><h2>次日情景</h2><small>'+d.target+' · '+link(bi.links[0])+'</small></div>'+
    '<div class="tier"><strong>修复</strong><p>'+safe(d.rules[1][1])+'</p></div>'+
    '<div class="tier"><strong>轮动</strong><p>'+safe(d.rules[2][1].split('。')[0])+'。</p></div>'+
    '<div class="tier"><strong>风险</strong><p>'+safe(d.rules[2][1].split('。')[1])+'。</p></div>'+
    '<small>盘前状态优先，盘中情景不能解除暂停。</small></article>';
}
export function planList(d,rows,selected){
  const isBi=d.key==='bibabu',cols=['顺序 / 股票','方向','收盘',isBi?'连板':'关键位',isBi?'开板':'信号区间',isBi?'状态':'示例仓位'];
  const hasQuote=rows.some(r=>r.quote);
  if(hasQuote)cols[2]='现价';
  return '<div class="stockrow partner labels">'+cols.map(t=>'<span>'+t+'</span>').join('')+'</div>'+
   rows.map(q=>'<button class="stockrow partner" aria-pressed="'+(q.code===selected)+'" data-stock="'+q.code+'">'+
    '<span class="security"><i>'+String(d.rows.indexOf(q)+1).padStart(2,'0')+'</i><span><b>'+safe(q.name)+'</b><small>'+q.code+'</small></span></span>'+
    '<span class="group">'+safe(q.group)+'</span><span>'+number(hasQuote?q.quote?.price:q.close)+'</span>'+
    '<b>'+(isBi?q.boards+' 板':number(q.key))+'</b><span class="mode">'+(isBi?q.opens+' 次':band(q))+'</span>'+
    '<span class="'+(q.plan?'accent':'dim')+'">'+(isBi?'仅观察':q.plan?number(q.size)+'%':'无额度')+'</span></button>').join('');
}
function ala(q){
  return '<div class="strip '+(q.plan?'ready':'')+'">'+safe(q.mode)+' · '+safe(q.reason)+'</div>'+
    '<div class="levels">'+val('信号收盘区间',band(q))+val('关键位',number(q.key))+val('初始失效位',number(q.stop))+val('120 日高点',number(q.sell2))+'</div>'+
    '<p>'+q.detail.map(safe).join(' ')+'</p>'+
    '<div class="levels">'+val('独立试算',q.shares+' 股 · '+number(q.size)+'%')+val('首次减仓参考',q.sell1?number(q.sell1):'—')+'</div>'+
    '<small>假设 10 万元空仓、市场 '+q.assumedScore+' 分、总仓上限 '+q.assumedCap+'%，按 '+number(q.lo)+' 元信号及下一开价试算。未确认成交。</small>';
}
export function planDetail(q,d){
  const isBi=d.key==='bibabu',p=isBi?bi:lai;
  return '<div class="spread"><h2>入选依据</h2><span class="back"><button data-do="back" class="link">返回列表 ↑</button></span><span class="tag">'+d.target+' 预案</span></div>'+
    '<div class="spread quoteline"><div class="line"><h3>'+safe(q.name)+'</h3><small>'+q.code+'</small></div><b>收盘 '+number(q.close)+'</b></div>'+
    (q.quote?'<div class="strip ready">盘中参考 '+q.quote.time+'　'+number(q.quote.price)+' 元　'+number(q.quote.change)+'%</div>':'')+
    (isBi?'<div class="strip">'+safe(q.mode)+' · '+safe(q.reason)+'</div>'+
     '<div class="levels">'+val('连板高度',q.boards+' 板')+val('前低参考',number(q.low))+val('当日涨跌',pct(q.change))+val('新增模拟',d.cap?'待盘中确认':'暂停')+'</div>'+
     '<p>'+q.detail.map(safe).join(' ')+'</p><small>无固定买卖区间。盘中确认前不估算股数。</small>':q.variants.map(ala).join(''))+
    '<div class="line links">'+p.links.slice(0,2).map(link).join('')+'</div>';
}
export function crossSummary(pool,days,valid){
  const common=pool.filter(r=>r.hits>1);
  if(valid<2||!common.length)return '';
  return '<div class="joint"><b>至少两套关注 · '+common.length+' 只</b>'+
    common.map(r=>'<span>'+safe(r.name)+' <small>'+r.hits+' / '+valid+'</small></span>').join('')+'</div>';
}
export function lineup(profiles,active,day,read){
  if(profiles.length<2)return '';
  return '<div class="lineup" aria-label="当日策略总览">'+profiles.map(p=>{
    const d=read(p,day),c=counts(d),recent=!d&&p.days?.size?([...p.days.values()].find(r=>r.target===day)?.day||[...p.days.keys()].sort().at(-1)):'';
    const current=d?'data-same="'+p.id+'"':recent?'data-jump="'+p.id+'|'+recent+'|"':'disabled';
    const applicable=!d&&p.days&&[...p.days.values()].find(r=>r.target===day);
    const names=d?.rows.slice(0,3).map(q=>q.name).join('、');
    return '<button '+current+' aria-pressed="'+(active===p)+'"><div class="spread"><b>'+safe(p.name)+'</b><span class="tag">'+safe(d?.label||(applicable?'当日适用预案':'当日无记录'))+'</span></div>'+
      (d?'<div class="spread"><span>'+capName(d)+' <b>'+capText(d)+'</b></span><span>观察 <b>'+c.watch+'</b>　计划 <b>'+c.plans+'</b></span></div>'+
        '<small>'+planDate(d)+' · '+safe(names||'无候选')+(c.watch>3?' 等':'')+'</small>':
       applicable?'<div>'+safe(applicable.label)+' · 观察 '+applicable.rows.length+' 只</div><small>查看 '+applicable.day+' 收盘预案 →</small>':
       '<small>缺失数据不参与当日比较</small><span>'+(recent?'查看 '+recent+' 收盘记录 →':'等待数据')+'</span>')+'</button>';
  }).join('')+'</div>';
}
