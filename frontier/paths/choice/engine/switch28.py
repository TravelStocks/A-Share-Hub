"""Freeze R27 signal clock and sale plan before changing only identity. No dependence on fills."""
from rank28 import *
choices={'reference':'原首选','runner':'正分时改用第二名','only':'只留唯一正分','many':'至少两只正分才买','gap':'首选领先 25 基点','same':'顺序模型也排第一','veto':'顺序模型也给正分','vote':'五种排序投票','seq':'改用顺序合成首选','linear2':'改用顺序线性首选','first2':'改用首次训练首选','tree2':'改用顺序浅树首选','day2':'改用股票日合成首选'}
explain28=['保留原股票，不再比较新分数。','第二名为正分才直接选它，否则买原首选。','没有其他正分股票才买。','有正分备选才买原首选。','第二名与第一名差距不足 25 基点就放弃，只有一只候选时保留。','顺序合成也把原首选排在第一且给出正分才买。','顺序合成给原首选正分就保留。','原合成、顺序线性、顺序浅树、首次训练、股票日合成各投给原排序正分股票中自己最看好的一只。最高票相同按原分数，仍相同按原始顺序。','在原正分池里选顺序合成分最高者。','在原正分池里选顺序线性分最高者。','在原正分池里选首次训练分最高者。','在原正分池里选顺序浅树分最高者。','在原正分池里选股票日合成分最高者。']
alts={'seq':22,'linear2':20,'first2':26,'tree2':21,'day2':8}
def permutations(p,aux,z,lo=start,hi=T):
 cfg,protect,src,sel=assemble27(z,p)
 first,second,count,rank,ix=aux;ids=p[0][0];keys=ids[:,0]*45+ids[:,1]
 allp=np.tile(sel,(len(choices),1));record={}
 for d in range(lo,hi):
  i=sel[0,d]
  if i<0:continue
  k=ids[i,1];r,b=z[d,1],z[d,3];ref=src[0,d,3]
  s,t=np.searchsorted(keys,[d*45+k,d*45+k+1])
  ind=np.arange(s,t)
  group=ind[np.argsort(-rank[ind,r,b],kind='stable')]
  assert group[0]==i
  admitted=group[rank[group,r,b]>0]
  prior=group[1] if len(group)>1 else -1
  assert len(admitted)>=1
  runner=admitted[1] if len(admitted)>1 else -1
  # In this experiment, a stock is ranked at exactly the original exit.
  # The eligibility pool remains the original (potentially optimised-exit) positive set.
  current={a:admitted[np.argmax(rank[admitted,h,ref])] for a,h in alts.items()}
  pool=[admitted[np.argmax(rank[admitted,h,ref])] for h in (0,20,21,26,8)]
  vote=max(admitted,key=lambda j:pool.count(j))
  chosen22=ind[np.argmax(rank[ind,22,ref])]
  yes=rank[i,22,ref]>0
  distance=rank[i,r,b]-rank[prior,r,b] if prior>=0 else None
  allp[:,d]=[i,runner if runner>=0 else i,i if runner<0 else -1,i if runner>=0 else -1,i if distance is None or distance>=.0025 else -1,i if yes and i==chosen22 else -1,i if yes else -1,vote,*current.values()]
  record[d]=[len(ind),len(admitted),int(prior),float(distance) if distance is not None else None,int(chosen22),float(rank[i,22,ref]),[int(e) for e in pool]]
 return (cfg,protect,src,allp),record
def plan(m,p,aux,ex):
 test=seq27(m);book=permutations(p,aux,test)
 order,extras=book
 voted=order[-1].copy();learning=[]
 for lo,hi in zip(qs[4:-1],qs[5:]):
  first=max(start23,lo-360);z=plan27(m,test[lo])
  fixed,rec=permutations(p,aux,z,first,lo)
  sel=fixed[-1];sales=np.tile(fixed[2][0,:,3],(len(sel),1))
  params=np.column_stack([np.arange(len(sel)),np.tile(test[lo,4:],(len(sel),1))]).astype('i')
  u=trial(first,lo,params,(sel,sales),p[0],ex,baseline(m)[0],np.array(primary,'i'))
  cut=max(12,int(np.ceil(.6*u[0,:,3].min())))
  ok,score=tests(u,cut);ok[2:7]=False
  # Adaptive experiment permits identity swaps only. Otherwise retain the R27 nomination.
  j=int(np.argmax(np.where(ok,score,-np.inf))) if ok.any() else 0
  if not ok[j] or (ok[0] and score[j]<score[0]+.0005):j=0
  voted[0,lo:hi]=order[-1][j,lo:hi]
  learning.append(dict(first=date(first),last=date(lo-1),start=date(lo),end=date(hi-1),choice=list(choices)[j],minCount=cut,stats=u.tolist(),score=score.tolist(),allowed=ok.tolist()))
 out={tag:(*order[:3],order[-1][j:j+1]) for j,tag in enumerate(choices)}
 out['adaptive']=(*order[:3],voted[:1])
 return out,learning,extras
def checkall(m,p,aux,ex):
 z=seq27(m);u,records,facts=plan(m,p,aux,ex)
 for tag,orders in u.items():
  v=sim27(z,p,ex,orders=orders)
  other=orders[-1][0,start:]
  ref=u['reference'][-1][0,start:]
  print(names[m],tag,np.round(np.array(metrics26(v))[[0,1,2,6,7]]*100,3),int(v[0][6]),int(((other!=ref)&(other>=0)).sum()),int(((other!=ref)&(other<0)).sum()),flush=True)
 print(names[m],'learned',[i['choice'] for i in records],flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 for m in range(3):
  p,aux=load28(m,s)
  checkall(m,p,aux,ex);del p,aux;gc.collect()
