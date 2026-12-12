"""
Inégalités valides pour le modèle compact (renforcent sa relaxation continue).

Coupes dirigées : pour S ⊂ V \\ R contenant une charge t,  x(δ⁻(S)) ≥ 1
    (le chemin de la source à t entre dans S). Séparation exacte : un flot
    maximal par charge, de toutes les sources vers t, capacités = x LP.
Coupes de capacité arrondies (hiver, toutes les demandes ≥ 0) : pour S ⊂ V \\ R,
    x(δ⁻(S)) ≥ ⌈D(S ∩ T) / P⌉
    (chaque départ porte au plus P, donc au moins ⌈D/P⌉ départs distincts
    desservent les charges de S, et chacun entre dans S). Séparation
    heuristique : ensembles candidats = groupes de charges de l'arbre de fusion
    H0 (TDA) à toutes les échelles, et pour chacun la coupe minimale sources -> groupe.
Coupes de base : x_ij + x_ji ≤ x(δ⁻(i)) ;  x(δ⁺(w)) ≥ x(δ⁻(w)) (transit non feuille).
"""
import math
import time

import gurobipy as gp
from gurobipy import GRB
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow, breadth_first_order, dijkstra, minimum_spanning_tree

SCALE = 1_000_000
EPS = 1e-4


class FlowNet:
    """Réseau orienté du modèle compact pour les coupes minimales (super-source = indice n)."""

    def __init__(self, red):
        self.red = red
        self.nodes = list(red.G)
        self.idx = {v: i for i, v in enumerate(self.nodes)}
        self.n = len(self.nodes)
        self.src = self.n
        self.snk = self.n + 1
        Rset = set(red.R)
        rows, cols = [], []
        for (i, j) in red.arcs:
            rows.append(self.idx[i])
            cols.append(self.idx[j])
        self.ar, self.ac = np.array(rows), np.array(cols)
        self.R_idx = [self.idx[r] for r in red.R]

    def min_cut(self, xv, targets, extra_cap=None, both=False):
        """Coupe minimale super-source (reliée aux sources) -> super-puits (relié aux cibles).
        Renvoie (valeur, arcs entrant dans le côté puits)."""
        n = self.n + 2
        cap = np.round(np.maximum(xv, 0) * SCALE).astype(np.int64)
        big = SCALE * 10 ** 4
        r = list(self.ar) + [self.src] * len(self.R_idx) + [self.idx[t] for t in targets]
        c = list(self.ac) + self.R_idx + [self.snk] * len(targets)
        w = list(cap) + [big] * len(self.R_idx) + [big] * len(targets)
        M = csr_matrix((np.array(w, dtype=np.int64), (np.array(r), np.array(c))), shape=(n, n))
        M.sum_duplicates()
        res = maximum_flow(M, self.src, self.snk)
        val = res.flow_value / SCALE
        # côté source = noeuds atteignables dans le résiduel
        F = res.flow
        resid = (M - F).tocsr()
        resid.data = np.where(resid.data > 0, 1, 0)
        resid.eliminate_zeros()
        # arcs inverses avec flot positif
        Fp = F.tocsr().copy()
        Fp.data = np.where(Fp.data > 0, 1, 0)
        Fp.eliminate_zeros()
        Rg = (resid + Fp.T).tocsr()
        reach = set(breadth_first_order(Rg, self.src, directed=True, return_predecessors=False).tolist())
        cut = [k for k in range(len(self.ar)) if self.ar[k] in reach and self.ac[k] not in reach]
        if not both:
            return val, cut
        # coupe « arrière » : côté puits minimal = noeuds qui atteignent le puits dans le résiduel
        back = set(breadth_first_order(Rg.T.tocsr(), self.snk, directed=True, return_predecessors=False).tolist())
        if self.src in back or any(r in back for r in self.R_idx):
            return val, cut, None
        cut2 = [k for k in range(len(self.ar)) if self.ac[k] in back and self.ar[k] not in back]
        return val, cut, cut2


def directed_cuts(fn: FlowNet, xv, max_cuts=200, deadline=None, both=False):
    red = fn.red
    found = []
    seen = set()
    order = sorted(red.T, key=lambda t: sum(xv[k] for k in red.inn[t]))
    for t in order:
        if deadline is not None and time.perf_counter() > deadline:
            break
        res = fn.min_cut(xv, [t], both=both)
        val, cuts_t = res[0], [c for c in res[1:] if c is not None]
        if val < 1 - EPS:
            for cut in cuts_t:
                key = tuple(sorted(cut))
                if key not in seen:
                    seen.add(key)
                    found.append((list(cut), 1.0, 1 - val))
        if len(found) >= max_cuts:
            break
    return found


def candidate_sets(red, max_size=60):
    """Groupes de charges de l'arbre de fusion H0 (Kruskal sur les distances charge-charge)."""
    Rset = set(red.R)
    nodes = [v for v in red.G if v not in Rset]
    idx = {v: i for i, v in enumerate(nodes)}
    rows, cols, w = [], [], []
    for u, v, d in red.G.edges(data=True):
        if u in Rset or v in Rset:
            continue
        rows += [idx[u], idx[v]]
        cols += [idx[v], idx[u]]
        w += [d['weight']] * 2
    A = csr_matrix((w, (rows, cols)), shape=(len(nodes), len(nodes)))
    T = list(red.T)
    ti = [idx[t] for t in T]
    Dm = dijkstra(A, indices=ti, limit=60.0)[:, ti]
    pairs = sorted((Dm[i, j], i, j) for i in range(len(T)) for j in range(i + 1, len(T)) if np.isfinite(Dm[i, j]))
    parent = list(range(len(T)))
    members = {i: [i] for i in range(len(T))}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    sets = []
    for d, i, j in pairs:
        a, b = find(i), find(j)
        if a == b:
            continue
        parent[b] = a
        members[a] = members[a] + members.pop(b)
        if len(members[a]) <= max_size:
            sets.append([T[k] for k in members[a]])
    return sets


def capacity_cuts(fn: FlowNet, xv, sets, max_cuts=200, deadline=None):
    red = fn.red
    if any(red.D[t] < 0 for t in red.T):
        return []
    P = min(red.lim[r]['P'] for r in red.R)
    found = []
    seen = set()
    for S in sets:
        if deadline is not None and time.perf_counter() > deadline:
            break
        dem = sum(red.D[t] for t in S)
        k = math.ceil(dem / P - 1e-9)
        if k <= 1:
            continue
        val, cut = fn.min_cut(xv, S)
        if val < k - EPS:
            key = tuple(sorted(cut))
            if key not in seen:
                seen.add(key)
                found.append((list(cut), float(k), k - val))
        if len(found) >= max_cuts:
            break
    return found


def add_cut_rows(m, x, cuts):
    xs = x.tolist() if hasattr(x, 'tolist') else x
    for arcs, rhs, _ in cuts:
        m.addConstr(gp.quicksum(xs[k] for k in arcs) >= rhs)


def root_lp(red, env, rounds=50, time_limit=300, capacity=True, basic=True, log=None, feeder_count=False,
            lo=False, both=False, max_cuts=200):
    """Boucle de plans coupants sur la relaxation continue. Renvoie (valeurs par tour, coupes, x LP)."""
    from nep.models import milp_compact
    t0 = time.perf_counter()
    m, x, g, p = milp_compact.build(red, env=env, relax=True, basic_cuts=basic, lo=lo)
    m.Params.OutputFlag = 0
    fn = FlowNet(red)
    sets = candidate_sets(red) if (capacity or feeder_count) else []
    fc = FeederCount(red) if feeder_count else None
    hist, allcuts = [], []
    xv = None
    for it in range(rounds):
        m.optimize()
        if m.Status != GRB.OPTIMAL:
            hist.append((time.perf_counter() - t0, None, 0))
            return hist, allcuts, None, m.Status
        xv = np.array(x.X)
        hist.append((time.perf_counter() - t0, m.ObjVal, len(allcuts)))
        if time.perf_counter() - t0 > time_limit:
            break
        cuts = directed_cuts(fn, xv, deadline=t0 + time_limit, both=both, max_cuts=max_cuts)
        if fc is not None:
            cuts += feeder_count_cuts(fn, xv, sets, fc, deadline=t0 + time_limit)
        elif capacity:
            cuts += capacity_cuts(fn, xv, sets, deadline=t0 + time_limit)
        if not cuts:
            break
        add_cut_rows(m, x, cuts)
        allcuts += cuts
        if log:
            log(f"  tour {it}: LP {m.ObjVal:.3f}, +{len(cuts)} coupes")
    m.dispose()
    return hist, allcuts, xv, GRB.OPTIMAL


# ------------------------------------------------------------------ coupes de nombre de départs (puissance + longueur)

class FeederCount:
    """
    r(C) = borne inférieure du nombre de départs distincts qui desservent les charges C :
      puissance : r ≥ ⌈max(D(C) − prod_hors_C, −D(C) − conso_hors_C) / P⌉
                  (un départ peut compenser avec des charges hors de C, valable en été aussi)
      longueur  : les départs qui desservent C, sources contractées en un noeud R*, forment un
                  arbre de Steiner de C ∪ {R*}, de longueur ≥ ACM(fermeture) · k / (2(k−1)), k = |C| + 1
                  (garantie de l'heuristique de l'ACM) ; chaque départ fait au plus L, d'où
                  r ≥ ⌈borne de Steiner / L⌉.
    Coupe : x(δ⁻(S)) ≥ r(C) pour tout S ⊇ C sans source ; on prend S = côté puits de la coupe
    minimale sources -> C sous les valeurs LP.
    """

    def __init__(self, red):
        self.red = red
        Rset = set(red.R)
        nodes = [v for v in red.G if v not in Rset]
        idx = {v: i for i, v in enumerate(nodes)}
        rows, cols, w = [], [], []
        for u, v, d in red.G.edges(data=True):
            if u in Rset or v in Rset:
                continue
            rows += [idx[u], idx[v]]
            cols += [idx[v], idx[u]]
            w += [d['weight']] * 2
        A = csr_matrix((w, (rows, cols)), shape=(len(nodes), len(nodes)))
        self.T = list(red.T)
        self.tid = {t: i for i, t in enumerate(self.T)}
        ti = [idx[t] for t in self.T]
        Dm = dijkstra(A, indices=ti)[:, ti]
        self.dR = np.array([min(red.dsrc[r].get(t, np.inf) for r in red.R) for t in self.T])
        self.D = np.minimum(Dm, self.dR[:, None] + self.dR[None, :])
        self.P = min(red.lim[r]['P'] for r in red.R)
        self.L = max(red.lim[r]['L'] for r in red.R)
        dem = np.array([red.D[t] for t in self.T])
        self.dem = dem
        self.cons_tot = dem[dem > 0].sum()
        self.prod_tot = -dem[dem < 0].sum()
        self.cache = {}

    def r(self, C):
        key = frozenset(C)
        if key in self.cache:
            return self.cache[key]
        ids = [self.tid[t] for t in C]
        d = self.dem[ids]
        p = d.sum()
        cons_in, prod_in = d[d > 0].sum(), -d[d < 0].sum()
        prod_out, cons_out = self.prod_tot - prod_in, self.cons_tot - cons_in
        r_p = math.ceil(max(p - prod_out, -p - cons_out) / self.P - 1e-9)
        k = len(ids) + 1
        M = np.zeros((k, k))
        M[:-1, :-1] = self.D[np.ix_(ids, ids)]
        M[-1, :-1] = M[:-1, -1] = self.dR[ids]
        M = np.where(np.isfinite(M), M, 1e6)
        mst = float(minimum_spanning_tree(csr_matrix(np.maximum(M, 1e-12) * (1 - np.eye(k)))).sum())
        steiner_lb = mst * k / (2 * (k - 1))
        r_l = math.ceil(steiner_lb / self.L - 1e-9)
        out = max(1, r_p, r_l)
        self.cache[key] = out
        return out


def feeder_count_cuts(fn: FlowNet, xv, sets, fc: FeederCount, max_cuts=300, deadline=None):
    found, seen = [], set()
    for C in sets:
        if deadline is not None and time.perf_counter() > deadline:
            break
        r = fc.r(C)
        if r < 2:
            continue
        val, cut = fn.min_cut(xv, C)
        if val < r - EPS:
            key = tuple(sorted(cut))
            if key not in seen:
                seen.add(key)
                found.append((list(cut), float(r), r - val))
        if len(found) >= max_cuts:
            break
    return found
