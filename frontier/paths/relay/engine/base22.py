from pathlib import Path
import sys,os,json
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round21'))
from base21 import *
root=Path(__file__).resolve().parent
work=root/'build';pub=root/'release'
def matrices():
 day=np.load(cache/'daily.npz');f=np.load(cache/'features.npz')
 return day,f
def y(z):return z[offset-1:-1]
def t(z):return z[offset:]
