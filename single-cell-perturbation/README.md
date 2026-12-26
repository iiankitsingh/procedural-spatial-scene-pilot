# How sensitive are synthetic virtual routes to a single map-cell correction?

This companion experiment extends the [procedural spatial-scene reasoning pilot](../README.md). The parent deliberately selects a blocked passage that disconnects the endpoints, so its 50% open/closed split does not measure the effects of arbitrary cell corrections. Here we examine all eligible single-cell changes in the 180 frozen open virtual grids, not only the designed closure cells. This is a discrete graph conformance experiment on invented 21×21 maps, not based on real buildings, actual navigation, or physical accessibility.

## Results

Every non-endpoint traversable cell is evaluated independently as one hypothetical map correction. The original development/held-out split is retained and the methods are not trained or tuned. There were 47,853 edited grids in total, including 35,743 on the 140 held-out layouts.

| Held-out family | Layouts | Eligible edits | Unchanged shortest distance | Longer route | No route |
|---|---:|---:|---:|---:|---:|
| Rooms | 80 | 24,223 | 23,609 (97.47%) | 210 (0.87%) | 404 (1.67%) |
| Maze | 60 | 11,520 | 7,910 (68.66%) | 0 (0%) | 3,610 (31.34%) |

Equal-layout-weighted mean no-route fractions are 1.67% in rooms and 31.35% in mazes. In the rooms, the longest observed additional distance after a single correction is 16 grid edges. Maze layouts are tree-like; they have no alternative route in the tested graph, so the observed change is either no effect or no route. This is a product of the generator, not a general statement about real mazes or buildings.

The door-specific subset in rooms contains 240 corrections (106 unchanged, 134 disconnected); the maze generator labels one intentionally selected closure cell as a door, so its 60 door-specific edits all disconnect by construction and are **not** comparable with arbitrary room doors. Percentages are counts within these synthetic fixtures, not probabilities of failures or independent samples.

## Conformance method

In a four-neighbor unit-cost grid, calculate shortest distances and path multiplicities using BFS from each endpoint. A cell is on every shortest path when its two distances sum to the original endpoint distance and the product of its endpoint path counts equals the total number of shortest paths. If it is not on every shortest path, at least one original shortest path survives its deletion, so distance is unchanged. Otherwise run a fresh BFS with that cell excluded. Use arbitrary-precision Python integers for path counts. Compare every resulting distance and outcome to the original study's independent bitset wavefront on the actual edited grid. This is a known finite-graph property, not a novel route-planning method.

[Protocol](PROTOCOL.md) was fixed before computing the results. All 180 base cases and 47,853 altered-grid distances agree with the independent oracle. Six controls passed, including exhaustive 1,024 binary wall masks on a 3×4 grid (295 connected, 1,912 eligible single-cell edits), known shortest-path counts, an unchanged alternative path, a unique path and a longer-route example. Output files reproduced byte-for-byte on a second run.

## Reproduce

Python 3.12+ standard library only. From this directory:

```sh
python perturb.py --source ../results/scenes.jsonl --out fresh-results
python audit.py ../results/scenes.jsonl fresh-results
python -m unittest -v
```

[Per-edit results](results/cells.csv), [per-layout counts](results/layouts.csv), [subgroup statistics](results/summary.csv). The original inputs are unchanged and fully synthetic, with no external or personal map data. Source SHA-256: 9000fc57949d8a5a326500c3cdff7191eb1130f6a57b280598ed6c96cab170eb.

Limitations: tree-like topology, four-neighbor cells, no geometry beyond occupancy, physical movement, human or robot behavior, real-world reliability, or building-code compliance. Not a peer-reviewed publication or a novel graph-search algorithm. Prepared with automated development assistance, no new licensing grant.
