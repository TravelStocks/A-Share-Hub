"""Use the original nomination only once. If it fails, no alternative may be traded that day.
Supplementary after examining the weak-close diagnostic. All menu choices frozen before each test quarter."""
from cancel29 import *
budgetNames=['全部保留','站稳 ≥ 50%','再涨 ≥ 30%','转弱 ≤ 40%','复现 ≥ 40%','转弱不高于同段历史','强弱差不低于同段历史','强弱差 ≥ −10 个百分点','首次收过昨高即入池']
budgetNames+=[f'转弱 ≤ {c}%' for c in [30,35,45,50,55,60]]
budgetNames+=[f'转弱较同段历史上限 {c:+d} 个百分点' for c in [-10,-5,5,10]]
budgetNames+=['强弱差高于同段 5 个百分点','强弱差高于同段 10 个百分点','转弱与强弱差均通过','转弱或强弱差通过','再涨不低于同段历史','复现不低于同段历史','只保留首个公共池信号','首次入池后再次入选','剔除 09:35','首次后 10 分钟内','站稳高于同段历史','再涨 ≥ 25%','再涨 ≥ 35%','强弱差 ≥ −20 个百分点','强弱差 ≥ 0','转弱低且复现高','转弱低且站稳高']
def budget_arrays(a,sel):
 z,ix,tick,birth,pred,hist,*_=a
 v=sel[0];x,y,u,w=pred[v].T;h=hist[v];k=z[v,1];early=tick[v]==k
 prev=passed(a)[v].T;ok=prev[4];good=prev[5];adv=y-u-(h[:,1]-h[:,2])
 gates=[np.ones(len(v),bool),*prev,*[u<=c/100. for c in [30,35,45,50,55,60]],*[u-h[:,2]<=c/100. for c in [-10,-5,5,10]],adv>=.05,adv>=.1,ok&good,ok|good,y>=h[:,1],w>=h[:,3],early,~early,k>0,k-tick[v]<=2,x>=h[:,0],y>=.25,y>=.35,y-u>=-.2,y-u>=0,ok&(w>=h[:,3]),ok&(x>=h[:,0])]
 assert len(gates)==len(budgetNames)
 return np.where(np.asarray(gates),sel,-1).astype('i')
def apply(m,p,a,seq):
 z=seq27(m);cfg,pr,src,sel=assemble27(z,p)
 active=budget_arrays(a,sel)
 for lo,hi,row in seq:
  gate,rule,age,size,cap,stop=row
  z[lo:hi,4:]=[rule,age,size,cap,stop]
  cfg[lo:hi,5]=size;cfg[lo:hi,1]=cap;cfg[lo:hi,6]=stop
  sel[0,lo:hi]=active[gate,lo:hi]
 return z,(cfg,pr,src,sel)
def learnsize(m,p,a,ex):
 z=seq27(m);cfg,pr,src,sel=assemble27(z,p);tic=time.time()
 use=budget_arrays(a,sel)
 pred=use,np.tile(src[0,:,3],(len(use),1))
 g=np.array([[gate,rule,5,b,cap,stop] for gate,rule,b,cap,stop in itertools.product(range(len(budgetNames)),[0,1,6],[20,25,30,35,40,45,50,55,60,65,70,75,80,85,90],[1,2],[200,300,400,600])],'i')
 dyn=baseline(m)[0];who=names[m]
 def evaluate(lo,hi):
  return trial(lo,hi,g,pred,p[0],ex,dyn,np.array(primary,'i'))
 def best(u,n):
  ok,score=tests(u,n);c=g[:,0]
  opts=dict(risk=c>=0,weak=c==5,scale=c==0,cautious=(c>=0)&(g[:,3]<=45))
  out={}
  for tag,allowed in opts.items():
   valid=ok&allowed
   i=int(np.argmax(np.where(valid,score,-np.inf)))
   out[tag]=dict(plan=g[i].tolist() if valid.any() else None,train=u[i].tolist() if valid.any() else [],choices=int(allowed.sum()),passed=int(valid.sum()))
  return out
 def detail(row,lo,hi):
  rule,req=apply(m,p,a,[(start,T,row)])
  ss=[sim27(rule,p,ex,k,False,lo,hi,req) for k in scenes.values()]
  return [metrics26(v) for v in ss]
 result=dict(count=len(g),periods=[],early={},post={})
 for i,(lo,hi) in enumerate(zip(qs[8:-1],qs[9:])):
  left=max(start,lo-360);n=max(12,round(.06*(lo-left)))
  u=evaluate(left,lo)
  result['periods'].append(dict(first=date(left),last=date(lo-1),start=date(lo),end=date(hi-1),minN=n,methods=best(u,n)))
  print(who,date(lo),round(time.time()-tic,1),flush=True)
 for name,cut,end in [('early',48,anchor),('post',72,T)]:
  u=evaluate(start,end)
  ok,score=tests(u,cut)
  eligible=(u[:,0,3]>=cut)&(u[:,0,1]>=-.03)
  hits=eligible&(u[:,0,0]>=.018);all5=ok&(u[:,:,0].min(1)>=.018)
  ans=dict(qualified=int(eligible.sum()),hits=int(hits.sum()),all5=int(all5.sum()),minN=cut,eligible5=int(ok.sum()))
  for label,r in [('highest',np.where(eligible,u[:,0,0],-np.inf)),('robust',np.where(ok,score,-np.inf)),('floor',np.where(ok,u[:,:,0].min(1),-np.inf))]:
   i=int(np.argmax(r));assert np.isfinite(r[i])
   row=g[i].tolist();ans[label]=dict(plan=row,base=detail(row,start,end))
   np.testing.assert_allclose(ans[label]['base'][0][:3],u[i,0,:3],atol=1.e-11)
   if name=='early':ans[label]['hold']=detail(row,end,T)
   print(who,name,label,row,np.round(u[i,0,:3]*100,3),ans['hits'],ans['all5'],flush=True)
  ans['tested']=[]
  for row in g[hits].tolist():
   q=dict(plan=row,base=detail(row,start,end))
   if name=='early':q['hold']=detail(row,end,T)
   ans['tested'].append(q)
  result[name]=ans
 save(work/f'risk{m}.json',result)
 for tag in ['risk','weak','scale','cautious']:
  rule,req=alloc(m,p,a,result,tag)
  print(who,tag,np.round(np.array(metrics26(sim27(rule,p,ex,orders=req)))[[0,1,2,6,7]]*100,3),flush=True)
def alloc(m,p,a,result,tag):
 if tag.startswith('post'):seq=[(start,T,result['post'][tag[4:]]['plan'])]
 else:seq=[(l,h,u['methods'][tag]['plan']) for l,h,u in zip(qs[8:-1],qs[9:],result['periods'],strict=True) if u['methods'][tag]['plan'] is not None]
 return apply(m,p,a,seq)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle(m,engine);learnsize(m,p,a,ex);del p,a;gc.collect()
