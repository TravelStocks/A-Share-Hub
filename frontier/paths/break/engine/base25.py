"""The only decision clock is the end of each five minute bar. Last signal at 14:45."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round24'))
import base24 as prev
from base24 import *
root=Path(__file__).resolve().parent;work=root/'build';pub=root/'release'
clock=np.arange(45,dtype=np.int32)
def mark(k):
 n=570+5*k+(90 if k>24 else 0)
 return f'{n//60:02d}:{n%60:02d}'
times=[mark(k+1) for k in clock]
extraNames='firstAbove streakAbove nAbove falls failedWicks reclaims retrace barsSince lastEdge highBefore firstEdge holdLow fromFirst sameBar sameTotal prior5Range wick outsize nCross'.split()
fields=prev.fields+extraNames
marketNames='breadth mean above touchPremium sealPremium trendMove broken upRate downRate breakoutRate count cash trendBreadth'.split()
def data():
 return np.load(work/'rows.npy',mmap_mode='r'),np.load(work/'feats.npy',mmap_mode='r')
def market():return np.load(work/'market.npy')
