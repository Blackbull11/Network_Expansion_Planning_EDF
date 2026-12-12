"""
Registre des méthodes lancées par campaign.py : nom -> fonction(inst, cfg) -> dict.
Chaque fonction renvoie au moins 'status' et, si une solution existe, 'trees' et
'cert' (certificat de verify.py) ; campaign.py enregistre le reste.
"""
import math
import time

from nep.common import certify, gurobi_env

REGISTRY = {}


def register(name):
    def deco(f):
        REGISTRY[name] = f
        return f
    return deco


# ------------------------------------------------------------------ E1 Voronoi + Steiner

def _heur(inst, trees, t0):
    cert = certify(inst, trees)
    return {'status': 'HEURISTIC', 'trees': trees, 'cert': cert, 'J': cert['J'], 'time': time.perf_counter() - t0,
            'n_struct_errors': cert['n_struct_errors']}


@register('voronoi_free')
def m_voronoi_free(inst, cfg):
    from nep.heuristics.voronoi_steiner import voronoi_free
    t0 = time.perf_counter()
    return _heur(inst, voronoi_free(inst), t0)


@register('voronoi_stopped')
def m_voronoi_stopped(inst, cfg):
    from nep.heuristics.voronoi_steiner import voronoi_stopped
    t0 = time.perf_counter()
    return _heur(inst, voronoi_stopped(inst, mode=cfg.get('mode', 'stop')), t0)


# ------------------------------------------------------------------ E3 PLNE

def _start(inst, cfg):
    if not cfg.get('warm'):
        return None, {}
    from nep.heuristics.voronoi_steiner import voronoi_stopped
    t0 = time.perf_counter()
    st = voronoi_stopped(inst)
    c = certify(inst, st)
    return st, {'start_J': c['J'], 'start_coverage': c['coverage'], 'start_violations': c['n_violations'],
                'time_start': time.perf_counter() - t0}


@register('naive')
def m_naive(inst, cfg):
    from nep.models import milp_naive
    t0 = time.perf_counter()
    st, info = _start(inst, cfg)
    tl = cfg['time_limit'] - (time.perf_counter() - t0)
    r = milp_naive.solve(inst, time_limit=tl, threads=cfg['threads'], start=st, partial=True,
                         symmetry=cfg.get('symmetry'))
    r.update(info)
    r['time'] = time.perf_counter() - t0
    return r


@register('compact')
def m_compact(inst, cfg):
    from nep.models import milp_compact
    t0 = time.perf_counter()
    st, info = _start(inst, cfg)
    r = milp_compact.solve(inst, time_limit=cfg['time_limit'], threads=cfg['threads'], start=st, partial=True,
                           basic_cuts=cfg.get('basic_cuts', False), t_offset=time.perf_counter() - t0)
    r.update(info)
    r['time'] = time.perf_counter() - t0
    return r


# ------------------------------------------------------------------ E2 faisabilité par niveaux

@register('feasibility')
def m_feasibility(inst, cfg):
    """Niveaux N1 à N5 (N6 = PLNE, lancé à part). Chaque niveau est évalué indépendamment."""
    import gurobipy as gp
    from gurobipy import GRB
    from nep import feasibility as fz
    from nep.models import milp_compact
    from nep.common import source_distances
    env = gurobi_env(cfg.get('threads', 1))
    out = {'status': 'HEURISTIC'}
    t = time.perf_counter()
    out['N1'] = fz.level1(inst)
    out['t_N1'] = time.perf_counter() - t
    t = time.perf_counter()
    dist = source_distances(inst, cutoff=max(l['L'] for l in inst.lim.values()) + 1e-6)
    out['N2'] = fz.level2(inst, dist)
    out['N2'].pop('far', None)
    out['t_N2'] = time.perf_counter() - t
    for key, kw in (('N3', {}), ('N3i', {'integer': True})):
        t = time.perf_counter()
        out[key] = fz.level3(inst, dist, env=env, **kw)
        out['t_' + key] = time.perf_counter() - t
    t = time.perf_counter()
    out['N4'] = fz.level4(inst, dist, env=env, time_limit=cfg.get('n4_time', 120))
    out['t_N4'] = time.perf_counter() - t
    t = time.perf_counter()
    red = milp_compact.reduce_instance(inst)
    if red.missing_loads:
        out['N5'] = {'ok': False, 'status': 'reach'}
    else:
        m, x, g, p = milp_compact.build(red, env=env, relax=True)
        m.Params.Method = 2
        m.Params.Crossover = 0
        m.optimize()
        st = m.Status
        out['N5'] = {'ok': False if st == GRB.INFEASIBLE else (True if st == GRB.OPTIMAL else None),
                     'status': st, 'lp': m.ObjVal if st == GRB.OPTIMAL else None}
        m.dispose()
    out['t_N5'] = time.perf_counter() - t
    first = next((k for k in ('N1', 'N2', 'N3', 'N3i', 'N4', 'N5') if out[k]['ok'] is False), None)
    out['proven_infeasible_by'] = first
    env.dispose()
    return out


@register('feasibility_b')
def m_feasibility_b(inst, cfg):
    from nep import feasibility as fz
    t = time.perf_counter()
    out = {'status': 'HEURISTIC', 'N1b': fz.level1b(inst)}
    out['t_N1b'] = time.perf_counter() - t
    t = time.perf_counter()
    out['N3b'] = fz.level3b(inst)
    out['t_N3b'] = time.perf_counter() - t
    return out


# ------------------------------------------------------------------ E4 bornes

@register('bounds')
def m_bounds(inst, cfg):
    from nep import bounds
    from nep.models import cuts, milp_compact
    from nep.common import load_solution
    env = gurobi_env(cfg.get('threads', 2))
    red = milp_compact.reduce_instance(inst)
    out = {'status': 'BOUND'}
    t = time.perf_counter()
    out['lp_compact'], out['t_lp_compact'] = bounds.lp_compact(red, env)
    out['lp_compact_basic'], out['t_lp_compact_basic'] = bounds.lp_compact(red, env, basic=True)
    t = time.perf_counter()
    hist, cs, xv, st = cuts.root_lp(red, env, rounds=60, time_limit=cfg.get('cut_time', 300))
    out['lp_cuts'] = hist[-1][1] if hist and hist[-1][1] is not None else None
    out['lp_cuts_hist'] = [(round(a, 2), b, c) for a, b, c in hist]
    out['n_cuts'] = len(cs)
    out['t_lp_cuts'] = time.perf_counter() - t
    if inst.n_loads <= cfg.get('naive_max_loads', 62):
        out['lp_naive'], out['t_lp_naive'] = bounds.lp_naive(inst, env, time_limit=300)
    ub = cfg.get('ub') or (out['lp_cuts'] * 1.1 if out['lp_cuts'] else 1e4)
    t = time.perf_counter()
    lr = bounds.LR1(red)
    out['lr1'], h, _ = lr.run(ub, iters=3000, time_limit=cfg.get('lr1_time', 60))
    out['t_lr1'] = time.perf_counter() - t
    out['lr1_iters'] = len(h)
    if cfg.get('lr2'):
        t = time.perf_counter()
        out['lr2'], h2, it2 = bounds.lr2_subgradient(red, ub, time_limit=cfg.get('lr2_time', 300), price_time=10,
                                                     threads=cfg.get('threads', 2))
        out['t_lr2'], out['lr2_iters'] = time.perf_counter() - t, it2
        out['lr2_hist'] = h2[-50:]
    if cfg.get('cg'):
        from nep.bnp import branch_price as bp
        t = time.perf_counter()
        B = bp.BranchAndPrice(inst, red=red, threads=cfg.get('threads', 2))
        B.add_paths()
        for algo in ('mergetree', 'voronoi', 'savings'):
            st = load_solution(f'init_{algo}', inst.name)
            if st:
                B.add_trees(st)
        lb, conv, z = B.column_generation(-math.inf, time.perf_counter() + cfg.get('cg_time', 600))
        out['cg_lb'], out['cg_converged'], out['cg_lp'] = lb, conv, z
        out['t_cg'] = time.perf_counter() - t
        out['cg_columns'] = len(B.master.cols)
        out['cg_traj'] = B.stats['lb_traj'][-40:]
        B.close()
    env.dispose()
    return out


# ------------------------------------------------------------------ E5 décomposition

@register('decomp')
def m_decomp(inst, cfg):
    from nep import decomposition
    return decomposition.decompose_solve(inst, model=cfg.get('model', 'compact'), final=cfg.get('final', False),
                                         time_limit=cfg['time_limit'], threads=cfg['threads'], q=cfg.get('q', 30),
                                         sub_time=cfg.get('sub_time', 60))


# ------------------------------------------------------------------ E6 / E9 PLNE compact enrichi

def _best_init(inst, names=('mergetree', 'savings', 'sweep', 'voronoi', 'tomato')):
    """Meilleure solution initiale : couverture maximale puis J minimal (recalculée, ~1 s)."""
    from nep.heuristics import initial
    out = initial.run_all(inst, names=list(names))
    best, key = None, None
    for a, (b, t) in out.items():
        c = certify(inst, b.trees())
        k = (-c['coverage'], c['J'])
        if key is None or k < key:
            best, key = (a, b.trees(), c), k
    return best


@register('compact_plus')
def m_compact_plus(inst, cfg):
    from nep import pipeline
    t0 = time.perf_counter()
    start = None
    info = {}
    if cfg.get('start') == 'best_init':
        a, start, c = _best_init(inst)
        info = {'init_algo': a, 'init_J': c['J'], 'init_coverage': c['coverage']}
    r = pipeline.compact_plus(inst, time_limit=cfg['time_limit'], threads=cfg['threads'], start=start,
                              cuts=cfg.get('cuts', True), backloop=cfg.get('backloop', True),
                              rounding=cfg.get('rounding', False), t_offset=time.perf_counter() - t0,
                              strong_cuts=cfg.get('strong_cuts', False), lo=cfg.get('lo', False))
    r.update(info)
    r['time'] = time.perf_counter() - t0
    return r


# ------------------------------------------------------------------ E7 initialisations

@register('init')
def m_init(inst, cfg):
    from nep.heuristics import initial
    from nep.common import save_solution
    out = {'status': 'HEURISTIC'}
    res = initial.run_all(inst, seed=cfg.get('seed', 0))
    for a, (b, t) in res.items():
        tr = b.trees()
        c = certify(inst, tr)
        save_solution(f'init_{a}', inst.name, tr)
        out[a] = {'J': c['J'], 'coverage': c['coverage'], 'feasible': c['feasible'], 'violations': c['n_violations'],
                  'time': t}
    return out


@register('compact_init')
def m_compact_init(inst, cfg):
    """PLNE compact (900 s ou cfg) démarré par la solution d'un algorithme d'initialisation donné."""
    from nep.models import milp_compact
    from nep.heuristics import initial
    t0 = time.perf_counter()
    algo = cfg.get('init')
    start, info = None, {}
    if algo:
        b = initial.ALGOS[algo](inst, seed=cfg.get('seed', 0))
        start = b.trees()
        c = certify(inst, start)
        info = {'init_J': c['J'], 'init_coverage': c['coverage'], 'time_init': time.perf_counter() - t0}
    r = milp_compact.solve(inst, time_limit=cfg['time_limit'], threads=cfg['threads'], start=start, partial=True,
                           t_offset=time.perf_counter() - t0)
    r.update(info)
    r['time'] = time.perf_counter() - t0
    return r


# ------------------------------------------------------------------ E8 B&B et B&P

@register('bnb')
def m_bnb(inst, cfg):
    from nep.bnp import bnb
    return bnb.textbook_bnb(inst, time_limit=cfg['time_limit'], threads=cfg.get('threads', 1))


@register('bp')
def m_bp(inst, cfg):
    from nep.bnp import branch_price as bp
    from nep.common import load_solution
    t0 = time.perf_counter()
    B = bp.BranchAndPrice(inst, threads=cfg['threads'], price_time=cfg.get('price_time', 20))
    if cfg.get('warm', True):
        for algo in ('mergetree', 'voronoi', 'savings', 'sweep'):
            st = load_solution(f'init_{algo}', inst.name)
            if st:
                B.add_trees(st)
                B.set_ub(st)
    r = B.run(time_limit=cfg['time_limit'] - (time.perf_counter() - t0))
    B.close()
    out = {k: v for k, v in r.items() if k != 'lb_traj'}
    out['lb_traj'] = r.get('lb_traj', [])[-40:]
    out['J'] = r['UB'] if r['UB'] < math.inf else None
    if r.get('trees'):
        out['cert'] = certify(inst, r['trees'])
        out['gap'] = max(0.0, (r['UB'] - r['LB']) / r['UB'])
    elif r['status'] != 'INFEASIBLE':
        out['status'] = 'NO_SOLUTION'
    out['time'] = time.perf_counter() - t0
    return out


# ------------------------------------------------------------------ E9 algorithme final

@register('final')
def m_final(inst, cfg):
    from nep import pipeline
    return pipeline.final_algorithm(inst, time_limit=cfg['time_limit'], threads=cfg['threads'],
                                    cg_threads=cfg.get('cg_threads', 0))


@register('feasibility_g')
def m_feasibility_g(inst, cfg):
    """N6x (charges exclusives d'une source) et N6g (paires de sources) : relaxations locales exactes."""
    from nep import feasibility as fz
    env = gurobi_env(cfg.get('threads', 1))
    t = time.perf_counter()
    out = {'status': 'BOUND', 'N6g': fz.level6_groups(inst, env=env, group_time=cfg.get('group_time', 30),
                                                       budget=cfg.get('budget', 300))}
    out['t_N6g'] = time.perf_counter() - t
    if out['N6g']['ok'] is False:
        out['status'] = 'INFEASIBLE'
        out['proof'] = 'N6g'
    env.dispose()
    return out


# ------------------------------------------------------------------ E10 attaque des instances non résolues

@register('attack')
def m_attack(inst, cfg):
    from nep import attack
    return attack.attack(inst, budget=cfg['time_limit'], threads=cfg['threads'])


@register('bounds_strong')
def m_bounds_strong(inst, cfg):
    """E4c : LP compact + coupes fortes (dirigées avant et arrière, nombre de départs, longueur minimale Lo)."""
    from nep.models import cuts, milp_compact
    env = gurobi_env(cfg.get('threads', 2))
    red = milp_compact.reduce_instance(inst)
    t = time.perf_counter()
    hist, cs, xv, st = cuts.root_lp(red, env, rounds=100, time_limit=cfg.get('cut_time', 120), feeder_count=True,
                                    lo=True, both=True, max_cuts=10 ** 6)
    out = {'status': 'BOUND', 'lp_strong': hist[-1][1] if hist and hist[-1][1] is not None else None,
           'lp_strong_first': hist[0][1] if hist else None, 'n_cuts_strong': len(cs), 'rounds_strong': len(hist),
           't_lp_strong': time.perf_counter() - t}
    env.dispose()
    return out
