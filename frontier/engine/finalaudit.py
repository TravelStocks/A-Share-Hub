from tuning import *
from explain import *
import json,hashlib,shutil
def audit():
 doc=json.loads((out/'results.json').read_text(encoding='utf8'))
 x=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'))
 t=loadbars()
 summ=pd.read_csv(path/'quality.csv')
 assert len(summ)==723 and summ.bars.min()>200000
 # Only count full-scope days with a positive volume on the daily series.
 gaps=[];missing=0;eligible=0;obs=0
 for d in range(len(t)):
  i=d+offset
  isday=x['vol'][i]>0
  absent=isday&~(t[d,:,:,3]>0).any(axis=1)
  tradable=absent&np.isin(np.arange(N),np.unique(f['rank'][:,i-1,:]))
  for j in np.where(absent)[0]:gaps.append((dates[i].strftime('%Y-%m-%d'),'300114' if codes[j]=='302132' and dates[i]<pd.Timestamp('2025-02-17') else codes[j],int(tradable[j])))
  missing+=int(absent.sum());eligible+=int(tradable.sum());obs+=int(isday.sum())
 pd.DataFrame(gaps,columns=['date','code','prior_candidate']).to_csv(out/'gaps.csv',index=False)
 assert obs==summ.daily.sum()
 print('n',obs,'missing',missing,'prior candidates',eligible)
 dec=json.loads((path/'join.json').read_text())
 doc['notes'].append(f"有成交量的日线共 {obs:,} 个股票日，其中 {missing:,} 个整日缺少五分钟线，涉及前日候选 {eligible} 个股票日。未以全天收盘价补造入场。")
 hold=[]
 peak=0
 for key,m in doc['models'].items():
  df=pd.read_csv(out/(key+'-trials.csv'))
  assert len(df)==m['tested']
  both=(df.train_ret>=.018)&(df.valid_ret>=.018)&(df.train_dd>=-.04)&(df.valid_dd>=-.04)
  ok=(df.train_count>=22)&(df.valid_count>=22)&(df.train_dd>=-.04)&(df.valid_dd>=-.04)
  win=df[ok].sort_values('score',ascending=False,kind='stable').iloc[0]
  assert np.allclose(win[params].to_numpy(dtype=float),list(m['params'].values()))
  for name in ('train','valid'):
   assert abs(win[name+'_ret']-m['stats'][name]['ret'])<1e-9
  top=float(df.loc[ok,['train_ret','valid_ret']].min(axis=1).max())
  m['notes'].append(f"训练、验证两年均达到双目标的参数共 {int(sum(both))} 组。要求每年不少于 22 笔平仓且周均回撤达标后，按两年较低周均收益比较，最高值为 {top:+.3%}。实际入选依据综合风险评分。")
  print(key,'count',len(df),'both',int(sum(both)),'maxmin',top)
  failed=0;fills=0;ratios=[];susp=[]
  for a in m['trades']:
   j=codes.get_loc('302132' if a['code']=='300114' else a['code']);v=dates.get_loc(a['entry'][:10])
   w=dates.get_loc(a['exit'][:10]) if a['exit'] else D
   assert w>v
   assert a['weight']<=m['params']['weight']+.0001
   assert a['shares']%100==0 and (not a['code'].startswith('68') or a['shares']>=200)
   assert x['st'][v-1,j]==0
   # Independent audit of buy, sell, costs, split and daily range. Do not filter fills with end-of-day data.
   for which,k,price in [('entry',v,a['buy']),('exit',w,a['sell'])]:
    if k==D:continue
    fills+=1
    stamp=a[which][11:]
    idx=next(i for i in range(48) if clock(i)==stamp)
    obsprice=t[k-offset,j,idx,0]/100
    assert abs(obsprice-price)<.00001
    if not (x['lo'][k,j]-.011<=price<=x['hi'][k,j]+.011):failed+=1
   if w==D:continue
   fx=x['fac'][w,j]/x['fac'][v,j];ratios.append(fx)
   spent=a['buy']*a['shares'];returned=a['sell']*a['shares']*fx
   net=returned-max(5,returned*.0003)-returned*.00151-spent-max(5,spent*.0003)-spent*.00101
   assert abs(net-a['netYuan'])<.001
   if w-v>m['params']['hold']+1:susp.append((a['code'],w-v))
  print(key,'outside',failed,fills,'fx',max(ratios),'late',susp[:3])
  m['notes'].append(f"全期 {fills} 次买卖成交逐一对照对应日线，{failed} 次超出当日高低区间一分以上。每笔均来自实际存在的五分钟开价。")
  ch=json.loads((out/'sensitivity.json').read_text())[key]
  m['notes'].append(f"额外仓位压力测试只用前两年，未影响入选参数。{ch['tested']} 次重跑中有 {ch['passed']} 次满足两年双目标与笔数要求。较弱年份周均收益最高 {ch['best']:+.3%}，对应单股上限 {ch['weight']:.0%}，最差周内回撤 {ch['worst']:.2%}。")
  hold.append((key,int(sum(both)),top,failed,fills))
 (out/'results.json').write_text(json.dumps(doc,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
 (out/'audit.json').write_text(json.dumps(dict(duration=len(t),daily=obs,missing=missing,candidate_missing=eligible,dec=dec,audits=hold),indent=2))
if __name__=='__main__':audit()
