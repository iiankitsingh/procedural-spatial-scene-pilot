import collections,csv,hashlib,heapq,itertools,json
from pathlib import Path

FREE={'.','d'}; DIRS=((-1,0),(0,1),(1,0),(0,-1)); LAMBDAS=(1,2,4,8)
SOURCE='9000fc57949d8a5a326500c3cdff7191eb1130f6a57b280598ed6c96cab170eb'
def neighbors(grid,p):
    y,x=p
    for i,(dy,dx) in enumerate(DIRS):
        q=y+dy,x+dx
        if 0<=q[0]<len(grid) and 0<=q[1]<len(grid[0]) and grid[q[0]][q[1]] in FREE: yield i,q
def reconstruct(parent,cur,oriented=False):
    path=[]
    while cur is not None:
        path.append(cur[0] if oriented else cur)
        cur=parent[cur]
    return path[::-1]
def bfs(grid,start,goal):
    queue=collections.deque([start]); parent={start:None}
    while queue:
        p=queue.popleft()
        if p==goal: return reconstruct(parent,p)
        for _,q in neighbors(grid,p):
            if q not in parent: parent[q]=p; queue.append(q)
    return None
def expanded(grid,start,goal,lam):
    initial=(start,None); parent={initial:None}; values={initial:(0,0,0)}
    clock=itertools.count(); heap=[((0,0,0),next(clock),initial)]
    while heap:
        key,_,state=heapq.heappop(heap)
        if values[state]!=key: continue
        p,d=state
        if p==goal:return reconstruct(parent,state,True)
        for j,q in neighbors(grid,p):
            turn=int(d is not None and d!=j); new=(key[0]+1+lam*turn,key[1]+1,key[2]+turn)
            st=(q,j)
            if st not in values or new<values[st]:
                values[st]=new; parent[st]=state; heapq.heappush(heap,(new,next(clock),st))
    return None
def collapsed(grid,start,goal,lam):
    parent={start:None}; values={start:(0,0,0)}; incoming={start:None}
    clock=itertools.count(); heap=[((0,0,0),next(clock),start)]
    while heap:
        key,_,p=heapq.heappop(heap)
        if values[p]!=key: continue
        d=incoming[p]
        if p==goal:return reconstruct(parent,p)
        for j,q in neighbors(grid,p):
            turn=int(d is not None and d!=j); new=(key[0]+1+lam*turn,key[1]+1,key[2]+turn)
            if q not in values or new<values[q]:
                values[q]=new; incoming[q]=j; parent[q]=p; heapq.heappush(heap,(new,next(clock),q))
    return None
def metrics(path):
    if path is None: return None,None
    delta=[(b[0]-a[0],b[1]-a[1]) for a,b in zip(path,path[1:])]
    assert all(d in DIRS for d in delta)
    return len(delta),sum(a!=b for a,b in zip(delta,delta[1:]))
def valid(grid,start,goal,path):
    if path is None: return False
    return path[0]==start and path[-1]==goal and all(0<=y<len(grid) and 0<=x<len(grid[0]) and grid[y][x] in FREE for y,x in path) and all(abs(a[0]-b[0])+abs(a[1]-b[1])==1 for a,b in zip(path,path[1:]))
def scenario(scene):
    grid=scene['grid']; start=tuple(scene['start']); goal=tuple(scene['goal'])
    routes=[('bfs',0,bfs(grid,start,goal)),('lex',0,expanded(grid,start,goal,0))]
    for lam in LAMBDAS:
        routes.append(('expanded',lam,expanded(grid,start,goal,lam)))
        routes.append(('collapsed',lam,collapsed(grid,start,goal,lam)))
    for method,lam,path in routes:
        length,turns=metrics(path)
        assert path is None or valid(grid,start,goal,path)
        yield dict(scene_id=scene['scene_id'],split=scene['split'],family=scene['family'],variant=scene['variant'],method=method,penalty=lam,reachable=path is not None,steps=length,turns=turns,cost=None if path is None else length+lam*turns,path=json.dumps(path,separators=(',',':')))
def masks():
    h,w=3,4; start=(0,0); goal=(h-1,w-1)
    cells=[(y,x) for y in range(h) for x in range(w) if (y,x) not in (start,goal)]
    for mask in range(1<<len(cells)):
        g=[['.']*w for _ in range(h)]
        for i,(y,x) in enumerate(cells):
            if mask>>i&1: g[y][x]='#'
        yield dict(scene_id=f'mask-{mask:04d}',split='exhaustive',family='3x4',variant='binary',grid=[''.join(r) for r in g],start=start,goal=goal)
def main():
    p=Path('scenes.jsonl'); assert hashlib.sha256(p.read_bytes()).hexdigest()==SOURCE
    scenes=[json.loads(r) for r in p.read_text().splitlines()]; assert len(scenes)==360
    for name,ss in [('original_routes.csv',scenes),('exhaustive_routes.csv',masks())]:
        with open(name,'w',newline='') as f:
            writer=None
            for scene in ss:
                for r in scenario(scene):
                    if writer is None: writer=csv.DictWriter(f,fieldnames=list(r));writer.writeheader()
                    writer.writerow(r)
if __name__=='__main__': main()
