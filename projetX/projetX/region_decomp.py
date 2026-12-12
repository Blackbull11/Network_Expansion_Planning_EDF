"""
Decomposition by regions for the instances the compact MILP cannot solve whole
(Experiment 10, experiments/experiment_10_region_decomposition.md).

Both sides use the compact model of compact_milp.py, on one region at a time:

  network   fix-and-optimize: the arcs entering the nodes of a region are free, all the others keep their
            value, and the compact MILP re-optimizes. A load may stay unconnected at a penalty, so the same
            move builds the first network from nothing (regions = groups of source cells) and then improves
            it (regions = the k loads nearest to a seed). Regions are solved in parallel by worker processes.
  bound     Lagrangian decomposition over groups of source cells (Theorem 5 of Experiment 8), with the
            multipliers improved by a column generation over the regional networks (see RegionalDual).

Contents:
  Geometry              distances from the loads and from the sources, regions as node masks
  FixOpt                the compact model with unconnected-load slacks, re-solved on one region
  network_state         the judge: verify.check_solution on the network of a set of arcs
  lns                   construction and improvement of a network by regions
"""
import math
import multiprocessing as mp
import pickle
import queue
import random
import time

import gurobipy as gp
from gurobipy import GRB
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order, dijkstra, maximum_flow

import compact_milp as C

PENALTY = 200.0     # km per unconnected load: above the cost of any feeder (50 km), so connecting always pays


# ------------------------------------------------------------------------------ regions

class Geometry:
    """Shortest-path distances of the core graph, from every load and every source."""

    def __init__(self, core):
        self.names = list(core.G)
        self.index = {v: i for i, v in enumerate(self.names)}
        n = len(self.names)
        W = nx.to_scipy_sparse_array(core.G, nodelist=self.names, weight='weight', format='csr')
        self.load_nodes = np.array([self.index[t] for t in core.T])
        self.source_nodes = np.array([self.index[r] for r in core.R])
        self.is_source = np.zeros(n, bool)
        self.is_source[self.source_nodes] = True
        self.DL = dijkstra(W, directed=False, indices=self.load_nodes)       # loads x nodes
        self.DS = dijkstra(W, directed=False, indices=self.source_nodes)     # sources x nodes
        self.load_of = np.argmin(self.DL, axis=0)       # rank in core.T of the nearest load
        self.source_of = np.argmin(self.DS, axis=0)     # rank in core.R of the nearest source
        self.LL = self.DL[:, self.load_nodes]           # loads x loads
        self.head = np.array([self.index[a[1]] for a in core.arcs])
        self.tail = np.array([self.index[a[0]] for a in core.arcs])

    def nearest_loads(self, seed: int, k: int) -> np.ndarray:
        """Ranks of the k loads nearest to load `seed`, itself included."""
        return np.argsort(self.LL[seed], kind='stable')[:k]

    def load_region(self, loads) -> np.ndarray:
        """Node mask: the Voronoi cells of the loads `loads` (ranks), sources excluded."""
        chosen = np.zeros(len(self.load_nodes), bool)
        chosen[np.asarray(loads)] = True
        return chosen[self.load_of] & ~self.is_source

    def source_region(self, sources) -> np.ndarray:
        """Node mask: the Voronoi cells of the sources `sources` (ranks), sources excluded."""
        chosen = np.zeros(len(self.source_nodes), bool)
        chosen[np.asarray(sources)] = True
        return chosen[self.source_of] & ~self.is_source

    def source_groups(self, q: int) -> list:
        """Groups of sources: nearest sources merged first while a group holds at most q loads (single linkage)."""
        ns = len(self.source_nodes)
        loads_of = np.bincount(self.source_of[self.load_nodes], minlength=ns)
        SS = self.DS[:, self.source_nodes]
        parent, size = list(range(ns)), [int(x) for x in loads_of]

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        iu, ju = np.triu_indices(ns, 1)
        for k in np.argsort(SS[iu, ju], kind='stable'):
            ra, rb = find(int(iu[k])), find(int(ju[k]))
            if ra != rb and math.isfinite(SS[iu[k], ju[k]]) and size[ra] + size[rb] <= q:
                parent[ra] = rb
                size[rb] += size[ra]
        groups = {}
        for s in range(ns):
            groups.setdefault(find(s), []).append(s)
        return list(groups.values())


# ------------------------------------------------------------------------------ root LP with cuts

CREEP = 10      # capacity added to every arc in the max-flows (units of 1 / C.FLOW_SCALE): among the minimum cuts, sparse ones win


def sparse_directed_cuts(core, geo: Geometry, xv: np.ndarray) -> list:
    """
    Node sets S (index arrays, no source, a load inside) with x(δ⁻(S)) < 1, from one max-flow per load.
    Same separation as C.violated_directed_cuts, with a creep flow so that the cuts have few arcs.
    """
    n = len(geo.names) + 1
    star = n - 1
    cap = np.rint(np.clip(xv, 0.0, 1.0) * C.FLOW_SCALE).astype(np.int32) + CREEP
    rows = np.concatenate([geo.tail, np.full(len(geo.source_nodes), star)])
    cols = np.concatenate([geo.head, geo.source_nodes])
    vals = np.concatenate([cap, np.full(len(geo.source_nodes), 2 ** 30, dtype=np.int32)])
    Cm = csr_matrix((vals, (rows, cols)), shape=(n, n), dtype=np.int32)
    Cm.sum_duplicates()
    found, seen, done = [], set(), np.zeros(n, bool)
    for it in geo.load_nodes:
        if done[it]:
            continue
        res = maximum_flow(Cm, star, int(it))
        if res.flow_value >= C.FLOW_SCALE * (1 - C.CUT_EPS):
            continue
        residual = (Cm - res.flow).tocsr()
        residual.data = (residual.data > 0).astype(np.int32)
        residual.eliminate_zeros()
        back = breadth_first_order(residual.T.tocsr(), int(it), directed=True, return_predecessors=False)
        S = np.sort(back[back != star])
        if not geo.is_source[S].any():
            key = S.tobytes()
            if key not in seen:
                seen.add(key)
                found.append(S)
            done[S] = True      # the loads of S are behind the same cut: no flow for them in this round
    return found


def persistence_cuts(core, graph, budget: float) -> list:
    """Feeder-count cuts of Experiment 7 as (node index array S, r): the sets of C.feeder_count_cuts, with their nodes."""
    from types import SimpleNamespace
    from TDA_algos.plne_cuts import h0_sets, tomato_sets
    view = SimpleNamespace(G=core.G, nodes=graph.nodes)
    t0 = time.perf_counter()
    sets = h0_sets(view)
    if time.perf_counter() - t0 < 0.5 * budget:
        tomato_sets(view, out=sets)
    index = {v: i for i, v in enumerate(core.G)}
    return [(np.sort(np.array([index[v] for v in S])), cut['r']) for S, cut in sets.items()]


def fast_root(core, graph, geo: Geometry, time_limit: float = 300.0, threads: int = 8, max_rounds: int = 60,
              tda_budget: float = 60.0, env=None, log=None, pool: list = ()) -> dict:
    """
    Root LP of the compact model with directed cuts and persistence feeder-count cuts, for large instances.
    Barrier without crossover at every round (the dual simplex of C.root_phase needs minutes at 2,000 nodes).
    `pool`: cuts [(node indices of S, r)] such as those of entry_cuts, added when the LP solution violates them.
    Returns the keys of C.root_phase, plus cut_sets: [(node indices of S, rhs)] in the order of `cuts`.
    Stopping early is safe: every cut is valid, and any multipliers give a valid bound (Theorem 4).
    """
    t0 = time.perf_counter()
    lp, x, g, p = C.build_model(core, binary=False, env=env)
    lp.Params.Method = 2
    lp.Params.Crossover = 0
    lp.Params.Threads = threads
    arcs = core.arcs
    xs = [x[a] for a in arcs]
    n = len(geo.names)
    cuts, cut_sets = [], []

    def add(S, rhs):
        mask = np.zeros(n, bool)
        mask[S] = True
        entering = np.flatnonzero(mask[geo.head] & ~mask[geo.tail])
        lp.addConstr(gp.LinExpr([1.0] * len(entering), [xs[i] for i in entering]) >= rhs)
        cuts.append(([arcs[i] for i in entering], rhs))
        cut_sets.append((S, rhs))

    t1 = time.perf_counter()
    for S, r in persistence_cuts(core, graph, tda_budget):
        add(S, r)
    n_feeder, t_cuts = len(cuts), time.perf_counter() - t1
    pool_arcs = []
    for S, r in pool:
        mask = np.zeros(n, bool)
        mask[S] = True
        pool_arcs.append(np.flatnonzero(mask[geo.head] & ~mask[geo.tail]))
    pool_open = np.ones(len(pool), bool)
    z0, z, rounds, status, n_directed, n_pool = None, None, 0, None, 0, 0
    while True:
        lp.optimize()
        status = lp.Status
        if status != GRB.OPTIMAL:
            break
        z = lp.ObjVal
        z0 = z if z0 is None else z0
        rounds += 1
        if rounds >= max_rounds or time.perf_counter() - t0 > time_limit:
            break
        xv = np.array(lp.getAttr('X', xs))
        added = 0
        for S in sparse_directed_cuts(core, geo, xv):
            mask = np.zeros(n, bool)
            mask[S] = True
            entering = mask[geo.head] & ~mask[geo.tail]
            if xv[entering].sum() < 1 - C.CUT_EPS:
                add(S, 1)
                added += 1
        n_directed += added
        for k in np.flatnonzero(pool_open):
            if xv[pool_arcs[k]].sum() < pool[k][1] - 1e-3:
                add(pool[k][0], pool[k][1])
                pool_open[k] = False
                added += 1
                n_pool += 1
        if log is not None:
            log(f"  root    round {rounds}: LP {z:.2f}, {added} cuts, {time.perf_counter() - t0:.0f} s")
        if added == 0:
            break
        lp.update()
    return dict(lp=lp, x=x, g=g, p=p, z0=z0, z=z if status == GRB.OPTIMAL else None, status=status, cuts=cuts, cut_sets=cut_sets,
                n_directed=n_directed, n_feeder=n_feeder, n_pool=n_pool, rounds=rounds, time=time.perf_counter() - t0,
                t_feeder_cuts=t_cuts)


def soft_cut_rows(core, geo: Geometry, cut_sets: list) -> list:
    """[(arc ranks, rhs, load ranks)]: the cuts for a model with slacks, x(δ⁻(S)) + rhs · Σ s_t >= rhs over the listed loads."""
    n = len(geo.names)
    rank = {int(v): i for i, v in enumerate(geo.load_nodes)}
    out = []
    for S, rhs in cut_sets:
        mask = np.zeros(n, bool)
        mask[S] = True
        entering = np.flatnonzero(mask[geo.head] & ~mask[geo.tail]).astype(np.int32)
        loads = [rank[int(v)] for v in S if int(v) in rank]
        out.append((entering, rhs, loads[:1] if rhs == 1 else loads))     # one load is enough for a directed cut
    return out


# ------------------------------------------------------------------------------ entry-count cuts

def candidate_load_sets(core, geo: Geometry, ks=(2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40), cap: int = 48) -> list:
    """
    Load sets (sorted rank tuples) on which entry counts are computed: the k nearest loads of every load, and the
    clusters of the single-linkage hierarchy of the loads (the H0 persistence classes), up to `cap` loads.
    """
    n = len(core.T)
    sets = set()
    order = np.argsort(geo.LL, axis=1, kind='stable')
    for k in ks:
        if k >= n:
            break
        for s in range(n):
            sets.add(tuple(sorted(order[s, :k].tolist())))
    parent = list(range(n))
    members = {i: [i] for i in range(n)}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    iu, ju = np.triu_indices(n, 1)
    for e in np.argsort(geo.LL[iu, ju], kind='stable'):
        ra, rb = find(int(iu[e])), find(int(ju[e]))
        if ra == rb:
            continue
        parent[ra] = rb
        members[rb] = members[rb] + members.pop(ra)
        if 2 <= len(members[rb]) <= cap:
            sets.add(tuple(sorted(members[rb])))
        if len(members) == 1:
            break
    return sorted(sets, key=lambda s: (len(s), s))


class EntryModel:
    """
    Minimum number of arcs entering a node set S (no source) in any feasible network.

    Relaxation used: only the arcs entering a node of S, with the rows of the compact model that involve no other
    arc. At a node of S with arcs leaving S, the length balance becomes an inequality (what leaves S has length
    >= 0) and the power balance only bounds what leaves S. Every feasible network, restricted to these arcs, satisfies these rows,
    so the optimum r(S), or the solver bound rounded up, is valid: x(δ⁻(S)) >= r(S).
    It counts exactly what the LP misses: an arc a entering S can carry at most U_a km and P_r MW.
    """

    def __init__(self, core, geo: Geometry, env=None):
        self.core, self.geo = core, geo
        if env is None:
            env = gp.Env(empty=True)
            env.setParam('OutputFlag', 0)
            env.start()
        self.env = env
        arcs = core.arcs
        n = len(geo.names)
        self.order_in = np.argsort(geo.head, kind='stable')
        self.order_out = np.argsort(geo.tail, kind='stable')
        self.start_in = np.searchsorted(geo.head[self.order_in], np.arange(n + 1))
        self.start_out = np.searchsorted(geo.tail[self.order_out], np.arange(n + 1))
        self.ell = np.array([core.ell[a] for a in arcs])
        self.U = np.array([core.U[a] for a in arcs])
        self.Lo = np.array([core.Lo[a] for a in arcs])
        self.Pp = np.array([core.Pp[a] for a in arcs])
        self.Pm = np.array([core.Pm[a] for a in arcs])
        self.rev = np.full(len(arcs), -1)
        rank = {a: k for k, a in enumerate(arcs)}
        for k, (i, j) in enumerate(arcs):
            self.rev[k] = rank.get((j, i), -1)
        self.demand = np.array([core.D.get(v, 0.0) for v in geo.names])
        self.off = np.array([core.off.get(v, 0.0) for v in geo.names])
        self.is_load = np.zeros(n, bool)
        self.is_load[geo.load_nodes] = True

    def solve(self, S: np.ndarray, time_limit: float = 5.0, threads: int = 1) -> tuple:
        """(r(S), solved to optimality) for the node mask S."""
        geo = self.geo
        inside = S[geo.head]
        ids = np.flatnonzero(inside)
        pos = {int(a): k for k, a in enumerate(ids)}
        m = gp.Model(env=self.env)
        m.Params.Threads = threads
        m.Params.TimeLimit = time_limit
        entering = inside[ids] & ~S[geo.tail[ids]]
        x = m.addVars(len(ids), vtype=GRB.BINARY, obj=entering.astype(float).tolist())
        g = m.addVars(len(ids), lb=0.0, ub=self.U[ids].tolist())
        p = m.addVars(len(ids), lb=(-self.Pm[ids]).tolist(), ub=self.Pp[ids].tolist())
        for k, a in enumerate(ids):
            m.addConstr(g[k] >= self.Lo[a] * x[k])
            m.addConstr(g[k] <= self.U[a] * x[k])
            m.addConstr(p[k] <= self.Pp[a] * x[k])
            m.addConstr(p[k] >= -self.Pm[a] * x[k])
        for v in np.flatnonzero(S):
            inn = [pos[int(a)] for a in self.order_in[self.start_in[v]:self.start_in[v + 1]]]
            out_all = self.order_out[self.start_out[v]:self.start_out[v + 1]]
            out = [pos[int(a)] for a in out_all if int(a) in pos]
            closed = len(out) == len(out_all)
            ins = gp.quicksum(x[k] for k in inn)
            if self.is_load[v]:
                m.addConstr(ins == 1)
            else:
                m.addConstr(ins <= 1)
                if closed:
                    m.addConstr(gp.quicksum(x[k] for k in out) >= ins)
            length = gp.quicksum(g[k] for k in inn) - gp.quicksum(g[k] for k in out) \
                - gp.quicksum((self.ell[ids[k]] + self.off[v]) * x[k] for k in inn)
            m.addConstr(length == 0 if closed else length >= 0)
            power = gp.quicksum(p[k] for k in inn) - gp.quicksum(p[k] for k in out) - self.demand[v] * ins
            if closed:
                m.addConstr(power == 0)
            else:       # an arc leaving S carries between -Pm and Pp, and only if v is connected
                away = np.array([int(a) for a in out_all if int(a) not in pos])
                m.addConstr(power <= self.Pp[away].sum() * ins)
                m.addConstr(power >= -self.Pm[away].sum() * ins)
            for k in out:
                r = self.rev[ids[k]]
                m.addConstr(x[k] + (x[pos[int(r)]] if int(r) in pos else 0.0) <= ins)
        m.optimize()
        status = m.Status
        if status == GRB.INFEASIBLE:
            m.dispose()
            return math.inf, True
        bound = m.ObjBound if abs(m.ObjBound) < GRB.INFINITY else 1.0
        m.dispose()
        return max(int(math.ceil(bound - 1e-6)), 1), status == GRB.OPTIMAL


_ENTRY = {}


def _entry_init(core_path: str) -> None:
    with open(core_path, 'rb') as fh:
        core = pickle.load(fh)
    geo = Geometry(core)
    _ENTRY['model'] = EntryModel(core, geo)
    _ENTRY['geo'] = geo


def _entry_job(args) -> tuple:
    loads, time_limit = args
    geo = _ENTRY['geo']
    S = geo.load_region(list(loads))
    r, _ = _ENTRY['model'].solve(S, time_limit)
    return loads, r


def entry_cuts(core, geo: Geometry, workdir, processes: int, time_limit: float = 5.0, budget: float = 600.0, log=None) -> dict:
    """
    {cut_sets: [(node indices of S, r)] with r >= 2, n_sets, time}: the entry counts of candidate_load_sets,
    computed in parallel. S is the union of the Voronoi cells of the loads of a set.
    """
    t0 = time.time()
    sets = candidate_load_sets(core, geo)
    path = str(workdir / "core_entry.pkl")
    with open(path, 'wb') as fh:
        pickle.dump(core, fh)
    out, done = [], 0
    with mp.Pool(processes, initializer=_entry_init, initargs=(path,)) as pool:
        for loads, r in pool.imap_unordered(_entry_job, [(s, time_limit) for s in sets], chunksize=4):
            done += 1
            if r >= 2 and math.isfinite(r):
                out.append((np.flatnonzero(geo.load_region(list(loads))), int(r)))
            if time.time() - t0 > budget:
                pool.terminate()
                break
    if log is not None:
        log(f"  entry   {done}/{len(sets)} load sets, {len(out)} with at least 2 entries, {time.time() - t0:.0f} s")
    return dict(cut_sets=out, n_sets=len(sets), done=done, time=time.time() - t0)


# ------------------------------------------------------------------------------ fix-and-optimize

class FixOpt:
    """Compact model with unconnected-load slacks. `solve` frees the arcs entering a region and fixes the rest."""

    def __init__(self, core, penalty: float = PENALTY, env=None, cuts: list = ()):
        """`cuts`: rows of soft_cut_rows, valid whatever loads stay unconnected."""
        if env is None:
            env = gp.Env(empty=True)
            env.setParam('OutputFlag', 0)
            env.start()
        self.env = env
        self.m, x, _, _ = C.build_model(core, binary=True, integer_obj=False, env=env, slack=penalty)
        self.xv = [x[a] for a in core.arcs]
        self.sv = [self.m._slack[t] for t in core.T]
        index = {v: i for i, v in enumerate(core.G)}
        self.n = len(index)
        self.head = np.array([index[a[1]] for a in core.arcs])
        self.load_nodes = np.array([index[t] for t in core.T])
        self.ell = np.array([core.ell[a] for a in core.arcs])
        self.penalty = penalty
        for entering, rhs, loads in cuts:
            self.m.addConstr(gp.LinExpr([1.0] * len(entering) + [float(rhs)] * len(loads),
                                        [self.xv[i] for i in entering] + [self.sv[i] for i in loads]) >= rhs)
        self.m.Params.MIPGap = 0.0
        self.m.Params.MIPGapAbs = 0.5 * core.delta if core.delta else 1e-6
        self.m.Params.IntFeasTol = 1e-7
        self.m.Params.FeasibilityTol = 1e-7

    def solve(self, on: np.ndarray, free: np.ndarray, time_limit: float, threads: int) -> dict:
        """
        `on`: arc mask of the current network, `free`: node mask of the region.
        Returns {status, obj, bound, base, on_free: indices of the arcs entering the region in the new network, time}.
        obj, bound and base (value of the current network) count the lengths and the penalties of the whole instance.
        """
        m = self.m
        covered = np.zeros(self.n, bool)
        covered[self.head[on]] = True
        free_arc = free[self.head]
        cur = on.astype(float)
        m.setAttr('LB', self.xv, np.where(free_arc, 0.0, cur).tolist())
        m.setAttr('UB', self.xv, np.where(free_arc, 1.0, cur).tolist())
        m.setAttr('Start', self.xv, cur.tolist())
        s_cur = 1.0 - covered[self.load_nodes]
        s_free = free[self.load_nodes]
        m.setAttr('LB', self.sv, np.where(s_free, 0.0, s_cur).tolist())
        m.setAttr('UB', self.sv, np.where(s_free, 1.0, s_cur).tolist())
        m.setAttr('Start', self.sv, s_cur.tolist())
        m.Params.TimeLimit = time_limit
        m.Params.Threads = threads
        m.optimize()
        base = float(self.ell[on].sum() + self.penalty * s_cur.sum())
        out = dict(status=m.Status, obj=None, bound=None, base=base, on_free=None, time=m.Runtime)
        if m.SolCount > 0:
            xn = np.array(m.getAttr('X', self.xv)) > 0.5
            out.update(obj=float(m.ObjVal), bound=float(m.ObjBound), on_free=np.flatnonzero(xn & free_arc).astype(np.int32))
        return out


def _fixopt_worker(core_path: str, penalty: float, threads: int, tasks, results) -> None:
    """Process: builds the model once, then solves the regions it receives. A task is (id, on indices, free indices, time)."""
    try:
        with open(core_path, 'rb') as fh:
            core, cuts = pickle.load(fh)
        fo = FixOpt(core, penalty, cuts=cuts)
        n_arcs = len(core.arcs)
        results.put(('ready', None))
        while True:
            task = tasks.get()
            if task is None:
                break
            tid, on_idx, free_idx, tl = task
            on = np.zeros(n_arcs, bool)
            on[on_idx] = True
            free = np.zeros(fo.n, bool)
            free[free_idx] = True
            try:
                results.put((tid, fo.solve(on, free, tl, threads)))
            except gp.GurobiError as exc:
                results.put((tid, dict(status=-1, obj=None, error=repr(exc))))
    except Exception as exc:     # reported to the driver, which stops waiting for this worker
        results.put(('error', repr(exc)))


class RegionPool:
    """Worker processes that hold one FixOpt each."""

    def __init__(self, core, workdir, workers: int, threads: int, penalty: float = PENALTY, cuts: list = ()):
        self.core_path = str(workdir / "core_lns.pkl")
        with open(self.core_path, 'wb') as fh:
            pickle.dump((core, list(cuts)), fh)
        self.tasks, self.results = mp.Queue(), mp.Queue()
        self.procs = [mp.Process(target=_fixopt_worker, args=(self.core_path, penalty, threads, self.tasks, self.results), daemon=True)
                      for _ in range(workers)]
        for p in self.procs:
            p.start()
        ready = 0
        while ready < workers:
            kind, payload = self.results.get(timeout=1800)
            if kind == 'error':
                raise RuntimeError(f"fix-and-optimize worker failed: {payload}")
            ready += 1

    def run(self, on: np.ndarray, regions: list, time_limit: float) -> list:
        """Solves the regions (node masks) from the network `on`; results in the order of `regions`."""
        on_idx = np.flatnonzero(on).astype(np.int32)
        for i, free in enumerate(regions):
            self.tasks.put((i, on_idx, np.flatnonzero(free).astype(np.int32), time_limit))
        out = [None] * len(regions)
        for _ in regions:
            tid, res = self.results.get(timeout=time_limit * len(regions) + 1800)
            if tid == 'error':
                raise RuntimeError(f"fix-and-optimize worker failed: {res}")
            out[tid] = res
        return out

    def close(self) -> None:
        for _ in self.procs:
            self.tasks.put(None)
        for p in self.procs:
            p.join(10)
            if p.is_alive():
                p.terminate()


# ------------------------------------------------------------------------------ judge

def network_state(core, graph, on: np.ndarray, penalty: float = PENALTY) -> dict:
    """
    verify.check_solution on the network of the arcs `on`: {ok, J, uncovered, value, trees, cert}.
    `ok`: no error and no violated limit, the unconnected loads aside. value = J + penalty per unconnected load.
    """
    from verify import check_solution
    trees = C.trees_from_arcs(core, [core.arcs[i] for i in np.flatnonzero(on)])
    cert = check_solution(graph, trees)
    n_unc = len(cert['uncovered'])
    ok = all(v[0] == 0 for v in cert['violations'].values()) and len(cert['errors']) == (1 if n_unc else 0)
    return dict(ok=ok, J=cert['J'], uncovered=n_unc, value=cert['J'] + penalty * n_unc, trees=trees, cert=cert)


# ------------------------------------------------------------------------------ construction and improvement

def lns(core, graph, geo: Geometry, pool: RegionPool, budget: float, log=print, start: np.ndarray = None,
        q_construct: int = 45, k0: int = 30, k_max: int = 60, k_step: int = 15, sub_time: float = 30.0,
        construct_time: float = 60.0, seed: int = 0, penalty: float = PENALTY) -> dict:
    """
    Network by regions: {on, state, trace, moves, time, stop}. `start`: arc mask of a first network (default: none,
    every load unconnected). Stops when no region of k_max loads improves the network, or at `budget` seconds.
    """
    rng = random.Random(seed)
    t0 = time.time()
    workers = len(pool.procs)
    n_loads, n_arcs = len(core.T), len(core.arcs)
    on = np.zeros(n_arcs, bool) if start is None else start.copy()
    state = network_state(core, graph, on, penalty)
    trace = [(0.0, state['value'], state['uncovered'])]
    moves = dict(tried=0, improved=0, optimal=0, timeouts=0, conflicts=0)

    def apply(base, free, res):
        new = base.copy()
        new[free[geo.head]] = False
        new[res['on_free']] = True
        return new

    def merge(regions, results) -> list:
        """Applies the improving results; returns the ranks of the accepted ones."""
        nonlocal on, state
        good = [i for i, r in enumerate(results) if r is not None and r.get('obj') is not None and r['obj'] < r['base'] - 1e-6]
        if not good:
            return []
        cand = on
        for i in good:
            cand = apply(cand, regions[i], results[i])
        st = network_state(core, graph, cand, penalty)
        if st['ok'] and st['value'] < state['value'] - 1e-6:
            on, state = cand, st
            return good
        moves['conflicts'] += 1
        accepted = []
        for i in sorted(good, key=lambda i: results[i]['obj'] - results[i]['base']):
            cand = apply(on, regions[i], results[i])
            st = network_state(core, graph, cand, penalty)
            if st['ok'] and st['value'] < state['value'] - 1e-6:
                on, state = cand, st
                accepted.append(i)
        return accepted

    # construction: groups of source cells, all at once
    if start is None:
        groups = geo.source_groups(q_construct)
        regions = [geo.source_region(g) for g in groups]
        results = pool.run(on, regions, construct_time)
        acc = merge(regions, results)
        moves['tried'] += len(regions)
        moves['improved'] += len(acc)
        trace.append((time.time() - t0, state['value'], state['uncovered']))
        log(f"  lns     construction on {len(regions)} source regions: J {state['J']:.2f}, {state['uncovered']} loads unconnected, "
            f"{time.time() - t0:.0f} s")
        for _ in range(2):
            if not state['uncovered'] or time.time() - t0 > 0.5 * budget:
                break
            before = state['value']
            results = pool.run(on, regions, construct_time)
            acc = merge(regions, results)
            moves['tried'] += len(regions)
            moves['improved'] += len(acc)
            trace.append((time.time() - t0, state['value'], state['uncovered']))
            log(f"  lns     construction, new pass: J {state['J']:.2f}, {state['uncovered']} loads unconnected, {time.time() - t0:.0f} s")
            if state['value'] > before - 1e-6:
                break

    # improvement: the k loads nearest to a seed
    k = min(k0, n_loads)
    clean = np.zeros(n_loads, bool)       # seeds whose region is known not to improve
    stop = 'converged'
    last_log = time.time()
    while True:
        if time.time() - t0 > budget:
            stop = 'time'
            break
        covered = np.zeros(len(geo.names), bool)
        covered[geo.head[on]] = True
        unc = [i for i in range(n_loads) if not covered[geo.load_nodes[i]]]
        order = [i for i in range(n_loads) if not clean[i]]
        rng.shuffle(order)
        order = [i for i in unc if not clean[i]] + [i for i in order if covered[geo.load_nodes[i]]]
        batch, used = [], np.zeros(len(geo.names), bool)
        for s in order:
            near = geo.nearest_loads(s, k if covered[geo.load_nodes[s]] else min(max(k, 40), n_loads))
            free = geo.load_region(near)
            if (free & used).any():
                continue
            batch.append((s, near, free))
            used |= free
            if len(batch) == workers:
                break
        if not batch:
            if k >= min(k_max, n_loads):
                break
            k = min(k + k_step, k_max, n_loads)
            clean[:] = False
            continue
        regions = [b[2] for b in batch]
        results = pool.run(on, regions, min(sub_time, max(budget - (time.time() - t0), 5.0)))
        acc = set(merge(regions, results))
        moves['tried'] += len(batch)
        moves['improved'] += len(acc)
        for i, (s, near, _) in enumerate(batch):
            r = results[i]
            if i in acc:
                clean[geo.nearest_loads(s, min(2 * k, n_loads))] = False
            elif r is not None and r.get('status') == GRB.OPTIMAL:
                clean[near[:max(k // 3, 1)]] = True
                moves['optimal'] += 1
            else:
                clean[s] = True
                moves['timeouts'] += 1
        if acc:
            trace.append((time.time() - t0, state['value'], state['uncovered']))
        if time.time() - last_log > 60:
            last_log = time.time()
            log(f"  lns     {time.time() - t0:.0f} s: J {state['J']:.2f}, {state['uncovered']} unconnected, k {k}, "
                f"{moves['improved']}/{moves['tried']} moves improved, {int(clean.sum())}/{n_loads} seeds settled")
    return dict(on=on, state=state, trace=trace, moves=moves, time=time.time() - t0, stop=stop, k=k)


# ------------------------------------------------------------------------------ Lagrangian bound by regions

POOL = 8        # networks of a region kept at each solve: each one is a cut of the bundle


def _price_worker(data_path: str, threads: int, tasks, results) -> None:
    """Process: one MILP per region, built at its first task and kept. A task is (id, region, objective, time, start)."""
    try:
        with open(data_path, 'rb') as fh:
            data = pickle.load(fh)
        env = gp.Env(empty=True)
        env.setParam('OutputFlag', 0)
        env.start()
        models = {}
        results.put(('ready', None, None))
        while True:
            task = tasks.get()
            if task is None:
                break
            tid, i, cred, tl, start = task
            if i not in models:
                d = data[i]
                m = gp.Model(env=env)
                z = m.addMVar(len(d['lb']), lb=d['lb'], ub=d['ub'], vtype=[GRB.BINARY if b else GRB.CONTINUOUS for b in d['binary']])
                if d['A'].shape[0]:
                    m.addMConstr(d['A'], z, d['sense'], d['rhs'])
                m.ModelSense = GRB.MINIMIZE
                m.Params.Threads = threads
                m.Params.MIPGap = 1e-6
                m.Params.MIPGapAbs = 1e-3
                m.Params.PoolSolutions = POOL
                models[i] = (m, z)
            m, z = models[i]
            z.setAttr('Obj', cred)
            if start is not None:
                z.setAttr('Start', start)
            m.Params.TimeLimit = tl
            m.optimize()
            out = dict(status=m.Status, bound=None, obj=None, z=None, pool=[], time=m.Runtime)
            if m.Status not in (GRB.INFEASIBLE, GRB.INF_OR_UNBD, GRB.UNBOUNDED) and abs(m.ObjBound) < GRB.INFINITY:
                out['bound'] = float(m.ObjBound)
            if m.SolCount > 0:
                out.update(obj=float(m.ObjVal), z=np.array(z.X))
                for k in range(1, min(m.SolCount, POOL)):
                    m.Params.SolutionNumber = k
                    out['pool'].append(np.array(z.Xn))
            results.put((tid, i, out))
    except Exception as exc:
        results.put(('error', None, repr(exc)))


class RegionalDual:
    """
    Lagrangian bound of Theorem 5 (Experiment 8) on a partition of the nodes into regions, with better multipliers.

    Rows of the root LP whose variables all enter one region stay constraints of that region, the others (set H) are
    dualised. For any multipliers π on H with the signs of Theorem 4,

        J* >= L(π) = π·b_H + Σ_i min { (c − A_Hᵀπ)·z : z integer point of region i }

    and the solver bound of a regional MILP stopped early keeps L(π) valid. Three additions to Experiment 8:
      - regions are groups of source cells, so the source rows are local and few feeders cross a border;
      - valid rows local to a region are added with multiplier 0: the length and power balances at border nodes,
        written without the arcs leaving the region, and the part of each crossing directed cut inside a region;
      - π starts at the LP duals and is improved by a column generation over the regional networks (Dantzig-Wolfe
        master with Wentges smoothing). L is evaluated at every iteration and the best value is kept.
    """

    def __init__(self, core, root: dict, geo: Geometry, regions: list, workdir, workers: int, threads: int, log=print):
        self.core, self.geo, self.log = core, geo, log
        lp = root['lp']
        A, pi, rhs, sense, _, lb, ub, c = C.duals_of(lp)
        arcs = core.arcs
        nv, n = lp.NumVars, len(geo.names)
        x_idx = np.array([root['x'][a].index for a in arcs])
        g_idx = np.array([root['g'][a].index for a in arcs])
        p_idx = np.array([root['p'][a].index for a in arcs])
        self.x_idx, self.g_idx, self.p_idx = x_idx, g_idx, p_idx
        node_region = np.full(n, -1)
        for i, mask in enumerate(regions):
            node_region[mask] = i
        arc_region = node_region[geo.head]
        var_region = np.full(nv, -1)
        var_region[x_idx] = var_region[g_idx] = var_region[p_idx] = arc_region

        # valid rows local to a region, with multiplier 0
        rows, cols, vals, e_sense, e_rhs = [], [], [], [], []

        def add_row(cc, vv, s, b):
            k = len(e_rhs)
            rows.extend([k] * len(cc))
            cols.extend(cc)
            vals.extend(vv)
            e_sense.append(s)
            e_rhs.append(b)

        order_in, order_out = np.argsort(geo.head, kind='stable'), np.argsort(geo.tail, kind='stable')
        start_in = np.searchsorted(geo.head[order_in], np.arange(n + 1))
        start_out = np.searchsorted(geo.tail[order_out], np.arange(n + 1))
        Pp = np.array([core.Pp[a] for a in arcs])
        Pm = np.array([core.Pm[a] for a in arcs])
        ell = np.array([core.ell[a] for a in arcs])
        n_border = 0
        for v in range(n):
            if geo.is_source[v] or node_region[v] < 0:
                continue
            out = order_out[start_out[v]:start_out[v + 1]]
            away = out[arc_region[out] != node_region[v]]
            if not len(away):
                continue
            n_border += 1
            inn = order_in[start_in[v]:start_in[v + 1]]
            if not len(inn):
                continue
            inside = out[arc_region[out] == node_region[v]]
            name = geo.names[v]
            off, dem = core.off.get(name, 0.0), core.D.get(name, 0.0)
            add_row(list(g_idx[inn]) + list(g_idx[inside]) + list(x_idx[inn]),
                    [1.0] * len(inn) + [-1.0] * len(inside) + list(-(ell[inn] + off)), '>', 0.0)
            balance_c = list(p_idx[inn]) + list(p_idx[inside]) + list(x_idx[inn])
            balance_v = [1.0] * len(inn) + [-1.0] * len(inside)
            add_row(balance_c, balance_v + [-(dem + Pp[away].sum())] * len(inn), '<', 0.0)
            add_row(balance_c, balance_v + [-(dem - Pm[away].sum())] * len(inn), '>', 0.0)
        is_load = np.zeros(n, bool)
        is_load[geo.load_nodes] = True
        n_split = 0
        for S, r in root.get('cut_sets', []):
            if r != 1:
                continue
            reg = node_region[S]
            touched = np.unique(reg[reg >= 0])
            if len(touched) < 2:
                continue
            for i in touched:
                part = S[reg == i]
                if not is_load[part].any():
                    continue
                mask = np.zeros(n, bool)
                mask[part] = True
                entering = np.flatnonzero(mask[geo.head] & ~mask[geo.tail])
                add_row(list(x_idx[entering]), [1.0] * len(entering), '>', 1.0)
                n_split += 1
        if e_rhs:
            from scipy.sparse import vstack
            A = vstack([A, csr_matrix((vals, (rows, cols)), shape=(len(e_rhs), nv))]).tocsr()
            pi = np.concatenate([pi, np.zeros(len(e_rhs))])
            rhs = np.concatenate([rhs, np.array(e_rhs)])
            sense = np.concatenate([sense, np.array(e_sense)])

        # local and dualised rows
        rv = var_region[A.indices]
        first, last = A.indptr[:-1], A.indptr[1:]
        filled = last > first
        row_region = np.full(A.shape[0], -1)
        lo = np.minimum.reduceat(rv, first[filled])
        hi = np.maximum.reduceat(rv, first[filled])
        row_region[filled] = np.where((lo == hi) & (lo >= 0), lo, -1)
        glob = np.flatnonzero((row_region == -1) & filled)
        self.AH, self.bH, self.senseH, self.pi0 = A[glob].tocsr(), rhs[glob], sense[glob], pi[glob]
        self.c, self.lb, self.ub = c, lb, ub
        self.free = np.flatnonzero(var_region < 0)
        binary = np.zeros(nv, bool)
        binary[x_idx] = True
        self.vars, self.AHi, data = [], [], {}
        AHc = self.AH.tocsc()
        for i in range(len(regions)):
            vi = np.flatnonzero(var_region == i)
            ri = np.flatnonzero(row_region == i)
            self.vars.append(vi)
            self.AHi.append(AHc[:, vi].tocsr())
            data[i] = dict(lb=lb[vi], ub=ub[vi], binary=binary[vi], A=A[ri][:, vi].tocsr(), sense=sense[ri].tolist(), rhs=rhs[ri])
        self.n_regions = len(regions)
        self.loads = [int(m[geo.load_nodes].sum()) for m in regions]
        self.stats = dict(regions=len(regions), loads=self.loads, global_rows=int(len(glob)), border_nodes=n_border,
                          split_cuts=n_split, local_rows=int((row_region >= 0).sum()))
        self.data_path = str(workdir / "regions_dual.pkl")
        with open(self.data_path, 'wb') as fh:
            pickle.dump(data, fh)
        # workers: a region always goes to the same worker, which keeps its model and its last solutions
        workers = max(1, min(workers, len(regions)))
        self.results = mp.Queue()
        self.queues = [mp.Queue() for _ in range(workers)]
        self.procs = [mp.Process(target=_price_worker, args=(self.data_path, threads, q, self.results), daemon=True) for q in self.queues]
        for p in self.procs:
            p.start()
        for _ in self.procs:
            kind, _, payload = self.results.get(timeout=600)
            if kind == 'error':
                raise RuntimeError(f"pricing worker failed: {payload}")
        load = [0] * workers
        self.worker_of = {}
        for i in sorted(range(len(regions)), key=lambda i: -self.loads[i]):
            w = int(np.argmin(load))
            self.worker_of[i] = w
            load[w] += self.loads[i] ** 2
        self.sent = 0

    def close(self) -> None:
        for q in self.queues:
            q.put(None)
        for p in self.procs:
            p.join(10)
            if p.is_alive():
                p.terminate()

    def clean(self, pi: np.ndarray) -> np.ndarray:
        pi = pi.copy()
        pi[self.senseH == '>'] = np.maximum(pi[self.senseH == '>'], 0.0)
        pi[self.senseH == '<'] = np.minimum(pi[self.senseH == '<'], 0.0)
        return pi

    def price(self, pi: np.ndarray, time_limit: float, starts: dict = None, only=None) -> tuple:
        """(the part of L(π) outside the regions, results per region, reduced objective)."""
        cred = self.c - self.AH.T @ pi
        todo = list(range(self.n_regions)) if only is None else list(only)
        for i in todo:
            self.sent += 1
            self.queues[self.worker_of[i]].put((self.sent, i, cred[self.vars[i]], time_limit, None if starts is None else starts.get(i)))
        res = {}
        for _ in todo:
            tid, i, out = self.results.get(timeout=time_limit * self.n_regions + 1800)
            if tid == 'error':
                raise RuntimeError(f"pricing worker failed: {out}")
            res[i] = out
        value = float(pi @ self.bH) + float(np.minimum(cred[self.free] * self.lb[self.free], cred[self.free] * self.ub[self.free]).sum())
        return value, res, cred

    def run(self, budget: float, region_time: float = 20.0, incumbent: dict = None, ub: float = math.inf,
            max_iter: int = 1000) -> dict:
        """
        Proximal bundle method on π, from the LP duals: {best: bound in km (core.const included), first: the bound at
        the LP duals, trace, iterations, ...}. Every evaluation of L is a valid bound, and the best one is kept.
        `incumbent`: a start of C.start_from_trees. Its regional parts give the first cuts of the model of L.
        """
        t0 = time.time()
        core, const = self.core, self.core.const
        nH, nR = len(self.bH), self.n_regions
        if len(self.free):
            raise ValueError("regions must cover every node that is not a source")
        if nH == 0:      # one region holds everything: no multiplier, the bound is the MILP of the instance
            _, res, _ = self.price(np.zeros(0), budget)
            bound = sum(r['bound'] for r in res.values()) if all(r['bound'] is not None for r in res.values()) else -math.inf
            n_open = sum(r['status'] != GRB.OPTIMAL for r in res.values())
            self.log(f"  dual    one region: MILP bound {bound + const:.2f} ({n_open} not solved), {time.time() - t0:.0f} s")
            return dict(best=bound + const, first=bound + const, iterations=0, serious=0, stop='one region',
                        trace=[(time.time() - t0, bound + const, None, int(n_open))], cuts=0, time=time.time() - t0, stats=self.stats)
        env = gp.Env(empty=True)
        env.setParam('OutputFlag', 0)
        env.start()
        qp = gp.Model(env=env)
        qp.Params.Threads = 2
        lo = np.where(self.senseH == '<', -GRB.INFINITY, 0.0)
        lo[self.senseH == '='] = -GRB.INFINITY
        hi = np.where(self.senseH == '>', GRB.INFINITY, 0.0)
        hi[self.senseH == '='] = GRB.INFINITY
        pi = qp.addMVar(nH, lb=lo, ub=hi)
        theta = qp.addMVar(nR, lb=-GRB.INFINITY, ub=GRB.INFINITY)
        seen = [set() for _ in range(nR)]
        is_x = [np.isin(v, self.x_idx) for v in self.vars]
        n_cuts = 0

        def add_cut(i, z) -> np.ndarray:
            """Cut of region i from one of its networks: theta_i <= c·z − π·(A_H z). Returns A_H z."""
            nonlocal n_cuts
            a = self.AHi[i] @ z
            key = np.round(a, 6).tobytes()      # the cut also depends on g and p, not only on the arcs
            if key not in seen[i]:
                seen[i].add(key)
                nz = np.flatnonzero(np.abs(a) > 1e-12)
                qp.addConstr(theta[i] + (pi[nz] @ a[nz] if len(nz) else 0.0) <= float(self.c[self.vars[i]] @ z))
                n_cuts += 1
            return a

        def evaluate(point, tl, starts=None):
            """(L(point), subgradient or None, number of regions not solved)."""
            value, res, _ = self.price(point, tl, starts)
            sub, n_open = self.bH.copy(), 0
            for i, r in res.items():
                n_open += r['status'] != GRB.OPTIMAL
                for zk in r['pool']:
                    add_cut(i, zk)
                if r['z'] is not None:
                    sub -= add_cut(i, r['z'])
                else:
                    sub = None if sub is None else sub * math.nan
            if any(r['bound'] is None for r in res.values()):
                return -math.inf, None, n_open
            return value + sum(r['bound'] for r in res.values()), sub, n_open

        starts = None
        if incumbent is not None:
            zfull = np.zeros(len(self.c))
            arc_rank = {a: k for k, a in enumerate(core.arcs)}
            for a in incumbent['on']:
                k = arc_rank[a]
                zfull[self.x_idx[k]] = 1.0
                zfull[self.g_idx[k]] = incumbent['g'].get(a, 0.0)
                zfull[self.p_idx[k]] = incumbent['p'].get(a, 0.0)
            starts = {i: zfull[self.vars[i]] for i in range(nR)}
            for i in range(nR):
                add_cut(i, starts[i])
        center = self.clean(self.pi0)
        best, sub, n_open = evaluate(center, region_time, starts)
        first = best
        trace = [(time.time() - t0, best + const, None, int(n_open))]
        self.log(f"  dual    {nR} regions ({min(self.loads)}-{max(self.loads)} loads), {nH} dualised rows: "
                 f"L(LP duals) = {best + const:.2f} ({n_open} regions not solved), {time.time() - t0:.0f} s")
        it, stop, serious = 0, 'iterations', 0
        if not math.isfinite(best) or sub is None or not np.isfinite(sub).all():
            stop = 'no first bound'
            max_iter = 0
        else:
            target = (ub - const - best) if math.isfinite(ub) else 0.03 * abs(best)
            norm = float(sub @ sub)
            step = 0.5 * max(target, 1e-3) / norm if norm > 1e-12 else 0.0
            if step == 0.0:
                stop, max_iter = 'converged', 0
        last_log = time.time()
        while it < max_iter:
            if time.time() - t0 > budget:
                stop = 'time'
                break
            it += 1
            qp.setObjective(self.bH @ pi + theta.sum() - (0.5 / step) * ((pi - center) @ (pi - center)), GRB.MAXIMIZE)
            qp.optimize()
            if qp.Status not in (GRB.OPTIMAL, GRB.SUBOPTIMAL):
                stop = f'bundle status {qp.Status}'
                break
            point = self.clean(pi.X)
            model = float(self.bH @ point + theta.X.sum())
            predicted = model - best
            if predicted < 1e-5 * max(abs(best), 1.0):
                stop = 'converged'
                break
            tl = min(region_time, max(budget - (time.time() - t0), 2.0))
            value, _, n_open = evaluate(point, tl)
            gain = value - best
            if gain > 1e-9:
                best, center = value, point
                serious += 1
            if gain >= 0.5 * predicted:
                step *= 2.0
            elif gain < -2.0 * predicted:     # far worse than the model said: the step is too long
                step *= 0.5
            trace.append((time.time() - t0, best + const, model + const, int(n_open)))
            if time.time() - last_log > 60:
                last_log = time.time()
                self.log(f"  dual    iteration {it}: bound {best + const:.2f}, model {model + const:.2f}, step {step:.3g}, {serious} serious steps, "
                         f"{n_cuts} cuts, {n_open} regions not solved, {time.time() - t0:.0f} s")
        self.center = center
        return dict(best=best + const, first=first + const, iterations=it, serious=serious, stop=stop, trace=trace, cuts=n_cuts,
                    time=time.time() - t0, stats=self.stats)
