# Why the movement contract matters: external street-grid pathfinding benchmark

An extension to the [procedural spatial-scene pilot](../README.md). The original pilot used generated four-neighbor floorplan cells. This study uses an established independent benchmark from Moving AI Lab, three 256×256 discretized street-map grids with externally supplied scenario reference costs (Berlin, Boston and London), and a fixed bucket-stratified sample of 90 scenarios. Unlike the earlier synthetic pilot, this benchmark's reference movement model supports diagonal cost √2 but forbids cutting corners through blocked cells. These are historical research grids, not actual pedestrian/vehicle navigation models, and the study makes no safety or real-world route recommendations.

## Results

| Map | Scenarios / official agreement | A* expansion reduction vs Dijkstra | Four-neighbor cost higher | Corner-cutting cost lower |
|---|---:|---:|---:|---:|
| Berlin | 30/30 | 80.01% | 28/30 | 20/30 |
| Boston | 30/30 | 78.83% | 28/30 | 22/30 |
| London | 30/30 | 71.73% | 28/30 | 21/30 |
| All selected | 90/90 | 76.84% | 84/90 | 63/90 |

Both exact Dijkstra and octile-heuristic A* match all 90 externally supplied scenario costs within 1e-6 grid-cost units. The four-neighbor route cost exceeds the eight-neighbor official cost in 84 cases (mean relative excess 23.06%). Permitting corner-cutting lowers cost in 63 cases (mean reduction 0.82%). The apparently better cost under the permissive rule is **not** a better solution to the official task: it solves a different graph. The exact corner-safe A* expands 542,575 states total, compared with 2,343,119 state expansions for Dijkstra, a 76.84% reduction on these fixed scenarios and this specific tie rule. Expansion counts include the goal pop, not stale entries. This is not a runtime benchmark; alternative heuristics, implementations and tie choices can vary.

## Methods and validity

[PROTOCOL.md](PROTOCOL.md) was frozen before data retrieval and outcomes. File formats, diagonal weights and corner constraints are specified by the benchmark's [format documentation](https://www.movingai.com/benchmarks/formats.html). Our implementation precomputes adjacency on passable cells; Dijkstra is A* with zero heuristic, octile for the eight-neighbor graph, Manhattan for four neighbors. The independent audit constructs a separate sparse graph using vectorized NumPy coordinate masks and calls SciPy's directed sparse Dijkstra. Every computed path is checked for endpoints, in-grid adjacency, passability, corner constraints and cost recomputed from counts of diagonal/orthogonal steps.

The three maps provide 48,147, 47,768 and 47,929 passable cells and 930, 950 and 1000 scenario records, respectively. For each, the first three source records in each of ten evenly spaced observed buckets were selected according to the frozen rule (30 per map). This is deterministic coverage of differing nominal difficulty buckets, not a random or population-representative sample.

All 360 search paths and independently built graph comparisons passed; 180 official comparisons passed (two algorithms × 90). Maximum discrepancy to official published decimal lengths 8.82e-8, maximum to SciPy 9.09e-13, path-coordinate cost 2.05e-12. Six unit tests passed; independent Apple M1 replay reproduced the aggregate result artifacts exactly. Tests include blocked-corner reachability, same endpoint, and all-pairs comparison on an independent small grid. A full replay generated identical result files, including local per-scenario/path evidence. Only aggregate results are included in the archive; the detailed intermediate path evidence is regenerated during reproduction.

## Reproduce

Executed under CPython 3.12.16, Linux x86-64, NumPy 2.3.5 and SciPy 1.17.0. Install these versions in an isolated environment. From this directory:

```sh
python -m pip install -r requirements.txt
sha256sum -c FROZEN.sha256
sh fetch.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest -v
python study.py --out fresh-results
python audit.py --out fresh-results
for f in summary.csv map_counts.csv audit.txt; do diff "results/$f" "fresh-results/$f"; done
sha256sum -c ARTIFACTS.sha256
```

A fetch failure must not silently substitute other data. Original test records and maps are not redistributed; the zip SHA256 pins in data/SOURCES.sha256 are from the official site. Local outputs containing path coordinates are excluded from the archive.

### Source and attribution

Nathan R. Sturtevant (2012), Benchmarks for Grid-Based Pathfinding, IEEE Transactions on Computational Intelligence and AI in Games 4(2), 144–148, [benchmark page](https://movingai.com/benchmarks/grids.html). [Street-grid dataset](https://movingai.com/benchmarks/street/index.html) provided by Konstantin Yakovlev and Anton Andreychuk; version 2 of the benchmark sets, retrieved December 26, 2026 UTC. The benchmark site states the data are made available under the [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/). Underlying data retain source attribution and terms; no new license is granted over them. No new code license is assigned for the original analysis. No affiliation with this university/lab or claim of novelty, publication in a scientific journal, or performance beyond the three grids. Prepared with automated development assistance.
