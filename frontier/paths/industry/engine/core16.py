"""Yesterday's main-board peers and the first completed bar. No label or execution data.

Run from round16 with PYTHONPATH pointing to round3 and STOCKDATA set as for market.py.
"""
from pathlib import Path
import json
import numpy as np
import market as M

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / 'round3/cache'
MAIN = M.codes.str.startswith(('00', '60'))
CODE = M.codes.astype('int32').to_numpy()
LABELS = dict(
    main='沪深主板目标股', size='昨日同行业有效主板数（含达标本股）',
    sector3='行业主板近三日等权涨幅', edge3='行业近三日涨幅减沪深300同期涨幅',
    breadth='昨日上涨且收于成交均价及以上的主板占比',
    sector_ok='至少10只、跑赢沪深300且广度至少35%',
    sector_rank='有合格主板目标的合格行业按三日涨幅降序排名，从1开始',
    top3='行业入前三', amount='昨成交亿元', avg_amount='近三日平均成交亿元',
    amount_pct='近三日平均成交额在主板同行中的分位，越高越好',
    top20='近三日平均成交额在主板同行前20%',
    stock3='个股近三日涨幅', stock_edge='个股近三日涨幅减行业',
    vs_ma5='昨收相对五日均价', vs_low='昨收相对再前日低点', vs_vwap='昨收相对昨日成交均价',
    stock_ok='个股层面的历史量价条件合格，不要求目标为主板或行业入选',
    pick3='昨日代理名单，前三行业各最多三只主板股',
    leader3='外部龙头近三日涨幅', core_amount='外部容量核心近三日平均成交亿元',
    leader_ret='龙头09:35相对昨收', core_ret='容量核心09:35相对昨收',
    leader_vwap='龙头09:35相对日内均价', core_vwap='容量核心09:35相对日内均价',
    leader_hold='龙头守住均价及昨收的99.5%', core_hold='容量核心守住均价及昨收的99.5%',
    refs='有效外部参照数（0至2）', both_broken='09:35两只现价均低于各自昨低',
    confirm='两只可见、未同时破昨低，至少一只守住均价和昨收的99.5%', strict='代理名单且参照确认')


def compute(js, hist, bar, test):
    # hist ends strictly at yesterday. Use only five known daily records.
    cl, lo, amt, vol, hi, st, fac, group, idx = hist
    g = group[-1].astype(int)
    n = int(g.max()) + 1
    p = np.round(cl.astype('d'), 2)
    a = p * fac
    r = a[-1] / a[-4] - 1
    vwap = np.clip(amt[-1].astype('d') / vol[-1], lo[-1].round(2).astype('d').round(2),
                   hi[-1].astype('d').round(2))
    adv = (a[-1] > a[-2]) & (p[-1] >= vwap)
    ok = ((g > 0) & (st[-1] == 0) & (p[-4:] > 0).all(0)
          & (amt[-3:] > 0).all(0) & (vol[-3:] > 0).all(0) & np.isfinite(r) & (vwap > 0))
    valid = MAIN & ok
    members = np.flatnonzero(valid)
    def group_sum(v):
        return np.bincount(g[members], weights=v[members], minlength=n)
    size = np.bincount(g[members], minlength=n)
    sector = group_sum(r) / size
    breadth = group_sum(adv) / size
    edge = sector - (idx[-1, 0] / idx[-4, 0] - 1)
    sector_ok = (size >= 10) & (breadth >= .35) & (edge > 0)
    cash = amt[-1].astype('d') / 1.e8
    avg = amt[-3:].mean(axis=0, dtype='d') / 1.e8
    # Insert each non-main-board observation without changing main-board ranks.
    order = np.flatnonzero(ok)
    order = order[np.lexsort((CODE[order], -avg[order], g[order]))]
    before = np.full(M.N, np.nan)
    before[order] = np.cumsum(MAIN[order]) - MAIN[order] - (size.cumsum()-size)[g[order]]
    pct = 1. - before / size[g]
    top = before * 5 < size[g]
    ma = a[-1] / a.mean(0) - 1
    low = a[-1] / (lo[-2].astype('d').round(2) * fac[-2]) - 1
    vs = p[-1] / vwap - 1
    stock = (ok & (cash >= 5.) & (r >= sector[g]) & (r <= .12 + 1.e-12)
             & (ma >= -1.e-12) & (low >= -1.e-12) & (vs <= .03 + 1.e-12)
             & (fac == fac[-1]).all(0))
    pool = order[MAIN[order] & stock[order] & sector_ok[g[order]]]
    sectors = np.unique(g[pool])
    rank = np.full(n, np.nan)
    rank[sectors[np.argsort(-sector[sectors], kind='stable')]] = np.arange(1, len(sectors)+1)
    picks = np.zeros(M.N, bool)
    # pool is grouped and sorted by 3-day mean amount, then code.
    if len(pool):
        pos = np.arange(len(pool))
        first = np.maximum.accumulate(np.where(np.r_[True, np.diff(g[pool]) != 0], pos, 0))
        picks[pool] = (rank[g[pool]] <= 3) & (pos-first < 3)

    # Pick distinct references from yesterday's members. No substitution based on bar availability.
    positions = np.arange(len(members)) - np.repeat(size.cumsum()-size, size)
    def leaders(primary, secondary, exclude):
        sorted_ids = members[np.lexsort((CODE[members], -secondary[members],
                                          -primary[members], g[members]))]
        best = np.full((n, 3), -1, int)
        take = positions < 3
        best[g[sorted_ids[take]], positions[take]] = sorted_ids[take]
        choices = best[g[js]]
        present = (choices >= 0) & (choices != js[:, None]) & (choices != exclude[:, None])
        return np.where(present.any(1), choices[np.arange(len(js)), present.argmax(1)], -1)
    leader = leaders(r, avg, js)
    core = leaders(avg, r, leader)
    assert np.all((leader < 0) | (leader != js))
    assert np.all((core < 0) | ((core != js) & (core != leader)))

    # The bar is the 09:30–09:35 interval only. Units are cents, shares, hundreds of yuan.
    op, high, lower, close, volume, money = bar.T
    ret = close / (100 * p[-1]) - 1
    mid = np.clip(money * 10000. / volume, lower, high)
    seen = ((op > 0) & (high >= close) & (close >= lower) & (lower > 0)
            & (volume > 0) & (money > 0) & (np.abs(ret) <= .105))
    def observe(k, prior):
        good = (k >= 0) & seen[k]
        return (np.where(k >= 0, prior[k], np.nan),
                np.where(good, ret[k], np.nan), np.where(good, close[k]/mid[k]-1, np.nan),
                np.where(good, (close[k] >= mid[k]) & (ret[k] >= -.005-1.e-12), np.nan),
                good, close[k] < np.rint(lo[-1, k].astype('d') * 100))
    l3, lr, lv, lh, valid_l, below_l = observe(leader, r)
    ca, cr, cv, ch, valid_c, below_c = observe(core, avg)
    refs = valid_l.astype(int) + valid_c
    broken = np.where(refs == 2, below_l & below_c, np.nan)
    confirm = (broken == 0) & ((lh == 1) | (ch == 1))
    gr = g[js]
    x = np.column_stack((MAIN[js], size[gr], sector[gr], edge[gr], breadth[gr], sector_ok[gr],
                         rank[gr], rank[gr] <= 3, cash[js], avg[js], pct[js], top[js], r[js],
                         r[js]-sector[gr], ma[js], low[js], vs[js], stock[js], picks[js],
                         l3, ca, lr, cr, lv, cv, lh, ch, refs, broken, confirm, picks[js] & confirm))
    if test:
        for u,j in enumerate(js[:10]):
            others = np.flatnonzero(valid & (g == g[j]) & (np.arange(M.N) != j))
            a1 = min(others, key=lambda v: (-r[v], -avg[v], CODE[v]), default=-1)
            a2 = min((v for v in others if v != a1), key=lambda v: (-avg[v], -r[v], CODE[v]), default=-1)
            assert (a1, a2) == (leader[u], core[u])
            assert len(others) + int(valid[j]) == size[g[j]]
            if len(others):
                assert np.isclose(x[u, 2], r[valid & (g == g[j])].mean())
            if ok[j] and len(others):
                better = sum((-avg[v], CODE[v]) < (-avg[j], CODE[j]) for v in others)
                assert np.isclose(pct[j], 1.-better/size[g[j]])
        assert picks.sum() <= 9 and np.all(np.bincount(g[picks]) <= 3)
    return x, leader, core


def build():
    # R8 select() retains slots 0,2,11. R9 source() takes just slot zero.
    ids = np.memmap(HERE.parent/'round7/build/ids.i32', dtype='i4', mode='r').reshape(-1,4)
    rows = np.flatnonzero(ids[:,1] == 0)
    with np.load(HERE.parent/'round9/build/peer.npz') as z:
        assert np.array_equal(z['rows'], rows) and len(rows) == 201583
    days, _, stocks, flags = ids[rows].T
    assert np.all(np.diff(days) >= 0) and days.min()+M.offset >= 5
    with np.load(CACHE/'daily.npz') as z:
        history = [z[k] for k in 'cl lo amt vol hi st fac groups idx'.split()]
    x = np.full((len(rows), len(LABELS)), np.nan, dtype='f')
    leader = np.full(len(rows), -1, 'i')
    core = np.full(len(rows), -1, 'i')
    tests = 0
    for d in np.unique(days):
        left, right = np.searchsorted(days, [d, d+1])
        s = slice(left, right)
        i = d + M.offset
        # Limit the mapping to a single day to avoid accumulating resident pages.
        bar = np.memmap(CACHE/'bars-all.i32', dtype='i4', mode='r', shape=(M.N,48,6),
                        offset=int(d)*M.N*48*6*4)[:,0].astype('d')
        test = d % 25 == 0 or d in (days[0], days[-1])
        x[s], leader[s], core[s] = compute(stocks[s], [v[i-5:i] for v in history], bar, test)
        if test:
            tests += min(10, right-left)
    assert np.isfinite(x).any(0).all() and not np.isinf(x).any()
    assert (x[:,-1] <= x[:,-2]).all() and (x[:,-1] <= x[:,18]).all()
    names = list(LABELS)
    def counts(mask):
        z = x[mask]
        return dict(rows=len(z), **{name:int((z[:,names.index(name)] == 1).sum())
                    for name in ('main','sector_ok','top3','top20','stock_ok','pick3','confirm','strict')},
                    twoRefs=int((z[:,names.index('refs')] == 2).sum()))
    dates = M.dates[days + M.offset]
    meta = dict(rows=len(rows), columns=len(names), names=names, labels=LABELS,
                start=str(dates[0].date()), end=str(dates[-1].date()), checks=tests,
                finite=dict(zip(names,np.isfinite(x).sum(0).tolist())),
                all=counts(np.ones(len(rows),bool)),
                byModel={key:counts((flags & (15 << (4*m))) > 0)
                         for m,key in enumerate(['moon','bibabu','laiqu'])},
                byYear={str(y):counts(dates.year == y) for y in sorted(set(dates.year))},
                source='Laiquyouxin-Plan/app.js 113、205–208 行，data/plans.json V3.2。使用第3轮缓存日线、昨日行业和09:35首根五分钟线，第9轮09:35候选，未使用收益标签。',
                method=[
                    '金额单位为亿元。涨幅、价差、占比用小数。行业按昨日可知分组，取代码00、60开头的非ST主板，要求近四日收盘、近三日成交及昨均价有效。行业等权平均复权三日涨幅，广度取昨日上涨且收盘不低于成交均价的交集。',
                    '合格行业须至少10只、跑赢同期沪深300、广度至少35%。个股要求昨额至少5亿，三日不弱于行业且至多12%，收盘不低于MA5与再前日低点、不高于昨均价103%，最近五个收盘间无复权因子改变。非主板也可比较，但不能入主板名单。',
                    '有合格主板股的行业按三日涨幅取前三，平局按行业编号。各组按近三日均额降序再按代码选至多3只。前20%为偏好，按高于自己的有效主板数不足全组20%计算，等额按小代码优先。',
                    '对每个目标剔除本股，先选三日涨幅第一作龙头，再剔除该股选三日均额第一作容量核心。平局先比较另一指标再取较小代码。参照昨晚冻结，盘中不补位，证券下标-1表示缺失。',
                    '两只均须09:35有有效量价且相对昨收变动绝对值不超过10.5%。不能两只09:35收价同时低于各自昨低。至少一只收价达到当日成交均价且不低于昨收99.5%。均价截在首根高低之间。缺失值留空，不能通过确认。'],
                limits=[
                    '同业参照及前三排名为可复验代理。原项目只列出参照结果，未给出完整确定算法。行业口径与原固定3029只期初样本不同，行业统计可含目标，两个外部参照均排除目标。',
                    '首根五分钟只反映09:35状态，不能重建先后破位、实时盘口与当日除权参考，未模拟原10:05以后入场、空间与风险门槛。strict是候选特征，不代表买入或成交。',
                    '三组候选允许重合。分年口径含训练历史。缺行业或参照报价时不跨日补齐，不用后续成交与收盘数据。'])
    payload = json.dumps(meta,ensure_ascii=False,allow_nan=False,indent=2)
    np.savez(HERE/'build/core.npz',rows=rows,x=x,names=np.array(names),leader=leader,core=core)
    (HERE/'release/core.json').write_text(payload+'\n',encoding='utf-8')
    print(x.shape,tests,meta['all'],meta['byModel'])


if __name__ == '__main__':
    with np.errstate(invalid='ignore', divide='ignore'):
        build()
