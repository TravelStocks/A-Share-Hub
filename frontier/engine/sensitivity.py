from tuning import *
def challenge():
 result={};allrows=[]
 for m,key in enumerate(keys):
  df=pd.read_csv(out/(key+'-trials.csv'))
  ok=df[(df.train_count>=22)&(df.valid_count>=22)&(df.train_dd>=-.04)&(df.valid_dd>=-.04)].copy()
  ok['floor']=ok[['train_ret','valid_ret']].min(axis=1)
  cols=[p for p in params if p not in ('weight','gross')]
  best=ok.sort_values(['floor','score'],ascending=False).drop_duplicates(cols).head(100)
  rows=[]
  for p in best[params].to_numpy(dtype=float):
   for w,g in [(.12,.3),(.2,.5),(.35,.8),(.50,1.),(.7,1.),(.95,1.)]:
    q=p.copy();q[6]=w;q[7]=g
    a=run(m,q,*train)[0];b=run(m,q,*valid)[0]
    rows.append([key,*q,*a,*b])
  candidates=pd.DataFrame(rows,columns=['model']+params+['train_'+k for k in names]+['valid_'+k for k in names])
  candidates['floor']=candidates[['train_ret','valid_ret']].min(axis=1)
  candidates['ok']=(candidates.train_dd>=-.04)&(candidates.valid_dd>=-.04)&(candidates.train_count>=22)&(candidates.valid_count>=22)
  validset=candidates[candidates.ok]
  passed=int((validset.floor>=.018).sum())
  top=validset.sort_values('floor',ascending=False).iloc[0]
  result[key]=dict(tested=len(rows),passed=passed,best=float(top.floor),weight=float(top.weight),worst=float(min(top.train_worst,top.valid_worst)),mdd=float(min(top.train_mdd,top.valid_mdd)))
  allrows.append(candidates)
  print(key,result[key],flush=True)
 pd.concat(allrows,ignore_index=True).to_csv(out/'sensitivity.csv',index=False,float_format='%.9g')
 (out/'sensitivity.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':challenge()
