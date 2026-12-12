"""
Expérience 8 : branch-and-price sur les départs.

Maître (une variable λ_f par départ valide f de la source r) :
    min Σ c_f λ_f
    Σ_{f∋t} λ_f = 1      charge t      (dual π_t libre)
    Σ_{f∋w} λ_f ≤ 1      transit w     (μ_w ≤ 0)
    Σ_{f∈F_r} λ_f ≤ n_r  source r      (σ_r ≤ 0)
    −C_r ≤ Σ_{f∈F_r} P_f λ_f ≤ C_r    (α_r ≤ 0, β_r ≥ 0)
    Σ_{f∋a} λ_f ≥ 1      arc a imposé par le branchement (δ_a ≥ 0)
Ses solutions entières sont exactement les réseaux acceptés par verify.py.
Sa relaxation est bien plus forte que celle du modèle compact : elle ne mélange
que des départs qui respectent CHACUN leurs limites.

Génération de colonnes : on résout le maître restreint (LP), on lit les duaux,
chaque source cherche un départ de coût réduit négatif (pricing.py, en
parallèle). Borne valide à CHAQUE itération (dualité lagrangienne) :
    LB = Σπ + Σμ + Σ_r (n_r σ_r + C_r α_r − C_r β_r) + Σδ + Σ_r n_r min(0, rc*_r)
avec rc*_r une borne inférieure prouvée du coût réduit minimal de r.

Branchement : sur l'arc a dont le flot Σ_{f∋a} λ_f est le plus fractionnaire :
fils « a interdit » (retiré du pricing et des colonnes) et fils « a imposé »
(ligne Σ_{f∋a} λ_f ≥ 1 dont le dual devient un prix sur l'arc). Si tous les
flots d'arcs sont entiers, la solution du maître est entière.
Parcours meilleur d'abord ; un PLNE sur les colonnes générées (price-and-branch)
fournit régulièrement des solutions.
"""
import heapq
import itertools
import math
import time
from concurrent.futures import ThreadPoolExecutor

import gurobipy as gp
from gurobipy import GRB
import networkx as nx

from nep.common import gurobi_env, certify
from nep.bnp.pricing import Pricer, Column, valid_column
from nep.models import milp_compact

EPS = 1e-6


class Master:
    def __init__(self, red, env, big=None):
        self.red = red
        m = gp.Model('master', env=env)
        m.Params.OutputFlag = 0
        m.Params.Method = 1
        self.m = m
        big = big or 10.0 * max(l['L'] for l in red.lim.values()) * 2
        self.big = big
        self.art = {t: m.addVar(obj=big) for t in red.T}
        self.cov = {t: m.addConstr(self.art[t] == 1) for t in red.T}
        self.tr = {w: m.addConstr(gp.LinExpr() <= 1) for w in red.W}
        self.nf = {r: m.addConstr(gp.LinExpr() <= red.lim[r]['n']) for r in red.R}
        self.cp = {r: m.addConstr(gp.LinExpr() <= red.lim[r]['C']) for r in red.R}
        self.cm = {r: m.addConstr(gp.LinExpr() >= -red.lim[r]['C']) for r in red.R}
        self.forced_rows = {}
        self.cols, self.vars, self.keys = [], [], {}
        self.arc_cols = {}
        m.update()

    def add(self, col):
        if col.key in self.keys:
            return False
        c = gp.Column()
        for t in col.loads:
            c.addTerms(1.0, self.cov[t])
        for w in col.transits:
            if w in self.tr:
                c.addTerms(1.0, self.tr[w])
        c.addTerms(1.0, self.nf[col.r])
        c.addTerms(col.power, self.cp[col.r])
        c.addTerms(col.power, self.cm[col.r])
        for a in col.arcs:
            if a in self.forced_rows:
                c.addTerms(1.0, self.forced_rows[a])
        v = self.m.addVar(obj=col.cost, lb=0, ub=GRB.INFINITY, column=c)
        self.keys[col.key] = len(self.cols)
        self.cols.append(col)
        self.vars.append(v)
        for a in col.arcs:
            self.arc_cols.setdefault(a, []).append(len(self.cols) - 1)
        return True

    def set_node(self, forbidden, forced):
        for i, col in enumerate(self.cols):
            self.vars[i].UB = 0.0 if any(a in forbidden for a in col.arcs) else GRB.INFINITY
        for a in forced:
            if a not in self.forced_rows:
                expr = gp.quicksum(self.vars[i] for i in self.arc_cols.get(a, []))
                self.forced_rows[a] = self.m.addConstr(expr >= 1)
        for a, row in self.forced_rows.items():
            row.RHS = 1.0 if a in forced else 0.0
        self.m.update()

    def solve_lp(self):
        self.m.optimize()
        return self.m.Status == GRB.OPTIMAL

    def duals(self):
        return {'pi': {t: c.Pi for t, c in self.cov.items()}, 'mu': {w: c.Pi for w, c in self.tr.items()},
                'sigma': {r: c.Pi for r, c in self.nf.items()}, 'alpha': {r: c.Pi for r, c in self.cp.items()},
                'beta': {r: c.Pi for r, c in self.cm.items()},
                'delta': {a: c.Pi for a, c in self.forced_rows.items() if c.RHS > 0.5}}

    def constant(self, d):
        red = self.red
        return (sum(d['pi'].values()) + sum(d['mu'].values())
                + sum(red.lim[r]['n'] * d['sigma'][r] + red.lim[r]['C'] * (d['alpha'][r] - d['beta'][r]) for r in red.R)
                + sum(d['delta'].values()))

    def rc(self, col, d):
        return (col.cost - sum(d['pi'].get(t, 0.0) for t in col.loads) - sum(d['mu'].get(w, 0.0) for w in col.transits)
                - d['sigma'][col.r] - (d['alpha'][col.r] + d['beta'][col.r]) * col.power
                - sum(d['delta'].get(a, 0.0) for a in col.arcs))

    def arc_flows(self):
        flows = {}
        for i, v in enumerate(self.vars):
            val = v.X
            if val > EPS:
                for a in self.cols[i].arcs:
                    flows[a] = flows.get(a, 0.0) + val
        return flows

    def artificial(self):
        return sum(v.X for v in self.art.values())

    def integer(self, time_limit, threads, cutoff=None):
        """PLNE sur les colonnes générées (price-and-branch) : renvoie (valeur, colonnes choisies)."""
        m = self.m.copy()
        m.Params.OutputFlag = 0
        m.Params.TimeLimit = time_limit
        m.Params.Threads = threads
        m.Params.MIPGap = 1e-6
        vs = m.getVars()
        n_art = len(self.art)
        for v in vs[:n_art]:
            v.UB = 0.0
        for v in vs[n_art:]:
            v.UB = 1.0
            v.VType = GRB.BINARY
        for row in m.getConstrs()[-len(self.forced_rows):] if self.forced_rows else []:
            row.RHS = 0.0
        if cutoff is not None:
            m.Params.Cutoff = cutoff
        m.optimize()
        if m.SolCount == 0:
            return None, None
        chosen = [self.cols[i - n_art] for i, v in enumerate(vs) if i >= n_art and v.X > 0.5]
        val = m.ObjVal
        m.dispose()
        return val, chosen


class BranchAndPrice:
    def __init__(self, inst, red=None, threads=4, log=None, price_time=20.0, smoothing=0.5):
        self.inst = inst
        self.red = red or milp_compact.reduce_instance(inst)
        self.threads = threads
        self.log = log or (lambda *a: None)
        self.env = gurobi_env(threads)
        self.master = Master(self.red, self.env)
        self.penvs = {r: gurobi_env(1) for r in self.red.R}
        self.pricers = {r: Pricer(self.red, r, self.penvs[r]) for r in self.red.R}
        self.pool = ThreadPoolExecutor(max_workers=max(1, min(threads, len(self.red.R))))
        self.price_time = price_time
        self.alpha = smoothing
        self.UB, self.best = math.inf, None
        self.stats = {'iterations': 0, 'columns': 0, 'nodes': 0, 'pricings': 0, 'not_proven': 0, 'time_pricing': 0.0,
                      'root_lb': None, 'root_lp': None, 'root_time': None, 'lb_traj': []}
        self.t0 = time.perf_counter()

    # ---------- colonnes initiales
    def add_trees(self, trees):
        red = self.red
        ks = milp_compact.start_arcs(red, trees)
        children = {}
        for k in ks:
            i, j = red.arcs[k]
            children.setdefault(i, []).append(k)
        n = 0
        for r in red.R:
            for kh in children.get(r, []):
                arcs, stack = [kh], [red.arcs[kh][1]]
                while stack:
                    u = stack.pop()
                    for k in children.get(u, []):
                        arcs.append(k)
                        stack.append(red.arcs[k][1])
                col = Column(red, r, arcs)
                if valid_column(red, col):
                    n += self.master.add(col)
        return n

    def add_paths(self):
        """Un départ « plus court chemin » par charge et par source qui l'atteint."""
        red = self.red
        Rset = set(red.R)
        n = 0
        for r in red.R:
            H = red.G.subgraph([v for v in red.G if v == r or v not in Rset])
            dist, paths = nx.single_source_dijkstra(H, r, cutoff=red.lim[r]['L'], weight='weight')
            for t in red.T:
                if t not in paths or abs(red.D[t]) > red.lim[r]['P']:
                    continue
                p = paths[t]
                arcs = [red.index.get((a, b)) for a, b in zip(p, p[1:])]
                if None in arcs:
                    continue
                col = Column(red, r, arcs)
                if valid_column(red, col):
                    n += self.master.add(col)
        return n

    # ---------- pricing parallèle
    def price_all(self, d, heuristic, time_limit):
        def job(r):
            kappa = d['alpha'][r] + d['beta'][r]
            return r, self.pricers[r].price(d['pi'], d['mu'], kappa, d['sigma'][r], d['delta'], time_limit=time_limit,
                                            heuristic=heuristic)
        t = time.perf_counter()
        res = dict(self.pool.map(job, self.red.R))
        self.stats['time_pricing'] += time.perf_counter() - t
        self.stats['pricings'] += len(res)
        return res

    @staticmethod
    def mix(a, b, w):
        out = {}
        for key in a:
            out[key] = {k: w * a[key].get(k, 0.0) + (1 - w) * b[key].get(k, 0.0) for k in set(a[key]) | set(b[key])}
        return out

    def lagrangian_bound(self, d, bounds):
        return self.master.constant(d) + sum(self.red.lim[r]['n'] * min(0.0, bounds[r]) for r in self.red.R)

    def column_generation(self, node_lb, deadline):
        """CG au noeud courant. Renvoie (lb, convergé, valeur LP)."""
        best_lb, center = node_lb, None
        while time.perf_counter() < deadline:
            self.stats['iterations'] += 1
            if not self.master.solve_lp():
                return math.inf, True, math.inf
            z = self.master.m.ObjVal
            d_lp = self.master.duals()
            # 1) pricing heuristique aux duaux du LP
            res = self.price_all(d_lp, heuristic=True, time_limit=min(2.0, max(0.1, deadline - time.perf_counter())))
            added = self._add(res, d_lp)
            if added:
                continue
            # 2) pricing exact aux duaux lissés (Wentges)
            d = self.mix(center, d_lp, self.alpha) if center is not None and self.alpha > 0 else d_lp
            tl = min(self.price_time, max(0.1, deadline - time.perf_counter()))
            res = self.price_all(d, heuristic=False, time_limit=tl)
            bounds = {r: b for r, (b, cols) in res.items()}
            proven = all(b > -math.inf for b in bounds.values())
            self.stats['not_proven'] += sum(1 for r, (b, c) in res.items() if self.pricers[r].m.Status != GRB.OPTIMAL)
            if proven:
                lb = self.lagrangian_bound(d, bounds)
                if lb > best_lb:
                    best_lb, center = lb, d
                elif center is None:
                    center = d
                self.stats['lb_traj'].append((round(time.perf_counter() - self.t0, 2), best_lb, z))
            added = self._add(res, d_lp)
            if best_lb >= self.UB - 1e-4:
                return best_lb, True, z
            if not added:
                if d is not d_lp:
                    # mauvais prix : on repasse aux duaux du LP
                    res = self.price_all(d_lp, heuristic=False, time_limit=tl)
                    bounds = {r: b for r, (b, cols) in res.items()}
                    if all(b > -math.inf for b in bounds.values()):
                        lb = self.lagrangian_bound(d_lp, bounds)
                        best_lb = max(best_lb, lb)
                    if self._add(res, d_lp):
                        continue
                if all(self.pricers[r].m.Status == GRB.OPTIMAL for r in self.red.R):
                    return best_lb, True, z
                return best_lb, False, z
        return best_lb, False, self.master.m.ObjVal if self.master.m.Status == GRB.OPTIMAL else None

    def _add(self, res, d):
        n = 0
        for r, (b, cols) in res.items():
            for rc_val, arcs in cols:
                col = Column(self.red, r, arcs)
                if self.master.rc(col, d) < -1e-6 and valid_column(self.red, col):
                    n += self.master.add(col)
        self.stats['columns'] = len(self.master.cols)
        return n

    # ---------- solutions
    def trees_of(self, cols):
        arcs = [k for c in cols for k in c.arcs]
        return milp_compact.arcs_to_trees(self.red, arcs)

    def try_integer(self, time_limit):
        val, cols = self.master.integer(time_limit, self.threads, cutoff=self.UB - 1e-4 if self.UB < math.inf else None)
        if cols is not None and val < self.UB - 1e-6:
            trees = self.trees_of(cols)
            cert = certify(self.inst, trees)
            if cert['feasible']:
                self.UB, self.best = cert['J'], trees
                self.log(f"  UB {self.UB:.4f} (PLNE sur {len(self.master.cols)} colonnes)")

    def set_ub(self, trees):
        cert = certify(self.inst, trees)
        if cert['feasible'] and cert['J'] < self.UB:
            self.UB, self.best = cert['J'], trees

    # ---------- arbre de branchement
    def run(self, time_limit=900.0, ip_every=20, max_nodes=10 ** 6):
        deadline = self.t0 + time_limit
        self.add_paths()
        root = (-math.inf, 0, frozenset(), frozenset())
        heap = [root]
        counter = itertools.count(1)
        global_lb = -math.inf
        status = 'TIME_LIMIT'
        while heap and time.perf_counter() < deadline and self.stats['nodes'] < max_nodes:
            lb_parent, _, forb, forc = heapq.heappop(heap)
            global_lb = min([lb_parent] + [h[0] for h in heap]) if heap else lb_parent
            if lb_parent >= self.UB - 1e-4:
                continue
            self.stats['nodes'] += 1
            for r, p in self.pricers.items():
                p.set_forbidden(forb)
            self.master.set_node(forb, forc)
            lb, conv, z = self.column_generation(lb_parent, deadline)
            if self.stats['nodes'] == 1:
                self.stats['root_lb'], self.stats['root_lp'], self.stats['root_time'] = lb, z, time.perf_counter() - self.t0
                self.stats['root_converged'] = conv
                self.try_integer(min(60.0, max(1.0, deadline - time.perf_counter())))
            if lb >= self.UB - 1e-4 or lb == math.inf:
                continue
            if not conv:
                # pas convergé (temps) : on remet le noeud pour la borne globale et on s'arrête
                heapq.heappush(heap, (lb, next(counter), forb, forc))
                break
            flows = self.master.arc_flows()
            frac = [(abs(v - 0.5), a) for a, v in flows.items() if EPS < v < 1 - EPS]
            if self.master.artificial() > EPS:
                continue                       # noeud infaisable
            if not frac:
                cols = [self.master.cols[i] for i, v in enumerate(self.master.vars) if v.X > 0.5]
                trees = self.trees_of(cols)
                self.set_ub(trees)
                continue
            a = min(frac)[1]
            heapq.heappush(heap, (lb, next(counter), forb | {a}, forc))
            heapq.heappush(heap, (lb, next(counter), forb, forc | {a}))
            if self.stats['nodes'] % ip_every == 0:
                self.try_integer(min(30.0, max(1.0, deadline - time.perf_counter())))
        if heap:
            global_lb = min(h[0] for h in heap)
            if self.UB - global_lb < 1e-4 * max(1, self.UB):
                status = 'OPTIMAL'
        else:
            global_lb = self.UB
            status = 'OPTIMAL' if self.UB < math.inf else 'INFEASIBLE'
        self.stats['time'] = time.perf_counter() - self.t0
        return {'status': status, 'UB': self.UB, 'LB': global_lb, 'trees': self.best, **self.stats}

    def close(self):
        self.pool.shutdown(wait=False)
        for p in self.pricers.values():
            p.m.dispose()
        self.master.m.dispose()
        for e in self.penvs.values():
            e.dispose()
        self.env.dispose()
