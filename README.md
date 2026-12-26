# Procedural spatial-scene reasoning
## A paired virtual-room navigation conformance pilot

An original CPU-only portfolio research artifact for Ankit Singh. Prepared with automated development assistance. This work is inspired by the general principle of procedural scene generation for spatial evaluation, as explored by [ProcTHOR (Deitke et al., NeurIPS 2022)](https://arxiv.org/abs/2206.06994), and by the idea of testing spatial logic separately from rendering in a future floor-plan project such as Plot3D. It does not use ProcTHOR assets or code, is not affiliated with that project, and is not a replication of its results.

**Scope:** original synthetic 21 × 21 occupancy grids, two-dimensional virtual movements, complete map information and fixed start/goal coordinates. No images are interpreted by an AI model, no model is trained, no 3D assets or physics engine are used, and no real robot behavior, deployment or safety conclusions are evaluated. These are reference algorithm conformance experiments, not novel navigation algorithms or a published academic benchmark.

![Eight examples of generated held-out open and closed virtual layouts](results/samples.svg)

### Follow-up research

- [Single-cell perturbation sensitivity](single-cell-perturbation/README.md): 47,853 synthetic map corrections, independently verified by bitset oracle. Arbitrary cell changes often leave shortest routes intact, unlike the intentionally selected closure intervention.

### Research question

How reliably can simple geometric path proposals and graph search determine a viable route in a generated indoor-like layout, especially when a single passage changes state or the topology differs from the development layouts?

A geometric heuristic can fail despite a route existing elsewhere. Conversely, a graph search may prove that no sequence of legal grid moves connects two cells. A spatial system should separate these two outcomes rather than label every failed path attempt an impossible route.

### Procedural dataset

The generator creates **180 distinct base layouts and 360 paired scenes**, each with a reachable open variant and a single-passage closure designed to disconnect the selected endpoints. Every base occupancy grid has a unique SHA-256 fingerprint, and the two variants share seed, endpoints, layout, and object placements. All data is invented and contains no personal, building-owner, floor-plan or external asset information.

Each virtual floor plan is a 21 × 21 grid bounded by walls. Only four-neighbor movement is allowed: one horizontal or vertical step costs one unit; diagonal movement and traversal through walls/objects/closed passages are forbidden.

- **Partitioned rooms:** four rectangular regions with three connected door openings, a room-adjacency tree, and four or twelve randomly placed rectangular obstacle footprints. Object placements that would break open-floor connectivity, overlap existing cells or cover door approaches are rejected. Start and goal are in distinct randomly selected rooms. One of the tree passages connecting the selected rooms is closed without changing anything else.
- **Maze:** corridors grown from a seeded randomized depth-first spanning tree on an odd-cell lattice; two or eight dead-end cells hold single-cell objects. Start and goal are in opposite quadrants. One intermediate passage on the generation tree's connecting route is closed. This maze-like topology is absent from development scenes.
- **Paired interventions:** exactly one open passage cell changes to closed per pair. The independent distance oracle confirms every designed open/closed case; it is not sufficient to assume the generator got it right.

The design is deliberately stratified. It does not sample real building layouts or assume that half of virtual-room tasks in the real world are disconnected.

| Split | Family | Low-clutter bases | High-clutter bases | Total paired scenes |
| --- | --- | ---: | ---: | ---: |
| Development | Rooms | 20 | 20 | 80 |
| Held out | Rooms | 40 | 40 | 160 |
| Held out | Maze | 30 | 30 | 120 |
| Total | | 90 | 90 | 360 |

Partitioned room seeds are 1000–1039 for development and 2000–2079 for holdout. Maze holdout seeds are 3000–3059. The seed sets, base occupancy fingerprints and scene IDs do not overlap. The development split supports implementation validation only: there is no trainable model, no learned policy and no tuning from held-out scenes. The evaluation uses the fixed methods below on all scenes.

Low/high clutter represent object-count treatments within each family, not directly comparable density scales across rooms and mazes. In held-out rooms, low-clutter objects occupy an average of 10.90 grid cells and high-clutter objects occupy 33.52; in mazes the counts are two and eight cells. Layouts and endpoint choices differ across clutter seeds, so observed differences are descriptive and do not isolate a causal clutter effect.

### Methods and independent ground truth

All four methods receive exactly the same occupancy grid and start/goal coordinates. The generation-time connectivity tree, closure-cell metadata and oracle label are not inputs to any planner. Grid marks convey which cells are traversable, not which routes are valid.

1. **Direct raster:** approximates the straight line with a monotone four-connected staircase, choosing the next axis step nearest the ideal line. It returns no route if a chosen step hits a block; it never searches around a block.
2. **Two L-shaped routes:** tries horizontal-then-vertical and vertical-then-horizontal, returning a path only if all cells in one proposal are free.
3. **Breadth-first search (BFS):** explores a unit-cost grid graph with a FIFO queue and records predecessor links.
4. **A-star (A*):** combines cost accumulated so far with Manhattan distance as an admissible, consistent heuristic for a four-neighbor unit-cost graph. The deterministic priority queue breaks ties by accumulated cost and coordinates.

An independent bitset-wavefront oracle encodes free cells as bits in a Python integer. It expands all frontier cells simultaneously, masks horizontal shifts at boundaries to prevent row-wrap, and counts wavefront rounds until the goal is reached. This oracle does not import the search implementations or their neighbor function, does not rely on generation's connectivity label, and does not reconstruct paths. It uses the same explicitly defined graph semantics. On the finite grid, a wavefront that exhausts without reaching the goal indicates no path exists.

The evaluation checks every returned route's endpoints, free-cell occupancy, and four-neighbor step validity. Path length counts unit edges, not nodes. Returned paths are compared to the oracle distance. Node expansion counts are recorded only for graph search: one popped valid state counts as an expansion, including the goal if reached. These are algorithmic work counts, **not execution time or a hardware speedup metric**.

### Actual held-out results

There are 140 reachable and 140 disconnected held-out scenes.

| Method | Valid routes / reachable | Success on reachable | Optimal routes among successes | No route / disconnected | Invalid routes returned |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct raster | 5 / 140 | 3.57% | 5 / 5 | 140 / 140 | 0 |
| Two L-shaped routes | 8 / 140 | 5.71% | 8 / 8 | 140 / 140 | 0 |
| BFS | 140 / 140 | 100% | 140 / 140 | 140 / 140 | 0 |
| A* | 140 / 140 | 100% | 140 / 140 | 140 / 140 | 0 |

The two simple heuristics, when successful, use monotone shortest paths. Their conditional path lengths are therefore not the main performance problem. They fail to find a valid route in 135 and 132 reachable scenes, respectively. On disconnected cases, returning no route is correct operational behavior but **does not certify that no route exists** for either non-exhaustive heuristic. BFS and A* exhaust reachable space on such a case and can decide reachability under the defined finite grid model.

| Held-out reachable subgroup | Direct raster | Two L-shaped routes | BFS | A* |
| --- | ---: | ---: | ---: | ---: |
| Rooms, low clutter (40) | 3 | 6 | 40 | 40 |
| Rooms, high clutter (40) | 2 | 2 | 40 | 40 |
| Maze, low clutter (30) | 0 | 0 | 30 | 30 |
| Maze, high clutter (30) | 0 | 0 | 30 | 30 |

The average oracle shortest route is 21.44 edges for reachable room layouts versus 61.17 in the maze layouts. Both complete graph-search methods retain exact shortest-path agreement even in the maze family, while the restricted route proposals fail on all 60 maze cases. This does not establish generalization of a trained neural model.

| Held-out subset | BFS mean expanded nodes | A* mean expanded nodes |
| --- | ---: | ---: |
| Reachable (140) | 152.96 | 92.11 |
| Disconnected (140) | 119.28 | 119.28 |

**Finding 1:** Route proposal failure and proven disconnection require separate labels. This matters when a virtual floor-plan viewer proposes a path and a blocked door changes connectivity.

**Finding 2:** Under the tested graphs, A* produced the same optimal path lengths as BFS while expanding 39.8% fewer nodes on reachable cases on average. Both had the same mean expansion count on disconnected cases. The direction of this result is expected from a goal-directed heuristic; it is empirical verification on these fixtures, not a new algorithm or broad speed claim.

All 360 scenes were evaluated by all four methods, yielding 1,440 rows, including development. The exhaustive small-grid cross-check compares the independent oracle and both graph searches on all 1,024 binary wall masks with fixed free corners in a non-square 3 × 4 grid. The test suite also checks route invalidity, deterministic generation, layout independence between splits, one-cell paired perturbations, non-overlapping objects, distinct endpoints, oracle reachability and exact replay of raw artifacts. Eight tests passed.

### Reproduce the study

Run with CPython 3.12.16 (validated on Linux x86_64); no third-party Python dependencies, network calls, models or paid compute are required.

```sh
sh run.sh
```

The script runs the complete generator/evaluator, regenerates the sample SVG, and runs the unit tests. Run from any working directory, with `python3` available. `runtime.txt` documents the tested interpreter. The Python random generator is seeded; actual cross-version/platform equivalence has not been tested. Generated JSONL, CSV, JSON and SVG outputs were byte-identical across successive runs and a fresh extraction on this environment. The optional PNG preview was rendered from the SVG with Inkscape and inspected visually; the SVG, not the raster preview, is the reproducible primary graphic.

Evidence:

- `scenes.py`: deterministic layout generator; `evaluate.py`: four planners, independent oracle and metrics.
- `results/scenes.jsonl`: 360 complete labeled-by-construction virtual scene inputs, including pair IDs, grid strings, objects, doors, endpoints, regimes, seeds and fingerprints. Oracle distances are calculated independently during evaluation, not included as model inputs.
- `results/evaluations.csv`: each method-scene result, actual path as JSON, valid/optimal flags, path length and oracle distance, work counts where applicable.
- [Optional external route proposal scorer](EXTERNAL-SCORER.md): strict JSONL submissions scored against the frozen public fictional grids; independent shortest-distance oracle, explicit absence/invalid statuses and input fingerprints. No frozen results are changed.
- `results/summary.json`: stratified outcome counts, conditional length ratios and expansion means.
- `render_samples.py`, `results/samples.svg` and `results/samples.png`: four predefined held-out open/closed scene pairs; blue line is actual A* path.
- `test_study.py`: regression validation and deterministic independent replay.

### Limitations and next steps

This study uses one deliberately artificial grid family of four partitioned rectangular rooms and one tree-maze family. Closure cases are intentionally chosen to disconnect endpoints; it does not measure arbitrary door closure effects or real disconnection prevalence. The datasets are paired, not independent random samples. No statistical significance, confidence intervals or speed benchmarks are claimed. No dynamics, diagonal actions, clearance constraints, obstacle shape beyond cells, semantic object recognition, real-metric coordinates, camera input, perception errors, navigation in continuous 3D, agent control, or building-code compliance is assessed. Complete occupancy maps and endpoint coordinates are given, unlike realistic perception-limited systems.

A next research step could introduce multiple loops and non-critical door perturbations, explicitly randomize clutter interventions on identical base layouts, then evaluate sensitivity of shortest paths under partially observed maps. That would increase experimental breadth; it would still not establish real-world robot behavior. The present pilot is a bounded reference for validating virtual spatial reasoning before more complex rendering or perception experiments.

### Follow-up: external street-grid pathfinding benchmark

[Moving AI street-grid audit](movingai-street-grid-audit/README.md) compares four movement contracts across 90 fixed benchmark scenarios from three external grids. Corner-safe A* and Dijkstra match all 180 official reference checks; all 360 paths were independently validated. A* expanded 76.84% fewer states than Dijkstra under the same movement contract and tie rule. Six tests and exact aggregate Mac replay passed. No runtime, navigation, or safety claim; original maps and paths are not redistributed.

### Follow-up: turn-dependent virtual graph objectives

[Turn-objective audit](turn-objective-audit/README.md) evaluates 360 original synthetic grids and 1,024 exhaustive toy masks. Lexicographic shortest routes reduced turns on 55/140 reachable held-out grids without increasing length; independent orientation-expanded graph oracle confirmed all 5,536 weighted comparisons. Seven tests and exact Mac replay passed. Pure virtual graph-state modeling; no real navigation, robotic control, safety, or accessibility claim.
