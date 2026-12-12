# Experiments

All commands run from the repository root. `campaign.py` runs one method of `nep/methods.py` on a list of
instances, each instance in its own process, and appends one JSON row per instance to
`results/<Exp>/<tag>.jsonl` (with the run log in `<tag>.log`). A campaign is resumable: instances already in the
JSONL are skipped. Networks are written to `results/solutions/<method>/<instance>.json` and checked by
`nep/verify.py` before their row is written.

## Experiments and where they appear in the paper

| Exp | Question | Paper |
|---|---|---|
| E1 | Graph Voronoi + Steiner, free and stopped | Table `app_voronoi` |
| E2 | Infeasibility screen, level by level | Table `app_screen` |
| E3 | (P0) against (P1), 900 s, until 5 time limits | Table `formulations`, Fig. `profile` |
| E4 | Root lower bounds, front and back directed cuts | Table `bounds` |
| E5 | Service-area decomposition, frontier panel | Table `app_decomp` |
| E6 | Symmetry breaking in (P0); ablation of (P1) | Tables `app_sym`, `ablation` |
| E7 | Constructive heuristics and starts | Table `app_heur` |
| E8 | Branch-and-bound and branch-and-price | text only |
| E9 | Algorithm 1 on the 190 instances | Table `final`, Fig. `status` |
| E10 | Targeted extension, 30 min per unsolved instance | Tables `final`, `app_e10`, Fig. `gaps` |

Panels: `panel_small.txt` (8 instances: the frontier panel, 5 Medium, 2 Large, 1 Very large),
`panel_petit.txt` (12 Small instances).

## Every run, with its command

Rebuilt from the run logs (`=== <tag>: …, cfg=…, workers=…` header) and the JSONL rows. "Rows" is the number of
instances recorded.

| Exp | Run (tag) | Method | Rows | Command (from the repository root) |
|---|---|---|---|---|
| E1 | `voronoi_free` | `voronoi_free` | 190 | `python -m experiments.campaign voronoi_free --exp E1 --tag voronoi_free --time-limit 900 --threads 3 --workers 2` |
| E1 | `voronoi_stopped` | `voronoi_stopped` | 190 | `python -m experiments.campaign voronoi_stopped --exp E1 --tag voronoi_stopped --time-limit 900 --threads 3 --workers 2` |
| E2 | `feasibility` | `feasibility` | 216 | `python -m experiments.campaign feasibility --exp E2 --tag feasibility --time-limit 600 --threads 1 --workers 3` |
| E2 | `feasibility_b` | `feasibility_b` | 216 | `python -m experiments.campaign feasibility_b --exp E2 --tag feasibility_b --time-limit 3000 --threads 3 --workers 3` |
| E2 | `feasibility_g` | `feasibility_g` | 190 | `python -m experiments.campaign feasibility_g --exp E2 --tag feasibility_g --time-limit 900 --threads 2 --workers 1 --cfg '{"group_time": 30, "budget": 300}'` |
| E3 | `compact` | `compact` | 79 | `python -m experiments.campaign compact --exp E3 --tag compact --classes Petit,Moyen --time-limit 900 --threads 3 --workers 1 --stop-after 5` |
| E3 | `compact_ws` | `compact` | 79 | `python -m experiments.campaign compact --exp E3 --tag compact_ws --classes Petit,Moyen --time-limit 900 --threads 3 --workers 1 --stop-after 5 --cfg '{"warm": true}'` |
| E3 | `naive` | `naive` | 18 | `python -m experiments.campaign naive --exp E3 --tag naive --classes Petit --time-limit 900 --threads 3 --workers 1 --stop-after 5` |
| E3 | `naive_ws` | `naive` | 18 | `python -m experiments.campaign naive --exp E3 --tag naive_ws --classes Petit --time-limit 900 --threads 3 --workers 1 --stop-after 5 --cfg '{"warm": true}'` |
| E4 | `bounds` | `bounds` | 104 | `python -m experiments.campaign bounds --exp E4 --tag bounds --classes Petit,Moyen --time-limit 1200 --threads 2 --workers 1 --cfg '{"cut_time": 120, "lr1_time": 30}'` |
| E4 | `bounds_GT` | `bounds` | 86 | `python -m experiments.campaign bounds --exp E4 --tag bounds_GT --classes Grand,TrèsGrand --time-limit 1800 --threads 2 --workers 1 --cfg '{"cut_time": 60, "lr1_time": 20}'` |
| E4 | `bounds_panel` | `bounds` | 8 | `python -m experiments.campaign bounds --exp E4 --tag bounds_panel --names experiments/panel_small.txt --time-limit 1800 --threads 3 --workers 1 --cfg '{"cut_time": 120, "lr1_time": 30, "lr2": true, "lr2_time": 120, "cg": true, "cg_time": 300}'` |
| E4 | `bounds_strong` | `bounds_strong` | 190 | `python -m experiments.campaign bounds_strong --exp E4 --tag bounds_strong --time-limit 900 --threads 2 --workers 1 --cfg '{"cut_time": 120}'` |
| E5 | `dec_compact` | `decomp` | 8 | `python -m experiments.campaign decomp --exp E5 --tag dec_compact --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"model": "compact"}'` |
| E5 | `dec_compact_final` | `decomp` | 8 | `python -m experiments.campaign decomp --exp E5 --tag dec_compact_final --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"model": "compact", "final": true}'` |
| E5 | `dec_naive` | `decomp` | 8 | `python -m experiments.campaign decomp --exp E5 --tag dec_naive --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"model": "naive"}'` |
| E5 | `dec_naive_final` | `decomp` | 8 | `python -m experiments.campaign decomp --exp E5 --tag dec_naive_final --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"model": "naive", "final": true}'` |
| E5 | `dec_naive_head` | `decomp` | 8 | `python -m experiments.campaign decomp --exp E5 --tag dec_naive_head --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"model": "naive_head"}'` |
| E5 | `dec_naive_head_final` | `decomp` | 8 | `python -m experiments.campaign decomp --exp E5 --tag dec_naive_head_final --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"model": "naive_head", "final": true}'` |
| E6 | `cp_cuts` | `compact_plus` | 8 | `python -m experiments.campaign compact_plus --exp E6 --tag cp_cuts --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"cuts": true, "backloop": false}'` |
| E6 | `cp_cuts_start` | `compact_plus` | 8 | `python -m experiments.campaign compact_plus --exp E6 --tag cp_cuts_start --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"cuts": true, "backloop": false, "start": "best_init"}'` |
| E6 | `cp_plain` | `compact_plus` | 8 | `python -m experiments.campaign compact_plus --exp E6 --tag cp_plain --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"cuts": false, "backloop": false}'` |
| E6 | `cp_strong` | `compact_plus` | 8 | `python -m experiments.campaign compact_plus --exp E6 --tag cp_strong --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"cuts": true, "strong_cuts": true, "lo": true, "backloop": false}'` |
| E6 | `cp_strong_start_bl` | `compact_plus` | 8 | `python -m experiments.campaign compact_plus --exp E6 --tag cp_strong_start_bl --names experiments/panel_small.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"cuts": true, "strong_cuts": true, "lo": true, "start": "best_init", "backloop": true}'` |
| E6 | `naive_sym_head` | `naive` | 12 | `python -m experiments.campaign naive --exp E6 --tag naive_sym_head --names experiments/panel_petit.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"symmetry": "head"}'` |
| E6 | `naive_sym_lex` | `naive` | 12 | `python -m experiments.campaign naive --exp E6 --tag naive_sym_lex --names experiments/panel_petit.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"symmetry": "lex"}'` |
| E6 | `naive_sym_none` | `naive` | 12 | `python -m experiments.campaign naive --exp E6 --tag naive_sym_none --names experiments/panel_petit.txt --time-limit 300 --threads 3 --workers 1` |
| E6 | `naive_sym_order` | `naive` | 12 | `python -m experiments.campaign naive --exp E6 --tag naive_sym_order --names experiments/panel_petit.txt --time-limit 300 --threads 3 --workers 1 --cfg '{"symmetry": "order"}'` |
| E7 | `init` | `init` | 190 | `python -m experiments.campaign init --exp E7 --tag init --time-limit 900 --threads 1 --workers 2` |
| E7 | `start_mergetree` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_mergetree --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1 --cfg '{"init": "mergetree"}'` |
| E7 | `start_none` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_none --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1` |
| E7 | `start_random` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_random --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1 --cfg '{"init": "random"}'` |
| E7 | `start_savings` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_savings --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1 --cfg '{"init": "savings"}'` |
| E7 | `start_sweep` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_sweep --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1 --cfg '{"init": "sweep"}'` |
| E7 | `start_tomato` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_tomato --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1 --cfg '{"init": "tomato"}'` |
| E7 | `start_voronoi` | `compact_init` | 8 | `python -m experiments.campaign compact_init --exp E7 --tag start_voronoi --names experiments/panel_small.txt --time-limit 120 --threads 3 --workers 1 --cfg '{"init": "voronoi"}'` |
| E8 | `bnb` | `bnb` | 12 | `python -m experiments.campaign bnb --exp E8 --tag bnb --names experiments/panel_petit.txt --time-limit 300 --threads 1 --workers 2` |
| E8 | `bp` | `bp` | 8 | `python -m experiments.campaign bp --exp E8 --tag bp --names experiments/panel_small.txt --time-limit 600 --threads 3 --workers 1` |
| E8 | `bp_petit` | `bp` | 12 | `python -m experiments.campaign bp --exp E8 --tag bp_petit --names experiments/panel_petit.txt --time-limit 300 --threads 3 --workers 1` |
| E9 | `final_GT` | `final` | 86 | `python -m experiments.campaign final --exp E9 --tag final_GT --classes Grand,TrèsGrand --time-limit 300 --threads 4 --workers 1` |
| E9 | `final_PM` | `final` | 104 | `python -m experiments.campaign final --exp E9 --tag final_PM --classes Petit,Moyen --time-limit 900 --threads 4 --workers 1` |
| E10 | `attack` | `attack` | 94 | `python -m experiments.e10_run 2 # targets computed from E1-E9; see experiments/README.md, E10` |

### E10

`python -m experiments.e10_run 2` lists the instances not solved by E1–E9 (`e10_targets.txt`) and runs
`attack` on each (1,800 s, 4 threads, 2 at a time). 57 of the 91 targets ran on the laptop of the other
experiments (the JSONL also keeps 3 rows of an earlier, longer target list). The last 34 ran on three identical machines (Intel Xeon w3-2435, 8 cores / 16 threads, 61 GB, Linux,
Python 3.14.3, same package versions), 4 instances × 4 threads at a time per machine, with
`python -m experiments.e10_remote <list> 4`. Their log sections start with `=== E10 [<machine>]`. With three
machines the Gurobi licence went over its session baseline; after about 30 minutes it refused new sessions, and
6 instances were logged as ERROR after 0 s. Their rows were removed and the 6 instances rerun on two machines
(the later `=== E10 [truite]` section); the JSONL keeps only the reruns. Two Very large instances were stopped at
the hard limit (1.25 × 1,800 + 120 s) and are recorded as KILLED.

## Regenerating the analysis

```bash
python -m experiments.analyze     # summaries used by the paper (resultats_auto.md, instances_non_resolues.csv)
python paper/make_assets.py       # tables, figures, macros of the paper
```
