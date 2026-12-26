from engine import *
def sweep_all(m,subset=range(4)):
 a=data(m);begin=time.time();key=names[m]
 for scenario in subset:
  v=sweep(start,T,grid,scenario,a)
  good=(v[:,6]>=72)&(v[:,2]>=-.04)
  i=np.argmax(np.where(good,v[:,1],-np.inf))
  print(key,scenario,len(v),int(good.sum()),int(np.sum((v[:,1]>=.018)&(v[:,2]>=-.04))),i,description(m,grid[i]),v[i,:7].round(6),round(time.time()-begin,1),flush=True)
  np.save(out/(key+'-post'+str(scenario)),v)
if __name__=='__main__':
 for m in range(3):sweep_all(m)
