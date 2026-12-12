"""
PLNE compact enrichi (expériences 6 et 9).

compact_plus : modèle compact +
  - coupes à la racine (cuts.root_lp : de base, dirigées, de capacité sur les
    groupes H0) ajoutées comme contraintes ;
  - « backloop » heuristique : un fil LNS (lns.py) tourne EN PARALLÈLE du
    branch-and-bound. Il part de la meilleure solution connue, récupère chaque
    nouvelle solution entière de Gurobi (callback MIPSOL) et lui renvoie ses
    améliorations (callback MIPNODE, cbSetSolution) : le solveur élague mieux,
    le LNS repart de meilleurs points ;
  - heuristique d'arrondi aux noeuds (option) : construction gloutonne guidée par
    la relaxation du noeud (arcs à forte valeur LP favorisés), injectée si complète.
"""
import math
import threading
import time

import gurobipy as gp
from gurobipy import GRB
import networkx as nx
import numpy as np

from nep.models import milp_compact
from nep.common import certify, gurobi_env


def full_vectors(red, trees):
    """(x, g, p) complets d'une solution, sur les arcs du modèle réduit (None si non représentable)."""
    ks = milp_compact.start_arcs(red, trees)
    nA = len(red.arcs)
    x = np.zeros(nA)
    g = np.zeros(nA)
    p = np.zeros(nA)
    children = {}
    for k in ks:
        x[k] = 1.0
        children.setdefault(red.arcs[k][0], []).append(k)

    def dfs(k):
        j = red.arcs[k][1]
        gl, pw = red.ell[k], red.D.get(j, 0.0) if j in set(red.T) else 0.0
        for c in children.get(j, []):
            a, b = dfs(c)
            gl += a
            pw += b
        g[k], p[k] = gl, pw
        return gl, pw
    import sys
    sys.setrecursionlimit(100000)
    for r in red.R:
        for k in children.get(r, []):
            dfs(k)
    return x, g, p


class Backloop:
    """État partagé entre le callback Gurobi et le fil LNS."""

    def __init__(self, inst, red, x, g, p):
        self.inst, self.red = inst, red
        self.x, self.g, self.p = x.tolist(), g.tolist(), p.tolist()
        self.lock = threading.Lock()
        self.pending = None           # (J, trees) proposé par le LNS
        self.incumbent = math.inf     # meilleure valeur connue de Gurobi
        self.from_milp = None         # dernière solution de Gurobi pour le LNS
        self.injected = 0
        self.recorder = None
        self.rounding = False
        self.round_every = 200
        self.last_round = -1
        self.ext_lb = -math.inf       # borne externe (génération de colonnes en parallèle)
        self.closed_by_ext = False

    def __call__(self, model, where):
        if self.recorder is not None:
            self.recorder(model, where)
        if where == GRB.Callback.MIP and self.ext_lb > -math.inf:
            ub = model.cbGet(GRB.Callback.MIP_OBJBST)
            if ub - self.ext_lb <= 1e-4 + 1e-6 * abs(ub):
                self.closed_by_ext = True
                model.terminate()
        if where == GRB.Callback.MIPSOL:
            obj = model.cbGet(GRB.Callback.MIPSOL_OBJ)
            with self.lock:
                if obj < self.incumbent - 1e-9:
                    self.incumbent = obj
                    xv = model.cbGetSolution(self.x)
                    used = [k for k, v in enumerate(xv) if v > 0.5]
                    self.from_milp = (obj, used)
        elif where == GRB.Callback.MIPNODE and model.cbGet(GRB.Callback.MIPNODE_STATUS) == GRB.OPTIMAL:
            prop = None
            with self.lock:
                if self.pending is not None and self.pending[0] < self.incumbent - 1e-6:
                    prop = self.pending
                self.pending = None
            if prop is not None:
                xv, gv, pv = full_vectors(self.red, prop[1])
                model.cbSetSolution(self.x, xv.tolist())
                model.cbSetSolution(self.g, gv.tolist())
                model.cbSetSolution(self.p, pv.tolist())
                val = model.cbUseSolution()
                if val < GRB.INFINITY:
                    self.injected += 1
            elif self.rounding:
                n = int(model.cbGet(GRB.Callback.MIPNODE_NODCNT))
                if n == 0 or n // self.round_every > self.last_round:
                    self.last_round = n // self.round_every
                    rel = model.cbGetNodeRel(self.x)
                    trees = lp_rounding(self.inst, self.red, rel)
                    if trees is not None:
                        c = certify(self.inst, trees)
                        if c['feasible'] and c['J'] < self.incumbent - 1e-6:
                            with self.lock:
                                self.pending = (c['J'], trees)


def lp_rounding(inst, red, rel):
    """Construction gloutonne guidée par le LP : poids d'arête ℓ·(1.05 − x_LP) pour chercher les chemins,
    contraintes vérifiées avec les vraies longueurs (initial.Builder)."""
    from nep.heuristics.initial import Builder
    bias = {}
    for k, v in enumerate(rel):
        i, j = red.arcs[k]
        path = red.G[i][j]['path']
        for a, b in zip(path, path[1:]):
            key = (min(a, b), max(a, b))
            bias[key] = max(bias.get(key, 0.0), v)
    b = Builder(inst, bias={e: 1.05 - v for e, v in bias.items()}, default_bias=1.05)
    loads = sorted(inst.T, key=lambda t: -max((rel[k] for k in red.inn.get(t, [])), default=0))
    b.repair(loads)
    if b.coverage() < 1.0:
        return None
    return b.trees()


def compact_plus(inst, time_limit=900, threads=4, start=None, cuts=True, backloop=True, rounding=False,
                 cut_time=None, lns_k=25, lns_sub_time=10.0, log=None, t_offset=0.0, extra_cuts=None,
                 params=None, cg_threads=0, cg_time=None, red=None, fixed_zero=None, precomputed_cuts=None,
                 lns_scales=None, lns_threads=1, lo=False, strong_cuts=False):
    from nep.heuristics.lns import LNS
    from nep.models import cuts as cutmod
    t0 = time.perf_counter() - t_offset
    env = gurobi_env(threads)
    red = red or milp_compact.reduce_instance(inst)
    res = {'n_arcs': len(red.arcs)}
    if red.missing_loads:
        res.update(status='INFEASIBLE', proof='reach', J=None, LB=math.inf, time=time.perf_counter() - t0)
        return res
    root_cuts = list(precomputed_cuts or [])
    if cuts and precomputed_cuts is None:
        ct = cut_time if cut_time is not None else min(120.0, 0.15 * time_limit)
        if strong_cuts:
            hist, root_cuts, xv, st = cutmod.root_lp(red, env, rounds=80, time_limit=ct, feeder_count=True, lo=lo,
                                                     both=True, max_cuts=10 ** 6)
        else:
            hist, root_cuts, xv, st = cutmod.root_lp(red, env, rounds=60, time_limit=ct)
        res['root_lp_first'] = hist[0][1] if hist else None
        res['root_lp_cuts'] = hist[-1][1] if hist else None
        res['n_root_cuts'] = len(root_cuts)
        res['time_cuts'] = time.perf_counter() - t0
        if st == GRB.INFEASIBLE:
            res.update(status='INFEASIBLE', proof='lp', J=None, LB=math.inf, time=time.perf_counter() - t0)
            env.dispose()
            return res
    m, x, g, p = milp_compact.build(red, env=env, basic_cuts=cuts, lo=lo)
    if root_cuts:
        cutmod.add_cut_rows(m, x, root_cuts)
    if extra_cuts:
        cutmod.add_cut_rows(m, x, extra_cuts)
    if fixed_zero:
        xs_ = x.tolist()
        for k in fixed_zero:
            xs_[k].UB = 0.0
        res['arcs_fixed'] = len(fixed_zero)
    m.Params.Threads = threads
    m.Params.MIPGap = 1e-6
    m.Params.MIPGapAbs = 1e-4
    for k, v in (params or {}).items():
        setattr(m.Params, k, v)
    best_start = None
    if start:
        c = certify(inst, start)
        complete = c['feasible']
        ks = set(milp_compact.start_arcs(red, start))
        xs = x.tolist()
        for k in range(len(red.arcs)):
            if k in ks:
                xs[k].Start = 1.0
            elif complete:
                xs[k].Start = 0.0
        res['start_J'], res['start_coverage'] = c['J'], c['coverage']
        best_start = start
    cb = Backloop(inst, red, x, g, p)
    cb.rounding = rounding
    rec = milp_compact.Recorder(t0)
    cb.recorder = rec
    stop = threading.Event()
    lns_thread = None
    lns_obj = None
    if backloop:
        lenv = gurobi_env(1)
        init = best_start or {s: [] for s in inst.R}
        lns_obj = LNS(inst, init, k=lns_k, sub_time=lns_sub_time, env=lenv, threads=lns_threads, scales=lns_scales)

        def on_improve(trees, J, unc):
            if not unc:
                with cb.lock:
                    if J < cb.incumbent - 1e-6:
                        cb.pending = (J, trees)

        def lns_loop():
            last_seen = None
            while not stop.is_set():
                # repartir de la meilleure solution de Gurobi si elle est meilleure
                with cb.lock:
                    fm = cb.from_milp
                if fm is not None and fm is not last_seen:
                    last_seen = fm
                    if fm[0] < lns_obj.J - 1e-6 or lns_obj.unc:
                        tr = milp_compact.arcs_to_trees(red, fm[1])
                        from nep.heuristics.lns import score
                        val, J, unc = score(inst, tr)
                        if val < lns_obj.val:
                            lns_obj.trees, lns_obj.val, lns_obj.J, lns_obj.unc = tr, val, J, unc
                try:
                    if lns_obj.step():
                        on_improve(lns_obj.trees, lns_obj.J, lns_obj.unc)
                except Exception:
                    pass
        lns_thread = threading.Thread(target=lns_loop, daemon=True)
        lns_thread.start()
    cg_thread, cg_out = None, {}
    if cg_threads > 0:
        from nep.bnp import branch_price as bp

        def cg_loop():
            try:
                B = bp.BranchAndPrice(inst, red=red, threads=cg_threads)
                B.add_paths()
                if best_start:
                    B.add_trees(best_start)
                deadline = t0 + (cg_time or time_limit) - 5
                lb, conv, z = B.column_generation(-math.inf, deadline)
                cg_out.update(cg_lb=lb, cg_converged=conv, cg_lp=z, cg_columns=len(B.master.cols),
                              cg_time=time.perf_counter() - t0)
                cb.ext_lb = max(cb.ext_lb, lb)
                B.close()
            except Exception as e:
                cg_out['cg_error'] = repr(e)
        cg_thread = threading.Thread(target=cg_loop, daemon=True)
        cg_thread.start()
    t_build = time.perf_counter() - t0
    m.Params.TimeLimit = max(1.0, time_limit - t_build)
    m.optimize(cb)
    stop.set()
    if cg_thread is not None:
        cg_thread.join(timeout=max(1.0, time_limit - (time.perf_counter() - t0)) if cb.closed_by_ext else 1.0)
        res.update(cg_out)
    if lns_thread is not None:
        lns_thread.join(timeout=lns_sub_time + 30)
    res.update(time_build=t_build, gurobi_status=m.Status, nodes=m.NodeCount, injected=cb.injected,
               first_sol=rec.first, traj=rec.traj[-30:],
               lns_moves=lns_obj.moves if lns_obj else 0, lns_improved=lns_obj.improved if lns_obj else 0)
    LB = m.ObjBound if m.Status != GRB.INFEASIBLE else math.inf
    if cg_out.get('cg_lb') is not None and cg_out['cg_lb'] > LB:
        res['lb_source'] = 'colonnes'
        LB = cg_out['cg_lb']
    cands = []
    if m.SolCount > 0:
        used = [k for k, v in enumerate(x.X) if v > 0.5]
        cands.append(milp_compact.arcs_to_trees(red, used))
    if lns_obj is not None and not lns_obj.unc:
        cands.append(lns_obj.trees)
    best, bc = None, None
    for tr in cands:
        c = certify(inst, tr)
        if c['feasible'] and (bc is None or c['J'] < bc['J']):
            best, bc = tr, c
    res['LB'] = LB
    if m.Status == GRB.INFEASIBLE:
        res.update(status='INFEASIBLE', proof='milp', J=None)
    elif best is not None:
        res.update(trees=best, cert=bc, J=bc['J'], gap=max(0.0, (bc['J'] - LB) / bc['J']))
        res['status'] = 'OPTIMAL' if (m.Status == GRB.OPTIMAL or bc['J'] - LB <= 1e-4 + 1e-6 * bc['J']) else 'FEASIBLE'
    else:
        res.update(status='NO_SOLUTION', J=None)
        if lns_obj is not None:
            res['partial_coverage'] = 1 - len(lns_obj.unc) / max(1, inst.n_loads)
            res['trees'] = lns_obj.trees
    res['time'] = time.perf_counter() - t0
    m.dispose()
    env.dispose()
    return res


def final_algorithm(inst, time_limit=900, threads=12, cg_threads=0, log=None):
    """
    Expérience 9 : l'algorithme le plus complet.
      1. dépistage (N1b agrégé avec degrés des sources, N2 distance) : preuve d'infaisabilité en ~0 s ;
      2. portefeuille de 5 heuristiques constructives, on garde la meilleure ;
      3. réparation LNS tant que des charges restent non couvertes (≤ 25 % du temps) ;
      4. PLNE compact + coupes (dirigées, capacité H0) + boucle heuristique LNS parallèle,
         démarré avec la meilleure solution ; en option, borne de génération de colonnes en parallèle.
    """
    from nep import feasibility as fz
    from nep.heuristics.lns import LNS
    from nep.methods import _best_init
    t0 = time.perf_counter()
    out = {}
    l1b = fz.level1b(inst)
    l2 = fz.level2(inst)
    out['screen_time'] = time.perf_counter() - t0
    if not l1b['ok'] or not l2['ok']:
        out.update(status='INFEASIBLE', proof='N1b' if not l1b['ok'] else 'N2', J=None, LB=math.inf,
                   time=time.perf_counter() - t0)
        return out
    a, start, c = _best_init(inst)
    out.update(init_algo=a, init_J=c['J'], init_coverage=c['coverage'], time_init=time.perf_counter() - t0)
    if c['coverage'] < 1.0:
        env = gurobi_env(1)
        L = LNS(inst, start, k=25, sub_time=10.0, env=env)
        L.run(time_limit=0.25 * time_limit - (time.perf_counter() - t0))
        start = L.trees
        c = certify(inst, start)
        env.dispose()
        out.update(repair_coverage=c['coverage'], repair_J=c['J'], time_repair=time.perf_counter() - t0)
    r = compact_plus(inst, time_limit=time_limit, threads=max(1, threads - cg_threads), start=start, cuts=True,
                     backloop=True, t_offset=time.perf_counter() - t0, cg_threads=cg_threads)
    r.update(out)
    if r.get('status') == 'NO_SOLUTION' and c['coverage'] > 0:
        r['partial_coverage'] = max(r.get('partial_coverage', 0), c['coverage'])
        if 'trees' not in r:
            r['trees'] = start
    r['time'] = time.perf_counter() - t0
    return r
