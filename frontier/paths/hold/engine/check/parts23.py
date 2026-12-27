"""Reconcile each new account from its fills and valuation marks."""
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent/'round19/check'))
import decompose as checker
checker.HERE=root/'build'
from decompose import *
def run():
    rel=root/'release'
    report=read(rel/'report.json')
    market=Quotes(report['days'])
    result={}
    for who,model in report['models'].items():
        for tag,acc in model['accounts'].items():
            key=who+'-'+tag
            part=decompose(key,market,acc,True)
            rows=part.pop('trades')
            part['parts']=[[market.when[q['entry'][:10]],q['firstOpenDay'],q['exit'],*[round(q['yuan'][f],4) for f in STAGES]] for q in rows]
            result[key]=part
    (rel/'parts.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    print('accounts',len(result),'entries',sum(f['entries'] for f in result.values()),'max',max(f['closureAbsYuan'] for f in result.values()))
if __name__=='__main__':run()
