# Turn-aware graph objective conformance on virtual floor-plan fixtures
Prepared for Ankit Singh with automated development assistance. This extension of the existing procedural-spatial-scene-pilot addresses a specific graph modeling question: when an abstract cost depends on the previous step's direction, does collapsing every arrival to just its cell retain the minimum objective? Existing 360 synthetic grids are unchanged (21×21, pinned source commit ecbc62e42f897a8884b3dce9e5ea81a62aa98d23); exhaustive 1,024 tiny 3×4 binary masks are separate validation controls. Four-neighbor virtual motion only across free '.'/'d' cells. Step cost 1; turn is a change of direction between consecutive steps, initial direction unset. This is not a robot/vehicle model, physical navigation, control, real map, accessibility or safety claim. No real-world constraints, physical turn angles, dimensions, or building codes assessed.

## Findings
### Minimum turns without extending shortest route
- Existing held-out: 140 reachable and 140 unreachable paired scenes. Among reachable, 55/140 (39.29%) have fewer turns with lexicographic (steps, turns) search than deterministic BFS, without increasing shortest route length. Mean turns 10.636 → 9.821 (7.66% fewer; descriptive).
- All existing scenes: 180 reachable, 180 unreachable. 84/180 reduce turns, from mean 9.361 → 8.411. All improvement cases are in room family; none in the 60 reachable maze grids.
- Exhaustive 3×4 controls: 295 reachable and 729 unreachable. 79/295 reduce turns with lexicographic search, no added steps.

### Weighted artificial objective: steps + λ × turns
Orientation-expanded Dijkstra matches independent sparse-graph shortest costs on all 5,536 scene/penalty combinations, including unreachable cases. In contrast a deliberately flawed negative control that keeps just one cheapest directional arrival per cell is suboptimal:

| Turn penalty λ | Existing reachable (180) | Held-out reachable (140) | Exhaustive reachable masks (295) |
|---:|---:|---:|---:|
| 1 | 33 | 21 | 26 |
| 2 | 33 | 21 | 26 |
| 4 | 35 | 21 | 26 |
| 8 | 33 | 21 | 26 |

Maximum objective excess equals λ in each stratum/penalty. No paths fail to reach a connected goal or violate occupancy in these returned routes; the negative control failure is objective optimality, not legality. Two development routes take longer-but-fewer-turn paths under λ=4 and λ=8; no held-out or exhaustive tiny-grid case shows longer-but-fewer-turn optimal route. Thus there is limited evidence here of length/turn tradeoff beyond tie-breaking; no claim about other maps.

### Tiny illustrative counterexample
First lexicographically enumerated failing mask, mask-0004, abstract 3×4:
```
S..#
....
...G
```
With λ=4, five steps and one turn cost 9; the single-arrival-per-cell negative control returns a legal five-step route with two turns, cost 13. Direction of arrival affects subsequent objective, so a cell alone does not encode the full state. The counterexample and complete path rows can be checked in exhaustive_routes.csv. This is a familiar state-space principle, not a new algorithm.

## Reproducibility / verification
Python 3.12.16; SciPy 1.17.0, NumPy 2.3.5 (independent oracle only). Complete original scene source is the unmodified original user-owned synthetic JSONL, source SHA256 9000fc57949d8a5a326500c3cdff7191eb1130f6a57b280598ed6c96cab170eb. Protocol frozen SHA256 8d2e63ece2348e0669ed259df5a38d955d56670c234defbcc0940947bc838edc. No new data license assigned. Source scene JSON may instead be copied from the parent repository results/scenes.jsonl with the same hash. Seven unit tests pass, including the first counterexample. Two full reference runs and an independent Apple M1 replay, byte-identical output hashes. All 13,840 output rows checked for reachability, 4,750 actual returned paths validated cell-by-cell and recomputed turns/cost with independent arithmetic. Independent shortest-path DAG verification for 1,384 grids; independent SciPy sparse directed orientation graph Dijkstra cost checks for 5,536 grid/penalty pairs. All reachable original BFS paths exactly match the previously published route records.
Run:
```
python study.py
python -m unittest -v
python audit.py
sha256sum -c replay.sha256
```
Optional `python audit.py ../results/evaluations.csv` checks prior BFS route equality if prior output supplied. CSV outputs include method, penalty, step/turn counts, weighted objective and returned path. Existing scene labels are preserved. Exhaustive masks intended to verify graph contracts, not real-world prevalence.

All results are descriptive deterministic fixture counts; held-out is inherited generator split, not an independently sampled empirical population. No statistical significance or runtime claim, no real navigation/robot deployment, no safety or accessibility inference.
