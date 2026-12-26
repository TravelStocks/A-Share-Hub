"""Add both VWAP checks to the weekly audit without changing the original scenarios."""
from oldstress import HERE, pick, walk, csv, json, np
def main():
    data=json.loads((HERE/'summary.json').read_text('utf8'))
    picks,_=pick()
    with (HERE/'weeks.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.reader(f))
    for name in ['vwap_band','vwap_open']:
        trial=walk(picks,.85,False,True,True,True,vwap_policy=name)
        assert trial[0]==data['scenarios'][name]
        for w,values in enumerate(zip(*trial[1:4])):
            rows.append([name,np.datetime64('2024-01-01')+np.timedelta64(7*w,'D'),*values])
    with (HERE/'combined.csv').open('w',newline='',encoding='utf-8-sig') as f:
        csv.writer(f).writerows(rows)
    print('Rows',len(rows)-1)
if __name__=='__main__':main()
