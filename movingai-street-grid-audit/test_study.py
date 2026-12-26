import math, unittest
from pathlib import Path
import numpy as np
from scipy.sparse.csgraph import dijkstra
from study import adjacency,search,load_map,load_scen,MAPS
from audit import graph_mask

class GridTests(unittest.TestCase):
    def test_open_diagonal(self):
        grid=("..","..")
        for mode,want in (("astar",math.sqrt(2)),("dijkstra",math.sqrt(2)),("manhattan",2),("permissive",math.sqrt(2))):
            cost,_,path=search(adjacency(grid,mode),2,(0,0),(1,1),mode)
            self.assertAlmostEqual(cost,want); self.assertEqual((path[0],path[-1]),(0,3))
    def test_one_corner_blocked_requires_turn(self):
        grid=(".@","..")
        for mode,want in (("astar",2),("dijkstra",2),("manhattan",2),("permissive",math.sqrt(2))):
            self.assertAlmostEqual(search(adjacency(grid,mode),2,(0,0),(1,1),mode)[0],want)
    def test_two_blocked_corners_disconnect(self):
        grid=(".@","@.")
        self.assertTrue(math.isinf(search(adjacency(grid,"astar"),2,(0,0),(1,1),"astar")[0]))
        self.assertAlmostEqual(search(adjacency(grid,"permissive"),2,(0,0),(1,1),"permissive")[0],math.sqrt(2))
    def test_start_goal_same(self):
        self.assertEqual(search(adjacency((".",),"astar"),1,(0,0),(0,0),"astar"),(0.0,1,[0]))
    def test_independent_all_pairs(self):
        grid=("...@","@...","..@.","....")
        mask=np.array([list(k) for k in grid])=="."
        for mode in ("astar","manhattan","permissive"):
            oracle=dijkstra(graph_mask(mask,mode),directed=True)
            g=adjacency(grid,mode)
            for start in g:
                for goal in g:
                    self.assertAlmostEqual(search(g,4,divmod(start,4),divmod(goal,4),mode)[0],oracle[start,goal])
    def test_external_case_selection(self):
        for name in MAPS:
            grid=load_map(Path("data"),name)
            rows,buckets,total=load_scen(Path("data"),name)
            self.assertEqual(len(grid),256)
            self.assertEqual(len(rows),30); self.assertEqual(len({r[1] for r in rows}),10)
            self.assertGreater(total,900)

if __name__=="__main__": unittest.main()
