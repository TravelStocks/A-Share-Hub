from tuning import *
from explain import *
import shutil
def stats(a):
 r=dict(zip(names,a.tolist()))
 for k in ('weeks','count','denied','blockedBars','open'):r[k]=int(r[k])
 return r
def row(l,m,begin):
 d,k,j,pattern,rank=l[:5].astype(int)
 e=int(l[11]);sold=e>=0
 assert not sold or e>d
 assert k>0 and (l[8]%100==0)
 assert l[5]>=.28 and l[7]>0 and l[8]>0
 name=str(basic.stock_name[j])
 # Current ticker labels are used solely for display, never for ranking.
 def stamp(i,bar):return dates[offset+i].strftime('%Y-%m-%d')+' '+clock(bar)
 shown=str(codes[j])
 if shown=='302132' and dates[offset+d]<pd.Timestamp('2025-02-17'):shown,name='300114','中航电测'
 return dict(code=shown,name=name,entry=stamp(d,k),exit=stamp(e,int(l[12])) if sold else '',buy=l[7],sell=l[13] if sold else None,weight=l[9],net=l[16] if sold else None,reason=['尚未平仓','跌破止损','达到止盈','移动保护','持有期结束'][int(l[14])],signal=f'{pats[m][pattern-1]} · 前日第 {rank+1} 名，市场上涨占比 {l[5]:.1%}，同行另有 {int(l[6])} 股涨幅达到 2%，参考位 {l[18]:.2f} 元，收线 {l[19]:.2f} 元，量比 {l[20]:.2f}',shares=int(l[8]),buyCost=round(l[10],4),sellCost=round(l[17],4),netYuan=round(l[15],4) if sold else None)
def details(m,key,span,data,suffix=''):
 a,ws,days,log=data;lo,hi=span
 seq=dates[offset+lo:offset+hi]
 frame=pd.DataFrame(days,index=seq,columns='equity underwater weeklyDd cash exposure locked mdd'.split())
 frame.to_csv(out/(key+suffix+'-daily.csv'),index_label='date',float_format='%.10g',encoding='utf-8-sig')
 curve=[[d.strftime('%Y-%m-%d'),round(e/CASH,8),round(dd,8)] for d,e,dd in zip(seq,days[:,0],days[:,1])]
 trades=[row(l,m,lo) for l in log]
 pd.DataFrame(trades).to_csv(out/(key+suffix+'-trades.csv'),index=False,encoding='utf-8-sig',float_format='%.9g')
 weeks=pd.DataFrame(ws,columns=['return','max_drawdown','sessions','invested_closes'])
 weeks.insert(0,'monday',pd.date_range(seq[0]-pd.Timedelta(days=seq[0].dayofweek),periods=len(ws),freq='7D'))
 weeks['nav']=(1+weeks['return']).cumprod()
 weeks.to_csv(out/(key+suffix+'-weeks.csv'),index=False,float_format='%.10g',encoding='utf-8-sig')
 # Independent accounting checks, including completely closed weeks omitted by market calendars.
 wk=frame.equity.resample('W-SUN').last().ffill()
 assert np.allclose(wk.to_numpy()/CASH,weeks.nav,atol=1e-9,rtol=0)
 assert abs((wk/wk.shift(fill_value=CASH)-1).mean()-a[1])<1e-11
 assert sum(bool(t['exit']) for t in trades)==a[6]
 assert (frame.cash>=-1e-6).all()
 assert abs(sum((t['netYuan'] or 0) for t in trades)-a[5]*CASH)<.05 or a[13]>0
 assert np.all(days[:,6]<=days[:,1]+1e-8)
 assert frame.weeklyDd.resample('W-SUN').min().fillna(0).sub(ws[:,1]).abs().max()<1e-10
 return curve,trades
def bands(ws):
 # Illustrative circular moving-block bootstrap for mean, without multiple-testing correction.
 v=ws[:,0];n=len(v);rng=np.random.default_rng(42)
 ix=(rng.integers(n,size=(5000,(n+3)//4,1))+np.arange(4))%n
 dist=v[ix.reshape(5000,-1)[:,:n]].mean(axis=1)
 return np.quantile(dist,[.025,.975])
def main():
 frozen=json.loads((out/'frozen.json').read_text())
 quality=pd.read_csv(path/'quality.csv')
 result=dict(start='2024-01-02',end='2026-12-25',days=len(quality),bars=int(quality.bars.sum()),models={},notes=[
 '三个账户各以 10 万元独立起算。每周从前周末权益起算，纳入空仓周与整周休市，周内回撤按五分钟收线净值计算，取各周最大回撤的算术平均。',
 '2024 年训练，2025 年验证后冻结参数，2026 年单独检验。全期连续持仓，分期各自从现金起算，跨年交易和周数不能直接相加。',
 '公开项目启发的量化实验。行业替代题材，日内量价替代竞价及盘口，未还原本人实盘。股票名称来自代码快照，历史股票简称可能不同。',
 f'全期 {int(quality.joint.sum()):,} 个股票日可比较末根与日收盘，其中 {int(quality.differs.sum()):,} 个相差超过一分。未按事后差异筛掉交易。停牌、退市和数据缺失会影响结果。'])
 print(result['days'],result['bars'])
 for m,key in enumerate(keys):
  f=frozen[key];p=f['params']
  assert f['file_sha256']==hashlib.sha256((out/(key+'-trials.csv')).read_bytes()).hexdigest()
  orig=p.copy();orig[6:8]=base[m][6:8]
  sets={};more={}
  for label,span,param,slip in [('train',train,p,.001),('valid',valid,p,.001),('test',test,p,.001),('full',full,p,.001),('base',full,base[m],.001),('stress',full,p,.002),('cap',full,orig,.001)]:
   info=run(m,param,*span,slip=slip,detail=label in ('full','test'))
   a,ws,days,log=info;sets[label]=stats(a)
   if label in ('full','test'):
    curve,trades=details(m,key,span,info,'-test' if label=='test' else '')
    more['testCurve' if label=='test' else 'curve']=curve
    more['testTrades' if label=='test' else 'trades']=trades
    sets[label].update(bootstrap=bands(ws).tolist(),activeWeeks=int(sum(ws[:,3]>0)),targetWeeks=int(sum(ws[:,0]>=.018)),over=int(sum(ws[:,1]<-.04)))
   print(key,label,'weekly %.4f dd %.4f worst %.3f mdd %.3f total %.2f exits %d open %d'%(100*a[1],100*a[2],100*a[3],100*a[4],100*a[5],a[6],a[13]))
  x=sets['full'];h=sets['test']
  note=[f"全期 {x['activeWeeks']} 周有收盘持仓，{x['targetWeeks']} 周收益达到 1.8%，{x['over']} 周的周内回撤超过 4%。期末未平仓 {x['open']} 笔，按收盘估值。",f"样本外周均收益的四周分块重采样 95% 区间约为 {h['bootstrap'][0]:+.2%} 至 {h['bootstrap'][1]:+.2%}。区间只描述这段样本的波动，未校正多次尝试。",f"原仓位上限对照仅把单股和总仓上限还原到 {base[m][6]:.0%} 和 {base[m][7]:.0%}，其余沿用研究参数。默认参数也是量化替代版。"]
  result['models'][key]=dict(name=labels[m],subtitle=subtitles[m],dimensions=dims(m,p),stats=sets,tested=f['n'],params=dict(zip(params,p)),notes=note,**more)
 (out/'results.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
 shutil.copyfile(path/'quality.csv',out/'quality.csv')
if __name__=='__main__':main()
