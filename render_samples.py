"""Deterministic SVG visual audit for four predefined held-out layout pairs."""
from pathlib import Path
from xml.sax.saxutils import escape
from scenes import generate
from evaluate import astar,bitset_distance

def main():
    chosen={"test-rooms-2000","test-rooms-2001","test-maze-3000","test-maze-3001"}
    by_id={s["scene_id"]:s for s in generate() if s["base_id"] in chosen}
    w,h=1210,735
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
         '<title id="title">Four virtual floor-plan pairs before and after closing a critical passage</title>',
         '<desc id="desc">Rooms and maze layouts. Open panels display an optimal A-star path; closed panels show the same start and goal with a blocked passage. The lower panels are disconnected.</desc>',
         '<rect width="1210" height="735" fill="#ffffff"/>',
         '<g font-family="system-ui,sans-serif" fill="#172b3a">',
         '<text x="32" y="38" font-size="25" font-weight="700">Virtual room navigation · held-out scene pairs</text>',
         '<text x="32" y="64" font-size="14" fill="#455668">Procedural top-down grids, not photographs or 3D simulations. Same layout and endpoints; one passage changes state.</text>']
    colors={"#":"#405263",".":"#f2f5f7","o":"#d4a067","d":"#a9d9b6","x":"#c73e47"}
    bases=["test-rooms-2000","test-rooms-2001","test-maze-3000","test-maze-3001"]
    labels=["Rooms · low clutter","Rooms · high clutter","Maze · low clutter","Maze · high clutter"]
    cell=11
    for col,(base,label) in enumerate(zip(bases,labels)):
        x0=38+col*295
        svg.append(f'<text x="{x0}" y="101" font-size="16" font-weight="700">{escape(label)}</text>')
        for row,variant in enumerate(("open","closed")):
            s=by_id[base+"-"+variant];g=s["grid"];start=tuple(s["start"]);goal=tuple(s["goal"])
            d=bitset_distance(g,start,goal);y0=130+row*285
            status=f"Open · optimal length {d}" if d is not None else "Closed · no path exists"
            svg.append(f'<text x="{x0}" y="{y0-9}" font-size="13" fill="#455668">{escape(status)}</text>')
            for y,line in enumerate(g):
                for x,c in enumerate(line):
                    svg.append(f'<rect x="{x0+x*cell}" y="{y0+y*cell}" width="{cell}" height="{cell}" fill="{colors[c]}"/>')
            svg.append(f'<rect x="{x0}" y="{y0}" width="{21*cell}" height="{21*cell}" fill="none" stroke="#405263" stroke-width="1"/>')
            path,_=astar(g,start,goal)
            if path:
                points=" ".join(f"{x0+x*cell+cell/2},{y0+y*cell+cell/2}" for y,x in path)
                svg.append(f'<polyline points="{points}" fill="none" stroke="#2676b8" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>')
            for point,color,label2 in ((start,"#047857","S"),(goal,"#a21caf","G")):
                y,x=point;cx=x0+x*cell+cell/2;cy=y0+y*cell+cell/2
                svg.append(f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="{color}" stroke="#ffffff" stroke-width="1"/>')
                svg.append(f'<text x="{cx}" y="{cy+2.6}" text-anchor="middle" font-size="7" fill="white" font-weight="700">{label2}</text>')
    entries=[("#405263","Wall"),("#f2f5f7","Free floor"),("#d4a067","Object"),("#a9d9b6","Open passage"),("#c73e47","Closed passage"),("#2676b8","A* route"),("#047857","Start"),("#a21caf","Goal")]
    x=38
    for color,label in entries:
        svg.append(f'<rect x="{x}" y="690" width="14" height="14" rx="2" fill="{color}" stroke="#455668" stroke-width=".4"/>')
        svg.append(f'<text x="{x+19}" y="702" font-size="12">{label}</text>')
        x+=len(label)*7+39
    svg.append('</g></svg>')
    Path("results/samples.svg").write_text("\n".join(svg)+"\n")

if __name__=="__main__":main()
