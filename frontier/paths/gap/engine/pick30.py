"""One estimate per stock-day. Scheduling, approval and sizing never read realised outcomes."""
from fit30 import *
from decision29 import view29
from walk29 import grid
from price29 import sim29
actions=[
 ('原合成','沿用原合成分。'),('分差扣半倍','原合成扣除一半模型分歧。'),('分差扣一倍','原合成扣除模型分歧。'),('分差扣一点五倍','原合成扣除一点五倍模型分歧。'),
 ('低开风险低于历史','低开至少 2% 的预判概率不高于同段历史频率。'),
 ('隔夜均值高于历史','预判隔夜收益不低于同段历史均值。'),
 ('高低开差改善','高开概率减低开概率不低于同段历史差值。'),
 ('剔除大盘后改善','预判相对大盘的隔夜收益不低于同段历史均值。'),
 ('收盘与隔夜均改善','预判至收盘和隔夜的收益都不低于各自同段历史均值。'),
 ('收盘或隔夜改善','预判至收盘或隔夜的收益至少一项不低于各自同段历史均值。'),
 ('隔夜偏强','预判隔夜收益至少为 −0.25%。'),
 ('低开风险不超一成','低开至少 2% 的概率不超过 10%。'),
 ('低开风险不超两成','低开至少 2% 的概率不超过 20%。'),
 ('低开风险不超三成','低开至少 2% 的概率不超过 30%。'),
 ('隔夜与开盘后合计','预判隔夜收益与开盘至 10 点收益之和非负。'),
 ('合计预判为正','信号至收盘、隔夜和次日开盘至 10 点的预判收益相加为正。'),
 ('合计超过历史','三个时段的预判收益之和高于同期历史和。'),
 ('回避隔夜尾部','预判隔夜收益不低于 −0.75%。'),
 ('等待收盘走强','信号至收盘的预判收益不低于同段历史均值。'),
 ('转弱和低开双过滤','收盘转弱及低开概率均不高于同段历史频率。'),
 ('转弱或低开单项通过','收盘转弱及低开概率至少一项不高于同段历史频率。'),
 ('收盘转弱且隔夜均值改善','收盘转弱概率不高于同段历史频率，隔夜收益预判不低于同段历史。'),
 ('高开补偿低开','预判高开概率至少是低开概率的一半。'),
 ('波动收缩','预判高开和低开概率之和不高于同段历史。'),
 ('隔夜收益优先','原分为正的候选中按预判隔夜收益降序。'),
 ('低开风险优先','原分为正的候选中按预判低开概率升序。'),
 ('调整后隔夜优先','原分为正的候选中按相对大盘的隔夜预判降序。'),
 ('合计预判优先','原分为正的候选中按三个时段的预判收益之和降序。'),
 ('高低开差优先','原分为正的候选中按高开概率减低开概率降序。'),
 ('原分加隔夜优势','原分加预判隔夜收益相对同段历史的差额。'),
 ('原分加合计优势','原分加三个时段的预判收益相对同段历史的差额之和。'),
 ('原分加尾部优势','原分加同段历史低开概率减预判低开概率的 3%。'),
 ('扣分后隔夜改善','原合成分扣半倍分歧，隔夜收益预判不低于同段历史。'),
 ('扣分后尾部改善','原合成分扣半倍分歧，低开概率不高于同段历史。'),
 ('首次入池且尾部改善','仅首次入池，低开概率不高于同段历史。'),
 ('首次入池且隔夜改善','仅首次入池，隔夜收益预判不低于同段历史。'),
 ('首次入池且合计改善','仅首次入池，三个时段的预判收益之和高于同段历史。'),
 ('再次入池且尾部改善','首次入池后再次入池，低开概率不高于同段历史。'),
 ('再次入池且隔夜改善','首次入池后再次入池，隔夜收益预判不低于同段历史。'),
 ('再次入池且合计改善','首次入池后再次入池，三个时段的预判收益之和高于同段历史。'),
 ('开盘回升优先','原分为正的候选中按开盘至 10 点的预判收益降序。'),
 ('收盘承接优先','原分为正的候选中按预判信号至收盘收益降序。'),
 ('高开概率优先','原分为正的候选中按高开至少 2% 的预判概率降序。'),
 ('避开弱收和大幅低开','转弱概率不高于同段历史且预判低开概率不超过 30%。')]
titles,notes30=map(list,zip(*actions))
def flags30(fc,prev,weak,fresh):
 g,l,u,c,a,r=fc.T;G,L,U,C,A,R=prev.T
 low=l<=L;edge=g>=G;day=c>=C;both=c+g+a>C+G+A
 yes=np.ones(len(g),bool)
 valid=[yes]*4+[low,edge,u-l>=U-L,r>=R,day&edge,day|edge,g>=-.0025,l<=.1,l<=.2,l<=.3,g+a>=0,c+g+a>0,both,g>=-.0075,day,weak&low,weak|low,weak&edge,u*2>=l,u+l<=U+L]+[yes]*8+[edge,low,fresh&low,fresh&edge,fresh&both,~fresh&low,~fresh&edge,~fresh&both,yes,yes,yes,weak&(l<=.3)]
 assert len(valid)==len(titles)==44
 return np.stack(valid,axis=1)
@njit(cache=True)
def best30(z,fc,prev,valid,index,rank,lo,n):
 w=np.full((n,45,1,len(index),5),-1,'i')
 best=np.full((n,45,len(index),5),-1.e9,np.float64)
 for i in range(len(z)):
  d,k=z[i,0],z[i,1]
  if d<lo:continue
  g,l,u,c,a,r=fc[i];G,L,U,C,A,R=prev[i]
  for q in range(len(index)):
   if not valid[i,q]:continue
   for s in range(5):
    raw=rank[i,index[q],s]
    if raw<=0:continue
    v=float(raw)
    if q==24:v=g
    elif q==25:v=-l
    elif q==26:v=r
    elif q==27:v=c+g+a
    elif q==28:v=u-l
    elif q==29:v=raw+(g-G)
    elif q==30:v=raw+((c+g+a)-(C+G+A))
    elif q==31:v=raw+.03*(L-l)
    elif q==40:v=a
    elif q==41:v=c
    elif q==42:v=u
    if v>best[d,k,q,s]:best[d,k,q,s]=v;w[d,k,0,q,s]=i
 return w
def bundle30(m,engine):
 z,ix,tick,birth,pred,hist,unused,_,sc,rank,chosen=view29(m)
 f=np.load(work/'fc.npz');ids=f['ix'][ix];fc=f['pred'][ids];prev=f['prior'][ids]
 np.testing.assert_array_equal(data()[0][f['src'][ids]][:,[0,2]],z[:,[0,2]])
 weak=pred[:,2]<=hist[:,2]
 valid=flags30(fc,prev,weak,tick==z[:,1])
 index=np.zeros(len(titles),'i');index[:4]=np.arange(4);index[32:34]=1
 w=best30(z,fc,prev,valid,index,rank,start23,T)
 s=list(engine);s[0]=z;s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=clock[z[:,1],None].astype('i1')
 gates,_=flags(m,bars(),market()[:,:,0])
 return (tuple(s),w,np.ascontiguousarray(sc[:,index]),np.ascontiguousarray(chosen[:,index]),gates,order),(z,ix,ids,tick,fc,prev,weak,valid)
def frozen(m,r):
 z=seq27(m);z[:,1]=r
 return z
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle30(m,engine);check(m,p,ex)
  print(names[m],'reference OK',flush=True)
  for r in range(4,len(titles)):
   v=metrics26(sim27(frozen(m,r),p,ex))
   print(m,r,titles[r],v[4],np.round(np.array(v)[[0,1,2,6,7]]*100,3),flush=True)
  del p,a;gc.collect()
