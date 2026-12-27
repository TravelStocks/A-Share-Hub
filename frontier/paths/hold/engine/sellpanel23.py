"""T+1 prefix-only features indexed by R22 candidate (day, security), independent of entry clock."""
from pathlib import Path
import os
import sys
import json
import argparse

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMBA_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
sys.path.insert(0,str(HERE.parent/"round22"))
import numpy as np
from numba import njit
import observe22 as src

BARS=np.array([0,2,5,11,22,29,38],dtype=np.int32)
NAMES="""ret vw gap move fade bounce peak trough barRet barRange speed3 speed6 worst aboveVW
volRatio pulse cash barCash share hitUp limitDist
peerRet peerBreadth peerStrong peerVW edge peerN peerMove marketRet marketBreadth
yRet yBody yVW yLock yHit r3 r10 yExpansion growth""".split()
FIELDS="""参考价以来涨幅|较累计成交均价|开盘缺口|较开盘|较盘中最高|较盘中最低|最高较参考价|最低较参考价|本根涨幅|本根振幅除以开盘|近三根涨幅|近六根涨幅|历次收线较当时高点最差值|守住动态均价的根数占比|累计股数比过去五交易日同刻均量|本根量比此前至多五根均量，首根比过去五日首根均量|累计成交亿元|本根成交亿元|累计股数除以昨日总股数|是否曾触理论涨停价|距理论涨停价|同业平均涨幅|同业上涨比例|同业涨幅至少2%比例|同业站上均价比例|个股涨幅减同业均值|有效同业数|同业开盘以来平均涨幅|全市场平均涨幅|全市场上涨比例|昨日涨幅|昨日开收盘收益|昨日收盘相对当日均价|昨日收盘封板|昨日曾触板|截至昨日近三日复权收益|截至昨日近十日复权收益|昨日成交额除以截至昨日五日均额|创业板或科创板""".split("|")
assert len(NAMES)==len(FIELDS)==39
DEST=HERE/"build/sellpanel.npz"
META=HERE/"release/sellpanel.json"


@njit
def one_day(b,ref,groups,use,growth,prior,history,symbols,marks):
    """Only the supplied prefix is addressable. Never inspect a later bar to reject an earlier signal."""
    n=len(b)
    valid=use.copy()
    state=np.zeros((n,10))
    bygroup=np.zeros((int(groups.max())+1,6))
    volume=np.zeros((n,len(marks)))
    out=np.full((len(symbols),len(marks),39),np.nan,dtype=np.float32)
    slot=0
    for k in range(b.shape[1]):
        emit=k==marks[slot]
        if emit:
            bygroup[:,:]=0.
            total=0
            adv=0
            mean=0.
        for j in range(n):
            if not valid[j]:continue
            o,h,l,c,v,a=b[j,k]
            z=state[j]
            if k==0:
                z[0]=l
                z[1]=h
                z[9]=np.floor(ref[j]*(1.2 if growth[j] else 1.1)+.50001)
            if l<=0 or min(c,o)<l or max(o,c)>h or v<=0 or a<=0 or h>z[9] or l<np.floor(
                    ref[j]*(.8 if growth[j] else .9)+.50001):
                valid[j]=False
                continue
            z[0]=min(z[0],l)
            z[1]=max(z[1],h)
            z[2]+=v
            z[3]+=a
            z[4]=max(z[0],min(z[1],z[3]*10000./z[2]))
            z[5]+=int(c>=z[4])
            z[6]=min(z[6],c/z[1]-1.)
            z[7]=c/ref[j]-1.
            z[8]=c/b[j,0,0]-1.
            if emit:
                volume[j,slot]=z[2]
                g=bygroup[groups[j]]
                g[0]+=1
                g[1]+=z[7]
                g[2]+=int(c>ref[j])
                g[3]+=int(100*c>=102*ref[j])
                g[4]+=int(c>=z[4])
                g[5]+=z[8]
                total+=1
                adv+=int(c>ref[j])
                mean+=z[7]
        if not emit:continue
        for i in range(len(symbols)):
            j=symbols[i]
            if not valid[j]:continue
            z=state[j]
            g=bygroup[groups[j]]
            peers=g[0]-1
            if peers<4 or np.min(history[:,j,slot])<=0 or not np.isfinite(prior[i]).all():continue
            o,h,l,c,v,a=b[j,k]
            op=b[j,0,0]
            x=out[i,slot]
            x[0]=z[7]
            x[1]=c/z[4]-1.
            x[2]=op/ref[j]-1.
            x[3]=z[8]
            x[4]=c/z[1]-1.
            x[5]=c/z[0]-1.
            x[6]=z[1]/ref[j]-1.
            x[7]=z[0]/ref[j]-1.
            x[8]=c/o-1.
            x[9]=(h-l)/o
            x[10]=c/(b[j,k-3,3] if k>=3 else op)-1.
            x[11]=c/(b[j,k-6,3] if k>=6 else op)-1.
            x[12]=z[6]
            x[13]=z[5]/(k+1)
            x[14]=z[2]/np.mean(history[:,j,slot])
            x[15]=v/(np.mean(b[j,max(0,k-5):k,4]) if k else np.mean(history[:,j,slot]))
            x[16]=z[3]/1.e6
            x[17]=a/1.e6
            x[18]=z[2]/prior[i,0]
            x[19]=int(z[1]>=z[9])
            x[20]=c/z[9]-1.
            x[21]=(g[1]-z[7])/peers
            x[22]=(g[2]-int(c>ref[j]))/peers
            x[23]=(g[3]-int(100*c>=102*ref[j]))/peers
            x[24]=(g[4]-int(c>=z[4]))/peers
            x[25]=z[7]-x[21]
            x[26]=peers
            x[27]=(g[5]-z[8])/peers
            x[28]=mean/total
            x[29]=adv/total
            x[30:39]=prior[i,1:]
        slot+=1
    return out,volume


def load():
    z=src.data()[0]
    pairs=z[:,[0,2]]
    keys,inv=np.unique(pairs,axis=0,return_inverse=True)
    assert np.array_equal(keys[inv.ravel()],pairs)
    assert (np.diff(keys[:,0]*src.N+keys[:,1])>0).all()
    with np.load(src.cache/"daily.npz") as d,np.load(src.cache/"features.npz") as f:
        daily={k:d[k][src.offset:] for k in ("op","cl","vol","amt","fac","groups","st")}
        daily.update({k:f[k][src.offset:] for k in ("ref","hit","lmt","change","vwap")})
        daily["growth"]=f["growth"]
    return len(z),keys,daily,src.tape19()


def inputs(day,d,symbols):
    cl,fac=day["cl"],day["fac"]
    ref=np.floor(100.*(cl[d]*fac[d]).astype("f4")/fac[d+1]+.50001)
    groups=day["groups"][d]
    use=(ref>0)&np.isfinite(ref)&(groups>0)&(day["st"][d]==0)
    assert np.all(np.abs(ref[use]-100.*day["ref"][d+1,use])<.01)
    j=symbols
    prev=cl[d,j].astype("f8")
    growth=day["growth"]
    adj=prev*fac[d,j]
    prior=np.column_stack([day["vol"][d,j],day["change"][d,j],prev/day["op"][d,j]-1.,
        prev/day["vwap"][d,j]-1.,day["lmt"][d,j],day["hit"][d,j],
        adj/(cl[d-3,j]*fac[d-3,j])-1.,adj/(cl[d-10,j]*fac[d-10,j])-1.,
        day["amt"][d,j]/day["amt"][d-4:d+1,j].mean(0,dtype="f8"),growth[j]])
    prior[prior[:,0]<=0,0]=np.nan
    return ref,groups,use,growth,prior


def build(keys,day,tape):
    result=np.full((len(keys),len(BARS),len(NAMES)),np.nan,"f4")
    edge=np.searchsorted(keys[:,0],np.arange(src.T+1))
    memory=np.zeros((5,src.N,len(BARS)))
    for d in range(int(keys[0,0])-5,src.T-1):
        loc=slice(edge[d],edge[d+1])
        stocks=keys[loc,1]
        values,volume=one_day(tape[d+1,:,:BARS[-1]+1],*inputs(day,d,stocks),memory,stocks,BARS)
        result[loc]=values
        memory[d%5]=volume
        if d%300==0:print("through",src.date(d),flush=True)
    valid=np.isfinite(result).all(2)
    assert np.isnan(result[~valid]).all()
    assert not valid[keys[:,0]==src.T-1].any()
    assert not (valid[:,1:]&~valid[:,:-1]).any()
    assert result.dtype==np.float32 and valid.any()
    pending=DEST.with_name("sellpanel23.pending.npz")
    np.savez(pending,keys=keys,x=result,valid=valid,names=np.array(NAMES),bars=BARS)
    pending.replace(DEST)
    print("ready",result.shape,valid.sum(0).tolist(),flush=True)
    return result,valid


def reference(day,d,symbols,frames):
    """NumPy-only cross-check. frames contains six trading days and ends exactly at the tested close."""
    assert len(frames)==6
    available=[]
    # Rebuild previous volume from scratch, with no ring buffer and no future columns.
    for t,b in enumerate(frames,d-4):
        group=day["groups"][t-1]
        ref=np.rint(day["ref"][t].astype(float)*100)
        grow=day["growth"]
        hi=np.floor(ref*np.where(grow,1.20,1.10)+.50001)
        lo=np.floor(ref*np.where(grow,.80,.90)+.50001)
        ok=(day["st"][t-1]==0)&(day["cl"][t-1]>0)&(ref>0)&(group>0)
        o,h,l,c,v,a=b.transpose(2,0,1)
        ok &= ((l>0)&(l<=o)&(l<=c)&(h>=o)&(h>=c)&(v>0)&(a>0)&
               (h<=hi[:,None])&(l>=lo[:,None])).all(1)
        available.append(np.where(ok,v.sum(1),np.nan))
    sample=np.asarray(available)
    out=np.full((len(symbols),len(NAMES)),np.nan,dtype=np.float32)
    with np.errstate(divide="ignore",invalid="ignore"):
        close=c[:,-1]
        start=o[:,0]
        ret=close/ref-1
        move=close/start-1
        mid=np.clip(a.sum(1)*10000./v.sum(1),l.min(1),h.max(1))
        allret=ret[ok].mean()
        allup=(ret[ok]>0).mean()
    for i,j in enumerate(symbols):
        if not np.isfinite(sample[:,j]).all():continue
        peer=(group==group[j])&ok
        peer[j]=False
        if peer.sum()<4:continue
        ss=frames[-1,j].astype(float)
        op,high,low,cl,vol,cash=ss.T
        peak=np.maximum.accumulate(high)
        trough=np.minimum.accumulate(low)
        vw=np.clip(10000.*cash.cumsum()/vol.cumsum(),trough,peak)
        price=cl[-1]
        last=day["cl"][d,j].astype(float)
        adj=day["cl"][d-10:d+1,j]*day["fac"][d-10:d+1,j]
        pr=ret[peer].mean()
        level=[
            ret[j],price/vw[-1]-1,op[0]/ref[j]-1,move[j],price/peak[-1]-1,price/trough[-1]-1,
            peak[-1]/ref[j]-1,trough[-1]/ref[j]-1,price/op[-1]-1,(high[-1]-low[-1])/op[-1],
            price/(cl[-4] if len(cl)>3 else op[0])-1,price/(cl[-7] if len(cl)>6 else op[0])-1,
            (cl/peak-1).min(),(cl>=vw).mean(),vol.sum()/sample[:-1,j].mean(),
            vol[-1]/(vol[-6:-1].mean() if len(vol)>1 else sample[:-1,j].mean()),
            cash.sum()/1.e6,cash[-1]/1.e6,vol.sum()/day["vol"][d,j],
            peak[-1]>=hi[j],price/hi[j]-1,pr,(ret[peer]>0).mean(),
            (100*close[peer]>=102*ref[peer]).mean(),(close[peer]>=mid[peer]).mean(),
            ret[j]-pr,peer.sum(),move[peer].mean(),allret,allup,
            day["change"][d,j],last/day["op"][d,j]-1,last/day["vwap"][d,j]-1,
            day["lmt"][d,j],day["hit"][d,j],adj[-1]/adj[-4]-1,adj[-1]/adj[-11]-1,
            day["amt"][d,j]/day["amt"][d-4:d+1,j].mean(dtype=float),grow[j]]
        if np.isfinite(level).all():out[i]=level
    return out


def audit(n,keys,day,tape):
    with np.load(DEST) as z:
        x=z["x"];valid=z["valid"]
        assert np.array_equal(z["keys"],keys) and np.array_equal(z["bars"],BARS)
        assert z["names"].tolist()==NAMES
        assert np.array_equal(valid,np.isfinite(x).all(2)) and np.isnan(x[~valid]).all()
    d,j=keys.T
    calendar=sorted(set(np.linspace(d[0],src.T-2,15,dtype=int).tolist()+
                        [int(k) for k in np.argsort(np.bincount(d[valid[:,2]&~valid[:,3]]))[-5:]]))
    calendar=[i for i in calendar if i>=d[0] and np.any(d==i)]
    diffs=np.zeros(len(NAMES))
    checks=0;invalid=0
    for date in calendar:
        rows=np.flatnonzero(d==date)
        for slot,k in enumerate(BARS):
            cut=tape[date-4:date+2,:,:k+1].copy()
            expected=reference(day,date,j[rows],cut)
            actual=x[rows,slot]
            np.testing.assert_allclose(actual,expected,atol=2e-7,rtol=1e-7,equal_nan=True,
                                       err_msg=f"{src.date(date)} slot={slot}")
            diffs=np.maximum(diffs,np.abs(np.nan_to_num(actual-expected)).max(0))
            checks+=len(rows)
            invalid+=int((~valid[rows,slot]).sum())
    assert not valid[d==src.T-1].any() and checks>0
    factor=(day["fac"][np.minimum(d+1,src.T-1),j]!=day["fac"][d,j])
    obj=dict(rows=n,unique=len(keys),shape=list(x.shape),bars=BARS.tolist(),
             times=[src.stamp(k+1) for k in BARS],valid=valid.sum(0).tolist(),
             missing=(~valid).sum(0).tolist(),noTomorrow=int((d==src.T-1).sum()),
             changedFactor=int(factor.sum()),validWithChangedFactor=valid[factor].sum(0).tolist(),
             columns=dict(zip(NAMES,FIELDS)),
             prefixAudit=dict(passed=True,buyDates=[src.date(q) for q in calendar],
                rows=checks,invalid=invalid,comparedFields=checks*len(NAMES),
                maxAbs=float(diffs.max()),tolerance=2e-7),
             notes=[
                "对第 22 轮候选逐行取买入日、股票编号，按两列字典序去重，核对反向映射。持有股次日特征不依赖实际买入时点、价格或是否成交。",
                "次日开盘前参考价按昨日收盘与两日复权因子折算至分。行业与非 ST 状态取买入日，日线衍生特征只到买入日。均价按本日截至观察时点累计成交额除以股数，约束在累计高低范围。",
                "同业剔除本股并至少四只，市场均值包含本股。每根量额须为正，开收在高低区间，价格在主板或成长板理论涨跌范围内。涨跌幅和占比均为小数。短期涨幅不足三或六根时以本日开盘为起点。",
                "次日及之前五个交易日均要求同一时刻前缀完整。停牌、历史量比不可用、无次日或必要信息缺失时，valid 为假，全部特征留空。2024-09-27 的部分股票分时无量会影响随后五日量比可用性。",
                "独立复核抽取均匀分布和缺失较多日期。按每个时点物理截短六日分时，独立重算行情、市场、同业、可用性及历史特征，对照三十九列与空值位置。观察时点为已收线时刻，订单最早下一根执行。"])
    META.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2),encoding="utf8")
    print(obj["prefixAudit"],flush=True)


if __name__=="__main__":
    DEST.parent.mkdir(exist_ok=True)
    META.parent.mkdir(exist_ok=True)
    n,keys,day,tape=load()
    parser=argparse.ArgumentParser()
    parser.add_argument("--audit-only",action="store_true")
    if not parser.parse_args().audit_only:build(keys,day,tape)
    audit(n,keys,day,tape)
