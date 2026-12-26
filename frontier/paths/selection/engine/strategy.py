"""Candidate books shared by direct comparisons and past-only quarterly selectors."""
from opening import *
import itertools
styles=['高位换手','低位首板预备','领涨股回踩']
modules=['base','capital','peer','both','style','rank']
routes=['上轮排序','首根基础模型','加入股本与封板','加入同业与联动','合并特征','分系统训练','按日内名次训练','新模型等权','新旧共同排序']
sets=['首选形态','本系统全部形态']
climates=['不限市场','上涨占比≥45%','上涨占比≥55%且均涨<1.25%','上涨占比≥60%且均涨<1.75%','上涨占比≥50%且较昨提高≥5个百分点','沪深300昨在线上且上涨占比≥45%','上涨占比≥55%','上涨占比≥55%且均涨<2%']
screens=['不限个股','流通市值后半区','流通市值前半区','至少三种新排序排进前20%','当根成交额不低于3000万元']
book=np.array(list(itertools.product(range(len(sets)),range(len(routes)),range(len(climates)),range(len(screens)))),np.int32)
params=np.array(list(itertools.product(range(len(book)),range(6),range(4))),np.int32)
def label(m,rule):
 a,r,s=rule
 if a<0:return '暂停新增'
 p,flavor,regime,guard=book[a]
 return ' · '.join([styles[m] if not p else sets[p],routes[flavor],climates[regime],screens[guard],sales[r],f'预算{sizes[s]:.0%}'])
def keyindex(flavor,regime=2,p=0,guard=0):
 return int(np.flatnonzero((book==[p,flavor,regime,guard]).all(axis=1))[0])
def pickdata(m):
 return (np.load(build/(names[m]+'-chosen.npy')),*market_inputs())
def gate():
 env=np.load(out/'state.npz')['env'][:,0]
 br,avg,change,ma=env.T[:4]
 return np.array([br>=0,br>=.45,(br>=.55)&(avg<.0125),(br>=.60)&(avg<.0175),
   (br>=.50)&(change>=.05),(ma>0)&(br>=.45),br>=.55,(br>=.55)&(avg<.02)]).T
def scores(m):
 rows,ids,x,y,pred=source()
 capital=np.load(build/'capital.npz');peer=np.load(build/'peer.npz')
 assert np.array_equal(rows,capital['rows']) and np.array_equal(rows,peer['rows'])
 fresh=np.column_stack([np.load(build/(group+'-scores.npy'))[:,m] for group in modules])
 baseline=pred[:,1] if m==1 else (pred[:,:4]/scale).max(axis=1)
 cap=capital['x'][:,capital['names'].tolist().index('capPct')]
 # Use the recorded amount (hundreds of yuan). Reversing a float32 log loses exact threshold equality.
 amount=loadbars()[ids[:,0],ids[:,2],0,5].astype('f8')/1.e6
 return rows,ids,np.column_stack([baseline,fresh]),cap,amount
def ranked(sub):
 # competition ranks, averaging exact ties. Lowest rank number always wins, ties use original symbol order.
 q=len(sub);r=pd.DataFrame(sub).rank(ascending=False,method='average').to_numpy()
 fv=1-(r-1)/q
 boost=np.column_stack([sub,fv[:,1:].mean(axis=1),.5*fv[:,0]+.5*fv[:,1:].mean(axis=1)])
 return boost,(r[:,1:]<=np.ceil(.20*q)).sum(axis=1)
def screens_for(i,cap,amt,votes):
 return np.array([np.ones(len(i),bool),cap[i]<.50,cap[i]>=.50,votes>=3,amt[i]>=.30])
def compile_book(m):
 rows,ids,v,cap,amt=scores(m)
 days=ids[:,0];edge=np.searchsorted(days,np.arange(T+1))
 env=gate()
 chosen=np.full((len(sets),len(routes),len(climates),len(screens),T),-1,np.int32)
 counts=np.zeros((len(sets),len(screens),T),np.int32)
 for d in range(qs[0],T):
  l,h=edge[d:d+2];mask=(ids[l:h,3]>>(m*4))&15
  for p in range(2):
   idx=np.flatnonzero(mask if p else mask&1)+l
   if not len(idx):continue
   assert np.isfinite(v[idx]).all()
   top,votes=ranked(v[idx])
   for j,ok in enumerate(screens_for(idx,cap,amt,votes)):
    counts[p,j,d]=int(ok.sum())
    if not ok.any():continue
    ix=idx[ok][top[ok].argmax(axis=0)]
    chosen[p,:,:,j,d]=np.where(env[d],rows[ix,None],-1)
 r8=np.load(build8/(names[m]+'-picks.npy'))
 ref=entries.tolist().index([0,0,1 if m==1 else 3,2])
 assert np.array_equal(chosen[0,0,2,0],r8[ref])
 np.save(build/(names[m]+'-chosen'),chosen.reshape(-1,T))
 np.save(build/(names[m]+'-count'),counts)
 print(names[m],len(params),int((chosen[0,0,2,0,start:]>=0).sum()),counts[0,0,start:].sum(),flush=True)
if __name__=='__main__':
 for m in range(3):compile_book(m)
