"""
Expérience 5 : division du problème en PLNE plus petits.

1. Régions. Chaque charge va à sa source la plus proche (Voronoi). Une source
   dont la cellule a plus de q charges est découpée en secteurs angulaires
   (balayage) de q charges au plus. Chaque région reçoit une part du budget de
   sa source : n_k départs (au moins ⌈|D_k|/P⌉, le reste au prorata des
   charges) et une capacité C_k ∝ |D_k|, avec Σ n_k ≤ n_r et Σ C_k ≤ C_r.
   Les noeuds non sources sont partagés : chacun va à la région de la charge la
   plus proche. Les régions sont donc disjointes.
2. Un petit PLNE par région (couverture souple : une charge non desservie coûte
   M), résolus EN PARALLÈLE. Comme les régions sont disjointes et que les
   budgets se partagent, l'union des solutions respecte toutes les contraintes ;
   seules des charges peuvent rester non couvertes (solution partielle).
   C'est une RESTRICTION du problème : elle donne une borne supérieure, jamais
   une borne inférieure.
3. (option) PLNE global final, démarré à chaud avec l'union, pour recoller les
   frontières et couvrir les charges restantes.
Sous-modèle : 'compact' (aucune symétrie), 'naive' (symétrie K! des départs),
'naive_head' (naïf avec départs indexés par leur tête : symétrie supprimée).
"""
import math
import time
from concurrent.futures import ThreadPoolExecutor

import networkx as nx
import numpy as np

from nep.common import Instance, source_distances, gurobi_env, certify
from nep.models import milp_compact

PENALTY = 1000.0


def sub_instance(inst: Instance, source, nodes, lim):
    G = inst.G.subgraph(set(nodes) | {source}).copy()
    T = [t for t in inst.T if t in G]
    sub = Instance(name=inst.name + f"_r{source}", path=inst.path, infeasible_folder=False, G=G,
                   nodes_df=inst.nodes_df, R=[source], T=T,
                   W=[v for v in G if v != source and v not in set(T)], D={t: inst.D[t] for t in T},
                   lim={source: lim})
    return sub


def make_regions(inst: Instance, q=30):
    Lmax = max(l['L'] for l in inst.lim.values())
    dist = source_distances(inst, cutoff=Lmax + 1e-6)
    home = {}
    for t in inst.T:
        cands = [(dist[s].get(t, math.inf), s) for s in inst.R]
        d, s = min(cands)
        home[t] = s if math.isfinite(d) else min(inst.R, key=lambda s: math.hypot(
            inst.G.nodes[s]['pos'][0] - inst.G.nodes[t]['pos'][0], inst.G.nodes[s]['pos'][1] - inst.G.nodes[t]['pos'][1]))
    regions = []
    for s in inst.R:
        ts = [t for t in inst.T if home[t] == s]
        if not ts:
            continue
        k = max(1, math.ceil(len(ts) / q))
        sx, sy = inst.G.nodes[s]['pos']
        ang = {t: math.atan2(inst.G.nodes[t]['pos'][1] - sy, inst.G.nodes[t]['pos'][0] - sx) for t in ts}
        ts.sort(key=ang.get)
        if k > 1:
            gaps = [((ang[ts[(i + 1) % len(ts)]] - ang[ts[i]]) % (2 * math.pi), i) for i in range(len(ts))]
            st = (max(gaps)[1] + 1) % len(ts)
            ts = ts[st:] + ts[:st]
        chunks = [ts[i * len(ts) // k:(i + 1) * len(ts) // k] for i in range(k)]
        lim = inst.lim[s]
        absd = [abs(sum(inst.D[t] for t in c)) for c in chunks]
        need = [max(1, math.ceil(a / lim['P'] - 1e-9)) for a in absd]
        rest = lim['n'] - sum(need)
        nk = list(need)
        if rest > 0:
            w = np.array([len(c) for c in chunks], dtype=float)
            extra = np.floor(rest * w / w.sum()).astype(int)
            for i in range(k):
                nk[i] += int(extra[i])
        tot = sum(absd) or 1.0
        for i, c in enumerate(chunks):
            Ck = lim['C'] * (absd[i] / tot) if k > 1 else lim['C']
            Ck = max(Ck, min(lim['C'], absd[i]))
            regions.append({'source': s, 'loads': c, 'lim': {'C': Ck, 'P': lim['P'], 'L': lim['L'], 'n': max(1, nk[i])}})
    # partage des noeuds : chaque noeud non source va à la région de la charge la plus proche
    Rset = set(inst.R)
    H = inst.G.subgraph([v for v in inst.G if v not in Rset])
    owner = {}
    for i, reg in enumerate(regions):
        for t in reg['loads']:
            owner[t] = i
    _, paths = nx.multi_source_dijkstra(H, set(owner), weight='weight')
    for i, reg in enumerate(regions):
        reg['nodes'] = set()
    for v, p in paths.items():
        regions[owner[p[0]]]['nodes'].add(v)
    # budgets : le total par source ne doit pas dépasser n_r (les minimums peuvent déborder)
    for s in inst.R:
        regs = [r for r in regions if r['source'] == s]
        while sum(r['lim']['n'] for r in regs) > inst.lim[s]['n']:
            big = max(regs, key=lambda r: r['lim']['n'])
            if big['lim']['n'] <= 1:
                break
            big['lim']['n'] -= 1
    return regions


def solve_sub(sub: Instance, model='compact', time_limit=60, threads=1, start=None, env=None):
    """PLNE à couverture souple sur une sous-instance. Renvoie {source: arêtes}, charges non couvertes, statut."""
    from gurobipy import GRB
    own = env is None
    env = env or gurobi_env(threads)
    try:
        if model == 'compact':
            red = milp_compact.reduce_instance(sub)
            if not red.T:
                return {s: [] for s in sub.R}, list(sub.T), 'EMPTY', 0.0
            m, x, g, p = milp_compact.build(red, env=env, soft=PENALTY)
            if start:
                ks = set(milp_compact.start_arcs(red, start))
                xs = x.tolist()
                for k in ks:
                    xs[k].Start = 1.0
            m.Params.TimeLimit = max(0.5, time_limit)
            m.Params.Threads = threads
            m.Params.MIPGap = 1e-6
            m.optimize()
            if m.SolCount == 0:
                return {s: [] for s in sub.R}, list(sub.T), m.Status, math.inf
            used = [k for k, v in enumerate(x.X) if v > 0.5]
            trees = milp_compact.arcs_to_trees(red, used)
            st = m.Status
            lb = m.ObjBound
            m.dispose()
        else:
            from nep.models import milp_naive
            from nep.common import trees_from_arcs
            from nep.heuristics.voronoi_steiner import prune_leaves
            m, X, Y, slots = milp_naive.build(sub, env=env, symmetry='head' if model == 'naive_head' else None,
                                              soft=PENALTY)
            if start:
                milp_naive.apply_start(sub, X, Y, slots, start, partial=True)
            m.Params.TimeLimit = max(0.5, time_limit)
            m.Params.Threads = threads
            m.Params.MIPGap = 1e-6
            m.optimize()
            if m.SolCount == 0:
                return {s: [] for s in sub.R}, list(sub.T), m.Status, math.inf
            arcs = [a for key in X for a, var in X[key].items() if var.X > 0.5]
            trees = trees_from_arcs(sub, arcs)
            keep = set(sub.T) | set(sub.R)
            trees = {s: prune_leaves(e, keep) if e else [] for s, e in trees.items()}
            st = m.Status
            lb = m.ObjBound
            m.dispose()
        covered = {v for e in trees.values() for ed in e for v in ed}
        unc = [t for t in sub.T if t not in covered]
        return trees, unc, st, lb
    finally:
        if own:
            env.dispose()


def decompose_solve(inst: Instance, model='compact', final=False, time_limit=300, threads=3, q=30, sub_time=60,
                    log=None):
    t0 = time.perf_counter()
    regions = make_regions(inst, q=q)
    subs = [sub_instance(inst, r['source'], r['nodes'], r['lim']) for r in regions]
    envs = [gurobi_env(1) for _ in range(threads)]
    import threading
    lock = threading.Lock()
    free_envs = list(envs)

    def job(sub):
        with lock:
            e = free_envs.pop()
        try:
            remaining = time_limit * (0.5 if final else 0.95) - (time.perf_counter() - t0)
            return solve_sub(sub, model=model, time_limit=min(sub_time, max(1.0, remaining)), threads=1, env=e)
        finally:
            with lock:
                free_envs.append(e)
    with ThreadPoolExecutor(max_workers=threads) as pool:
        results = list(pool.map(job, subs))
    for e in envs:
        e.dispose()
    trees = {s: [] for s in inst.R}
    n_opt = 0
    from gurobipy import GRB
    for (tr, unc, st, lb), reg in zip(results, regions):
        for s, e in tr.items():
            trees[s].extend(e)
        n_opt += st == GRB.OPTIMAL
    t_dec = time.perf_counter() - t0
    cert = certify(inst, trees)
    out = {'n_regions': len(regions), 'region_sizes': [len(r['loads']) for r in regions], 'regions_optimal': n_opt,
           'time_decomp': t_dec, 'union_J': cert['J'], 'union_coverage': cert['coverage'],
           'union_violations': cert['n_violations'], 'union_feasible': cert['feasible']}
    if not final:
        out.update(trees=trees, cert=cert, J=cert['J'], status='HEURISTIC' if cert['feasible'] else 'PARTIAL',
                   time=time.perf_counter() - t0, LB=None)
        return out
    r = milp_compact.solve(inst, time_limit=time_limit, threads=threads, start=trees, partial=True,
                           t_offset=time.perf_counter() - t0)
    r.update(out)
    r['time'] = time.perf_counter() - t0
    return r
