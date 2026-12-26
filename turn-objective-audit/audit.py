"""Independent shortest-distance DAG and SciPy expanded graph oracle."""
from collections import defaultdict,deque
import csv,json,math,sys
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

def adj(grid):
    return {(y,x):[(v,u) for v,u in [(y+1,x),(y-1,x),(y,x+1),(y,x-1)] if 0<=v<len(grid) and 0<=u<len(grid[0]) and grid[v][u] in '.d'] for y,line in enumerate(grid) for x,c in enumerate(line) if c in '.d'}
def diff(p,q): return (q[0]-p[0],q[1]-p[1])
def dag_min_turns(a,start,goal):
    q=deque([start]); d={start:0}; choices={start:{None:0}}
    while q:
        p=q.popleft()
        for v in a[p]:
            if v not in d: d[v]=d[p]+1;q.append(v)
            if d[v]!=d[p]+1: continue
            direction=diff(p,v)
            best=min(k+int(old is not None and old!=direction) for old,k in choices[p].items())
            cc=choices.setdefault(v,{})
            cc[direction]=min(cc.get(direction,math.inf),best)
    return (d[goal],min(choices[goal].values())) if goal in d else (None,None)
def sparse_costs(a,start,goal):
    if start==goal:return {p:0 for p in (1,2,4,8)}
    ds=[(1,0),(-1,0),(0,1),(0,-1)]
    states={(p,d):i for i,(p,d) in enumerate((p,d) for p in a for d in ds)}
    virtual=len(states); rr=[]; cc=[]; turn=[]
    for (p,d),i in states.items():
        for v in a[p]:
            direc=diff(p,v); rr.append(i);cc.append(states[v,direc]);turn.append(int(d!=direc))
    for v in a[start]:
        rr.append(virtual);cc.append(states[v,diff(start,v)]);turn.append(0)
    outputs={}
    for p in (1,2,4,8):
        graph=csr_matrix(([1+p*t for t in turn],(rr,cc)),shape=(virtual+1,virtual+1),dtype=float)
        dist=dijkstra(graph,directed=True,indices=virtual)
        v=min(dist[states[goal,d]] for d in ds)
        outputs[p]=None if math.isinf(v) else int(v)
        assert math.isinf(v) or int(v)==v
    return outputs
def masks():
    cells=[(y,x) for y in range(3) for x in range(4) if (y,x) not in ((0,0),(2,3))]
    for n in range(1024):
        blocked={p for i,p in enumerate(cells) if n&(1<<i)}
        yield {'scene_id':f'mask-{n:04d}','grid':[''.join('#' if (y,x) in blocked else '.' for x in range(4)) for y in range(3)],'start':[0,0],'goal':[2,3]}
def audit(name,scenes,prior=None):
    data=defaultdict(dict)
    for r in csv.DictReader(open(name)): data[r['scene_id']][r['method'],int(r['penalty'])]=r
    counts=[0,0,0,0]
    for s in scenes:
        sid=s['scene_id']; a=adj(s['grid']); start,goal=tuple(s['start']),tuple(s['goal'])
        ds,turn=dag_min_turns(a,start,goal); z=sparse_costs(a,start,goal)
        assert len(data[sid])==10
        for (method,penalty),r in data[sid].items():
            path=json.loads(r['path']); path=None if path is None else list(map(tuple,path))
            assert (path is None)==(ds is None)
            if path is None: assert not r['cost']; continue
            assert path[0]==start and path[-1]==goal and all(p in a for p in path)
            assert all(q in a[p] for p,q in zip(path,path[1:]))
            steps=len(path)-1; turns=sum(diff(p,q)!=diff(q,v) for p,q,v in zip(path,path[1:],path[2:]))
            assert steps==int(r['steps']) and turns==int(r['turns']) and steps+penalty*turns==int(r['cost'])
            if method=='bfs':
                assert steps==ds
                if prior is not None: assert json.loads(r['path'])==prior[sid]
            elif method=='lex': assert (steps,turns)==(ds,turn)
            elif method=='expanded': assert steps+penalty*turns==z[penalty]
            else: assert steps+penalty*turns>=z[penalty]
            counts[0]+=1
        counts[1]+=4; counts[2]+=1; counts[3]+=10
    return counts
def main():
    scenes=[json.loads(r) for r in open('scenes.jsonl')]; prior=None
    if len(sys.argv)>1:
        prior={r['scene_id']:json.loads(r['route']) for r in csv.DictReader(open(sys.argv[1])) if r['method']=='bfs'}
    for name,ss,old in [('original_routes.csv',scenes,prior),('exhaustive_routes.csv',masks(),None)]:
        a,b,c,d=audit(name,ss,old);print(f'{name}: {c} grids, {d} route records, {a} returned paths validated, {b} independent weighted sparse-oracle comparisons; lex DAG exact; prior BFS verified={old is not None}')
if __name__=='__main__': main()
