import collections
import csv
import hashlib
import itertools
import json
import pathlib
import unittest
import xml.etree.ElementTree as ET

import scenes
import evaluate as ev

class SceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples=list(scenes.generate())
        cls.rows=[r for s in cls.samples for r in ev.evaluate_scene(s)]

    def test_deterministic_distinct_splits(self):
        self.assertEqual(self.samples,list(scenes.generate()))
        self.assertEqual(len(self.samples),360)
        self.assertEqual(len({s["scene_id"] for s in self.samples}),360)
        open_scenes=[s for s in self.samples if s["variant"]=="open"]
        self.assertEqual(len(open_scenes),180)
        self.assertEqual(len({s["layout_sha256"] for s in open_scenes}),180)
        for s in open_scenes:
            self.assertEqual(s["layout_sha256"],hashlib.sha256("\n".join(s["grid"]).encode()).hexdigest())
        dev=[s for s in open_scenes if s["split"]=="dev"]
        test=[s for s in open_scenes if s["split"]=="test"]
        self.assertFalse({s["seed"] for s in dev}&{s["seed"] for s in test})
        self.assertEqual({s["family"] for s in dev},{"rooms"})
        self.assertEqual({s["family"] for s in test},{"rooms","maze"})
        self.assertEqual((len(dev),len(test)),(40,140))

    def test_objects_walls_doors_and_endpoint_nonoverlap(self):
        for s in self.samples:
            grid=s["grid"]
            self.assertEqual((len(grid),{len(row) for row in grid}),(21,{21}))
            self.assertTrue(all(c=="#" for c in grid[0]+grid[-1]))
            self.assertTrue(all(row[0]==row[-1]=="#" for row in grid))
            objects=[tuple(p) for o in s["objects"] for p in o]
            doors=[tuple(d["cell"]) for d in s["doors"]]
            self.assertEqual(len(objects),len(set(objects)))
            self.assertEqual(len(doors),len(set(doors)))
            self.assertFalse(set(objects)&set(doors))
            self.assertEqual(set(objects),{(y,x) for y,row in enumerate(grid) for x,c in enumerate(row) if c=="o"})
            self.assertEqual(set(doors),{(y,x) for y,row in enumerate(grid) for x,c in enumerate(row) if c in ("d","x")})
            for d in s["doors"]:
                y,x=d["cell"]
                self.assertEqual(grid[y][x],"d" if d["state"]=="open" else "x")
            for endpoint in ("start","goal"):
                q=tuple(s[endpoint])
                self.assertTrue(ev.open_at(grid,q))
                self.assertNotIn(q,objects+doors)
            self.assertNotEqual(s["start"],s["goal"])
            if s["family"]=="rooms":
                self.assertEqual(len(s["objects"]),4 if s["density_regime"]=="low" else 12)
                self.assertEqual(len(doors),3)

    def test_paired_closure_connectivity_and_one_cell_change(self):
        pairs=collections.defaultdict(list)
        for s in self.samples:pairs[s["base_id"]].append(s)
        self.assertEqual(len(pairs),180)
        for pair in pairs.values():
            a,b=sorted(pair,key=lambda s:s["variant"],reverse=True)
            self.assertEqual((a["variant"],b["variant"]),("open","closed"))
            for field in ("seed","split","family","density_regime","start","goal","objects","layout_sha256","closure_cell"):
                self.assertEqual(a[field],b[field])
            diff=[(y,x) for y in range(21) for x in range(21) if a["grid"][y][x]!=b["grid"][y][x]]
            self.assertEqual(diff,[tuple(a["closure_cell"])])
            y,x=diff[0]
            self.assertEqual((a["grid"][y][x],b["grid"][y][x]),("d","x"))
            self.assertIsNotNone(ev.bitset_distance(a["grid"],tuple(a["start"]),tuple(a["goal"])))
            self.assertIsNone(ev.bitset_distance(b["grid"],tuple(b["start"]),tuple(b["goal"])))

    def test_oracle_known_and_invalid_path(self):
        self.assertEqual(ev.bitset_distance(["...","..."],(0,0),(1,2)),3)
        self.assertEqual(ev.bitset_distance([".#.","..."],(0,0),(0,2)),4)
        self.assertIsNone(ev.bitset_distance([".#.",".#."],(0,0),(0,2)))
        self.assertIsNone(ev.bitset_distance([".#","#."],(0,0),(1,1)))
        self.assertFalse(ev.valid_path(["...","..."],(0,0),(0,2),[(0,0),(0,2)]))
        self.assertFalse(ev.valid_path([".#.","..."],(0,0),(0,2),[(0,0),(0,1),(0,2)]))
        self.assertTrue(ev.valid_path([".#.","..."],(0,0),(0,2),[(0,0),(1,0),(1,1),(1,2),(0,2)]))
        # A direct route is not a connectivity proof.
        self.assertIsNone(ev.direct_raster([".#.","..."],(0,0),(0,2)))
        self.assertIsNone(ev.two_l_routes([".#.","..."],(0,0),(0,2)))
        self.assertIsNotNone(ev.bfs([".#.","..."],(0,0),(0,2))[0])
        self.assertIsNotNone(ev.direct_raster(["...","..."],(0,0),(1,2)))

    def test_exhaustive_small_grid_oracle_crosscheck(self):
        # Check all 2^10 wall patterns in a non-square 3x4 grid, fixed free corners.
        h,w=3,4
        start,goal=(0,0),(h-1,w-1)
        cells=[p for p in itertools.product(range(h),range(w)) if p not in (start,goal)]
        for bits in range(1<<len(cells)):
            grid=[["."]*w for _ in range(h)]
            for i,(y,x) in enumerate(cells):
                if bits&(1<<i):grid[y][x]="#"
            oracle=ev.bitset_distance(grid,start,goal)
            for planner in (ev.bfs,ev.astar):
                path,_=planner(grid,start,goal)
                if oracle is None:self.assertIsNone(path)
                else:
                    self.assertTrue(ev.valid_path(grid,start,goal,path))
                    self.assertEqual(len(path)-1,oracle)

    def test_all_planner_outputs_and_metrics(self):
        self.assertEqual(len(self.rows),1440)
        for r in self.rows:
            if r["route_returned"]:
                self.assertTrue(r["valid_route"])
                self.assertTrue(r["reachable"])
                self.assertGreaterEqual(r["route_length"],r["oracle_distance"])
            if r["method"] in ("bfs","astar"):
                self.assertEqual(r["route_returned"],r["reachable"])
                if r["reachable"]:self.assertTrue(r["optimal"])
        grouped=ev.summarize(self.rows)
        self.assertEqual(grouped["test/all/all/all"]["astar"]["valid_routes_reachable"],140)
        self.assertEqual(grouped["test/all/all/all"]["bfs"]["no_route_on_disconnected"],140)

    def test_svg_audit_contains_four_open_routes(self):
        svg=ET.parse("results/samples.svg").getroot()
        ns={"s":"http://www.w3.org/2000/svg"}
        self.assertEqual(len(svg.findall(".//s:polyline",ns)),4)
        self.assertEqual(len(svg.findall(".//s:circle",ns)),16)
        labels=[n.text for n in svg.findall(".//s:text",ns)]
        self.assertEqual(sum(s=="Closed · no path exists" for s in labels),4)

    def test_raw_artifact_replay(self):
        target=pathlib.Path("results")
        saved=[json.loads(x) for x in (target/"scenes.jsonl").read_text().splitlines()]
        self.assertEqual(saved,self.samples)
        summary=json.loads((target/"summary.json").read_text())
        self.assertEqual(summary["groups"],ev.summarize(self.rows))
        with (target/"evaluations.csv").open(newline="") as f:
            raw=list(csv.DictReader(f))
        self.assertEqual(len(raw),len(self.rows))
        for a,b in zip(raw,self.rows):
            for key,value in b.items():
                if key=="route":
                    self.assertEqual(json.loads(a[key]),json.loads(json.dumps(value)))
                else:
                    self.assertEqual(a[key],"" if value is None else str(value))

if __name__=="__main__":unittest.main()
