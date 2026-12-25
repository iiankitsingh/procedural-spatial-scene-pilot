"""Deterministic original virtual 2D floor-plan generators."""
from __future__ import annotations
import copy
import hashlib
import random

N=21
MID=10
DIRS=((-1,0),(0,1),(1,0),(0,-1))
FREE={".","d"}

def neighbors(p,n=N):
    y,x=p
    for dy,dx in DIRS:
        q=(y+dy,x+dx)
        if 0<=q[0]<n and 0<=q[1]<n:
            yield q

def open_cells(grid):
    return {(y,x) for y,row in enumerate(grid) for x,c in enumerate(row) if c in FREE}

def connected(grid):
    allowed=open_cells(grid)
    if not allowed:return False
    seen={min(allowed)}
    stack=list(seen)
    while stack:
        for q in neighbors(stack.pop(),len(grid)):
            if q in allowed and q not in seen:
                seen.add(q);stack.append(q)
    return seen==allowed

def tree_path(graph,start,end):
    # Construction-time topological tree only. No evaluation labels supplied to planners.
    stack=[(start,[start])]
    seen={start}
    while stack:
        p,path=stack.pop()
        if p==end:return path
        for q in graph[p]:
            if q not in seen:
                seen.add(q);stack.append((q,path+[q]))
    raise AssertionError("generation tree disconnected")

def room_grid(seed,density):
    rng=random.Random(seed)
    g=[["#"]*N for _ in range(N)]
    for y in range(1,N-1):
        for x in range(1,N-1):
            if y!=MID and x!=MID:g[y][x]="."
    # Fixed four-room adjacency cycle; omitting one edge creates a connected tree.
    candidates=[(0,1,(rng.randint(2,8),MID)),(2,3,(rng.randint(12,18),MID)),
                (0,2,(MID,rng.randint(2,8))),(1,3,(MID,rng.randint(12,18)))]
    omit=rng.randrange(len(candidates))
    edges=[edge for i,edge in enumerate(candidates) if i!=omit]
    graph={i:[] for i in range(4)};positions={}
    for a,b,p in edges:
        graph[a].append(b);graph[b].append(a)
        positions[frozenset((a,b))]=p;g[p[0]][p[1]]="d"
    protected={q for _,_,p in edges for q in neighbors(p)}
    objects=[]
    wanted=4 if density=="low" else 12
    for _ in range(500):
        if len(objects)==wanted:break
        y,x=rng.randrange(1,N-1),rng.randrange(1,N-1)
        h,w=rng.randint(1,2),rng.randint(1,3)
        cells=[(yy,xx) for yy in range(y,y+h) for xx in range(x,x+w)]
        if any(yy>=N-1 or xx>=N-1 or g[yy][xx]!="." or (yy,xx) in protected for yy,xx in cells):continue
        for yy,xx in cells:g[yy][xx]="o"
        if connected(g):objects.append(cells)
        else:
            for yy,xx in cells:g[yy][xx]="."
    if len(objects)!=wanted:raise AssertionError("object-placement budget exhausted")
    def room(p):
        y,x=p
        return 2*(y>MID)+(x>MID)
    a,b=rng.sample(range(4),2)
    start=rng.choice(sorted(p for p in open_cells(g) if room(p)==a and g[p[0]][p[1]]=="."))
    goal=rng.choice(sorted(p for p in open_cells(g) if room(p)==b and g[p[0]][p[1]]=="."))
    route=tree_path(graph,a,b)
    bridge=rng.choice([positions[frozenset(e)] for e in zip(route,route[1:])])
    return g,start,goal,objects,[p for _,_,p in edges],bridge

def maze_grid(seed,density):
    rng=random.Random(seed)
    g=[["#"]*N for _ in range(N)]
    nodes=[(y,x) for y in range(1,N-1,2) for x in range(1,N-1,2)]
    node_set=set(nodes);graph={p:[] for p in nodes}
    origin=nodes[0];g[origin[0]][origin[1]]="."
    seen={origin};stack=[origin]
    while stack:
        y,x=stack[-1]
        choices=[(y+2*dy,x+2*dx) for dy,dx in DIRS if (y+2*dy,x+2*dx) in node_set-seen]
        if not choices:stack.pop();continue
        q=rng.choice(choices)
        seen.add(q);stack.append(q)
        graph[(y,x)].append(q);graph[q].append((y,x))
        g[(y+q[0])//2][(x+q[1])//2]=".";g[q[0]][q[1]]="."
    start=rng.choice([p for p in nodes if p[0]<MID and p[1]<MID])
    goal=rng.choice([p for p in nodes if p[0]>MID and p[1]>MID])
    route=tree_path(graph,start,goal)
    bridges=[((a[0]+b[0])//2,(a[1]+b[1])//2) for a,b in zip(route,route[1:])]
    bridge=rng.choice(bridges)
    # Dead-end cells can be blocked without breaking the start-goal route or free-space connectivity.
    leaves=sorted(p for p in nodes if len(graph[p])==1 and p not in (start,goal))
    rng.shuffle(leaves);wanted=2 if density=="low" else 8
    objects=[[p] for p in leaves[:wanted]]
    for (y,x), in objects:g[y][x]="o"
    g[bridge[0]][bridge[1]]="d"
    return g,start,goal,objects,[bridge],bridge

def layout(seed,split,family,density):
    g,start,goal,objects,doors,bridge=(room_grid if family=="rooms" else maze_grid)(seed,density)
    assert connected(g)
    base=f"{split}-{family}-{seed}"
    raw={"base_id":base,"seed":seed,"split":split,"family":family,"density_regime":density,
         "grid":["".join(row) for row in g],"start":list(start),"goal":list(goal),
         "objects":[[list(p) for p in obj] for obj in objects],
         "doors":[{"cell":list(p),"state":"open"} for p in doors],"closure_cell":list(bridge)}
    raw["layout_sha256"]=hashlib.sha256("\n".join(raw["grid"]).encode()).hexdigest()
    raw["variant"]="open";raw["scene_id"]=base+"-open"
    closed=copy.deepcopy(raw);closed["variant"]="closed";closed["scene_id"]=base+"-closed"
    y,x=bridge;row=list(closed["grid"][y]);row[x]="x";closed["grid"][y]="".join(row)
    for door in closed["doors"]:
        if door["cell"]==list(bridge):door["state"]="closed"
    return raw,closed

def generate():
    # Distinct held-out topology family. Dev is only rooms; no model fitting is performed.
    configs=[("dev","rooms",1000,40),("test","rooms",2000,80),("test","maze",3000,60)]
    for split,family,seed0,count in configs:
        for offset in range(count):
            yield from layout(seed0+offset,split,family,"low" if offset%2==0 else "high")
