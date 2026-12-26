"""Independent exhaustive comparison with parent's bitset wavefront oracle."""
import csv,json,sys
from collections import defaultdict,Counter
from pathlib import Path
from statistics import mean
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluate import bitset_distance
def read(p):
    with p.open(newline="") as f:return list(csv.DictReader(f))
def corrected(grid,y,x):
    rows=list(grid);rows[y]=rows[y][:x]+"#"+rows[y][x+1:];return rows
def audit(source,out):
    fixtures={s["base_id"]:s for s in map(json.loads,source.read_text().splitlines()) if s["variant"]=="open"}
    cells=read(out/"cells.csv");by=defaultdict(dict)
    for r in cells:
        key=int(r["row"]),int(r["col"]);assert key not in by[r["base_id"]];by[r["base_id"]][key]=r
    assert set(by)==set(fixtures)
    for name,s in fixtures.items():
        original=s["grid"];start=tuple(s["start"]);goal=tuple(s["goal"])
        base=bitset_distance(original,start,goal)
        expected={(y,x) for y,row in enumerate(original) for x,c in enumerate(row) if c in (".","d")} - {start,goal}
        assert expected==set(by[name])
        for (y,x),r in by[name].items():
            assert int(r["baseline"])==base and int(r["door"])==int(original[y][x]=="d")
            new=bitset_distance(corrected(original,y,x),start,goal)
            assert r["new_distance"]==(str(new) if new is not None else "")
            kind="disconnected" if new is None else "detour" if new>base else "unchanged"
            assert kind==r["outcome"] and int(r["all_paths"])==int(kind!="unchanged")
            assert r["extra_steps"]==(str(new-base) if new is not None else "")
    layout=read(out/"layouts.csv");seen=set()
    for r in layout:
        name,scope=r["base_id"],r["scope"];assert (name,scope) not in seen;seen.add((name,scope))
        subset=[c for c in by[name].values() if scope=="all" or c["door"]=="1"]
        assert int(r["eligible"])==len(subset)
        c=Counter(x["outcome"] for x in subset)
        for key in ("unchanged","detour","disconnected"):assert c[key]==int(r[key])
        assert int(r["max_extra_steps"])==max((int(x["extra_steps"]) for x in subset if x["extra_steps"]),default=0)
    expected={(n,scope) for n,s in fixtures.items() for scope in ("all","doors") if scope=="all" or any(c["door"]=="1" for c in by[n].values())};assert seen==expected
    groups=read(out/"summary.csv");assert len(groups)==18
    for r in groups:
        subset=[l for l in layout if all(l[k]==r[k] for k in ("split","family","scope")) and (r["density"]=="all" or l["density"]==r["density"])]
        assert int(r["layouts"])==len(subset)
        for k in ("eligible","unchanged","detour","disconnected"):assert int(r[k])==sum(int(l[k]) for l in subset)
        for k in ("unchanged","detour","disconnected"):assert abs(float(r["layout_mean_"+k])-mean(int(l[k])/int(l["eligible"]) for l in subset))<1e-14
        assert int(r["max_extra_steps"])==max(int(l["max_extra_steps"]) for l in subset)
    print(f"Independent bitset audit: {len(fixtures)} originals and {len(cells)} modified grids matched; {len(layout)} layout and {len(groups)} subgroup summaries verified.")
if __name__=="__main__":audit(Path(sys.argv[1]),Path(sys.argv[2]))
