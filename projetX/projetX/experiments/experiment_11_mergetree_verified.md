# Experiment 11: merge-tree heuristics on the 190 clean instances, full model

> Run on 7 December 2026 with [run_heuristics_verified.py](../run_heuristics_verified.py). Raw values: [results.csv](../output/heuristics_verified/results.csv) and [results.jsonl](../output/heuristics_verified/results.jsonl) (with the trees of every network), tables in [report.md](../output/heuristics_verified/report.md).

## What was tested

**Question:** how far does the best fast heuristic of Experiment 7 go beyond Petit? This is stage A of the heuristics phase: a baseline before any new method.

**Instances:** the 190 instances at the top level of `data/verified_instances/` (54 Petit, 50 Moyen, 49 Grand, 37 TrèsGrand). `unfeasible/` is excluded.

**Methods:**

- **mergetree:** variable distance (`TDA_algos/partition.py`) with merge-tree feeders (`TDA_algos/departs.py`), from the unweighted start only, since the 3 fixed weightings give the same cells on these instances (Experiment 8). At most 60 iterations. It stops on the first network valid in the full model and keeps the best one by the full-model key (`solution_key(full=True)`).
- **mergetree+ls:** local search (`TDA_algos/local_search.py`, insert and relocate moves on all candidates) from the mergetree network, until no move improves.

**Change for this experiment:** the local search now scores the full model by default. Line power and P×L count as violations, with their relative excess, as in `verify.py` (`excess_full`). `run_tda_plne.py` keeps the current-model score, so Experiment 7 is unchanged.

**Judge:** `verify.py`, current model (`feasible`) and full model (`feasible_full`, line power ≤ 8 MW and |P×L A2| ≤ 200).

**Setup:** budget of 600 s per instance for both steps, 4 processes in parallel, one thread each, on the Intel Core Ultra 5 226V laptop. Times are measured with 4 processes running, so they are slightly higher than on an idle machine.

## Results

### Valid networks

| Class | Nodes | Instances | Voronoi (Exp. 8, full) | mergetree (full) | mergetree+ls (current) | mergetree+ls (full) |
|---|---|---|---|---|---|---|
| Petit | 60 / 75 / 90 | 18 / 18 / 18 | 9 / 8 / 5 | 17 / 15 / 16 | 17 / 17 / 16 | 17 / 15 / 16 |
| Moyen | 150 / 200 / 250 | 17 / 15 / 18 | 3 / 2 / 0 | 13 / 10 / 6 | 14 / 13 / 13 | 14 / 11 / 8 |
| Grand | 500 / 600 / 700 | 14 / 18 / 17 | 0 | 2 / 4 / 3 | 4 / 6 / 3 | 2 / 4 / 3 |
| TrèsGrand | 2,000 / 3,000 / 4,000 | 13 / 11 / 13 | 0 | 0 | 0 | 0 |
| **All** | | 190 | 27 | 86 | 103 | **90** |

**mergetree+ls is valid in the full model on 90 of 190 instances, against 27 for Voronoi.** It is valid on every instance where Voronoi is: 48 of 54 Petit, 33 of 50 Moyen, 9 of 49 Grand, none of the 37 TrèsGrand.

The local search never loses a network valid in the full model and makes 4 more valid. It does lose 7 networks valid in the current model only (Moyen and Grand): it trades a P×L or line violation for a head or length violation, since it minimizes full-model violations.

### Time

| Class | mergetree mean (s) | mergetree+ls mean (s) | mergetree+ls max (s) |
|---|---|---|---|
| Petit | 0.1 | 0.1 | 0.9 |
| Moyen | 0.3 | 0.4 | 2.7 |
| Grand | 4.3 | 5.2 | 10.8 |
| TrèsGrand | 36 | 47 | 82 |

**No instance used the 600 s budget.** The local search stops because no move improves, not because of time. 34 minutes of computation in total over the 190 instances.

### Quality

- **Against the optimum:** 26 instances have an optimum proven in the full model (Experiment 10 and the full-valid optima of Experiment 6). mergetree+ls is valid on 25 of them, on average **3.9% above the optimum** (mergetree alone: 9.0%). It reaches the optimum on 4 and is within 1% on 8. The worst case is `Petit_N60_S2_0.20_Ete`, at 14.1%.
- **Against Voronoi:** on the 27 instances where both are valid, mergetree+ls is 4.4% shorter on average, and shorter on 20 of them.
- **Effect of the local search:** −3.9% in length on the 86 instances where both networks are valid.

### What breaks on the invalid networks

Invalid networks of mergetree+ls, in the full model, with the number of instances where each limit is broken at least once:

| Class | Invalid | Length (50 km) | Head power | Source | Line power | P×L | Longest feeder / 50 km (median) |
|---|---|---|---|---|---|---|---|
| Petit | 6 | 1 | 4 | 0 | 4 | 4 | 0.96 |
| Moyen | 17 | 9 | 5 | 0 | 6 | 10 | 1.03 |
| Grand | 40 | 36 | 21 | 3 | 25 | 31 | 1.79 |
| TrèsGrand | 37 | 37 | 31 | 8 | 34 | 34 | 6.27 |

On Petit and Moyen, the invalid networks are close to valid: about 2 violated constraints, mostly power and P×L. On TrèsGrand, they are far from valid: 20 violated constraints at the median, and the longest feeder is 6 times the 50 km limit.

The variable distance stopped at its 60-iteration cap without a valid network on all 37 TrèsGrand and 29 of 49 Grand instances. Its weight update follows the power and length of the current model, so it is not designed for these instances.

## Conclusions

- **Merge tree + local search is the new baseline:** valid on 90 of 190 instances in the full model (Voronoi: 27), in at most 82 s, about 4% above the optimum where it is known.
- **The heuristic finds valid networks up to Moyen, rarely on Grand, never on TrèsGrand.** Larger budgets would not help as such: the method stops long before the 600 s.
- **The obstacle on large instances is feasibility, not length.** On TrèsGrand, the Voronoi cells give feeders far longer than 50 km. A method that assigns loads to sources with their limits in mind is needed (stage C: the LP assignment of `docs/scaling.md`).
- **On Petit and Moyen, the gap to the optimum is the target** for an exact neighbourhood search (stage B): 8 of 25 are within 1% today.

## Limits

- Feasibility of the 100 instances without a valid network is unknown. They pass the necessary conditions of Experiment 3, but none is proven feasible.
- The quality measure uses 26 known optima, all Petit except one Moyen. Beyond that, only the comparison with Voronoi is available.
- One run per instance. The method is deterministic, but the times depend on the machine and on the 4 parallel processes.
- The verdicts depend on the P×L definition (A2), not confirmed by the EDF tutors.

## Reproduce

From `projetX/projetX`, with the interpreter of the project's virtual environment and `PYTHONUTF8=1`:

```powershell
python run_heuristics_verified.py --budget 600 --workers 4
```

The script resumes from `results.jsonl` if it is interrupted. `--report` rebuilds `results.csv` and `report.md` only.
