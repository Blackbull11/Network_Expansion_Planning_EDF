"""
Expérience 8a : branch-and-bound « de manuel » sur le modèle compact.

Principe (Land & Doig, 1960) :
  - un noeud = des variables x_a fixées à 0 ou 1 ;
  - on résout la relaxation continue du noeud (LP) : sa valeur est une BORNE
    INFÉRIEURE de toutes les solutions du sous-arbre ;
  - élagage : LP infaisable, ou borne ≥ meilleure solution connue (UB) ;
  - si la solution LP est entière, c'est une solution : on met à jour UB ;
  - sinon on BRANCHE sur la variable la plus fractionnaire (x_a = 0 / x_a = 1) ;
  - parcours : en profondeur jusqu'à la première solution (plongée), puis
    meilleur d'abord (le noeud de plus petite borne), ce qui fait monter la
    borne globale = min des bornes des noeuds ouverts.
Rien d'autre : ni coupes, ni prétraitement, ni heuristiques primales. C'est ce
que Gurobi fait EN PLUS (branch-and-cut) qui explique l'écart mesuré.
"""
import heapq
import itertools
import math
import time

import numpy as np
import gurobipy as gp
from gurobipy import GRB

from nep.models import milp_compact
from nep.common import certify, gurobi_env

EPS = 1e-6


def textbook_bnb(inst, time_limit=300, threads=1, node_limit=10 ** 7):
    t0 = time.perf_counter()
    env = gurobi_env(threads)
    red = milp_compact.reduce_instance(inst)
    m, x, g, p = milp_compact.build(red, env=env, relax=True)
    m.Params.Method = 1          # simplexe dual : redémarrage à chaud entre noeuds
    m.Params.Presolve = 0
    xs = x.tolist()
    nA = len(xs)
    UB, best = math.inf, None
    counter = itertools.count()
    heap = [(-math.inf, 0, next(counter), ())]      # (borne, -profondeur, id, fixations)
    plunging = True
    nodes = 0
    fixed_prev = ()
    global_lb = -math.inf
    status = 'TIME_LIMIT'
    traj = []
    while heap:
        if time.perf_counter() - t0 > time_limit or nodes >= node_limit:
            break
        if plunging:
            # plongée : le noeud le plus profond
            idx = max(range(len(heap)), key=lambda i: (-heap[i][1], -heap[i][0]))
            node = heap.pop(idx)
            heapq.heapify(heap)
        else:
            node = heapq.heappop(heap)
        lb, negdepth, _, fixes = node
        if lb >= UB - 1e-4:
            continue
        nodes += 1
        for k, v in fixed_prev:
            xs[k].LB, xs[k].UB = 0.0, 1.0
        for k, v in fixes:
            xs[k].LB = xs[k].UB = float(v)
        fixed_prev = fixes
        m.optimize()
        if m.Status != GRB.OPTIMAL:
            continue
        z = m.ObjVal
        if z >= UB - 1e-4:
            continue
        xv = np.array(x.X)
        frac = np.abs(xv - np.round(xv))
        k = int(np.argmax(np.minimum(xv, 1 - xv)))
        if frac.max() < EPS:
            used = [a for a, v in enumerate(xv) if v > 0.5]
            trees = milp_compact.arcs_to_trees(red, used)
            c = certify(inst, trees)
            if c['feasible'] and c['J'] < UB:
                UB, best = c['J'], trees
                traj.append((time.perf_counter() - t0, UB))
                plunging = False
            continue
        d = -negdepth + 1
        for v in (1, 0):
            heapq.heappush(heap, (z, -d, next(counter), fixes + ((k, v),)))
    if not heap and best is not None:
        status, global_lb = 'OPTIMAL', UB
    elif not heap:
        status, global_lb = 'INFEASIBLE', math.inf
    else:
        global_lb = min(h[0] for h in heap)
    m.dispose()
    env.dispose()
    res = {'status': status if status != 'TIME_LIMIT' or best is None else 'FEASIBLE', 'J': UB if best else None,
           'LB': global_lb, 'nodes': nodes, 'time': time.perf_counter() - t0, 'traj': traj}
    if best is not None:
        res['trees'] = best
        res['cert'] = certify(inst, best)
        res['gap'] = max(0.0, (UB - global_lb) / UB)
    elif status == 'TIME_LIMIT':
        res['status'] = 'NO_SOLUTION'
    return res
