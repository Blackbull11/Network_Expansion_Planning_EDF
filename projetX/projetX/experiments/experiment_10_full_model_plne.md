# Experiment 10: the PLNE in the full model

> Run on 7 December 2026 with [plne_gurobi.py](../plne_gurobi.py). Raw values: [output/gurobi_full_model/petit_n60/](../output/gurobi_full_model/petit_n60/) and [output/gurobi_full_model/experiment_6/](../output/gurobi_full_model/experiment_6/), one JSON, log and figure per instance, plus `summary.csv`.

## What was tested

**Question:** once the PLNE enforces the full model, what are the optima, and what does it cost?

**Full model in the PLNE** (`add_full_model` in `plne_gurobi.py`, now the default; `--current-model` turns it off). Feeders are node-disjoint, so one variable per arc and per node is enough:

- `p` is the signed power on each arc, with flow conservation (in − out = demand) at every node except the sources, and |p| ≤ 8 MW × (arc built);
- `u` is P×L at each node (definition A2): u = 0 at the sources, u[j] = u[i] + length × p on every built arc (big-M), and |u| ≤ 200 MW·km.

This adds about 390 variables on Petit_N60 (2 to 5% more). A warm start that is not valid in the full model is dropped, and `--dp-stop` ends a run only on a network valid in the full model. The DP bound stays a valid lower bound, since the full model only removes networks.

**Three tests:**

1. **Consistency.** The 35 Gurobi networks of Experiment 9 were fixed in the model (all edge and assignment variables). The model must accept a network if and only if `verify.py` gives `feasible_full`.
2. **The 3 Experiment 6 instances whose network breaks the full model:** `Petit_N75_S3_0.25_Hiver`, `Petit_N90_S3_0.25_Hiver` and `Moyen_N150_S2_0.20_Hiver`.
3. **The 18 Petit_N60 instances**, to compare with Experiment 9 on the same machine and setup.

**Setup:** `--tighten --dp-stop --no-warm-start`, 4 threads, 1,200 s of Gurobi time per run, one run at a time, on the Intel Core Ultra 5 226V laptop of Experiment 9.

## Results

### Test 1: consistency

**0 discrepancies on 35 networks.** The current model accepts all 35. The full model rejects exactly the 4 that `verify.py` marks invalid (`Petit_N60_S2_0.25_Ete`, `Petit_N75_S3_0.25_Hiver`, `Petit_N90_S3_0.25_Hiver`, `Moyen_N150_S2_0.20_Hiver`) and accepts the other 31.

### Test 3: Petit_N60, 18 instances

All 18 runs end proven optimal: 17 at the DP bound, 1 by Gurobi. All 18 networks pass `verify.py` in the full model.

- **17 instances: the same J as Experiment 9**, to 2 decimals. Their optimum in the current model was already valid in the full model.
- **`Petit_N60_S2_0.25_Ete`: 112.81 km against 108.65 km** in the current model (+3.8%). The optimum is proven by Gurobi in 45 s, since the DP bound (108.65) is no longer reached. The new network has 7 MW at most on a line and P×L = 154.0, against 9 MW and 231.1 before.

Gurobi time: 525 s in total against 546 s in Experiment 9. Per instance, the time changes in both directions: from 202 s to 2 s (`Petit_N60_S1_0.20_Hiver`), and from 16 s to 155 s (`Petit_N60_S2_0.25_Hiver`). With one run per instance, this does not show that the full model is slower or faster.

### Test 2: the 3 Experiment 6 instances

| Instance | Current model (Experiment 6) | Full model | Full-model optimum |
|---|---|---|---|
| Petit_N75_S3_0.25_Hiver | 186.23, optimal at DP bound, invalid (P×L 210.9) | 186.32, time limit, valid (P×L 189.2) | between 186.23 and 186.32 |
| Petit_N90_S3_0.25_Hiver | 180.22, time limit, gap 5.1%, invalid (P×L 201.4) | 180.84, time limit, gap 4.1%, valid (P×L 198.5) | between 173.34 and 180.84 |
| Moyen_N150_S2_0.20_Hiver | 217.90, time limit, gap 24.3%, invalid (P×L 219.5) | 192.04, time limit, gap 11.6%, valid (P×L 188.9) | between 169.70 and 192.04 |

J in km. The lower bound of `Petit_N75_S3_0.25_Hiver` is the DP bound (186.23); Gurobi's own bound stopped at 176.41. No DP bound was computed for the other two (too many loads).

- **`Petit_N75_S3_0.25_Hiver` is solved to within 0.05%.** The full model costs at most 0.09 km more than the current model.
- On `Moyen_N150_S2_0.20_Hiver`, the full model found a much shorter network than Experiment 6 (192.04 against 217.90 km) and a better bound. Experiment 6 used another machine, 5 threads and 3 runs at a time, so this is not evidence that the full model helps.

## Conclusions

- **The PLNE now enforces the full model, and it matches `verify.py`** on all 35 networks tested.
- **The full model changes 1 of the 18 Petit_N60 optima**, `Petit_N60_S2_0.25_Ete`, by +3.8%. The 25 proven optima of Experiments 5 and 6 that were already valid in the full model stay optimal in it, since the full model only removes networks.
- **The cost is small on Petit_N60.** 18 of 18 are still proven, and the total time does not grow (525 s against 546 s).
- **`Petit_N75_S3_0.25_Hiver` is now known to within 0.09 km.** `Petit_N90_S3_0.25_Hiver` and `Moyen_N150_S2_0.20_Hiver` stay open.

## Limits

- **The Moyen run was cut short by sleep.** The laptop went to sleep after 812 s of computation; Gurobi stopped at the time limit when it woke, after 4,327 s of wall time. That run had about 812 s of computation, not 1,200 s.
- One run per instance; times vary between runs and are not a cost measurement.
- The full-model optima depend on the definition of P×L (A2), not confirmed by the EDF tutors.
- The big-M constraints for P×L are valid but weak in the LP relaxation. They have not been tested above Moyen_N150.

## Reproduce

From `projetX/projetX`, with the interpreter of the project's virtual environment and `PYTHONUTF8=1`:

```powershell
python plne_gurobi.py verified --prefix Petit_N60 --tighten --dp-stop --no-warm-start --threads 4 --time-limit 1200 --out output\gurobi_full_model\petit_n60
python plne_gurobi.py verified --prefix Petit_N75_S3_0.25_Hiver --tighten --dp-stop --no-warm-start --threads 4 --time-limit 1200 --out output\gurobi_full_model\experiment_6
```

Then the same for `Petit_N90_S3_0.25_Hiver` and `Moyen_N150_S2_0.20_Hiver`. Each launch rewrites `summary.csv` in the output folder; the one on disk was rebuilt from the 3 JSON files. Test 1 was a temporary script: for each network, fix the variables with `warm_start_values`, set their bounds to the fixed values, and compare Gurobi's verdict with `verify.check_solution`.
