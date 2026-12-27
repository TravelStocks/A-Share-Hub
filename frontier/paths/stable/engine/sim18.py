"""All variants use the same time-ordered execution and fee rules as the industry study."""
from select18 import *
import itertools
sys.path.insert(0,str(parent/'round16'))
from engine16 import run,describe,states,scenarios,njit,prange,px
weeks=((ds-ds[0]).days.to_numpy()+ds[0].day_of_week)//7
weeks=weeks.astype(np.int64)
primary=[0,10,11,3,12]
buys=['首根收线后','次根守住均价','收复首根高点','回试均价后收阳','早盘转强','守住首根收盘价']
# gate, weak, strong, reserved. Indexed from the first interval of the next session.
defenses=np.array([[1,0,0,0],[1,2,0,0],[1,42,0,0],[2,0,42,0],[3,0,42,0],[3,2,90,0],[1,90,0,0],[1,42,0,0]],'i')
stops=np.array([[0,0,0,0,0,1,0,0],[0,0,0,0,0,1,0,0],[0,0,0,0,0,1,0,0],[0,0,0,0,0,1,0,0],[0,0,0,0,0,1,0,0],[300,500,3,200,1,1,0,0],[250,400,3,200,1,2,12,0],[300,500,2,0,1,1,0,0]],'i')
sales=['次日开盘','次日 09:40','次日 14:30','收盘封板留至次日 14:30，否则次日开盘退出','收盘浮盈留至次日 14:30，否则次日开盘退出','收盘浮盈留至第二日 14:30，否则次日 09:40 退出。次日起亏 3% 或浮盈达 5% 后回落 2 个百分点就退出','第二日 14:30 退出。次日起连续两根亏 2.5%、浮盈达 4% 后回落 2 个百分点，或 10:30 起未盈利则提前退出','次日 14:30 退出。次日起亏 3% 退出，浮盈达 5% 先减半']
@njit(cache=True)
def signals(ids,tape):
 result=np.full((len(ids),6),-1,'i1')
 for i in range(len(ids)):
  d,_,j,_=ids[i]
  b=tape[d,j]
  first=b[0,3]/100.;high=b[0,1]/100.
  qty=float(b[0,4]);value=float(b[0,5]);result[i,0]=0
  for k in range(1,7):
   z=b[k];qty+=float(z[4]);value+=float(z[5])
   if z[4]<=0 or z[3]<=0 or qty<=0:continue
   last=z[3]/100.;mid=value*100./qty
   if k==1 and last>=mid:result[i,1]=1
   if result[i,2]<0 and last>high and last>=mid:result[i,2]=k
   if result[i,3]<0 and z[2]/100.<=mid*1.003 and last>=mid and z[3]>z[0]:result[i,3]=k
   if result[i,4]<0 and k>=2 and last>=mid and z[3]>b[k-1,3] and z[3]>z[0]:result[i,4]=k
   if k==1 and last>=first:result[i,5]=1
 return result
def data(snap,m):
 src=np.load(work/f'{snap}-{m}.npz')
 ids=src['ids'];env=src['env']
 cache=parent/'round3/cache' if snap=='base' else (parent/'round17/cache' if snap=='fix' else root/'clean/cache')
 tape=loadbars() if snap!='clean' else np.memmap(cache/'bars-all.i32',mode='r',dtype='i4').reshape((T,N,48,6))
 z=np.load(cache/'daily.npz');f=np.load(cache/'features.npz')
 fac=z['fac'].astype('f8');mark=z['cl'][offset:]
 ratio=fac[offset:]/fac[offset-1:-1]
 lots=np.where(codes.str.startswith('68'),200,100).astype('i')
 up=f['up'][offset:];dn=f['down'][offset:]
 g=z['groups'][offset-1:-1]
 trig=signals(ids,tape)
 return (ids,tape,ratio,lots,mark,up,dn,weeks,np.array([1.]),np.zeros(len(ids),'i1'),defenses,np.arange(len(ids),dtype='i4'),trig,np.array([.01]),g,env[:,0].copy()),src['win'],src['climate'],env
@njit(cache=True)
def prep(l,h,grid,win,climate):
 n=len(climate)
 cfg=np.empty((n,7),'i');protect=np.empty((n,8),'i')
 src=np.zeros((1,n,5),'i');picks=np.full((1,n),-1,'i')
 for d in range(l,h):
  x=grid[d if len(grid)>1 else 0]
  p,r,f,c,t,u,s,b,z=x
  cfg[d,0]=0;cfg[d,1]=z;cfg[d,2]=-1;cfg[d,3]=-1;cfg[d,4]=0;cfg[d,5]=s;cfg[d,6]=b
  protect[d]=stops[u]
  src[0,d,1]=t;src[0,d,3]=u
  if climate[d,c]:picks[0,d]=win[d,p,r,f]
 return cfg,protect,src,picks
@njit(cache=True,parallel=True)
def batch(l,h,grid,win,climate,s,k):
 z=np.empty((len(grid),34))
 for i in prange(len(grid)):
  cfg,protect,src,picks=prep(l,h,grid[i:i+1],win,climate)
  z[i]=run(l,h,cfg,protect,k,False,src,picks,*s)[0]
 return z
def simulate(a,plan,k=0,detail=False):
 s,w,c,_=a
 cfg,protect,src,picks=prep(start,T,plan,w,c)
 return run(start,T,cfg,protect,k,detail,src,picks,*s)
def path(seq):
 v=np.empty((T,9),'i')
 for x,l,h in zip(seq,qs[4:-1],qs[5:],strict=True):v[l:h]=x
 return v
if __name__=='__main__':
 t=time.time()
 a=data('fix',0)
 grid=np.array([[p,r,f,c,0,3,45,300,1] for p,r,f,c in itertools.product(range(4),range(24),range(10),range(10))],'i')
 print('load',len(grid),time.time()-t,flush=True)
 for n in [5,500,9600]:
  z=batch(start,T,grid[:n],a[1],a[2],a[0],0);print(n,time.time()-t,z[:,1].max(),flush=True)
  for k in (0,n-1):np.testing.assert_allclose(z[k],simulate(a,grid[k:k+1])[0])
