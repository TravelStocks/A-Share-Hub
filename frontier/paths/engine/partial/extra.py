"""Test additional frozen fifth-round rules. Never regenerate baseline reports or plans."""
import sys
sys.dont_write_bytecode = True
from participation import HERE, R5, E, NAMES, walk, compare, audit_fills, digest, json, np
import selective
import refined


SCHEMES = ("vote2","vote3","floor","refined")


def configuration(scheme, m, key, score):
    if scheme.startswith("vote"):
        with np.load(E.out/f"{key}-{scheme}.npz") as frozen:
            plan, votes = frozen["plans"], frozen["votes"]
        inputs = E.data()
        floor = None
        assert np.array_equal(plan[:,0]>=0, votes[:,1]>=int(scheme[-1]))
    else:
        module = {"floor":selective,"refined":refined}[scheme]
        plan,inputs,floor = module.ruledata(m)
    chosen = {}
    thresholds = {}
    for d in range(E.start,E.T):
        u,model,b,p,q,s,e,rule,size = map(int,plan[d])
        if u<0:
            continue
        assert model==m
        original = int(E.data()[1][d,u,m,b,p,q,s])
        row = int(inputs[1][d,u,m,b,p,q,s])
        if floor is not None:
            assert row==(original if original>=0 and score[original,3]>=float(floor[d]) else -1)
            year = str(E.ds[d].year)
            assert thresholds.setdefault(year,float(floor[d]))==float(floor[d])
        else:
            assert row==votes[d,0] and row>=0 and inputs[2][d,u,e]
        if row>=0 and inputs[2][d,u,e]:
            chosen[d] = row
    return plan,inputs,chosen,thresholds


def main():
    files = [HERE/"summary.json",HERE/"fills.csv",HERE/"participation.py",HERE/"extra.py",
             R5/"engine.py",R5/"choices.py",R5/"selective.py",R5/"refined.py",R5/"ensemble.py",
             E.out/"selected.npy",E.out/"signals.npy",E.out/"state.npy",E.out/"ranking.npy",
             R5/"refs/refs.npz",R5/"refs/fixed.npz"]
    files += [E.out/f"{key}-{scheme}.npz" for key in NAMES for scheme in SCHEMES]
    hashes = {f.name:digest(f) for f in files}
    previous = json.loads((HERE/"summary.json").read_text(encoding="utf8"))
    assert all(hashes[name]==old for name,old in previous["hashes"].items() if name in hashes)
    report = {k:previous[k] for k in ("start","end","initial_cash","daily_count","participation_cap","prices")}
    report.update(hashes=hashes,accounts={})
    score = np.load(E.out/"ranking.npy",mmap_mode="r")
    for scheme in SCHEMES:
        group = report["accounts"][scheme] = {}
        for m,key in enumerate(E.names):
            plan,inputs,chosen,thresholds = configuration(scheme,m,key,score)
            account = group[key] = dict(name=NAMES[key],checks={},candidate_days=len(chosen),thresholds=thresholds)
            for case,mode in [("baseline",0),("ohlc4",3),("full_no_cap",None),("participation",None)]:
                trial = walk(key,plan,inputs,case)
                ledger = audit_fills(key,trial,inputs,case=="participation")
                assert all(chosen[d]==record for _,record,_,_,_,_,_,d,_,reason,*_ in trial[-1] if not reason)
                if mode is not None:
                    observed = E.run(E.start,E.T,plan,mode,True,*inputs)
                    account["checks"][case] = compare(observed,trial)
                if case=="participation":
                    account["fill_rows"] = len(ledger)
                account[case] = trial[0]
            z = account["participation"]
            print(scheme,key,z["trades"],"weekly/dd/mdd/cumulative",*[round(100*z[k],5) for k in
                  ("ret","dd","mdd","cumulative")],"splits",z["split_liquidations"],flush=True)
    assert all(digest(file)==hashes[file.name] for file in files)
    (HERE/"extra.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding="utf8")


if __name__=="__main__":
    main()
