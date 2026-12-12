# Experiment 9: branch-and-price on feeders

> **Status: running** (launched 14 November 2026, 16:46). Code: `feeder_cg.py` (method), `run_feeder_campaign.py` (runner). Log: `output/gurobi_campaigns/experiment_9/campaign.log`. Section 7 holds the probes that shaped the implementation. No campaign result yet.

## Question

Can an exact method that works feeder by feeder prove the optimum on **all 50 Moyen instances** and on **part of the 49 Grand instances** (75 to 176 loads), where the compact MILP of [Experiment 8](experiment_8_compact_milp_decomposition.md) stops at about 50 loads?

## Why a different approach

Experiment 8 shows where the compact MILP fails. All of these points are measured.

- **The bound fails, not the search.** On the 5 time limits, all 6 arms end at the same length, and an arm with no start is within 1% of it in about 3 s. The gaps left (1.1 to 3.9%) are all on the bound side.
- **The compact LP cannot see the feeder limits.** It knows the length and power beyond each arc, but it can split a load between fractional feeders whose limits are each respected on average. The root with cuts reaches only 93 to 95% of J on the time limits.
- **The model grows with the whole instance.** It has `3|A|` variables over the full graph, and every branching decision is global. A Grand instance has 3 to 4 times the arcs of a Moyen one.

Two facts point to another approach.

- **A feeder is small at every size.** It holds about 3 to 8 loads and stays within 50 km of its source ([scaling](../docs/scaling.md)). A Grand instance has more feeders, not bigger ones.
- **The feeder limits are what make the problem hard** (Experiments 2 and 5). A model that enforces them exactly on each feeder, even in its LP, removes the weakness above.

The method below is the classical answer to such structures in vehicle routing: **column generation over feeders, inside a branch-and-price**. It turns the proposal of `docs/scaling.md` into an exact method.

## Notation

As in Experiment 8: graph `G`, sources `R`, loads `T` with demand `D_t`, transit nodes `W`, and limits `L_r`, `P_r` per feeder and `C_r`, `n_r` per source. A *feeder* `f` of source `r` is a tree hanging from `r` by one edge, with length `c_f`, net power `P_f = Σ_{t ∈ f} D_t`, loads `T_f` and transit nodes `W_f`. It is *valid* if `c_f ≤ L_r` and `|P_f| ≤ P_r`. `F_r` is the set of valid feeders of `r`.

## 1. Master problem

One binary `λ_f` per valid feeder:

```text
min  Σ_f c_f λ_f
(1)  Σ_{f : t ∈ T_f} λ_f = 1                  t ∈ T          duals π_t   (free)
(2)  Σ_{f : w ∈ W_f} λ_f ≤ 1                  w ∈ W          duals μ_w ≤ 0
(3)  Σ_{f ∈ F_r} λ_f ≤ n_r                    r ∈ R          duals σ_r ≤ 0
(4)  −C_r ≤ Σ_{f ∈ F_r} P_f λ_f ≤ C_r         r ∈ R          duals β_r ≥ 0, α_r ≤ 0
     λ_f ∈ {0, 1}
```

**Theorem 6.** The integer solutions of (1)-(4) are exactly the networks accepted by `verify.py`, with the same cost.

*Proof.* Take the chosen feeders. Each load lies in exactly one of them (1), each transit node in at most one (2), and a feeder of `r` contains no other source by definition. So the feeders are node-disjoint trees and form a forest with one radial network per source. Each feeder respects its own limits by validity, and each source its count (3) and power (4). Conversely, the feeders of a valid network satisfy (1)-(4). ∎

## 2. Why its LP bound is stronger

**Theorem 7.** `z_MLP ≥ z_root`: the LP value of the master is at least the root value of the compact model of Experiment 8, with its directed cuts.

*Proof.* Each feeder `f`, oriented away from its source, gives a point `(x^f, g^f, p^f)` of the compact model. For a master LP solution `λ`, set `z = Σ_f λ_f (x^f, g^f, p^f)`. The compact rows (1)-(5) of Experiment 8 are linear and hold column by column, with right-hand sides that add up exactly through (1)-(4) above. The same is true of the 2-cycle rows, the transit leaf rows and the directed cuts. For a directed cut `x(δ⁻(S)) ≥ 1` with a load `t ∈ S`, each feeder containing `t` enters `S`, and these feeders have total weight 1. So `z` is feasible for the compact LP with cuts, at the same cost. ∎

The inequality is usually strict, because the master only mixes feeders that respect their limits **individually**. The compact LP mixes fractional parts of feeders. This is the gain that section 7 measures.

## 3. Pricing: one small problem per source

Given duals, the reduced cost of a feeder `f` of `r` is

```text
rc_f = c_f − Σ_{t ∈ T_f} (π_t + (α_r + β_r) D_t) − Σ_{w ∈ W_f} μ_w − σ_r
```

Finding the most negative one is a **rooted prize-collecting Steiner tree with a length budget and a power window**. Each load carries a prize, each transit node a penalty `−μ_w ≥ 0`, and each edge its length. It is NP-hard, but it is small:

- it lives in the 50 km ball of `r`, which does not grow with the instance;
- a good feeder has about 3 to 8 loads.

**Model.** The first prototype used the compact model restricted to one feeder, with `x(δ⁺(r)) = 1` and optional loads, and it was too slow (section 7). The campaign version uses the **directed cut formulation** for prize-collecting Steiner trees, `y_v ≤ x(δ⁻(S))` for `r ∉ S ∋ v`, separated by max-flow as in Experiment 8. Its LP is known to be much stronger than flow models for this problem (Ljubić et al., 2006), with the length and power limits as two knapsack rows.

**Speed-ups, all exact:**

- Only loads with a positive prize and nodes on a path to them within `L_r` are kept.
- A feeder of `r` cannot use a node at distance `d_r(v) > L_r`.
- Sources are priced in parallel, one thread each.
- A heuristic pricing step runs first: a 3 s MILP, plus local moves on the pool feeders. The exact pricing runs only when the heuristic finds nothing.

**Theorem 8 (bound at every iteration).** For any duals with the signs above, let `rc*_r` be a lower bound on the minimum reduced cost of source `r`, for example the solver bound of a pricing MILP stopped early. Then

```text
J* ≥ LB(π, μ, σ, α, β) = Σ_t π_t + Σ_w μ_w + Σ_r (n_r σ_r + C_r α_r − C_r β_r) + Σ_r n_r min(0, rc*_r)
```

*Proof.* Weak Lagrangian duality on rows (1)-(4): for a feasible `λ`, `Σ c_f λ_f = dual objective + Σ_f rc_f λ_f`, and source `r` uses at most `n_r` feeders, each of reduced cost at least `rc*_r`. ∎

So the method gives a **valid bound before convergence**, even with smoothed duals and with pricing stopped early. The time limit is never wasted.

**Stabilization.** A set-partitioning master is highly degenerate: its duals jump, and its value can stay flat for many iterations. The prototype uses Wentges smoothing. It prices at `α π_center + (1 − α) π_master`, where the center is the dual point with the best bound, and lowers `α` when the smoothed point finds no column.

## 4. From the bound to the optimum

Once the column generation converges at `z_MLP` with an upper bound `UB` from any network:

| Step | What it does | Why it is exact |
|---|---|---|
| a. Price-and-branch | Solves the master as an integer problem on the generated columns | Gives a valid network, so `UB` |
| b. Gap test | Stops if `UB − LB < δ` | Rule S1 of Experiment 8 |
| c. Reduced-cost fixing | Removes every edge whose best feeder has reduced cost above `UB − z_MLP` | Theorem 9 |
| d. Column enumeration | Lists every feeder with `rc_f ≤ UB − z_MLP`, then solves the master integer problem on them alone | Theorem 9 |
| e. Branching, if d is too large | Branches on arc variables `Σ_{f ∋ a} λ_f ∈ {0, 1}`. This only forbids or forces an arc in the pricing | Standard branch-and-price |

**Theorem 9 (reduced-cost enumeration).** Let `π` be optimal duals of the converged master LP, so `rc_f ≥ 0` for every valid feeder. Any network of cost below `UB` uses only feeders with `rc_f < UB − z_MLP`.

*Proof.* For a feasible `λ`, `Σ c_f λ_f = z_MLP + Σ_f rc_f λ_f + (slack terms ≥ 0)`. If a chosen feeder had `rc_f ≥ UB − z_MLP`, the cost would be at least `UB`. ∎

This is the method of Baldacci, Christofides and Mingozzi (2008) for capacitated vehicle routing. It works when `UB − z_MLP` is small, which is exactly what Theorem 7 and section 7 promise. The enumeration uses the pricing model with an objective cutoff (Gurobi solution pool, `PoolSearchMode = 2`).

## 5. Why it scales

| Cost per iteration | Compact MILP (Exp. 8) | Branch-and-price |
|---|---|---|
| Size of a subproblem | Whole instance, `3|A|` variables | One 50 km ball, independent of the instance |
| Number of subproblems | 1 | One per source, in parallel |
| Master | None | An LP with one row per node, cheap even with thousands of columns |
| Where feeder limits live | Aggregated per arc, weak LP | Exact per column |

On Grand, the number of sources (3 to 9) and of feeders grows, but each pricing stays the size of a Moyen ball. The risk moves to the pricing on balls holding many loads, which is the case of 2-source instances (section 7).

## 6. Protocol (proposed)

As implemented in `run_feeder_campaign.py`:

| Step | Action |
|---|---|
| 1 | Load, screen with the necessary conditions, reduce as in Experiment 8 (`make_core`) |
| 2 | Compact MILP of Experiment 8 for 60 s on 12 threads. Its network gives the first columns and the upper bound. It uses no Experiment 8 result |
| 3 | Add one shortest-path feeder per source and reachable load |
| 4 | Root column generation: smoothed duals, a heuristic pricing (2 s, 10 solutions) then an exact one (up to 120 s) per source in parallel. The bound of Theorem 8 is recorded at each iteration. Stops early if `UB − LB < 0.995 δ` |
| 5 | If the root converges with exact pricing: enumeration of Theorem 9 (at most 20,000 feeders per source), then the master IP on all columns. A complete enumeration with an optimal IP proves the optimum |
| 6 | Otherwise: best-first branching on edges until the limit, with a restricted master IP every 25 nodes |
| 7 | `verify.py` on the original graph. The final bound is the best of the branch-and-price bound and the bound of the compact start |

If the compact start already proves the optimum in step 2, the instance is recorded as proven by it. The root column generation then still runs for up to 120 s, only to measure its bound.

**Instances.** All 50 Moyen first, including the 2 not reached in Experiment 8, then the 49 Grand by increasing load count. 1,800 s and 12 threads per instance. The campaign stops after 5 time limits within Grand. A Moyen time limit does not stop it, since the question is whether all Moyen fall.

**Validation before the campaign** (`validate`, 600 s per instance). On 8 instances with an optimum proven in Experiment 8 (5 Petit, 3 Moyen, including `Moyen_N200_S4_0.25_Ete`, whose compact root is the weakest at 86.85%), the branch-and-price **alone** must prove the same optimum. A proof by the compact start does not count. No bound of any iteration may exceed the optimum. Any failure blocks the campaign.

**During the campaign.** Every result is checked against Experiment 8: a different optimum, a bound above an Experiment 8 network, or an optimum below an Experiment 8 bound stops the campaign with `CONFLICT`.

**Measures.** Per instance: `z_MLP / J*` against the compact root of Experiment 8, number of iterations and columns, share of pricing time, number of exact pricings not proven, enumerated columns, branch nodes, and the time of each phase. Per class: proven, certified gap, time.

**Success criteria, fixed in advance.** All 50 Moyen proven, a certified gap under 1% on at least half of the Grand instances reached, and at least 10 Grand instances proven.

## 7. Prototype (measured, not campaign results)

`feeder_cg_probe.py`: column generation with the compact pricing of section 3, Wentges smoothing (`α = 0.8` at the start), a 3 s heuristic pricing then a 30 s exact pricing, 8 threads per pricing, sources priced one after another. Initial columns come from the Experiment 8 networks and the shortest-path feeders. Bounds are in % of J, the optimum or the best known length.

**First prototype, pricing by the compact model (big-M) of one feeder.**

| Instance | Loads, sources | Result | Bound in % of J | Compact model (Exp. 8) |
|---|---|---|---|---|
| Moyen_N150_S6_0.25_Ete | 38, 6 | Converged in 117 s, 198 columns | **98.79** (334.35 for J* = 338.43) | Root 87.90, regional 93.28 |
| Moyen_N250_S2_0.15_Hiver | 38, 2 | Not converged at 643 s, no pricing proven | No useful bound | Gap 1.09% at 1,200 s |
| Moyen_N250_S2_0.25_Ete | 62, 2 | Not converged at 544 s, no pricing proven | No useful bound | Gap 3.91% at 1,200 s |
| Grand_N500_S6_0.15_Ete | 76, 6 | Not converged at 607 s, master LP at 457.5 | No useful bound | Not run |
| Grand_N500_S3_0.15_Ete | 76, 3 | Not converged at 658 s, master still uses artificial columns | No useful bound | Not run |

Two lessons came out of it. **The master bound is as strong as expected when the pricing is exact.** On the one instance where pricing converged, the gap left drops from 12.1% (compact root) to 1.2%. **The pricing model decides everything.** The big-M model is not proven in 30 s on balls of 1,400 arcs or more, and without a good starting network the master needs artificial columns for a long time.

**Campaign version** (`feeder_cg.py`): directed-cut pricing with lazy connectivity cuts, a length row per node (`Σ ℓ x ≥ d_r(v) y_v`), parallel pricing over the sources, a 60 s compact MILP start for the first columns, and the enumeration of Theorem 9.

| Test | Result |
|---|---|
| One pricing with all prizes at 30 km, Petit_N60 ball (325 arcs) | Proven in 0.8 s |
| Same, Grand_N500_S6_0.15_Ete ball (1,604 arcs, 52 loads) | Proven in 4.8 s |
| Same, Moyen_N250_S2_0.15_Hiver ball (1,442 arcs, 38 loads) | Not proven in 60 s, bound −269 against −171 found |
| Moyen_N150_S6_0.25_Ete, branching only | 7 nodes in 400 s, gap still 1.0% |
| Moyen_N150_S6_0.25_Ete, enumeration | Root converged, 5,220 feeders within 4.08 km of reduced cost, search complete, IP 0.2 s: **optimum 338.4263 proven in 244 s**, accepted by `verify.py` |
| Petit_N75_S1_0.20_Hiver, enumeration | Root bound 88.46 (99.26% of J*), 119 feeders listed, optimum 89.1146 proven in 98 s |

So enumeration is the closing step, and branching is only a fallback. Pricing on the large balls of the 2-source instances remains the main risk.

## Risks and fallbacks

| Risk | Sign | Fallback |
|---|---|---|
| Pricing too slow on large balls, as on 2-source instances | Exact pricing not proven in 30 s | Directed cut pricing model. Split the ball by the first edge of the feeder, giving one pricing per neighbour of the source, all in parallel. ng-style relaxations that keep the bound valid |
| Tailing off of the column generation | Bound flat over many iterations | Stronger smoothing, and stopping with the bound of Theorem 8, which stays valid |
| Too many columns to enumerate | More than 50,000 feeders with `rc_f ≤ UB − z_MLP` | Branching on arcs |
| Master integer problem hard on Grand | Price-and-branch stuck | Use the compact MILP on the reduced arc set, as a local search, for the upper bound only |
| Model gap of `verify.py` | Per-line power and P×L not checked | Unchanged from Experiment 8. Both limits can be added in the pricing alone, since they are per feeder, without touching the master |

## Limits of this plan

- The prototype was run on few instances, so the bound gain is shown, not measured over a class.
- The time per instance in the protocol is an estimate based on the prototype.
- Grand instances have no known optimum, so the bound can only be compared with the best network found.

## Reproduce

From `projetX/projetX`, with `PYTHONUTF8=1` and the project interpreter. An interrupted `run` resumes when launched again.

```text
python run_feeder_campaign.py validate --time-limit 600
python run_feeder_campaign.py run --time-limit 1800 --target 5
python run_feeder_campaign.py report
```

First prototype of section 7 (big-M pricing): `python feeder_cg_probe.py Moyen_N150_S6_0.25_Ete 420 30`.
