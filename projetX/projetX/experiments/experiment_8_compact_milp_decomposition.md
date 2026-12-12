# Experiment 8: compact MILP, exact decompositions and proven early stops

> **Status: done** (9 to 10 November 2026). 102 verified instances run, smallest first: 97 proven optimal, 5 time limits, which is the stop rule. Grand and TrèsGrand were not reached. Results are in section 8. The numbers in section 7 come from earlier short probes and are not campaign results.

## Question

How far can a MILP prove optimality, or give a certified gap, on the verified instances when it is reformulated, split wherever a split is provably exact, started from the five best known networks, and stopped as soon as a mathematical argument allows it?

## Answer

- **The compact model moves the exact limit from about 20 loads to about 50.** All 54 Petit and 43 of the 48 Moyen instances run are proven optimal, with 1,200 s and 12 threads per instance. At 62 loads only 1 of 4 is proven.
- **Bounds are now the bottleneck, not networks.** On the 5 time limits all 6 arms end at the same length, with one exception of 0.02 km. The gaps left are 1.1 to 3.9%.
- **The starts hardly matter.** An arm with no start is within 1% of the final length in about 3 s, like the arms with the best starts.
- **The decompositions did little on this data set.** No instance has a pendant block or several components. The regional bound stops 24 easy instances, but always when a region covers the whole instance.

## Components of the experiment

Each instance goes through these steps in order. The theorems are proved in sections 1 to 4.

| # | Component | What it does | Why it cannot lose the optimum | Code |
|---|---|---|---|---|
| 1 | Screening | Rejects an instance failing the power or distance necessary conditions | They are necessary conditions | `verify.necessary_conditions` |
| 2 | Reductions | Contracts transit nodes of degree 1 or 2, absorbs pendant blocks, removes unreachable arcs, computes tight `U` and `M` | Theorem 2 and the bounds of section 1 | `make_core` |
| 3 | Starts | Builds the savings, merge-tree, merge-tree + local search and portfolio networks | They only give upper bounds, each checked by `verify.py` | `compute_heuristics` |
| 4 | Root LP with cuts | Solves the LP, then adds violated directed cuts found by max-flow, and feeder-count cuts on persistence clusters | Every cut is valid for every feasible network | `root_phase` |
| 5 | Safe dual bound | Recomputes the LP bound from the multipliers, so it does not rest on the LP solver's accuracy | Theorem 4 | `safe_dual_bound` |
| 6 | Regional bound | Solves small MILPs on load clusters of at most 10, 25 and 40 loads, with 3 s per region and 120 s in total, and dualises only the rows joining regions | Theorem 5, valid even if a region is stopped early | `regional_bound` |
| 7 | Restricted MILP (arm A5) | Solves for 60 s on 12 threads on the edges of the heuristic networks and shortest paths, to get a better start | Gives only an upper bound | `restricted_arcs`, `solve_direct` |
| 8 | Arc elimination | Removes arcs whose reduced cost proves them absent from every better network. It keeps the arcs of all starts | Theorem 4 | `eliminate_arcs` |
| 9 | Component split | If removing the sources disconnects the graph, solves each component | Theorem 3 | `split_by_sources` |
| 10 | Race | Runs 6 arms on the same model, 2 threads each, for 1,200 s. They differ by start and seed and share only their current bounds, in a memory array | All arms solve the same exact model | `arm_worker`, `run_race` |
| 11 | Stop rules | Stops the race when a proof exists, then lets the other arms run for `max(t_proof, 30 s)` to record their progress | Section 4 | `run_race` |
| 12 | Judge | Maps the best network back to the original graph and runs `verify.py` | It is the only judge of feasibility | `run_instance` |
| 13 | Runner | Runs each instance in its own process with a watchdog and logs each step. Restarts a run after a standby, and waits for the Gurobi licence if the network is down | A discarded run leaves no result | `run_one`, `wait_for_licence` |

## Notation

`G = (V, E)` with lengths `ℓ > 0`, sources `R`, loads `T` with signed demand `D_t`, transit nodes `W`. Each source `r` has feeder limits `L_r` (total length) and `P_r` (absolute net power), and source limits `C_r` (absolute net power) and `n_r` (number of feeders). A feeder is a tree attached to its source by one edge. Feeders are node-disjoint and avoid the other sources. `J` is the total length and `J*` the optimum.

`A = {(i, j) : {i, j} ∈ E, j ∉ R}`: no arc enters a source. For `S ⊂ V`, `x(δ⁻(S))` is the sum of `x` over the arcs entering `S`.

## 1. Compact model

The current model copies the network once per feeder, so it has `K × (5|E| + …)` variables and a symmetry between the feeders of a source. Its LP spreads each load over the feeders, so the feeder limits never bind at the root (Experiment 5).

Feeder identity is not needed. A feeder limit only depends on what hangs below each arc, so two quantities per arc are enough: `g_a` is the total length beyond arc `a`, `a` included, and `p_a` is the net demand beyond `a`.

```text
min  Σ_a ℓ_a x_a                                                 x_a ∈ {0,1},  g_a ≥ 0,  p_a free
(1)  x(δ⁻(t)) = 1      t ∈ T          x(δ⁻(w)) ≤ 1      w ∈ W
(2)  g(δ⁻(v)) − g(δ⁺(v)) = Σ_{a ∈ δ⁻(v)} ℓ_a x_a                 v ∉ R
(3)  p(δ⁻(v)) − p(δ⁺(v)) = D_v · x(δ⁻(v))                        v ∉ R      (D_v = 0 on transit nodes)
(4)  ℓ_a x_a ≤ g_a ≤ U_a x_a        −M⁻_a x_a ≤ p_a ≤ M⁺_a x_a   a ∈ A
(5)  x(δ⁺(r)) ≤ n_r      |p(δ⁺(r))| ≤ C_r                        r ∈ R
     U_a = L_r  and  M⁺_a = M⁻_a = P_r                           on head arcs a = (r, h)
```

**Theorem 1.** The solutions of (1)-(5) are exactly the networks accepted by `verify.py`, oriented away from their sources, with the same cost.

*Proof.* Let `x` satisfy (1)-(5). Every node outside `R` has at most one entering arc, so each component of the chosen arcs is a tree rooted at a source, or contains one directed cycle `C`. Summing (2) over `C`, the `g` of the arcs of `C` cancel and what remains is `−g(other arcs leaving C) = Σ_C ℓ_a > 0`, impossible since `g ≥ 0`. So the arcs form a forest rooted at the sources. No arc enters a source, so the trees are disjoint and avoid the other sources, and (1) covers every load. Induction from the leaves on (2) and (3) gives `g_a` = length beyond `a` and `p_a` = net demand beyond `a`. On a head arc, (4) and (5) are then exactly the limits checked by `verify.py`. Conversely, orient a feasible network away from its sources and give `g` and `p` these values: (2) and (3) hold by construction, (4) and (5) by feasibility and by the validity of `U` and `M` below. ∎

The model has `3|A|` variables whatever the number of feeders, and no feeder symmetry.

**Bounds on non-head arcs.** Let `d_r(i)` be the distance from `r` to `i` avoiding the other sources, `ν(j)` the distance from `j` to the nearest load, and `cons_r`, `prod_r` the total consumption and production within reach of `r`. For `a = (i, j)` with `i ∉ R`, keep only the sources `r` with `d_r(i) + ℓ_a + ν(j) ≤ L_r`, and remove `a` if there are none. Then

```text
U_a  = max_r  L_r − d_r(i)
M⁺_a = max_r  min(P_r + prod_r, cons_r)
M⁻_a = max_r  min(P_r + cons_r, prod_r)
```

*Proof.* A feeder of `r` containing `a` contains a path from `r` to `i` and the subtree beyond `a`, which share no edge, so `d_r(i) + g_a ≤ L_r`, and the subtree must reach a load. Its head power is `p_a` plus the rest of the feeder, with absolute value at most `P_r`, and the rest is at least `−prod_r` and at most `cons_r`. ∎

**Valid inequalities added at the root.** All hold for every feasible network:

- *Directed cuts:* `x(δ⁻(S)) ≥ 1` for `S ⊂ V \ R` containing a load, since the path from a source to that load enters `S`. Separated exactly by one max-flow per load on the LP solution.
- `x_ij + x_ji ≤ x(δ⁻(i))` for `i ∉ R`: no 2-cycle, and an arc leaving `i` needs `i` connected.
- `x(δ⁺(w)) ≥ x(δ⁻(w))` for `w ∈ W`: removing a transit leaf keeps feasibility and shortens the network.
- *Feeder-count cuts* `x(δ⁻(S)) ≥ r(S)` on the persistence clusters of Experiment 7.

## 2. Exact decompositions

These are applied before the solver and keep `J*`.

**Reductions.** Transit nodes of degree 1 or 2 are removed or contracted (proofs in `TDA_algos/reductions.py`), and unreachable arcs are removed (section 1).

The classical Steiner test that deletes an edge longer than a shortest path between its ends is **not valid here**, because the shortest path may cross another feeder and break node-disjointness.

**Theorem 2 (pendant blocks).** Let `a ∉ R` be a cut vertex and `B` a part of `G − a` without source, containing loads `T_B`. Let `S_B` be a minimum Steiner tree of `T_B ∪ {a}` in `B ∪ {a}`. Some optimal network coincides with `S_B` on `B`.

*Proof.* Every path from a source to `T_B` goes through `a`, so all of `T_B` hangs below `a` in the single feeder containing `a`, and no other feeder enters `B`. Replacing the part of the network inside `B` by `S_B` keeps it connected, keeps the net power of the feeder, and does not increase the length. ∎

So `B` is removed and `a` becomes a load of demand `D_a + D(T_B)` carrying a fixed length `c(S_B)`, added to the objective and to the right-hand side of (2) at `a`.

**Theorem 3 (sources are separators).** Let `C_1, …, C_m` be the components of `G − R`. Let `J_i` be the optimum on the loads of `C_i` alone, each source keeping its full limits. Then `J* ≥ Σ_i J_i`, and if the union of the sub-solutions respects `n_r` and `C_r` at every source, it is optimal.

*Proof.* A feeder is connected and avoids the other sources, so it lies in one component. The restriction of an optimal network to `C_i` is feasible for sub-problem `i`, so its length is at least `J_i`. Summing gives the bound. If the union is feasible, it attains the bound. ∎

If the source limits are violated by the union, the instance is solved as one model and `Σ J_i` is kept as a lower bound.

## 3. Lower bounds by decomposition

**Theorem 4 (weak duality and arc elimination).** Let `z = (x, g, p)` and let `Az ▷ b` be the rows of the root LP, valid inequalities included. Take any multipliers `π` with `π ≥ 0` on `≥` rows and `π ≤ 0` on `≤` rows, and let `r = c − Aᵀπ`. Then for every feasible `z`:

```text
cᵀz ≥ πᵀb + rᵀz ≥ z_D := πᵀb + Σ_j min(r_j l_j, r_j u_j)
```

So `z_D ≤ J*` for any `π`, without relying on the optimality of the LP solve, which protects the bound against floating-point errors. If `r_a > 0` and `z_D + r_a > UB − δ`, then `x_a = 0` in every network strictly better than `UB`. The arcs used by the starting networks are always kept.

*Proof.* The first inequality is `πᵀ(Az − b) ≥ 0`. For the second, each term is at least its minimum over the bounds, and the term of an arc with `x_a = 1` and `r_a > 0` is `r_a` instead of `0`. ∎

**Theorem 5 (regional Lagrangian bound).** Partition `V \ R` into regions `V_1, …, V_m` and give each variable to the region of the head of its arc. A row is *local* to a region if all its variables are in it. Let `Z_i` be the integer points satisfying the local rows of region `i`, and let `π` be multipliers on the other rows `H`, with the signs of Theorem 4. Then

```text
J* ≥ π_Hᵀ b_H + Σ_i min { (c − A_Hᵀ π_H)ᵀ z : z ∈ Z_i }
```

*Proof.* Weak duality on the rows of `H` only, since a feasible `z` restricted to region `i` lies in `Z_i`, and the objective is separable over the regions. ∎

Three consequences matter:

- Replacing each `min` by its solver bound keeps the bound valid, so a regional MILP can be stopped at any moment.
- With `π` taken from the LP optimum the regional LP values sum to the root LP value, so the regional MILPs can only improve on it.
- The local rows must be kept as constraints. Replacing the regions by reduced costs alone loses the slack terms of the cuts and gives no gain at all (section 7).

Regions are built by single-linkage clustering of the loads, capped at `q` loads, for `q ∈ {10, 25, 40}`. The best of the three bounds is kept, with a limit of 3 s per region.

## 4. Stopping rules

Each rule below stops a solve with a proof, so a stop never loses optimality. `δ` is the granularity of the lengths (`0.0001` km on the verified instances), and `LB_ext` is the best bound of Theorems 3 to 5 and of the root LP.

| Rule | Condition | Why it proves optimality |
|---|---|---|
| S1 Granularity | `UB − LB < δ`, with the objective scaled to integers so the solver rounds bounds up | Every `J` is a multiple of `δ`, so `J < UB` means `J ≤ UB − δ < LB`, which is impossible. |
| S2 External bound | `UB ≤ LB_ext + δ − ε` | `LB_ext ≤ J* ≤ UB`, and S1 applies. `ε = 10⁻⁶` covers rounding. |
| S3 Combination of arms | The best incumbent of any arm against the best solver bound of any arm: `UB_i − LB_j < δ` | All arms solve the same model, so `LB_j ≤ J* ≤ UB_i`, whichever search trees produced them. |

After a proof by one arm, the others run on for `max(t_win, 30 s)` to record their own progress, within the limit.

One rule is logged without being applied: a run would be stopped if the log-time extrapolation of its bound cannot reach `UB` by the limit, at two checks in a row. This is a prediction and not a proof, so a false stop could turn a solvable instance into a timeout. It stays passive here, and the experiment measures how often it would have been wrong.

Times to reach a gap of 1%, 0.5% and 0.1% are recorded for each arm.

## 5. The five initializations

The five best starts of [Experiment 7](experiment_7_tda_heuristics_and_plne.md). Each is checked by `verify.py`, and an arm without a valid start is reported as such.

| Arm | Start | Exp. 7: valid / 54, mean gap on N60 |
|---|---|---|
| A1 | Savings feeders | 49, 9.7% |
| A2 | Merge-tree feeders | 50, 9.6% |
| A3 | Merge tree + local search (all candidates) | 50, 3.9% |
| A4 | Portfolio: best valid network of all heuristics | 51, 4.2% |
| A5 | Restricted compact MILP from A4, on the edges of all heuristic networks plus shortest paths to the 3 nearest terminals of each load | best variant of Exp. 7: optimum found on 9 of 18 |
| A0 | No start (control) | |

## 6. Protocol

| Step | Action |
|---|---|
| 1 | Load the instance, screen infeasibility, apply reductions and Theorems 2 and 3 |
| 2 | Compute the five starts and check them with `verify.py` |
| 3 | Root LP with cuts, then bounds of Theorems 4 and 5, then arc elimination |
| 4 | Race on one identical model: arms A0 to A5, 2 threads each, 1,200 s, stop rules S1 to S3 |
| 5 | Check the final network with `verify.py` on the original graph |

**Instances.** The 190 top-level instances of `data/verified_instances` in the order Petit (54), Moyen (50), Grand (49), TrèsGrand (37), by increasing load count within each class. `unfeasible/` is excluded. An earlier run on generated graphs was interrupted and abandoned. It is archived in `output/gurobi_campaigns/experiment_8_generated_interrupted/` and is not used here.

**Stop.** Instances run one at a time. A *time limit* is an instance where the race ends at 1,200 s without a proof. Memory stops are counted separately and did not occur. The campaign stops after 5 time limits.

**Validation before the campaign.** Any failure blocks the launch. All 62 checks passed (`validation.csv`).

1. The 18 Petit_N60 instances reproduce the optima of [Experiment 5](experiment_5_gurobi_lower_bounds_petit_n60.md).
2. The 9 optima proven in [Experiment 6](experiment_6_gurobi_campaign_petit_moyen.md) are reproduced with and without the reductions. The model without reductions reached its 300 s limit on one of them (`Petit_N75_S3_0.20_Ete`), with the same length, so that run confirms the value but is not a second proof.
3. Every bound is below the optimum on the 27 instances of gates 1 and 2.
4. On the 4 smallest instances of `unfeasible/`, which have an independent distance proof, the reduced model must return INFEASIBLE and the model without reductions must not find a network. This gate was weakened after a first failure: the model without reductions cannot prove infeasibility in 300 s on these instances (status 9), so it is only required to find no network.

**Machine.** A sleep of the laptop invalidates wall-clock limits. The runner keeps the machine awake through the OS API, discards a race if its loop misses a tick for more than 30 s, and restarts the instance. The API does not prevent a standby from a closed lid or the Start menu.

**Interruptions of the campaign** (all times in `campaign.log`).

| When | Event | Effect |
|---|---|---|
| 9 Nov 19:05 to 19:47 | Standby | `Moyen_N200_S2_0.25_Hiver` discarded and restarted |
| 9 Nov 20:11, 41 s | Short standby, not detected | `Moyen_N250_S2_0.20_Ete` kept. Its proof holds, and its times may be up to 41 s too long |
| 9 Nov 20:46 to 22:09 | Standby | `Moyen_N250_S4_0.20_Hiver` discarded |
| 9 Nov 22:10 to 22:16 | No Gurobi licence after the wake-up, network failure | 3 instances falsely recorded as `ERROR`, removed by hand and rerun. `wait_for_licence` was added to the runner |
| 9 Nov 23:10 | Reboot | Campaign process lost, `Moyen_N250_S4_0.25_Ete` lost |
| 10 Nov 01:20 | Resumed, skipping the 97 finished instances | The 4 lost instances were rerun from zero |

No reported result comes from a run that was discarded or restarted partway through. `errors.txt` keeps the licence tracebacks of 22:10 to 22:16 and a harmless numpy warning.

## 7. Probes (preliminary, not campaign results)

These probes guided the design. `g01-g40` are the generated graphs of `generate_instances.py`, which the final campaign does not use.

**Formulation check against known optima**, 4 threads, 60 s, no start.

| Instance | Earlier result | Compact model |
|---|---|---|
| Petit_N60_S1_0.15_Ete | 76.31, 82 s (Exp. 5) | 76.31, 1.6 s |
| Petit_N60_S1_0.15_Hiver | 69.60, 365 s (Exp. 5) | 69.60, 0.8 s |
| Petit_N60_S2_0.25_Hiver | 136.67, unproven at 1,200 s (Exp. 5) | 136.67, proven in 0.9 s |
| Moyen_N150_S6_0.15_Ete | 173.10, 108 s (Exp. 6) | 173.10, 0.9 s |
| Moyen_N150_S2_0.15_Hiver | 167.81, gap 16% at 1,200 s (Exp. 6) | 161.91, gap 1.7% at 60 s |

**`g01-g20`**, 60 s, 4 threads, no start. 17 are proven optimal in at most 12.7 s, `g05` is proven infeasible (confirmed without arc removal), and `g03` and `g04` stay open at gaps of 2.9% and 0.7%.

**`g21-g40` sample**, 120 s, 4 threads, portfolio start. All 6 are proven optimal: `g21`, `g26`, `g31`, `g36` (200 loads) in at most 2.8 s, `g25` and `g35` (500 loads) in 20.4 s and 13.2 s, not counting up to 55 s for the heuristics. Their limits are looser than those of `g03` and `g04`.

**Moyen sample**, 120 s, 4 threads, portfolio start. Experiment 6 used 1,200 s and 5 threads with no start.

| Instance | Loads | Exp. 6 | Compact model |
|---|---|---|---|
| N150_S2_0.20_Ete | 30 | no network found | 193.82, proven in 21.5 s |
| N150_S2_0.20_Hiver | 30 | 217.90, gap 24% | 185.03, gap 2.6% |
| N150_S2_0.25_Hiver | 38 | not run | 213.35, gap 2.1%, no valid heuristic start |
| N200_S2_0.25_Hiver | 50 | not run | 236.83, gap 1.5%, no valid heuristic start |
| N250_S2_0.25_Ete | 62 | not run | 249.82, gap 5.4% |

**Ideas tested and rejected or kept small:**

| Idea | Result |
|---|---|
| Regional bound with reduced costs alone | Gain exactly 0 on all 4 instances and all partitions, because the slack terms of the cuts are lost (Theorem 5 fixes this) |
| Theorem 5 with LP multipliers | Modest: +0.2 km of a 9 km gap on `g03`, +0.2 km of 8 on `g04`, but +17 of 33 km on `g16` and +2.6 of 10 km on Moyen_N150_S2_0.15_Hiver. It stays in the protocol to be measured. |
| Top-level split on the number of feeders entering a load cluster (2 levels) | No gain: at 120 s the bound on `g03` is 121.97 against 122.27 without split, and `g04` is proven in 119 s against 101 s |
| `subset_dp` as a bound | Dropped: it takes minutes at 19 loads, while the compact model settles these instances in seconds |

## 8. Results

All values are measured. Setup for every run: Gurobi 13.0.3, 6 arms of 2 threads (12 threads per instance), 1,200 s race limit, one instance at a time, one seed per arm. All 102 final networks are accepted by `verify.py`. Per-instance tables are in the appendices.

### 8.1 How far the proofs go

| Family | Loads | Runs | Proven optimal | Time limit | Median proof (s) | Longest proof (s) |
|---|---|---|---|---|---|---|
| Petit_N60 | 8-16 | 18 | 18 | 0 | 1.5 | 2.0 |
| Petit_N75 | 11-19 | 18 | 18 | 0 | 1.5 | 3.5 |
| Petit_N90 | 14-22 | 18 | 18 | 0 | 1.5 | 5.8 |
| Moyen_N150 | 22-38 | 17 | 17 | 0 | 7.5 | 123 |
| Moyen_N200 | 30-50 | 15 | 15 | 0 | 16.8 | 637 |
| Moyen_N250 | 38-62 | 16 | 11 | 5 | 118 | 786 |

Not run because the stop rule fired first: `Moyen_N250_S6_0.25_Ete`, `Moyen_N250_S6_0.25_Hiver`, the 49 Grand and the 37 TrèsGrand instances.

Moyen by load count:

| Loads | Runs | Proven | Median proof (s) |
|---|---|---|---|
| 22 | 6 | 6 | 1.6 |
| 30 | 10 | 10 | 5.5 |
| 38 | 11 | 10 | 27.3 |
| 40 | 6 | 6 | 53.1 |
| 50 | 11 | 10 | 120 |
| 62 | 4 | 1 | 522 |

Few sources make an instance harder. On the 48 Moyen runs, 2-source instances have a median proof of 123 s, against 13 s with 4 sources and 11 s with 6. None of the 5 time limits has 6 sources.

**The five time limits.** Every J is accepted by `verify.py` but is not proven optimal. Bounds are in % of J. "After race" is the best solver bound of any arm.

| Instance | Loads | J (km) | Bound (km) | Gap | Best start (km) | Root | Regional | After race |
|---|---|---|---|---|---|---|---|---|
| Moyen_N250_S2_0.15_Hiver | 38 | 234.54 | 231.98 | 1.09% | 247.70 | 94.65 | 96.00 | 98.91 |
| Moyen_N250_S2_0.20_Hiver | 50 | 243.25 | 238.76 | 1.85% | none valid | 94.33 | 95.34 | 98.15 |
| Moyen_N250_S2_0.25_Ete | 62 | 249.80 | 240.03 | 3.91% | 264.79 | 93.08 | 93.76 | 96.09 |
| Moyen_N250_S4_0.25_Ete | 62 | 363.24 | 355.40 | 2.16% | 378.17 | 94.14 | 95.28 | 97.84 |
| Moyen_N250_S4_0.25_Hiver | 62 | 376.41 | 371.64 | 1.27% | 391.03 | 94.00 | 95.58 | 98.73 |

### 8.2 Against earlier experiments

Thread counts differ, so the times are indicative.

| Same instances | Earlier result | Experiment 8 |
|---|---|---|
| 18 Petit_N60 (Exp. 5, 4 threads, 1,200 s) | 17 proven, 3,063 s of Gurobi time in total | 18 proven with the same 18 lengths, 151 s in total including heuristics and bounds |
| 10 Petit N75/N90 (Exp. 6, 5 threads, 1,200 s) | 8 proven | 10 proven in at most 24 s each |
| 8 Moyen_N150 (Exp. 6, 5 threads, 1,200 s) | 1 proven, gaps of 1.9 to 24%, no network on 1 | 8 proven in at most 157 s each |

The 9 earlier optima are reproduced. Lengths improve on 3 instances that were open: `Moyen_N150_S2_0.20_Hiver` from 217.90 to 185.03 km, `Moyen_N150_S2_0.15_Hiver` from 167.81 to 161.91 km, `Petit_N90_S3_0.25_Hiver` from 180.22 to 180.09 km. `Moyen_N150_S2_0.20_Ete` had no network and now has a proven optimum of 193.82 km.

### 8.3 What each component brought

**Lower bounds**, mean in % of J. J is the optimum on the proven rows and the best network on the time limits.

| Group | Runs | LP | Root with cuts | Best external bound | External bound = J |
|---|---|---|---|---|---|
| Petit, proven | 54 | 84.54 | 97.05 | 99.67 | 47 |
| Moyen up to 40 loads, proven | 32 | 82.39 | 95.82 | 97.41 | 8 |
| Moyen over 40 loads, proven | 11 | 84.13 | 94.88 | 96.48 | 0 |
| Time limits | 5 | 81.83 | 94.04 | 95.19 | 0 |

No bound exceeds a proven optimum (largest excess 3·10⁻¹⁴ km).

| Component | Measured effect | Reading |
|---|---|---|
| Compact model | See 8.1 and 8.2 | The main gain |
| Root cuts | Median 92 directed and 23 feeder cuts. On the 97 proven runs they close 78% of the LP gap | Cheap: 105 s in total on 102 runs |
| Regional bound, one region | With at most `q` loads a region covers everything and only 4 source rows are dualised. It then amounts to a short MILP on one thread. This holds at `q = 40` on all 87 runs with at most 40 loads. The best external bound equals J on 55 of 97 proven runs, 10 of them already at the root, and all 55 have a one-region partition | Useful as a fast proof, but not a decomposition |
| Regional bound, several regions | Over 40 loads, it closes on average 30% of the gap left by the root (13 to 81%, 11 proven runs). It proves none of them. Mean gain over the root in % of J: 0.45 for `q = 10`, 1.86 for `q = 25`, 2.04 for `q = 40` | Larger regions are better |
| Arc elimination | Removes 25.8% of arcs on Petit and 5.4% on Moyen. Skipped on the 8 runs without a valid start | Fades as instances grow |
| Reach-based removal | Removes 6.3% of arcs on average | Small |
| Transit contraction | Changes 2 of 102 instances | Almost none |
| Pendant blocks (Theorem 2), sources as separators (Theorem 3) | Never apply: 0 pendant block and 1 component on all 102 runs | Valid but unused on these instances |
| Restricted MILP | Best start, 1.94% above the final J on average. Median 0.06 s | Better start at almost no cost, see 8.4 |

**Stop rules on the 97 proofs.** One arm closing its own gap, which includes S1, gives 73 proofs. The external bound (S2) gives 24, of which 21 on Petit and 3 on Moyen, all with at most 30 loads. The combination of arms (S3) gives 0. On the time limits, it gives the same gap as the best arm, because all arms hold the same length.

**The passive early stop would be unsafe.** It would fire on 64 arm runs and be wrong on 20 of them (31%), where the arm later proves optimality. It would save 836 s on average when right. It stays out of the method.

**Where the time goes**, in total over the 102 runs: heuristics 1,338 s, root phase 105 s, regional bound 345 s, restricted MILP 17 s, race 15,072 s, or 89% of the 16,902 s.

### 8.4 The five initializations

The table uses the 25 hard instances, those where no arm proves optimality in under 30 s, all Moyen. "Geometric proof time" is the shifted geometric mean (shift 1 s), counting 1,200 s when the arm has no proof. Start columns are on all 102 runs.

| Arm | Valid start /102 | Start above final J | Own proofs /25 | Geometric proof time (s) | Geometric time to within 1% of J (s) | First to prove |
|---|---|---|---|---|---|---|
| A0 no start | none | | 17 | 353 | 3.4 | 4 |
| A1 savings | 91 | 8.82% | 14 | 467 | 2.6 | 2 |
| A2 merge tree | 91 | 9.24% | 18 | 362 | 3.2 | 3 |
| A3 merge tree + LS | 92 | 5.05% | 17 | 399 | 3.1 | 4 |
| A4 portfolio | 94 | 4.77% | 15 | 429 | 3.3 | 2 |
| A5 restricted MILP | 94 | 1.94% | 18 | 325 | 3.0 | 5 |
| Race (best arm per instance) | | | 20 | 253 | | |

- **The start has little effect at this size.** With no start at all, the solver is within 1% of the final length after about 3 s. On the 25 hard instances every arm ends at the best length, except A3 on one instance.
- **The differences between arms are not significant.** Each arm has one seed, and no arm wins consistently: the first prover is spread over all six.
- **Racing gains 2 proofs over the best single arm**, 20 against 18 on 25, and a 22% shorter geometric time than A5. It uses 12 threads against 2, and one model on 12 threads was not tested.

The `best arm` field of the log and of `summary.csv` always reads A0 because ties go to the first arm. It carries no information. The "Best network" column of `report_tables.md` counts ties for every arm.

## Limits

- **The campaign stopped within Moyen.** Nothing here says how the method behaves on Grand or TrèsGrand.
- `verify.py` does not check per-line power or P×L. The compact model keeps this gap, as in Experiments 5 and 6, so these optima may change if the checks are added.
- Proofs rest on Gurobi with tolerances of 10⁻⁷. `verify.py` certifies feasibility, not optimality. Optimality was cross-checked against an earlier proof only on 26 instances (17 of Experiment 5 and 9 of Experiment 6).
- **Machine conditions varied.** The laptop ran partly on battery, including for at least 2 of the 5 time limits. In the same 1,200 s, arm A0 delivered from 968 to 1,487 Gurobi work units on the time limits, and instance difficulty and power state cannot be separated. An instance close to the limit might be proven on a stable machine.
- Arms share the model and the arc elimination, so the no-start arm is not a fully independent control. Its model benefits from the upper bound of the other starts.
- Times are not directly comparable with the 4-thread runs of Experiment 5 or the 5-thread runs of Experiment 6.
- The multipliers of Theorem 5 are the LP duals, without subgradient improvement.

## Reproduce

From `projetX/projetX`, with `PYTHONUTF8=1` and the project interpreter. An interrupted `run` resumes when launched again, skipping the instances with a `result.json`.

```text
python run_compact_campaign.py validate
python run_compact_campaign.py run --time-limit 1200 --target 5
python run_compact_campaign.py report
```

Output in `output/gurobi_campaigns/experiment_8/`:

| File | Content |
|---|---|
| `campaign.log` | Readable log of every step of every instance |
| `summary.csv`, `arms.csv` | One line per instance, one line per instance and arm |
| `report_tables.md` | Generated tables, source of the appendices |
| `validation.csv` | The 62 checks of section 6 |
| `runs/<instance>/result.json` | Full result of an instance, with the bound trace of each arm |
| `gurobi_logs/` | Gurobi log of each arm |

## Appendix A: all runs

Lengths in km, times in seconds. Gap is the relative gap at the end of the race.

| Instance | Loads | Status | Rule | J | Bound | Gap % | Best start | Proof (s) | Race (s) | Total (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| Petit_N60_S1_0.15_Ete | 8 | OPTIMAL | external_bound | 76.31 | 76.31 | 0 | 79.66 | 2.0 | 3.0 | 14.7 |
| Petit_N60_S2_0.15_Ete | 8 | OPTIMAL | arm_proof | 91.19 | 91.19 | 0 | 91.19 | 1.8 | 2.0 | 5.3 |
| Petit_N60_S3_0.15_Ete | 8 | OPTIMAL | arm_proof | 70.51 | 70.51 | 0 | 70.51 | 1.5 | 1.8 | 4.8 |
| Petit_N60_S1_0.15_Hiver | 9 | OPTIMAL | arm_proof | 69.60 | 69.60 | 0 | 77.21 | 1.8 | 2.3 | 14.6 |
| Petit_N60_S2_0.15_Hiver | 9 | OPTIMAL | external_bound | 95.79 | 95.79 | 0 | 95.79 | 1.5 | 2.0 | 7.6 |
| Petit_N60_S3_0.15_Hiver | 9 | OPTIMAL | arm_proof | 100.29 | 100.29 | 0 | 100.29 | 1.5 | 1.8 | 5.0 |
| Petit_N75_S1_0.15_Hiver | 11 | OPTIMAL | external_bound | 72.52 | 72.52 | 0 | 75.99 | 1.5 | 2.8 | 10.2 |
| Petit_N75_S2_0.15_Hiver | 11 | OPTIMAL | external_bound | 97.01 | 97.01 | 0 | 99.83 | 1.5 | 2.5 | 13.1 |
| Petit_N75_S3_0.15_Hiver | 11 | OPTIMAL | arm_proof | 102.67 | 102.67 | 0 | 103.95 | 1.5 | 1.8 | 5.5 |
| Petit_N60_S1_0.20_Ete | 12 | OPTIMAL | arm_proof | 68.72 | 68.72 | 0 | 70.42 | 1.5 | 1.8 | 5.2 |
| Petit_N60_S1_0.20_Hiver | 12 | OPTIMAL | arm_proof | 73.62 | 73.62 | 0 | 73.62 | 1.5 | 1.8 | 8.1 |
| Petit_N60_S2_0.20_Ete | 12 | OPTIMAL | arm_proof | 88.13 | 88.13 | 0 | 88.13 | 1.5 | 2.0 | 5.2 |
| Petit_N60_S2_0.20_Hiver | 12 | OPTIMAL | arm_proof | 101.42 | 101.42 | 0 | 101.42 | 1.5 | 1.8 | 6.8 |
| Petit_N60_S3_0.20_Ete | 12 | OPTIMAL | arm_proof | 138.84 | 138.84 | 0 | 138.84 | 1.5 | 1.8 | 3.9 |
| Petit_N60_S3_0.20_Hiver | 12 | OPTIMAL | arm_proof | 128.27 | 128.27 | 0 | 129.17 | 1.5 | 1.8 | 5.2 |
| Petit_N75_S1_0.15_Ete | 12 | OPTIMAL | arm_proof | 73.62 | 73.62 | 0 | 74.50 | 1.5 | 2.3 | 10.1 |
| Petit_N75_S2_0.15_Ete | 12 | OPTIMAL | external_bound | 123.33 | 123.33 | 0 | 124.73 | 1.3 | 2.8 | 7.4 |
| Petit_N75_S3_0.15_Ete | 12 | OPTIMAL | arm_proof | 120.48 | 120.48 | 0 | 120.48 | 1.5 | 1.8 | 5.8 |
| Petit_N90_S1_0.15_Ete | 14 | OPTIMAL | arm_proof | 78.07 | 78.07 | 0 | 78.07 | 1.6 | 1.8 | 4.4 |
| Petit_N90_S1_0.15_Hiver | 14 | OPTIMAL | external_bound | 73.18 | 73.18 | 0 | 73.41 | 1.5 | 2.0 | 9.7 |
| Petit_N90_S2_0.15_Ete | 14 | OPTIMAL | external_bound | 132.94 | 132.94 | 0 | 139.30 | 1.5 | 2.5 | 14.4 |
| Petit_N90_S2_0.15_Hiver | 14 | OPTIMAL | external_bound | 97.20 | 97.20 | 0 | 98.97 | 1.8 | 2.5 | 6.9 |
| Petit_N90_S3_0.15_Ete | 14 | OPTIMAL | external_bound | 125.01 | 125.01 | 0 | 125.62 | 1.5 | 4.5 | 15.0 |
| Petit_N90_S3_0.15_Hiver | 14 | OPTIMAL | arm_proof | 122.21 | 122.21 | 0 | 122.47 | 1.5 | 1.8 | 5.1 |
| Petit_N60_S1_0.25_Hiver | 15 | OPTIMAL | external_bound | 85.22 | 85.22 | 0 | 88.48 | 1.5 | 4.0 | 18.7 |
| Petit_N60_S2_0.25_Hiver | 15 | OPTIMAL | external_bound | 136.67 | 136.67 | 0 | 138.95 | 2.0 | 3.3 | 12.8 |
| Petit_N60_S3_0.25_Hiver | 15 | OPTIMAL | arm_proof | 152.14 | 152.14 | 0 | 152.14 | 1.3 | 1.5 | 6.9 |
| Petit_N75_S1_0.20_Hiver | 15 | OPTIMAL | arm_proof | 89.11 | 89.11 | 0 |  | 3.5 | 5.8 | 24.2 |
| Petit_N75_S2_0.20_Hiver | 15 | OPTIMAL | external_bound | 127.53 | 127.53 | 0 | 127.53 | 1.5 | 4.0 | 11.9 |
| Petit_N75_S3_0.20_Hiver | 15 | OPTIMAL | arm_proof | 149.12 | 149.12 | 0 | 151.12 | 1.0 | 1.5 | 3.4 |
| Petit_N60_S1_0.25_Ete | 16 | OPTIMAL | external_bound | 91.94 | 91.94 | 0 | 93.38 | 1.5 | 2.8 | 12.5 |
| Petit_N60_S2_0.25_Ete | 16 | OPTIMAL | arm_proof | 108.65 | 108.65 | 0 | 110.76 | 1.5 | 1.8 | 9.0 |
| Petit_N60_S3_0.25_Ete | 16 | OPTIMAL | arm_proof | 136.88 | 136.88 | 0 | 136.90 | 1.5 | 1.8 | 4.9 |
| Petit_N75_S1_0.20_Ete | 16 | OPTIMAL | arm_proof | 80.07 | 80.07 | 0 | 82.83 | 1.5 | 1.8 | 9.0 |
| Petit_N75_S2_0.20_Ete | 16 | OPTIMAL | arm_proof | 106.22 | 106.22 | 0 | 108.41 | 1.5 | 1.8 | 5.0 |
| Petit_N75_S3_0.20_Ete | 16 | OPTIMAL | external_bound | 190.23 | 190.23 | 0 | 190.45 | 1.8 | 3.8 | 10.9 |
| Petit_N75_S1_0.25_Ete | 18 | OPTIMAL | arm_proof | 106.31 | 106.31 | 0 | 109.00 | 3.3 | 5.5 | 18.9 |
| Petit_N75_S2_0.25_Ete | 18 | OPTIMAL | arm_proof | 114.70 | 114.70 | 0 | 114.74 | 1.5 | 2.0 | 10.3 |
| Petit_N75_S3_0.25_Ete | 18 | OPTIMAL | arm_proof | 133.14 | 133.14 | 0 | 133.14 | 1.5 | 1.8 | 4.8 |
| Petit_N90_S1_0.20_Ete | 18 | OPTIMAL | arm_proof | 79.17 | 79.17 | 0 | 80.63 | 1.5 | 1.8 | 10.6 |
| Petit_N90_S1_0.20_Hiver | 18 | OPTIMAL | arm_proof | 90.71 | 90.71 | 0 |  | 5.8 | 7.0 | 29.5 |
| Petit_N90_S2_0.20_Ete | 18 | OPTIMAL | arm_proof | 96.82 | 96.82 | 0 | 97.37 | 1.5 | 1.8 | 10.5 |
| Petit_N90_S2_0.20_Hiver | 18 | OPTIMAL | external_bound | 136.67 | 136.67 | 0 | 136.67 | 1.5 | 3.8 | 16.2 |
| Petit_N90_S3_0.20_Ete | 18 | OPTIMAL | arm_proof | 167.96 | 167.96 | 0 | 167.96 | 4.5 | 7.8 | 22.4 |
| Petit_N90_S3_0.20_Hiver | 18 | OPTIMAL | external_bound | 158.40 | 158.40 | 0 | 158.40 | 1.5 | 2.5 | 12.9 |
| Petit_N75_S1_0.25_Hiver | 19 | OPTIMAL | arm_proof | 94.22 | 94.22 | 0 | 94.22 | 2.8 | 5.0 | 17.9 |
| Petit_N75_S2_0.25_Hiver | 19 | OPTIMAL | arm_proof | 126.41 | 126.41 | 0 | 126.41 | 1.5 | 1.8 | 9.7 |
| Petit_N75_S3_0.25_Hiver | 19 | OPTIMAL | external_bound | 186.23 | 186.23 | 0 | 186.66 | 1.5 | 3.3 | 11.3 |
| Petit_N90_S1_0.25_Ete | 22 | OPTIMAL | external_bound | 111.22 | 111.22 | 0 | 111.49 | 1.5 | 3.5 | 12.0 |
| Petit_N90_S1_0.25_Hiver | 22 | OPTIMAL | arm_proof | 101.50 | 101.50 | 0 |  | 3.5 | 6.5 | 30.8 |
| Petit_N90_S2_0.25_Ete | 22 | OPTIMAL | arm_proof | 144.72 | 144.72 | 0 | 145.92 | 1.5 | 2.0 | 11.2 |
| Petit_N90_S2_0.25_Hiver | 22 | OPTIMAL | external_bound | 148.63 | 148.63 | 0 | 162.84 | 1.5 | 2.3 | 11.8 |
| Petit_N90_S3_0.25_Ete | 22 | OPTIMAL | external_bound | 156.74 | 156.74 | 0 | 156.83 | 1.5 | 2.8 | 16.0 |
| Petit_N90_S3_0.25_Hiver | 22 | OPTIMAL | external_bound | 180.09 | 180.09 | 0 | 185.84 | 1.5 | 4.3 | 11.5 |
| Moyen_N150_S2_0.15_Ete | 22 | OPTIMAL | arm_proof | 164.31 | 164.31 | 0 | 172.57 | 13.0 | 43.4 | 61.5 |
| Moyen_N150_S2_0.15_Hiver | 22 | OPTIMAL | arm_proof | 161.91 | 161.91 | 0 | 167.48 | 50.6 | 72.9 | 95.9 |
| Moyen_N150_S4_0.15_Ete | 22 | OPTIMAL | external_bound | 198.96 | 198.96 | 0 | 206.23 | 1.8 | 4.3 | 13.9 |
| Moyen_N150_S4_0.15_Hiver | 22 | OPTIMAL | arm_proof | 186.52 | 186.52 | 0 | 186.52 | 1.5 | 2.0 | 11.6 |
| Moyen_N150_S6_0.15_Ete | 22 | OPTIMAL | arm_proof | 173.10 | 173.10 | 0 | 180.87 | 1.5 | 1.8 | 6.6 |
| Moyen_N150_S6_0.15_Hiver | 22 | OPTIMAL | external_bound | 225.04 | 225.04 | 0 | 225.41 | 1.5 | 3.3 | 18.2 |
| Moyen_N150_S2_0.20_Ete | 30 | OPTIMAL | arm_proof | 193.82 | 193.82 | 0 | 193.84 | 11.8 | 19.1 | 44.1 |
| Moyen_N150_S2_0.20_Hiver | 30 | OPTIMAL | arm_proof | 185.03 | 185.03 | 0 | 194.29 | 106.8 | 138.1 | 157.4 |
| Moyen_N150_S4_0.20_Ete | 30 | OPTIMAL | arm_proof | 209.68 | 209.68 | 0 | 210.59 | 7.5 | 13.0 | 29.4 |
| Moyen_N150_S4_0.20_Hiver | 30 | OPTIMAL | arm_proof | 247.61 | 247.61 | 0 | 249.79 | 4.5 | 7.5 | 27.0 |
| Moyen_N150_S6_0.20_Ete | 30 | OPTIMAL | external_bound | 293.47 | 293.47 | 0 |  | 2.3 | 5.3 | 30.2 |
| Moyen_N150_S6_0.20_Hiver | 30 | OPTIMAL | arm_proof | 260.47 | 260.47 | 0 | 260.47 | 1.5 | 1.8 | 6.3 |
| Moyen_N200_S2_0.15_Ete | 30 | OPTIMAL | arm_proof | 193.06 | 193.06 | 0 | 200.06 | 248.7 | 433.6 | 449.8 |
| Moyen_N200_S2_0.15_Hiver | 30 | OPTIMAL | arm_proof | 171.07 | 171.07 | 0 | 175.07 | 6.5 | 9.8 | 26.5 |
| Moyen_N200_S6_0.15_Ete | 30 | OPTIMAL | arm_proof | 249.49 | 249.49 | 0 | 251.84 | 1.5 | 1.8 | 7.5 |
| Moyen_N200_S6_0.15_Hiver | 30 | OPTIMAL | arm_proof | 263.13 | 263.13 | 0 | 263.58 | 1.5 | 2.0 | 9.5 |
| Moyen_N150_S2_0.25_Ete | 38 | OPTIMAL | arm_proof | 191.14 | 191.14 | 0 | 191.25 | 34.1 | 68.4 | 91.4 |
| Moyen_N150_S2_0.25_Hiver | 38 | OPTIMAL | arm_proof | 213.35 | 213.35 | 0 |  | 123.3 | 246.8 | 283.5 |
| Moyen_N150_S4_0.25_Ete | 38 | OPTIMAL | arm_proof | 273.61 | 273.61 | 0 | 277.49 | 13.0 | 17.3 | 33.4 |
| Moyen_N150_S4_0.25_Hiver | 38 | OPTIMAL | arm_proof | 272.49 | 272.49 | 0 | 273.36 | 5.3 | 9.3 | 22.9 |
| Moyen_N150_S6_0.25_Ete | 38 | OPTIMAL | arm_proof | 338.43 | 338.43 | 0 | 343.85 | 11.5 | 22.1 | 37.9 |
| Moyen_N250_S2_0.15_Ete | 38 | OPTIMAL | arm_proof | 196.41 | 196.41 | 0 | 212.52 | 20.5 | 41.6 | 74.5 |
| Moyen_N250_S2_0.15_Hiver | 38 | TIME_LIMIT |  | 234.54 | 231.98 | 1.09 | 247.70 |  | 1201.9 | 1236.7 |
| Moyen_N250_S4_0.15_Ete | 38 | OPTIMAL | arm_proof | 283.37 | 283.37 | 0 | 285.98 | 124.6 | 226.2 | 265.8 |
| Moyen_N250_S4_0.15_Hiver | 38 | OPTIMAL | arm_proof | 283.20 | 283.20 | 0 | 285.18 | 114.1 | 228.8 | 260.2 |
| Moyen_N250_S6_0.15_Ete | 38 | OPTIMAL | arm_proof | 365.69 | 365.69 | 0 | 369.91 | 683.7 | 1201.8 | 1235.2 |
| Moyen_N250_S6_0.15_Hiver | 38 | OPTIMAL | arm_proof | 287.96 | 287.96 | 0 | 289.69 | 13.5 | 17.3 | 39.7 |
| Moyen_N200_S2_0.20_Ete | 40 | OPTIMAL | arm_proof | 204.88 | 204.88 | 0 | 210.86 | 637.2 | 1166.0 | 1200.6 |
| Moyen_N200_S2_0.20_Hiver | 40 | OPTIMAL | arm_proof | 217.66 | 217.66 | 0 | 217.93 | 185.4 | 287.8 | 314.1 |
| Moyen_N200_S4_0.20_Ete | 40 | OPTIMAL | arm_proof | 301.68 | 301.68 | 0 | 331.35 | 13.8 | 29.1 | 52.2 |
| Moyen_N200_S4_0.20_Hiver | 40 | OPTIMAL | arm_proof | 334.00 | 334.00 | 0 | 373.13 | 2.8 | 4.8 | 40.4 |
| Moyen_N200_S6_0.20_Ete | 40 | OPTIMAL | arm_proof | 316.02 | 316.02 | 0 | 323.22 | 92.5 | 185.4 | 214.8 |
| Moyen_N200_S6_0.20_Hiver | 40 | OPTIMAL | arm_proof | 321.43 | 321.43 | 0 | 323.08 | 4.5 | 8.3 | 33.8 |
| Moyen_N200_S2_0.25_Ete | 50 | OPTIMAL | arm_proof | 217.84 | 217.84 | 0 | 222.18 | 164.8 | 330.1 | 365.2 |
| Moyen_N200_S2_0.25_Hiver | 50 | OPTIMAL | arm_proof | 236.65 | 236.65 | 0 |  | 249.0 | 374.3 | 436.7 |
| Moyen_N200_S4_0.25_Ete | 50 | OPTIMAL | arm_proof | 407.23 | 407.23 | 0 | 419.98 | 122.1 | 145.8 | 184.3 |
| Moyen_N200_S6_0.25_Ete | 50 | OPTIMAL | arm_proof | 382.92 | 382.92 | 0 | 397.88 | 16.8 | 47.4 | 79.6 |
| Moyen_N200_S6_0.25_Hiver | 50 | OPTIMAL | arm_proof | 367.89 | 367.89 | 0 | 367.98 | 10.8 | 30.4 | 57.6 |
| Moyen_N250_S2_0.20_Ete | 50 | OPTIMAL | arm_proof | 220.77 | 220.77 | 0 | 222.05 | 785.5 | 1042.3 | 1075.1 |
| Moyen_N250_S2_0.20_Hiver | 50 | TIME_LIMIT |  | 243.25 | 238.76 | 1.85 |  |  | 1202.0 | 1277.2 |
| Moyen_N250_S4_0.20_Ete | 50 | OPTIMAL | arm_proof | 315.92 | 315.92 | 0 | 316.15 | 118.1 | 157.6 | 189.0 |
| Moyen_N250_S4_0.20_Hiver | 50 | OPTIMAL | arm_proof | 336.92 | 336.92 | 0 | 346.14 | 596.9 | 957.4 | 1000.7 |
| Moyen_N250_S6_0.20_Ete | 50 | OPTIMAL | arm_proof | 387.37 | 387.37 | 0 | 398.14 | 110.6 | 168.0 | 205.6 |
| Moyen_N250_S6_0.20_Hiver | 50 | OPTIMAL | arm_proof | 364.87 | 364.87 | 0 | 375.58 | 58.0 | 93.3 | 130.4 |
| Moyen_N250_S2_0.25_Ete | 62 | TIME_LIMIT |  | 249.80 | 240.03 | 3.91 | 264.79 |  | 1201.8 | 1245.3 |
| Moyen_N250_S2_0.25_Hiver | 62 | OPTIMAL | arm_proof | 298.54 | 298.54 | 0 |  | 522.0 | 1044.8 | 1133.1 |
| Moyen_N250_S4_0.25_Ete | 62 | TIME_LIMIT |  | 363.24 | 355.40 | 2.16 | 378.17 |  | 1201.7 | 1239.1 |
| Moyen_N250_S4_0.25_Hiver | 62 | TIME_LIMIT |  | 376.41 | 371.64 | 1.27 | 391.03 |  | 1201.9 | 1259.1 |

## Appendix B: lower bounds in % of J

The Components column is empty because no instance has several components. `None` under Arcs eliminated means no valid start was available.

| Instance | J | LP % | Root with cuts % | Regional % | Components % | Final bound % | Directed cuts | Feeder cuts | Arcs eliminated |
|---|---|---|---|---|---|---|---|---|---|
| Petit_N60_S1_0.15_Ete | 76.31 | 71.43 | 93.42 | 100.00 |  | 100.00 | 41 | 1 | 10 |
| Petit_N60_S2_0.15_Ete | 91.19 | 87.65 | 100.00 | 100.00 |  | 100.00 | 34 | 1 | 158 |
| Petit_N60_S3_0.15_Ete | 70.51 | 89.04 | 100.00 | 100.00 |  | 100.00 | 14 | 0 | 210 |
| Petit_N60_S1_0.15_Hiver | 69.60 | 82.52 | 95.50 | 100.00 |  | 100.00 | 63 | 6 | 5 |
| Petit_N60_S2_0.15_Hiver | 95.79 | 72.91 | 92.61 | 100.00 |  | 100.00 | 52 | 7 | 33 |
| Petit_N60_S3_0.15_Hiver | 100.29 | 86.69 | 100.00 | 100.00 |  | 100.00 | 46 | 1 | 181 |
| Petit_N75_S1_0.15_Hiver | 72.52 | 86.63 | 94.06 | 100.00 |  | 100.00 | 89 | 18 | 19 |
| Petit_N75_S2_0.15_Hiver | 97.01 | 73.04 | 94.21 | 100.00 |  | 100.00 | 63 | 3 | 27 |
| Petit_N75_S3_0.15_Hiver | 102.67 | 86.41 | 100.00 | 100.00 |  | 100.00 | 61 | 8 | 168 |
| Petit_N60_S1_0.20_Ete | 68.72 | 90.80 | 100.00 | 100.00 |  | 100.00 | 30 | 0 | 131 |
| Petit_N60_S1_0.20_Hiver | 73.62 | 89.41 | 97.22 | 100.00 |  | 100.00 | 31 | 15 | 119 |
| Petit_N60_S2_0.20_Ete | 88.13 | 85.73 | 98.43 | 100.00 |  | 100.00 | 38 | 1 | 137 |
| Petit_N60_S2_0.20_Hiver | 101.42 | 83.23 | 99.12 | 100.00 |  | 100.00 | 66 | 2 | 187 |
| Petit_N60_S3_0.20_Ete | 138.84 | 83.64 | 99.84 | 100.00 |  | 100.00 | 51 | 13 | 167 |
| Petit_N60_S3_0.20_Hiver | 128.27 | 73.42 | 98.06 | 100.00 |  | 100.00 | 55 | 33 | 94 |
| Petit_N75_S1_0.15_Ete | 73.62 | 78.68 | 98.57 | 99.99 |  | 100.00 | 152 | 0 | 111 |
| Petit_N75_S2_0.15_Ete | 123.33 | 78.85 | 96.82 | 100.00 |  | 100.00 | 92 | 1 | 69 |
| Petit_N75_S3_0.15_Ete | 120.48 | 83.34 | 97.91 | 100.00 |  | 100.00 | 50 | 9 | 120 |
| Petit_N90_S1_0.15_Ete | 78.07 | 87.32 | 100.00 | 100.00 |  | 100.00 | 138 | 0 | 273 |
| Petit_N90_S1_0.15_Hiver | 73.18 | 79.04 | 97.52 | 100.00 |  | 100.00 | 93 | 16 | 108 |
| Petit_N90_S2_0.15_Ete | 132.94 | 82.14 | 96.74 | 100.00 |  | 100.00 | 77 | 20 | 5 |
| Petit_N90_S2_0.15_Hiver | 97.20 | 89.25 | 97.17 | 100.00 |  | 100.00 | 59 | 26 | 89 |
| Petit_N90_S3_0.15_Ete | 125.01 | 84.11 | 96.11 | 100.00 |  | 100.00 | 129 | 7 | 74 |
| Petit_N90_S3_0.15_Hiver | 122.21 | 77.58 | 100.00 | 100.00 |  | 100.00 | 80 | 14 | 262 |
| Petit_N60_S1_0.25_Hiver | 85.22 | 74.13 | 94.06 | 100.00 |  | 100.00 | 73 | 10 | 6 |
| Petit_N60_S2_0.25_Hiver | 136.67 | 88.27 | 95.21 | 100.00 |  | 100.00 | 35 | 15 | 20 |
| Petit_N60_S3_0.25_Hiver | 152.14 | 89.30 | 99.61 | 100.00 |  | 100.00 | 27 | 21 | 167 |
| Petit_N75_S1_0.20_Hiver | 89.11 | 88.59 | 91.58 | 95.64 |  | 100.00 | 38 | 14 | None |
| Petit_N75_S2_0.20_Hiver | 127.53 | 85.49 | 96.14 | 100.00 |  | 100.00 | 57 | 23 | 40 |
| Petit_N75_S3_0.20_Hiver | 149.12 | 84.69 | 97.75 | 100.00 |  | 100.00 | 63 | 21 | 51 |
| Petit_N60_S1_0.25_Ete | 91.94 | 82.53 | 95.87 | 100.00 |  | 100.00 | 47 | 1 | 30 |
| Petit_N60_S2_0.25_Ete | 108.65 | 90.83 | 99.57 | 100.00 |  | 100.00 | 46 | 1 | 94 |
| Petit_N60_S3_0.25_Ete | 136.88 | 89.61 | 100.00 | 100.00 |  | 100.00 | 37 | 17 | 174 |
| Petit_N75_S1_0.20_Ete | 80.07 | 79.69 | 96.77 | 100.00 |  | 100.00 | 94 | 0 | 41 |
| Petit_N75_S2_0.20_Ete | 106.22 | 84.70 | 100.00 | 100.00 |  | 100.00 | 71 | 6 | 156 |
| Petit_N75_S3_0.20_Ete | 190.23 | 86.33 | 92.47 | 100.00 |  | 100.00 | 52 | 19 | 3 |
| Petit_N75_S1_0.25_Ete | 106.31 | 86.71 | 94.77 | 97.63 |  | 100.00 | 92 | 6 | 9 |
| Petit_N75_S2_0.25_Ete | 114.70 | 89.13 | 97.69 | 99.99 |  | 100.00 | 56 | 1 | 106 |
| Petit_N75_S3_0.25_Ete | 133.14 | 90.78 | 100.00 | 100.00 |  | 100.00 | 38 | 18 | 195 |
| Petit_N90_S1_0.20_Ete | 79.17 | 83.52 | 99.43 | 100.00 |  | 100.00 | 73 | 0 | 118 |
| Petit_N90_S1_0.20_Hiver | 90.71 | 81.17 | 92.63 | 98.24 |  | 100.00 | 55 | 21 | None |
| Petit_N90_S2_0.20_Ete | 96.82 | 85.46 | 98.21 | 100.00 |  | 100.00 | 77 | 1 | 166 |
| Petit_N90_S2_0.20_Hiver | 136.67 | 82.57 | 97.23 | 100.00 |  | 100.00 | 100 | 21 | 83 |
| Petit_N90_S3_0.20_Ete | 167.96 | 82.25 | 92.00 | 94.39 |  | 100.00 | 105 | 6 | 10 |
| Petit_N90_S3_0.20_Hiver | 158.40 | 80.43 | 98.10 | 100.00 |  | 100.00 | 92 | 36 | 127 |
| Petit_N75_S1_0.25_Hiver | 94.22 | 85.97 | 92.67 | 100.00 |  | 100.00 | 71 | 23 | 14 |
| Petit_N75_S2_0.25_Hiver | 126.41 | 95.82 | 99.11 | 100.00 |  | 100.00 | 60 | 24 | 160 |
| Petit_N75_S3_0.25_Hiver | 186.23 | 90.11 | 96.23 | 100.00 |  | 100.00 | 74 | 35 | 42 |
| Petit_N90_S1_0.25_Ete | 111.22 | 81.05 | 98.41 | 100.00 |  | 100.00 | 126 | 5 | 92 |
| Petit_N90_S1_0.25_Hiver | 101.50 | 87.61 | 94.38 | 96.47 |  | 100.00 | 92 | 27 | None |
| Petit_N90_S2_0.25_Ete | 144.72 | 93.97 | 98.32 | 100.00 |  | 100.00 | 44 | 15 | 96 |
| Petit_N90_S2_0.25_Hiver | 148.63 | 90.16 | 97.59 | 100.00 |  | 100.00 | 87 | 29 | 2 |
| Petit_N90_S3_0.25_Ete | 156.74 | 86.33 | 96.12 | 100.00 |  | 100.00 | 37 | 20 | 78 |
| Petit_N90_S3_0.25_Hiver | 180.09 | 85.14 | 95.62 | 100.00 |  | 100.00 | 60 | 46 | 7 |
| Moyen_N150_S2_0.15_Ete | 164.31 | 75.01 | 92.28 | 94.34 |  | 100.00 | 193 | 18 | 1 |
| Moyen_N150_S2_0.15_Hiver | 161.91 | 80.51 | 94.57 | 95.89 |  | 100.00 | 134 | 38 | 2 |
| Moyen_N150_S4_0.15_Ete | 198.96 | 84.56 | 97.14 | 100.00 |  | 100.00 | 131 | 34 | 10 |
| Moyen_N150_S4_0.15_Hiver | 186.52 | 82.44 | 98.92 | 100.00 |  | 100.00 | 112 | 51 | 349 |
| Moyen_N150_S6_0.15_Ete | 173.10 | 89.91 | 99.98 | 100.00 |  | 100.00 | 65 | 26 | 97 |
| Moyen_N150_S6_0.15_Hiver | 225.04 | 88.35 | 94.61 | 100.00 |  | 100.00 | 59 | 32 | 38 |
| Moyen_N150_S2_0.20_Ete | 193.82 | 81.71 | 95.39 | 96.11 |  | 100.00 | 175 | 22 | 20 |
| Moyen_N150_S2_0.20_Hiver | 185.03 | 79.20 | 93.69 | 95.19 |  | 100.00 | 215 | 46 | 1 |
| Moyen_N150_S4_0.20_Ete | 209.68 | 82.94 | 96.33 | 97.67 |  | 100.00 | 137 | 20 | 38 |
| Moyen_N150_S4_0.20_Hiver | 247.61 | 86.55 | 97.62 | 98.60 |  | 100.00 | 147 | 58 | 50 |
| Moyen_N150_S6_0.20_Ete | 293.47 | 84.04 | 94.76 | 100.00 |  | 100.00 | 70 | 22 | None |
| Moyen_N150_S6_0.20_Hiver | 260.47 | 91.87 | 99.69 | 100.00 |  | 100.00 | 92 | 49 | 352 |
| Moyen_N200_S2_0.15_Ete | 193.06 | 75.10 | 93.64 | 95.23 |  | 100.00 | 211 | 19 | 1 |
| Moyen_N200_S2_0.15_Hiver | 171.07 | 78.83 | 98.09 | 99.20 |  | 100.00 | 192 | 54 | 25 |
| Moyen_N200_S6_0.15_Ete | 249.49 | 83.52 | 99.89 | 100.00 |  | 100.00 | 179 | 27 | 388 |
| Moyen_N200_S6_0.15_Hiver | 263.13 | 83.09 | 99.45 | 100.00 |  | 100.00 | 121 | 61 | 464 |
| Moyen_N150_S2_0.25_Ete | 191.14 | 74.92 | 95.25 | 95.65 |  | 100.00 | 184 | 26 | 7 |
| Moyen_N150_S2_0.25_Hiver | 213.35 | 84.92 | 91.90 | 95.82 |  | 100.00 | 109 | 59 | None |
| Moyen_N150_S4_0.25_Ete | 273.61 | 82.98 | 96.09 | 97.11 |  | 100.00 | 203 | 42 | 10 |
| Moyen_N150_S4_0.25_Hiver | 272.49 | 91.60 | 97.41 | 98.75 |  | 100.00 | 64 | 60 | 37 |
| Moyen_N150_S6_0.25_Ete | 338.43 | 82.58 | 87.90 | 93.28 |  | 100.00 | 99 | 61 | 0 |
| Moyen_N250_S2_0.15_Ete | 196.41 | 77.56 | 97.52 | 97.69 |  | 100.00 | 413 | 18 | 0 |
| Moyen_N250_S2_0.15_Hiver | 234.54 | 82.41 | 94.65 | 96.00 |  | 98.91 | 365 | 72 | 0 |
| Moyen_N250_S4_0.15_Ete | 283.37 | 81.03 | 95.36 | 96.63 |  | 100.00 | 332 | 46 | 6 |
| Moyen_N250_S4_0.15_Hiver | 283.20 | 83.19 | 97.15 | 97.60 |  | 100.00 | 269 | 58 | 21 |
| Moyen_N250_S6_0.15_Ete | 365.69 | 75.58 | 93.75 | 94.84 |  | 100.00 | 254 | 73 | 0 |
| Moyen_N250_S6_0.15_Hiver | 287.96 | 79.47 | 97.67 | 98.21 |  | 100.00 | 218 | 79 | 42 |
| Moyen_N200_S2_0.20_Ete | 204.88 | 72.53 | 95.71 | 96.27 |  | 100.00 | 277 | 23 | 2 |
| Moyen_N200_S2_0.20_Hiver | 217.66 | 85.52 | 96.32 | 98.09 |  | 100.00 | 345 | 62 | 19 |
| Moyen_N200_S4_0.20_Ete | 301.68 | 79.97 | 89.61 | 92.07 |  | 100.00 | 154 | 43 | 0 |
| Moyen_N200_S4_0.20_Hiver | 334.00 | 88.60 | 96.92 | 99.70 |  | 100.00 | 164 | 85 | 0 |
| Moyen_N200_S6_0.20_Ete | 316.02 | 82.70 | 93.95 | 94.35 |  | 100.00 | 127 | 25 | 1 |
| Moyen_N200_S6_0.20_Hiver | 321.43 | 85.76 | 97.74 | 98.75 |  | 100.00 | 171 | 70 | 53 |
| Moyen_N200_S2_0.25_Ete | 217.84 | 84.95 | 95.61 | 96.92 |  | 100.00 | 233 | 34 | 4 |
| Moyen_N200_S2_0.25_Hiver | 236.65 | 86.96 | 95.33 | 95.95 |  | 100.00 | 165 | 79 | None |
| Moyen_N200_S4_0.25_Ete | 407.23 | 83.18 | 86.85 | 92.44 |  | 100.00 | 118 | 63 | 0 |
| Moyen_N200_S6_0.25_Ete | 382.92 | 84.86 | 94.04 | 96.21 |  | 100.00 | 145 | 59 | 0 |
| Moyen_N200_S6_0.25_Hiver | 367.89 | 87.26 | 96.11 | 97.01 |  | 100.00 | 129 | 102 | 8 |
| Moyen_N250_S2_0.20_Ete | 220.77 | 77.49 | 95.88 | 96.58 |  | 100.00 | 274 | 30 | 10 |
| Moyen_N250_S2_0.20_Hiver | 243.25 | 82.43 | 94.33 | 95.34 |  | 98.15 | 415 | 67 | None |
| Moyen_N250_S4_0.20_Ete | 315.92 | 80.80 | 97.55 | 98.35 |  | 100.00 | 353 | 65 | 45 |
| Moyen_N250_S4_0.20_Hiver | 336.92 | 85.16 | 96.48 | 97.22 |  | 100.00 | 275 | 102 | 3 |
| Moyen_N250_S6_0.20_Ete | 387.37 | 84.86 | 93.58 | 94.39 |  | 100.00 | 309 | 85 | 0 |
| Moyen_N250_S6_0.20_Hiver | 364.87 | 84.57 | 96.26 | 99.27 |  | 100.00 | 247 | 100 | 0 |
| Moyen_N250_S2_0.25_Ete | 249.80 | 75.74 | 93.08 | 93.76 |  | 96.09 | 435 | 31 | 0 |
| Moyen_N250_S2_0.25_Hiver | 298.54 | 85.31 | 95.96 | 96.92 |  | 100.00 | 339 | 93 | None |
| Moyen_N250_S4_0.25_Ete | 363.24 | 82.01 | 94.14 | 95.28 |  | 97.84 | 408 | 53 | 0 |
| Moyen_N250_S4_0.25_Hiver | 376.41 | 86.55 | 94.00 | 95.58 |  | 98.73 | 237 | 119 | 0 |
