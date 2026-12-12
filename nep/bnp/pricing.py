"""
Sous-problème « un départ » (pricing), partagé par la relaxation lagrangienne
par départs (bounds.py) et le branch-and-price (branch_price.py).

Pour une source r et des prix (π_t sur les charges, μ_w ≤ 0 sur les transits,
κ_r sur la puissance, δ_a sur des arcs imposés), on cherche le départ VALIDE de
coût réduit minimal
    rc_f = c_f − Σ_{t∈f} (π_t + κ_r D_t) − Σ_{w∈f} μ_w − Σ_{a∈f} δ_a − σ_r
C'est un arbre de Steiner « à prix » (prize-collecting) avec budget de longueur
L_r et fenêtre de puissance [−P_r, P_r], NP-difficile mais petit : il vit dans
la boule de rayon L_r autour de r.

Modèle (un seul départ, donc pas d'indice) sur le graphe réduit :
    x_a ∈ {0,1}, y_v ∈ {0,1}, g_a ≥ 0 (longueur au-delà de a)
    Σ_{a∈δ⁺(r)} x_a = 1                     une seule tête
    x(δ⁻(v)) = y_v,  x_(i,j) ≤ y_i           arbre enraciné
    g(δ⁻(v)) − g(δ⁺(v)) = Σ_{δ⁻(v)} ℓ x,  ℓ x ≤ g ≤ U x   connexité, pas de cycle, longueur ≤ L_r
    −P_r ≤ Σ D_v y_v ≤ P_r
"""
import math
import time

import gurobipy as gp
from gurobipy import GRB
import numpy as np

TOL = 1e-9


class Column:
    __slots__ = ('r', 'arcs', 'cost', 'loads', 'transits', 'power', 'key')

    def __init__(self, red, r, arcs):
        self.r = r
        self.arcs = tuple(sorted(arcs))
        self.cost = float(sum(red.ell[k] for k in arcs))
        nodes = {red.arcs[k][1] for k in arcs}
        loads = set(red.T)
        self.loads = tuple(sorted(v for v in nodes if v in loads))
        self.transits = tuple(sorted(v for v in nodes if v not in loads))
        self.power = float(sum(red.D[t] for t in self.loads))
        self.key = (r, self.arcs)


def valid_column(red, col) -> bool:
    """Vérifie qu'une colonne est un départ valide de r (arbre, une tête, limites)."""
    lim = red.lim[col.r]
    heads = [k for k in col.arcs if red.arcs[k][0] == col.r]
    if len(heads) != 1:
        return False
    if col.cost > lim['L'] + 1e-6 or abs(col.power) > lim['P'] + 1e-6:
        return False
    indeg = {}
    for k in col.arcs:
        j = red.arcs[k][1]
        indeg[j] = indeg.get(j, 0) + 1
    if any(c > 1 for c in indeg.values()):
        return False
    nodes = set(indeg) | {col.r}
    for k in col.arcs:
        if red.arcs[k][0] not in nodes:
            return False
    # connexité depuis r
    children = {}
    for k in col.arcs:
        i, j = red.arcs[k]
        children.setdefault(i, []).append(j)
    seen, stack = {col.r}, [col.r]
    while stack:
        u = stack.pop()
        for v in children.get(u, []):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return len(seen) == len(nodes)


class Pricer:
    def __init__(self, red, r, env, threads=1, mcf=True):
        self.red, self.r = red, r
        lim = red.lim[r]
        self.L = lim['L']
        dr = red.dsrc[r]
        Rset = set(red.R)
        A = []
        for k, (i, j) in enumerate(red.arcs):
            if i == r:
                A.append(k)
            elif i not in Rset and i in dr and dr[i] + red.ell[k] <= self.L + 1e-6:
                A.append(k)
        self.A = A
        nodes = sorted({red.arcs[k][1] for k in A})
        self.nodes = nodes
        m = gp.Model(f'price_{r}', env=env)
        m.Params.OutputFlag = 0
        m.Params.Threads = threads
        m.Params.MIPGap = 1e-6
        m.Params.MIPGapAbs = 1e-6
        x = {k: m.addVar(vtype=GRB.BINARY) for k in A}
        U = {}
        for k in A:
            i, j = red.arcs[k]
            U[k] = self.L if i == r else self.L - dr[i]
        g = {k: m.addVar(lb=0, ub=U[k]) for k in A}
        y = {v: m.addVar(vtype=GRB.BINARY) for v in nodes}
        inn = {v: [] for v in nodes}
        out = {v: [] for v in nodes}
        heads = []
        for k in A:
            i, j = red.arcs[k]
            inn[j].append(k)
            if i == r:
                heads.append(k)
            else:
                out.setdefault(i, []).append(k)
        m.addConstr(gp.quicksum(x[k] for k in heads) == 1)
        for v in nodes:
            m.addConstr(gp.quicksum(x[k] for k in inn[v]) == y[v])
            m.addConstr(gp.quicksum(g[k] for k in inn[v]) - gp.quicksum(g[k] for k in out.get(v, []))
                        == gp.quicksum(red.ell[k] * x[k] for k in inn[v]))
            for k in out.get(v, []):
                m.addConstr(x[k] <= y[v])
        for k in A:
            m.addConstr(g[k] >= red.ell[k] * x[k])
            m.addConstr(g[k] <= U[k] * x[k])
        loads = [v for v in nodes if v in set(red.T)]
        if mcf:
            # multiflot : une unité de flot y_t de r vers chaque charge t, f^t_a <= x_a (LP bien plus fort)
            for t in loads:
                f = {k: m.addVar(lb=0, ub=1) for k in A}
                for v in nodes:
                    rhs = y[t] if v == t else 0
                    m.addConstr(gp.quicksum(f[k] for k in inn[v]) - gp.quicksum(f[k] for k in out.get(v, [])) == rhs)
                for k in A:
                    m.addConstr(f[k] <= x[k])
        m.addConstr(gp.quicksum(red.ell[k] * x[k] for k in A) <= self.L)
        pw = gp.quicksum(red.D[t] * y[t] for t in loads)
        m.addConstr(pw <= lim['P'])
        m.addConstr(pw >= -lim['P'])
        m.update()
        self.m, self.x, self.y, self.g = m, x, y, g
        self.loads = loads
        self.forbidden = set()

    def set_forbidden(self, arcs):
        arcs = set(arcs) & set(self.A)
        for k in self.forbidden - arcs:
            self.x[k].UB = 1
        for k in arcs:
            self.x[k].UB = 0
        self.forbidden = arcs

    def price(self, pi, mu, kappa=0.0, sigma=0.0, delta=None, time_limit=30.0, heuristic=False, cutoff=None,
              n_sols=10):
        """
        Renvoie (rc_bound, colonnes [(rc, arcs)]) : rc_bound est une borne inférieure prouvée du
        coût réduit minimal (−inf si rien n'est prouvé), les colonnes ont rc < cutoff.
        """
        red = self.red
        m = self.m
        for k in self.A:
            self.x[k].Obj = red.ell[k] - (delta.get(k, 0.0) if delta else 0.0)
        for v in self.nodes:
            if v in red.D and v in pi:
                self.y[v].Obj = -(pi[v] + kappa * red.D[v])
            else:
                self.y[v].Obj = -mu.get(v, 0.0)
        m.ObjCon = -sigma
        m.Params.TimeLimit = max(0.05, time_limit)
        m.Params.PoolSolutions = n_sols
        if heuristic:
            m.Params.SolutionLimit = n_sols
        else:
            m.Params.SolutionLimit = 2_000_000_000
        m.optimize()
        cols = []
        if m.SolCount > 0:
            thr = -1e-6 if cutoff is None else cutoff
            for s in range(m.SolCount):
                m.Params.SolutionNumber = s
                if m.PoolObjVal < thr:
                    arcs = [k for k in self.A if self.x[k].Xn > 0.5]
                    cols.append((m.PoolObjVal, arcs))
        if m.Status == GRB.OPTIMAL and not heuristic:
            bound = m.ObjBound
        elif m.Status in (GRB.TIME_LIMIT, GRB.SOLUTION_LIMIT, GRB.INTERRUPTED) and not heuristic:
            bound = m.ObjBound
        elif m.Status == GRB.INFEASIBLE:
            bound = math.inf
        else:
            bound = -math.inf
        return bound, cols
