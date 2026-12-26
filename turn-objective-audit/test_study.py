import unittest
from study import bfs,expanded,collapsed,metrics,valid
from audit import adj,dag_min_turns,sparse_costs
class Tests(unittest.TestCase):
    def test_turn_count(self):
        self.assertEqual(metrics([(0,0),(0,1),(1,1),(2,1),(2,0)]),(4,2))
    def test_start_goal(self):
        g=['.']; p=(0,0)
        self.assertEqual(expanded(g,p,p,8),[p])
        self.assertEqual(sparse_costs(adj(g),p,p),{1:0,2:0,4:0,8:0})
    def test_disconnected(self):
        g=['.#.']; start=(0,0);goal=(0,2)
        for method in (bfs,lambda g,s,t:expanded(g,s,t,4),lambda g,s,t:collapsed(g,s,t,4)): self.assertIsNone(method(g,start,goal))
    def test_open_room(self):
        g=['....','....','....']; start=(0,0);goal=(2,3)
        self.assertEqual(metrics(expanded(g,start,goal,0)),(5,1))
        self.assertEqual(dag_min_turns(adj(g),start,goal),(5,1))
        self.assertEqual(sparse_costs(adj(g),start,goal)[8],13)
    def test_invalid(self):
        g=['.#','..']; self.assertFalse(valid(g,(0,0),(1,1),[(0,0),(1,1)]))
        self.assertFalse(valid(g,(0,0),(1,1),[(0,0),(0,1),(1,1)]))
        self.assertTrue(valid(g,(0,0),(1,1),[(0,0),(1,0),(1,1)]))
    def test_minimal_counterexample(self):
        g=["...#","....","...."]; p=(0,0); q=(2,3)
        self.assertEqual(metrics(expanded(g,p,q,4)),(5,1))
        self.assertEqual(metrics(collapsed(g,p,q,4)),(5,2))
        self.assertEqual(sparse_costs(adj(g),p,q)[4],9)
    def test_empty_route(self):self.assertEqual(metrics(None),(None,None))
if __name__=='__main__':unittest.main()
