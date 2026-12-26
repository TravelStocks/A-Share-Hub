"""85-round comparison. Import the shared VWAP procedure without touching its 65-round outputs."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
import ranker

if __name__=="__main__":
    ranker.ROUNDS=85
    ranker.EARLY=1
    ranker.OUT=Path(__file__).resolve().parent/"aligned"
    ranker.OUT.mkdir(exist_ok=True)
    ranker.main()
