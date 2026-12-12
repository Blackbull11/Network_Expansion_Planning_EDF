"""
PLNE COMPACT (expérience 3b et suivantes).

Pourquoi « compact » ? Le PLNE naïf (milp_naive.py) copie le graphe une fois
par départ possible (8 par source) : K × |A| variables, une symétrie K! par
source (permuter les numéros de départs ne change rien), et une relaxation
continue faible (le LP répartit chaque charge sur plusieurs départs dont chacun
respecte « en moyenne » ses limites).

Le modèle compact supprime l'indice de départ. Une contrainte de départ ne
dépend que de ce qui pend sous l'arc de tête, donc deux quantités par arc
suffisent :
    x_a ∈ {0,1}  arc construit
    g_a ≥ 0      longueur totale du sous-arbre au-delà de a (a compris)
    p_a          puissance nette du sous-arbre au-delà de a
    min Σ ℓ_a x_a
    (1) x(δ⁻(t)) = 1 (charge),  x(δ⁻(w)) ≤ 1 (transit)      -> arbres disjoints
    (2) g(δ⁻(v)) − g(δ⁺(v)) = Σ_{a∈δ⁻(v)} ℓ_a x_a          -> longueur sous chaque arc, pas de cycle
    (3) p(δ⁻(v)) − p(δ⁺(v)) = D_v x(δ⁻(v))                  -> puissance sous chaque arc
    (4) ℓ_a x_a ≤ g_a ≤ U_a x_a,  −M⁻_a x_a ≤ p_a ≤ M⁺_a x_a
    (5) source r : x(δ⁺(r)) ≤ n_r, |p(δ⁺(r))| ≤ C_r ;
        arc de tête (r, h) : U = L_r, M± = P_r        -> ce sont les limites du départ
Taille : 3|A| variables quel que soit le nombre de départs, aucune symétrie.

Réductions exactes appliquées avant (« compactage » du graphe) :
  R1 noeuds hors de portée (distance > L de toute source) supprimés ;
  R2 transits de degré 1 supprimés (une feuille transit n'est jamais utile) ;
  R3 transits de degré 2 contractés en une arête (le transit est traversé ou
     inutilisé) ; une arête parallèle plus longue est supprimée ;
  R4 arcs inutilisables supprimés : (i, j) est gardé seulement si une source r
     vérifie d_r(i) + ℓ_ij + ν(j) ≤ L_r (ν(j) = distance de j à la charge la
     plus proche) ;
  R5 grands M serrés : U_a = max_r L_r − d_r(i), M± bornés par la puissance
     atteignable de r.
"""
import math
import time

import gurobipy as gp
from gurobipy import GRB
import networkx as nx
import numpy as np

from nep.common import Instance, certify, trees_from_arcs, oriented_arcs, gurobi_env
from nep.heuristics.voronoi_steiner import prune_leaves

TOL = 1e-9


class Reduced:
    pass


def reduce_instance(inst: Instance, contract: bool = True, reach: bool = True) -> Reduced:
    t0 = time.perf_counter()
    Rset = set(inst.R)
    loads = set(inst.T)
    H = nx.Graph()
    for u, v, d in inst.G.edges(data=True):
        if u in Rset and v in Rset:
            continue
        H.add_edge(u, v, weight=d['weight'], path=[u, v])
    H.add_nodes_from(inst.G.nodes)
    Lmax = max(inst.lim[s]['L'] for s in inst.R)
    stats = {'nodes0': inst.G.number_of_nodes(), 'edges0': inst.G.number_of_edges()}
    if reach:
        # R1 : portée
        ok = set(Rset)
        for s in inst.R:
            Hs = H.subgraph([v for v in H if v == s or v not in Rset])
            ok |= set(nx.single_source_dijkstra_path_length(Hs, s, cutoff=inst.lim[s]['L'] + 1e-6, weight='weight'))
        H.remove_nodes_from([v for v in list(H) if v not in ok])
    if contract:
        changed = True
        while changed:
            changed = False
            for w in list(H.nodes):
                if w in Rset or w in loads or w not in H:
                    continue
                deg = H.degree(w)
                if deg <= 1:                                   # R2
                    H.remove_node(w)
                    changed = True
                elif deg == 2:                                 # R3
                    a, b = list(H[w])
                    la, lb = H[a][w]['weight'], H[w][b]['weight']
                    pa = H[a][w]['path'] if H[a][w]['path'][0] == a else H[a][w]['path'][::-1]
                    pb = H[w][b]['path'] if H[w][b]['path'][0] == w else H[w][b]['path'][::-1]
                    H.remove_node(w)
                    changed = True
                    if a in Rset and b in Rset:
                        continue
                    newl = la + lb
                    if H.has_edge(a, b) and H[a][b]['weight'] <= newl:
                        continue
                    H.add_edge(a, b, weight=newl, path=pa + pb[1:])
    H.remove_nodes_from([v for v in list(H) if H.degree(v) == 0 and v not in Rset and v not in loads])
    red = Reduced()
    red.inst = inst
    red.G = H
    red.R, red.T = list(inst.R), [t for t in inst.T if t in H]
    red.W = [v for v in H if v not in Rset and v not in loads]
    red.D = inst.D
    red.lim = inst.lim
    red.missing_loads = [t for t in inst.T if t not in H]
    # distances par source sans traverser d'autre source
    red.dsrc = {}
    for s in inst.R:
        Hs = H.subgraph([v for v in H if v == s or v not in Rset])
        red.dsrc[s] = nx.single_source_dijkstra_path_length(Hs, s, cutoff=inst.lim[s]['L'] + 1e-6, weight='weight')
    Hnr = H.subgraph([v for v in H if v not in Rset])
    nu = nx.multi_source_dijkstra_path_length(Hnr, set(red.T), weight='weight') if red.T else {}
    cons = {s: sum(inst.D[t] for t in red.T if inst.D[t] > 0 and t in red.dsrc[s]) for s in inst.R}
    prod = {s: -sum(inst.D[t] for t in red.T if inst.D[t] < 0 and t in red.dsrc[s]) for s in inst.R}
    arcs, ell, U, Mp, Mm, head, Lo = [], [], [], [], [], [], []
    for u, v, d in H.edges(data=True):
        for i, j in ((u, v), (v, u)):
            if j in Rset:
                continue
            l = d['weight']
            nj = nu.get(j, math.inf)
            if i in Rset:
                lim = inst.lim[i]
                if reach and l + nj > lim['L'] + 1e-6:
                    continue
                arcs.append((i, j)); ell.append(l); U.append(lim['L']); Mp.append(lim['P']); Mm.append(lim['P']); head.append(True)
                Lo.append(l + (0.0 if j in loads else (nj if math.isfinite(nj) else 0.0)))
                continue
            rs = [r for r in inst.R if i in red.dsrc[r] and (not reach or red.dsrc[r][i] + l + nj <= inst.lim[r]['L'] + 1e-6)]
            if not rs:
                if reach:
                    continue
                rs = list(inst.R)
            u_a = max(inst.lim[r]['L'] - red.dsrc[r].get(i, 0.0) for r in rs)
            mp = max(min(inst.lim[r]['P'] + prod[r], cons[r]) for r in rs)
            mm = max(min(inst.lim[r]['P'] + cons[r], prod[r]) for r in rs)
            arcs.append((i, j)); ell.append(l); U.append(max(u_a, l)); Mp.append(max(mp, 0.0)); Mm.append(max(mm, 0.0)); head.append(False)
            Lo.append(min(max(u_a, l), l + (0.0 if j in loads else (nj if math.isfinite(nj) else 0.0))))
    red.arcs = arcs
    red.index = {a: k for k, a in enumerate(arcs)}
    red.ell, red.U, red.Mp, red.Mm = map(np.array, (ell, U, Mp, Mm))
    red.head = np.array(head, dtype=bool)
    red.Lo = np.array(Lo)          # longueur minimale au-delà de a : ℓ_a + distance de j à la charge la plus proche
    red.inn = {v: [] for v in H}
    red.out = {v: [] for v in H}
    for k, (i, j) in enumerate(arcs):
        red.out[i].append(k)
        red.inn[j].append(k)
    stats.update({'nodes': H.number_of_nodes(), 'edges': H.number_of_edges(), 'arcs': len(arcs),
                  'time_reduce': time.perf_counter() - t0})
    red.stats = stats
    return red


# ------------------------------------------------------------------ modèle

def build(red: Reduced, env=None, relax: bool = False, basic_cuts: bool = False, name='compact', soft=None,
          lo: bool = False):
    """Modèle compact. relax=True : relaxation continue (x ∈ [0, 1]).
    soft = pénalité M : une charge peut rester non couverte (u_t = 1) au coût M (sous-problèmes, réparation)."""
    m = gp.Model(name, env=env)
    nA = len(red.arcs)
    vt = GRB.CONTINUOUS if relax else GRB.BINARY
    x = m.addMVar(nA, vtype=vt, lb=0, ub=1, name='x')
    g = m.addMVar(nA, lb=0, ub=red.U, name='g')
    p = m.addMVar(nA, lb=-red.Mm, ub=red.Mp, name='p')
    m.setObjective(red.ell @ x, GRB.MINIMIZE)
    Rset = set(red.R)
    loads = set(red.T)
    # couplage arc -> longueur / puissance (4)
    m.addConstr(g >= (red.Lo if lo else red.ell) * x)
    m.addConstr(g <= red.U * x)
    m.addConstr(p <= red.Mp * x)
    m.addConstr(p >= -red.Mm * x)
    xs, gs, ps = x.tolist(), g.tolist(), p.tolist()
    for v in red.G:
        if v in Rset:
            continue
        inn, out = red.inn[v], red.out[v]
        xin = gp.quicksum(xs[k] for k in inn)
        if v in loads and soft is not None and (not isinstance(soft, dict) or v in soft):
            u = m.addVar(lb=0, ub=1, obj=soft[v] if isinstance(soft, dict) else soft, name=f'u[{v}]')
            m.addConstr(xin + u == 1, name=f'cov[{v}]')
        elif v in loads:
            m.addConstr(xin == 1, name=f'cov[{v}]')
        else:
            m.addConstr(xin <= 1, name=f'deg[{v}]')
        m.addConstr(gp.quicksum(gs[k] for k in inn) - gp.quicksum(gs[k] for k in out)
                    == gp.quicksum(red.ell[k] * xs[k] for k in inn), name=f'len[{v}]')
        D = red.D.get(v, 0.0) if v in loads else 0.0
        m.addConstr(gp.quicksum(ps[k] for k in inn) - gp.quicksum(ps[k] for k in out) == D * xin, name=f'pow[{v}]')
        if basic_cuts:
            # un arc sortant de v exige que v soit alimenté ; pas de 2-cycle
            for k in out:
                i, j = red.arcs[k]
                kr = red.index.get((j, i))
                m.addConstr(xs[k] + (xs[kr] if kr is not None else 0) <= xin)
            if v not in loads and out:
                # un transit utilisé n'est pas une feuille (valide pour au moins une solution optimale)
                m.addConstr(gp.quicksum(xs[k] for k in out) >= xin)
    for r in red.R:
        out = red.out[r]
        lim = red.lim[r]
        m.addConstr(gp.quicksum(xs[k] for k in out) <= lim['n'], name=f'nfeed[{r}]')
        m.addConstr(gp.quicksum(ps[k] for k in out) <= lim['C'], name=f'capp[{r}]')
        m.addConstr(gp.quicksum(ps[k] for k in out) >= -lim['C'], name=f'capm[{r}]')
    m.update()
    return m, x, g, p


# ------------------------------------------------------------------ solution <-> arcs

def arcs_to_trees(red: Reduced, used: list) -> dict:
    """Arcs réduits choisis -> {source: arêtes du graphe original}, transits feuilles élagués."""
    orig = []
    for k in used:
        i, j = red.arcs[k]
        path = red.G[i][j]['path']
        if path[0] != i:
            path = path[::-1]
        orig += list(zip(path, path[1:]))
    trees = trees_from_arcs(red.inst, orig)
    keep = set(red.inst.T) | set(red.inst.R)
    return {s: prune_leaves(e, keep) if e else [] for s, e in trees.items()}


def start_arcs(red: Reduced, trees: dict) -> list:
    """Indices des arcs réduits correspondant à une solution (même partielle) du graphe original."""
    keep = set(red.inst.T) | set(red.inst.R)
    trees = {s: prune_leaves(e, keep | {s}) for s, e in trees.items()}
    Vr = set(red.G)
    res = []
    for s, edges in trees.items():
        if not edges:
            continue
        T = nx.Graph()
        T.add_edges_from(edges)
        if s not in T:
            continue
        parent = dict(nx.bfs_predecessors(T, s))
        for v in T:
            if v == s or v not in Vr:
                continue
            a = parent[v]
            while a != s and a not in Vr:
                a = parent[a]
            k = red.index.get((a, v))
            if k is not None:
                res.append(k)
    return res


# ------------------------------------------------------------------ résolution

class Recorder:
    """Callback : trajectoire (temps, incumbent, borne) et heuristique éventuelle."""

    def __init__(self, t0):
        self.t0 = t0
        self.traj = []
        self.first = None

    def __call__(self, model, where):
        if where == GRB.Callback.MIPSOL:
            obj = model.cbGet(GRB.Callback.MIPSOL_OBJ)
            bnd = model.cbGet(GRB.Callback.MIPSOL_OBJBND)
            t = time.perf_counter() - self.t0
            if self.first is None:
                self.first = (t, obj)
            self.traj.append((round(t, 3), obj, bnd))


def solve(inst: Instance, time_limit: float = 900, threads: int = 4, start: dict = None, partial: bool = False,
          basic_cuts: bool = False, red: Reduced = None, env=None, params: dict = None, callback=None,
          reduce: bool = True, t_offset: float = 0.0) -> dict:
    """
    Résout le PLNE compact. start : solution {source: arêtes} (complète, ou partielle si partial=True)
    donnée comme MIP start. Renvoie un dict de résultats (statut, J certifié, borne, temps...).
    """
    t0 = time.perf_counter() - t_offset
    own_env = env is None
    env = env or gurobi_env(threads)
    red = red or reduce_instance(inst, contract=reduce, reach=reduce)
    res = {'n_arcs': len(red.arcs), 'reduced_nodes': red.stats['nodes'], 'reduced_edges': red.stats['edges']}
    if red.missing_loads:
        res.update(status='INFEASIBLE', proof='reach', time=time.perf_counter() - t0, J=None, LB=math.inf)
        return res
    m, x, g, p = build(red, env=env, basic_cuts=basic_cuts)
    res['n_vars'], res['n_cons'] = m.NumVars, m.NumConstrs
    m.Params.Threads = threads
    m.Params.MIPGap = 1e-6
    m.Params.MIPGapAbs = 1e-4
    for k, v in (params or {}).items():
        setattr(m.Params, k, v)
    if start:
        ks = set(start_arcs(red, start))
        xs = x.tolist()
        for k in range(len(red.arcs)):
            if k in ks:
                xs[k].Start = 1.0
            elif not partial:
                xs[k].Start = 0.0
        res['start_arcs'] = len(ks)
    t_build = time.perf_counter() - t0
    m.Params.TimeLimit = max(1.0, time_limit - t_build)
    rec = Recorder(t0)
    cb = callback or rec
    if callback is not None:
        callback.recorder = rec
    m.optimize(cb)
    t_total = time.perf_counter() - t0
    res.update(time_build=t_build, time=t_total, gurobi_status=m.Status, nodes=m.NodeCount,
               first_sol=rec.first, traj=rec.traj[-30:])
    LB = m.ObjBound if m.Status != GRB.INFEASIBLE else math.inf
    res['LB'] = LB
    if m.Status == GRB.INFEASIBLE:
        res.update(status='INFEASIBLE', proof='milp', J=None)
    elif m.SolCount > 0:
        used = [k for k, v in enumerate(x.X) if v > 0.5]
        trees = arcs_to_trees(red, used)
        cert = certify(inst, trees)
        res['trees'] = trees
        res['cert'] = cert
        res['J'] = cert['J']
        res['J_model'] = m.ObjVal
        res['gap'] = max(0.0, (cert['J'] - LB) / cert['J']) if cert['J'] > 0 else 0.0
        if not cert['feasible']:
            res['status'] = 'INVALID'
        elif m.Status == GRB.OPTIMAL:
            res['status'] = 'OPTIMAL'
        else:
            res['status'] = 'FEASIBLE'
    else:
        res.update(status='NO_SOLUTION', J=None)
    if own_env:
        m.dispose()
        env.dispose()
    return res
