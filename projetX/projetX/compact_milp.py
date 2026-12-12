"""
Compact MILP of the radial network problem, with its exact decompositions and
bounds (Experiment 8, experiments/experiment_8_compact_milp_decomposition.md).

The model has no feeder index. For each arc a it uses x_a (arc built), g_a (total
length beyond a, a included) and p_a (net demand beyond a). Theorem 1 of the
experiment shows that it describes exactly the networks accepted by verify.py.

Contents:
  make_core             reductions (degree 1 and 2, pendant blocks, reach) and arc bounds
  split_by_sources      the components of G - R (Theorem 3)
  build_model           the MILP, or its LP relaxation
  root_phase            root LP with directed cuts and feeder-count cuts
  safe_dual_bound       bound and reduced costs from the duals (Theorem 4)
  regional_bound        Lagrangian bound over regions (Theorem 5)
  start_from_trees      a network of verify.py as a MIP start
  trees_from_arcs       a solution of the model as a network of verify.py
  arm_worker            one arm of the race (a process)
"""
import json
import logging
import math
import pickle
import time
from dataclasses import dataclass, field
from pathlib import Path

import gurobipy as gp
from gurobipy import GRB
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order, dijkstra, maximum_flow

from TDA_algos import reductions
from verify import source_limits

LOAD_LABELS = ('Conso', 'Prod')
EPS = 1e-9
CUT_EPS = 1e-4
FLOW_SCALE = 1_000_000        # max-flow capacities are integers (x * FLOW_SCALE)
GRANULARITIES = (1e-2, 1e-3, 1e-4)
GAP_TARGETS = (0.01, 0.005, 0.001)
STEINER_TIME = 60.0


@dataclass
class Core:
    """Reduced instance: everything the model needs, in the node labels of the original graph."""
    G: nx.Graph                 # reduced graph: 'weight' and 'path' on the edges, 'label' and 'conso_ete' on the nodes
    R: list                     # sources
    T: list                     # loads, super-loads of the pendant blocks included
    D: dict                     # {load: signed demand}
    off: dict                   # {node: length of the pendant block attached to it}
    lim: dict                   # {source: limits of verify.source_limits}
    const: float                # total length of the pendant blocks
    delta: float                # granularity of the lengths, 0 if none was detected
    pendant: dict               # {node: original edges of its pendant block}
    arcs: list = field(default_factory=list)
    ell: dict = field(default_factory=dict)
    U: dict = field(default_factory=dict)
    Lo: dict = field(default_factory=dict)
    Pp: dict = field(default_factory=dict)
    Pm: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)

    @property
    def V(self) -> list:
        return list(self.G)


# ------------------------------------------------------------------------------ reductions

def steiner_exact(H: nx.Graph, root, terminals: list, env=None, time_limit: float = STEINER_TIME):
    """(length, edges) of a minimum Steiner tree of terminals + root in H, None if not proven optimal in time."""
    terminals = [t for t in terminals if t != root]
    if not terminals:
        return 0.0, []
    if len(terminals) == 1:
        path = nx.dijkstra_path(H, root, terminals[0], weight='weight')
        return sum(H[u][v]['weight'] for u, v in zip(path, path[1:])), list(zip(path, path[1:]))
    arcs = [a for u, v in H.edges for a in ((u, v), (v, u)) if a[1] != root]
    m = gp.Model(env=env)
    m.Params.OutputFlag = 0
    m.Params.TimeLimit = time_limit
    m.Params.MIPGap = 0.0
    m.Params.Threads = 2
    x = m.addVars(arcs, vtype=GRB.BINARY)
    f = m.addVars(arcs, ub=float(len(terminals)))
    m.setObjective(gp.quicksum(H[u][v]['weight'] * x[u, v] for u, v in arcs), GRB.MINIMIZE)
    term = set(terminals)
    for v in H:
        if v == root:
            continue
        inn = [(u, v) for u in H[v] if u != v and (u, v) in x]
        out = [(v, u) for u in H[v] if (v, u) in x]
        degree = gp.quicksum(x[a] for a in inn)
        m.addConstr(degree == 1 if v in term else degree <= 1)
        m.addConstr(gp.quicksum(f[a] for a in inn) - gp.quicksum(f[a] for a in out) == (1 if v in term else 0))
    for a in arcs:
        m.addConstr(f[a] <= len(terminals) * x[a])
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        return None
    edges = [a for a in arcs if x[a].X > 0.5]
    return sum(H[u][v]['weight'] for u, v in edges), edges


def pendant_parts(G: nx.Graph, sources: set) -> dict:
    """{a: nodes}: the maximal parts of G without source hanging from a cut vertex a that is not a source."""
    articulation = set(nx.articulation_points(G))
    blocks = [set(b) for b in nx.biconnected_components(G)]
    bc = nx.Graph()
    for i, b in enumerate(blocks):
        for a in b & articulation:
            bc.add_edge(('b', i), ('a', a))
    parts = {}
    for comp in nx.connected_components(bc):
        roots = [n for n in comp if n[0] == 'b' and blocks[n[1]] & sources]
        if not roots:
            continue
        tree = bc.subgraph(comp)
        root = roots[0]
        parent = dict(nx.dfs_predecessors(tree, root))
        children = {n: [c for c in tree[n] if parent.get(c) == n] for n in tree}
        has_source = {}
        for n in nx.dfs_postorder_nodes(tree, root):
            own = blocks[n[1]] & sources if n[0] == 'b' else {n[1]} & sources
            has_source[n] = bool(own) or any(has_source[c] for c in children[n])
        for b in (n for n in tree if n[0] == 'b' and n != root and not has_source[n]):
            cut = parent[b]
            if has_source[parent[cut]]:      # top-most block of a part without source
                nodes, stack = set(), [b]
                while stack:
                    n = stack.pop()
                    if n[0] == 'b':
                        nodes |= blocks[n[1]]
                    stack += children[n]
                parts.setdefault(cut[1], set()).update(nodes - {cut[1]})
    return parts


def absorb_pendant_parts(G: nx.Graph, env=None) -> tuple:
    """Theorem 2, in place: (off, pendant edges, stats). Each part becomes a super-load on its cut vertex."""
    sources = {v for v, lab in G.nodes('label') if lab == 'Source'}
    off, pendant = {}, {}
    stats = dict(pendant_parts=0, pendant_nodes=0, pendant_loads=0, pendant_unproven=0)
    for a, nodes in pendant_parts(G, sources).items():
        loads = [v for v in nodes if G.nodes[v]['label'] in LOAD_LABELS]
        if loads:
            res = steiner_exact(G.subgraph(nodes | {a}), a, loads, env)
            if res is None:
                stats['pendant_unproven'] += 1
                continue
            power = sum(G.nodes[v]['conso_ete'] for v in loads)
            total = (G.nodes[a]['conso_ete'] if G.nodes[a]['label'] in LOAD_LABELS else 0.0) + power
            G.nodes[a]['conso_ete'] = total
            G.nodes[a]['label'] = 'Prod' if total < 0 else 'Conso'
            off[a] = res[0]
            pendant[a] = [(min(u, v), max(u, v)) for u, v in res[1]]
        stats['pendant_parts'] += 1
        stats['pendant_nodes'] += len(nodes)
        stats['pendant_loads'] += len(loads)
        G.remove_nodes_from(nodes)
    return off, pendant, stats


def granularity(values) -> float:
    """Largest of GRANULARITIES of which every value is a multiple, 0 if there is none."""
    values = np.array(list(values), float)
    for delta in GRANULARITIES:
        if len(values) and np.abs(values / delta - np.rint(values / delta)).max() < 1e-6:
            return delta
    return 0.0


def make_core(graph, reduce: bool = True, env=None) -> Core:
    """Core of a GraphData: exact reductions if `reduce`, then the arc data."""
    G0 = graph.G
    G = nx.Graph()
    G.add_nodes_from((v, dict(d)) for v, d in G0.nodes(data=True))
    G.add_edges_from((u, v, {'weight': w}) for u, v, w in G0.edges.data('weight'))
    sources = [v for v, lab in G.nodes('label') if lab == 'Source']
    lims = {r: source_limits(graph, r) for r in sources}
    off, pendant, stats = {}, {}, dict(pendant_parts=0, pendant_nodes=0, pendant_loads=0, pendant_unproven=0)
    stats.update(nodes_before=len(G), edges_before=G.number_of_edges())
    if reduce:
        off, pendant, stats_p = absorb_pendant_parts(G, env)
        stats.update(stats_p)
        G, st = reductions.reduce_graph(G)
        stats.update(deg1=st['removed_deg1'], deg2=st['contracted_deg2'], parallel=st['parallel_dropped'])
    else:
        for u, v in G.edges:
            G[u][v]['path'] = (u, v)
    loads = [v for v, lab in G.nodes('label') if lab in LOAD_LABELS]
    core = Core(G=G, R=sources, T=loads, D={t: float(G.nodes[t]['conso_ete']) for t in loads}, off=off, lim=lims,
                const=float(sum(off.values())), pendant=pendant,
                delta=granularity(list(nx.get_edge_attributes(G, 'weight').values()) + list(off.values())))
    if reduce:
        arc_data(core)
    else:
        loose_arc_data(core)
    stats.update(nodes_after=len(G), edges_after=G.number_of_edges(), arcs=len(core.arcs))
    core.stats = stats
    return core


def arc_data(core: Core) -> None:
    """Reach removal and bounds U, Lo, M of section 1 of the experiment."""
    G, R, off, lim, D = core.G, core.R, core.off, core.lim, core.D
    sources, loads = set(R), set(core.T)
    H = G.copy()
    H.remove_nodes_from(R)
    nu = nx.multi_source_dijkstra_path_length(H, core.T, weight='weight') if core.T else {}
    dist = {}
    for r in R:
        Hr = G.copy()
        Hr.remove_nodes_from(sources - {r})
        dist[r] = nx.single_source_dijkstra_path_length(Hr, r, cutoff=lim[r]['l_max_depart'], weight='weight')
    cons = {r: sum(D[t] for t in core.T if D[t] > 0 and t in dist[r]) for r in R}
    prod = {r: sum(-D[t] for t in core.T if D[t] < 0 and t in dist[r]) for r in R}
    arcs = []
    for u, v, w in G.edges.data('weight'):
        for i, j in ((u, v), (v, u)):
            if j in sources:
                continue
            extra = off.get(j, 0.0) + (0.0 if j in loads else nu.get(j, math.inf))
            if i in sources:
                if w + extra > lim[i]['l_max_depart'] + EPS:
                    continue
                U, Pp, Pm = lim[i]['l_max_depart'], lim[i]['p_max_depart'], lim[i]['p_max_depart']
            else:
                usable = [r for r in R if i in dist[r] and dist[r][i] + w + extra <= lim[r]['l_max_depart'] + EPS]
                if not usable:
                    continue
                U = max(lim[r]['l_max_depart'] - dist[r][i] for r in usable)
                Pp = max(min(lim[r]['p_max_depart'] + prod[r], cons[r]) for r in usable)
                Pm = max(min(lim[r]['p_max_depart'] + cons[r], prod[r]) for r in usable)
            a = (i, j)
            arcs.append(a)
            core.ell[a], core.U[a], core.Lo[a], core.Pp[a], core.Pm[a] = w, U, w + extra, Pp, Pm
    core.arcs = arcs


def loose_arc_data(core: Core) -> None:
    """Arc data with no removal and no tightening: the check model of the infeasibility proofs."""
    G, lim, sources = core.G, core.lim, set(core.R)
    big_l = sum(w for _, _, w in G.edges.data('weight'))
    big_p = sum(abs(d) for d in core.D.values()) + 1.0
    arcs = []
    for u, v, w in G.edges.data('weight'):
        for i, j in ((u, v), (v, u)):
            if j in sources:
                continue
            a = (i, j)
            arcs.append(a)
            core.ell[a], core.Lo[a] = w, w
            core.U[a] = lim[i]['l_max_depart'] if i in sources else big_l
            core.Pp[a] = core.Pm[a] = lim[i]['p_max_depart'] if i in sources else big_p
    core.arcs = arcs


def split_by_sources(core: Core) -> list:
    """Theorem 3: one Core per component of G - R that holds loads, with the sources adjacent to it."""
    H = core.G.copy()
    H.remove_nodes_from(core.R)
    parts = []
    for comp in nx.connected_components(H):
        if not comp & set(core.T):
            continue
        sources = [r for r in core.R if any(n in comp for n in core.G[r])]
        keep = comp | set(sources)
        Gs = core.G.subgraph(keep).copy()
        Gs.remove_edges_from([(u, v) for u, v in Gs.edges if u in core.R and v in core.R])
        loads = [t for t in core.T if t in comp]
        part = Core(G=Gs, R=sources, T=loads, D={t: core.D[t] for t in loads},
                    off={v: x for v, x in core.off.items() if v in comp}, lim={r: core.lim[r] for r in sources},
                    const=float(sum(x for v, x in core.off.items() if v in comp)), delta=core.delta,
                    pendant={v: e for v, e in core.pendant.items() if v in comp})
        arc_data(part)
        parts.append(part)
    return parts


# ------------------------------------------------------------------------------ model

def build_model(core: Core, arcs: list = None, binary: bool = True, integer_obj: bool = False, env=None,
                slack: float = None) -> tuple:
    """
    (model, x, g, p). `integer_obj`: objective in units of core.delta, so that the solver sees it is integral.
    `slack`: if given, a load may stay unconnected at this cost (km): row (1) becomes x(δ⁻(t)) + s_t = 1 and the
    variables s are in `model._slack` ({load: var}). With s = 0 it is the model of Theorem 1.
    """
    arcs = core.arcs if arcs is None else arcs
    R, Ts, D, off, lim, ell = set(core.R), set(core.T), core.D, core.off, core.lim, core.ell
    m = gp.Model(env=env)
    m.Params.OutputFlag = 0
    x = m.addVars(arcs, lb=0.0, ub=1.0, vtype=GRB.BINARY if binary else GRB.CONTINUOUS)
    g = m.addVars(arcs, lb=0.0, ub=[core.U[a] for a in arcs])
    p = m.addVars(arcs, lb=[-core.Pm[a] for a in arcs], ub=[core.Pp[a] for a in arcs])
    scale = (1.0 / core.delta) if integer_obj and core.delta else 1.0
    m.setObjective(gp.quicksum((round(ell[a] * scale) if integer_obj and core.delta else ell[a]) * x[a] for a in arcs), GRB.MINIMIZE)
    m._slack = {}
    if slack is not None:
        m._slack = m.addVars(core.T, lb=0.0, ub=1.0, obj=slack * scale)
    inn, out = {v: [] for v in core.G}, {v: [] for v in core.G}
    for a in arcs:
        out[a[0]].append(a)
        inn[a[1]].append(a)
        m.addConstr(g[a] >= core.Lo[a] * x[a])
        m.addConstr(g[a] <= core.U[a] * x[a])
        m.addConstr(p[a] <= core.Pp[a] * x[a])
        m.addConstr(p[a] >= -core.Pm[a] * x[a])
    for v in core.G:
        if v in R:
            continue
        ins = gp.quicksum(x[a] for a in inn[v])
        if v in Ts:
            m.addConstr(ins + m._slack[v] == 1 if slack is not None else ins == 1)
        else:
            m.addConstr(ins <= 1)
            m.addConstr(gp.quicksum(x[a] for a in out[v]) >= ins)
        m.addConstr(gp.quicksum(g[a] for a in inn[v]) - gp.quicksum(g[a] for a in out[v])
                    == gp.quicksum((ell[a] + off.get(v, 0.0)) * x[a] for a in inn[v]))
        m.addConstr(gp.quicksum(p[a] for a in inn[v]) - gp.quicksum(p[a] for a in out[v]) == D.get(v, 0.0) * ins)
        for a in out[v]:
            rev = (a[1], a[0])
            m.addConstr(x[a] + (x[rev] if rev in x else 0.0) <= ins)
    for r in core.R:
        heads = out[r]
        m.addConstr(gp.quicksum(x[a] for a in heads) <= lim[r]['n_departs_max'])
        power = gp.quicksum(p[a] for a in heads)
        m.addConstr(power <= lim[r]['capacity'])
        m.addConstr(power >= -lim[r]['capacity'])
    m.update()
    return m, x, g, p


def add_cut_rows(m, x, cuts: list) -> None:
    """Cuts [(arcs, rhs)]: sum of x over arcs >= rhs. Arcs absent from the model are 0."""
    for arcs, rhs in cuts:
        m.addConstr(gp.quicksum(x[a] for a in arcs if a in x) >= rhs)


# ------------------------------------------------------------------------------ root bound

def violated_directed_cuts(core: Core, arcs: list, xv: np.ndarray, index: dict, names: list) -> list:
    """Node sets S (no source, one load at least) of the minimum cuts of value < 1 (back and front cuts of each load)."""
    n = len(names) + 1
    star = n - 1
    tail = np.array([index[a[0]] for a in arcs])
    head = np.array([index[a[1]] for a in arcs])
    cap = np.rint(np.clip(xv, 0.0, None) * FLOW_SCALE).astype(np.int32)
    keep = cap > 0
    rows = np.concatenate([tail[keep], np.full(len(core.R), star)])
    cols = np.concatenate([head[keep], [index[r] for r in core.R]])
    vals = np.concatenate([cap[keep], np.full(len(core.R), 2 ** 30, dtype=np.int32)])
    C = csr_matrix((vals, (rows, cols)), shape=(n, n), dtype=np.int32)
    C.sum_duplicates()
    sources = {index[r] for r in core.R}
    found = set()
    for t in core.T:
        it = index[t]
        res = maximum_flow(C, star, it)
        if res.flow_value >= FLOW_SCALE * (1 - CUT_EPS):
            continue
        residual = (C - res.flow).tocsr()
        residual.data = (residual.data > 0).astype(np.int32)
        residual.eliminate_zeros()
        back, _ = breadth_first_order(residual.T.tocsr(), it, directed=True, return_predecessors=True)
        S = set(back.tolist()) - {star}
        if not S & sources:
            found.add(frozenset(S))
        front, _ = breadth_first_order(residual, star, directed=True, return_predecessors=True)
        S2 = set(range(n - 1)) - set(front.tolist())
        if it in S2 and not S2 & sources:
            found.add(frozenset(S2))
    return list(found)


def feeder_count_cuts(core: Core, graph, budget: float) -> tuple:
    """Cuts [(arcs, r)] of Experiment 7 on the persistence clusters of the core, and the time spent. Skipped if over budget."""
    from types import SimpleNamespace
    from TDA_algos.plne_cuts import h0_sets, tomato_sets
    view = SimpleNamespace(G=core.G, nodes=graph.nodes)
    t0 = time.perf_counter()
    sets = h0_sets(view)
    if time.perf_counter() - t0 < budget:
        tomato_sets(view, out=sets)
    index = {v: i for i, v in enumerate(core.G)}
    tail = np.array([index[a[0]] for a in core.arcs])
    head = np.array([index[a[1]] for a in core.arcs])
    cuts = []
    for S, cut in sets.items():
        mask = np.zeros(len(index), bool)
        mask[[index[v] for v in S]] = True
        entering = np.where(mask[head] & ~mask[tail])[0]
        cuts.append(([core.arcs[i] for i in entering], cut['r']))
    return cuts, time.perf_counter() - t0


def root_phase(core: Core, graph, time_limit: float = 300.0, max_rounds: int = 80, env=None) -> dict:
    """Root LP with the cuts: {lp, x, g, p, z0, z, cuts, n_directed, n_feeder, rounds, time}."""
    t0 = time.perf_counter()
    lp, x, g, p = build_model(core, binary=False, env=env)
    lp.Params.Method = 1
    lp.Params.Threads = 4
    cuts, t_cuts = feeder_count_cuts(core, graph, 0.25 * time_limit)
    n_feeder = len(cuts)
    add_cut_rows(lp, x, cuts)
    lp.update()
    arcs = core.arcs
    index = {v: i for i, v in enumerate(core.G)}
    names = list(core.G)
    x_vars = [x[a] for a in arcs]
    tail = np.array([index[a[0]] for a in arcs])
    head = np.array([index[a[1]] for a in arcs])
    known = set()
    z0, rounds, stop = None, 0, False
    while not stop:
        lp.optimize()
        if lp.Status != GRB.OPTIMAL:
            return dict(lp=lp, x=x, g=g, p=p, z0=z0, z=None, status=lp.Status, cuts=cuts, n_directed=len(known),
                        n_feeder=n_feeder, rounds=rounds, time=time.perf_counter() - t0, t_feeder_cuts=t_cuts)
        z0 = lp.ObjVal if z0 is None else z0
        rounds += 1
        xv = np.array(lp.getAttr('X', x_vars))
        added = 0
        for S in violated_directed_cuts(core, arcs, xv, index, names):
            if S in known:
                continue
            mask = np.zeros(len(names), bool)
            mask[list(S)] = True
            entering = np.where(mask[head] & ~mask[tail])[0]
            if xv[entering].sum() < 1 - CUT_EPS:
                known.add(S)
                chosen = [arcs[i] for i in entering]
                lp.addConstr(gp.quicksum(x[a] for a in chosen) >= 1)
                cuts.append((chosen, 1))
                added += 1
        stop = added == 0 or rounds >= max_rounds or time.perf_counter() - t0 > time_limit
        lp.update()
    lp.optimize()
    return dict(lp=lp, x=x, g=g, p=p, z0=z0, z=lp.ObjVal if lp.Status == GRB.OPTIMAL else None, status=lp.Status,
                cuts=cuts, n_directed=len(known), n_feeder=n_feeder, rounds=rounds, time=time.perf_counter() - t0,
                t_feeder_cuts=t_cuts)


def duals_of(lp) -> tuple:
    """(A, sign-clean duals, rhs, sense, reduced costs, lb, ub, c) of a solved LP: the data of weak duality."""
    A = lp.getA().tocsr()
    pi = np.array(lp.Pi, float)
    rhs = np.array(lp.RHS, float)
    sense = np.array(lp.Sense)
    pi[sense == '>'] = np.maximum(pi[sense == '>'], 0.0)
    pi[sense == '<'] = np.minimum(pi[sense == '<'], 0.0)
    c = np.array(lp.Obj, float)
    lb = np.array(lp.LB, float)
    ub = np.array(lp.UB, float)
    return A, pi, rhs, sense, c - A.T @ pi, lb, ub, c


def safe_dual_bound(lp) -> tuple:
    """Theorem 4: (z_D, reduced costs of all the variables). Valid for any duals, independently of the LP solve."""
    A, pi, rhs, sense, rc, lb, ub, c = duals_of(lp)
    return float(pi @ rhs + np.minimum(rc * lb, rc * ub).sum()), rc


def load_clusters(core: Core, q: int) -> list:
    """Regions: node sets from single-linkage clusters of the loads capped at q loads (Voronoi of the clusters)."""
    H = core.G.copy()
    H.remove_nodes_from(core.R)
    names = list(H)
    if not names:
        return []
    index = {v: i for i, v in enumerate(names)}
    W = nx.to_scipy_sparse_array(H, nodelist=names, weight='weight', format='csr')
    loads = [index[t] for t in core.T]
    D = dijkstra(W, directed=False, indices=loads)
    Dt = D[:, loads]
    n = len(loads)
    iu, ju = np.triu_indices(n, 1)
    order = np.argsort(Dt[iu, ju], kind='stable')
    parent, size = list(range(n)), [1] * n

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for k in order:
        i, j = iu[k], ju[k]
        if not math.isfinite(Dt[i, j]):
            break
        ra, rb = find(i), find(j)
        if ra != rb and size[ra] + size[rb] <= q:
            parent[ra] = rb
            size[rb] += size[ra]
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    group_ids = {g: k for k, g in enumerate(groups)}
    row_group = np.array([group_ids[find(i)] for i in range(n)])
    label = row_group[np.argmin(D, axis=0)]
    reachable = np.min(D, axis=0) < np.inf
    regions = [set() for _ in groups]
    for v, i in index.items():
        if reachable[i]:
            regions[label[i]].add(v)
    return regions


def regional_bound(core: Core, root: dict, qs=(10, 25, 40), region_time: float = 3.0, budget: float = 120.0, env=None) -> dict:
    """
    Theorem 5: {best (km), per_q: {q: bound}, regions, time}. Rows local to a region are kept as constraints, the
    others are dualised with the LP multipliers. A regional MILP stopped early contributes its solver bound.
    """
    lp, x, g, p = root['lp'], root['x'], root['g'], root['p']
    A, pi, rhs, sense, _, lb, ub, c = duals_of(lp)
    arcs = core.arcs
    x_idx = np.array([x[a].index for a in arcs])
    g_idx = np.array([g[a].index for a in arcs])
    p_idx = np.array([p[a].index for a in arcs])
    binary = np.zeros(lp.NumVars, bool)
    binary[x_idx] = True
    t0 = time.perf_counter()
    per_q, stats = {}, {}
    for q in qs:
        if time.perf_counter() - t0 > budget:
            break
        regions = load_clusters(core, q)
        region_of = {v: i for i, nodes in enumerate(regions) for v in nodes}
        var_region = np.full(lp.NumVars, -1, dtype=int)
        heads = np.array([region_of.get(a[1], -1) for a in arcs])
        var_region[x_idx] = heads
        var_region[g_idx] = heads
        var_region[p_idx] = heads
        rows = var_region[A.indices]
        first, last = A.indptr[:-1], A.indptr[1:]
        filled = last > first     # a row without variables (0 >= 0) is neither local nor useful
        row_region = np.full(A.shape[0], -1, dtype=int)
        lo = np.minimum.reduceat(rows, first[filled])
        hi = np.maximum.reduceat(rows, first[filled])
        row_region[filled] = np.where((lo == hi) & (lo >= 0), lo, -1)
        glob = np.where(row_region == -1)[0]
        cred = c - A[glob].T @ pi[glob]
        value = float(pi[glob] @ rhs[glob])
        free = np.where(var_region < 0)[0]
        value += float(np.minimum(cred[free] * lb[free], cred[free] * ub[free]).sum())
        n_opt, valid = 0, True
        for i in range(len(regions)):
            vars_i = np.where(var_region == i)[0]
            if not len(vars_i):
                continue
            remaining = budget - (time.perf_counter() - t0)
            m = gp.Model(env=env)
            m.Params.OutputFlag = 0
            m.Params.Threads = 1
            m.Params.MIPGap = 1e-4
            m.Params.TimeLimit = max(min(region_time, remaining / (len(regions) - i)), 0.2)
            z = m.addMVar(len(vars_i), lb=lb[vars_i], ub=ub[vars_i], obj=cred[vars_i],
                          vtype=[GRB.BINARY if binary[j] else GRB.CONTINUOUS for j in vars_i])
            rows_i = np.where(row_region == i)[0]
            if len(rows_i):
                m.addMConstr(A[rows_i][:, vars_i], z, sense[rows_i].tolist(), rhs[rows_i])
            m.ModelSense = GRB.MINIMIZE
            m.optimize()
            if m.Status == GRB.INFEASIBLE:
                value, valid = math.inf, True
                break
            if not math.isfinite(m.ObjBound):
                valid = False
                break
            value += m.ObjBound
            n_opt += m.Status == GRB.OPTIMAL
        if valid:
            per_q[q] = value
            stats[q] = dict(regions=len(regions), optimal=n_opt, global_rows=int(len(glob)))
    best = max(per_q.values(), default=-math.inf)
    return dict(best=best, per_q=per_q, stats=stats, time=time.perf_counter() - t0)


def eliminate_arcs(core: Core, root: dict, z_d: float, rc: np.ndarray, ub: float, keep: set) -> int:
    """Theorem 4: removes from the core the arcs that no network strictly better than ub can use; returns how many."""
    tol = 1e-6
    target = ub - (core.delta if core.delta else tol) - core.const   # model units: length of the arcs, without the pendant blocks
    x = root['x']
    drop = {a for a in core.arcs if a not in keep and rc[x[a].index] > tol and z_d + rc[x[a].index] > target + tol}
    if drop:
        core.arcs = [a for a in core.arcs if a not in drop]
    return len(drop)


# ------------------------------------------------------------------------------ starts and solutions

def start_from_trees(core: Core, trees: dict) -> dict:
    """
    MIP start from a network {source: original edges}: {on: arcs, g: {a: value}, p: {a: value}, J_core}.
    The start is mapped through the reductions, which can only shorten it. None if it does not map.
    """
    if trees is None:
        return None
    G, ell, off, D = core.G, core.ell, core.off, core.D
    path_of = {}
    for u, v, data in G.edges(data=True):
        path = data['path']
        path_of[(u, v)] = [tuple(sorted(e)) for e in zip(path, path[1:])]
    on, g_val, p_val = set(), {}, {}
    arcset = set(core.arcs)
    covered = set()
    for r, edges in trees.items():
        if r not in core.lim:
            return None
        original = {tuple(sorted(e)) for e in edges}
        used = [(u, v) for (u, v), p in path_of.items() if p and all(e in original for e in p)]
        T = nx.Graph()
        T.add_node(r)
        T.add_edges_from(used)
        comp = nx.node_connected_component(T, r)
        T = T.subgraph(comp).copy()
        parent = dict(nx.dfs_predecessors(T, r))
        g_sub, p_sub = {}, {}
        for v in nx.dfs_postorder_nodes(T, r):
            if v == r:
                continue
            kids = [c for c in T[v] if parent.get(c) == v]
            a = (parent[v], v)
            if a not in arcset:
                return None
            g_sub[v] = ell[a] + off.get(v, 0.0) + sum(g_sub[c] for c in kids)
            p_sub[v] = D.get(v, 0.0) + sum(p_sub[c] for c in kids)
            if g_sub[v] > core.U[a] + 1e-6 or not -core.Pm[a] - 1e-6 <= p_sub[v] <= core.Pp[a] + 1e-6:
                return None
            on.add(a)
            g_val[a] = g_sub[v]
            p_val[a] = p_sub[v]
            covered.add(v)
    if any(t not in covered for t in core.T):
        return None
    return dict(on=on, g=g_val, p=p_val, J_core=sum(ell[a] for a in on) + core.const)


def apply_start(core: Core, x, g, p, start: dict) -> None:
    for a in core.arcs:
        x[a].Start = 1.0 if a in start['on'] else 0.0
        g[a].Start = start['g'].get(a, 0.0)
        p[a].Start = start['p'].get(a, 0.0)


def trees_from_arcs(core: Core, used_arcs) -> dict:
    """Network {source: original edges} of a set of chosen arcs."""
    succ = {}
    for i, j in used_arcs:
        succ.setdefault(i, []).append(j)
    trees = {}
    for r in core.R:
        edges, stack, seen = [], [r], {r}
        while stack:
            u = stack.pop()
            for v in succ.get(u, []):
                if v not in seen:
                    seen.add(v)
                    edges.append((u, v))
                    stack.append(v)
        expanded = reductions.expand_edges(core.G, edges) if edges else []
        for v in seen:
            expanded = expanded + core.pendant.get(v, [])
        trees[r] = sorted({tuple(sorted(e)) for e in expanded})
    return trees


def restricted_arcs(core: Core, starts: list, n_nearest: int = 3) -> list:
    """Arcs of the restricted MILP: those of the starts, and the shortest paths from each load to its n_nearest terminals."""
    keep = set()
    for s in starts:
        if s is not None:
            keep |= s['on']
    names = list(core.G)
    index = {v: i for i, v in enumerate(names)}
    W = nx.to_scipy_sparse_array(core.G, nodelist=names, weight='weight', format='csr')
    loads = [index[t] for t in core.T]
    terminals = loads + [index[r] for r in core.R]
    D, pred = dijkstra(W, directed=False, indices=loads, return_predecessors=True)
    terminals = np.array(terminals)
    for row, t in enumerate(core.T):
        near = terminals[np.argsort(D[row, terminals])][:n_nearest + 1]
        for target in near:
            v = int(target)
            while v != index[t] and pred[row, v] >= 0:
                u = int(pred[row, v])
                keep.add((names[u], names[v]))
                keep.add((names[v], names[u]))
                v = u
    arcset = set(core.arcs)
    return [a for a in core.arcs if a in keep and a in arcset]


def solve_direct(core: Core, cuts: list = (), start: dict = None, threads: int = 8, time_limit: float = 600.0,
                 arcs: list = None, env=None, gap_abs_units: float = None) -> dict:
    """One Gurobi run of the model on `arcs` (default all): {status, obj_km, bound_km, arcs_used, nodes, time}. Used by the gates and A5."""
    active = core.arcs if arcs is None else arcs
    m, x, g, p = build_model(core, arcs=active, binary=True, integer_obj=core.delta > 0, env=env)
    add_cut_rows(m, x, cuts)
    if start is not None:
        for a in active:
            x[a].Start = 1.0 if a in start['on'] else 0.0
            g[a].Start = start['g'].get(a, 0.0)
            p[a].Start = start['p'].get(a, 0.0)
    m.Params.Threads = threads
    m.Params.TimeLimit = time_limit
    m.Params.MIPGap = 0.0
    m.Params.MIPGapAbs = 0.99 if core.delta else 1e-6
    m.Params.IntFeasTol = 1e-7
    m.Params.FeasibilityTol = 1e-7
    m.optimize()
    unit = core.delta if core.delta else 1.0
    out = dict(status=m.Status, nodes=m.NodeCount, time=m.Runtime, obj_km=None, bound_km=None, arcs_used=None)
    if m.Status == GRB.INFEASIBLE:
        return out
    if abs(m.ObjBound) < GRB.INFINITY:
        out['bound_km'] = m.ObjBound * unit + core.const
    if m.SolCount > 0:
        out['obj_km'] = m.ObjVal * unit + core.const
        out['arcs_used'] = [a for a in active if x[a].X > 0.5]
    return out


# ------------------------------------------------------------------------------ one arm of the race

STATE_RUNNING, STATE_OPTIMAL, STATE_INFEASIBLE, STATE_DONE, STATE_ERROR = 0.0, 1.0, 2.0, 3.0, 4.0
CHANNEL = 3     # shared array: [ub_km, lb_km, state] for each arm


def arm_worker(arm: int, name: str, core_path: str, cuts_path: str, start, cfg: dict, shared, stop, result_path: str) -> None:
    """Process of one arm: solves the model from `start`, shares (ub, lb), writes its result. `stop` ends it early."""
    t0 = time.time()
    out = dict(arm=name, status='ERROR', ub=None, lb=None, nodes=0, work=None, time=None, time_gap={}, trace=[], arcs_used=None)
    logging.getLogger("gurobipy").propagate = False     # the Gurobi log goes to its own file only
    try:
        with open(core_path, 'rb') as fh:
            core = pickle.load(fh)
        with open(cuts_path, 'rb') as fh:
            cuts = pickle.load(fh)
        env = gp.Env(empty=True)
        env.setParam('OutputFlag', 0)
        env.start()
        m, x, g, p = build_model(core, binary=True, integer_obj=core.delta > 0, env=env)
        add_cut_rows(m, x, cuts)
        if start is not None:
            apply_start(core, x, g, p, start)
        m.Params.Threads = cfg['threads']
        m.Params.TimeLimit = cfg['time_limit']
        m.Params.MIPGap = 0.0
        m.Params.MIPGapAbs = 0.99 if core.delta else 1e-6
        m.Params.IntFeasTol = 1e-7
        m.Params.FeasibilityTol = 1e-7
        m.Params.Seed = arm + 1
        m.Params.NodefileStart = cfg['nodefile_gb']
        m.Params.SoftMemLimit = cfg['mem_gb']
        m.Params.LogToConsole = 0
        m.Params.OutputFlag = 1      # needed for the log file; nothing is printed
        m.Params.LogFile = cfg['log_file']
        unit = core.delta if core.delta else 1.0
        ub_i, lb_i, state_i = arm * CHANNEL, arm * CHANNEL + 1, arm * CHANNEL + 2
        track = dict(last=0.0, ub=math.inf, lb=-math.inf)

        def callback(model, where):
            if stop.value:
                model.terminate()
            if where != GRB.Callback.MIP:
                return
            obj = model.cbGet(GRB.Callback.MIP_OBJBST)
            bound = model.cbGet(GRB.Callback.MIP_OBJBND)
            t = time.time() - t0
            ub = obj * unit + core.const if abs(obj) < 1e99 else math.inf
            lb = bound * unit + core.const if abs(bound) < 1e99 else -math.inf
            if ub < track['ub']:
                shared[ub_i] = ub
            if lb > track['lb']:
                shared[lb_i] = lb
            if math.isfinite(ub) and math.isfinite(lb) and ub > 0:
                gap = (ub - lb) / abs(ub)
                for target in GAP_TARGETS:
                    if gap <= target and str(target) not in out['time_gap']:
                        out['time_gap'][str(target)] = t
            if t - track['last'] >= cfg.get('trace_step', 10.0) or ub < track['ub'] - 1e-9:
                out['trace'].append((round(t, 2), ub if math.isfinite(ub) else None, lb if math.isfinite(lb) else None))
                track['last'] = t
            track['ub'], track['lb'] = min(track['ub'], ub), max(track['lb'], lb)

        m.optimize(callback)
        status = {GRB.OPTIMAL: 'OPTIMAL', GRB.INFEASIBLE: 'INFEASIBLE', GRB.TIME_LIMIT: 'TIME_LIMIT', GRB.INTERRUPTED: 'STOPPED',
                  GRB.MEM_LIMIT: 'MEM_LIMIT'}.get(m.Status, f'STATUS_{m.Status}')
        out.update(status=status, nodes=m.NodeCount, work=m.Work, time=time.time() - t0)
        if m.Status == GRB.INFEASIBLE:
            shared[state_i] = STATE_INFEASIBLE
        else:
            if abs(m.ObjBound) < GRB.INFINITY:
                out['lb'] = m.ObjBound * unit + core.const
                shared[lb_i] = max(shared[lb_i], out['lb']) if shared[lb_i] == shared[lb_i] else out['lb']
            if m.SolCount > 0:
                out['ub'] = m.ObjVal * unit + core.const
                shared[ub_i] = min(shared[ub_i], out['ub']) if shared[ub_i] == shared[ub_i] else out['ub']
                out['arcs_used'] = [a for a in core.arcs if x[a].X > 0.5]
            shared[state_i] = STATE_OPTIMAL if m.Status == GRB.OPTIMAL else STATE_DONE
        env.dispose()
    except Exception as exc:     # the race goes on without this arm
        out.update(status=f'ERROR: {exc!r}', time=time.time() - t0)
        shared[arm * CHANNEL + 2] = STATE_ERROR
    Path(result_path).write_text(json.dumps(out), encoding='utf-8')
