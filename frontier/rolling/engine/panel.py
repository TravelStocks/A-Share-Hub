from evaluation import *
source=SOURCE/'results/results.json'
def stamp(d,k):
 h=570+int(k)*5+(90 if k>=24 else 0)
 return str(ds[int(d)].date())+f' {h//60:02d}:{h%60:02d}'
def describe(choice,patterns):
 mask=choice['mask'];g=choice['gate'];score=choice['cut']
 setup='、'.join(n for i,n in enumerate(patterns) if mask&(1<<i))
 b,rev,peer,trend,rank,end=FILTERS[g]
 gate=[f'上涨占比至少 {b:.0%}',f'排名前 {rank:g}']
 if rev>0:gate.append(f'较昨回升至少 {100*rev:g} 个百分点')
 if peer>0:gate.append(f'同业至少 {peer:g} 只走强')
 if trend:gate.append('昨日沪深 300 不低于二十日线')
 if end<45:gate.append('仅上午')
 if score is not None:gate.append(f'模型分数至少 {score*100:g}%')
 if choice['cash']:return ['本季暂停新增','历史评分入围条件未满足或入选组合周均收益不为正。','原有持仓仍按入场时的规则退出。','本季新增仓位为零。']
 hold=choice['holding'];sl,tp,age,k,trail,defend=EXITS[hold]
 text=f'止损 {sl:.1%}，止盈 {tp:.1%}。'
 if trail:text+=f'盈利达到 {trail:.1%} 后回落 {trail:.1%} 触发保护。'
 if defend:text+='次日 10 点起跌破成本和均价保护线也退出。'
 if age>0:text+=f'最迟买后第 {age:g} 个交易日 '+('10:00' if k==5 else '14:30')+' 发出卖单。'
 else:text='收盘安排下一交易日开盘退出，若跌停或无量则顺延。'
 w,total,lock=SIZES[choice['sizing']]
 pos=f'单股上限 {w:.0%}，总仓上限 {total:.0%}，周内回撤达到 {lock:.1%} 暂停新增。'
 return [setup,'，'.join(gate)+'。',text,pos]
def summarize(m,learning,patterns):
 key=KEYS[m];variant='learn' if learning else 'rule'
 name=key+'-'+variant
 stats,(a,wr,wd,days,log),ch,policy,groups=roll(m,learning)
 frozen=stat(roll(m,learning,False,.002)[1][0])
 assert days[:,3].min()>=-.0001
 assert all(ds[c['begin']-1].strftime('%Y-%m-%d')==c['asOf'] for c in ch)
 rows=[];z,tape,ratio,lot,close,up,dn,industry,st,*_=data()
 for l in log:
  d,k,j,s=l[:4].astype(int);e,h=l[8:10].astype(int)
  signal=z[s]
  assert int(signal[1])==k-1 and int(signal[0])==d and st[d,j]==0
  assert d>=start and l[5]>=lot[j] and l[5]%100==0 and l[5]<=tape[d,j,k-1,4]*.01
  assert l[4]==tape[d,j,k,0]/100 and l[4]<up[d,j] and l[4]>dn[d,j]
  assert policy[d,0]==l[16] and policy[d,1]==l[17] and policy[d,2]==l[18]
  assert l[6]<=SIZES[int(l[18]),0]+1e-6
  if e>=0:
   assert e>d and e<T and l[10]==tape[e,j,h,0]/100 and l[10]>dn[e,j]
   shares=l[5]*np.prod(ratio[d+1:e+1,j])
   pnl=shares*l[10]-l[4]*l[5]-l[11]-l[7]
   assert abs(pnl-l[12])<.00001
  code=codes[j];display=basic.stock_name[j]
  if code=='302132' and ds[d]<pd.Timestamp('2025-02-17'):code='300114';display='中航电测'
  rows.append(dict(q=str(quarters[d]),code=code,name=display,mode=patterns[int(signal[3])-1],signal_time=stamp(d,k) if k!=24 else stamp(d,23)[:-5]+'11:30',signal_close=signal[13],anchor=signal[12],breadth=signal[5],peers=int(signal[7]),rank=int(signal[4]+1),volume_ratio=signal[11],score=signal[15] if learning else '',entry=stamp(d,k),buy=l[4],shares=int(l[5]),weight=l[6],buy_cost=l[7],exit=stamp(e,h) if e>=0 else '',sell=l[10] if e>=0 else '',sell_cost=l[11] if e>=0 else '',net_yuan=l[12] if e>=0 else '',net=l[13] if e>=0 else '',reason=['仍持有','止损','止盈','移动保护','持有到期','均价保护'][int(l[14])]))
 trades=pd.DataFrame(rows)
 assert not trades.entry.str[:10].duplicated().any()
 trades.to_csv(out/(name+'-trades.csv'),encoding='utf-8-sig',index=False,float_format='%.10g')
 marks=pd.DataFrame(days,index=ds[start:],columns='equity current_dd week_dd cash exposure locked mdd closed opened wins'.split())
 marks.to_csv(out/(name+'-daily.csv'),index_label='date',float_format='%.10g')
 closed=marks.equity.resample('W-SUN').last().ffill()
 assert len(closed)==len(wr)==156
 assert np.allclose(closed/closed.shift(fill_value=CASH)-1,wr,atol=1e-10,rtol=0)
 assert np.allclose(marks.week_dd.resample('W-SUN').min().fillna(0),wd,atol=1e-11,rtol=0)
 assert abs(trades.net_yuan.astype(float).sum()+CASH-days[-1,0])<.01 or stats['open']
 pd.DataFrame(dict(monday=closed.index-pd.Timedelta(days=6),ret=wr,dd=wd,nav=closed.values/CASH)).to_csv(out/(name+'-weeks.csv'),index=False,float_format='%.10g')
 prior=CASH;done=0;qs=[]
 for c in ch:
  end=c['end']-start-1;s=c['stats']
  setup,gate,ex,pos=describe(c,patterns)
  rec=dict(q=c['q'],asOf=c['asOf'],trainRet=s['ret'],trainDd=s['dd'],trainCount=s['count'],ret=days[end,0]/prior-1,count=int(days[end,7]-done),setup=setup,gate=gate,exit=ex,position=pos,span=c['fromDay'],cash=c['cash'])
  prior=days[end,0];done=days[end,7];qs.append(rec)
 assert abs(np.prod([q['ret']+1 for q in qs])-1-stats['total'])<1e-9 and int(done)==stats['count']
 return dict(id=variant,name='模型辅助' if learning else '滚动规则',stats=stats,stress=frozen,quarters=qs)
def build():
 verify()
 x=json.loads(source.read_text(encoding='utf8'))
 repro=json.loads((path/'recheck.json').read_text())
 quality=pd.read_csv(path/'quality.csv').tail(723)
 coverage=pd.read_csv(path/'coverage.csv').tail(723)
 assert coverage.traded.sum()==coverage.hasBars.sum()==3717949
 assert coverage.bars.sum()==quality.bars.sum()
 x['bars']=int(coverage.bars.sum())
 x['notes']=[n for n in x['notes'] if not n.startswith(('有成交量','全期 ','2024 年训'))]+[
 '上方固定参数版按 2024 年训练、2025 年验证，2026 年独立回放。滚动版每季按当时已有数据选参，研究者此前已看过 2026 年结果。两个版本都保留，原站规则和账户均未修改。',
 f'补入中航电测缺失的 226 个分时交易日后，3,717,949 个有成交的股票日均有分时数据。其中 {coverage.has48.sum():,} 个有完整 48 根。上版的信号数、成交明细和统计不变。',
 f'可同时核对日收盘和末根分时收盘的股票日共 {quality.joint.sum():,} 个，其中 {quality.differs.sum():,} 个相差超过一分。盘中交易没有按事后价差过滤。']
 srcmodes=[['锚点回升','均价收复','首波突破'],['回踩再破','弱转强','尾盘回流'],['放量突破','缩量回踩','均价延续']]
 env=json.loads((out/'boundary.json').read_text())
 for m,key in enumerate(KEYS):
  model=x['models'][key]
  assert repro[key]['full']['changed']==0 and repro[key]['full']['maxDiff']<1e-10
  meta=json.loads((path/key/'meta.json').read_text(encoding='utf8'))
  modes=['原·'+s for s in srcmodes[m]]+meta['patterns']
  rules=meta['rules']
  rules[5]='当日买入最早次日退出。按入场时选定的方案，在止损、止盈、移动保护、均价失守或到期时发单，下一根可卖开价退出。跨季沿用原退出条件。'
  v=[dict(id='previous',name='上版固定参数',stats=model['stats']['full'])]
  v.extend([summarize(m,False,modes),summarize(m,True,modes)])
  best=max(r['ret'] for r in env if r['who']==key)
  both=sum(r['above'] for r in env if r['who']==key)
  text=f"把每套候选参数固定三年，仅作事后对照。在本轮 10,752 种配置中，{both} 种同时满足两项目标。要求全期平仓至少 48 笔且周均回撤不低于 −4% 时，最高周均收益为 {best:+.3%}。"
  model['rolling']=dict(patterns=meta['patterns'],variants=v,rules=rules,note=text)
 (out/'combined.json').write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
 for filename in ('coverage.csv','recheck.json','learning.json','coverage.json','modules.json'):
  (out/filename).write_bytes((path/filename).read_bytes())
 quality.to_csv(out/'quality.csv',index=False)
if __name__=='__main__':build()
