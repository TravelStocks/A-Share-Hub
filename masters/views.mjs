import {capName,capText,planDate,planRules,planMetrics,scenarios,planList,planDetail,crossSummary} from './plan-view.mjs';
export {lineup} from './plan-view.mjs';
import {counts,compare,pct,number} from './model.mjs';

export const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
export const signed=v=>Number.isFinite(v)?(v>0?'+':'')+number(v)+'%':'—';
const tint=n=>n>0?'red':n<0?'green':'dim';
const color=n=>'<span class="'+tint(n)+'">'+signed(n)+'</span>';
const blank=t=>'<div class="empty">'+esc(t)+'</div>';
const tag=(t,c='')=>'<span class="tag '+c+'">'+esc(t)+'</span>';
const priceBand=q=>Number.isFinite(q.lo)&&Number.isFinite(q.hi)?number(q.lo)+' – '+number(q.hi):'—';
const fmt=x=>Number.isFinite(x)?x.toLocaleString('zh-CN'):'—';
const ext=(href,title)=>'<a target="_blank" rel="noopener noreferrer" href="'+esc(href)+'">'+esc(title)+' ↗</a>';
const btn=(action,text,clazz='')=>'<button type="button" data-do="'+action+'" class="'+clazz+'">'+esc(text)+'</button>';
const dayBtn=(day,text=day)=>'<button class="link" data-day="'+day+'">'+esc(text)+'</button>';
const base=(p,d)=>p.id==='moon'?'按 10 万元模拟 · 单票额度不可相加':p.kind+' · 仓位按原资料展示';
const label=(q,d)=>q.active?'触发 '+q.actual+' 股':q.plan?(d.live?q.reason:'条件计划'):'仅观察';
const stats=(label,value,sub='')=>'<div><small>'+esc(label)+'</small><strong>'+value+'</strong>'+(sub?'<small>'+sub+'</small>':'')+'</div>';
const codeName=q=>'<b>'+esc(q.name)+'</b><small>'+esc(q.code)+'</small>';
export const noDay=(p,day)=>'<section class="panel empty"><h2>'+esc(p.name)+' · '+esc(day)+'</h2><p>该日没有可用的策略记录。缺失日期不计为空仓。</p>'+btn('recent','查看本策略最近一期')+'</section>';
const sectionTitle=(t,note='')=>'<div class="spread sect"><h2>'+esc(t)+'</h2>'+note+'</div>';

function timing(p,d){
  const c=counts(d);
  return `<article class="feature">
    <div class="line name"><h2>${esc(p.name)}</h2><span>${esc(p.kind)}</span></div>
    <div class="decision"><strong>${esc(d.label)}</strong><div><small>${capName(d)}</small><b>${capText(d)}</b></div></div>
    <p>${esc(d.reason)}</p>
    <div class="spread"><div class="line figures"><span>观察 <b>${c.watch}</b></span><span>计划 <b>${c.plans}</b></span><span>${d.target?planDate(d):'本轮触发 <b>'+(c.hits??'—')+'</b>'}</span></div>
    ${btn('why','择时依据  →','simple')}</div></article>`;
}
function timeline(items,chosen){
  if(items.length===1&&items[0].key==='bibabu')return scenarios(items[0]);
  const caption=items[0]?.key==='laiqu'?'常规总仓上限':items[0]?.key==='bibabu'?'可新增上限':'总仓上限';
  const values=items.map(d=>d?.cap??0),max=Math.max(30,...values);
  return `<article class="panel trail"><div class="spread"><h2>择时轨迹</h2><div class="key"><i></i>${caption} <em></em>计划数</div></div>
    <div class="bars">${items.map(d=>{
      const c=counts(d);
      return `<button data-day="${d.day}" aria-label="${d.day} ${esc(d.label)} 总仓上限 ${d.cap}% 计划 ${c.plans} 只" aria-pressed="${chosen===d.day}" title="${esc(d.reason)}">
       <span class="track"><span class="bar${d.cap?'':' flat'}" style="height:${Math.max(3,Math.round(100*d.cap/max))}%"><strong>${d.cap}%</strong></span></span>
       <span>${d.day.slice(5).replace('-','/')}</span><small>${c.plans} 只</small></button>`;
    }).join('')}</div>
    <div class="spread legend"><span>点击日期切换 · ${items.length} 期记录</span>${btn('review','逐日复盘 →','link')}</div></article>`;
}
function breadth(d){
 if(d.metrics)return planMetrics(d);
 if(!d.market)return '';
 const s=d.market;
 return `<section class="market panel">
  ${stats('上证指数',number(s.index.close)+' '+color(s.index.change))}
  ${stats('上涨 / 下跌','<span class="red">'+fmt(s.up)+'</span><i>/</i><span class="green">'+fmt(s.down)+'</span>')}
  ${stats('涨停 / 跌停','<span class="red">'+s.zt+'</span><i>/</i><span class="green">'+s.dt+'</span>')}
  ${stats('封板率',pct(d.seal*100))}
  ${stats('样本 → 观察 → 计划',d.count+'<i>→</i>'+d.rows.length+'<i>→</i>'+counts(d).plans)}
 </section>`;
}
export function daily(p,d,history,mode){
 const modes=[...new Set(d.rows.flatMap(q=>(q.variants||[q]).map(v=>v.mode)))];
 return '<section class="upper">'+timing(p,d)+timeline(history,d.day)+'</section>'+breadth(d)+
 `<section class="columns"><article class="panel stocks">
   ${sectionTitle('选股观察','<div class="line filters"><input id="query" type="search" aria-label="搜索股票代码、名称或方向" placeholder="股票 / 代码 / 方向"><select id="mode" aria-label="筛选选股模式"><option value="">全部模式</option>'+modes.map(m=>'<option '+(mode===m?'selected':'')+'>'+esc(m)+'</option>').join('')+'</select></div>')}
   <div class="spread listtop"><div class="line smalltabs"><button data-filter="all">全部 ${d.rows.length}</button><button data-filter="plan">条件计划 ${counts(d).plans}</button><button data-filter="watch">仅观察 ${d.rows.length-counts(d).plans}</button></div><small id="resultCount"></small></div>
   <div id="stocks"></div>
   <div class="footnote">${d.target?(d.key==='bibabu'?'只列原站的观察股。预案按原站发布进度同步，防守和分歧时暂停新增。':'计划数按最低达标市场分和区间下沿试算。信号价、下一根开盘价与五项条件仍须手工确认。') :d.live?'每轮按组合上限重新分配，重复信号不能累加。':'条件计划表示单独通过基础门槛且有模拟额度。收盘记录不还原盘中触发。'}</div>
  </article><aside class="panel detail" id="detail"></aside></section>
  <div class="fine">${d.target?'数据来自 '+ext(p.links[0][1],p.name+' 预案')+' · '+d.day+' 收盘筛选，适用于 '+d.target+'。个股报价仅作参考，盘中条件须到原站核对。':base(p,d)+'。'} ${d.warnings.map(esc).join(' · ')} ${d.key==='moon'?ext('../../Wujiang-Moon/#rules','原模型口径'):''}</div>`;
}
export function stockList(d,rows,selected){
 if(!rows.length)return blank('没有符合筛选的股票');
 if(d.target)return planList(d,rows,selected);
 return `<div class="stockrow labels"><span>排名 / 股票</span><span>方向</span><span>涨跌幅</span><span>评分</span><span>模式</span><span>独立上限</span></div>`+
 rows.map(q=>`<button class="stockrow" aria-pressed="${q.code===selected}" data-stock="${q.code}">
  <span class="security"><i>${String(d.rows.indexOf(q)+1).padStart(2,'0')}</i><span>${codeName(q)}</span></span>
  <span class="group">${esc(q.group)}</span><span>${color(q.change)}</span><b>${q.score??'—'}</b>
  <span class="mode">${esc(q.mode)}</span><span class="${q.plan?'accent':'dim'}">${q.active?'已触发':q.plan?number(q.size)+'%':'仅观察'}</span></button>`).join('');
}
function curve(q){
 if(!q.trace?.length)return '';
 const data=q.trace.filter(a=>/^\d{4}$/.test(a[0])&&Number.isFinite(a[1])&&Number.isFinite(a[2]));
 if(data.length<2)return '';
 const values=[q.prev,...data.flatMap(a=>[a[1],a[2]])],hi=Math.max(...values),lo=Math.min(...values);
 const y=v=>Number(91-(v-lo)*81/(hi-lo||1)).toFixed(2);
 function x(t){const n=60*Number(t.slice(0,2))+Number(t.slice(2))-570;return (350*(n>120?n-89:n)/241).toFixed(2)}
 const line=i=>data.map(a=>x(a[0])+','+y(a[i])).join(' ');
 return `<div class="mini"><div class="spread"><small>分时走势</small><div class="key"><i></i>价格<em></em>均价</div></div>
 <svg viewBox="0 0 350 100" role="img" aria-label="${esc(q.name)}当日分时和均价" preserveAspectRatio="none">
 <path stroke="var(--line)" d="M0 10H350M0 50H350M0 90H350M175 5V97" stroke-dasharray="3 4"/>
 <polygon points="0,99 ${line(1)} ${x(data.at(-1)[0])},99" fill="var(--accent)" opacity=".055"/>
 <polyline points="${line(2)}" stroke="var(--amber)" stroke-width="1.6"/>
 <polyline points="${line(1)}" stroke="var(--accent)" stroke-width="1.45"/>
 </svg><div class="spread"><small>09:30</small><small>11:30 / 13:00</small><small>15:00</small></div></div>`;
}
export function inspector(q,d){
 if(!q)return blank('选择股票查看依据');
 if(d.target)return planDetail(q,d);
 const parts=['方向','容量','相对强度','承接','延续'],max=[25,25,20,20,10];
 return `<div class="spread"><h2>入选依据</h2><span class="back">${btn('back','返回列表 ↑','link')}</span>${tag(label(q,d),q.plan?'good':'')}</div>
 <div class="spread quoteline"><div class="line"><h3>${esc(q.name)}</h3><small>${q.code}</small></div><div class="line"><b>${number(q.close)}</b>${color(q.change)}</div></div>
 <div class="strip ${q.plan?'ready':''}">${esc(q.mode)} · ${esc(q.reason)}</div>
 ${q.factors?`<div class="factors">${q.factors.map((n,i)=>`<div><small>${parts[i]}</small><b>${n}</b> <small>/ ${max[i]}</small><div><i style="width:${Math.min(n*100/max[i],100)}%"></i></div></div>`).join('')}</div>`:''}
 <p>${q.detail.map(esc).join('')}</p>
 ${curve(q)}
 <div class="levels">
 ${stats('参考观察带',priceBand(q))}${stats('单股模拟上限',number(q.size)+'%')}
 ${Number.isFinite(q.stop)?stats('失效价',number(q.stop))+stats('分批退出参考',number(q.sell1)+' / '+number(q.sell2)):''}
 ${d.live?stats('本轮模拟新增',q.actual+' 股')+stats('模拟新增占比',number(q.actualSize)+'%'):''}
 </div>
 ${q.carry?'<p>沿用 '+esc(q.carry)+' 收盘锚点。</p>':''}
 ${q.gates?'<details><summary>入场条件明细</summary>'+q.gates.map(g=>'<div class="condition"><b class="'+(g.pass?'green':'dim')+'">'+(g.pass===null?'待盘中':g.pass?'通过':'未通过')+'</b>'+esc(g.label)+'</div>').join('')+'</details>':''}
 ${q.plan?'':'<small>未分配额度，价格只用于复盘。</small>'}`;
}
export function why(p,d){
 if(d.target)return planRules(p,d);
 return `<h2>${esc(p.name)} · ${d.day}</h2><h3>${esc(d.label)}，总仓上限 ${d.cap}%</h3><p>${esc(d.reason)}。</p>`+
 (d.key==='moon'?`<h3>怎样调整总仓上限</h3>
 <p>上涨占比 = 上涨 ÷（上涨 + 下跌），本期 ${pct(d.ratio*100)}。封板率 = 涨停 ÷（涨停 + 炸板），本期 ${pct(d.seal*100)}。</p>
 ${[[0,'满足一项即暂停。上涨占比低于 28%，跌停多于涨停且超过 10 家，上证跌幅达到 2%，或封板率低于 38%。'],[30,'未暂停，上涨占比至少 55%，封板率至少 65%，且涨停超过跌停两倍。'],[20,'未达积极档，上涨占比至少 42%，封板率至少 50%。'],[10,'市场允许试探，但未达到更高仓位的条件。']].map(([n,t])=>'<div class="tier '+(d.cap===n?'picked':'')+'"><strong>'+n+'%</strong><span>'+t+'</span></div>').join('')}
 <h3>怎样从观察变成计划</h3><p>评分至少 52，组内至少两只强股，历史数据完整且价格不低于前五日均收，市场允许新增，再看单票额度是否达到模拟数量要求。每笔风险预算为模拟本金的 0.4%，单股不超过 12%。</p>
 <p>盘中还要核对行情时标、成交空间、观察带与回升情况。组合按评分排队，同组只取一只。总仓上限不代表实际持仓。</p>
 <p>${ext('../../Wujiang-Moon/#rules','完整公式与出处')}</p>`:'<p>'+esc(p.note)+'</p>');
}
const table=(heads,body)=>'<div class="scroll"><table><thead><tr>'+heads.map(t=>'<th>'+esc(t)+'</th>').join('')+'</tr></thead><tbody>'+body.join('')+'</tbody></table></div>';
const statsRow=(p,d)=>'<div class="panel tile"><div class="spread"><h3>'+esc(p.name)+'</h3>'+ (d?dayBtn(d.day):tag('缺少当日记录'))+'</div>'+(d?
 '<div class="line summary">'+tag(d.label)+'<strong>'+capText(d)+'</strong><small>'+capName(d)+'</small></div><p>'+esc(d.reason)+'</p><p>'+planDate(d)+' · 观察 '+d.rows.length+' 只 · 条件计划 '+counts(d).plans+' 只</p>':'<p>未纳入交集计算。</p>')+'</div>';
export function comparison(profiles,selected,day,earlier,read,onlyPlans,pair){
 const same=profiles.length>1&&!pair;
 const group=same?profiles:[selected,selected];
 const dates=same?group.map(()=>day):[day,earlier];
 const days=group.map((p,i)=>read(p,dates[i]));
 const titles=group.map((p,i)=>same?p.name:dates[i]||'无更早记录');
 const pool=compare(days,onlyPlans),valid=days.filter(Boolean).length;
 const overlap=valid>1?pool.filter(q=>q.hits===valid):[];
 const head=sectionTitle(same?'同日策略对照':'同一策略 · 两期对照',
    profiles.length>1?btn('pair',same?'切到两期对照':'切到同日对照'):'<small>目前接入 1 套策略，先对照相邻两期。</small>');
 const summary=same?`有效策略 ${valid} 套 · ${valid>2?'全部策略共同入选':'共同入选'} ${valid>1?overlap.length:'—'} 只`:
    valid===2?`本期新增 ${pool.filter(q=>q.items[0]&&!q.items[1]).length} 只 · 两期保留 ${overlap.length} 只 · 本期移出 ${pool.filter(q=>!q.items[0]).length} 只`:'暂无两期可比较的名单';
 return head+'<div class="tiles comparetiles">'+group.map((p,i)=>statsRow(p,days[i])).join('')+'</div>'+(same?crossSummary(pool,days,valid):'')+
 `<section class="panel spaced">${sectionTitle(summary,'<label class="line"><input type="checkbox" id="onlyPlans" '+(onlyPlans?'checked':'')+'>只看条件计划</label>')}
 ${valid<2?blank('至少需要两份可比记录。'):!pool.length?blank('当前口径下没有入选股票。'):table(['股票','方向',...titles,same?'覆盖':'变化'],pool.map(q=>`<tr><td>${codeName(q)}</td><td>${esc(q.group)}</td>
 ${q.items.map((r,i)=>'<td>'+(r?'<button class="link" data-jump="'+group[i].id+'|'+dates[i]+'|'+q.code+'">'+esc(r.mode)+' · '+(r.plan?number(r.size)+'%':'观察')+'</button>':days[i]?'—':'无数据')+'</td>').join('')}
 <td>${same?tag(q.hits+' / '+valid,q.hits===valid?'good':''):q.hits===2?tag('保留','good'):q.items[0]?tag('新增','warm'):tag('移出')}</td></tr>`))}
 <div class="footnote">按相同基准日与六位代码核对，方向按首个入选记录展示。跨策略同时关注可能只是观察，不能说明均有模拟额度。点击模式查看该期依据。各模型分数独立，不跨模型排名。</div></section>`;
}
export function review(profile,records,day){
 return `<section class="panel">${sectionTitle('逐日决策','<small>选择日期查看选股及次日表现</small>')}
 ${table(['基准日','预案日','择时','仓位限制','观察','计划','首位观察','主要依据'],records.map(r=>`<tr class="${r.day===day?'picked':''}"><td>${dayBtn(r.day)}</td><td>${r.target||'—'}</td><td>${esc(r.label)}</td><td><b>${capText(r)}</b> ${capName(r)}</td><td>${r.rows.length}</td><td>${counts(r).plans}</td><td>${esc(r.rows[0]?.name||'—')}</td><td class="reason">${esc(r.reason)}</td></tr>`))}
 <div class="footnote">记录按基准日排列。乌江望月历史仓位按统一模拟口径重算，盘中成交无法由收盘记录推断。</div></section>
 <section class="panel spaced" id="audit"></section>`;
}
export function audit(d,next,results){
 const title=sectionTitle(d.day+' 观察名单'+(next?'  →  '+next:''),next?'<small>腾讯财经 · 不复权日线</small>':'');
 if(!next)return title+blank(d.target?d.target+' 预案暂无可核验的收盘行情。':'尚无下一交易日的收盘归档。请选择更早的日期查看核验结果。');
 if(!d.rows.length)return title+blank('本期未列出观察标的。');
 if(!results)return title+blank('正在核对交易日、收盘价和观察区间…');
 const ok=results.filter(r=>Number.isFinite(r.change));
 const planned=results.filter((r,i)=>d.rows[i].plan&&Number.isFinite(r.change));
 const subset=planned.length?('　·　条件计划 '+planned.length+' 只，等权涨跌 '+color(planned.reduce((s,r)=>s+r.change,0)/planned.length)):'';
 const avg=ok.length?ok.reduce((s,r)=>s+r.change,0)/ok.length:null;
 const note=ok.length?'核对 '+ok.length+' / '+results.length+' 只　·　观察名单等权涨跌 '+color(avg)+(d.key==='bibabu'?'　·　未设固定区间':('　·　价格区间重叠 '+ok.filter(r=>r.overlap).length+' 只'))+subset:'日线暂不可核对，不计算统计。';
 return title+'<div class="caption">'+note+'</div>'+table(['股票','当日分类','观察带','次日低 – 高','区间重叠','次日收盘涨跌','证据'],results.map((r,i)=>{
  const q=d.rows[i];return `<tr><td>${codeName(q)}</td><td>${q.plan?'条件计划':'仅观察'}</td><td>${priceBand(q)}</td><td>${Number.isFinite(r.high)?number(r.low)+' – '+number(r.high):'—'}</td><td>${r.overlap===null?'—':r.overlap?'是':'否'}</td><td>${color(r.change)}</td><td>${r.reason?esc(r.reason):ext(r.url,'日线')}</td></tr>`;
 }))+'<div class="footnote">对比观察日与下一交易日收盘价，含仅观察的股票。价格高低区间相交不证明触发或成交，等权涨跌不能当作策略收益。</div>';
}
export function library(profiles,dates){
 return '<div class="tiles library">'+profiles.map(p=>`<article class="panel tile">
 <div class="spread"><h2>${esc(p.name)}</h2>${tag(p.kind)}</div><h3>${esc(p.style)}</h3><p>${esc(p.note)}</p>
 <div class="line links">${p.links.map(([t,href])=>ext(href,t)).join('')}</div>
 <div class="spread"><small>${dates(p).length} 期 · 最近 ${dates(p)[0]||'—'}</small><div class="line">${p.kind!=='本机导入'?'':btn('remove:'+p.id,'移除','simple')}<button data-profile="${p.id}">查看看板 →</button></div></div></article>`).join('')+
 '<article class="panel tile extra"><h2>添加策略对照</h2><p>可把另一套策略的逐日名单以 JSON 导入本机。按相同交易日对照仓位、入选理由和重合股票。导入文件只保存在当前浏览器。核验次日表现时，会用证券代码和日期查询腾讯行情。</p><div class="line">'+btn('import','导入本地记录','primary')+btn('sample','下载格式样例')+'</div></article></div>'+
 '<section class="panel pad spaced"><h2>如何读这份看板</h2><p>统一按收盘基准日比较选股。比巴卜作手和来去由心另列下一交易日的预案日期，按各自研究站发布进度同步。盘中报价只作参考，不替代人工核查。有记录的策略才参与交集。仅接入一套时，对照页默认展示相邻两期的新增、保留和移出。</p><p>乌江望月数据沿用原站的观测范围和模型。开市且页面可见时，每轮约 30 秒轮询。收盘归档来自原站的定时任务，遇到延迟会显示最新可核对的行情日。个股池是有条件的样本，不覆盖所有股票。</p><p>入选、具备独立计划额度和本轮触发是三个不同状态。导入记录仅供对照，不参与实时触发。所有模拟阈值属于研究假设，不代表交易者本人给出的固定公式。</p></section>';
}
