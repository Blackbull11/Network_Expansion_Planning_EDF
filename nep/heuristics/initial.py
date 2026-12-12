"""
Expérience 7 : algorithmes de solutions initiales (pour démarrer le PLNE).

Tous partagent le même constructeur (Builder) qui garantit l'absence de
violation : une charge t rejoint un départ par le plus court chemin à travers
des noeuds libres, seulement si L_f + Δ ≤ L, |P_f + D| ≤ P, |P_s + D| ≤ C et,
pour un nouveau départ, n_s + 1 ≤ n. Ce qui les distingue est la façon de
former les groupes de charges (« cluster first, route second ») :

  random      : charges dans un ordre aléatoire, chacune placée dans une option
                faisable tirée au hasard (référence « initialisation aléatoire ») ;
  voronoi     : Voronoi arrêté par départ + Steiner (expérience 1b), puis
                réparation par insertion la moins chère ;
  sweep       : balayage angulaire autour de chaque source (Gillett-Miller) ;
  savings     : fusions de Clarke-Wright par économies
                s(i,j) = d(r,i) + d(r,j) − d(i,j) ;
  mergetree   : (TDA) arbre de fusion de la filtration H0 (Rips) des charges :
                fusions par distance croissante tant que le groupe reste
                faisable (puissance, longueur estimée par l'ACM) ;
  tomato      : (TDA) ToMATo : densité de puissance, montée de gradient sur le
                graphe des k plus proches voisins, fusion des modes de faible
                persistance (proéminence < τ), puis découpe par capacité.
Après le routage des groupes, les charges restantes sont insérées au moindre
coût (Builder.repair). Le résultat peut rester partiel (couverture < 100 %).
"""
import heapq
import itertools
import math
import random

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra, minimum_spanning_tree

from nep.common import Instance

TOL = 1e-9


class Builder:
    def __init__(self, inst: Instance, bias=None, default_bias=1.0):
        self.inst = inst
        self.bias = bias              # {(u, v) trié: facteur} : poids de RECHERCHE des chemins (longueurs vraies pour les contraintes)
        self.default_bias = default_bias
        self.G = inst.G
        self.R = set(inst.R)
        self.loads = set(inst.T)
        self.owner = {}
        self.feeders = {}
        self.Ps = {s: 0.0 for s in inst.R}
        self.ns = {s: 0 for s in inst.R}
        self.Lmax = max(l['L'] for l in inst.lim.values())
        self.covered = set()
        self._fid = itertools.count()

    # -------- options d'insertion de t
    def options(self, t, only_fid=None, only_source=None):
        """Options faisables (incr, fid ou ('new', s), chemin [t, ..., u]) pour la charge libre t."""
        G = self.G
        dist = {t: 0.0}
        true = {t: 0.0}
        pred = {}
        heap = [(0.0, t)]
        done = set()
        targets = []
        bias, db = self.bias, self.default_bias
        while heap:
            d, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            if v != t and (v in self.R or v in self.owner):
                targets.append((d, v))
                continue
            for nb, data in G[v].items():
                w = data['weight']
                tl = true[v] + w
                if tl > self.Lmax + TOL:
                    continue
                nd = d + (w if bias is None else w * bias.get((min(v, nb), max(v, nb)), db))
                if nd < dist.get(nb, math.inf) - TOL:
                    dist[nb] = nd
                    true[nb] = tl
                    pred[nb] = v
                    heapq.heappush(heap, (nd, nb))
        opts = []
        seen_f = set()
        for dsearch, u in targets:
            d = true[u]
            path = [u]
            while path[-1] != t:
                path.append(pred[path[-1]])
            path = path[::-1]           # t ... u
            absorbed = [x for x in path[:-1] if x in self.loads and x not in self.covered]
            Dsum = sum(self.inst.D[x] for x in absorbed)
            if u in self.R:
                s = u
                if only_source is not None and s != only_source:
                    continue
                if only_fid is not None:
                    continue
                lim = self.inst.lim[s]
                if (self.ns[s] + 1 <= lim['n'] and d <= lim['L'] + TOL and abs(Dsum) <= lim['P'] + TOL
                        and abs(self.Ps[s] + Dsum) <= lim['C'] + TOL):
                    opts.append((d, ('new', s), path, absorbed, Dsum, dsearch))
            else:
                fid = self.owner[u]
                if fid in seen_f or (only_fid is not None and fid != only_fid):
                    continue
                f = self.feeders[fid]
                s = f['s']
                if only_source is not None and s != only_source:
                    continue
                lim = self.inst.lim[s]
                if (f['L'] + d <= lim['L'] + TOL and abs(f['P'] + Dsum) <= lim['P'] + TOL
                        and abs(self.Ps[s] + Dsum) <= lim['C'] + TOL):
                    seen_f.add(fid)
                    opts.append((d, fid, path, absorbed, Dsum, dsearch))
        opts.sort(key=lambda o: o[5])
        return opts

    def insert(self, opt):
        d, fid, path, absorbed, Dsum = opt[:5]
        if isinstance(fid, tuple):
            s = fid[1]
            fid = next(self._fid)
            self.feeders[fid] = {'s': s, 'nodes': set(), 'edges': [], 'L': 0.0, 'P': 0.0}
            self.ns[s] += 1
        f = self.feeders[fid]
        for a, b in zip(path, path[1:]):
            f['edges'].append((a, b))
        for x in path[:-1]:
            self.owner[x] = fid
            f['nodes'].add(x)
        f['L'] += d
        f['P'] += Dsum
        self.Ps[f['s']] += Dsum
        self.covered.update(absorbed)
        return fid

    def repair(self, loads=None):
        """Insertion la moins chère (paresseuse) des charges libres."""
        todo = [t for t in (loads if loads is not None else self.inst.T) if t not in self.covered]
        heap = []
        for t in todo:
            o = self.options(t)
            if o:
                heap.append((o[0][5], t))
        heapq.heapify(heap)
        while heap:
            c, t = heapq.heappop(heap)
            if t in self.covered:
                continue
            o = self.options(t)
            if not o:
                continue
            if heap and o[0][5] > heap[0][0] + TOL:
                heapq.heappush(heap, (o[0][5], t))
                continue
            self.insert(o[0])

    def trees(self):
        tr = {s: [] for s in self.inst.R}
        for f in self.feeders.values():
            tr[f['s']].extend(f['edges'])
        return tr

    def coverage(self):
        return len(self.covered) / max(1, len(self.inst.T))


# ------------------------------------------------------------------ distances

class Metric:
    """Distances charges-charges (graphe sans sources) et sources-charges (sans traverser d'autre source)."""

    def __init__(self, inst: Instance):
        G = inst.G
        nodes = list(G)
        self.idx = {v: i for i, v in enumerate(nodes)}
        Rset = set(inst.R)
        L = max(l['L'] for l in inst.lim.values())
        rows, cols, w = [], [], []
        for u, v, d in G.edges(data=True):
            if u in Rset or v in Rset:
                continue
            rows += [self.idx[u], self.idx[v]]
            cols += [self.idx[v], self.idx[u]]
            w += [d['weight']] * 2
        A = csr_matrix((w, (rows, cols)), shape=(len(nodes), len(nodes)))
        self.T = list(inst.T)
        ti = [self.idx[t] for t in self.T]
        Dm = dijkstra(A, indices=ti, limit=L + 1e-6)
        self.dtt = Dm[:, ti]                                     # charges x charges
        # sources : distance = arête source-voisin + distance du voisin dans le graphe sans source
        self.dst = {}
        Dfull = Dm                                              # lignes = charges, colonnes = noeuds
        for s in inst.R:
            best = np.full(len(self.T), np.inf)
            for h, data in G[s].items():
                if h in Rset:
                    continue
                best = np.minimum(best, data['weight'] + Dfull[:, self.idx[h]])
            for k, t in enumerate(self.T):
                if t in G[s]:
                    best[k] = min(best[k], G[s][t]['weight'])
            self.dst[s] = best
        self.pos = {v: G.nodes[v]['pos'] for v in list(inst.T) + list(inst.R)}


def mst_length(Dsub):
    if len(Dsub) <= 1:
        return 0.0
    M = np.where(np.isfinite(Dsub), Dsub, 0.0)
    return float(minimum_spanning_tree(csr_matrix(M)).sum())


def nearest_source(inst, met, k):
    ds = {s: met.dst[s][k] for s in inst.R}
    s = min(ds, key=ds.get)
    return s, ds[s]


# ------------------------------------------------------------------ routage des groupes

def route_clusters(inst, clusters, met=None, repair=True):
    """clusters : liste de (source, [charges]) ; chaque groupe devient un départ (ou plusieurs)."""
    b = Builder(inst)
    leftovers = []
    for s, group in clusters:
        group = [t for t in group if t not in b.covered]
        if not group:
            continue
        if met is not None:
            kk = {t: i for i, t in enumerate(met.T)}
            group.sort(key=lambda t: met.dst[s][kk[t]])
        fid = None
        for t in group:
            if t in b.covered:
                continue
            if fid is None:
                o = b.options(t, only_source=s)
                o = [x for x in o if isinstance(x[1], tuple)]
            else:
                o = b.options(t, only_fid=fid)
            if o:
                f2 = b.insert(o[0])
                fid = f2 if fid is None else fid
            else:
                leftovers.append(t)
    if repair:
        b.repair()
    return b


# ------------------------------------------------------------------ algorithmes

def algo_random(inst, seed=0, **kw):
    rng = random.Random(seed)
    b = Builder(inst)
    order = list(inst.T)
    rng.shuffle(order)
    for t in order:
        if t in b.covered:
            continue
        o = b.options(t)
        if o:
            b.insert(rng.choice(o))
    return b


def algo_voronoi(inst, **kw):
    from nep.heuristics.voronoi_steiner import voronoi_stopped
    tr = voronoi_stopped(inst)
    b = Builder(inst)
    import networkx as nx
    for s, edges in tr.items():
        if not edges:
            continue
        T = nx.Graph()
        T.add_edges_from(edges)
        for h in list(T[s]):
            comp = nx.node_connected_component(T.subgraph([v for v in T if v != s]), h)
            fid = next(b._fid)
            sub = T.subgraph(comp | {s})
            ed = [(u, v) for u, v in nx.bfs_edges(sub, s)]
            L = sum(inst.w(u, v) for u, v in ed)
            P = sum(inst.D[v] for v in comp if v in inst.D)
            b.feeders[fid] = {'s': s, 'nodes': set(comp), 'edges': ed, 'L': L, 'P': P}
            for v in comp:
                b.owner[v] = fid
                if v in b.loads:
                    b.covered.add(v)
            b.ns[s] += 1
            b.Ps[s] += P
    b.repair()
    return b


def _feasible_group(inst, met, s, ks, P_sum):
    lim = inst.lim[s]
    if abs(P_sum) > lim['P'] + TOL:
        return False
    est = mst_length(met.dtt[np.ix_(ks, ks)]) + min(met.dst[s][k] for k in ks)
    return est <= lim['L'] + TOL


def _union_merge(inst, met, order_pairs, home):
    """Fusions successives (union-find) dans l'ordre donné, si le groupe fusionné reste faisable."""
    n = len(met.T)
    parent = list(range(n))
    members = {i: [i] for i in range(n)}
    psum = {i: inst.D[met.T[i]] for i in range(n)}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i, j in order_pairs:
        a, c = find(i), find(j)
        if a == c:
            continue
        s = home[i]
        if home[j] != s:
            continue
        ks = members[a] + members[c]
        P = psum[a] + psum[c]
        if not _feasible_group(inst, met, s, ks, P):
            continue
        parent[c] = a
        members[a] = ks
        psum[a] = P
        del members[c], psum[c]
    return [(home[r], [met.T[k] for k in ks]) for r, ks in members.items()]


def _home(inst, met):
    return {k: nearest_source(inst, met, k)[0] for k in range(len(met.T))}


def algo_mergetree(inst, met=None, **kw):
    """TDA : arbre de fusion H0 de la filtration de Rips des charges (Kruskal)."""
    met = met or Metric(inst)
    home = _home(inst, met)
    n = len(met.T)
    pairs = [(met.dtt[i, j], i, j) for i in range(n) for j in range(i + 1, n) if np.isfinite(met.dtt[i, j])]
    pairs.sort()
    clusters = _union_merge(inst, met, [(i, j) for _, i, j in pairs], home)
    clusters.sort(key=lambda c: -len(c[1]))
    return route_clusters(inst, clusters, met)


def algo_savings(inst, met=None, **kw):
    """Clarke-Wright : fusions par économies décroissantes s(i,j) = d(r,i) + d(r,j) − d(i,j)."""
    met = met or Metric(inst)
    home = _home(inst, met)
    n = len(met.T)
    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            if home[i] != home[j] or not np.isfinite(met.dtt[i, j]):
                continue
            s = home[i]
            pairs.append((-(met.dst[s][i] + met.dst[s][j] - met.dtt[i, j]), i, j))
    pairs.sort()
    clusters = _union_merge(inst, met, [(i, j) for _, i, j in pairs], home)
    clusters.sort(key=lambda c: -len(c[1]))
    return route_clusters(inst, clusters, met)


def algo_sweep(inst, met=None, **kw):
    """Balayage angulaire autour de chaque source, découpe par puissance et longueur estimée."""
    met = met or Metric(inst)
    home = _home(inst, met)
    clusters = []
    for s in inst.R:
        ks = [k for k in range(len(met.T)) if home[k] == s]
        if not ks:
            continue
        sx, sy = met.pos[s]
        ang = {k: math.atan2(met.pos[met.T[k]][1] - sy, met.pos[met.T[k]][0] - sx) for k in ks}
        ks.sort(key=ang.get)
        # départ du balayage au plus grand trou angulaire
        gaps = [((ang[ks[(i + 1) % len(ks)]] - ang[ks[i]]) % (2 * math.pi), i) for i in range(len(ks))]
        start = (max(gaps)[1] + 1) % len(ks)
        ks = ks[start:] + ks[:start]
        cur, P = [], 0.0
        for k in ks:
            D = inst.D[met.T[k]]
            if cur and not _feasible_group(inst, met, s, cur + [k], P + D):
                clusters.append((s, [met.T[x] for x in cur]))
                cur, P = [], 0.0
            cur.append(k)
            P += D
        if cur:
            clusters.append((s, [met.T[x] for x in cur]))
    return route_clusters(inst, clusters, met)


def algo_tomato(inst, met=None, k_nn=8, tau_frac=0.3, **kw):
    """TDA : ToMATo sur la densité de puissance des charges, puis découpe par capacité."""
    met = met or Metric(inst)
    n = len(met.T)
    D = met.dtt
    finite = D[np.isfinite(D) & (D > 0)]
    h = float(np.median(finite)) / 2 if finite.size else 1.0
    W = np.where(np.isfinite(D), np.exp(-(D / h) ** 2), 0.0)
    absd = np.array([abs(inst.D[t]) + 0.5 for t in met.T])
    rho = W @ absd
    nn = []
    for i in range(n):
        order = np.argsort(D[i])
        nn.append([j for j in order[1:k_nn + 1] if np.isfinite(D[i, j])])
    order = sorted(range(n), key=lambda i: -rho[i])
    parent = {}
    root_of = {}
    birth = {}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    tau = tau_frac * float(np.max(rho)) if n else 0.0
    for i in order:
        up = [j for j in nn[i] if j in parent and rho[j] > rho[i]]
        if not up:
            parent[i] = i
            birth[i] = rho[i]
            continue
        g = max(up, key=lambda j: rho[j])
        parent[i] = find(g)
        for j in up:
            a, c = find(parent[i]), find(j)
            if a == c:
                continue
            lo, hi = (a, c) if birth[a] < birth[c] else (c, a)
            if birth[lo] - rho[i] < tau:             # mode peu persistant : fusion
                parent[lo] = hi
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    home = _home(inst, met)
    clusters = []
    for r, ks in groups.items():
        # découpe par source la plus proche puis par capacité (balayage par distance à la source)
        by_s = {}
        for k in ks:
            by_s.setdefault(home[k], []).append(k)
        for s, kk in by_s.items():
            kk.sort(key=lambda k: met.dst[s][k])
            cur, P = [], 0.0
            for k in kk:
                Dk = inst.D[met.T[k]]
                if cur and not _feasible_group(inst, met, s, cur + [k], P + Dk):
                    clusters.append((s, [met.T[x] for x in cur]))
                    cur, P = [], 0.0
                cur.append(k)
                P += Dk
            if cur:
                clusters.append((s, [met.T[x] for x in cur]))
    clusters.sort(key=lambda c: -len(c[1]))
    return route_clusters(inst, clusters, met)


ALGOS = {'random': algo_random, 'voronoi': algo_voronoi, 'sweep': algo_sweep, 'savings': algo_savings,
         'mergetree': algo_mergetree, 'tomato': algo_tomato}


def run_all(inst, names=None, seed=0):
    """{algo: (Builder, temps)} ; la métrique est partagée (son temps est compté une fois par algo qui l'utilise)."""
    import time
    out = {}
    t = time.perf_counter()
    met = Metric(inst)
    t_met = time.perf_counter() - t
    for name in names or ALGOS:
        t = time.perf_counter()
        b = ALGOS[name](inst, met=met, seed=seed)
        dt = time.perf_counter() - t + (t_met if name in ('sweep', 'savings', 'mergetree', 'tomato') else 0.0)
        out[name] = (b, dt)
    return out
