"""Pinned public street-grid benchmark, not real navigation."""
import argparse, collections, csv, hashlib, heapq, math, zipfile
from pathlib import Path

MAPS = ("Berlin_0_256","Boston_0_256","London_0_256")
ROOT2=math.sqrt(2)
STEPS=((-1,0),(0,-1),(0,1),(1,0),(-1,-1),(-1,1),(1,-1),(1,1))
METHODS=("dijkstra","astar","manhattan","permissive")

def read_zip(path,suffix):
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if n.endswith(suffix)]
        if len(names)!=1: raise ValueError((path,names))
        return z.read(names[0]).decode("ascii").splitlines()

def load_map(data,name):
    lines=read_zip(data/(name+".map.zip"),".map")
    assert lines[:4]==["type octile","height 256","width 256","map"],lines[:4]
    grid=lines[4:]
    assert len(grid)==256 and all(len(row)==256 for row in grid)
    assert set("".join(grid))<=set(".G@OT")
    return tuple(grid)

def load_scen(data,name):
    lines=read_zip(data/(name+".map-scen.zip"),".scen")
    assert lines[0] in ("version 1","version 1.0")
    buckets=collections.defaultdict(list)
    for idx,line in enumerate(lines[1:],1):
        v=line.split()
        assert len(v)==9 and Path(v[1]).name==name+".map" and v[2:4]==["256","256"], v
        bucket,x,y,gx,gy=map(int,[v[0],*v[4:8]])
        buckets[bucket].append((idx,bucket,(y,x),(gy,gx),float(v[8])))
    bs=sorted(buckets)
    assert len(bs)>=10
    picks=[bs[j*(len(bs)-1)//9] for j in range(10)]
    return [case for b in picks for case in buckets[b][:3]],len(buckets),len(lines)-1

def adjacency(grid,method):
    h,w=len(grid),len(grid[0])
    def ok(y,x): return 0<=y<h and 0<=x<w and grid[y][x] in ".G"
    out={}
    for y in range(h):
        for x in range(w):
            if not ok(y,x): continue
            edges=[]
            for dy,dx in STEPS[:4] if method=="manhattan" else STEPS:
                if not ok(y+dy,x+dx): continue
                if dx and dy and method!="permissive" and not (ok(y,x+dx) and ok(y+dy,x)): continue
                edges.append(((y+dy)*w+x+dx,ROOT2 if dx and dy else 1.0))
            out[y*w+x]=edges
    return out

def search(graph,width,start,goal,method):
    s=start[0]*width+start[1]; t=goal[0]*width+goal[1]
    if s not in graph or t not in graph: raise ValueError("blocked endpoint")
    def h(i):
        y,x=divmod(i,width); dy,dx=abs(goal[0]-y),abs(goal[1]-x)
        if method=="dijkstra": return 0.0
        if method=="manhattan": return dy+dx
        return max(dy,dx)+(ROOT2-1)*min(dy,dx)
    distance={s:0.0}; parent={}; queue=[(h(s),0.0,s)]
    expansions=0
    while queue:
        _, ng,u=heapq.heappop(queue); g=-ng
        if g>distance[u]+1e-12: continue
        expansions+=1
        if u==t:
            path=[u]
            while path[-1]!=s: path.append(parent[path[-1]])
            return distance[u],expansions,list(reversed(path))
        for v,c in graph[u]:
            cand=g+c
            if cand<distance.get(v,math.inf)-1e-12:
                distance[v]=cand; parent[v]=u; heapq.heappush(queue,(cand+h(v),-cand,v))
    return math.inf,expansions,[]

def write(path,rows,fields):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");w.writeheader();w.writerows(rows)

def run(data,out):
    # This manifest accompanies the extension; data files are obtained separately.
    for line in (data/"SOURCES.sha256").read_text().splitlines():
        digest,name=line.split()
        assert hashlib.sha256((data/name).read_bytes()).hexdigest()==digest
    out.mkdir(exist_ok=True,parents=True)
    rows=[]; stats=[]
    for name in MAPS:
        grid=load_map(data,name); cases,buckets,total=load_scen(data,name); width=len(grid[0])
        gs={m:adjacency(grid,m) for m in ("astar","manhattan","permissive")}
        gs["dijkstra"]=gs["astar"]
        stats.append(dict(map=name,states=len(gs["astar"]),all_buckets=buckets,all_cases=total,selected=len(cases)))
        for idx,bucket,s,t,official in cases:
            for m in METHODS:
                d,e,path=search(gs[m],width,s,t,m)
                # Archive result and internal path evidence, not public raw coordinates or source records.
                rows.append(dict(map=name,scenario_line=idx,bucket=bucket,method=m,cost=format(d,".12f"),
                                 expansions=e,path=";".join(map(str,path))))
        print(name,len(cases),"cases completed",flush=True)
    write(out/"private_paths.csv",rows,list(rows[0]))
    write(out/"map_counts.csv",stats,list(stats[0]))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,default=Path("data"));p.add_argument("--out",type=Path,default=Path("results"))
    a=p.parse_args();run(a.data,a.out)
