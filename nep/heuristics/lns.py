"""
LNS (Large Neighbourhood Search) par « fix-and-optimize » avec des sous-PLNE compacts.

État : une solution {source: arêtes}, éventuellement partielle (charges non couvertes).
Un pas :
  1. graine : une charge non couverte s'il en reste, sinon une charge au hasard ;
  2. voisinage : les k charges les plus proches de la graine ; on LIBÈRE tous les
     départs qui contiennent l'une d'elles (tous leurs noeuds), plus les noeuds
     libres de la zone ;
  3. sous-problème : les sources concernées gardent leurs départs fixés et
     reçoivent le budget restant (n_r − départs fixés, C_r − |P fixée|, borne
     prudente) ; PLNE compact à couverture souple (pénalité M par charge
     non couverte) démarré avec les départs libérés ;
  4. on accepte si J + M·(non couvertes) baisse.
Toutes les solutions intermédiaires respectent les contraintes ; verify.py juge
la solution finale.
"""
import math
import random
import time

import networkx as nx

from nep.common import Instance, gurobi_env, certify
from nep.decomposition import solve_sub, PENALTY, sub_instance

TOL = 1e-9


def feeders_of(inst, trees):
    """Liste de départs {s, head, nodes, edges, L, P} d'une solution."""
    out = []
    for s, edges in trees.items():
        if not edges:
            continue
        T = nx.Graph()
        T.add_edges_from(edges)
        if s not in T:
            continue
        T2 = T.copy()
        T2.remove_node(s)
        for h in T[s]:
            comp = nx.node_connected_component(T2, h)
            sub = T.subgraph(comp | {s})
            ed = list(nx.bfs_edges(sub, s))
            out.append({'s': s, 'head': h, 'nodes': set(comp), 'edges': ed,
                        'L': sum(inst.w(u, v) for u, v in ed),
                        'P': sum(inst.D.get(v, 0.0) for v in comp if v in inst.D)})
    return out


def score(inst, trees):
    covered = {v for e in trees.values() for ed in e for v in ed}
    unc = [t for t in inst.T if t not in covered]
    J = sum(inst.w(u, v) for e in trees.values() for u, v in e)
    return J + PENALTY * len(unc), J, unc


class LNS:
    def __init__(self, inst: Instance, trees, seed=0, k=25, sub_time=10.0, env=None, threads=1, scales=None):
        self.inst = inst
        self.rng = random.Random(seed)
        self.k = k
        self.sub_time = sub_time
        self.threads = threads
        self.scales = scales          # [(k, temps du sous-PLNE, poids)] : voisinages à plusieurs échelles
        self.scale_stats = {}         # k -> [mouvements, améliorations, gain en km]
        self.env = env or gurobi_env(1)
        Rset = set(inst.R)
        H = inst.G.subgraph([v for v in inst.G if v not in Rset])
        self.H = H
        self.Lmax = max(l['L'] for l in inst.lim.values())
        self.near = {}
        self.trees = {s: list(trees.get(s, [])) for s in inst.R}
        self.val, self.J, self.unc = score(inst, self.trees)
        self.hist = [(0.0, self.J, len(self.unc))]
        self.t0 = time.perf_counter()
        self.moves = self.improved = 0

    def nearest_loads(self, t, k=None):
        if t not in self.near:
            d = nx.single_source_dijkstra_path_length(self.H, t, cutoff=2 * self.Lmax, weight='weight')
            loads = sorted((dd, v) for v, dd in d.items() if v in self.inst.D)
            self.near[t] = [v for _, v in loads]
        return self.near[t][:k or self.k]

    def step(self):
        inst = self.inst
        repair = bool(self.unc)
        if self.scales:
            ks, ts, ws = zip(*self.scales)
            i = self.rng.choices(range(len(ks)), weights=ws)[0]
            k, sub_time = ks[i], ts[i]
        else:
            k, sub_time = self.k, self.sub_time
        self._k = k
        seed = self.rng.choice(self.unc) if self.unc else self.rng.choice(inst.T)
        zone_loads = set(self.nearest_loads(seed, k)) | {seed}
        feeders = feeders_of(inst, self.trees)
        if repair and self.rng.random() < 0.5:
            # réparation : on libère tous les départs des sources (1 ou 2 plus proches) qui atteignent la charge
            if not hasattr(self, 'dsrc'):
                from nep.common import source_distances
                self.dsrc = source_distances(inst, cutoff=self.Lmax + 1e-6)
            reach = sorted((self.dsrc[s][seed], s) for s in inst.R if seed in self.dsrc[s])
            for _, s in reach[:self.rng.choice([1, 2])]:
                for f in feeders:
                    if f['s'] == s:
                        zone_loads |= {v for v in f['nodes'] if v in inst.D}
        freed = [f for f in feeders if f['nodes'] & zone_loads]
        fixed = [f for f in feeders if not (f['nodes'] & zone_loads)]
        fixed_nodes = set().union(*[f['nodes'] for f in fixed]) if fixed else set()
        # zone : noeuds des départs libérés + noeuds libres à portée des charges de la zone
        zone = set().union(*[f['nodes'] for f in freed]) if freed else set()
        rad = {}
        for t in zone_loads:
            for v, d in nx.single_source_dijkstra_path_length(self.H, t, cutoff=self.Lmax * 0.6, weight='weight').items():
                rad[v] = min(rad.get(v, math.inf), d)
        zone |= {v for v in rad if v not in fixed_nodes}
        # sources concernées : celles des départs libérés + celles adjacentes à la zone
        srcs = {f['s'] for f in freed} | {s for s in inst.R if any(h in zone for h in inst.G[s])}
        if not srcs:
            return False
        G = inst.G.subgraph(zone | srcs).copy()
        T = [t for t in inst.T if t in zone]
        lim = {}
        for s in srcs:
            nf = sum(1 for f in fixed if f['s'] == s)
            pf = sum(f['P'] for f in fixed if f['s'] == s)
            l = inst.lim[s]
            lim[s] = {'C': max(0.0, l['C'] - abs(pf)), 'P': l['P'], 'L': l['L'], 'n': max(0, l['n'] - nf)}
        if all(lim[s]['n'] == 0 for s in srcs):
            return False
        sub = Instance(name=inst.name + '_lns', path=inst.path, infeasible_folder=False, G=G, nodes_df=inst.nodes_df,
                       R=sorted(srcs), T=T, W=[v for v in G if v not in srcs and v not in set(T)],
                       D={t: inst.D[t] for t in T}, lim=lim)
        start = {s: [] for s in srcs}
        for f in freed:
            start[f['s']].extend(f['edges'])
        old = sum(f['L'] for f in freed) + PENALTY * sum(1 for t in T if not any(t in f['nodes'] for f in freed))
        tl = sub_time * (2 if repair else 1)
        tr, unc, st, lb = solve_sub(sub, model='compact', time_limit=tl, threads=self.threads, start=start, env=self.env)
        new = sum(inst.w(u, v) for e in tr.values() for u, v in e) + PENALTY * len(unc)
        self.moves += 1
        stt = self.scale_stats.setdefault(k, [0, 0, 0.0])
        stt[0] += 1
        if new < old - 1e-6:
            trees = {s: [] for s in inst.R}
            for f in fixed:
                trees[f['s']].extend(f['edges'])
            for s, e in tr.items():
                trees[s].extend(e)
            val, J, unc_all = score(inst, trees)
            if val < self.val - 1e-6:
                stt[1] += 1
                stt[2] += self.val - val
                self.trees, self.val, self.J, self.unc = trees, val, J, unc_all
                self.improved += 1
                self.hist.append((time.perf_counter() - self.t0, J, len(unc_all)))
                return True
        return False

    def run(self, time_limit, stop=None, on_improve=None, max_fail=None):
        fails = 0
        while time.perf_counter() - self.t0 < time_limit:
            if stop is not None and stop.is_set():
                break
            try:
                ok = self.step()
            except Exception:
                ok = False
            if ok:
                fails = 0
                if on_improve:
                    on_improve(self.trees, self.J, self.unc)
            else:
                fails += 1
                if max_fail and fails >= max_fail and not self.unc:
                    break
        return self.trees
