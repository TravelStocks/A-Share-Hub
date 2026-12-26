"""Signals on completed five-minute prefixes. Turnover and price strength proxy participation."""
import numpy as np


TITLES = ["高位换手", "早盘放量领涨", "主线扩散突破", "分歧回踩收复"]
NOTES = [
    "保留第四轮门槛。涨至少4.5%，累计超0.8亿元且达到五日均额乘时段占比的0.7次方，站上或守住均价，未触板，另有同行涨至少2%。优先相对强、大额且不过分远离均价者。",
    "09:35至10:00，涨2%至不足4.5%，领先同行均涨至少1个百分点，同刻量比至少1.4，本根成交至少3000万元且收在振幅上三分之一。优先大额、量增与主动走强的价格表现。",
    "09:45后含当根，同行至少两只涨2%，上涨占比至少六成，板块跑赢市场至少0.4个百分点。放量越过开盘十分钟高点且守住均价。优先同行强股密集、有涨停带动且成交充足者。",
    "前五日强于同行或近期触板，累计至少3亿元。前根收在均价或以下，本根收复均价并进入锚价带，离涨停超过0.5%。优先回撤后反弹、放量且接近锚价者。用五分钟线近似原版承接。",
]


def scan(x):
    k = x["k"]
    last, vw, ret = x["last"], x["vwap"], x["ret"]
    cash, bar = x["cash"], x["barCash"]
    sec, width = x["sectorR"], x["sectorBreadth"]
    peers, boards = x["strong"], x["boards"]
    edge = ret - (x["market"] + sec)
    away = x["away"]
    close_pos = (last-x["barLow"]) / np.maximum(.01, x["barHigh"]-x["barLow"])
    flow = np.log1p(np.maximum(0., bar))
    capacity = np.log1p(np.maximum(0., cash))
    pulse = np.clip(x["pulse"], 0., 4.)
    density = peers / np.maximum(x["sectorN"], 1.)
    room = (x["up"]-last) / np.maximum(last, .01)
    # R4 used cumulative cash against an intraday power curve, not same-time volume.
    pace = cash / (np.maximum(x["adv5"], .01)*((k+1)/48.)**.70)
    high = ((peers >= 1) & (ret >= .045) & (cash > .8) & (pace >= 1.)
            & (last >= vw) & (x["high"] < x["up"]-.001))
    high_score = (11.*edge + 9.*sec + .26*capacity + .24*flow
                  + .16*np.minimum(pace, 4.) - 20.*np.maximum(0.,away-.012))

    # Cash at a rising close is a price/volume proxy. It does not identify order initiators.
    early = ((k <= 5) & (ret >= .02) & (ret < .045) & (edge >= .01)
             & (x["rv"] >= 1.4) & (bar >= .30) & (close_pos >= 2./3.)
             & (last > x["barOpen"]) & (last > vw) & (x["move"] >= .006)
             & (room > .005))
    early_score = (.55*flow + .22*np.minimum(x["rv"], 5.) + .42*close_pos
                   + 14.*edge + 9.*x["move"] - 15.*np.maximum(away-.013, 0.))

    breakout = ((k >= 2) & (peers >= 2) & (sec >= .004) & (width >= .60)
                & (x["prev"] <= x["high10"]) & (last > x["high10"])
                & (last >= vw) & (ret >= .015) & (cash >= .8)
                & (pulse >= 1.2) & (room > .005))
    breakout_score = (1.8*density + .22*np.minimum(boards, 3.) + 22.*sec
                      + .4*width + .23*capacity + .12*pulse - 12.*np.maximum(0.,away-.02))

    # The original anchor leans toward price for strong extensions or a prior limit close.
    anchor = np.where((x["sealed5"] > 0) | (ret >= .06), .65*vw+.35*last, vw)
    distance = last/np.maximum(.01,anchor)-1.
    reclaim = ((k >= 1) & ((x["lead"] > 0) | (x["hit5"] >= 1))
               & (cash >= 3.) & (ret >= .015) & (peers >= 1) & (last >= x["ma5"])
               & (x["prev"] <= x["prevVW"]) & (last >= vw) & (last > x["prev"])
               & (x["barLow"] <= anchor*1.006) & (x["barHigh"] >= anchor*.996)
               & (distance >= -.004) & (distance <= .006) & (room > .005))
    reclaim_score = (8.*np.minimum(x["bounce"], .06) + .26*pulse + .2*capacity
                     + .25*close_pos + 8.*sec - 36.*np.abs(distance))

    mask = np.stack((high, early, breakout, reclaim))
    score = np.stack((high_score, early_score, breakout_score, reclaim_score))
    return mask & np.isfinite(score), score
