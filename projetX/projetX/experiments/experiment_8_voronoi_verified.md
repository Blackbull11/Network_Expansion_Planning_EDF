# Experiment 8: Voronoi + Steiner on the 190 clean verified instances

> Run on 6 and 7 December 2026 with [run_voronoi_verified.py](../run_voronoi_verified.py). Raw values: [results.csv](../output/voronoi_verified_190/results.csv) and [results.jsonl](../output/voronoi_verified_190/results.jsonl), report with charts in [report.md](../output/voronoi_verified_190/report.md), one figure per instance in [figures/](../output/voronoi_verified_190/figures/).

## What was tested

**Question:** how often does Voronoi + Steiner give a valid network on the verified instances, now that the 26 infeasible instances are out and the names are correct?

**Instances:** the 190 instances at the top level of `data/verified_instances/`: 54 Petit, 50 Moyen, 49 Grand, 37 TrèsGrand. `unfeasible/` is excluded.

**Methods:** the 4 distances of `main.py`: unweighted, capacity, square root of capacity, and variable distance (weights adjusted until the feeders fit).

**Judge:** `verify.py`, with two verdicts:

- **Current model** (`feasible`), the PLNE's model: radial network covering every load, at most 50 km and 8 MW at the head of each feeder, 70 MW and 8 feeders per source.
- **Full model** (`feasible_full`): the current model plus |power| ≤ 8 MW on every line and |P×L| ≤ 200 MW·km at every node. P×L at a node is the signed sum of power × length over the lines of the path from the source (definition A2). The variant with absolute values (A1) is only recorded.

**Setup:** one process, one thread, no time limit, on an Intel Core Ultra 5 226V laptop. Nothing else ran during the measurement. The time covers Voronoi + Steiner (and the weight adjustment of the variable distance), not the check or the figure.

## Results

| Distance | Valid (current model) | Valid (full model) | Mean time (s) | Median time (s) | Max time (s) |
|---|---|---|---|---|---|
| Unweighted | 19/190 | 19/190 | 0.11 | 0.03 | 0.87 |
| Capacity | 19/190 | 19/190 | 0.11 | 0.03 | 0.90 |
| Square root of capacity | 19/190 | 19/190 | 0.10 | 0.03 | 0.81 |
| Variable | 28/190 | 27/190 | 10.1 | 3.1 | 61.6 |

At least one distance is valid on **28 of 190** instances, 27 in the full model. The whole run took 33 minutes of computation, 32 of them for the variable distance.

### By size

Valid networks for the variable distance. On every instance where a fixed distance is valid, the variable distance is valid too.

| Class | Nodes | Instances | Valid (current) | Valid (full) |
|---|---|---|---|---|
| Petit | 60 / 75 / 90 | 18 / 18 / 18 | 9 / 9 / 5 | 9 / 8 / 5 |
| Moyen | 150 / 200 / 250 | 17 / 15 / 18 | 3 / 2 / 0 | 3 / 2 / 0 |
| Grand | 500 / 600 / 700 | 14 / 18 / 17 | 0 | 0 |
| TrèsGrand | 2,000 / 3,000 / 4,000 | 13 / 11 / 13 | 0 | 0 |

By ratio and season (at least one valid distance): 0.15 Été 9/32, 0.15 Hiver 6/34, 0.20 Été 5/32, 0.20 Hiver 4/32, 0.25 Été 2/34, 0.25 Hiver 2/26.

### Which limits break

Instances with at least one violated feeder, out of 190:

| Distance | L (50 km) | P head (8 MW) | Source (70 MW) | Feeders (8) | Line power (full) | P×L (full) |
|---|---|---|---|---|---|---|
| Fixed distances | 166 | 143 | 14 | 0 | 146 | 141 |
| Variable | 156 | 123 | 12 | 0 | 127 | 128 |

No network has a structural error.

### Distance to the optimum

15 instances have both a proven optimum (Experiments 5 and 6, current model) and a valid Voronoi network. The best valid Voronoi network is on average **8.9% above the optimum**, from 0.6% to 40.9% (`Petit_N60_S3_0.15_Hiver`: 141.31 km against 100.29 km).

### The valid networks

J in km, ✓ valid, ✗ invalid (current model), † valid in the current model only. The fixed column stands for the 3 fixed distances, which give the same network. Line power and P×L (A2) are those of the variable distance.

| Instance | Loads (prod) | Fixed | Variable | Max line power (MW) | Max P×L A2 |
|---|---|---|---|---|---|
| Petit_N60_S1_0.20_Ete | 12 (6) | 70.42 ✓ | 70.42 ✓ | 6 | 36 |
| Petit_N60_S2_0.15_Ete | 8 (4) | 93.95 ✓ | 93.95 ✓ | 4 | 132 |
| Petit_N60_S2_0.15_Hiver | 9 (0) | 105.31 ✓ | 105.31 ✓ | 4 | 86 |
| Petit_N60_S2_0.20_Ete | 12 (6) | 104.07 ✓ | 104.07 ✓ | 3 | 47 |
| Petit_N60_S3_0.15_Ete | 8 (4) | 76.03 ✓ | 76.03 ✓ | 4 | 58 |
| Petit_N60_S3_0.15_Hiver | 9 (0) | 141.31 ✓ | 141.31 ✓ | 2 | 78 |
| Petit_N60_S3_0.20_Ete | 12 (6) | 142.15 ✓ | 142.15 ✓ | 5 | 109 |
| Petit_N60_S3_0.20_Hiver | 12 (0) | 130.88 ✗ | 134.40 ✓ | 8 | 112 |
| Petit_N60_S3_0.25_Ete | 16 (8) | 141.69 ✓ | 141.69 ✓ | 4 | 46 |
| Petit_N75_S2_0.15_Ete | 12 (6) | 123.40 ✗ | 139.09 ✓ | 5 | 187 |
| Petit_N75_S2_0.20_Ete | 16 (8) | 109.25 ✓ | 109.25 ✓ | 6 | 118 |
| Petit_N75_S2_0.20_Hiver | 15 (0) | 135.97 ✓ | 135.97 ✓ | 7 | 185 |
| Petit_N75_S3_0.15_Ete | 12 (6) | 126.45 ✓ | 126.45 ✓ | 4 | 59 |
| Petit_N75_S3_0.15_Hiver | 11 (0) | 124.18 ✓ | 124.18 ✓ | 3 | 74 |
| Petit_N75_S3_0.20_Ete | 16 (8) | 184.43 ✗ | 194.97 ✓ | 7 | 179 |
| Petit_N75_S3_0.20_Hiver | 15 (0) | 161.35 ✓ | 161.35 ✓ | 8 | 156 |
| Petit_N75_S3_0.25_Ete | 18 (9) | 146.19 ✓ | 146.19 ✓ | 7 | 97 |
| Petit_N75_S3_0.25_Hiver | 19 (0) | 191.44 ✗ | 205.72 ✓ † | 8 | 268 |
| Petit_N90_S1_0.15_Ete | 14 (7) | 78.07 ✓ | 78.07 ✓ | 6 | 103 |
| Petit_N90_S2_0.15_Hiver | 14 (0) | 107.36 ✓ | 107.36 ✓ | 7 | 87 |
| Petit_N90_S3_0.15_Ete | 14 (7) | 144.47 ✗ | 131.20 ✓ | 6 | 79 |
| Petit_N90_S3_0.15_Hiver | 14 (0) | 122.97 ✓ | 122.97 ✓ | 4 | 91 |
| Petit_N90_S3_0.25_Hiver | 22 (0) | 198.59 ✗ | 192.25 ✓ | 8 | 130 |
| Moyen_N150_S4_0.15_Ete | 22 (11) | 218.64 ✗ | 212.96 ✓ | 5 | 73 |
| Moyen_N150_S6_0.15_Ete | 22 (11) | 196.23 ✓ | 196.23 ✓ | 5 | 112 |
| Moyen_N150_S6_0.20_Hiver | 30 (0) | 290.19 ✗ | 310.35 ✓ | 6 | 101 |
| Moyen_N200_S6_0.15_Ete | 30 (15) | 296.92 ✓ | 296.92 ✓ | 8 | 96 |
| Moyen_N200_S6_0.15_Hiver | 30 (0) | 276.01 ✗ | 309.77 ✓ | 8 | 148 |

## Conclusions

- **Voronoi + Steiner is a Petit-only method.** It gives a valid network on 23 of 54 Petit, 5 of 50 Moyen and none of the 86 Grand and TrèsGrand instances.
- **The 3 fixed distances are the same method on these instances.** They give identical networks on all 190, because every source has the same capacity (70 MW), so weighting by capacity changes nothing.
- **The variable distance is the only useful variant.** It is valid on 9 more instances and never loses one, at about 100 times the cost (10 s on average, 62 s at most).
- **The feeder length is the main obstacle.** 156 of the 162 invalid instances break the 50 km limit with the variable distance.
- **The full model barely changes the count.** Only `Petit_N75_S3_0.25_Hiver` loses its valid network, through P×L (268 > 200). On the invalid networks, line power and P×L usually break together with the head power. A1 and A2 lead to the same verdict on 759 of 760 networks.
- **The previous run gave the same total, 28 valid instances.** All 28 were among the 190 clean instances; only the denominator (213) and the class labels were wrong.

## Limits

- The verdicts depend on the definition of P×L (A2), which the instance files do not state and the EDF tutors have not confirmed.
- One run per instance: the method is deterministic, but the times depend on the machine.
- The gap to the optimum uses only the 15 instances with a proven optimum, all Petit except one Moyen. Those optima are optimal in the current model, not the full model.

## Reproduce

From `projetX/projetX`, with the interpreter of the project's virtual environment and `PYTHONUTF8=1`:

```powershell
python run_voronoi_verified.py --out output\voronoi_verified_190
```

The script resumes from `results.jsonl` if it is interrupted. `--report` rebuilds the report only.
