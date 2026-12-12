# Network Expansion Planning (EDF): project log

Project memory: how to work here, what has been done, what is known and what is open. Run instructions are in [README.md](README.md).

Last updated: 2026-12-12: v2 study finished (E10 complete), public release prepared.

## Working rules

- **Run from `projetX/projetX`.** Interpreter: `C:\Users\siand\dev\X_3A\RO_EDF\.venv\Scripts\python.exe`. `python` on PATH is the Microsoft Store stub. Set `PYTHONUTF8=1`, because instance names contain `è`.
- **`verify.py` is the only judge of feasibility.** Never report a J without its `verify.py` result.
- **After each result, update three places:**
  1. `experiments/experiment_N_<topic>.md`: method, full tables, limits, reproduction command.
  2. `projetX/projetX/report.md`: conclusions only, very short. Replace outdated statements.
  3. The tables in this file: one line per experiment, and move finished work out of "In progress".
- **Separate measured values from estimates.** State the instance count, the time limit and the thread count with each comparison.
- **Do not write into an output folder while a job is using it.** Check for running jobs before relaunching a campaign.
- **Exclude `unfeasible/` from statistics.** Batches read only the top level of `data/verified_instances/`.

## Problem

Choose lines in a candidate graph to build a forest with one radial network per source, connecting every load (`Conso`, `Prod`) at minimum total length J. A feeder (*départ*) is the subtree hanging from one neighbour of the source.

Limits on the verified instances: 50 km and 8 MW per feeder, 70 MW and 8 feeders per source. Feeders are node-disjoint.

Vocabulary: *poste source* = source, *charge* = load, *départ* = feeder, *PLNE* = MILP.

## Code map

| Area | Files |
|---|---|
| Data | `nx_graph.py` (`GraphData`), `src/instances.py`, `data/generate_instances.py`, `plot_demands.py` |
| Judge | `verify.py`: `check_solution`, `necessary_conditions`, `solution_key` |
| Heuristics | `voronoi.py`, `voronoi_variable_distance.py`, `steiner.py`, `TDA_algos/` |
| Exact | `compact_milp.py` (compact model, reductions, bounds, race arm: the best exact method), `feeder_cg.py` (branch-and-price on feeders, Experiment 9), `feeder_cg_probe.py` (its first prototype), `plne_reseau.py` (PuLP/HiGHS), `plne_gurobi.py` (model, `--tighten`, `--dp-stop`), `subset_dp.py` |
| Runners | `main.py`, `run_compact_campaign.py`, `run_feeder_campaign.py`, `run_voronoi_verified.py`, `run_plne_verified.py`, `run_gurobi_campaign.py`, `run_tda_plne.py`, `run_tomato_decomposition.py`, `TDA.py` |
| Explanations | `docs/exact_methods_explained.md`, `docs/tda_algorithms_explained.md`, `docs/scaling.md`, `docs/voronoi_algorithms.tex`, `docs/reflexion.md` (whiteboard notes) |
| v2 study | `experiments v2/`: `code/` (one module per method, `campaign.py` runner with sleep/licence/battery handling, `scheduler.py`, `analyze.py`), `RAPPORT.md`, `METHODES.md`, `FICHES_E10.md`, `dashboard/` (local site, `lancer_dashboard.bat`) |

## Project timeline

| Date | Change |
|---|---|
| 2026-09-27 | Initial network expansion model and 4-substation example |
| 2026-10-04 | Voronoi + Steiner with variable distance, tested on 40 generated graphs (Experiment 1) |
| 2026-10-06 | Jean-Côme's graphs added as JSON |
| 2026-11-02 | Verified instance dataset added (216 instances) |
| 2026-11-03 | Repository cleaned, TDA algorithms added, Voronoi run on the verified instances, first HiGHS PLNE runs |
| 2026-11-08 | Full Gurobi licence. Experiments 2 to 7, `subset_dp.py`, tightened model, DP stop rule. Instances renamed (no more ` (1)`), 26 infeasible instances moved out. ToMATo decomposition, persistence cuts, Gurobi campaign. Scaling proposal written. |
| 2026-11-10 | Compact MILP without feeder index, exact reductions, regional bound, 6-arm race. Experiment 8 run on the verified instances until 5 time limits. **Not committed yet.** |

## Experiments

| # | Date | Question | Main result | Status | Details |
|---|---|---|---|---|---|
| 1 | 10-04 | Which Voronoi distance on g01 to g40? | Variable distance is valid on 31/40, against 20/40 for the best fixed distance. Fixed-distance methods are not valid on the 9 other instances either. | Done | [experiment_1](projetX/projetX/experiments/experiment_1.md) |
| V | 11-03 | Voronoi + Steiner on verified instances | Valid on 28/213 at best, nearly none beyond Petit. | Stale, see below | `output/voronoi_verified/report.md` |
| H | 11-03 | HiGHS PLNE on Petit_N60 | No proof in 600 s, and often no integer solution. | Superseded by 2 | `output/plne_verified/` |
| 2 | 11-08 | Gurobi or HiGHS? | One instance: Gurobi proves 85.22 km in 295 s. HiGHS stops at 91.71 km with a 28% gap at 600 s. | Done | [experiment_2](projetX/projetX/experiments/experiment_2_plne_gurobi_vs_highs.md) |
| 3 | 11-08 | Are all instances feasible? | 26 of 216 are provably infeasible (7 on power, 19 on distance). The other 190 are only unproven. | Done | [experiment_3](projetX/projetX/experiments/experiment_3_unfeasible_instances.md) |
| 4 | 11-08 | How good are cheap lower bounds? | Under 20 ms but weak: 53 to 60% of J* on two instances. The moat bound beats the H0 bounds on all 190. | Done | [experiment_4](projetX/projetX/experiments/experiment_4_lower_bounds.md) |
| 5 | 11-08 | Gurobi against DP and dual on the 18 Petit_N60 | DP equals J* on 16/18, dual on 14/18, 29 s in total against 24 min for Gurobi. Gurobi proves 17/18. | Done | [experiment_5](projetX/projetX/experiments/experiment_5_gurobi_lower_bounds_petit_n60.md) |
| 6 | 11-08 | How far does Gurobi prove optimality with the DP stop rule? | 1,200 s per run, 5 threads. Petit N75/N90: 8/10 proven (7 at the DP bound). Moyen N150: 1/8 proven, gaps of 1.9 to 24%, no network on 1 run. **Moyen is the current limit of the exact approach.** | Done | [experiment_6](projetX/projetX/experiments/experiment_6_gurobi_campaign_petit_moyen.md) |
| 7 | 11-08 | Do TDA techniques help heuristics and the PLNE? | 54 Petit: merge tree valid on 50, Voronoi variable on 23. 18 Petit_N60, 1 thread, work limit 120: 10 proven for base, 14 for the TDA pipeline, with 45% less work. | Done | [experiment_7](projetX/projetX/experiments/experiment_7_tda_heuristics_and_plne.md) |
| 8 | 11-10 | How far does a compact MILP prove optimality? | 102 instances, 1,200 s, 12 threads (6 arms of 2): 54/54 Petit and 43/48 Moyen proven, all 102 accepted by `verify.py`. 5 time limits at 38 to 62 loads, gaps of 1.1 to 3.9%. Grand and TrèsGrand not reached. **About 50 loads is the current limit of the exact approach.** | Done | [experiment_8](projetX/projetX/experiments/experiment_8_compact_milp_decomposition.md) |
| v2 | 12-06 to 12-11 | Fresh study in French, E1 to E10 (Voronoi, feasibility levels, naive vs compact MILP, bounds, decomposition, symmetry, starts, B&B/B&P, final algorithm, 30 min attack) | 34 of 216 infeasible, 8 of them new, by a 0 s test (a source of degree d has at most min(8, d) feeders). Compact MILP, 900 s, 3 threads: 74 proven up to 38 loads; naive: 13 up to 12 loads. Back directed cuts lift the root to ~96-97% of J* in Moyen (front cuts only: ~88%). E10, 30 min per instance on all 91 unsolved: 10 more Moyen and the first Grand proven; complete networks on 42 Grand and 7 TrèsGrand (paper macro `GapXL` = 11.1%), 27 partial. Last 34 run on saumon/truite/raie (Xeon w3-2435, 4×4 threads). | Done (12-12) | [RAPPORT](projetX/projetX/experiments%20v2/RAPPORT.md) |
| T | 11-08 | ToMATo decomposition on one TrèsGrand | Only 1 significant density peak, best configuration still has 10 violations. Run on an instance later proven infeasible. | Done, negative | `output/tomato_decomposition/` |

## In progress

- **Public release of the repo** (2026-12-12): clean tree built in `C:\Users\siand\dev\X_3A\RO_EDF\nep_clean` (checked: same instances, same checker verdicts on 1,946 networks, identical paper assets). Scripts to run by hand in `C:\Users\siand\dev\X_3A\RO_EDF\repo_cleanup\` (1 archive, 2 Ilan branch, 3 orphan main, 4 push). Paper §6 still says "All runs used one laptop": wrong for the last 34 E10 instances.
- **Gurobi WLS licence: baseline of 2 sessions, counted per machine.** A 3rd machine is tolerated about 30 min, then new sessions fail with error 10030 ("Overage for too long"). `campaign.py` now treats it as a licence error (waits) instead of recording ERROR.

- **Experiment 9, branch-and-price on feeders** (launched 2026-11-14 16:46, detached): validation on 8 known optima, then Moyen (50) and Grand (49), 1,800 s and 12 threads each, stop after 5 time limits in Grand. Output in `output/gurobi_campaigns/experiment_9/`, do not write there while it runs. Plan and probes: [experiment_9](projetX/projetX/experiments/experiment_9_feeder_branch_and_price.md).

## What we know

- **Source degree limits the feeders.** A feeder starts at a distinct neighbour of its source, so a source of degree d has at most min(8, d) feeders. This aggregated test proves 8 of the 190 "usable" instances infeasible in 0 s (3 Grand, 5 TrèsGrand, all winter). The 182 others pass every local test, including source pairs.
- **Back directed cuts are the key root cut.** For each load, cut the minimal sink side of the min cut, not only the maximal one: the compact root goes from ~88% to ~96% of J* in Moyen, in 1 s. With them, a 30 min run proves most remaining Moyen and some Grand.

- **Feeder limits make the problem hard.** Pure geometric methods give short networks that violate them. Every network below the optimum in Experiment 2 is invalid.
- **Designing feeders beats cutting Voronoi cells.** Merge-tree feeders are valid on far more Petit instances than Voronoi methods.
- **The compact MILP is the best exact method.** It has no feeder index, and it proves all Petit in seconds and nearly all Moyen up to 50 loads (Experiment 8). It replaces the DP, which took minutes at 19 loads.
- **The bound is now the bottleneck.** On the 5 time limits all starts end at the same length. The starts barely matter at this size, and an arm with no start is within 1% of the final length in about 3 s.
- **The weak point of the feeder-indexed PLNE was its LP.** The root bound ignores feeder limits, since the LP spreads loads over feeders. The compact model with directed cuts reaches about 96% of the optimum at the root.
- **Topology helps the exact solver.** Persistence cuts and a TDA warm start prove more Petit_N60 instances for less work on the feeder-indexed PLNE (Experiment 7). Persistence clusters also supply the feeder-count cuts of Experiment 8.
- **Exact decompositions rarely apply here.** No verified instance run has a pendant block or several components after removing the sources. The regional bound helps mainly when one region covers the whole instance.
- **Laptop runs need care.** The keep-awake call does not stop a standby from a closed lid, and the Gurobi WLS licence needs the network after a wake-up. The runner handles both, at the cost of the run in progress. The charger cannot sustain 16 busy cores: the battery drains even on AC. Keep long campaigns at about 10 cores; the v2 runner pauses new launches below 20% battery.
- **Density clustering does not help as a decomposition.** Instances have no natural clusters and the regions stay too large.
- **Local structure should allow scaling.** A feeder covers about 5 to 20 loads at every size, which motivates the proposal in `docs/scaling.md` (LNS, feeder pool, column generation). Nothing from it is implemented.

## Known issues

- **`src/instances.py` has a wrong path.** `VERIFIED_DIR` is `verified_instances/` instead of `data/verified_instances/`, so `verified_files()` returns nothing. This breaks `main.py --verified`, `TDA.py --set verified` and the batch mode of `run_plne_verified.py`.
- **Model gap:** `verify.py` and the PLNE check power only at the head of each feeder and do not check P×L. The optimum of `Petit_N60_S2_0.25_Ete` carries 9 MW on one line (limit 8) and reaches P×L = 231 (limit 200).
- **Stale results:** `output/voronoi_verified/` (213 instances, ` (1)` names, 25 infeasible counted against 26 today, some class labels wrong) and `output/plne_verified/`. The Voronoi counts in `docs/scaling.md` come from that run.
- **Lost results:** the Experiment 1 outputs (`recap_*`, charts) were removed in commit 1ec1776. `data/instances/` must be regenerated.
- **Scripts not in the repository:** the moat bound, the dual bound, the Experiment 3 sweep and the all-methods figure.
- **`run_tomato_decomposition.py` default instance** is now in `unfeasible/`, so a motif must be passed.
- **No `.gitignore`:** `.pyc` files and `output/normalized_instances/` are tracked.

## Next steps

1. Fix `VERIFIED_DIR`, then rerun Voronoi on the 190 clean instances.
2. Decide whether per-line power and P×L belong in `verify.py` and the PLNE. This can change reported optima.
3. Strengthen the compact bound on 50 to 62 loads, the current limit of Experiment 8.
4. Test the compact MILP on Grand with a larger time budget, and try the first steps of `docs/scaling.md`, using the compact MILP for the local re-optimization.
5. Bring the dual bound and the moat bound into the repository.
