"""Point-in-time closing limit-up attributes. No network requests or backfills."""
from pathlib import Path
import sys, os, hashlib, json
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
R3=ROOT.parents[1]/"round3"
sys.path.insert(0,str(R3))
import market as m
import pandas as pd
import numpy as np

FLAGS={1:"当日涨停档案未收录",2:"档案与通用涨停价公式不同或无昨收",
       4:"日线与档案板型不同",8:"无可用收盘封单金额",16:"当日不足48根有效五分钟线",
       32:"五分钟线未见触价或价格越过封板价",64:"首次触价档案与五分钟线相差超过五分钟",
       128:"首次封板在09:30前，交易分钟记0",256:"五分钟开板代理与渠道是否回封不同",
       512:"2026-12-11起增量，日线由分时汇总",1024:"仅日线收盘可用，没有本地分时区间"}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def minute(values):
    """Floor HH:MM:SS to trading minutes, excluding the 90-minute lunch break."""
    t=pd.to_timedelta(values.replace("",pd.NA),errors="coerce").dt.total_seconds().fillna(-1).to_numpy(dtype=int)
    h=t//60
    valid=((h>=565)&(h<=690))|((h>=780)&(h<=900))
    return np.where(valid,np.maximum(h-570-90*(h>=780),0),-1).astype(np.int16),np.where(valid,t,-1)

def streaks(limited):
    # An unknown date breaks a sequence. These are consecutive market sessions,
    # not the vendor's potentially discontinuous "x days, y boards" label.
    out=np.empty_like(limited,dtype=np.int16)
    prev=np.zeros(limited.shape[1],np.int16)
    for i in range(len(limited)):
        prev=np.where(limited[i]==1,np.maximum(0,prev)+1,limited[i])
        out[i]=prev
    return out

def board_path(bars,prices):
    # A cut in price after a known print at the limit is observable. Do not
    # assume an order of the high and low within the same five-minute bucket.
    o,h,l,c,v=(bars[:,:,k] for k in range(5))
    ok=(o>0)&(l>0)&(c>0)&(v>0)&(h>=o)&(h>=c)&(l<=c)&(l<=o)
    p=prices[:,None]
    hit=ok&(h==p)
    usable=hit.any(axis=1)&~((h>p)&ok).any(axis=1)
    slot=hit.argmax(axis=1)
    when=np.where(usable,(slot+(o[np.arange(len(bars)),slot]!=prices))*5,-1)
    prior=np.zeros_like(ok)
    prior[:,1:]=(ok&(c==p))[:,:-1]
    # At most one decline per bucket. Conditions cover earlier touch followed
    # by a lower print, or a high at the limit and a strictly lower close.
    cut=ok&(((prior|(o==p))&(l<p))|((h==p)&(c<p)))
    lb=np.where(usable,cut.sum(axis=1),-1)
    return ok.sum(axis=1),when,lb

def build():
    table_files=[m.b/f"limit_up_{y}_limit_up.parquet"
                 for y in range(m.dates[0].year,m.dates[-1].year+1)]
    table=pd.concat([pd.read_parquet(p) for p in table_files],ignore_index=True)
    table=table.loc[table.日期.between(m.dates[0],m.dates[-1])].copy()
    table.loc[(table.代码=="300114")&(table.日期<"2025-02-17"),"代码"]="302132"
    assert not table.duplicated(["日期","代码"]).any()
    d=m.dates.get_indexer(table.日期)
    j=m.codes.get_indexer(table.代码)
    assert d.min()>=0 and j.min()>=0
    with np.load(m.path/"daily.npz") as file:
        close,high,low,op,st,vol,amount=(file[k] for k in ("cl","hi","lo","op","st","vol","amt"))
    with np.load(m.path/"features.npz") as file:
        up=file["up"]
    assert np.all(np.abs(table.收盘价.to_numpy(float)-close[d,j])<.005)
    assert np.all((st[d,j]==0)&(vol[d,j]>0))
    shape=close.shape
    assert shape==(m.D,m.N)
    def mat(dt=np.int8):
        return np.full(shape,-1,dtype=dt)
    # Prices are unadjusted; exclude ambiguous data, new listings in their
    # first five market sessions without archive support, and nonstandard moves.
    listing=pd.to_datetime(m.basic.ipo_date,errors='coerce')
    ipo=m.dates.searchsorted(listing).astype(int)
    ipo[listing<m.dates[0]]=-10
    cold=np.arange(m.D)[:,None]<ipo[None,:]+5
    valid=(st==0)&(vol>0)&(close>0)&(up>0)&(high<=up+.005)&~cold
    limit=mat()
    limit[valid]=0
    limit[valid&(np.abs(close-up)<.005)]=1
    flags=np.zeros(shape,np.int16)
    flags[limit==1]=1
    # Archive matches the unadjusted daily close but can disagree with ordinary
    # limits (e.g. nonstandard S shares). Do not erase its provenance.
    formula_match=np.abs(close[d,j]-up[d,j])<.005
    flags[d,j]=np.where(formula_match,0,2)
    limit[d,j]=1
    flags[m.cut:]|=np.where(limit[m.cut:]==1,512,0).astype(np.int16)
    first,first_second=minute(table.首次封板时间)
    last,last_second=minute(table.最后封板时间)
    channel=table.涨跌幅.notna().to_numpy()
    assert np.all((first>=0)&(first<=240))
    assert np.array_equal(channel,table.日期.ge("2025-11-27").to_numpy())
    assert np.array_equal(channel,last>=0)
    assert np.all(last_second[channel]>=first_second[channel])
    first_min,last_min=mat(np.int16),mat(np.int16)
    first_min[d,j]=first
    last_min[d,j]=last
    flags[d,j]|=np.where(first_second<570*60,128,0).astype(np.int16)
    first_source=mat()
    first_source[d,j]=np.where(channel,2,1)
    archive_board=mat()
    archive_board[d,j]=table.板型.map({"一字板":1,"T字板":2,"换手板":3}).to_numpy(int)
    resealed=mat()
    resealed[d[channel],j[channel]]=table.是否回封.loc[channel].to_numpy(bool).astype(np.int8)
    seal_amount=np.full(shape,np.nan,dtype=np.float64)
    raw_amount=pd.to_numeric(table.封单金额).to_numpy(float,na_value=np.nan)
    quantity=pd.to_numeric(table.封单量).to_numpy(float,na_value=np.nan)
    worth=quantity*table.收盘价.to_numpy(float)
    money_ok=(raw_amount>0)&(worth>0)&(abs(raw_amount-worth)<=np.maximum(2.,worth*1e-6))
    assert money_ok.sum()==np.isfinite(raw_amount).sum()
    seal_amount[d[money_ok],j[money_ok]]=raw_amount[money_ok]
    marks,tickers=np.where(limit==1)
    flags[marks,tickers]|=np.where(np.isfinite(seal_amount[marks,tickers]),0,8).astype(np.int16)
    first_min5=mat(np.int16)
    one=mat()
    board=mat()
    count=mat()
    open_lb=mat()
    observed=(low[marks,tickers]>0)&(op[marks,tickers]>0)&(high[marks,tickers]>0)
    i,q=marks[observed],tickers[observed]
    same_low=np.abs(low[i,q]-close[i,q])<.005
    same_high=np.abs(high[i,q]-close[i,q])<.005
    same_open=np.abs(op[i,q]-close[i,q])<.005
    one[i,q]=(same_open&same_low&same_high).astype(np.int8)
    board[i,q]=np.where(one[i,q]==1,1,np.where(same_open,2,3))
    flags[d,j]|=np.where(archive_board[d,j]==board[d,j],0,4).astype(np.int16)
    flags[marks[marks<m.offset],tickers[marks<m.offset]]|=1024
    tape=m.loadbars("r")
    ix=np.flatnonzero(marks>=m.offset)
    for start in range(0,len(ix),6000):
        keys=ix[start:start+6000]
        i,q=marks[keys],tickers[keys]
        obs,tm,lb=board_path(tape[i-m.offset,q],np.rint(close[i,q]*100).astype(int))
        count[i,q]=obs
        first_min5[i,q]=tm
        open_lb[i,q]=lb
        unknown=(first_min[i,q]<0)&(tm>=0)
        first_min[i[unknown],q[unknown]]=tm[unknown]
        first_source[i[unknown],q[unknown]]=3
        f=flags[i,q]
        f[obs<48]|=16
        f[lb<0]|=32
        f[(tm>=0)&(abs(first_min[i,q]-tm)>5)]|=64
        f[(lb>=0)&(resealed[i,q]>=0)&((lb>0)!=(resealed[i,q]>0))]|=256
        flags[i,q]=f
    streak=streaks(limit)
    # Trailing, by-day seal and volume features, no current-session interpolation.
    seal_ratio=np.full(shape,np.nan,dtype=np.float32)
    good=money_ok&(amount[d,j]>0)
    seal_ratio[d[good],j[good]]=raw_amount[good]/amount[d[good],j[good]]
    arrays=dict(limit_up=limit,streak=streak,first_min=first_min,seal_amount=seal_amount,
                one_price=one,open_lb=open_lb,first_source=first_source,last_min=last_min,
                resealed=resealed,board_type=board,archive_board=archive_board,
                quality_flags=flags,bar_count=count,first_min5=first_min5,seal_ratio=seal_ratio)
    for name,a in arrays.items():
        assert a.shape==shape
    assert np.all((first_min<0)|(limit==1))
    assert np.all((open_lb<0)|(limit==1))
    assert np.all((one<0)|(limit==1))
    # Check the only feature spanning different market days against clipped prefixes.
    checks=0
    for dt in m.dates.to_period('Q').unique():
        end=np.flatnonzero(m.dates.to_period('Q')==dt)[-1]+1
        assert np.array_equal(streaks(limit[:end]),streak[:end])
        checks+=1
    def stats(select):
        a,b=marks[select],tickers[select]
        def n(test):
            return int(test.sum())
        observed=np.isfinite(seal_amount[a,b])
        return dict(limit_up=len(a),archive=n(archive_board[a,b]>0),first_min=n(first_min[a,b]>=0),
                    sources={str(k):n(first_source[a,b]==k) for k in (-1,1,2,3)},
                    last_min=n(last_min[a,b]>=0),seal_amount=n(observed),
                    median_seal_yuan=float(np.nanmedian(seal_amount[a,b])) if observed.any() else None,
                    one_price=n(one[a,b]==1),open_lb=n(open_lb[a,b]>=0),
                    open_lb_positive=n(open_lb[a,b]>0),source_reseal=n(resealed[a,b]==1),
                    bar48=n(count[a,b]==48),flags={str(k):n((flags[a,b]&k)>0) for k in FLAGS})
    years={str(y):stats(m.dates[marks].year==y) for y in m.dates.year.unique()}
    coverage=dict(shape=shape,begin=str(m.dates[0].date()),end=str(m.dates[-1].date()),
                  cutoff=str(m.dates[m.cut].date()),prefix_checks=checks,flags=FLAGS,years=years,
                  events_2022=stats(marks>=m.offset),events_2024=stats(m.dates[marks].year>=2024),
                  extension=stats(marks>=m.cut),archive_rows=len(d),amount_checks=int(money_ok.sum()),
                  sources={p.name:sha(p) for p in table_files+[m.b/"limit_up_README.md"]},
                  code_order=sha_text(m.codes),dates=sha_text(m.dates.strftime("%Y-%m-%d")),
                  script=sha(Path(__file__)),fields={k:str(a.dtype) for k,a in arrays.items()})
    np.savez_compressed(ROOT/"themes.tmp.npz",**arrays)
    (ROOT/"themes.tmp.npz").replace(ROOT/"themes.npz")
    (ROOT/"coverage.json").write_text(json.dumps(coverage,indent=2,ensure_ascii=False),encoding="utf8")
    print(json.dumps({k:coverage[k] for k in ('shape','archive_rows','amount_checks','events_2024','extension')},ensure_ascii=False))
    frame=pd.DataFrame({"date":m.dates[marks].strftime("%Y-%m-%d"),"stock_code":m.codes.to_numpy()[tickers],
                        **{name:value[marks,tickers] for name,value in arrays.items()}})
    frame.to_csv(ROOT/"events.csv",index=False,float_format="%.10g")
    return coverage

def sha_text(items):
    return hashlib.sha256("\n".join(items).encode()).hexdigest()

if __name__=="__main__":
    build()
