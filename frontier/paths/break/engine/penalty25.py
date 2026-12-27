"""Exploratory sensitivity study. No signal switching after observing an execution."""
from policy25 import *
from numba import set_num_threads
import csv,gc
multipliers=[0.,.125,.25,.375,.5,.625,.75,1.,1.25,1.5]
sizes25=[20,25,30,35,40,45,50,55,60]
def pack(m,engine):
 v=np.load(work/f'policy{m}.npz')
 s=list(engine);ix=v['ix'];a=np.load(work/'alpha.npz')
 z=data()[0][ix];d,u,j,age=z.T
 s[0]=z;s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=clock[u,None].astype('i1')
 prior=a['prior'][d*45+u];linear,tree,plain=a['pred'][ix].transpose(1,0,2)
 mix=.36*linear+.64*tree
 pred=mix[:,None,:]-np.asarray(multipliers,'f')[None,:,None]*np.abs(linear-tree)[:,None,:]+prior[:,None,:]
 adjust=pred/np.sqrt(np.array([1.,1.,1.,2.],'f'))
 chosen=adjust.argmax(axis=2).astype('i1')
 score=np.concatenate([pred,np.take_along_axis(pred,chosen[:,:,None],axis=2)],axis=2)
 rank=np.concatenate([pred,adjust.max(axis=2,keepdims=True)],axis=2)
 w,_,_=best(z,np.ones((len(z),1),bool),rank,score,v['style'],start23,T)
 old=v['win']
 for r,f in [(0,0),(4,5)]:
  np.testing.assert_array_equal(score[:,r],v['scores'][:,f]);np.testing.assert_array_equal(w[:,:,0,r],old[:,:,0,f])
 return tuple(s),w,score,chosen,environment()[m],order
def evaluate_case(pack,plan,l,h):
 out=[]
 for k in primary:
  q=calc(plan,pack,k,False,l,h);s=describe(q[0])
  out.append([s[a] for a in ['ret','dd','mdd','count','total','worst']]+[float((q[1].sum()-np.convolve(q[1],np.ones(4),'valid').max())/(len(q[1])-4))])
 return out
def choose(candidates,n):
 v=np.array(candidates)
 ok=(v[:,:,1].min(1)>=-.03)&(v[:,:,3].min(1)>=n)
 assert ok.any()
 floor=v[:,:,0].min(1);trim=v[:,:,6].min(1)
 score=.55*floor+.30*trim+.15*v[:,:,0].mean(1)+.012*v[:,:,2].min(1)
 return [int(np.argmax(np.where(ok,q,-np.inf))) for q in [v[:,0,0],score]]
def main():
 grid=np.array([[0,0,r,4,1,2,sz,300,2] for r in range(len(multipliers)) for sz in sizes25],'i')
 report=get(pub/'report.json')
 res=dict(multipliers=multipliers,sizes=sizes25,scenarios=list(scenes)[:5],models={},grid=grid[:,[2,6]].tolist())
 csvRows=[['系统','扣分倍数','单笔预算','阶段','成交情境','周均收益','周均回撤','全程最大回撤','清仓笔数','累计收益','最差周内回撤','去最佳连续四周后周均']]
 engine=execution();outcomes=[]
 for m,who in enumerate(names):
  p=pack(m,engine)
  pred=[];whole=[];validation=[]
  for j,row in enumerate(grid):
   plan=row[None,:]
   full=evaluate_case(p,plan,start,T);train=evaluate_case(p,plan,start,anchor);test=evaluate_case(p,plan,anchor,T)
   if row[6]==45 and row[2] in [0,4]:
    account=report['models'][who]['accounts']['fixed' if row[2]==0 else 'conservative']
    np.testing.assert_array_equal(np.column_stack(calc(plan,p,0)[1:3]),account['weekly'])
    for k,v in zip(list(scenes)[:5],full):
     a=account['stats'] if k=='normal' else account['scenario'][k]
     np.testing.assert_allclose(v[:5],[a[key] for key in ['ret','dd','mdd','count','total']],atol=1e-10)
   for label,vals in [('全期',full),('前104周',train),('后52周重启',test)]:
    for key,v in zip(['基准','买晚一根','卖晚一根','双晚一根','延迟后更新参照'],vals):
     csvRows.append([['乌江望月','比巴卜作手','来去由心'][m],multipliers[row[2]],row[6]/100.,label,key,*v])
   pred.append(train);whole.append(full);validation.append(test)
  keep=choose(pred,48)
  # Rerun best fixed and the comparator at matching late clock and adverse transaction assumptions.
  res['models'][who]=dict(train=pred,full=whole,hold=validation,picks=keep,retrospective=choose(whole,72))
  print(who,'picked',[(grid[i,[2,6]],np.round(np.asarray(validation[i])[0,:2]*100,4)) for i in keep],flush=True)
  del p;gc.collect()
 for stage,n in [('train',48),('full',72)]:
  sets=np.concatenate([np.array(row[stage]) for row in res['models'].values()],axis=1)
  both=(sets[:,:,0].min(1)>=.018)&(sets[:,:,1].min(1)>=-.03)&(sets[:,:,3].min(1)>=n)
  res[stage+'Shared']=choose(sets,n)[1];res[stage+'Hits']=int(both.sum())
  print(stage,'common',grid[res[stage+'Shared'],[2,6]],int(both.sum()),flush=True)
 save(pub/'penalty.json',res)
 with (pub/'penalty.csv').open('w',newline='',encoding='utf-8-sig') as f:csv.writer(f).writerows(csvRows)
if __name__=='__main__':main()
