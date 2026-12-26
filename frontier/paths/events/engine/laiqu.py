"""来去由心主板研究假设。每次只使用已完成的五分钟行情。"""
import numpy as np


TITLES = ["领涨股回踩", "弱转强收复前收", "五日突破回踩", "同业共振再起"]
NOTES = [
    "主板近五日涨超3.5%且领先同行，昨收和五日线在二十日线上。同行跑赢市场且有强股，日内离高点回落至少1%、离低点反弹至少0.2%，涨幅低于3%。优先行业强、个股领先且回到均价附近者。",
    "近五日领先同行或触过涨停，五日均额至少1亿元。同行跑赢市场且有强股，前一根收价不高于昨收，首根用开盘价判断。当前收阳翻红、站上日内均价且涨幅低于4%。优先转强幅度、量能和同行支持。",
    "上一根收在昨日为止的五日高点上方，本根低点回试该价下0.8%至上0.6%之间，反弹至少0.2%且收在突破位上方。优先缩量守位、收盘靠近本根高位且同行强者。",
    "同行领先市场至少0.2个百分点、过半上涨且至少两只涨幅达2%。个股近五日领先同行，本根量比至少1.05，收阳突破此前至多三根高点且站上均价。优先同业扩散、成交放大和短线加速。",
]


def scan(x):
    last, ref, prev = x["last"], x["ref"], x["prev"]
    lead, rel, strong = x["lead"], x["sectorR"], x["strong"]
    ret, away, pulse = x["ret"], x["away"], x["pulse"]
    high5, low = x["high5"], x["barLow"]
    peers = x["main"] & (rel > 0) & (strong >= 1)
    established = (ref >= x["ma20"]) & (x["ma5"] >= x["ma20"])

    # 首根的最高与最低没有已知顺序，只比较收线价与两端的距离。
    dip = (peers & established & (lead > 0) & (x["r5"] > .035)
           & (x["fade"] <= -.01) & (x["bounce"] >= .002)
           & (ret > -.045) & (ret < .03))
    turn = (peers & ((lead > 0) | (x["hit5"] >= 1)) & (x["adv5"] >= 1)
            & (prev > 0) & (prev <= ref) & (last > ref) & (away >= 0)
            & (last > x["barOpen"]) & (ret < .04))
    retest = (peers & (x["k"] >= 1) & (high5 > 0) & (prev > high5)
              & (low >= high5*.992) & (low <= high5*1.006)
              & (last > high5) & (last >= low*1.002) & (away >= -.006))
    push = (peers & (x["k"] >= 1) & (rel >= .002) & (strong >= 2)
            & (x["sectorBreadth"] > .50) & (lead > 0) & (ret < .07)
            & (last > x["last3High"]) & (last > x["barOpen"])
            & (pulse >= 1.05) & (away >= 0) & (x["speed"] >= .003))

    support = (55*np.clip(rel, -.03, .04) + .10*np.clip(strong, 0, 6)
               + .45*x["sectorBreadth"] + .15*np.log1p(np.maximum(x["adv5"], 0)))
    edge = np.clip(lead, -.08, .15)
    activity = np.log(np.clip(pulse, .1, 4.))
    close_pos = (last-low)/np.maximum(.01, x["barHigh"]-low)
    score = np.stack([
        support + 9*edge + 12*np.minimum(x["bounce"], .025) - 18*np.abs(away),
        support + 18*(last/np.maximum(prev, .01)-1) + .4*activity + .35*close_pos,
        support - .4*activity + .6*close_pos - 30*np.abs(last/np.maximum(high5, .01)-1),
        support + 5*edge + .45*activity + 12*x["speed"] - 10*np.abs(away),
    ])
    mask = np.stack([dip, turn, retest, push]) & np.isfinite(score)
    return mask, score
