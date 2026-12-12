"""
Expérience 2 : tests de faisabilité par niveaux, du plus grossier au plus fin.
Chaque niveau est une RELAXATION du problème : si elle est infaisable,
l'instance est prouvée infaisable. Si elle est faisable, on ne sait rien
(sauf au niveau 6, où une solution trouvée et validée par verify.py prouve la
faisabilité).

N1  Agrégé (puissance)   |Σ_t D_t| <= Σ_s min(C_s, n_s · P_s)
                         (D_t < 0 pour les producteurs en été : la charge nette)
N2  Distance             toute charge est à moins de L de au moins une source
                         (plus court chemin qui ne traverse pas une autre source)
N3  Transport (LP)       chaque charge est répartie (fractionnairement) entre les
                         sources qui l'atteignent, et chaque source respecte
                         |Σ D_t a_ts| <= min(C_s, n_s · P_s)
N3i Affectation entière  idem avec a_ts binaire (une charge = une source)
N4  Bin packing des départs, avec conflits de longueur : chaque charge va dans un
    départ (s, k), k <= n_s, avec |Σ D| <= P par départ, |Σ D| <= C par source,
    et deux charges t, t' ne peuvent partager un départ de s si
    (d(s,t) + d(s,t') + d(t,t')) / 2 > L  (tout arbre contenant s, t, t' est au
    moins aussi long que la demi-somme des trois distances).
N5  Relaxation continue (LP) du modèle compact complet (voir milp_compact.py).
N6  PLNE compact en mode faisabilité (Gurobi, temps limité) : prouve la
    faisabilité (solution vérifiée) ou l'infaisabilité.
"""
import itertools
import math
import time

import gurobipy as gp
from gurobipy import GRB
import networkx as nx

from nep.common import Instance, source_distances, gurobi_env

TOL = 1e-6


def supply(inst, s):
    l = inst.lim[s]
    return min(l['C'], l['n'] * l['P'])


def level1(inst: Instance) -> dict:
    net = sum(inst.D.values())
    sup = sum(supply(inst, s) for s in inst.R)
    return {'ok': abs(net) <= sup + TOL, 'net': net, 'supply': sup, 'ratio': abs(net) / sup}


def level2(inst: Instance, dist=None) -> dict:
    dist = dist or source_distances(inst, cutoff=max(l['L'] for l in inst.lim.values()) + TOL)
    far = [t for t in inst.T if not any(t in dist[s] and dist[s][t] <= inst.lim[s]['L'] + TOL for s in inst.R)]
    dmax = max(min((dist[s].get(t, math.inf) for s in inst.R), default=math.inf) for t in inst.T)
    return {'ok': not far, 'far': far, 'max_min_dist': dmax}


def reach_sets(inst, dist):
    return {t: [s for s in inst.R if dist[s].get(t, math.inf) <= inst.lim[s]['L'] + TOL] for t in inst.T}


def level3(inst: Instance, dist, integer=False, env=None, time_limit=60) -> dict:
    reach = reach_sets(inst, dist)
    if any(not r for r in reach.values()):
        return {'ok': False, 'status': 'unreachable'}
    m = gp.Model(env=env)
    m.Params.TimeLimit = time_limit
    a = {(t, s): m.addVar(vtype=GRB.BINARY if integer else GRB.CONTINUOUS, ub=1) for t in inst.T for s in reach[t]}
    for t in inst.T:
        m.addConstr(gp.quicksum(a[t, s] for s in reach[t]) == 1)
    for s in inst.R:
        e = gp.quicksum(inst.D[t] * a[t, s] for t in inst.T if (t, s) in a)
        m.addConstr(e <= supply(inst, s))
        m.addConstr(e >= -supply(inst, s))
    m.optimize()
    return _status(m)


def _status(m):
    if m.Status == GRB.INFEASIBLE:
        return {'ok': False, 'status': 'infeasible'}
    if m.SolCount > 0:
        return {'ok': True, 'status': 'feasible'}
    return {'ok': None, 'status': f'unknown({m.Status})'}


def level4(inst: Instance, dist, env=None, time_limit=120) -> dict:
    """Bin packing des départs avec conflits de longueur (relaxation : pas de réseau)."""
    reach = reach_sets(inst, dist)
    if any(not r for r in reach.values()):
        return {'ok': False, 'status': 'unreachable'}
    G = inst.G
    Rset = set(inst.R)
    H = G.subgraph([v for v in G if v not in Rset])
    Lmax = max(l['L'] for l in inst.lim.values())
    # distances entre charges (sans traverser de source), coupées à L
    dtt = {t: nx.single_source_dijkstra_path_length(H, t, cutoff=Lmax, weight='weight') for t in inst.T}
    m = gp.Model(env=env)
    m.Params.TimeLimit = time_limit
    y = {}
    for t in inst.T:
        for s in reach[t]:
            for k in range(min(inst.lim[s]['n'], len(inst.T))):
                y[t, s, k] = m.addVar(vtype=GRB.BINARY)
    for t in inst.T:
        m.addConstr(gp.quicksum(y[t, s, k] for s in reach[t] for k in range(min(inst.lim[s]['n'], len(inst.T)))) == 1)
    n_conf = 0
    for s in inst.R:
        L, P = inst.lim[s]['L'], inst.lim[s]['P']
        ts = [t for t in inst.T if s in reach[t]]
        K = min(inst.lim[s]['n'], len(inst.T))
        # paires en conflit pour s
        conf = []
        for t, u in itertools.combinations(ts, 2):
            dtu = dtt[t].get(u, math.inf)
            if (dist[s][t] + dist[s][u] + dtu) / 2 > L + TOL:
                conf.append((t, u))
        n_conf += len(conf)
        aggregated = len(conf) * K > 200_000          # trop de paires : forme agrégée (plus faible, toujours valide)
        nbr = {}
        for t, u in conf:
            nbr.setdefault(t, []).append(u)
            nbr.setdefault(u, []).append(t)
        for k in range(K):
            e = gp.quicksum(inst.D[t] * y[t, s, k] for t in ts)
            m.addConstr(e <= P)
            m.addConstr(e >= -P)
            if aggregated:
                for t, us in nbr.items():
                    m.addConstr(gp.quicksum(y[u, s, k] for u in us) <= len(us) * (1 - y[t, s, k]))
            else:
                for t, u in conf:
                    m.addConstr(y[t, s, k] + y[u, s, k] <= 1)
        tot = gp.quicksum(inst.D[t] * y[t, s, k] for t in ts for k in range(K))
        m.addConstr(tot <= inst.lim[s]['C'])
        m.addConstr(tot >= -inst.lim[s]['C'])
        # brisure de symétrie : départ k utilisé avant k+1 (en nombre de charges)
        for k in range(K - 1):
            m.addConstr(gp.quicksum(y[t, s, k] for t in ts) >= gp.quicksum(y[t, s, k + 1] for t in ts))
    m.Params.MIPFocus = 1
    m.optimize()
    r = _status(m)
    r['conflicts'] = n_conf
    return r


def level1b(inst: Instance) -> dict:
    """N1b agrégé, avec le degré des sources : un départ commence à un voisin distinct de la
    source, donc une source de degré d a au plus min(n_s, d) départs :
        |Σ_t D_t| <= Σ_s min(C_s, min(n_s, deg_s) · P_s)."""
    Rset = set(inst.R)
    net = sum(inst.D.values())
    deg = {s: sum(1 for h in inst.G[s] if h not in Rset) for s in inst.R}
    sup = sum(min(inst.lim[s]['C'], min(inst.lim[s]['n'], deg[s]) * inst.lim[s]['P']) for s in inst.R)
    return {'ok': abs(net) <= sup + TOL, 'net': net, 'supply': sup, 'ratio': abs(net) / sup if sup else math.inf,
            'deg': list(deg.values())}


def level3b(inst: Instance) -> dict:
    """N3b flot maximal avec capacités de noeuds (hiver : toutes les demandes >= 0).
    Un noeud appartient à un seul départ, qui transporte au plus P : chaque noeud non source
    laisse passer au plus P ; chaque source fournit au plus min(C, n·P). Si le flot maximal
    est inférieur à la demande, l'instance est infaisable ; la coupe minimale montre le goulot."""
    if any(d < 0 for d in inst.D.values()):
        return {'ok': None, 'status': 'not_applicable'}
    G, R = inst.G, set(inst.R)
    P = min(inst.lim[s]['P'] for s in inst.R)
    H = nx.DiGraph()
    for v in G:
        if v in R:
            l = inst.lim[v]
            H.add_edge('SRC', ('i', v), capacity=min(l['C'], l['n'] * l['P']))
            H.add_edge(('i', v), ('o', v))
        else:
            H.add_edge(('i', v), ('o', v), capacity=P)
            if inst.D.get(v, 0) > 0:
                H.add_edge(('o', v), 'SNK', capacity=inst.D[v])
    for u, v in G.edges:
        if v not in R:
            H.add_edge(('o', u), ('i', v))
        if u not in R:
            H.add_edge(('o', v), ('i', u))
    val, (S, T) = nx.minimum_cut(H, 'SRC', 'SNK')
    dem = sum(inst.D.values())
    bott = [n[1] for n in S if n != 'SRC' and n[0] == 'i' and ('o', n[1]) in T]
    heads = sum(1 for b in bott if any(s in R for s in G[b]))
    return {'ok': val >= dem - TOL, 'flow': val, 'demand': dem, 'bottleneck': len(bott), 'bottleneck_heads': heads}


def level6_exclusive(inst: Instance, dist=None, time_limit=60, env=None, groups=1):
    """
    N6x « charges exclusives » : pour chaque source s, les charges que SEULE s atteint (à moins de L)
    doivent être couvertes par s seule, avec ses min(n_s, deg) départs de longueur L et de puissance P,
    en pouvant traverser n'importe quel noeud de sa boule et embarquer d'autres charges (facultatives,
    leur puissance compte alors). C'est une relaxation (autres sources et disjonction avec leurs
    départs ignorées) : si ce petit PLNE est infaisable, l'instance est prouvée infaisable.
    Renvoie {'ok': False, 'source': s} dès qu'une source échoue.
    """
    from nep.models import milp_compact
    from gurobipy import GRB
    Lmax = max(l['L'] for l in inst.lim.values())
    dist = dist or source_distances(inst, cutoff=Lmax + 1e-6)
    reach = reach_sets(inst, dist)
    res = {'ok': True, 'checked': 0, 'unknown': 0}
    Rset = set(inst.R)
    for s in inst.R:
        excl = [t for t in inst.T if reach[t] == [s]]
        if not excl:
            continue
        ball = [v for v in dist[s] if v not in Rset or v == s]
        G = inst.G.subgraph(ball).copy()
        T = [t for t in inst.T if t in G]
        sub = Instance(name=inst.name + f'_x{s}', path=inst.path, infeasible_folder=False, G=G, nodes_df=inst.nodes_df,
                       R=[s], T=T, W=[v for v in G if v != s and v not in set(T)], D={t: inst.D[t] for t in T},
                       lim={s: dict(inst.lim[s])})
        red = milp_compact.reduce_instance(sub)
        if red.missing_loads and any(t in excl for t in red.missing_loads):
            return {'ok': False, 'source': s, 'status': 'reach'}
        soft = {t: 0.0 for t in red.T if t not in set(excl)}
        m, x, g, p = milp_compact.build(red, env=env, soft=soft)
        m.Params.TimeLimit = time_limit
        m.Params.SolutionLimit = 1
        m.Params.MIPFocus = 1
        m.optimize()
        res['checked'] += 1
        if m.Status == GRB.INFEASIBLE:
            m.dispose()
            return {'ok': False, 'source': s, 'exclusive': len(excl), 'status': 'infeasible', 'checked': res['checked']}
        if m.SolCount == 0:
            res['unknown'] += 1
        m.dispose()
    if res['unknown']:
        res['ok'] = None
    return res


def level6_groups(inst: Instance, dist=None, group_time=20, budget=300, env=None, max_size=2):
    """
    N6g « groupes de sources » : pour chaque groupe G de 1 ou 2 sources qui partagent des charges,
    les charges atteignables SEULEMENT par des sources de G doivent être couvertes par G, avec toutes
    leurs limites, dans l'union des boules de G (autres charges facultatives). Relaxation : si un
    groupe est infaisable, l'instance est prouvée infaisable.
    """
    import itertools
    from nep.models import milp_compact
    from gurobipy import GRB
    t0 = time.perf_counter()
    Lmax = max(l['L'] for l in inst.lim.values())
    dist = dist or source_distances(inst, cutoff=Lmax + 1e-6)
    reach = reach_sets(inst, dist)
    Rset = set(inst.R)
    groups = [(s,) for s in inst.R]
    if max_size >= 2:
        share = {}
        for t, rs in reach.items():
            for a, b in itertools.combinations(sorted(rs), 2):
                share[(a, b)] = share.get((a, b), 0) + 1
        groups += sorted(share, key=lambda p: -share[p])
    res = {'ok': True, 'checked': 0, 'unknown': 0, 'groups': len(groups)}
    for G_ in groups:
        if time.perf_counter() - t0 > budget:
            res['ok'] = None
            res['budget_exhausted'] = True
            break
        gs = set(G_)
        hard = [t for t in inst.T if reach[t] and set(reach[t]) <= gs]
        if not hard:
            continue
        nodes = set(gs)
        for s in G_:
            nodes |= {v for v in dist[s] if v not in Rset}
        G = inst.G.subgraph(nodes).copy()
        T = [t for t in inst.T if t in G]
        sub = Instance(name=inst.name + '_g', path=inst.path, infeasible_folder=False, G=G, nodes_df=inst.nodes_df,
                       R=sorted(gs), T=T, W=[v for v in G if v not in gs and v not in set(T)],
                       D={t: inst.D[t] for t in T}, lim={s: dict(inst.lim[s]) for s in gs})
        red = milp_compact.reduce_instance(sub)
        if any(t in set(hard) for t in red.missing_loads):
            return {**res, 'ok': False, 'group': list(G_), 'status': 'reach'}
        soft = {t: 0.0 for t in red.T if t not in set(hard)}
        m, x, g, p = milp_compact.build(red, env=env, soft=soft)
        m.Params.TimeLimit = group_time
        m.Params.SolutionLimit = 1
        m.Params.MIPFocus = 1
        m.optimize()
        res['checked'] += 1
        st = m.Status
        m.dispose()
        if st == GRB.INFEASIBLE:
            return {**res, 'ok': False, 'group': list(G_), 'hard_loads': len(hard), 'status': 'infeasible',
                    'time': time.perf_counter() - t0}
        if st != GRB.SOLUTION_LIMIT and st != GRB.OPTIMAL:
            res['unknown'] += 1
    if res['unknown']:
        res['ok'] = None
    res['time'] = time.perf_counter() - t0
    return res
