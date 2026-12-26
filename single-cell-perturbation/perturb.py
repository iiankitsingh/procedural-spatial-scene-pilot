"""Exact synthetic graph sensitivity to one hypothetical map-cell correction."""
import csv,json,argparse
from collections import deque,defaultdict
from pathlib import Path
from statistics import mean
FREE={".","d"}
def graph(grid):
    nodes={(y,x) for y,row in enumerate(grid) for x,c in enumerate(row) if c in FREE}
    return {p:[q for q in ((p[0]-1,p[1]),(p[0]+1,p[1]),(p[0],p[1]-1),(p[0],p[1]+1)) if q in nodes] for p in nodes}
def wave(g,start,exclude=None):
    if start==exclude or start not in g:return {},{}
    q=deque([start]);d={start:0};count={start:1}
    while q:
        p=q.popleft()
        for other in g[p]:
            if other==exclude:continue
            nxt=d[p]+1
            if other not in d:
                d[other]=nxt;count[other]=count[p];q.append(other)
            elif d[other]==nxt:count[other]+=count[p]
    return d,count
def analyze(grid,start,goal):
    g=graph(grid);a,ca=wave(g,start);b,cb=wave(g,goal)
    if goal not in a:return None,0,[]
    base=a[goal]; total=ca[goal]; rows=[]
    for p in sorted(set(g)-{start,goal}):
        on=p in a and p in b and a[p]+b[p]==base
        through=ca[p]*cb[p] if on else 0
        allpaths=through==total
        new=wave(g,start,p)[0].get(goal) if allpaths else base
        outcome="disconnected" if new is None else "detour" if new>base else "unchanged"
        assert new is None or new>=base
        assert allpaths==(outcome!="unchanged")
        rows.append((p,grid[p[0]][p[1]]=="d",through,allpaths,new,outcome))
    return base,total,rows
def write(path,header,rows):
    with path.open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(header);w.writerows(rows)
def build(source,out):
    out.mkdir(parents=True,exist_ok=True);cells=[];layouts=[];groups=defaultdict(list)
    scenes=[json.loads(x) for x in source.read_text().splitlines()]
    open_s=[s for s in scenes if s["variant"]=="open"]
    assert len(open_s)==180 and len({s["base_id"] for s in open_s})==180
    for s in open_s:
        grid=s["grid"];base,total,rows=analyze(grid,tuple(s["start"]),tuple(s["goal"]))
        assert base is not None and rows
        prefix=(s["base_id"],s["split"],s["family"],s["density_regime"])
        for p,door,through,allpaths,new,outcome in rows:
            cells.append((*prefix,*p,int(door),base,total,through,int(allpaths),new if new is not None else "",outcome,(new-base) if new is not None else ""))
        for scope in ("all","doors"):
            selected=[r for r in rows if scope=="all" or r[1]]
            if not selected:continue
            counts=[sum(r[-1]==v for r in selected) for v in ("unchanged","detour","disconnected")]
            maxdetour=max((r[4]-base for r in selected if r[4] is not None),default=0)
            row=(*prefix,scope,base,total,len(selected),*counts,maxdetour)
            layouts.append(row);groups[s["split"],s["family"],s["density_regime"],scope].append(row)
            groups[s["split"],s["family"],"all",scope].append(row)
    summaries=[]
    for group,ls in sorted(groups.items()):
        n=sum(r[7] for r in ls);counts=[sum(r[j] for r in ls) for j in (8,9,10)]
        means=[mean(r[j]/r[7] for r in ls) for j in (8,9,10)]
        summaries.append((*group,len(ls),n,*counts,*means,max(r[11] for r in ls)))
    write(out/"cells.csv",["base_id","split","family","density","row","col","door","baseline","shortest_paths","through_paths","all_paths","new_distance","outcome","extra_steps"],cells)
    write(out/"layouts.csv",["base_id","split","family","density","scope","baseline","shortest_paths","eligible","unchanged","detour","disconnected","max_extra_steps"],layouts)
    write(out/"summary.csv",["split","family","density","scope","layouts","eligible","unchanged","detour","disconnected","layout_mean_unchanged","layout_mean_detour","layout_mean_disconnected","max_extra_steps"],summaries)
    print(f"{len(open_s)} frozen scenes, {len(cells)} synthetic corrections, {len(summaries)} subgroup summaries")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",required=True,type=Path);p.add_argument("--out",required=True,type=Path);a=p.parse_args();build(a.source,a.out)
