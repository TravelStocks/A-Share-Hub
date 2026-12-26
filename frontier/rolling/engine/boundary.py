from walk import *
def upper():
 result=[]
 for m,key in enumerate(KEYS):
  for learn in (False,True):
   groups,orders=choices(m,learn)
   grid=np.array(list(itertools.product(range(len(groups)),range(len(EXITS)),range(len(SIZES)))),np.int32)
   a=cv(m,start,T,orders,grid,*data())
   ok=(a[:,2]>=-.04)&(a[:,6]>=48)
   ids=np.flatnonzero(ok)
   best=int(ids[np.argmax(a[ids,1])])
   row=dict(who=key,algorithm='learn' if learn else 'rule',tried=len(grid),qualified=int(ok.sum()),above=int(((a[:,2]>=-.04)&(a[:,1]>=.018)).sum()),id=best,params=[*groups[grid[best,0]],*grid[best,1:].tolist()],**stat(a[best]))
   result.append(row); print(key,learn,'count',len(grid),row['above'],'max',row['ret'],'mdd',row['mdd'],flush=True)
   np.savez_compressed(path/(key+'-'+row['algorithm']+'-expost.npz'),metrics=a,grid=grid)
 (out/'boundary.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':upper()
