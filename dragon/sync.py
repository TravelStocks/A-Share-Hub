"""Build dated Top-50 cohorts and separately keep the contemporaneous observations."""
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
import json
import re
import gzip
import argparse
import time
import zlib

BASE = Path(__file__).resolve().parent / 'data'
CN = timezone(timedelta(hours=8))
INDEX = 'sh000300'
SLOTS = {'open':(1,'o'), 'one':(1,'c'), 'three':(3,'c'), 'five':(5,'c')}


def read(path, default=None):
    return json.loads(path.read_text('utf8')) if path.is_file() else default


def store(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(',',':'), allow_nan=False)+'\n',
                   encoding='utf8', newline='\n')
    tmp.replace(path)


def check_pool(day, pool):
    rows = pool['rows']
    if (pool.get('day',day)!=day or date.fromisoformat(day).isoformat() != day or '同花顺' not in pool['source']
            or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',pool['at'])
            or [r['rank'] for r in rows] != list(range(1,51))
            or len({r['code'] for r in rows}) != 50
            or not all(re.fullmatch(r'\d{6}',r['code']) and r['name'] for r in rows)):
        raise ValueError('Incomplete or inconsistent THS universe')
    return {**pool, 'day':day}


def change(a,b):
    if a and b and a > 0 and b > 0:
        return round(100*(b/a-1),5)


def features(series, calendar, i):
    def get(offset,field='c'):
        pos=i+offset
        if 0<=pos<len(calendar):
            return series.get(calendar[pos],{}).get(field)
    out = {'today':change(get(-1),get(0)), 'gap':change(get(-1),get(0,'o')),
           'prior':change(get(-6),get(-1)), 'amount':get(0,'amount')}
    for k,(offset,field) in SLOTS.items():
        out[k]=change(get(0),get(offset,field))
    return {k:v for k,v in out.items() if v is not None}


def compact(entry):
    if not entry:
        return None
    columns=('period','reason','turnover','pct','close')
    info={k:entry.get(k) for k in columns}
    info['seats']=[{k:row.get(k) for k in ('name','id','buy','sell','source')} for row in entry['seats']]
    return info


def fixed(pool, bars, disclosures, size=60):
    codes=[r['code'] for r in pool['rows']]
    calendar=sorted(t for t in bars[INDEX] if t<=pool['day'])
    if len(calendar)<size+6:
        raise ValueError('Benchmark history incomplete')
    days=[]
    for i in range(len(calendar)-size,len(calendar)):
        day=calendar[i]
        if day not in disclosures:
            raise ValueError('Unverified disclosure session '+day)
        tick={'date':day,'market':features(bars[INDEX],calendar,i),'quotes':{},'boards':{}}
        for code in codes:
            tick['quotes'][code]=features(bars.get(code,{}),calendar,i)
            data=compact(disclosures[day].get(code))
            if data is not None:
                tick['boards'][code]=data
        days.append(tick)
    if sum(bool(bars.get(c)) for c in codes)<47 or sum('today' in v for v in days[-1]['quotes'].values())<43:
        raise ValueError('Insufficient quote coverage')
    return {'pool':pool,'days':days,'latest':calendar[-1]}


def require_coverage(before, after):
    """Reject a weaker re-publication before modifying either of the archives."""
    day=before['date']
    if before.get('pool') != after.get('pool') or day!=after['date']:
        raise ValueError('Dated cohort must remain immutable')

    def retained(previous, fresh):
        return all(fresh.get(k) is not None for k,v in previous.items() if v is not None)

    if (not retained(before['market'], after['market']) or
            any(code not in after['quotes'] or not retained(stats,after['quotes'][code])
                for code,stats in before['quotes'].items())):
        raise ValueError('Quote coverage regressed on '+day)
    for code,old in before['boards'].items():
        board=after['boards'].get(code)
        if not board or not retained(old,board):
            raise ValueError('Disclosure coverage regressed on '+day+' '+code)
        seats={(s['id'],s['name']):s for s in board['seats']}
        if any(not retained(s,seats.get((s['id'],s['name']),{})) for s in old['seats']):
            raise ValueError('Seat coverage regressed on '+day+' '+code)


def rolling(doc, previous, bars):
    """Update old outcomes only from same-pull prices. Keep vintage ranks and events."""
    rows={r['date']:r for r in previous}
    pool=doc['pool']
    if doc['latest']==pool['day']:
        latest={**doc['days'][-1], 'pool':pool}
        if pool['day'] in rows:
            require_coverage(rows[pool['day']], latest)
        rows[pool['day']]=latest
    calendar=sorted(t for t in bars[INDEX] if t<=doc['latest'])
    for day in sorted(rows)[-12:]:
        if day not in calendar:
            continue
        i=calendar.index(day)
        row=rows[day]
        for code,stats in [(INDEX,row['market']),*row['quotes'].items()]:
            data=features(bars.get(code,{}),calendar,i)
            for k in SLOTS:
                if k in data and k not in stats:
                    stats[k]=data[k]
    return [rows[t] for t in sorted(rows)]


def load_daily(base, index):
    return [r for m in index.get('months',[]) for r in
            json.loads(gzip.decompress((base/(m+'.json.gz')).read_bytes()))]


def publish(doc, bars, base=BASE, backfill=None):
    day=doc['pool']['day']
    index=read(base/'index.json',{'snapshots':[]})
    prior=load_daily(base,index)
    if backfill:
        prior=sorted(backfill+prior,key=lambda row:row['date'])
    daily=rolling(doc,prior,bars)
    snapshots={r['day']:r for r in index['snapshots']}
    old=read(base/(day+'.json'))
    if old and (old['pool']!=doc['pool'] or old['latest']>doc['latest']):
        raise ValueError('Dated cohort must remain immutable')
    if old:
        by_day={row['date']:row for row in doc['days']}
        for row in old['days']:
            if row['date'] not in by_day:
                raise ValueError('Missing previously observed trading day')
            require_coverage(row,by_day[row['date']])
    snapshots[day]={'day':day,'at':doc['pool']['at'],'latest':doc['latest']}
    store(base/(day+'.json'),doc)
    months=sorted({r['date'][:7] for r in daily})
    for m in months:
        chunk=[r for r in daily if r['date'].startswith(m)]
        blob=json.dumps(chunk,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        (base/(m+'.json.gz')).write_bytes(gzip.compress(blob,mtime=0))
    result={'snapshots':[snapshots[t] for t in sorted(snapshots,reverse=True)],
            'rolling':[r['date'] for r in daily], 'months':months,
            'calendar':sorted(set(index.get('calendar',[]))|set(bars[INDEX]))}
    save_index(base,result,index)
    print(day,doc['pool']['at'],len(doc['days']),'sessions,',
          sum(len(r['boards']) for r in doc['days']),'disclosures,',len(daily),'dated cohorts')


def save_index(base, result, previous):
    # Cache keys change on corrected seats and on newly matured returns too.
    versions=dict(previous.get('versions',{}))
    files=[m+'.json.gz' for m in result['months']]
    files.extend(s['day']+'.json' for s in result['snapshots'] if s['day']+'.json' not in versions)
    files.append(result['snapshots'][0]['day']+'.json')
    for file in sorted(set(files)):
        versions[file]=format(zlib.crc32((base/file).read_bytes()),'08x')
    result['versions']=versions
    if versions!=previous.get('versions') or result['rolling']!=previous.get('rolling'):
        result['updatedAt']=datetime.now(CN).isoformat(timespec='seconds')
    elif 'updatedAt' in previous:
        result['updatedAt']=previous['updatedAt']
    store(base/'index.json', result)


def rebuild(pools, bars, books):
    calendar=sorted(bars[INDEX])
    result=[]
    for day,item in sorted(pools.items()):
        if day not in calendar or day not in books:
            continue
        pool=check_pool(day,item)
        i=calendar.index(day)
        codes=[x['code'] for x in pool['rows']]
        result.append({'date':day,'pool':pool,'market':features(bars[INDEX],calendar,i),
                       'quotes':{c:features(bars.get(c,{}),calendar,i) for c in codes},
                       'boards':{c:compact(books[day][c]) for c in codes if c in books[day]}})
    return result


def recover(days, prior, bars, start, end, base):
    """Backfill only missing historical daily cohorts, never a current list."""
    import prices, seats, popularity
    known={row['date'] for row in prior}
    missing=[d for d in days[-61:] if d<end and d not in known]
    # Prefer existing, dated captures before trying an attributed republication.
    paths={d:base/'pools'/(d+'.json') for d in missing}
    queue=sorted(missing,key=lambda d:(paths[d].is_file(),d),reverse=True)
    result=[]
    for day in queue[:3]:
        try:
            saved=read(paths[day])
            if saved is None:
                saved=popularity.fetch(day,day,days=[day]).get(day)
                if not saved or not saved.get('url'):
                    continue
            pool=check_pool(day,saved)
            if pool['at']<'15:00':
                continue
            codes={r['code'] for r in pool['rows']}
            extra=sorted(codes.difference(bars))
            if extra:
                bars.update(prices.fetch(extra,start,end))
            books=seats.fetch(day,day,{day:codes})
            rows=rebuild({day:pool}, bars, books)
            if (not rows or sum(bool(bars.get(c)) for c in codes)<47 or
                    sum('today' in q for q in rows[0]['quotes'].values())<43):
                print('::warning::Incomplete historical prices or disclosures for '+day)
                continue
            result.extend(rows)
            print('Recovered',day,pool['source'],pool['at'])
        except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
            print('::warning::Unable to verify historical THS pool for',day,type(exc).__name__)
    return result


def now_cn():
    return datetime.now(CN)


def scheduled(now):
    """Choose the most recent closed session by the actual clock, not the queued cron."""
    import prices
    today=now.astimezone(CN).date()
    release=datetime.combine(today,datetime.min.time(),tzinfo=CN)+timedelta(hours=17)
    close=release-timedelta(hours=2)
    end=today if now>=close else today-timedelta(days=1)
    start=end-timedelta(days=25)
    sessions=prices.fetch([INDEX],start.isoformat(),end.isoformat())[INDEX]
    if not sessions:
        raise RuntimeError('No verified exchange calendar')
    target=date.fromisoformat(max(sessions))
    if target>end:
        raise ValueError('Unclosed exchange session')
    saved=read(BASE/'index.json',{}).get('rolling',[])
    if target!=today and saved and target.isoformat()<=saved[-1]:
        print('No unarchived closed session',target,now.isoformat())
        return
    print('Scheduling',target,'at Beijing time',now.isoformat())
    online('publish',target,release=release if today==target else None)


def current_disclosures(day,codes,attempts):
    """An empty intersection is valid only if the day's exchange report exists."""
    import seats
    for attempt in range(attempts):
        try:
            data=seats.fetch(day,day,{day:codes})
            if day not in data:
                raise ValueError('Daily report has not appeared for '+day)
            return data
        except (ValueError, OSError, RuntimeError) as exc:
            if attempt==attempts-1:
                raise
            print('::warning::Waiting for verified disclosures',day,type(exc).__name__)
            time.sleep(90)


def online(action, today, release=None):
    import prices, seats, popularity
    day=today.isoformat()
    path=BASE/'pools'/(day+'.json')
    start=(today-timedelta(days=128)).isoformat()
    if action=='probe':
        ranks=check_pool(day,popularity.fetch(day,day)[day])
        latest=read(BASE/'index.json')['snapshots'][0]['latest']
        code=ranks['rows'][0]['code']
        bars=prices.fetch([INDEX,code],start,day)
        book=seats.fetch(latest,latest,{latest:{code}})
        if not bars[INDEX] or not bars[code] or latest not in book:
            raise ValueError('Public source probe failed')
        print('Read-only probe',len(ranks['rows']),code,max(bars[INDEX]),latest)
        return
    if today.weekday()>=5:
        return
    if not path.exists():
        item=popularity.fetch(day,day).get(day)
        if item is None:
            raise ValueError('No dated THS list available for '+day)
        pool=check_pool(day,item)
        if pool['at']<'15:00':
            raise ValueError('Not a post-close sample')
        store(path,pool)
    pool=check_pool(day,read(path))
    if pool['at']<'15:00':
        raise ValueError('Pre-close snapshot in archive')
    if action=='capture':
        print('Captured THS Top 50',day,pool['at'])
        return
    codes={x['code'] for x in pool['rows']}
    wanted=set(codes)
    existing=read(BASE/'index.json',{})
    prior=load_daily(BASE,existing)
    for d in prior[-7:]:
        wanted.update(d['quotes'])
    bars=prices.fetch([INDEX,*sorted(wanted)],start,day)
    calendar=sorted(bars[INDEX])
    if len(calendar)<66:
        raise RuntimeError('Incomplete calendar')
    if calendar[-1]!=day:
        # An exchange holiday and an unavailable index must not create a spurious session.
        print('::warning::No verified session for '+day+', latest index '+calendar[-1])
        return
    # Preload expensive dependencies before the scheduled release where possible.
    scope={d:codes for d in calendar[-60:-1]}
    prepared=release is not None and now_cn()<release
    if prepared:
        disclosures=seats.fetch(calendar[-60],calendar[-2],scope)
        backfill=recover(calendar,prior,bars,start,day,BASE)
        wait=(release-now_cn()).total_seconds()
        if wait>0:
            print('Prepared',day,'waiting until',release.isoformat())
            time.sleep(wait)
        disclosures.update(current_disclosures(day,codes,5))
    else:
        disclosures=current_disclosures(day,codes,5 if release else 1)
        disclosures.update(seats.fetch(calendar[-60],calendar[-2],scope))
        backfill=recover(calendar,prior,bars,start,day,BASE)
    doc=fixed(pool,bars,disclosures)
    publish(doc,bars,base=BASE,backfill=backfill)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['auto','capture','publish','probe'])
    mode=parser.parse_args().action
    if mode=='auto':
        scheduled(now_cn())
    else:
        online(mode,now_cn().date())
