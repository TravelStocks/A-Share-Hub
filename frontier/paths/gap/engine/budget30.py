"""Allow the original choice only. The reference and weak-close controls stay unchanged.
The risk classes can change only the permitted fraction of equity on that date."""
from pick30 import *
checks=['低开风险不高于同段历史','隔夜不低于同段历史','剔除大盘后不低于历史','合计高于同段历史','低开风险不超 20%','隔夜至少 −0.75%','转弱概率不高于同段历史','低开和转弱均通过','低开或转弱至少一项通过','高低开差改善','昨日封板组正反馈','大盘上涨占比不低于 50%','三项至少两项通过','三项全部通过','三项至少一项通过','昨日封板组和大盘均通过','转弱和隔夜均通过','收盘至 10 点预判非负','只看收盘承接','低开风险不超 30%','全部通过']
notesRisk=['按首次入池预判低开至少 2% 的概率。','把预判的隔夜收益与历史平均比较。','按相对次日大盘开盘涨幅的预判。','信号至收盘、隔夜、开盘至 10 点三段预判相加。','首次预判低开至少 2% 的概率不超过两成。','首次预判隔夜收益至少为 −0.75%。','沿用上轮原时刻的收盘转弱过滤。','同时通过同段历史低开和转弱检查。','通过同段历史低开和转弱检查之一。','高开与低开概率之差不低于同段历史。','发出信号时昨日封板组至少 5 只，当前平均涨幅为正且相对开盘上涨。','发出信号时上涨超过 1 基点的股票至少一半。','低开风险、昨日封板组及大盘广度至少两项通过。','低开风险、昨日封板组及大盘广度三项通过。','低开风险、昨日封板组及大盘广度至少一项通过。','昨日封板组正反馈且大盘广度合格。','同段转弱和隔夜均值检查都通过。','隔夜和开盘至 10 点的预判收益相加非负。','预判至收盘收益不低于同段历史。','首次预判低开至少 2% 的概率不超过三成。','无条件保留原信号，作为等仓对照。']
controls=[0,1,2,3,4,6,7,8,10,11,12,13,14,15,16,17]
def condition(m,p,a):
 z,ix,ids,tick,fc,prev,weak,valid=a
 raw=seq27(m)
 req=assemble27(raw,p);sel=req[3][0];v=valid[sel];d=np.arange(T);k=z[sel,1]
 co=bars()[d,k,1];mood=(co[:,0]>=5)&(co[:,1]>0)&(co[:,3]>0)
 broad=market()[d,k,0]>=.5
 votes=mood.astype('i')+broad+v[:,4]
 con=np.vstack([v[:,4],v[:,5],v[:,7],v[:,16],v[:,12],v[:,17],weak[sel],v[:,19],v[:,20],v[:,6],mood,broad,votes>=2,votes==3,votes>=1,mood&broad,v[:,21],v[:,14],v[:,18],v[:,13],np.ones(T,bool)])
 assert con.shape==(len(checks),T) and len(notesRisk)==len(checks)
 return raw,req,con
def adjust(base,rows):
 rule,req,ok=base
 z=rule.copy();cfg,protect,src,sel=(q.copy() for q in req)
 for lo,hi,plan in rows:
  gate,cold,hot,slots,pause=plan
  pos=np.flatnonzero(sel[0,lo:hi]>=0)+lo
  coldDays=pos[~ok[gate,pos]]
  if hot>0:z[pos,6]=hot
  if cold<0:z[coldDays,6]=np.maximum(1,z[coldDays,6]//2)
  elif cold==0:sel[0,coldDays]=-1;z[coldDays,6]=0;cfg[coldDays,0]=-1
  else:z[coldDays,6]=cold
  if slots>0:z[lo:hi,7]=slots
  if pause>0:z[lo:hi,8]=pause
 cfg[:,5]=z[:,6];cfg[:,1]=z[:,7];cfg[:,6]=z[:,8]
 return z,(cfg,protect,src,sel)
@njit(cache=True,parallel=True)
def replay30(lo,hi,grid,con,base,request,s,ex,cases):
 out=np.zeros((len(grid),len(cases),11))
 for i in prange(len(grid)):
  gate,cold,hot,slots,pause=grid[i]
  cfg=request[0].copy();sel=request[3].copy()
  for d in range(lo,hi):
   if sel[0,d]>=0:
    if not con[gate,d] and cold==0:sel[0,d]=-1
    cfg[d,5]=hot if con[gate,d] else cold
   cfg[d,1]=slots;cfg[d,6]=pause
  review=base[:,4:6].copy()
  for j in range(len(cases)):
   curve=run26(lo,hi,cfg,review,ex[0],ex[1],request[1],cases[j],False,request[2],sel,*s)
   a,w=curve[0],curve[1];n=len(w)
   for col in range(8):out[i,j,col]=a[(1,2,4,6,8,5,7,3)[col]]
   best=-1.e5
   for k in range(n-3):best=max(best,w[k]+w[k+1]+w[k+2]+w[k+3])
   out[i,j,8]=(w.sum()-best)/(n-4)
   out[i,j,9]=min(w[:n//2].mean(),w[n//2:].mean())
   out[i,j,10]=w[-min(n,52):].mean()
 return out
riskNames={'risk':'逐季仓位 · 综合','equal':'逐季仓位 · 等额','half':'逐季仓位 · 减量','skip':'逐季仓位 · 取消','context':'逐季仓位 · 环境和低开','cautious':'逐季仓位 · 上限 45%','low':'逐季仓位 · 低开风险','reverse':'逐季反向检验 · 高风险加仓'}
def learn(m,p,a,ex):
 tic=time.time();base=condition(m,p,a)
 z,req,con=base
 grid=np.array([[g,u,v,c,r] for g,u,v,c,r in itertools.product(range(len(checks)),[0,10,20,25,35,45,55,70,85],[25,35,45,55,65,75,85,95],[1,2,3],[200,300,450]) if (g==20 and u==0) or (g<20 and v!=u)],'i')
 def run(lo,hi):
  return replay30(lo,hi,grid,con,z,req,p[0],ex,np.array(primary,'i'))
 gate,cold,hot,cap,pause=grid.T
 norm=(gate<20)&(hot>cold)
 pool=dict(risk=norm,equal=gate==20,half=norm&(cold>0),skip=norm&(cold==0),context=norm&np.isin(gate,[12,13,14]),cautious=norm&(hot<=45),low=gate==0,reverse=(gate<20)&(cold>hot))
 pool['low']&=norm
 def choose(q,cut):
  ok,score=tests(q,cut);ans={}
  for name,subset in pool.items():
   allow=ok&subset
   idx=np.argmax(np.where(allow,score,-np.inf))
   ans[name]=dict(plan=grid[idx].tolist() if allow.any() else None,train=q[idx].tolist() if allow.any() else [],passed=int(allow.sum()),number=int(subset.sum()))
  return ans
 result=dict(count=len(grid),periods=[])
 for lo,hi in zip(qs[8:-1],qs[9:]):
  left=max(start,lo-360);n=max(12,round(.06*(lo-left)));q=run(left,lo)
  result['periods'].append(dict(first=date(left),last=date(lo-1),start=date(lo),end=date(hi-1),minN=n,methods=choose(q,n)))
  print(names[m],date(lo),len(grid),round(time.time()-tic,1),flush=True)
 for end,tag,cut in [(anchor,'early',48),(T,'post',72)]:
  u=run(start,end);ok,score=tests(u,cut)
  allowed=(u[:,0,1]>=-.03)&(u[:,0,3]>=cut)
  hits=np.flatnonzero(allowed&(u[:,0,0]>=.018))
  ans=dict(minN=cut,qualified=int(allowed.sum()),hits=len(hits),hits5=int(np.sum(ok&(u[:,:,0].min(1)>=.018))),examples=[])
  for k,v in [('max',np.where(allowed,u[:,0,0],-np.inf)),('robust',np.where(ok,score,-np.inf)),('floor',np.where(ok,u[:,:,0].min(1),-np.inf))]:
   idx=int(v.argmax());assert np.isfinite(v[idx]);item=grid[idx].tolist()
   plan,ord0=adjust(base,[(start,T,item)])
   stats=metrics26(sim27(plan,p,ex,lo=start,hi=end,orders=ord0))
   np.testing.assert_allclose(stats[:3],u[idx,0,:3],atol=1.e-10)
   ans[k]=dict(plan=item,train=u[idx].tolist())
   if end<T:ans[k]['hold']=[metrics26(sim27(plan,p,ex,c,False,end,T,ord0)) for c in scenes.values()]
  for i in hits:
   item=grid[i].tolist();q,orders=adjust(base,[(start,T,item)])
   tr=[metrics26(sim27(q,p,ex,c,False,start,end,orders)) for c in scenes.values()]
   row=dict(plan=item,train=tr)
   if end<T:row['hold']=[metrics26(sim27(q,p,ex,c,False,end,T,orders)) for c in scenes.values()]
   ans['examples'].append(row)
  result[tag]=ans
  print(names[m],tag,len(hits),ans['max']['plan'],np.round(np.array(ans['max']['train'][0][:3])*100,3),flush=True)
 save(work/f'risk{m}.json',result)
 for tag in riskNames:
  plan,ord0=applyrisk(base,result,tag)
  print(names[m],tag,np.round(np.array(metrics26(sim27(plan,p,ex,orders=ord0)))[[0,1,2,6,7]]*100,3),flush=True)
def applyrisk(base,result,tag):
 if tag.startswith('post'):rows=[(start,T,result['post'][tag[4:]]['plan'])]
 else:rows=[(lo,hi,v['methods'][tag]['plan']) for lo,hi,v in zip(qs[8:-1],qs[9:],result['periods'],strict=True) if v['methods'][tag]['plan'] is not None]
 return adjust(base,rows)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle30(m,engine);learn(m,p,a,ex);del p,a;gc.collect()
