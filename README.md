# Network Expansion Planning by Steiner Forests with Feeder Budgets

Code, instances, raw results and interactive dashboard of the paper

> A. Signoretti, J. I. Nengsu, J.-C. Rouvillois (École Polytechnique), S. Balaguer, C. Rottner (EDF R&D).
> *Network Expansion Planning by Steiner Forests with Feeder Budgets*, 2026.

**[Paper (PDF)](paper/article.pdf)** · **[Interactive dashboard](#interactive-dashboard)** ·
**[Reproducing the paper](#reproducing-the-paper)** · **[Citation](#citation)**

Every number, table and figure of the paper is regenerated from the raw results in this repository by one
script (`paper/make_assets.py`). Every network reported was accepted by the independent checker `nep/verify.py`.

## Problem

Choose lines in a candidate graph so that every prosumer (consumer or producer) is fed by exactly one source
substation through a radial feeder, at minimum total line length J. A feeder is the subtree hanging from one
neighbour of its source.

| Limit | Value |
|---|---|
| Length of a feeder | 50 km |
| Net power of a feeder | 8 MW |
| Capacity of a source | 70 MW |
| Feeders per source | 8 |

Deciding whether a feasible network exists is already strongly NP-complete (paper, Section II).

## Main results

Final status of the 190 instances of the main set after the two phases of the solver (paper, Table "final").
The 26 instances known to be infeasible beforehand are kept apart in `data/instances/infeasible/`.

| Class | Prosumers | Instances | Optimal | Infeasible | Gap ≤ 1 % | Gap > 1 % | Partial | Median gap | Max gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Small | 8–22 | 54 | 54 | 0 | 0 | 0 | 0 | 0.0 % | 0.0 % |
| Medium | 22–62 | 50 | 44 | 0 | 2 | 4 | 0 | 0.0 % | 2.3 % |
| Large | 75–176 | 49 | 1 | 3 | 3 | 38 | 4 | 4.0 % | 11.8 % |
| Very large | 300–1000 | 37 | 0 | 5 | 0 | 7 | 25 | 11.1 % | 17.5 % |
| **Total** | | **190** | **99** | **8** | **5** | **49** | **29** | | |

Optimal / Infeasible: optimality or infeasibility proved. Gap: complete network with certified gap
(J − z)/J, where z is the best bound proved by any run; median and maximum over the complete networks.
Partial: network without any violation that leaves some prosumers unserved.

- **Formulation.** The compact arc formulation (P1) proves 74 instances optimal in 900 s, against 13 for the
  feeder-indexed reference model (P0).
- **Bounds.** Directed cuts on both sides of each minimum cut raise the root bound to 95.7 % of the optimum on
  medium instances.
- **Infeasibility.** 34 of the 216 instances are proved infeasible, 8 of them by a new 0 s argument on the
  degree of the sources.

## Quick start

Python 3.14 and a Gurobi licence that handles large models (the licence bundled with `pip install gurobipy` is
size-limited; academic licences are free).

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m nep.common                                 # builds cache/ from data/instances (once, a few minutes)
python tests/test_regression.py                      # checker + smoke test, about 2 minutes
```

## Interactive dashboard

![Simulation section of the dashboard: seven constructive heuristics on the same instance](dashboard/screenshot.png)

A local web page to explore the study (interface in French):

1. **Problem and data**: the instance set and the main results.
2. **Simulation**: recorded runs replayed step by step on 12 showcase instances (4 sizes × 3 densities):
   the 7 constructive heuristics side by side, then the compact MILP alone against the two-phase solver
   (incumbents, LNS repairs, lower bound and certified gap over time).
3. **Comparison**: every method on the 190 instances, filtered by size, density and season.
4. **Live computation**: rerun any methods on any instance on your machine and follow networks, bounds and
   times as they arrive.

Appendices: detailed tables, methodology, the paper (PDF), pseudo-code, experiments E1–E10, instance explorer.

| System | Launch |
|---|---|
| Windows | double-click `dashboard.bat` |
| macOS, Linux | `./dashboard.sh` |
| Any | `python dashboard/server.py --open` |

The page opens at http://127.0.0.1:8050/ (the next free port if 8050 is taken). The server listens on
127.0.0.1 only; stop it with Ctrl+C. For a desktop shortcut on Windows: right-click `dashboard.bat` >
*Send to* > *Desktop (create shortcut)*.

Sections 1 to 3 and the paper also work without Python, by opening `dashboard/index.html` in a browser.
Live computation runs the code of `nep/` in one process per method and writes nothing to
`experiments/results/`; it needs the packages of `requirements.txt`, and a Gurobi licence for the MILP methods.

```bash
python dashboard/build_data.py --no-analyze          # dashboard/data.js from experiments/results/
python dashboard/build_traces.py                     # recorded runs in dashboard/traces/ (Gurobi, long)
```


## Repository layout

```
dashboard.bat, dashboard.sh   launchers of the dashboard
data/instances/          216 instances (JSON): 190 in the main set, infeasible/ holds the 26 known infeasible ones
nep/                     the library
  common.py              Instance, cache, certify() -> verify.py, results I/O
  verify.py              the independent checker of a network (the only judge of feasibility)
  instances.py, nx_graph.py, outils.py   instance reader
  feasibility.py         infeasibility screen (degree test, source groups, ...)
  models/                (P0) milp_naive.py, (P1) milp_compact.py, cuts.py (front and back directed cuts)
  heuristics/            voronoi_steiner.py, initial.py (constructive portfolio), lns.py
  bnp/                   pricing.py, branch_price.py, bnb.py
  bounds.py, decomposition.py
  pipeline.py            phase 1 of the solver (Algorithm 1)
  attack.py              phase 2 of the solver (30 more minutes on the open instances)
  methods.py             registry: method name -> function, used by the campaigns
experiments/
  campaign.py            runs one method on a list of instances, one process per instance, resumable
  analyze.py             reads results/, writes the summaries used by the paper
  e10_run.py, e10_remote.py   phase 2 drivers
  panel_*.txt            fixed instance panels
  results/E1 ... E10/    raw results: one JSONL row per (run, instance), plus the run log
  results/solutions/     every network found, per method
  README.md              every run of the paper with its exact command
dashboard/               interactive dashboard: server.py, live_worker.py, tracer.py, build_data.py,
                         build_traces.py, the page (index.html, *.js) and the recorded runs (traces/)
paper/                   LaTeX sources, make_assets.py, build_overleaf.py, generated tables/, figures/,
                         macros.tex, and the compiled article.pdf
tests/test_regression.py
```

## Paper ↔ code

| Paper | Code | Results |
|---|---|---|
| Problem statement, feasible networks | `nep/verify.py` | – |
| (P0) feeder-indexed model | `nep/models/milp_naive.py` | E3, E6 (symmetry) |
| (P1) compact model | `nep/models/milp_compact.py` | E3 |
| Infeasibility screening | `nep/feasibility.py` | E2 |
| Front and back directed cuts, root bounds | `nep/models/cuts.py`, `nep/bounds.py` | E4 |
| Constructive heuristics, LNS | `nep/heuristics/` | E1, E7 |
| Decomposition, branch-and-price | `nep/decomposition.py`, `nep/bnp/` | E5, E8 |
| Algorithm 1, phase 1 | `nep/pipeline.py` | E9 |
| Algorithm 1, phase 2 | `nep/attack.py` | E10 |

## Reproducibility notes

- Times are wall-clock times under load and depend on the machine; the networks, their length J and the
  checker's verdicts are what must reproduce.
- The comments, the dashboard and the internal report generated by `analyze.py` are in French (the working
  language of the project); identifiers follow the paper's notation.
- Instance names keep their original French size classes: Petit = Small, Moyen = Medium, Grand = Large,
  TrèsGrand = Very large; Ete/Hiver = summer/winter.


