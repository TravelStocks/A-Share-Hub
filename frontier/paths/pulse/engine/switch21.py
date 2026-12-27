"""Trade changes of rule with one account. Do not splice together the realized returns of the selected sources."""
from walk21 import *
import policy20,csv
from common18 import basic
oldroot=past/'round20'
old=get(oldroot/'release/report.json')['models']
variants={'base20':'沿用第 20 轮','base21':'采用第 21 轮','recent':'近 13 周净收益','year':'近 52 周净收益','guarded':'近 26 周压力检验','stable':'近 52 周压力检验','plus':'近 52 周含防守方案'}
sources=['第 20 轮 · 逐季','第 21 轮 · 逐季','第 20 轮 · 两段均盈利','第 21 轮 · 先控回撤','第 21 轮 · 次日退出','暂停新仓']
specs=[(20,'walk'),(21,'walk'),(20,'confirm'),(21,'defense'),(21,'walkShort')]
def replay(m,s):
 key=names[m];local=get(work/f'walk{m}.json')
 p20=policy20.load20(m,s);p21=load21(m,s)
 rawKey=(ids[:,0].astype('int64')*12+ids[:,1])*N+ids[:,2]
 assert np.all(rawKey[1:]>rawKey[:-1])
 stream=[]
 for v,tag in specs:
  oldSource=v==20
  rules=old[key]['accounts'][tag]['quarters'] if oldSource else local[tag]
  p=p20 if oldSource else p21
  plan=path([a['plan'] for a in rules])
  cfg,pro,src,sel=(policy20.prep20 if oldSource else assemble)(start,T,plan,*p[1:])
  use=sel[0]>=0
  z=p[0][0][sel[0,use]]
  glob=np.searchsorted(rawKey,(z[:,0].astype('int64')*12+z[:,1])*N+z[:,2])
  np.testing.assert_array_equal(ids[glob],z)
  sel[0,use]=glob
  stream.append((cfg,src,sel))
 empty=cfg.copy();empty[:,0]=-1
 stream.append((empty,np.zeros_like(src),np.full_like(sel,-1)))
 s=list(s);s[0]=ids;s[9]=np.zeros(len(ids),'i1');s[10]=ends
 s[11]=np.arange(len(ids),dtype='i');s[12]=clock[ids[:,1],None].astype('i1')
 def simulate(plan,k,detail=False):
  cfg,src,sel=[a.copy() for a in stream[0]]
  for i,(c,y,z) in enumerate(stream):
   q=plan==i;cfg[q]=c[q];src[0,q]=y[0,q];sel[0,q]=z[0,q]
  return run(start,T,cfg,pro,k,detail,src,sel,*s)
 ref=np.empty((len(specs),5,156,2))
 for i in range(len(specs)):
  for j,k in enumerate(primary):ref[i,j]=np.column_stack(simulate(np.full(T,i,'i'),k)[1:3])
  if specs[i][0]==20:
   np.testing.assert_allclose(ref[i,0],old[key]['accounts'][specs[i][1]]['weekly'],atol=1.e-10)
 results={}
 with (pub/f'{key}-switch.csv').open('w',newline='',encoding='utf-8-sig') as file:
  out=csv.writer(file);out.writerow('方案 日期 时段 代码 证券名称 方向 股数 成交价 费用及滑点 剩余现金 开仓日 开仓规则'.split())
  for tag,title in variants.items():
   use=np.zeros(T,'i');log=[]
   for lo,hi in zip(qs[4:-1],qs[5:]):
    # Ignore the partial week at each decision, even if it contains earlier trading dates.
    end=int(weeks[lo]-weeks[start]);length=min(end,13 if tag=='recent' else 26 if tag=='guarded' else 52)
    stats=[];choice=0
    if length>=12:
     subset=ref[:5 if tag=='plus' else 2,:,end-length:end]
     r=subset[:,:,:,0];dd=subset[:,:,:,1]
     mean=r.mean(2);floor=mean.min(1);risk=dd.mean(2).min(1)
     drop=((r.sum(2)-r.max(2))/(length-1)).min(1)
     score=.45*floor+.35*drop+.20*mean.mean(1)+.06*risk
     allowed=(risk>=-.03)&(floor>0)&(drop>0)
     stats=np.column_stack([mean[:,0],floor,risk,drop,score,allowed]).tolist()
     if tag in ['recent','year']:choice=int(np.argmax(mean[:,0]))
     elif tag in ['guarded','stable','plus']:choice=int(np.argmax(np.where(allowed,score,-np.inf))) if allowed.any() else 5
    if tag[:4]=='base':choice=int(tag[-1])
    use[lo:hi]=choice
    log.append(dict(start=date(lo),end=date(hi-1),through=end,length=length,selected=choice,stats=stats))
   cases={}
   for desc,k in scenes.items():
    rr=simulate(use,k,k==0)
    cases[desc]=describe(rr[0])
    if k:continue
    weekly=np.column_stack(rr[1:3])
    if tag[:4]=='base':np.testing.assert_allclose(weekly,ref[int(tag[-1]),0])
    for d,k,j,side,want,qty,px,cost,cash,why,owner,at,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in rr[4]:
     out.writerow([title,date(int(d)),stamp(int(k)),str(codes[int(j)]),basic.stock_name.iloc[int(j)],['买入','分批卖','清仓'][int(why)],qty,px,cost,cash,date(int(owner)),sources[use[int(owner)]]])
   results[tag]=dict(cases=cases,quarters=log,weekly=weekly.tolist())
   print(key,tag,*[round(cases['normal'][a]*100,3) for a in ('ret','dd','total','mdd')],[z['selected'] for z in log],flush=True)
 return dict(ref=ref.tolist(),modes=results)
if __name__=='__main__':
 s=execution()
 result=dict(models={key:replay(m,s) for m,key in enumerate(names)},sources=sources,variants=variants)
 save(pub/'switch.json',result)
