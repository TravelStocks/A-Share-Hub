"""Rebuild the funded account after withholding extreme entry opportunities, never erase a calendar day."""
from export27 import *
def study(m,who,s,ex):
 f=get(pub/f'{who}.json');p,_=get27(m,s)
 out={};lines=[]
 for tag,item in f['accounts'].items():
  z=np.tile(baseline27,(T,1)).astype('i')
  z[start:]=np.array(item['plan'],'i')
  if item['action']=='scan':orders=assemble27(z,p)
  else:
   z2,orders=change(plan27(m,baseline27),p,z[start,2],item['action'])
   np.testing.assert_array_equal(z2[start:,6],z[start:,6])
  a=np.array(item['orders'])
  buys=[]
  for row in a[a[:,3]==0]:
   d,j=int(row[0]),int(row[2]);sales=a[(a[:,3]==1)&(a[:,10]==d)]
   if not len(sales) or sales[-1,9]!=2:continue
   pnl=(sales[:,5]*sales[:,6]-sales[:,7]).sum()-row[5]*row[6]-row[7]
   buys.append([d-start,code(j),str(basic.stock_name.iloc[j]),float(pnl),float(pnl/row[14]),int(sales[-1,0])-start])
  buys.sort(key=lambda r:-r[4])
  assert len(buys)==item['stats']['count']
  res=dict(top=buys[:5],loss=buys[-5:][::-1],tests=[])
  for cut,desc in [([], '原账户'),(buys[:1],'不做最大贡献一笔'),(buys[:3],'不做前三笔'),(buys[:5],'不做前五笔'),(buys[-1:],'不做拖累最大一笔'),(buys[-5:],'不做拖累最大五笔')]:
   new=[t.copy() for t in orders]
   for d,code0,*_ in cut:
    assert code(p[0][0][new[3][0,d+start],2])==code0
    new[3][0,d+start]=-1
   curves=[metrics26(sim27(z,p,ex,k,orders=new)) for k in primary]
   if not cut:np.testing.assert_allclose(curves,item['scenario'][:5],atol=1.e-10)
   res['tests'].append(curves)
   for scene,v in zip(scLabels,curves):lines.append([people[m],modes[tag],desc,'、'.join(date(d+start)+' '+c+' '+n for d,c,n,*_ in cut),scene,*v])
  if tag in ['joint','cross','tight','highest']:print(who,tag,buys[0][:3],np.round(np.array(res['tests'])[:4,0,0]*100,3),flush=True)
  out[tag]=res
 return out,lines
if __name__=='__main__':
 s=execution();ex=extra()
 rows=[['系统','方案','事后压力测试','不做的开仓日与代码','情境',*metricTitles]]
 result=dict(models={},tests=['保留全部交易','去掉贡献最大的一笔','去掉贡献最大的三笔','去掉贡献最大的五笔','去掉拖累最大的一笔','去掉拖累最大的五笔'])
 for m,who in enumerate(names):
  result['models'][who],q=study(m,who,s,ex)
  rows.extend(q);gc.collect()
 save(pub/'impact.json',result)
 table(pub/'impact.csv',rows)
