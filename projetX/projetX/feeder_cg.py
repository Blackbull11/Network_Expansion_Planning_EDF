"""
Branch-and-price on feeders (Experiment 9, experiments/experiment_9_feeder_branch_and_price.md).

Master: one column per valid feeder, rows = loads (= 1), transit nodes (<= 1), feeder count and power
window of each source, and the rows `sum of the columns using edge e >= 1` of the branching.
Pricing: one rooted prize-collecting Steiner tree per source, with the length and power limits of a
feeder, solved by a MILP with directed cuts y_v <= x(delta-(S)) added lazily.
Bound (Theorem 8): valid at every iteration, from any duals with the right signs and the solver bound
of each pricing, so a run stopped early still certifies its gap.

Contents:
  Pricer              the pricing MILP of one source
  Master              the restricted master LP and its integer version
  BranchAndPrice      column generation with smoothing, best-first branching on edges, upper bounds
"""
import heapq
import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import gurobipy as gp
from gurobipy import GRB
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order, maximum_flow

ART_COST = 100.0          # km, cost of an artificial column (kept in the bound, never in a network)
RC_EPS = 1e-6
FLOW_SCALE = 1_000_000
ROOT_CUT_ROUNDS = 40
HEURISTIC_PRICING = 2.0   # s
EXACT_PRICING = 120.0     # s, cap of one exact pricing
POOL = 20                 # columns kept per pricing
IP_EVERY = 25             # branch nodes between two restricted master IPs
IP_TIME = 30.0


def edge(a) -> tuple:
    return (a[0], a[1]) if a[0] <= a[1] else (a[1], a[0])


# ------------------------------------------------------------------------------ pricing

class Pricer:
    """Best feeders of one source for given duals: a rooted prize-collecting Steiner tree with a length budget and a power window."""

    def __init__(self, core, r, env, threads: int):
        self.core, self.r = core, r
        lim = core.lim[r]
        self.L, self.P = lim['l_max_depart'], lim['p_max_depart']
        H = core.G.copy()
        H.remove_nodes_from(set(core.R) - {r})
        self.dist = nx.single_source_dijkstra_path_length(H, r, cutoff=self.L, weight='weight')
        d = self.dist
        self.arcs = [a for a in core.arcs if a[0] in d and a[1] in d and (a[0] == r or a[0] not in core.R)
                     and d[a[0]] + core.ell[a] <= self.L + 1e-9]
        self.nodes = sorted({a[1] for a in self.arcs})
        self.loads = [v for v in self.nodes if v in core.D]
        T = set(core.T)
        m = gp.Model(env=env)
        m.Params.OutputFlag = 0
        m.Params.Threads = threads
        m.Params.LazyConstraints = 1
        m.Params.PreCrush = 1
        m.Params.MIPGap = 0.0
        m.Params.MIPGapAbs = 1e-6
        m.Params.IntFeasTol = 1e-7
        m.Params.PoolSolutions = POOL
        self.x = m.addVars(self.arcs, vtype=GRB.BINARY)
        self.y = m.addVars(self.nodes, vtype=GRB.BINARY)
        self.inn = {v: [] for v in self.nodes}
        self.out = {v: [] for v in self.nodes + [r]}
        for a in self.arcs:
            self.out[a[0]].append(a)
            self.inn[a[1]].append(a)
        for v in self.nodes:
            m.addConstr(gp.quicksum(self.x[a] for a in self.inn[v]) == self.y[v])
            if v not in T:
                m.addConstr(gp.quicksum(self.x[a] for a in self.out[v]) >= self.y[v])    # no transit leaf: never better
            for a in self.out[v]:
                rev = (a[1], a[0])
                m.addConstr(self.x[a] + (self.x[rev] if rev in self.x else 0.0) <= self.y[v])
        m.addConstr(gp.quicksum(self.x[a] for a in self.out[r]) == 1)
        m.addConstr(gp.quicksum(core.ell[a] * self.x[a] for a in self.arcs) <= self.L)
        length = gp.quicksum(core.ell[a] * self.x[a] for a in self.arcs)
        for v in self.nodes:                    # a feeder is at least as long as the path to any of its nodes
            m.addConstr(length >= self.dist[v] * self.y[v])
        power = gp.quicksum(core.D[t] * self.y[t] for t in self.loads)
        m.addConstr(power <= self.P)
        m.addConstr(power >= -self.P)
        m.update()
        self.m = m
        self.xl = [self.x[a] for a in self.arcs]
        self.yl = [self.y[v] for v in self.nodes]
        self.index = {v: i for i, v in enumerate([r] + self.nodes)}
        self.pending = []
        self.kept = set()
        self.forbidden = set()
        self.root_rounds = 0

    # -- cuts
    def _cut(self, S, v):
        S = set(S)
        entering = [a for a in self.arcs if a[1] in S and a[0] not in S]
        return gp.quicksum(self.x[a] for a in entering) >= self.y[v], (frozenset(S), v)

    def _callback(self, model, where):
        if where == GRB.Callback.MIPSOL:
            xv = model.cbGetSolution(self.xl)
            yv = model.cbGetSolution(self.yl)
            succ = {}
            for a, val in zip(self.arcs, xv):
                if val > 0.5:
                    succ.setdefault(a[0], []).append(a[1])
            reach, stack = {self.r}, [self.r]
            while stack:
                u = stack.pop()
                for w in succ.get(u, []):
                    if w not in reach:
                        reach.add(w)
                        stack.append(w)
            lost = [v for v, val in zip(self.nodes, yv) if val > 0.5 and v not in reach]
            if lost:
                S = frozenset(lost)
                for v in lost[:8]:
                    expr, key = self._cut(S, v)
                    model.cbLazy(expr)
                    self.pending.append(key)
        elif where == GRB.Callback.MIPNODE and self.root_rounds < ROOT_CUT_ROUNDS:
            if model.cbGet(GRB.Callback.MIPNODE_STATUS) != GRB.OPTIMAL or model.cbGet(GRB.Callback.MIPNODE_NODCNT) > 0:
                return
            self.root_rounds += 1
            xv = np.array(model.cbGetNodeRel(self.xl))
            yv = np.array(model.cbGetNodeRel(self.yl))
            for S, v in self._separate(xv, yv):
                expr, key = self._cut(S, v)
                model.cbCut(expr)
                self.pending.append(key)

    def _separate(self, xv, yv, k: int = 12):
        """Violated directed cuts at a fractional point: max-flow from the source to the k nodes of largest y."""
        n = len(self.index)
        tail = np.array([self.index[a[0]] for a in self.arcs])
        head = np.array([self.index[a[1]] for a in self.arcs])
        cap = np.rint(np.clip(xv, 0, None) * FLOW_SCALE).astype(np.int32)
        keep = cap > 0
        Cm = csr_matrix((cap[keep], (tail[keep], head[keep])), shape=(n, n), dtype=np.int32)
        Cm.sum_duplicates()
        found = []
        order = np.argsort(-yv)[:k]
        for i in order:
            if yv[i] < 0.05:
                break
            v = self.nodes[i]
            flow = maximum_flow(Cm, 0, self.index[v])
            if flow.flow_value >= FLOW_SCALE * (yv[i] - 1e-3):
                continue
            residual = (Cm - flow.flow).tocsr()
            residual.data = (residual.data > 0).astype(np.int32)
            residual.eliminate_zeros()
            front = set(breadth_first_order(residual, 0, directed=True, return_predecessors=False).tolist())
            names = [self.r] + self.nodes
            S = {names[j] for j in range(n) if j not in front}
            if v in S:
                found.append((S, v))
        return found

    def _flush(self):
        """Keeps the cuts found by the callbacks as model rows, so the next solves start from them."""
        for S, v in self.pending:
            if (S, v) in self.kept:
                continue
            self.kept.add((S, v))
            expr, _ = self._cut(S, v)
            self.m.addConstr(expr)
        self.pending = []

    # -- solve
    def set_forbidden(self, edges: set):
        for a in self.arcs:
            self.x[a].UB = 0.0 if edge(a) in edges else 1.0
        self.forbidden = set(edges)

    def price(self, prize: dict, penalty: dict, const: float, edge_prize: dict, time_limit: float, heuristic: bool = False) -> dict:
        """{bound, exact, columns: [(arcs, rc)]}: feeders of negative reduced cost, and a lower bound on the minimum."""
        m = self.m
        obj = gp.quicksum(self.core.ell[a] * self.x[a] for a in self.arcs)
        obj -= gp.quicksum(prize[t] * self.y[t] for t in self.loads if prize.get(t, 0.0) != 0.0)
        obj += gp.quicksum(penalty[w] * self.y[w] for w in self.nodes if penalty.get(w, 0.0) != 0.0)
        if edge_prize:
            obj -= gp.quicksum(edge_prize.get(edge(a), 0.0) * self.x[a] for a in self.arcs if edge(a) in edge_prize)
        m.setObjective(obj - const, GRB.MINIMIZE)
        m.Params.TimeLimit = max(0.5, time_limit)
        m.Params.SolutionLimit = 10 if heuristic else 2_000_000_000
        self.root_rounds = 0
        m.optimize(self._callback)
        self._flush()
        if m.Status == GRB.INFEASIBLE:
            return dict(bound=math.inf, exact=True, columns=[])
        bound = m.ObjBound if abs(m.ObjBound) < GRB.INFINITY else -math.inf
        cols = []
        for k in range(m.SolCount):
            m.Params.SolutionNumber = k
            if m.PoolObjVal < -RC_EPS:
                arcs = [a for a, val in zip(self.arcs, m.getAttr('Xn', self.xl)) if val > 0.5]
                cols.append((arcs, m.PoolObjVal))
        return dict(bound=bound, exact=m.Status == GRB.OPTIMAL, columns=cols)


    def enumerate(self, prize: dict, penalty: dict, const: float, threshold: float, cap: int, time_limit: float) -> dict:
        """Every feeder of reduced cost <= threshold (Theorem 9): {complete, columns}. Complete only if the search ended below the cap."""
        m = self.m
        obj = gp.quicksum(self.core.ell[a] * self.x[a] for a in self.arcs)
        obj -= gp.quicksum(prize[t] * self.y[t] for t in self.loads if prize.get(t, 0.0) != 0.0)
        obj += gp.quicksum(penalty[w] * self.y[w] for w in self.nodes if penalty.get(w, 0.0) != 0.0)
        m.setObjective(obj - const, GRB.MINIMIZE)
        for a in self.arcs:
            self.x[a].UB = 1.0
        m.Params.TimeLimit = max(1.0, time_limit)
        m.Params.SolutionLimit = 2_000_000_000
        m.Params.PoolSearchMode = 2
        m.Params.PoolSolutions = cap
        m.Params.Cutoff = threshold + 1e-6
        self.root_rounds = ROOT_CUT_ROUNDS
        m.optimize(self._callback)
        self._flush()
        cols = []
        for k in range(m.SolCount):
            m.Params.SolutionNumber = k
            if m.PoolObjVal <= threshold + 1e-6:
                cols.append([a for a, val in zip(self.arcs, m.getAttr('Xn', self.xl)) if val > 0.5])
        complete = m.Status in (GRB.OPTIMAL, GRB.INFEASIBLE, GRB.CUTOFF) and m.SolCount < cap
        m.Params.PoolSearchMode = 0
        m.Params.PoolSolutions = POOL
        m.Params.Cutoff = GRB.INFINITY
        return dict(complete=complete, columns=cols, status=m.Status)


def valid_feeder(core, r, arcs) -> bool:
    """A tree hanging from r by one arc, within the length and power limits of r."""
    if not arcs:
        return False
    heads = [a[1] for a in arcs]
    if len(set(heads)) != len(heads) or r in heads or sum(a[0] == r for a in arcs) != 1:
        return False
    succ = {}
    for a in arcs:
        succ.setdefault(a[0], []).append(a[1])
    reach, stack = {r}, [r]
    while stack:
        for w in succ.get(stack.pop(), []):
            if w not in reach:
                reach.add(w)
                stack.append(w)
    if set(heads) - reach:
        return False
    lim = core.lim[r]
    length = sum(core.ell[a] for a in arcs)
    power = sum(core.D.get(v, 0.0) for v in heads)
    return length <= lim['l_max_depart'] + 1e-7 and abs(power) <= lim['p_max_depart'] + 1e-7


# ------------------------------------------------------------------------------ master

class Master:
    def __init__(self, core, env):
        self.core = core
        R, T = core.R, core.T
        self.W = [v for v in core.G if v not in core.D and v not in R]
        m = gp.Model(env=env)
        m.Params.OutputFlag = 0
        m.Params.Threads = 2
        self.row_t = {t: m.addConstr(gp.LinExpr() == 1) for t in T}
        self.row_w = {w: m.addConstr(gp.LinExpr() <= 1) for w in self.W}
        self.row_n = {r: m.addConstr(gp.LinExpr() <= core.lim[r]['n_departs_max']) for r in R}
        self.row_cu = {r: m.addConstr(gp.LinExpr() <= core.lim[r]['capacity']) for r in R}
        self.row_cl = {r: m.addConstr(gp.LinExpr() >= -core.lim[r]['capacity']) for r in R}
        m.update()
        self.art = [m.addVar(obj=ART_COST, ub=1.0, column=gp.Column([1.0], [self.row_t[t]])) for t in T]
        self.m = m
        self.cols, self.vars, self.keys = [], [], set()
        self.branch = {}            # edge -> (row, artificial var)

    def add(self, r, arcs) -> bool:
        arcs = [tuple(a) for a in arcs]
        key = (r, frozenset(arcs))
        if key in self.keys or not valid_feeder(self.core, r, arcs):
            return False
        self.keys.add(key)
        nodes = [a[1] for a in arcs]
        edges = {edge(a) for a in arcs}
        loads = [v for v in nodes if v in self.core.D]
        power = sum(self.core.D[t] for t in loads)
        rows = [self.row_t[t] for t in loads] + [self.row_w[w] for w in nodes if w in self.row_w]
        rows += [self.row_n[r], self.row_cu[r], self.row_cl[r]] + [self.branch[e][0] for e in edges if e in self.branch]
        coef = [1.0] * (len(rows) - 3 - sum(e in self.branch for e in edges)) + [1.0, power, power] + [1.0] * sum(e in self.branch for e in edges)
        length = sum(self.core.ell[a] for a in arcs)
        v = self.m.addVar(obj=length, column=gp.Column(coef, rows))
        self.cols.append(dict(r=r, arcs=arcs, edges=edges, length=length))
        self.vars.append(v)
        return True

    def activate(self, forbidden: set, forced: set):
        """Restricts the master to a branch node."""
        for e, (row, art) in list(self.branch.items()):
            self.m.remove(row)
            self.m.remove(art)
        self.branch = {}
        self.m.update()
        for c, v in zip(self.cols, self.vars):
            v.UB = 0.0 if c['edges'] & forbidden else GRB.INFINITY
        for e in forced:
            users = [(1.0, v) for c, v in zip(self.cols, self.vars) if e in c['edges']]
            row = self.m.addConstr(gp.LinExpr(users) >= 1)
            self.m.update()
            art = self.m.addVar(obj=ART_COST, ub=1.0, column=gp.Column([1.0], [row]))
            self.branch[e] = (row, art)
        self.m.update()

    def solve(self):
        self.m.optimize()
        if self.m.Status != GRB.OPTIMAL:
            raise RuntimeError(f"master LP status {self.m.Status}")
        return self.m.ObjVal

    def duals(self) -> dict:
        core = self.core
        return dict(pi={t: c.Pi for t, c in self.row_t.items()}, mu={w: c.Pi for w, c in self.row_w.items()},
                    sig={r: c.Pi for r, c in self.row_n.items()}, cu={r: c.Pi for r, c in self.row_cu.items()},
                    cl={r: c.Pi for r, c in self.row_cl.items()}, rho={e: rc[0].Pi for e, rc in self.branch.items()})

    def dual_value(self, d) -> float:
        """Objective of the Lagrangian dual at d, the artificial columns included (each at most 1)."""
        core = self.core
        val = sum(d['pi'].values()) + sum(d['mu'].values()) + sum(d['rho'].values())
        val += sum(d['sig'][r] * core.lim[r]['n_departs_max'] + (d['cu'][r] - d['cl'][r]) * core.lim[r]['capacity'] for r in core.R)
        val += sum(min(0.0, ART_COST - p) for p in d['pi'].values()) + sum(min(0.0, ART_COST - p) for p in d['rho'].values())
        return val

    def solution(self):
        """(columns with their value, artificial total)."""
        return [(c, v.X) for c, v in zip(self.cols, self.vars) if v.X > 1e-7], sum(a.X for a in self.art) + sum(a.X for _, a in self.branch.values())

    def integer(self, time_limit: float, threads: int, cutoff: float = None):
        """Best network made of the generated columns (no branching row, no artificial): (length, columns) or None."""
        self.m.update()
        branch_rows = {row.index for row, _ in self.branch.values()}
        blocked = {a.index for a in self.art} | {art.index for _, art in self.branch.values()}
        col_index = {v.index: k for k, v in enumerate(self.vars)}
        m = self.m.copy()
        mv, mc = m.getVars(), m.getConstrs()
        for i in sorted(branch_rows, reverse=True):
            m.remove(mc[i])
        for i, v in enumerate(mv):
            v.VType = GRB.BINARY
            v.UB = 0.0 if i in blocked else min(1.0, self.vars[col_index[i]].UB) if i in col_index else v.UB
        m.Params.OutputFlag = 0
        m.Params.TimeLimit = time_limit
        m.Params.Threads = threads
        m.Params.MIPGap = 0.0
        if cutoff is not None and math.isfinite(cutoff):
            m.Params.Cutoff = cutoff
        m.optimize()
        self.last_ip_status = m.Status
        if m.SolCount == 0:
            return None
        chosen = [self.cols[col_index[i]] for i, v in enumerate(mv) if i in col_index and v.X > 0.5]
        m.dispose()
        return sum(c['length'] for c in chosen), chosen


# ------------------------------------------------------------------------------ branch-and-price

class Watchdog(threading.Thread):
    """Flags a suspension of the machine: a tick of 5 s that took more than `jump` s of wall clock."""

    def __init__(self, jump: float = 30.0):
        super().__init__(daemon=True)
        self.jump, self.suspended, self.stop = jump, False, False

    def run(self):
        last = time.time()
        while not self.stop:
            time.sleep(5.0)
            now = time.time()
            if now - last > self.jump:
                self.suspended = True
            last = now


class BranchAndPrice:
    def __init__(self, core, env, threads: int = 12, log=print):
        self.core, self.env, self.log = core, env, log
        self.delta = core.delta if core.delta else 1e-6
        self.master = Master(core, env)
        per = max(1, threads // max(1, len(core.R)))
        self.pricers = {r: Pricer(core, r, env, per) for r in core.R}
        self.pool = ThreadPoolExecutor(max_workers=len(core.R))
        self.threads = threads
        self.ub, self.best = math.inf, None
        self.trace, self.stats = [], dict(iterations=0, nodes=0, pricings=0, pricings_not_proven=0, ip_runs=0,
                                          time_pricing=0.0, time_master=0.0, time_ip=0.0, max_lb_seen=-math.inf)
        self.t0 = time.time()

    # -- columns and upper bounds
    def add_network(self, arcs_used, label: str):
        """Feeders of a network (arcs of the core) as columns, and as an upper bound if it is complete."""
        succ = {}
        for i, j in arcs_used:
            succ.setdefault(i, []).append(j)
        feeders, ok = [], True
        for r in self.core.R:
            for h in succ.get(r, []):
                arcs, stack = [(r, h)], [h]
                while stack:
                    u = stack.pop()
                    for w in succ.get(u, []):
                        arcs.append((u, w))
                        stack.append(w)
                if valid_feeder(self.core, r, arcs):
                    feeders.append(dict(r=r, arcs=arcs, length=sum(self.core.ell[a] for a in arcs)))
                else:
                    ok = False
                self.master.add(r, arcs)
        covered = {a[1] for f in feeders for a in f['arcs']}
        if ok and set(self.core.T) <= covered:
            self.update_ub(sum(f['length'] for f in feeders), feeders, label)

    def add_paths(self):
        for r, pr in self.pricers.items():
            H = self.core.G.copy()
            H.remove_nodes_from(set(self.core.R) - {r})
            paths = nx.single_source_dijkstra_path(H, r, cutoff=pr.L, weight='weight')
            for t in self.core.T:
                if t in paths:
                    self.master.add(r, list(zip(paths[t], paths[t][1:])))

    def update_ub(self, value, feeders, label):
        if value < self.ub - 1e-9:
            self.ub, self.best = value, feeders
            self.log(f"  ub      {value + self.core.const:.4f} km ({label})")

    def network(self):
        return [a for f in self.best for a in f['arcs']] if self.best else None

    # -- pricing
    def price_all(self, d, tl, heuristic=False):
        core = self.core

        def job(r):
            cap = d['cu'][r] + d['cl'][r]
            prize = {t: d['pi'][t] + cap * core.D[t] for t in self.pricers[r].loads}
            penalty = {w: -d['mu'][w] for w in self.pricers[r].nodes if w in d['mu']}
            return r, self.pricers[r].price(prize, penalty, d['sig'][r], d['rho'], tl, heuristic)

        t = time.time()
        results = list(self.pool.map(job, core.R))
        self.stats['time_pricing'] += time.time() - t
        lb = self.master.dual_value(d)
        added, exact = 0, True
        for r, res in results:
            self.stats['pricings'] += 1
            if not res['exact']:
                self.stats['pricings_not_proven'] += 1
            exact &= res['exact']
            lb += core.lim[r]['n_departs_max'] * min(0.0, res['bound'])
            for arcs, _ in res['columns']:
                added += self.master.add(r, arcs)
        return lb, added, exact

    @staticmethod
    def mix(a, b, w):
        return {k: {i: w * a[k][i] + (1 - w) * b[k][i] for i in b[k]} for k in b}

    def column_generation(self, deadline: float, cutoff: float, parent_lb: float):
        """(LP value, node bound, converged). Stops early when the bound passes the cutoff or the deadline."""
        alpha, center, best, exact_mode = 0.8, None, parent_lb, False
        z = None
        while True:
            t = time.time()
            z = self.master.solve()
            self.stats['time_master'] += time.time() - t
            self.stats['iterations'] += 1
            d = self.master.duals()
            sep = self.mix(center, d, alpha) if center is not None and alpha > 0 else d
            remaining = deadline - time.time()
            tl = min(EXACT_PRICING, remaining) if exact_mode else min(HEURISTIC_PRICING, remaining)
            lb, added, exact = self.price_all(sep, tl, not exact_mode)
            if added == 0 and sep is not d:
                lb2, added, exact = self.price_all(d, tl, not exact_mode)
                if lb2 > lb:
                    lb, sep = lb2, d
                alpha = max(0.0, alpha - 0.2)
            self.stats['max_lb_seen'] = max(self.stats['max_lb_seen'], lb)
            if lb > best:
                best, center = lb, sep
            elif center is None:
                center = sep
            self.trace.append((round(time.time() - self.t0, 2), z, best))
            if best >= cutoff:
                return z, best, False
            if added == 0:
                if exact:
                    self.last_duals = d      # convergence is always confirmed at the master duals
                    return z, best, True
                if exact_mode and time.time() >= deadline - 1:
                    return z, best, False
                exact_mode = True
            if time.time() >= deadline:
                return z, best, False

    def close_by_enumeration(self, d, z_lb, deadline) -> bool:
        """Theorem 9: lists every feeder with reduced cost <= UB - bound at the converged root duals d, then solves
        the master IP on them. True if this proves the optimum (the incumbent is then optimal)."""
        core = self.core
        if not math.isfinite(self.ub):
            return False
        threshold = self.ub - self.master.dual_value(d) - sum(min(0.0, ART_COST - p) for p in d['pi'].values())
        t = time.time()
        found, complete = 0, True
        cap = self.enumerate_cap
        budget = max(1.0, (deadline - time.time()) * 0.6)

        def job(r):
            pr = self.pricers[r]
            cp = d['cu'][r] + d['cl'][r]
            prize = {v: d['pi'][v] + cp * core.D[v] for v in pr.loads}
            penalty = {w: -d['mu'][w] for w in pr.nodes if w in d['mu']}
            return r, pr.enumerate(prize, penalty, d['sig'][r], threshold, cap, budget)

        for r, res in list(self.pool.map(job, core.R)):
            complete &= res['complete']
            for arcs in res['columns']:
                found += self.master.add(r, arcs)
        self.stats.update(enum_threshold=threshold, enum_new_columns=found, enum_complete=complete, time_enum=time.time() - t)
        self.log(f"  enum    threshold {threshold:.4f} km, {found} new columns, complete {complete}, {time.time() - t:.1f} s")
        if not complete:
            return False
        t = time.time()
        self.master.activate(set(), set())
        res = self.master.integer(max(1.0, deadline - time.time()), self.threads)
        self.stats['time_ip'] += time.time() - t
        if res is not None:
            self.update_ub(res[0], res[1], 'IP on the enumerated columns')
        if self.master.last_ip_status != GRB.OPTIMAL:
            return False
        self.update_ub(res[0], res[1], "IP on the enumerated columns")
        self.stats['enum_ip_proven'] = True
        return True

    def run(self, time_limit: float, watchdog: Watchdog = None) -> dict:
        deadline = self.t0 + time_limit
        margin = 0.995 * self.delta
        heap, counter = [], 0
        heapq.heappush(heap, (-math.inf, counter, frozenset(), frozenset()))
        root_lb, global_lb, status = None, -math.inf, 'TIME_LIMIT'
        last_ip = 0
        while heap:
            if watchdog is not None and watchdog.suspended:
                status = 'SUSPENDED'
                break
            lb_node, _, forbidden, forced = heapq.heappop(heap)
            global_lb = min([lb_node] + [h[0] for h in heap]) if heap else lb_node
            if lb_node >= self.ub - margin:
                continue
            if time.time() >= deadline:
                heapq.heappush(heap, (lb_node, 0, forbidden, forced))
                break
            self.stats['nodes'] += 1
            self.master.activate(set(forbidden), set(forced))
            for pr in self.pricers.values():
                pr.set_forbidden(set(forbidden))
            z, lb, converged = self.column_generation(deadline, self.ub - margin, lb_node)
            node_lb = max(lb, lb_node)
            if root_lb is None:
                self.log(f"  root    LP {z + self.core.const:.4f}, bound {node_lb + self.core.const:.4f}, converged {converged}, "
                         f"{self.stats['iterations']} iterations, {len(self.master.cols)} columns, {time.time() - self.t0:.1f} s")
            if root_lb is None and converged and node_lb < self.ub - margin and getattr(self, 'enumerate_cap', 0):
                done = self.close_by_enumeration(self.last_duals, node_lb, deadline)
                if done:
                    root_lb = node_lb
                    self.root = dict(lp=z, lb=node_lb, converged=converged, time=time.time() - self.t0,
                                     columns=len(self.master.cols), iterations=self.stats['iterations'])
                    heap = []
                    break
            if root_lb is None:
                root_lb = node_lb
                self.root = dict(lp=z, lb=node_lb, converged=converged, time=time.time() - self.t0,
                                 columns=len(self.master.cols), iterations=self.stats['iterations'])
                self.log(f"  root    LP {z + self.core.const:.4f}, bound {node_lb + self.core.const:.4f}, converged {converged}, "
                         f"{self.stats['iterations']} iterations, {len(self.master.cols)} columns, {time.time() - self.t0:.1f} s")
            z = self.master.solve()          # columns may have been added after the last solve
            sol, art = self.master.solution()
            if art < 1e-7 and all(abs(val - round(val)) < 1e-6 for _, val in sol):
                feeders = [c for c, val in sol if val > 0.5]
                self.update_ub(sum(c['length'] for c in feeders), feeders, f"integer LP at node {self.stats['nodes']}")
            if self.stats['nodes'] == 1 or self.stats['nodes'] - last_ip >= IP_EVERY:
                last_ip = self.stats['nodes']
                t = time.time()
                res = self.master.integer(min(IP_TIME, max(1.0, deadline - time.time())), self.threads, cutoff=self.ub - margin if self.ub < math.inf else None)
                self.stats['time_ip'] += time.time() - t
                self.stats['ip_runs'] += 1
                if res:
                    self.update_ub(res[0], res[1], f"restricted master IP at node {self.stats['nodes']}")
            if node_lb >= self.ub - margin:
                global_lb = min([h[0] for h in heap] + [self.ub]) if heap else self.ub
                continue
            if not converged:
                heapq.heappush(heap, (node_lb, 0, forbidden, forced))     # deadline reached inside the node
                break
            flow = {}
            for c, val in sol:
                for e in c['edges']:
                    flow[e] = flow.get(e, 0.0) + val
            frac = [(abs(v - 0.5), e) for e, v in flow.items() if 1e-6 < v < 1 - 1e-6 and e not in forced]
            if not frac:
                # edge flows integral: the LP may still mix feeders on the same edges; close the node with an IP on its columns
                res = self.master.integer(min(IP_TIME, max(1.0, deadline - time.time())), self.threads)
                if res:
                    self.update_ub(res[0], res[1], f"node IP {self.stats['nodes']}")
                if res and abs(res[0] - z) < margin:
                    continue
                self.log(f"  warn    node {self.stats['nodes']}: integral edge flows, fractional columns, node kept open")
                heapq.heappush(heap, (node_lb, 0, forbidden, forced))
                status = 'OPEN_NODE'
                break
            _, e = min(frac)
            counter += 1
            heapq.heappush(heap, (node_lb, counter, forbidden | {e}, forced))
            counter += 1
            heapq.heappush(heap, (node_lb, counter, forbidden, forced | {e}))
        bounds = [h[0] for h in heap]
        global_lb = min(bounds) if bounds else self.ub
        if self.stats.get('enum_ip_proven'):
            global_lb = self.ub
        global_lb = min(global_lb, self.ub)
        if status != 'SUSPENDED' and self.ub - global_lb < margin and self.best is not None:
            status = 'OPTIMAL'
        elif status == 'TIME_LIMIT' and not heap and self.best is None:
            status = 'INFEASIBLE_UNPROVEN'
        self.pool.shutdown(wait=False)
        return dict(status=status, ub=self.ub + self.core.const if self.best else None,
                    lb=global_lb + self.core.const if math.isfinite(global_lb) else None,
                    root=getattr(self, 'root', None), stats=self.stats, open_nodes=len(heap), time=time.time() - self.t0)
