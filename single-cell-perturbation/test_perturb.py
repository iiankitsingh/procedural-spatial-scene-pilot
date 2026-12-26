import unittest
from perturb import analyze,graph,wave
from audit import corrected,bitset_distance
class Controls(unittest.TestCase):
    def test_two_shortest_paths(self):
        base,total,rows=analyze(["..",".."],(0,0),(1,1));self.assertEqual((base,total),(2,2));self.assertTrue(all(r[-1]=="unchanged" for r in rows))
    def test_unique_path(self):
        base,total,rows=analyze(["...."],(0,0),(0,3));self.assertEqual((base,total),(3,1));self.assertTrue(all(r[-1]=="disconnected" for r in rows))
    def test_detour(self):
        base,total,rows=analyze(["...","..."],(0,0),(0,2));self.assertEqual(base,2)
        lookup={r[0]:r for r in rows};self.assertEqual(lookup[0,1][4:],(4,"detour"))
    def test_already_disconnected(self):
        self.assertEqual(analyze([".#."],(0,0),(0,2)),(None,0,[]))
    def test_exact_path_multiplicity(self):
        g=graph(["....","....","...."]);d,c=wave(g,(0,0));self.assertEqual((d[2,3],c[2,3]),(5,10))
    def test_all_small_masks(self):
        n=0;connected=0
        other=[(y,x) for y in range(3) for x in range(4) if (y,x) not in ((0,0),(2,3))]
        for mask in range(1<<len(other)):
            grid=[["."]*4 for _ in range(3)]
            for i,(y,x) in enumerate(other):
                if mask>>i&1:grid[y][x]="#"
            grid=["".join(r) for r in grid]
            base,_,rows=analyze(grid,(0,0),(2,3));self.assertEqual(base,bitset_distance(grid,(0,0),(2,3)))
            if base is not None:
                connected+=1
                for p,_,_,_,new,_ in rows:
                    self.assertEqual(new,bitset_distance(corrected(grid,*p),(0,0),(2,3)));n+=1
        self.assertGreater(n,0)
        print(f"Exhaustive control: 1024 masks, {connected} connected, {n} edited grids")
if __name__=="__main__":unittest.main()
