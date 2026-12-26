from replay import *
est=['早盘相对收益','尾盘相对收益','跑赢同批概率','综合分','保守分']
def describe(v):
 u,p,f,e,h,s=v
 return title(v).replace(ranks[f],est[f%5]+('，综合分 > 0.007' if f>=5 else ''))
@lru_cache(None)
def learned():
 return (np.load(out/'learned.npy'),*inputs()[1:])
def screen(m):
 v=variants(m);v=v[v[:,0]<4]
 l=int(ds.searchsorted('2023'));mid=int(ds.searchsorted('2023-07-01'))
 a=sweep(l,mid,v,.001,0,False,learned());b=sweep(mid,start,v,.001,0,False,learned())
 stress=sweep(l,start,v,.002,1,False,learned())
 ok=(a[:,6]>=15)&(b[:,6]>=15)&(a[:,2]>=-.04)&(b[:,2]>=-.04)
 grade=.4*np.minimum(score(a),score(b))+.2*(score(a)+score(b)+score(stress))
 grade[~ok]=-np.inf
 assert ok.any()
 order=np.argsort(-grade,kind='stable')
 np.savez(out/(masters[m]+'-mlfit'),v=v,a=a,b=b,stress=stress,grade=grade,order=order)
 i=order[0]
 print(m,len(v),sum(ok),describe(v[i]),np.round([a[i,1],b[i,1],stress[i,1]],5),flush=True)
 return dict(index=int(i),rule=v[i].tolist(),description=describe(v[i]),h1=stat(a[i]),h2=stat(b[i]),stress=stat(stress[i]),sha256=hashlib.sha256((out/(masters[m]+'-mlfit.npz')).read_bytes()).hexdigest())
def test(m):
 fit=np.load(out/(masters[m]+'-mlfit.npz'));v=fit['v']
 a=sweep(start,T,v,.001,0,False,learned())
 np.save(out/(masters[m]+'-mleval'),a)
 ok=(a[:,2]>=-.04)&(a[:,6]>=90)
 best=np.argmax(np.where(ok,a[:,1],-100))
 print(m,'test',np.round(a[fit['order'][0],:7],5),'best after',describe(v[best]),np.round(a[best,:7],5),'passes',sum((a[:,2]>=-.04)&(a[:,1]>=.018)),flush=True)
if __name__=='__main__':
 assert np.isfinite(np.load(out/'pred.npy')[np.load(out/'records.npy')[:,0]>=ds.searchsorted('2023')]).all()
 frozen={key:screen(m) for m,key in enumerate(masters)}
 (out/'mlfrozen.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=2),encoding='utf-8')
 for m in range(3):test(m)
