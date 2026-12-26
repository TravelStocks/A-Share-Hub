from evaluation import *
def small():
 z=np.zeros((1,16));z[0,1]=2;z[0,2]=0;z[0,13]=10
 orders=np.array([[0,-1,-1,-1]],'i')
 pol=np.array([[0,3,1],[0,0,0],[0,0,0],[0,0,0]],'i')
 tape=np.full((4,1,48,6),1000,dtype='i');tape[:,:,:,4]=1000000
 ratio=np.ones((4,1));up=np.full((4,1),11.);dn=np.full((4,1),9.);st=np.zeros((4,1))
 close=np.full((4,1),10.);g=np.ones((4,1),dtype='i')
 def go():
  return execute(0,0,4,.001,True,orders,pol,True,z,tape,ratio,np.array([100]),close,up,dn,g,st,np.array([0,0,0,1]),EXITS,SIZES)
 a,_,_,d,l=go()
 # A new quarter must not switch to a one-day exit while a two-day order is active.
 assert tuple(l[0,[1,8,9]])==(3.,2.,42.)
 tape[0,0,47,3]=950;tape[1,0,:,0]=900
 assert tuple(go()[4][0,[8,9,14]])==(2.,0.,1.)
 tape[1,0,:,0]=1000
 assert tuple(go()[4][0,[8,9,14]])==(1.,0.,1.)
 tape[0,0,3,0]=1100;assert len(go()[4])==0
 tape[0,0,3,0]=1000;st[0,0]=1;assert len(go()[4])==0
 st[0,0]=0;tape[0,0,47,3]=1000;ratio[1]=2;tape[1:,:,:,:4]=500;close[1:]=5;dn[1:]=4.5
 assert -130<go()[4][0,12]<0
 print('Microstructure and cross-quarter invariants passed.')
def chronology():
 verify()
 records=json.loads((path/'learning.json').read_text())
 assert len(records)==18 and all(rec['lastLabel']<rec['start'] for rec in records)
 z,tape,rat,lot,cl,up,dn,group,st,week,ex,sz=data()
 d=z[:,0].astype(int);j=z[:,2].astype(int);k=z[:,1].astype(int)
 assert (k>=2).all() and (k<=45).all()
 assert (abs(tape[d,j,k,3]*.01-z[:,13])<.00001).all()
 assert np.all(np.load(path/'daily.npz')['st'][offset+d-1,j]==0)
 for m,key in enumerate(KEYS):
  for l in (False,True):
   name=key+'-'+('learn' if l else 'rule')
   ch=json.loads((out/(name+'-choices.json')).read_text())
   idx,orders=choices(m,l)
   picks=np.load(path/(name+'-matrix.npy'))
   a,w,v,full,logs=execute(m,start,T,.001,True,orders,picks,True,*data())
   for c in ch:
    first=c['begin'];last=c['end']
    assert str(ds[first-1].date())==c['asOf'] and all((ds[first:last].to_period('Q')==c['q']))
    # Repeat trading until the quarter end with no later bars, closes or signals in the input.
    cut=len(z) # IDs remain those of original events, replace future rows with NaN sentinels.
    guard=z.copy();guard[d>=last]=np.nan
    dataCut=(guard,tape[:last],rat[:last],lot,cl[:last],up[:last],dn[:last],group[:last],st[:last],week[:last],ex,sz)
    path1=execute(m,start,last,.001,True,orders[:,:last],picks[:last],True,*dataCut)[3]
    assert np.allclose(path1,full[:last-start],atol=1e-7,rtol=0)
    hist=picks[first:first+1].copy();gridfile=np.load(path/(name+'-'+c['q']+'.npz'))
    assert c['chosen']==np.argmax(np.where(gridfile['eligible'],gridfile['score'],-np.inf))
    hist[0]=gridfile['grid'][c['chosen']]
    # Repeat choice metrics without using the next quarter's outcomes.
    s=execute(m,ds.get_loc(c['fromDay']),first,.001,False,orders,hist,False,*data())[0]
    assert np.max(np.abs(s-gridfile['metrics'][c['chosen'],:len(s)]))<1e-9
   print(name,'12 prefixes and 12 selections passed',flush=True)
if __name__=='__main__':small();chronology()
