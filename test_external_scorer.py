import collections
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import score_routes as scorer

ROOT = Path(__file__).resolve().parent


def encode(rows):
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode()


def shortest_walk(scene):
    # Independent explicit grid traversal oracle, without evaluator functions.
    grid = scene["grid"]
    start, goal = tuple(scene["start"]), tuple(scene["goal"])
    pending = collections.deque([(start, 0)])
    seen = {start}
    while pending:
        (row, col), distance = pending.popleft()
        if (row, col) == goal:
            return distance
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            p = row + dy, col + dx
            if (0 <= p[0] < len(grid) and 0 <= p[1] < len(grid[p[0]])
                    and grid[p[0]][p[1]] in ".d" and p not in seen):
                seen.add(p)
                pending.append((p, distance + 1))
    return None


class ExternalScorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = scorer.REFERENCE.read_bytes()
        cls.scenes = scorer.load_reference(cls.reference, "all")
        with (ROOT / "results/evaluations.csv").open(newline="") as stream:
            cls.archived = list(csv.DictReader(stream))
        cls.summary = json.loads((ROOT / "results/summary.json").read_text())["groups"]

    def predictions(self, method="bfs", split="all"):
        return [{"scene_id": row["scene_id"], "route": json.loads(row["route"])}
                for row in self.archived if row["method"] == method
                and (split == "all" or row["split"] == split)]

    def test_frozen_all_method_record_and_summary_replay(self):
        for method in ("direct_raster", "two_l_routes", "bfs", "astar"):
            data = encode(self.predictions(method))
            result = scorer.score(self.reference, data, "all")
            self.assertEqual(result["predictions_sha256"], scorer.sha256(data))
            self.assertEqual(result["reference_sha256"], scorer.REFERENCE_SHA256)
            archived = [r for r in self.archived if r["method"] == method]
            self.assertEqual(len(result["records"]), 360)
            for expected, row in zip(archived, result["records"]):
                for key in ("scene_id", "split", "family", "variant", "density_regime",
                            "oracle_distance", "reachable", "route_returned", "valid_route",
                            "route_length", "optimal", "detour_ratio"):
                    self.assertEqual("" if row[key] is None else str(row[key]), expected[key])
            for split in ("dev", "test"):
                observed = result["groups"][split]
                expected = self.summary[f"{split}/all/all/all"][method]
                for key in set(observed) & expected.keys():
                    self.assertEqual(observed[key], expected[key], (method, split, key))

    def test_independent_explicit_graph_oracle_on_all_360_scenes(self):
        data = encode(self.predictions())
        result = scorer.score(self.reference, data, "all")
        for scene, row in zip(self.scenes, result["records"]):
            self.assertEqual(shortest_walk(scene), row["oracle_distance"])
        self.assertEqual(result["groups"]["selected"]["optimal_routes"], 180)
        self.assertEqual(result["groups"]["selected"]["no_route_on_disconnected"], 180)

    def test_split_coverage_order_and_fingerprints(self):
        for split, count in (("dev", 80), ("test", 280)):
            rows = self.predictions(split=split)
            a = scorer.score(self.reference, encode(rows), split)
            b = scorer.score(self.reference, encode(list(reversed(rows))), split)
            self.assertEqual(len(a["records"]), count)
            self.assertEqual(a["records"], b["records"])
            self.assertEqual(a["groups"], b["groups"])
            self.assertNotEqual(a["predictions_sha256"], b["predictions_sha256"])
        with self.assertRaisesRegex(ValueError, "Unexpected scene_id"):
            scorer.score(self.reference, encode(self.predictions()), "test")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            scorer.score(self.reference + b"\n", encode(self.predictions()), "all")

    def test_no_route_vs_invalid_return_vs_valid_detour(self):
        rows = self.predictions(split="dev")
        baseline = scorer.score(self.reference, encode(rows), "dev")
        self.assertEqual(baseline["groups"]["selected"]["valid_routes_reachable"], 40)
        # The first open scene has a complete archived BFS route.
        route = rows[0]["route"]
        self.assertIsNotNone(route)
        scene = self.scenes[0]
        variants = [
            (None, "no_route_reachable"),
            ([], "invalid_route"),
            ([route[0]], "invalid_route"),
            ([route[0], route[-1]], "invalid_route"),
            ([[-1, -1]] + route, "invalid_route"),
            (route[:1] + [[0, 0]] + route[1:], "invalid_route"),
            (route[:2] + [route[0]] + route[1:], "valid_route"),
        ]
        for changed, status in variants:
            rows[0]["route"] = changed
            result = scorer.score(self.reference, encode(rows), "dev")
            record = result["records"][0]
            self.assertEqual(record["status"], status)
            self.assertEqual(record["oracle_distance"], shortest_walk(scene))
            if status == "valid_route":
                self.assertFalse(record["optimal"])
                self.assertGreater(record["detour_ratio"], 1)
        rows[0]["route"] = route
        rows[1]["route"] = route  # Same path on intentionally disconnected paired grid.
        result = scorer.score(self.reference, encode(rows), "dev")
        self.assertEqual(result["records"][1]["status"], "invalid_route")
        self.assertEqual(result["groups"]["selected"]["no_route_on_disconnected"], 39)

    def test_schema_failures_reject_complete_report(self):
        rows = self.predictions(split="dev")
        cases = [
            (encode(rows[1:]), "Missing"),
            (encode(rows + rows[:1]), "Duplicate prediction"),
            (encode([{"scene_id":"unknown","route":None}] + rows[1:]), "Unexpected"),
            (encode([{**rows[0],"extra":True}] + rows[1:]), "exactly"),
            (encode([{**rows[0],"route":[[True,0]]}] + rows[1:]), "integer"),
            (encode([{**rows[0],"route":[[1.0,0]]}] + rows[1:]), "integer"),
            (encode([{**rows[0],"route":"null"}] + rows[1:]), "null or"),
            (b'{"scene_id":"a","scene_id":"a","route":null}\n', "Duplicate JSON key"),
            (b'\xff', "UTF-8"),
            (encode(rows) + b'\n', "empty line"),
        ]
        for data, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    scorer.score(self.reference, data, "dev")

    def test_cli_stdout_only_and_deterministic_report(self):
        original = {p: p.read_bytes() for p in (ROOT / "results").iterdir() if p.is_file()}
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "proposals.jsonl"
            data.write_bytes(encode(self.predictions("astar", "test")))
            args = [sys.executable, str(ROOT/"score_routes.py"), str(data), "--split", "test"]
            a = subprocess.run(args, cwd=tmp, capture_output=True)
            b = subprocess.run(args, cwd=tmp, capture_output=True)
            self.assertEqual(a.returncode, 0, a.stderr)
            self.assertEqual(a.stdout, b.stdout)
            self.assertEqual(json.loads(a.stdout)["groups"]["selected"]["optimal_routes"], 140)
            data.write_bytes(b'{}\n')
            error = subprocess.run(args, cwd=tmp, capture_output=True)
            self.assertEqual(error.returncode, 1)
            self.assertEqual(error.stdout, b"")
            self.assertIn(b"Cannot score predictions", error.stderr)
        self.assertEqual(original, {p: p.read_bytes() for p in original})


if __name__ == "__main__":
    unittest.main()
