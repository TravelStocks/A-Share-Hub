"""比巴卜作手主板事件研究。只使用截至信号收线时已经形成的量价结构。"""
import numpy as np


TITLES = ["低位首板预备", "接力分歧修复", "冲板回落再攻", "弱开转强"]
NOTES = [
    "近五日未触板、二十日涨幅低于20%，今日涨2.5%至7.5%，放量越过近期分时高点。优先接近五日突破、同行活跃且收在本根高位者。",
    "昨日封板或近五日封板后回调，今日低点低于开盘价0.6%以上，回升超1.2%并站上均价。首板次日、回踩有承接、同行有助攻者靠前。",
    "此前冲到涨停价的97%以上，随后至少回落0.6%，当前放量上行、站上均价并接近前高。优先同行有板、回升有量且仍留成交空间者，不预判封板。",
    "低开或盘中下探昨收下方，收复昨收和日内均价，重新越过短线压力。优先截至昨日五日涨幅相对同行领先、转强时同行普涨、突破后离均价不远者。",
]


def scan(x):
    k = x["k"]
    p, r, ref = x["last"], x["ret"], x["ref"]
    prev, vw, up = x["prev"], x["vwap"], x["up"]
    rv, pulse, away = x["rv"], x["pulse"], x["away"]
    top = x["priorHigh"]
    # 根内收盘位置、成交量和同向个股数量均封顶，避免极端值主导排序。
    def unit(z):
        return np.clip(z, 0., 1.)

    finish = unit((p-x["barLow"])/np.maximum(.01, x["barHigh"]-x["barLow"]))
    strength = unit(x["strong"]/4.)
    support = .5*strength + .5*unit((x["sectorR"]+.004)/.016)
    board = unit(x["boards"]/2.)
    surge = unit((pulse-.7)/1.8)
    active = unit((rv-.8)/2.)
    body = unit((p-x["barOpen"])/np.maximum(.01, .015*ref))
    # 同根大幅偏离均价或过于接近涨停时，下一根追入的不确定性更大。
    steady = unit(1.-np.abs(away-.008)/.026)
    room = unit((up-p)/np.maximum(.01, .016*ref))
    base = (x["main"] & (p>0) & (p<up-.005) & (x["barCash"]>0)
            & (p>x["barOpen"]) & (p>prev) & (p>=vw) & (finish>=.55))

    # 早盘用开盘价、此后用前三根局部高点作短线压力。
    first = ((x["hit5"]==0) & (x["r20"]<.20) & (x["r5"]<.12)
             & (r>=.025) & (r<=.075) & (x["move"]>=.009)
             & (rv>=1.25) & (pulse>=1.) & (p>x["last3High"]))
    five = unit(1.-np.abs(p-x["high5"])/np.maximum(.01,.045*ref))
    first_rank = 24*five + 22*support + 18*active + 14*finish + 12*steady + 10*body

    recent = x["limit"] | ((x["sealed5"]>0) & (x["prior"]<.025) & (x["r5"]>-.05))
    reclaim = (prev<=x["prevVW"]*1.005) | (p>x["last3High"])
    relay = (recent & (x["r10"]<.36) & (r>-.02) & (r<.078)
             & (x["low"]<x["op"]*.994) & (x["bounce"]>.012)
             & reclaim & (x["speed"]>0) & (pulse>=.8))
    floor = unit((x["low"]-.98*x["ma5"])/np.maximum(.01,.05*ref))
    relay_rank = 18*x["first"] + 18*floor + 20*support + 12*board + 13*steady + 10*finish + 9*surge

    # 必须在上一根结束前已冲高并退下，不能从当前根高低价猜测先后。
    attack = ((k>=1) & (top>=up*.97) & (prev<=top*.994)
              & (p>=top*.975) & (p>=prev*1.003) & (pulse>=1.)
              & (x["speed"]>-.012) & (r>.045))
    attack_rank = 20*board + 19*surge + 18*finish + 16*room + 15*body + 12*support

    weak = (x["gap"]<=-.004) | (x["priorLow"]<ref*.99)
    recover = (weak & (x["gap"]>-.055) & (r>.003) & (r<.047)
               & (x["move"]>.009) & (rv>=1.) & (pulse>=.95)
               & (p>x["last3High"]) & (prev<=ref*1.012))
    recover_rank = (20*unit((x["lead"]+.025)/.1) + 20*x["sectorBreadth"]
                    + 18*steady + 16*finish + 14*surge + 12*strength)

    score = np.stack((first_rank, relay_rank, attack_rank, recover_rank))
    mask = np.stack((first, relay, attack, recover)) & base & np.isfinite(score)
    return mask, np.where(mask, score, 0.)
