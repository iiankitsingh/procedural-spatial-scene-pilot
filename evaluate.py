"""Compare grid heuristics and exact graph search with independent bitset-distance oracle."""
from __future__ import annotations
import collections
import csv
import heapq
import json
import pathlib
import platform
from statistics import mean

from scenes import FREE,generate

METHODS=("direct_raster","two_l_routes","bfs","astar")
def open_at(grid,p):
    y,x=p
    return 0<=y<len(grid) and 0<=x<len(grid[0]) and grid[y][x] in FREE

def steps(grid,p):
    # Separate planner neighbor enumeration, not generator or oracle code.
    y,x=p
    for q in ((y-1,x),(y,x+1),(y+1,x),(y,x-1)):
        if open_at(grid,q):yield q

def distance(a,b):return abs(a[0]-b[0])+abs(a[1]-b[1])

def direct_raster(grid,start,goal):
    """Monotone staircase approximating direct line, never explores around obstacles."""
    path=[start]; y0,x0=start; dy=goal[0]-y0;dx=goal[1]-x0
    while path[-1]!=goal:
        y,x=path[-1];choices=[]
        if x!=goal[1]:choices.append((y,x+(1 if dx>0 else -1)))
        if y!=goal[0]:choices.append((y+(1 if dy>0 else -1),x))
        q=min(choices,key=lambda p:abs((p[1]-x0)*dy-(p[0]-y0)*dx))
        if not open_at(grid,q):return None
        path.append(q)
    return path

def two_l_routes(grid,start,goal):
    """Try horizontal-then-vertical and vertical-then-horizontal only."""
    for axes in ((1,0),(0,1)):
        path=[start]
        for axis in axes:
            while path[-1][axis]!=goal[axis]:
                p=list(path[-1]);p[axis]+=1 if p[axis]<goal[axis] else -1
                path.append(tuple(p))
        if all(open_at(grid,p) for p in path):return path
    return None

def reconstruct(parent,p):
    path=[]
    while p is not None:path.append(p);p=parent[p]
    return path[::-1]

def bfs(grid,start,goal):
    queue=collections.deque([start]);parent={start:None};expanded=0
    while queue:
        p=queue.popleft();expanded+=1
        if p==goal:return reconstruct(parent,p),expanded
        for q in steps(grid,p):
            if q not in parent:parent[q]=p;queue.append(q)
    return None,expanded

def astar(grid,start,goal):
    frontier=[(distance(start,goal),0,start)]
    parent={start:None};cost={start:0};expanded=0
    while frontier:
        _,g,p=heapq.heappop(frontier)
        if g!=cost[p]:continue
        expanded+=1
        if p==goal:return reconstruct(parent,p),expanded
        for q in steps(grid,p):
            new=g+1
            if new<cost.get(q,float("inf")):
                cost[q]=new;parent[q]=p
                heapq.heappush(frontier,(new+distance(q,goal),new,q))
    return None,expanded

def bitset_distance(grid,start,goal):
    """Independent oracle: simultaneous wavefront expansion in packed integer bits."""
    height,width=len(grid),len(grid[0])
    allowed=sum(1<<(y*width+x) for y,row in enumerate(grid) for x,c in enumerate(row) if c in FREE)
    left=sum(1<<(y*width) for y in range(height))
    right=left<<(width-1)
    source=1<<(start[0]*width+start[1]);target=1<<(goal[0]*width+goal[1])
    if not (source&allowed and target&allowed):return None
    frontier=source;seen=source;d=0
    while frontier:
        if frontier&target:return d
        frontier=(((frontier&~left)>>1)|((frontier&~right)<<1)|(frontier>>width)|(frontier<<width))&allowed&~seen
        seen|=frontier;d+=1
    return None

def valid_path(grid,start,goal,path):
    return (path is not None and bool(path) and path[0]==start and path[-1]==goal
            and all(open_at(grid,p) for p in path)
            and all(distance(a,b)==1 for a,b in zip(path,path[1:])))

def evaluate_scene(scene):
    grid=scene["grid"];start=tuple(scene["start"]);goal=tuple(scene["goal"])
    oracle=bitset_distance(grid,start,goal)
    for name in METHODS:
        if name in ("bfs","astar"):path,expanded=globals()[name](grid,start,goal)
        else:path=globals()[name](grid,start,goal);expanded=None
        valid=valid_path(grid,start,goal,path)
        length=len(path)-1 if path is not None else None
        yield {"scene_id":scene["scene_id"],"split":scene["split"],"family":scene["family"],
               "density_regime":scene["density_regime"],"variant":scene["variant"],"method":name,
               "oracle_distance":oracle,"reachable":oracle is not None,"route_returned":path is not None,
               "valid_route":valid,"route_length":length,"optimal":bool(valid and oracle is not None and length==oracle),
               "detour_ratio":length/oracle if valid and oracle else None,"expanded_nodes":expanded,
               "route":path,"object_count":len(scene["objects"]),
               "object_cells":sum(len(o) for o in scene["objects"])}

def summarize(rows):
    result={}
    def stats(group):
        reachable=[r for r in group if r["reachable"]]
        disconnected=[r for r in group if not r["reachable"]]
        successes=[r for r in reachable if r["valid_route"]]
        ratios=[r["detour_ratio"] for r in successes if r["detour_ratio"] is not None]
        expansions=[r["expanded_nodes"] for r in group if r["expanded_nodes"] is not None]
        return {"n":len(group),"reachable":len(reachable),"disconnected":len(disconnected),
                "valid_routes_reachable":len(successes),
                "reachable_success_rate":len(successes)/len(reachable) if reachable else None,
                "invalid_returned_routes":sum(r["route_returned"] and not r["valid_route"] for r in group),
                "no_route_on_disconnected":sum(not r["route_returned"] for r in disconnected),
                "optimal_routes":sum(r["optimal"] for r in successes),
                "mean_detour_ratio_conditional_success":mean(ratios) if ratios else None,
                "mean_expanded_nodes":mean(expansions) if expansions else None,
                "mean_oracle_distance_reachable":mean(r["oracle_distance"] for r in reachable) if reachable else None}
    for split in ("dev","test"):
        for family in ("all","rooms","maze"):
            for density in ("all","low","high"):
                for variant in ("all","open","closed"):
                    selected=[r for r in rows if r["split"]==split and (family=="all" or r["family"]==family)
                              and (density=="all" or r["density_regime"]==density) and (variant=="all" or r["variant"]==variant)]
                    if not selected:continue
                    key="/".join((split,family,density,variant))
                    result[key]={name:stats([r for r in selected if r["method"]==name]) for name in METHODS}
    return result

def main():
    out=pathlib.Path("results");out.mkdir(exist_ok=True)
    samples=list(generate())
    rows=[r for s in samples for r in evaluate_scene(s)]
    (out/"scenes.jsonl").write_text("".join(json.dumps(s,separators=(",",":"))+"\n" for s in samples))
    fields=[k for k in rows[0] if k!="route"]+["route"]
    with (out/"evaluations.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fields,lineterminator="\n");w.writeheader()
        for r in rows:w.writerow({**r,"route":json.dumps(r["route"],separators=(",",":"))})
    summary={"environment":{"python":platform.python_version(),"system":platform.system(),"architecture":platform.machine()},
             "base_layouts":len({s["base_id"] for s in samples}),"scene_count":len(samples),
             "evaluations":len(rows),"groups":summarize(rows)}
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({k:summary["groups"][k] for k in ("test/all/all/all","test/rooms/all/all","test/maze/all/all")},indent=2))

if __name__=="__main__":main()
