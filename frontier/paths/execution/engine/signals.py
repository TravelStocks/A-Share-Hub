"""The opening pick is frozen at 09:35. A later decision can only delay or cancel it."""
from baseline import *
fixed=[0,1,2,3,4,5,8,11,17,22,25,29,35,41]
gates=['仅等到时','站稳均价','收回首根收盘价','突破首根最高价','回踩日内均价后收回','缩量整理后收阳','回落 1% 后转强','回落 2% 后转强','放量突破前三根','窄幅横盘','个案确认','回到首根价之下','延续强势且未过热','沿均价上行']
# Each rule = condition, final confirmation bar, immediate-execution escape.
escape=['一律等待','首根偏离均价不超过 0.5% 立即入场','首根偏离均价不超过 1% 立即入场','首根偏离均价不超过 1.5% 立即入场','首根偏离均价超过 1% 立即入场','首根收在振幅上两成立即入场']
conditions=[(0,j,0) for j in fixed]+list(itertools.product(range(1,len(gates)),[2,5,11,22,41],range(len(escape))))
spec=np.array(conditions,'i')
def label(m,k):
 g,d,e=conditions[k]
 if not g:return '首根后立即下单' if not d else stamp(d+1)+' 定时下单'
 what=['守住首根低点后收复均价','回落蓄势后放量越过首根压力','缩量回试首根低点后站稳均价'][m] if g==10 else gates[g]
 return (escape[e]+'，否则' if e else '')+stamp(d+1)+' 前确认'+what+'（含该时点）'
@njit(cache=True)
def tests(m,b,g,up):
 # One pass. The value at bar t depends exclusively on bars 0..t.
 out=np.zeros((len(b),g),np.bool_)
 valid=np.zeros(len(b),np.bool_)
 op=b[0,0]/100.;hi=b[0,1]/100.;lo=b[0,2]/100.;base=b[0,3]/100.
 v0=float(b[0,4]);last=op;vwap=op
 vol=amount=0.;floor=lo;peak=hi;seen=False;px0=base
 for k in range(len(b)):
  o=b[k,0]/100.;h=b[k,1]/100.;low=b[k,2]/100.;c=b[k,3]/100.;v=b[k,4]
  if v<=0 or c<=0 or low<=0 or o<=0:continue
  valid[k]=True
  prior=vwap
  vol+=v;amount+=100.*b[k,5]
  floor=min(floor,low);peak=max(h,peak)
  vwap=max(floor,min(peak,amount/vol))
  if k==0:
   px0=vwap;last=c;continue
  above=c>=vwap
  green=c>o and c>last
  room=c<up-.005
  out[k,1]=above and c>=op
  out[k,2]=c>=base and c>o
  out[k,3]=c>hi and above
  out[k,4]=low<=vwap*1.002 and above and green
  out[k,5]=v<v0*.7 and green and above
  out[k,6]=floor<=base*.99 and green and c>=floor*1.005
  out[k,7]=floor<=base*.98 and green and c>=floor*1.005
  out[k,8]=c>np.max(b[max(0,k-3):k,1])/100. and v>1.15*np.mean(b[max(0,k-3):k,4]) and above
  out[k,9]=abs(c/base-1)<.005 and (h-low)/base<=.015
  if m==0:out[k,10]=floor>=lo and last<=prior and above and c>last
  elif m==1:out[k,10]=seen and c>hi and above and v>b[k-1,4] and green
  else:out[k,10]=lo*.995<=low<=lo*1.008 and v<v0 and green and above
  out[k,11]=c<base and c>lo
  out[k,12]=above and 1.<=c/base<=1.02 and c<vwap*1.015
  out[k,13]=prior<vwap and above and c>=last and low<=vwap*1.005
  if not room:out[k,:]=False
  if c<base or low<base*.994:seen=True
  last=c
 return out,valid,px0
@njit(cache=True)
def route(m,b,n,up,spec):
 ok,valid,px0=tests(m,b,n,up)
 results=np.full(len(spec),-1,np.int8)
 first=b[0,3]/100.;ext=first/px0-1.
 pos=(b[0,3]-b[0,2])/max(1,b[0,1]-b[0,2])
 for q in range(len(spec)):
  gate,k,mode=spec[q]
  if not gate:
   if k<len(b) and valid[k]:results[q]=k
  elif (1<=mode<=3 and ext<=mode*.005) or (mode==4 and ext>.01) or (mode==5 and pos>=.80):
   results[q]=0
  else:
   for t in range(1,min(k+1,len(b))):
    if ok[t,gate]:
     results[q]=t
     break
 return results
def compile_book(m):
 tic=time.time();data,_=prev11.expand(m)
 picks,ids,tape=data[:3];up=data[6]
 raw=np.unique(picks[picks>=0])
 indexes=np.full(len(ids),-1,'i');indexes[raw]=np.arange(len(raw))
 mat=np.full((len(raw),len(spec)),-1,np.int8)
 checks=0
 for i,row in enumerate(raw):
  d,u,j,_=ids[row]
  assert u==0
  b=tape[d,j,:42];limit=up[d,j]
  target=mat[i]=route(m,b,len(gates),limit,spec)
  if i%67==0:
   # Truncate all bars after the observation window, then reproduce every active and waiting trigger.
   for t in [1,2,3,6,12,23,31,41]:
    short=route(m,b[:t],len(gates),limit,spec)
    assert np.array_equal(short,np.where(target<t,target,-1))
    checks+=len(target)
 assert np.all(mat[:,0]==0)
 np.savez(work12/(names[m]+'-times.npz'),rows=raw,signals=mat)
 save(work12/(names[m]+'-prefix.json'),dict(events=len(raw),timings=len(spec),prefixChecks=checks))
 print(names[m],len(raw),mat.shape,checks,round(time.time()-tic,2),flush=True)
def corpus(m):
 base,keys=prev11.expand(m)
 arr=np.load(work12/(names[m]+'-times.npz'))
 rowmap=np.full(len(base[1]),-1,'i')
 rowmap[arr['rows']]=np.arange(len(arr['rows']))
 assert (rowmap[base[0][base[0]>=0]]>=0).all()
 return (*base,rowmap,arr['signals'],bands),keys
if __name__=='__main__':
 for m in range(3):compile_book(m)
