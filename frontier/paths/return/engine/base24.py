"""Time-safe research on previous leaders returning from a pause."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
for q in [21,22,23]:sys.path.insert(0,str(root.parent/f'round{q}'))
from base23 import *
from capture22 import draw
from observe22 import returns
root=Path(__file__).resolve().parent
work=root/'build';pub=root/'release'
fields=intraday+hist+'age eventR eventGap eventBody eventCash eventTurn eventBoards eventLow eventHigh eventVol eventLift afterHigh afterLow since minClose worstAfter meanAfter cashRel ageMax ageMin prevHit previousClose top20 under5 under10 under20 recentHigh sectorAge sectorHot prePeak resetQty'.split()
def data():
 return np.load(work/'rows.npy',mmap_mode='r'),np.load(work/'feats.npy',mmap_mode='r')
