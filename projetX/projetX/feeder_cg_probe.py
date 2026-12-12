"""Prototype of Experiment 9: feeder column generation (set-partitioning master + exact MILP pricing per source), Farley lower bound.

usage: python feeder_cg_probe.py <instance stem> [time budget s] [pricing time s]
Run from projetX/projetX.
"""
import json, math, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import gurobipy as gp
from gurobipy import GRB
import networkx as nx
import compact_milp as C
from run_compact_campaign import quiet_load, VERIFIED, RUNS, safe

stem = sys.argv[1]
budget = float(sys.argv[2]) if len(sys.argv) > 2 else 600.0
price_time = float(sys.argv[3]) if len(sys.argv) > 3 else 30.0
env = gp.Env(empty=True); env.setParam('OutputFlag', 0); env.start()
graph = quiet_load(VERIFIED / f"{stem}.json")
core = C.make_core(graph, reduce=True, env=env)
R, T, D, lim = core.R, set(core.T), core.D, core.lim
W = [v for v in core.G if v not in T and v not in R]
t0 = time.time()

# ---------------------------------------------------------------- pricing models, one per source
dist = {}
for r in R:
    H = core.G.copy(); H.remove_nodes_from(set(R) - {r})
    dist[r] = nx.single_source_dijkstra_path_length(H, r, cutoff=lim[r]['l_max_depart'], weight='weight')
pricing = {}
for r in R:
    L, P = lim[r]['l_max_depart'], lim[r]['p_max_depart']
    arcs = [a for a in core.arcs if (a[0] == r or a[0] not in R) and a[0] in dist[r] and a[1] in dist[r]
            and dist[r][a[0]] + core.ell[a] <= L + 1e-9]
    nodes = {a[1] for a in arcs}
    m = gp.Model(env=env)
    m.Params.Threads = 8; m.Params.MIPGap = 1e-4; m.Params.PoolSolutions = 30
    x = m.addVars(arcs, vtype=GRB.BINARY)
    g = m.addVars(arcs, lb=0.0, ub=[L - dist[r][a[0]] for a in arcs])
    p = m.addVars(arcs, lb=[-(P if a[0] == r else core.Pm[a]) for a in arcs], ub=[(P if a[0] == r else core.Pp[a]) for a in arcs])
    inn = {v: [] for v in nodes}; out = {v: [] for v in nodes | {r}}
    for a in arcs:
        out[a[0]].append(a); inn[a[1]].append(a)
        m.addConstr(g[a] >= core.Lo[a] * x[a] if core.Lo[a] <= L else g[a] >= core.ell[a] * x[a])
        m.addConstr(g[a] <= (L - dist[r][a[0]]) * x[a])
        m.addConstr(p[a] <= (P if a[0] == r else core.Pp[a]) * x[a])
        m.addConstr(p[a] >= -(P if a[0] == r else core.Pm[a]) * x[a])
    y = {}
    for v in nodes:
        y[v] = gp.quicksum(x[a] for a in inn[v])
        m.addConstr(y[v] <= 1)
        m.addConstr(gp.quicksum(g[a] for a in inn[v]) - gp.quicksum(g[a] for a in out.get(v, [])) == gp.quicksum(core.ell[a] * x[a] for a in inn[v]))
        m.addConstr(gp.quicksum(p[a] for a in inn[v]) - gp.quicksum(p[a] for a in out.get(v, [])) == D.get(v, 0.0) * y[v])
        for a in out.get(v, []):
            rev = (a[1], a[0])
            m.addConstr(x[a] + (x[rev] if rev in x else 0.0) <= y[v])
        if v not in T:
            m.addConstr(gp.quicksum(x[a] for a in out.get(v, [])) >= y[v])
    m.addConstr(gp.quicksum(x[a] for a in out[r]) == 1)
    m.update()
    pricing[r] = dict(m=m, x=x, y=y, arcs=arcs, nodes=nodes)
print(f"{stem}: {len(T)} loads, {len(R)} sources, pricing arcs {[len(pricing[r]['arcs']) for r in R]}, built {time.time()-t0:.1f}s", flush=True)

# ---------------------------------------------------------------- master
M = gp.Model(env=env); M.Params.Method = 2 if len(T) > 150 else -1
row_t = {t: M.addConstr(gp.LinExpr() == 1, name=f"t{t}") for t in T}
row_w = {w: M.addConstr(gp.LinExpr() <= 1) for w in W}
row_n = {r: M.addConstr(gp.LinExpr() <= lim[r]['n_departs_max']) for r in R}
row_cu = {r: M.addConstr(gp.LinExpr() <= lim[r]['capacity']) for r in R}
row_cl = {r: M.addConstr(gp.LinExpr() >= -lim[r]['capacity']) for r in R}
M.update()
for t in T:
    M.addVar(obj=1000.0, column=gp.Column([1.0], [row_t[t]]))
cols, seen = [], set()


def add_col(r, arcs):
    nodes = frozenset(a[1] for a in arcs)
    key = (r, nodes)
    if key in seen:
        return False
    seen.add(key)
    length = sum(core.ell[a] for a in arcs)
    loads = [v for v in nodes if v in T]; power = sum(D[t] for t in loads)
    rows = [row_t[t] for t in loads] + [row_w[w] for w in nodes if w in row_w] + [row_n[r], row_cu[r], row_cl[r]]
    coef = [1.0] * len(loads) + [1.0] * sum(w in row_w for w in nodes) + [1.0, power, power]
    M.addVar(obj=length, column=gp.Column(coef, rows))
    cols.append(dict(r=r, arcs=list(arcs), length=length))
    return True


def feeders_of(arcs_used):
    succ = {}
    for i, j in arcs_used:
        succ.setdefault(i, []).append(j)
    for r in R:
        for h in succ.get(r, []):
            arcs, stack = [(r, h)], [h]
            while stack:
                u = stack.pop()
                for v in succ.get(u, []):
                    arcs.append((u, v)); stack.append(v)
            yield r, arcs



# one shortest-path feeder per (source, reachable load) so that the master never needs artificial columns
for r in R:
    H = core.G.copy(); H.remove_nodes_from(set(R) - {r})
    paths = nx.single_source_dijkstra_path(H, r, cutoff=lim[r]['l_max_depart'], weight='weight')
    for t in T:
        if t in paths and abs(D[t]) <= lim[r]['p_max_depart']:
            path = paths[t]
            arcs = list(zip(path, path[1:]))
            if all(a in core.ell for a in arcs):
                add_col(r, arcs)
print(f"columns after single-load feeders: {len(cols)}", flush=True)

start_ub = None
rundir = RUNS / safe(stem)
for f in sorted(rundir.glob("arm_*.json")) if rundir.exists() else []:
    arm = json.loads(f.read_text(encoding="utf-8"))
    if arm.get('arcs_used'):
        used = [tuple(a) for a in arm['arcs_used']]
        start_ub = min(start_ub or math.inf, sum(core.ell[a] for a in used) + core.const)
        for r, arcs in feeders_of(used):
            add_col(r, arcs)
print(f"initial columns {len(cols)} from Experiment 8 networks, UB {start_ub}", flush=True)

best_lb, it, alpha, center = -math.inf, 0, 0.8, None
ART = 1000.0
exact_mode = False
history = []


def duals():
    return dict(pi={t: row_t[t].Pi for t in T}, mu={w: row_w[w].Pi for w in W}, sig={r: row_n[r].Pi for r in R},
                cu={r: row_cu[r].Pi for r in R}, cl={r: row_cl[r].Pi for r in R})


def mix(a, b, w):
    return {k: {i: w * a[k][i] + (1 - w) * b[k][i] for i in a[k]} for k in a}


def price(d, tl):
    """Pricing at duals d: (Lagrangian bound, columns added, all exact)."""
    value = sum(d['pi'].values()) + sum(d['mu'].values()) + sum(d['sig'][r] * lim[r]['n_departs_max'] + (d['cu'][r] - d['cl'][r]) * lim[r]['capacity'] for r in R)
    value += sum(min(0.0, ART - d['pi'][t]) for t in T)
    added, exact = 0, True
    for r in R:
        pr = pricing[r]; m, y = pr['m'], pr['y']
        cap = d['cu'][r] + d['cl'][r]
        m.setObjective(gp.quicksum(core.ell[a] * pr['x'][a] for a in pr['arcs'])
                       - gp.quicksum((d['pi'][v] + cap * D[v]) * y[v] for v in pr['nodes'] if v in T)
                       - gp.quicksum(d['mu'][v] * y[v] for v in pr['nodes'] if v in d['mu']) - d['sig'][r], GRB.MINIMIZE)
        m.Params.TimeLimit = tl
        m.optimize()
        exact &= m.Status == GRB.OPTIMAL
        value += lim[r]['n_departs_max'] * min(0.0, m.ObjBound)
        for k in range(m.SolCount):
            m.Params.SolutionNumber = k
            if m.PoolObjVal < -1e-6:
                added += add_col(r, [a for a in pr['arcs'] if pr['x'][a].Xn > 0.5])
    return value, added, exact


while time.time() - t0 < budget:
    it += 1
    M.optimize()
    z = M.ObjVal
    d = duals()
    sep = mix(center, d, alpha) if center is not None and alpha > 0 else d
    lb, added, exact = price(sep, 30.0 if exact_mode else 3.0)
    if added == 0 and sep is not d:          # mispricing: retry at the master duals
        lb2, added, exact = price(d, 30.0 if exact_mode else 3.0)
        if lb2 > lb:
            lb, sep = lb2, d
        alpha = max(0.0, alpha - 0.2)
    if lb > best_lb:
        best_lb, center = lb, sep
    elif center is None:
        center = sep
    print(f"it {it:3d} t {time.time()-t0:6.1f}s  master LP {z + core.const:9.3f}  LB {lb + core.const:9.3f}  best LB {best_lb + core.const:9.3f}  cols {len(cols)} (+{added})  exact {exact}  alpha {alpha:.1f}", flush=True)
    history.append((round(time.time() - t0, 1), z + core.const, best_lb + core.const))
    if added == 0:
        if exact:
            break
        exact_mode = True
M.optimize()
print(f"FINAL master LP {M.ObjVal:.3f}, best LB {best_lb + core.const:.3f}, converged {added == 0 and exact}, columns {len(cols)}, time {time.time()-t0:.1f}s", flush=True)
for v in M.getVars():
    v.VType = GRB.BINARY
M.Params.TimeLimit = 120; M.Params.Threads = 8
M.optimize()
if M.SolCount:
    print(f"restricted master IP {M.ObjVal + core.const:.3f}, bound {M.ObjBound:.3f}, status {M.Status}", flush=True)
