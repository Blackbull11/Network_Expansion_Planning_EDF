# Experiment 9: do the Gurobi networks respect the full model?

> Run on 7 December 2026. New Gurobi runs: [output/gurobi_n60_full/](../output/gurobi_n60_full/) (one JSON per instance with the trees, `summary.csv`). Networks of Experiment 6: [output/gurobi_campaign/runs/](../output/gurobi_campaign/runs/).

## What was tested

**Question:** the PLNE enforces the current model only (power at the head of each feeder, no P×L). Do its networks also respect the two other limits of the instance files?

**Full model** (`feasible_full` in `verify.py`): the current model plus |power| ≤ 8 MW on every line and |P×L| ≤ 200 MW·km at every node, where P×L is the signed sum of power × length over the lines of the path from the source (A2). The variant with absolute values (A1) is recorded only.

**Networks:**

- The 18 Petit_N60 instances of [Experiment 5](experiment_5_gurobi_lower_bounds_petit_n60.md). Their trees were not saved, so Gurobi solved them again with the same model and stop rule: `--tighten --dp-stop --no-warm-start`, 4 threads, 1,200 s, on an Intel Core Ultra 5 226V laptop, one instance at a time.
- The 17 saved networks of [Experiment 6](experiment_6_gurobi_campaign_petit_moyen.md) (the 18th run found none).

## Results

### Petit_N60: 18 networks, all proven optimal

All 18 runs end proven optimal (16 at the DP bound, 2 by Gurobi), with **the same J as Experiment 5** to 4 decimals. `Petit_N60_S2_0.25_Hiver`, which hit the time limit in Experiment 5 without the DP stop rule, is now proven at 136.67 km. Gurobi time: 546 s in total.

| Result | Instances |
|---|---|
| Valid in the full model | 17 |
| Invalid in the full model | 1: `Petit_N60_S2_0.25_Ete` (108.65 km), 9 MW on one line and P×L = 231.1 |

The line power and P×L values match those computed after the fact in Experiment 5 on all 18 instances. Those values were A2: on the 2 instances where A1 and A2 differ, Experiment 5 reports A2 (28.7 and 38.7, against 66.5 and 40.9 for A1).

### Experiment 6: 17 networks

| Instance | Status | J (km) | P×L A2 |
|---|---|---|---|
| Petit_N75_S3_0.25_Hiver | Optimal at DP bound | 186.23 | 210.9 |
| Petit_N90_S3_0.25_Hiver | Time limit | 180.22 | 201.4 |
| Moyen_N150_S2_0.20_Hiver | Time limit | 217.90 | 219.5 |

These 3 break P×L; the other 14 are valid in the full model. None breaks the line power limit.

### Together

Of the **27 proven optima** (18 Petit_N60, 9 in Experiment 6: 8 Petit and `Moyen_N150_S6_0.15_Ete`), **2 are invalid in the full model**: `Petit_N60_S2_0.25_Ete` and `Petit_N75_S3_0.25_Hiver`. Their optimum in the full model is unknown, and at least as long. A1 and A2 give the same verdict on all 35 networks.

## Conclusions

- **The new checks in `verify.py` give the expected result** on the known case: `Petit_N60_S2_0.25_Ete` is valid in the current model and invalid in the full model, with the values found by hand in Experiment 5.
- **The gap between the two models is small but real.** 2 of 27 proven optima, and 4 of 35 Gurobi networks in total, break the full model. All 4 break P×L, and one also breaks the line power limit.
- **Reported optima remain optimal for the PLNE's model only.** To prove optima in the full model, the PLNE must enforce line power and P×L.

## Limits

- The Petit_N60 networks are a new solve, not the networks of Experiment 5. The J values are equal, but Gurobi could have returned a different network of the same length. The matching line power and P×L values suggest the same networks.
- Times are from a different machine than Experiment 5 and are not compared.
- The verdicts depend on the definition of P×L (A2), not confirmed by the EDF tutors.

## Reproduce

From `projetX/projetX`, with the interpreter of the project's virtual environment and `PYTHONUTF8=1`:

```powershell
python plne_gurobi.py verified --prefix Petit_N60 --tighten --dp-stop --no-warm-start --threads 4 --time-limit 1200 --out output\gurobi_n60_full --current-model
```

`--current-model` is needed since the full model became the default (Experiment 10). For the Experiment 6 networks, load each JSON of `output/gurobi_campaign/runs/`, rebuild the trees and call `verify.check_solution`.
