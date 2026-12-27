"""Paired rerun of the same opening rules, controlling all quarterly choices."""
from pathlib import Path as P
import sys,json,warnings
home=P(__file__).resolve().parent
sys.path.insert(0,str(home.parent/'round16'))
from ranks16 import *
report=old.get(dist/'report.json')
def init(m):
 a=Account(m,'walk',data16(m))
 early=a.orig.copy()
 assert a.pool==(0,1200) and not a.route[start:].any() and (a.cfg[start:,0]==0).all()
 return a
def raw(root,m):
 now=root==home
 raw=root/'build' if now else root/'round7/build'
 z=np.memmap(raw/'ids.i32',mode='r',dtype='i4').reshape(-1,4)
 even=np.flatnonzero(z[:,1]==0)
 ids=z[even]
 env=np.load(raw/'state.npz')['env'][:,0]
 markets=(env[:,0]>=.55)&(env[:,1]<.0125)
 sm=np.load(root/'round8/build/memory.npz')['rows']
 score=np.load(root/'round8/build/predictions.npy')[z[sm,1]==0].astype(float)
 np.testing.assert_array_equal(even,sm[z[sm,1]==0])
 v=score[:,:4]/np.array([1.,1.35,2.,3.5])
 prior=score[:,1] if m==1 else v.max(axis=1)
 due=v.argmax(axis=1).astype('i1')
 tape=old.loadbars()
 amt=tape[ids[:,0],ids[:,2],0,5].astype('f8')/1.e6
 fields={}
 for name in ('sector','core','fit'):
  p=root/'round16/build'/(name+'.npz')
  if not p.exists() and name=='fit':continue
  z0=np.load(p)
  np.testing.assert_array_equal(even,z0['rows'])
  if name!='fit':fields.update(dict(zip(z0['names'],z0['x'].T)))
  else:fields.update(dict(zip(['short','long','residual','gain'],z0['x'].T)))
 fields.update(prior=prior,cash=amt)
 for name in ('short','long','residual','gain','peer','slow','loss'):
  if name not in fields:fields[name]=np.full(len(ids),np.nan)
 gl,gate=screens(fields)
 assert gl==old.get(dist/'screen.json')['gates']
 cut=np.searchsorted(ids[:,0],np.arange(T+1))
 return even,ids,fields,gate,cut,due,markets,env
def choose(m,a,orig,now,tags):
 even,ids,f,gate,cut,due,markets,env=orig
 model=report['models'][names[m]]['accounts']
 picks=np.full((len(tags),T),-1,'i')
 first=np.full(T,-1,'i')
 mask=((ids[:,3]>>(4*m))&1)>0
 starts=qs[4:]
 sx=exclusions(m) if not now else {}
 for d in range(start,T):
  if not markets[d]:continue
  i,j=cut[d:d+2];ix=i+np.flatnonzero(mask[i:j]&(f['cash'][i:j]>=.12))
  if not len(ix):continue
  w=ix[np.argmax(f['prior'][ix])]
  if not now:
   assert a.orig[d]==even[w],(names[m],asday(d),a.orig[d],even[w])
  first[d]=w
  qi=np.searchsorted(starts,d,side='right')-1
  if d in sx:ix=ix[ids[ix,2]!=sx[d]]
  if not len(ix):continue
  with warnings.catch_warnings():
   warnings.filterwarnings('ignore',message='.*sample.*')
   scores=ranks(f,ix)
  for t,tag in enumerate(tags):
   q=model[tag]['quarters'][qi]
   assert q['pool']==[0,1200] and q['rule'][0]==0
   k,g,r=q['filter']
   # None of these ranks use the stage-9 extra forecasts or stage-11 quality model.
   assert r not in (14,18,26) and k in (0,1,2,3,4,5)
   good=ix[gate[ix,g]]
   best=good[np.argmax(scores[gate[ix,g],r])] if len(good) else -1
   live=w in ix
   use=w if live else -1
   hold=k==0 or (k in (1,2,5) and live and gate[w,g]) or (k in (4,5) and best<0)
   picks[t,d]=use if hold else -1 if k==1 else best
 if not now:np.testing.assert_array_equal(first[start:]>=0,a.primary[start:])
 return picks,first
def checks(m):
 a=init(m)
 tags=['original','leaders','confirm','backup','strong','relative','core','money','risk','safe','frozen']
 olddata=raw(home.parent,m)
 v,w=choose(m,a,olddata,False,tags)
 print('control',names[m],len(v),sum(w>=0),flush=True)
 for p,tag in zip(v,tags):
  q=old.get(dist/(names[m]+'-'+tag+'.json'))['daily']
  yy=[z[6] for z in q]
  zz=[str(codes[olddata[1][i,2]]) if i>=0 else '' for i in p[start:]]
  assert yy==zz,(tag,[(asday(i+start),x,y) for i,(x,y) in enumerate(zip(yy,zz)) if x!=y][:5])
 print('verified original picks',names[m],flush=True)
 return tags,a,olddata,v
if __name__=='__main__':
 for m in (0,1,2):checks(m)
