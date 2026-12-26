'use strict';
(() => {
  const host=document.getElementById('weighted');
  const people={moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'};
  const cases={
    legacy:['原排序','沿用开价训练的候选排序，按成交均价和压力测试结果选择年度规则。'],
    fixed:['只换排序','保留上一行的年度预算、形态、时点和环境条件，仅将排序换为同轮数、同卖出时刻的成交均价模型。'],
    aligned:['均价重训','按成交均价训练排序和重新选参。与原排序同为 85 轮，早卖标签取次日 09:35。'],
    positive:['择年开仓','只在上一行的历史综合评分为正时允许当年开仓。停用年度仍计入周均值。2026 年三套均未开仓，比巴卜作手在 2025 年也未开仓。'],
    full:['早卖提前','改用次日 09:30 的均价训练早卖目标，保留 85 轮，重新选参。'],
    vwap:['缩短训练','沿用次日 09:30 的均价训练早卖目标，训练减至 65 轮，重新选参。']
  };
  const ids=Object.keys(people);
  const esc=x=>String(x).replace(/[<>&"]/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;'}[c]));
  const pct=(x,d=3)=>(x>0?'+':'')+(100*x).toFixed(d)+'%';
  const val=(x,d=3)=>`<b class="${x>0?'up':x<0?'down':''}">${pct(x,d)}</b>`;
  const file=(k,t)=>`<a class="link" download href="./weighted/${k}">${t}</a>`;
  const head=`<div class="sectionhead flex"><div><h2>按成交均价重训</h2><p class="muted">独立实验 · 156 周 · 各方案均用成交额除以成交股数模拟买卖</p></div><a class="link" href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/paths/weighted/method.md" target="_blank" rel="noopener">实验方法与代码 ↗</a></div>`;
  function paint(data){
    const {records,grids}=data;
    const labels=Object.keys(cases);
    const tr=(label,content,extra='')=>`<tr ${extra}><th scope="row">${label}</th>${ids.map(x=>`<td>${content(x)}</td>`).join('')}</tr>`;
    const table=(name,rows)=>`<div class="costTable"><table><thead><tr><th>${name}</th>${Object.values(people).map(n=>`<th>${n}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
    host.innerHTML=head+table('周均收益',labels.map(k=>tr(`<button type="button" data-scheme="${k}" aria-pressed="false">${cases[k][0]}</button>`,x=>val(records[x][k].account.ret),`data-row="${k}"`)).join(''))+`
      <div id="costNote" aria-live="polite"></div>
      <details class="costDetail"><summary>年度规则与模拟交割</summary><div id="costAccess"></div></details>
      <details class="costDetail"><summary>事后筛选有多乐观？</summary>
        <p>四套排序各测试每人 30,720 组，合计 368,640 组。每组分别模拟下单后接受均价滑移，以及均价越带即放弃。下表用全期结果挑选，只计平仓至少 72 笔且周均回撤达标的组合。</p>
        ${table('事后最高', ['legacy','aligned','full','vwap'].map(k=>tr(cases[k][0],x=>val(grids[x][k].primary.stats.ret))).join(''))}
        <p>所有组合均计算达标数，表内笔数限制只用于比较最高值。年度规则取自此前已经结束的年份。研究者多次看过同一段历史，事后最高值和年度回测都不能当作未来收益。</p>
        <div class="costLinks">${file('selection.json','筛选与训练记录')}${file('audit.json','独立核验结果')}</div>
      </details>
      <p class="footnote">点击上表左侧的方案名称可比较回撤、成本和逐年表现。此处重新训练了早盘排序，独立于上方的逐日回放。开盘先检查信号价上下 1% 的价带，再按该根实际成交量的 1% 限量成交。成交均价可以超出价带。所有结果均为模拟。</p>`;
    function choose(k) {
      host.querySelectorAll('[data-scheme]').forEach(b=>{
        b.setAttribute('aria-pressed',String(k===b.dataset.scheme));
        b.closest('tr').classList.toggle('active',k===b.dataset.scheme);
      });
      const metrics=[
        ['周均回撤',a=>pct(a.account.dd)],['最差周内回撤',a=>pct(a.account.worst,2)],['全程最大回撤',a=>pct(a.account.mdd,2)],
        ['累计收益',a=>val(a.account.total,2)],['平仓笔数',a=>a.account.count],['均价越带买入',a=>a.account.gap+' 笔'],
        ...[2024,2025,2026].map((y,i)=>[y+' 年收益',a=>val(a.annual[i],2)]),
        ...[['band','均价也限价'],['cost','双倍滑点'],['delay','延后五分钟'],['half','成交量减半'],['reserve','按涨停价预留']].map(([s,t])=>[t+' · 周均',a=>val(a.stress[s].ret)])
      ];
      host.querySelector('#costNote').innerHTML=`<p><b>${cases[k][0]}</b>　${cases[k][1]}</p>`+
        table('风险与收益',metrics.map(([t,f])=>tr(t,x=>f(records[x][k]))).join(''));
      host.querySelector('#costAccess').innerHTML=ids.map(x=>{
        const a=records[x][k];
        return `<div class="costLog" data-id="${x}"><h3>${people[x]} · ${cases[k][0]}</h3>
          ${a.plans.map(item=>`<p><b>${item.year}</b>　${k==='positive'&&item.score<=0?'历史评分不为正，暂停当年新开仓。':esc(item.description)}</p>`).join('')}
          <div class="costLinks">${['fills','daily','weeks'].map((s,i)=>file(a.id+'-'+s+'.csv',['模拟成交','每日权益','逐周回撤'][i])).join('')}</div></div>`;
      }).join('');
    }
    host.addEventListener('click',e=>{
      const b=e.target.closest('[data-scheme]');if(b)choose(b.dataset.scheme);
    });
    choose('aligned');
  }
  async function load(){
    try{
      const r=await fetch('./weighted/selection.json',{cache:'no-cache',signal:AbortSignal.timeout(30000)});
      if(!r.ok)throw Error(r.status);
      paint(await r.json());
    }catch{
      host.innerHTML=head+'<p class="footnote">成交检验数据暂时无法读取。 <button type="button">重试</button></p>';
      host.querySelector('button').onclick=load;
    }
  }
  document.getElementById('compareCosts').addEventListener('click',e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
    e.preventDefault();
    host.scrollIntoView({block:'start'});
    const url=new URL(location.href);url.searchParams.set('case','vwap');history.replaceState(null,'',url);
    host.tabIndex=-1;host.focus({preventScroll:true});
  });
  load();
})();
