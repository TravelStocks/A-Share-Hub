(() => {
  'use strict';
  const host = document.getElementById('study');
  const names = {moon:'乌江望月',bibabu:'比巴卜作手',laiqu:'来去由心'};
  const methods = ['定时选股','模型排序','逐年选参'];
  const families = ['择时与成交','原版盈亏拆解','事后筛选'];
  const fields = [['ret','周均收益'],['dd','周均回撤'],['worst','最差周内回撤'],['mdd','全程最大回撤'],['total','累计收益'],['count','平仓笔数']];
  const tests = [['cost','双倍滑点'],['delay','延后五分钟'],['liquidity','收紧成交量']];
  const hypotheses = {
    moon:['剔除行业早盘涨幅前 10%','未剔除','剔除后'],
    bibabu:['昨日首板接力，过滤开盘过热','全部信号','剔除高开 ≥ 5%'],
    laiqu:['强势突破，比较同一时刻的累计量分位','90% 及以上','50% 至不足 90%']
  };
  const history = ['次日起首个可卖开价','次日 09:35','次日 10:00','次日 11:15','次日 14:30','最长三日'];
  const pct = (x,d=3) => Number.isFinite(x) ? (x>0?'+':'')+(x*100).toFixed(d)+'%' : '—';
  const money = n => (n>0?'+':'') + Math.round(n).toLocaleString('zh-CN');
  const tone = n => n>0?'up':n<0?'down':'';
  const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const file = (f,label)=>`<a download href="./study/${f}"><svg aria-hidden="true"><use href="#download"/></svg>${label}</a>`;
  const choices = (title,tag,labels,current) => `<div role="group" aria-label="${title}" class="lab-switch">${labels.map((label,i)=>`<button type="button" data-lab="${tag}" data-index="${i}" aria-pressed="${i===current}">${esc(label)}</button>`).join('')}</div>`;
  let who='moon', tab=0, method=2, version=0, data=null, boundary=null, review=null, pending=null;
  function compare(rows,labels,active) {
    return `<table class="lab-table" aria-label="全期模拟账户比较">
      <thead><tr><th scope="col">全期指标</th>${labels.map((s,i)=>`<th scope="col" class="${active===i?'chosen':''}">${s}</th>`).join('')}</tr></thead>
      <tbody>${fields.map(([f,title])=>`<tr><th scope="row">${title}</th>${rows.map((s,i)=>`<td class="${active===i?'chosen ':''}${f==='total'||f==='ret'?tone(s[f]):''}">${f==='count'?s[f]:pct(s[f],f==='ret'||f==='dd'?3:2)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  function bars(labels,values,format) {
    const max=Math.max(1e-10,...values.map(Math.abs));
    return `<div class="lab-bars">${values.map((v,i)=>{
      const width=98*Math.abs(v)/max;
      return `<div><span>${labels[i]}</span><svg aria-hidden="true" viewBox="0 0 200 12" preserveAspectRatio="none">
        <path d="M100 0v12"/><rect x="${v<0?100-width:100}" y="2" width="${width}" height="8" rx="1.8" class="${tone(v)}"/>
      </svg><b class="${tone(v)}">${format(v)}</b></div>`;
    }).join('')}</div>`;
  }
  function stress(v) {
    return bars(['基准成交',...tests.map(x=>x[1])],[v.stats.ret,...tests.map(([k])=>v.tests[k].ret)],n=>pct(n));
  }
  function explain(step) {
    const a=step.desc.split(' · ');
    return `<div class="lab-step"><strong>${esc(step.year)}${step.year===2024&&tab===0&&method!==2?'–26':''}</strong><div>
      <b>${esc(a[0])}　${esc(a[1])}</b> · ${esc(a[2])}<br>${esc(a[3])}<br>${esc(a[5])}<br>计划退出　${history[step.rule[4]]}</div></div>`;
  }
  function playbook(v) {
    const rationale={
      moon:'先观察同业是否同步走强，再判断成交量能否支撑入场。把追涨和回撤承接分开检验。',
      bibabu:'把首次走强和涨停后继续接力分开，检查个股走强时同行能否提供确认。',
      laiqu:'先确定行业相对强度，再分开检验趋势股突破和板块内补涨。'
    };
    const setup=[
      '同业强于市场且有其他强股，个股涨超 1%，站在开盘和日内均价之上。',
      '五日均额至少 3 亿元，日内成交至少 1 亿元，较盘中高点回落超过 1.2%，从低点回升超过 0.2%。',
      '上涨至少 4.5%，盘中尚未触及涨停，在当日均价以上，累计额至少 8000 万元，同业另有涨幅达 2% 的股票。',
      '前五日涨幅达 6% 或近五日触板。当前涨幅低于 1%，较低点反弹超过 0.3%，同业平均表现不弱于市场。',
      '此前五天未触板，二十日涨幅低于 25%，当日涨超 2.8%，站上均价且放量，同业另有强股。',
      '昨日封板且再前一日未封，今日开盘相对参考价在 −4.5% 至 7.5% 之间，价格不低于日内均价的 99%。',
      '盘中触板后打开，仍涨至少 4%，昨日二十日涨幅不足 50%，同业另有强股。',
      '五日线不低于二十日线，前五日上涨。日内触及五日线附近后回升超过 0.2%。',
      '行业近三日上涨，同业当日跑赢市场且上涨占比超 45%，个股强于行业并不低于均价。',
      '趋势向上，前五日涨超 3.5%，较高点回落超过 1%，从低点反弹超过 0.2%。',
      '行业近三日上涨，前收和五日线不低于二十日线。价格达到此前五日高点，站上均价且相对放量。',
      '行业近三日上涨，同业跑赢市场 0.3 个百分点以上且至少两只强股，个股弱于同业平均并已从低点回升。'
    ];
    const patterns=[...new Set(v.steps.map(r=>r.rule[1]))].map(i=>setup[i]).join(' ');
    const fixed=v.id==='clock';
    const size=v.steps.map(r=>r.rule[5]===0?'2.5%':r.rule[5]===3?'4%':'3.5%');
    const values=[rationale[who],patterns,
      '上表的时刻为已完成的五分钟线结束时间。每天最多观察一个指定时刻，不按全天表现重排。',
      (who==='moon'?'沪深样本':'沪深主板')+'连续 21 个交易日有量，昨收至少 2 元，五日均额至少 5000 万元。'+(fixed?'按规则分数排序。':'模型每年重训，估计个股相对同批股票的收益或胜率。'),
      '下一根开价在信号价上下 1% 内且未触及涨跌停才尝试，按信号根成交量 1% 封顶。不成交不递补，同一行业不叠加。',
      '最早次日卖。10 点及之后的退出方案另设 3.5% 止损，浮盈达 4% 后回落 2.5% 触发保护。触发后下一根尝试，开盘跌停或无成交则顺延。',
      '上涨占比剔除平盘，月线用前日沪深 300 的二十日均线。按上表的市场条件开仓，周内回撤达到 '+[...new Set(size)].join(' 或 ')+' 后本周暂停新增。'];
    return `<details><summary>查看${methods[method]}的七项规则</summary><dl class="lab-rules">${['理念与战略','模式','择时','择股','买点','卖点','环境判断'].map((k,i)=>`<div><dt>${k}</dt><dd>${values[i]}</dd></div>`).join('')}</dl></details>`;
  }
  function audit() {
    const a=review[who];
    return `<div class="lab-axis lab-audit">
      <h3>成交核验 · 盈利依赖少数几周吗</h3>
      <p class="lab-text">广度细分组的周收益中位数为 ${pct(a.medianWeek)}。将最赚钱的两周收益置零，其余周不变，周均为 ${pct(a.zeroBestWeeks['2'])}。单笔卖出量最高占对应五分钟成交量的 ${(100*a.maxExitFraction).toFixed(2)}%，开价一次成交可能过于乐观。</p>
      ${who==='moon'?`<p class="lab-text">固定原有成交，再纳入五分钟内的高低价，最高收益组的周均回撤在先低后高时为 −4.42%，先高后低时为 −4.68%。原先 15 组在每根先高后低的假设下均未达标。</p>
       <details><summary>另测 99 组仓位 · 仅 1 组通过先高后低检验</summary><div class="lab-inner">
       <p>上涨占比至少 55%，市场均涨低于 1.25%，预算 85%。其余条件保持 09:35 高位换手、综合分排序、次日开盘退出。179 笔成交的周均收益 +1.809%，按五分钟收盘计算周均回撤 −3.211%，先高后低为 −3.983%。原收盘口径下全程最大回撤 −29.84%。</p>
       ${bars(['基准成交','双倍滑点','延后五分钟','收紧成交量'],[.01808958,.016036,.003076,.015534],n=>pct(n))}
       <p class="muted">这是看过全期结果后追加的测试。高低点顺序用来检查风险，不改变原成交。三种压力下收益都低于目标。</p>
       <p>重新模拟后，单加 1% 限量的周均收益为 +1.783%。再按整根高低点暂停新仓，以四价平均计价并检查价带，周均为 +0.315%。</p>
       <a class="link" href="./paths/?case=moon85">查看成交量、均价与暂停开仓的逐项影响 →</a>
       <div class="lab-links">${file('budget.csv','仓位细分')+file('drawdown.csv','回撤核验')+file('moon-risk-trades.csv','85% 组成交')+file('moon-risk-weeks.csv','85% 组周序列')}</div>
       </div></details>`:''}</div>`;
  }


  function timed(d) {
    const v=d.versions[method],s=v.stats,h=hypotheses[who];
    return `<p class="lab-note">每次只用过去的数据选参，比较 2024 年起的 156 周。以下三项是新增实验，原版账户和交易计划保持不变。</p>
      <div class="lab-split"><div>
        ${compare(d.versions.map(a=>a.stats),methods,method)}
      </div><div class="lab-inside">
        ${choices('选择实验查看成交影响','method',methods,method)}
        <h3>成交条件变化后的周均收益</h3>
        ${stress(v)}
        <p class="muted">单边滑点由 0.10% 调至 0.20%，或买卖各晚一根五分钟线，或按已知成交量限单。各项单独重跑。</p>
      </div></div>
      <div class="lab-axis"><div class="flex"><h3>${methods[method]} · 每年采用的规则</h3>
        <span>${v.annual.map(a=>`${a.year} <b class="${tone(a.ret)}">${pct(a.ret,2)}</b>`).join('　')}</span></div>
        <div class="lab-steps">${v.steps.map(explain).join('')}</div>
        <p class="muted">年度收益按连续账户计算。${s.open?'期末仍有 '+s.open+' 笔持仓按市价计入权益。':''}${s.breaches} 周的周内回撤超过 4%。四周分块重采样估计的周均收益 95% 区间为 ${pct(v.range[0])} 至 ${pct(v.range[1])}，未校正反复选参。</p>
      </div>
      ${playbook(v)}<details><summary>单项过滤检验 · ${h[0]}</summary>
        <div class="lab-inner">${bars(h.slice(1),d.filters.map(x=>x.ret),v=>pct(v))}
        <p class="muted">这里单独测试旧版的一种形态，两组使用同一仓位和退出规则。条形图表示扣费后周均收益。</p>
        ${file('filters_summary.csv','分组结果')}</div></details>
      <div class="lab-links">${['trades','daily','weeks'].map((x,i)=>file(who+'-'+v.id+'-'+x+'.csv',methods[method]+' · '+['成交','每日权益','周序列'][i])).join('')}${file('report.json','完整对照')}</div>`;
  }
  function attribution(d) {
    const a=d.accounts[version],v=a.values;
    return `<div class="lab-axis">
      <div class="flex"><h3>每笔利润从哪里来</h3>${choices('选择原版账户','version',d.accounts.map(x=>x.label),version)}</div>
      <div class="lab-two"><div><p class="muted">10 万元独立模拟账户 · ${a.count} 笔平仓 · 单位为元</p>
      ${bars(['买入至收盘','首次可卖前','可卖后持有','交易成本','净盈亏'],[v[0],v[1],v[2],-v[3],v[4]],money)}</div>
      <div><p class="muted">按年末权益拆分，跨年持仓在当年盯市</p>
      ${bars(a.annual.map(r=>r.year+' 年'),a.annual.map(r=>r.net),money)}
      <p class="lab-text">如果每笔在首个可卖开价退出，净盈亏为 <b class="${tone(a.fast)}">${money(a.fast)} 元</b>。去掉最赚钱的五笔，原成交剩余 <b class="${tone(a.remove5)}">${money(a.remove5)} 元</b>。</p></div></div>
      <p class="muted">首次可卖前包括买入日收盘至下一可卖五分钟开价的波动，遇跌停或无成交会顺延。两项假设都固定原买入记录，没有重新分配资金。</p></div>
      <div class="lab-links">${file('trades.csv','逐笔盈亏拆解')+file('annual.csv','年度拆解')+file('byMode.csv','按模式汇总')+file('summary.csv','成交核验')}</div>`;
  }
  function grid(v) {
    const x=[0.75,1,1.25,1.5,1.75,2,2.5],y=[40,45,50,52.5,55,57.5,60,62.5,65];
    return `<table class="lab-heat" aria-label="不同市场广度与平均涨幅上限的周均收益"><thead><tr><th scope="col">占比</th>${x.map(n=>`<th scope="col">${n}%</th>`).join('')}</tr></thead>
      <tbody>${y.map((n,i)=>`<tr><th scope="row">${n}%</th>${x.map((cap,j)=>{
        const idx=i*x.length+j,w=v.heat[idx];
        return `<td class="c${w>=.018?4:w>=.01?3:w>0?2:w>-.005?1:0} ${v.v[3]===idx?'best':''}">${(100*w).toFixed(2)}</td>`;
      }).join('')}</tr>`).join('')}</tbody></table>`;
  }
  function retrospective(d) {
    const v=boundary[who],s=v.stats,old=d.versions.map(r=>r.hindsight);
    const total=old.reduce((a,r)=>a+r.tested,v.count),passed=old.reduce((a,r)=>a+r.passes,v.passes);
    const high=[...old.map(a=>a.stats.ret),s.ret];
    return `<p class="lab-note">使用全期结果反选参数，收益容易偏高。在 ${total.toLocaleString('zh-CN')} 组配置中，${passed} 组同时满足周均收益 ≥ 1.8% 和周均回撤 ≥ −4%。</p>
      <div class="lab-axis"><div class="lab-two">
        <div><h3>各轮事后最高周均收益</h3>
          ${bars(['定时选股','模型排序','市场环境','广度细分'],high,n=>pct(n))}
          <p class="muted">仅比较周均回撤符合要求、平仓至少 90 笔的配置。第四轮对上涨占比和市场平均涨幅做了更细的划分。</p>
        </div><div><h3>广度细分 · 事后最高组的成交压力</h3>
          ${stress(v)}
          <p class="muted">本轮 ${v.count.toLocaleString('zh-CN')} 组中有 ${v.passes} 组达标。三种压力下都达标的有 ${v.survived} 组。</p>
        </div></div>
        <p class="lab-text">广度细分组　${esc(v.label.replace(' · 09:30 · ',' · 次日 09:30 计划退出 · '))}</p>
        <p class="lab-text">周均回撤 <b>${pct(s.dd)}</b>，最差周内回撤 <b>${pct(s.worst,2)}</b>，全程最大回撤 <b>${pct(s.mdd,2)}</b>。共有 ${s.breaches} 周的周内回撤超过 4%。</p>
      </div>${audit()}<details open><summary>广度细分 · 换个阈值，结果还能保持吗</summary>
        <div class="lab-inner"><p class="muted">行是上涨占比下限，列是市场平均涨幅上限。格内为周均收益，单位为 %。框线标示所选条件，其他参数保持相同。</p>${grid(v)}</div></details>
      <div class="lab-links">${file(who+'-retrospective-trades.csv','事后组 · 成交')+file(who+'-retrospective-weeks.csv','事后组 · 周序列')+file('sensitivity.json','参数与压力结果')+file('posthoc-check.json','独立复核')}</div>`;
  }
  function paint() {
    if (!data || !boundary) return;
    host.innerHTML=`<div class="sectionhead flex"><h2 id="studyName">${names[who]} · 回测检验</h2>${choices('研究内容','tab',families,tab)}</div>
      <div class="lab-body">${[timed,attribution,retrospective][tab](data[who])}</div>
      <div class="lab-foot flex"><span>研究者已看过这段历史，模拟结果不能证明未来收益。</span><a href="https://github.com/TravelStocks/A-Share-Hub/blob/main/frontier/study/method.md" target="_blank" rel="noopener" class="link"><svg><use href="#book"/></svg>方法与限制</a></div>`;
  }
  host.addEventListener('click',e=>{
    const btn=e.target.closest('button[data-lab]');
    if (!btn) return;
    const {lab,index}=btn.dataset;
    if (lab==='tab') tab=Number(index);
    if (lab==='method') method=Number(index);
    if (lab==='version') version=Number(index);
    paint();
    host.querySelector(`button[data-lab="${lab}"][data-index="${index}"]`)?.focus({preventScroll:true});
  });
  window.renderStudy=id=>{
    who=id;
    if (data) {paint();return;}
    if (!pending) pending=Promise.all(['report','sensitivity','posthoc-check'].map(async f=>{
      const response=await fetch('./study/'+f+'.json',{cache:'no-cache',signal:AbortSignal.timeout(20000)});
      if (!response.ok) throw new Error('HTTP '+response.status);
      return response.json();
    })).then(files=>{[data,boundary]=files;review=files[2].accounts;paint();}).catch(()=>{
      pending=null;
      host.innerHTML='<div class="sectionhead flex">回测检验暂未载入。<button type="button">重试</button></div>';
      host.querySelector('button').onclick=()=>window.renderStudy(who);
    });
  };
})();
