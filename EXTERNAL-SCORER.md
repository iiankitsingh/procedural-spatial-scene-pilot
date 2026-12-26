# External virtual-grid proposal scorer

This optional, dependency-free tool scores **abstract paths on the frozen
fictional occupancy grids** already published with this pilot. It does
not generate new benchmark data, alter the original four planners or
results, or evaluate real-world movement, navigation, safety, geodata,
robotics or deployment. These are public test fixtures, not a blind or
unseen benchmark.

## Input and command

A UTF-8 JSON Lines file containing exactly one record per scene in the
selected split (80 development, 280 test, or 360 all). Each record has
exactly the fields `scene_id` and `route`. Route coordinates are integer
`[row,column]` pairs, including both endpoints, in traversal order; use
JSON `null` when the proposing method returns no path. Example schema
(one record only, not a complete submission):

```json
{"scene_id":"dev-rooms-1000-open","route":null}
```

```sh
python3 score_routes.py proposed-routes.jsonl --split test > my-score.json
python3 -m unittest -v test_external_scorer.py
```

The tool reads the fixed `results/scenes.jsonl` adjacent to the code,
verifies its pinned SHA-256 and exact expected scene IDs, then emits JSON
to stdout only. Use a separate output file, not a frozen artifact.
Unknown, missing or duplicate IDs, malformed coordinates, extra fields,
duplicate JSON keys and unreadable/invalid JSONL fail before any report
is emitted; exit 1 is a submission/schema error. A well-formed but
incorrect proposal is scored normally (exit 0 is a completed score,
not a guarantee of success).

The scorer uses the existing independent packed-bitset shortest-distance
oracle and verifies endpoint identity, walkable cells and four-neighbor
unit moves. Repeated cells are allowed in a returned walk; path length
counts edges, not cells. An empty array is an invalid returned path,
not absence. A structurally valid coordinate array with a wrong endpoint,
blocked/outside cell or illegal step is an invalid returned path.

Report statuses are `valid_route`, `invalid_route`,
`no_route_reachable`, and `no_route_disconnected`. The latter is correct
operational behavior under the frozen reference oracle, but a null
submission does **not** prove no route exists. The report gives
reachability, valid-route rate conditional on reachable scenes, exact
shortest-route count, and detour ratio conditional on success. No graph
expansion or runtime metric is inferred from submitted paths.
Reports carry exact input/reference byte SHA-256 values, selected split,
schema version and per-scene status in reference order. Formatting
changes in otherwise identical JSONL submissions change the input hash.
