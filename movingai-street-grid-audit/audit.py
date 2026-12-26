"""Independent vectorized sparse graph oracle; no import of search implementation."""
import csv, argparse, collections, math, statistics, zipfile
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

def read_zipped(path):
    with zipfile.ZipFile(path) as z:
        n=next(p for p in z.namelist() if not p.endswith("/"))
        return z.read(n).decode("ascii").splitlines()

def graph_mask(passable,method):
    height,width=passable.shape
    ids=np.arange(height*width).reshape(height,width)
    ss=[]; tt=[]; costs=[]
    # Independent vectorized edge construction from coordinate arrays.
    sy,sx=np.nonzero(passable)
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            if not (dy or dx) or (method=="manhattan" and dy and dx): continue
            ty,tx=sy+dy,sx+dx
            inside=(0<=ty)&(ty<height)&(0<=tx)&(tx<width)
            a,b,c,d=sy[inside],sx[inside],ty[inside],tx[inside]
            valid=passable[c,d]
            if dy and dx and method!="permissive": valid &= passable[a,d]&passable[c,b]
            ss.extend(ids[a[valid],b[valid]]);tt.extend(ids[c[valid],d[valid]])
            costs.extend([math.hypot(dy,dx)]*int(valid.sum()))
    return csr_matrix((costs,(ss,tt)),shape=(height*width,height*width))

def audit(data,out):
    private=list(csv.DictReader((out/"private_paths.csv").open()))
    all_rows=[]; aggs=[]; max_official=max_oracle=max_path=0
    for name in sorted(set(r["map"] for r in private)):
        raw=read_zipped(data/(name+".map.zip"))
        grid=np.array([list(s) for s in raw[4:]])
        mask=np.isin(grid,[".","G"]); h,w=grid.shape
        lines=read_zipped(data/(name+".map-scen.zip"))[1:]
        records=[]
        # Reconstruct scenario stratification independently.
        by=collections.defaultdict(list)
        for line,record in enumerate(lines,1):
            fields=record.split(); by[int(fields[0])].append(line)
        bs=sorted(by)
        expected={i for k in range(10) for i in by[bs[(k*(len(bs)-1))//9]][:3]}
        subset=[r for r in private if r["map"]==name]
        assert set(map(lambda r:int(r["scenario_line"]),subset))==expected
        assert len(subset)==4*len(expected)
        gs={m:graph_mask(mask,m) for m in ("astar","manhattan","permissive")}
        solutions={}
        for r in subset:
            i=int(r["scenario_line"]); m=r["method"]; f=lines[i-1].split()
            start=int(f[4])+w*int(f[5]); goal=int(f[6])+w*int(f[7]); official=float(f[8])
            gkey="astar" if m=="dijkstra" else m
            k=(i,gkey)
            if k not in solutions:
                solutions[k]=float(dijkstra(gs[gkey],directed=True,indices=start)[goal])
            oracle=solutions[k]; got=float(r["cost"])
            assert math.isfinite(got)==math.isfinite(oracle)
            if math.isfinite(got):
                e=abs(got-oracle); assert e<1e-8,(name,i,m,got,oracle)
                max_oracle=max(max_oracle,e)
                path=list(map(int,r["path"].split(";")))
                assert path[0]==start and path[-1]==goal
                orth=diag=0
                for a,b in zip(path,path[1:]):
                    y,x=divmod(a,w); yy,xx=divmod(b,w)
                    assert mask[y,x] and mask[yy,xx]
                    dy,dx=abs(yy-y),abs(xx-x)
                    assert max(dy,dx)==1 and (dy or dx)
                    if dx and dy:
                        assert m!="manhattan"
                        if m!="permissive": assert mask[yy,x] and mask[y,xx]
                        diag+=1
                    else: orth+=1
                e=abs(got-(orth+diag*math.sqrt(2))); max_path=max(max_path,e); assert e<1e-8
            else: assert r["path"]==""
            if m in ("astar","dijkstra"):
                diff=abs(got-official); max_official=max(max_official,diff); assert diff<1e-6,(name,i,got,official)
            records.append(dict(map=name,scenario=i,method=m,cost=got,expansions=int(r["expansions"]),official=official))
        all_rows.extend(records)
    for name in sorted(set(r["map"] for r in all_rows))+["POOLED"]:
        rs=[r for r in all_rows if r["map"]==name or name=="POOLED"]
        by=collections.defaultdict(dict)
        for r in rs:
            k=(r["map"],r["scenario"]); assert r["method"] not in by[k];by[k][r["method"]]=r
        n=len(by)
        oracle=np.array([v["astar"]["cost"] for v in by.values()])
        four=np.array([v["manhattan"]["cost"] for v in by.values()])
        perm=np.array([v["permissive"]["cost"] for v in by.values()])
        de=sum(v["dijkstra"]["expansions"] for v in by.values()); ae=sum(v["astar"]["expansions"] for v in by.values())
        assert np.all(four>=oracle-1e-9) and np.all(perm<=oracle+1e-9)
        aggs.append({"map":name,"cases":n,"official_cost_passes":n,"dijkstra_expansions":de,"astar_expansions":ae,
                     "astar_expansion_reduction_pct":100*(1-ae/de),"four_neighbor_cost_higher":int((four>oracle+1e-9).sum()),
                     "four_neighbor_mean_excess_pct":float(np.mean(100*(four/oracle-1))),
                     "permissive_cost_lower":int((perm<oracle-1e-9).sum()),
                     "permissive_mean_reduction_pct":float(np.mean(100*(1-perm/oracle)))})
    with (out/"summary.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(aggs[0]),lineterminator="\n");writer.writeheader()
        writer.writerows({k:format(v,".8f") if isinstance(v,float) else v for k,v in a.items()} for a in aggs)
    (out/"audit.txt").write_text(f"paths and independent graph comparisons: {len(all_rows)}; official distances: {len(all_rows)//2}; max official discrepancy {max_official:.3g}, oracle {max_oracle:.3g}, path {max_path:.3g}\n")
    print((out/"audit.txt").read_text())
    print((out/"summary.csv").read_text())

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,default=Path("data"));p.add_argument("--out",type=Path,default=Path("results"));a=p.parse_args();audit(a.data,a.out)
