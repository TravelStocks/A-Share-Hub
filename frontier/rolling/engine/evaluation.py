from walk import *
def roll(m,learn,detail=True,slip=.001):
 key=KEYS[m]+'-'+('learn' if learn else 'rule')
 groups,orders=choices(m,learn)
 ch=json.loads((out/(key+'-choices.json')).read_text())
 matrix=np.load(path/(key+'-matrix.npy'))
 plan=execute(m,start,T,slip,detail,orders,matrix,True,*data())
 a=stat(plan[0])
 print(key,'week %.4f dd %.3f worst %.2f mdd %.2f total %.2f count %d open %d'%(a['ret']*100,a['dd']*100,a['worst']*100,a['mdd']*100,a['total']*100,a['count'],a['open']),flush=True)
 return a,plan,ch,matrix,groups
def verify():
 for n,v in json.loads((out/'locked.json').read_text()).items():
  p=(ROOT if n.endswith('.py') else out if n.endswith('.json') else path)/n
  assert hashlib.sha256(p.read_bytes()).hexdigest()==v
if __name__=='__main__':
 verify()
 for m in range(3):
  for l in [False,True]:roll(m,l)
