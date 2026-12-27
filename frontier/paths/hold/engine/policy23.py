"""R22 baseline, overnight selection controls and live T+1 sell checks."""
from engine23 import *
rankers=methods+['净分叠加隔夜预估','净分扣除低开风险','隔夜预估排序','收盘与隔夜合计','净分叠加持有预估']
gaps=['不限制隔夜','预估隔夜不低于 −0.2%','预估隔夜为正','预估隔夜高于 0.2%','急跌概率不超过 10%','急跌概率不超过 5%','隔夜为正且急跌概率不超过 10%','持有至次日开盘的预估合计为正','预估隔夜高于当时市场预估']
sells=['维持原计划','余下收益预估为负','余下收益预估低于 −0.2%','余下收益预估低于 0.2%','预估为负且跌破均价','连续两个观察点预估为负','低于开盘且低于均价','低开超 2% 后下行，或涨至少 3.5% 后跌破均价','预估低于 −0.1% 且当日下跌']
def compile23(m):
 z,x=data()
 a=np.load(cache22/f'policy{m}.npz');ix=a['ix'];b=np.load(work/'predict.npz')
 cond,style=allow(m,z,x,enriched(z,x))
 assert np.array_equal(ix,np.flatnonzero(cond[:,0]))
 z=z[ix];d,u,j,cat=z.T
 q=b['mix'][ix];gap=q[:,0];carry=q[:,1];prob=b['prob'][ix]
 prior=b['base'][d*12+u,0];risk=np.column_stack([gap,carry,prob,prior]).astype('f')
 score=a['scores'][:,0];chosen=a['choice'][:,0]
 adj=score[:,:4]/np.sqrt(np.array([1,1,1,2],'f'))
 order0=np.column_stack([score[:,:4],adj.max(1)])
 rank=np.stack([order0+gap[:,None],order0-.07*prob[:,None],
    np.broadcast_to(gap[:,None],order0.shape),np.broadcast_to((gap+carry)[:,None],order0.shape),
    order0+.6*(gap+carry)[:,None]-.03*prob[:,None]],axis=1)
 assert np.isfinite(rank[d>=start23]).all()
 w,r,count=best(z,cond[ix],rank,rank,style,start23,T)
 assert np.array_equal(count,a['count'])
 np.savez(work/f'picks{m}.npz',win=w,alt=r,risk=risk)
 print(names[m],len(ix),quant(gap[d>=start]),quant(prob[d>=start]),flush=True)
def load23(m,engine,stub=False):
 q=load22(m,engine);s=list(q[0])
 if stub:
  val=np.zeros((1,7,4),'f');inv=np.zeros(len(s[0]),'i')
  risk=np.zeros((len(s[0]),4),'f');w=q[1]
 else:
  b=np.load(work/f'picks{m}.npz')
  w=np.concatenate([q[1],b['win']],3)
  risk=b['risk']
  v=np.load(work/'sell.npz')
  keys=v['keys'];d,u,j,cat=s[0].T
  inv=np.searchsorted(keys[:,0]*N+keys[:,1],d*N+j).astype('i')
  assert np.array_equal(keys[inv],s[0][:,[0,2]])
  val=np.stack([v[k] for k in ['score','vw','ret','gap']],2).astype('f')
 s.extend([inv,val])
 return (tuple(s),w,*q[2:],risk)
@njit(cache=True)
def gate23(z,gate):
 gap,carry,prob,prior=z
 return (gate==0 or (gate==1 and gap>=-.002) or (gate==2 and gap>0) or (gate==3 and gap>.002)
    or (gate==4 and prob<=.1) or (gate==5 and prob<=.05) or (gate==6 and gap>0 and prob<=.10)
    or (gate==7 and gap+carry>0) or (gate==8 and gap>prior))
@njit(cache=True)
def assemble23(l,h,plan,w,score,chosen,passed,mask,risk):
 cfg=np.zeros((h,7),'i');protect=np.zeros((h,1),'i')
 src=np.zeros((1,h,5),'i');selected=np.full((1,h),-1,'i')
 for d in range(l,h):
  tm,p,r,b,c,a,budget,pause,cap,gate,sale=plan[d if len(plan)>1 else 0]
  cfg[d,1]=cap;cfg[d,2]=-1;cfg[d,3]=-1;cfg[d,5]=budget;cfg[d,6]=pause
  protect[d,0]=sale
  if budget==0:
   cfg[d,0]=-1
   continue
  for k in range(12):
   if not mask[tm,k] or not passed[d,k,c]:continue
   i=w[d,k,p,r,b];v=0 if r>=6 else r
   if i<0 or (a and score[i,v,b]<=levels[a]) or not gate23(risk[i],gate):continue
   selected[0,d]=i
   src[0,d,3]=b if b<4 else chosen[i,v]
   break
 return cfg,protect,src,selected
def replay(plan,p,kind=0,detail=False,l=start,h=T):
 cfg,protect,src,sel=assemble23(l,h,plan,*p[1:])
 return run23(l,h,cfg,protect,kind,detail,src,sel,*p[0])
def calendar(quarters):
 v=np.zeros((T,11),'i')
 for b,l,h in zip(quarters,qs[4:-1],qs[5:],strict=True):v[l:h]=b
 return v
def baseplan(m,tag='walk'):
 a=get(release22/'report.json')['models'][names[m]]['accounts'][tag]
 return calendar([q['plan']+[0,0] for q in a['quarters']])

@njit(cache=True,parallel=True)
def batch23(lo,hi,grid,s,w,score,chosen,passed,mask,risk,kind):
 z=np.empty((len(grid),11))
 for i in prange(len(grid)):
  cfg,protect,src,sel=assemble23(lo,hi,grid[i:i+1],w,score,chosen,passed,mask,risk)
  curve=run23(lo,hi,cfg,protect,kind,False,src,sel,*s)
  a=curve[0];weekly=curve[1]
  for j in range(8):z[i,j]=a[(1,2,4,6,8,5,7,3)[j]]
  best=-1.e5
  for j in range(len(weekly)-3):
   best=max(best,weekly[j]+weekly[j+1]+weekly[j+2]+weekly[j+3])
  z[i,8]=(weekly.sum()-best)/(len(weekly)-4)
  n=len(weekly)
  if n==104 or n==156:
   z[i,9]=min(weekly[:52].mean(),weekly[52:104].mean())
   if n==156:z[i,9]=min(z[i,9],weekly[104:].mean())
  else:z[i,9]=min(weekly[:n//2].mean(),weekly[n//2:].mean())
  z[i,10]=(weekly.sum()-weekly.max())/(len(weekly)-1)
 return z
