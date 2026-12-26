"""Cross-sectional ranking, conditional holding period and static pre-registered controls."""
from inputs import *
from train import qs
import itertools
from plans import env_gates,gates as oldgates,sizes,weeks,entries as oldentries
gate_numbers=[0,1,2,3,4,6,8]
filters=[oldgates[j] for j in gate_numbers]+['预计分 ≥ 0.004','预测为正且广度改善']
rankers=['隔夜分','次日下午分','多日分','择期分','短期与胜率','四期合成']
sales=['次日 09:30','次日 14:30','第 2 日 14:30','第 4 日 14:30','按预测择期','择期并跟踪回撤','次日 09:30','次日 09:40','次日 14:30','跌破开盘和均价','持强跟随']
# A holding period is chosen before entry. Longer positions compete on expected gain per unit of time and exposure.
scale=np.array([1,1.35,2,3.5])
entries=np.array(list(itertools.product(range(3),range(5),range(6),range(len(filters)))),dtype='i')
grid=np.array(list(itertools.product(range(len(entries)),range(6),range(4))),dtype='i')
def description(m,rule):
 i,r,w=rule
 if i<0:return '本季度暂停开仓'
 a,p,s,e=entries[i]
 return ' · '.join([stamp(clock[slots[a]]+1),titles[m*4+p] if p<4 else '四类合并',rankers[s],filters[e],sales[r],f'预算{sizes[w]:.0%}'])
def old_control(m):
 x=json.loads((dest/(names[m]+'-fixed.json')).read_text(encoding='utf8'))
 rules=np.full((T,3),-1,np.int32);selections=[]
 prior=np.load(out/(names[m]+'-first.npy'))
 for j,r in enumerate(x['quarters']):
  if r['index']<0:continue
  t,s,w=r['rule']
  assert oldentries[t,2]==0
  rules[qs[4+j]:qs[5+j]]=[len(entries)+j,s+6,w]
 return rules,np.vstack([prior[q['rule'][0]] if q['index']>=0 else np.full(T,-1,'i') for q in x['quarters']]),x['quarters']
def rank():
 rows,ids=select();n=len(rows)
 y=np.load(build8/'predictions.npy').astype(float)
 dt,slot,stock,mask=ids.T
 rates=y[:,:4]/scale
 horizon=np.argmax(rates,axis=1)
 due=np.full(len(read()[0]),-1,np.int8)
 due[rows]=horizon
 np.save(build8/'due',due)
 score=np.column_stack([y[:,0],y[:,1],.6*y[:,2]+.4*y[:,3],rates.max(axis=1),.5*y[:,0]+.5*y[:,1]+.03*(y[:,4]-.45),rates.mean(axis=1)])
 # break ties by original symbol order, matching the prior accounts
 env=np.load(out/'state.npz')['env'];masks=env_gates(env)[:,:,gate_numbers]
 keys=dt*S+slot
 edges=np.searchsorted(keys,np.arange(T*S+1))
 for m,key in enumerate(names):
  alg=np.full((3,5,6,len(filters),T),-1,'i')
  for d in range(qs[0],T):
   for a,u in enumerate(slots):
    l,h=edges[d*S+u:d*S+u+2]
    flags=(mask[l:h]>>(4*m))&15
    for p in range(5):
     avail=np.flatnonzero((flags&(1<<p)) if p<4 else flags)+l
     if not len(avail):continue
     picks=avail[score[avail].argmax(axis=0)]
     thresh=score[picks,np.arange(6)]
     valid=np.column_stack((np.broadcast_to(masks[d,u],(6,len(gate_numbers))),thresh>=.004,(thresh>0)&(env[d,u,2]>0)))
     alg[a,p,:,:,d]=np.where(valid,rows[picks,None],-1)
  ctrl,prior,_=old_control(m)
  book=np.vstack((alg.reshape(len(entries),T),prior))
  assert np.all(due[book[book>=0]]>=0)
  np.save(build8/(key+'-picks.npy'),book)
  print(key,len(grid),int((book>=0).sum()),flush=True)
if __name__=='__main__':rank()
