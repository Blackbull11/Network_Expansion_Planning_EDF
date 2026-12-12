"""
PLNE NAÏF « indexé par départ » (expérience 3a), sans aucune optimisation :
pas de réduction du graphe, pas de borne serrée, pas de brisure de symétrie,
paramètres Gurobi par défaut.

Pour chaque source s et chaque emplacement de départ k = 1..n_s (8) :
    x[s,k,a] ∈ {0,1}  arc a = (i, j) utilisé par le départ (s, k)
    y[s,k,v] ∈ {0,1}  noeud v dans le départ (s, k)
    f[s,k,a] ≥ 0      flot (connexité : chaque noeud du départ reçoit 1 unité)
    min Σ ℓ_a x[s,k,a]
    Σ_{s,k} y[s,k,t] = 1   (charge)        Σ_{s,k} y[s,k,w] ≤ 1   (transit)
    x(δ⁻(v))[s,k] = y[s,k,v]                (un seul arc entrant par noeud du départ)
    x(δ⁺(s))[s,k] ≤ 1                        (une seule tête par départ)
    x[s,k,(i,j)] ≤ y[s,k,i]                  (un arc part d'un noeud du départ)
    f(δ⁻(v)) − f(δ⁺(v)) = y[s,k,v],  f ≤ N x (connexité à la source)
    Σ_a ℓ_a x[s,k,a] ≤ L        |Σ_v D_v y[s,k,v]| ≤ P        |Σ_k Σ_v D_v y[s,k,v]| ≤ C

Options de brisure de symétrie (expérience 6) :
    'order' : le départ k n'est utilisé que si le départ k−1 l'est ;
    'lex'   : 'order' + têtes en ordre croissant (rang du voisin de tête) ;
    'head'  : un emplacement par VOISIN h de s (le départ est identifié par sa
              tête), plus Σ_h used_h ≤ n_s : plus aucune symétrie.
"""
import math
import time

import gurobipy as gp
from gurobipy import GRB
import networkx as nx

from nep.common import Instance, certify, trees_from_arcs, gurobi_env
from nep.heuristics.voronoi_steiner import prune_leaves


def slots_of(inst: Instance, symmetry=None):
    """Liste des emplacements (s, k, tête imposée ou None)."""
    slots = []
    Rset = set(inst.R)
    for s in inst.R:
        if symmetry == 'head':
            for h in sorted(inst.G[s]):
                if h not in Rset:
                    slots.append((s, h, h))
        else:
            for k in range(inst.lim[s]['n']):
                slots.append((s, k, None))
    return slots


def build(inst: Instance, env=None, symmetry=None, relax=False, soft=None):
    G = inst.G
    Rset = set(inst.R)
    loads = set(inst.T)
    N = G.number_of_nodes()
    m = gp.Model('naive', env=env)
    vt = GRB.CONTINUOUS if relax else GRB.BINARY
    slots = slots_of(inst, symmetry)
    arcs_all = [(u, v) for u, v in G.edges] + [(v, u) for u, v in G.edges]
    X, Y, F = {}, {}, {}
    obj = []
    for (s, k, hd) in slots:
        A = [(i, j) for i, j in arcs_all if j not in Rset and (i == s or i not in Rset)]
        if hd is not None:
            A = [(i, j) for i, j in A if i != s or j == hd]
        V = [v for v in G if v not in Rset]
        x = {a: m.addVar(vtype=vt, ub=1) for a in A}
        f = {a: m.addVar(lb=0, ub=N) for a in A}
        y = {v: m.addVar(vtype=vt, ub=1) for v in V}
        X[s, k], F[s, k], Y[s, k] = x, f, y
        inn = {v: [] for v in V}
        out = {v: [] for v in V}
        out[s] = []
        for a in A:
            inn[a[1]].append(a)
            out[a[0]].append(a)
        for v in V:
            m.addConstr(gp.quicksum(x[a] for a in inn[v]) == y[v])
            m.addConstr(gp.quicksum(f[a] for a in inn[v]) - gp.quicksum(f[a] for a in out[v]) == y[v])
        m.addConstr(gp.quicksum(x[a] for a in out[s]) <= 1)
        for a in A:
            if a[0] != s:
                m.addConstr(x[a] <= y[a[0]])
            m.addConstr(f[a] <= N * x[a])
        lim = inst.lim[s]
        m.addConstr(gp.quicksum(G[i][j]['weight'] * x[i, j] for i, j in A) <= lim['L'])
        pw = gp.quicksum(inst.D[t] * y[t] for t in inst.T)
        m.addConstr(pw <= lim['P'])
        m.addConstr(pw >= -lim['P'])
        obj += [G[i][j]['weight'] * x[i, j] for i, j in A]
    slacks = []
    for v in G:
        if v in Rset:
            continue
        e = gp.quicksum(Y[key][v] for key in Y)
        if v in loads and soft is not None:
            u = m.addVar(lb=0, ub=1)
            slacks.append(u)
            e = e + u
        m.addConstr(e == 1 if v in loads else e <= 1)
    for s in inst.R:
        keys = [(ss, k) for (ss, k, _) in slots if ss == s]
        tot = gp.quicksum(inst.D[t] * Y[key][t] for key in keys for t in inst.T)
        m.addConstr(tot <= inst.lim[s]['C'])
        m.addConstr(tot >= -inst.lim[s]['C'])
        used = {key: gp.quicksum(X[key][a] for a in X[key] if a[0] == s) for key in keys}
        if symmetry == 'head':
            m.addConstr(gp.quicksum(used.values()) <= inst.lim[s]['n'])
        if symmetry in ('order', 'lex'):
            for k1, k2 in zip(keys, keys[1:]):
                m.addConstr(used[k1] >= used[k2])
        if symmetry == 'lex':
            nb = sorted(h for h in G[s] if h not in Rset)
            rank = {h: i + 1 for i, h in enumerate(nb)}
            H = {key: gp.quicksum(rank[a[1]] * X[key][a] for a in X[key] if a[0] == s) for key in keys}
            big = len(nb) + 1
            for k1, k2 in zip(keys, keys[1:]):
                # si k2 est utilisé, sa tête est de rang strictement supérieur à celle de k1
                m.addConstr(H[k2] >= H[k1] + 1 - big * (1 - used[k2]))
    m.setObjective(gp.quicksum(obj) + (soft * gp.quicksum(slacks) if soft is not None else 0), GRB.MINIMIZE)
    m.update()
    return m, X, Y, slots


def apply_start(inst, X, Y, slots, trees, partial=True):
    """Place chaque départ de la solution de départ dans un emplacement libre de sa source."""
    Rset = set(inst.R)
    n = 0
    free = {}
    for (s, k, hd) in slots:
        free.setdefault(s, []).append((k, hd))
    for s, edges in trees.items():
        if not edges:
            continue
        T = nx.Graph()
        T.add_edges_from(edges)
        if s not in T:
            continue
        parent = dict(nx.bfs_predecessors(T, s))
        heads = [h for h in T[s]]
        for h in heads:
            cands = [kh for kh in free.get(s, []) if kh[1] in (None, h)]
            if not cands:
                continue
            k, hd = cands[0]
            free[s].remove((k, hd))
            sub = nx.node_connected_component(T.subgraph([v for v in T if v != s]), h)
            for v in sub:
                a = (parent[v], v)
                if a in X[s, k]:
                    X[s, k][a].Start = 1.0
                if v in Y[s, k]:
                    Y[s, k][v].Start = 1.0
            n += 1
    if not partial:
        for key in X:
            for var in X[key].values():
                if var.Start != 1.0:
                    var.Start = 0.0
    return n


def solve(inst: Instance, time_limit=900, threads=4, start=None, partial=True, symmetry=None, env=None,
          params=None, relax=False) -> dict:
    t0 = time.perf_counter()
    own_env = env is None
    env = env or gurobi_env(threads)
    m, X, Y, slots = build(inst, env=env, symmetry=symmetry, relax=relax)
    res = {'n_vars': m.NumVars, 'n_cons': m.NumConstrs, 'n_slots': len(slots)}
    m.Params.Threads = threads
    m.Params.MIPGap = 1e-6
    m.Params.MIPGapAbs = 1e-4
    for k, v in (params or {}).items():
        setattr(m.Params, k, v)
    if start:
        res['start_feeders'] = apply_start(inst, X, Y, slots, start, partial=partial)
    t_build = time.perf_counter() - t0
    m.Params.TimeLimit = max(1.0, time_limit - t_build)
    traj = []
    first = []

    def cb(model, where):
        if where == GRB.Callback.MIPSOL:
            t = time.perf_counter() - t0
            obj = model.cbGet(GRB.Callback.MIPSOL_OBJ)
            if not first:
                first.append((t, obj))
            traj.append((round(t, 3), obj, model.cbGet(GRB.Callback.MIPSOL_OBJBND)))
    m.optimize(cb if not relax else None)
    res.update(time_build=t_build, time=time.perf_counter() - t0, gurobi_status=m.Status,
               nodes=getattr(m, 'NodeCount', 0) if not relax else 0, first_sol=first[0] if first else None, traj=traj[-30:])
    if relax:
        res['LB'] = m.ObjVal if m.Status == GRB.OPTIMAL else None
        res['status'] = 'LP'
    elif m.Status == GRB.INFEASIBLE:
        res.update(status='INFEASIBLE', proof='milp', J=None, LB=math.inf)
    elif m.SolCount > 0:
        arcs = [a for key in X for a, var in X[key].items() if var.X > 0.5]
        trees = trees_from_arcs(inst, arcs)
        keep = set(inst.T) | set(inst.R)
        trees = {s: prune_leaves(e, keep) if e else [] for s, e in trees.items()}
        cert = certify(inst, trees)
        res.update(trees=trees, cert=cert, J=cert['J'], J_model=m.ObjVal, LB=m.ObjBound,
                   gap=max(0.0, (cert['J'] - m.ObjBound) / cert['J']) if cert['J'] > 0 else 0)
        res['status'] = 'INVALID' if not cert['feasible'] else ('OPTIMAL' if m.Status == GRB.OPTIMAL else 'FEASIBLE')
    else:
        res.update(status='NO_SOLUTION', J=None, LB=m.ObjBound)
    if own_env:
        m.dispose()
        env.dispose()
    return res
