"""
Expérience 10 : attaque ciblée des instances non résolues à l'optimum (30 min par instance).

Pour chaque instance :
  0. état initial : meilleure solution (complète ou partielle) et meilleure borne prouvée
     trouvées par TOUTES les méthodes des expériences 1 à 9 ; diagnostic du blocage ;
  1. LNS à plusieurs échelles (voisinages de 25, 50 et 90 charges : 1 source, 2-3 sources,
     zone large), sous-PLNE compacts multithreads, avec mouvements de réparation ;
  2. LP racine + coupes, puis élimination exacte d'arcs par coût réduit :
     tout réseau qui utilise l'arc a coûte au moins z_LP + d_a ; si z_LP + d_a > UB, l'arc
     n'appartient à aucune solution meilleure que UB et est fixé à 0 ;
  3. PLNE compact global sur le modèle réduit, démarrage complet, coupes racine, boucle LNS
     parallèle, MIPFocus = 2 (preuve) si l'écart est déjà faible ;
  4. preuve combinée : la solution finale est optimale si J − (meilleure borne prouvée par
     n'importe quelle méthode) ≤ 1e-4.
Chaque étape est journalisée (durée, J, borne) pour la fiche de l'instance.
"""
import math
import time

import numpy as np
import gurobipy as gp
from gurobipy import GRB

from nep.models import milp_compact
from nep.common import RESULTS, certify, gurobi_env, load_solution, read_jsonl

TOL = 1e-4


def best_known_state(inst, ub_lb=None):
    """Meilleure solution complète, meilleure partielle (sans violation) et meilleure borne connues."""
    best_full, best_part = None, None
    for d in (RESULTS / 'solutions').iterdir():
        if not d.is_dir() or d.name.startswith('attack'):
            continue
        tr = load_solution(d.name, inst.name)
        if tr is None:
            continue
        c = certify(inst, tr)
        if c['feasible']:
            if best_full is None or c['J'] < best_full[1]['J'] - 1e-9:
                best_full = (d.name, c, tr)
        elif c['n_violations'] == 0 and c['n_struct_errors'] == 0:
            key = (c['coverage'], -c['J'])
            if best_part is None or key > (best_part[1]['coverage'], -best_part[1]['J']):
                best_part = (d.name, c, tr)
    lb, lb_src = -math.inf, None
    for f in RESULTS.glob('E*/*.jsonl'):
        if f.parent.name == 'E10':
            continue
        for r in read_jsonl(f):
            if r.get('name') != inst.name or r.get('status') == 'INFEASIBLE':
                continue
            for key in ('LB', 'cg_lb', 'lp_cuts', 'lp_compact'):
                v = r.get(key)
                if isinstance(v, (int, float)) and math.isfinite(v) and v > lb:
                    if key == 'LB' and r.get('status') in ('LP',):
                        continue
                    lb, lb_src = v, f"{f.parent.name}/{f.stem}:{key}"
            if r.get('status') == 'OPTIMAL' and r.get('J') and r['J'] > lb:
                lb, lb_src = r['J'], f"{f.parent.name}/{f.stem}:optimum"
    if best_full is not None:
        lb = min(lb, best_full[1]['J'])
    return best_full, best_part, lb, lb_src


def diagnose(inst, best_full, best_part, lb):
    from nep import feasibility as fz
    n1b = fz.level1b(inst)
    from nep.common import source_distances
    dist = source_distances(inst, cutoff=max(l['L'] for l in inst.lim.values()) + 1e-6)
    reach = fz.reach_sets(inst, dist)
    overlap = float(np.mean([len(r) for r in reach.values()]))
    excl = sum(1 for r in reach.values() if len(r) == 1)
    d = {'n_loads': inst.n_loads, 'n_sources': inst.n_sources, 'loads_per_source': inst.n_loads / inst.n_sources,
         'season': inst.season, 'n1b_ratio': n1b['ratio'], 'reach_mean': overlap, 'exclusive_loads': excl}
    if best_full is not None:
        J = best_full[1]['J']
        d.update(start='complete', start_J=J, start_method=best_full[0], start_gap=(J - lb) / J if lb > -math.inf else None)
        if d['start_gap'] is not None and d['start_gap'] <= 0.01:
            d['problem'] = "borne : solution déjà à ≤ 1 % de la borne, il manque la preuve"
        else:
            d['problem'] = "borne et solution : écart certifié > 1 %"
    else:
        cov = best_part[1]['coverage'] if best_part else 0.0
        d.update(start='partial', start_coverage=cov, start_method=best_part[0] if best_part else None,
                 start_J=best_part[1]['J'] if best_part else None)
        d['problem'] = "construction : aucune solution complète connue"
    if n1b['ratio'] > 0.85:
        d['problem'] += f" ; puissance presque saturée (ratio N1b = {n1b['ratio']:.2f})"
    if inst.n_loads / inst.n_sources > 15:
        d['problem'] += f" ; {inst.n_loads / inst.n_sources:.0f} charges par source (grandes boules)"
    return d


def root_with_rc(red, env, time_limit, ub):
    """LP racine avec coupes (cuts.root_lp) puis coûts réduits du LP final pour fixer des arcs."""
    from nep.models import cuts as cutmod
    t0 = time.perf_counter()
    hist, cs, xv, st = cutmod.root_lp(red, env, rounds=100, time_limit=time_limit, feeder_count=True, lo=True,
                                      both=True, max_cuts=10 ** 6)
    if st != GRB.OPTIMAL:
        return {'status': st, 'cuts': cs, 'fixed': [], 'z': None, 'time': time.perf_counter() - t0}
    m, x, g, p = milp_compact.build(red, env=env, relax=True, basic_cuts=True, lo=True)
    cutmod.add_cut_rows(m, x, cs)
    m.Params.Method = 1
    m.optimize()
    z = m.ObjVal
    rc = np.array(x.RC)
    xv = np.array(x.X)
    margin = max(1e-3, 1e-6 * abs(ub))
    fixed = [k for k in range(len(red.arcs)) if xv[k] < 1e-9 and z + rc[k] > ub + margin] if math.isfinite(ub) else []
    m.dispose()
    return {'status': st, 'cuts': cs, 'fixed': fixed, 'z': z, 'z_first': hist[0][1] if hist else None,
            'rounds': len(hist), 'time': time.perf_counter() - t0}


def attack(inst, budget=1800, threads=4, log=print):
    from nep import pipeline
    from nep.heuristics.lns import LNS
    t0 = time.perf_counter()
    steps = []
    best_full, best_part, lb0, lb_src = best_known_state(inst)
    diag = diagnose(inst, best_full, best_part, lb0)
    diag['lb_start'], diag['lb_source'] = lb0, lb_src
    steps.append({'step': 'état initial', 't': round(time.perf_counter() - t0, 1),
                  'J': diag.get('start_J'), 'LB': lb0, 'detail': diag['problem']})
    cls = inst.cls
    trees = best_full[2] if best_full else (best_part[2] if best_part else {s: [] for s in inst.R})
    # ---- 1. LNS multi-échelles
    complete = best_full is not None
    gap0 = diag.get('start_gap')
    if not complete:
        lns_time = 0.45 * budget
    elif gap0 is not None and gap0 <= 0.01:
        lns_time = 0.05 * budget
    else:
        lns_time = {'Moyen': 0.1, 'Grand': 0.3, 'TrèsGrand': 0.4}.get(cls, 0.2) * budget
    scales = [(25, 10.0, 3), (50, 25.0, 2), (90, 45.0, 1)]
    env1 = gurobi_env(min(threads, 4))
    L = LNS(inst, trees, k=25, sub_time=10, env=env1, threads=min(threads, 4), scales=scales, seed=1)
    J_before, unc_before = L.J, len(L.unc)
    L.run(time_limit=lns_time)
    env1.dispose()
    trees = L.trees
    c = certify(inst, trees)
    steps.append({'step': 'LNS multi-échelles', 't': round(time.perf_counter() - t0, 1), 'J': c['J'] if c['feasible'] else None,
                  'coverage': c['coverage'],
                  'detail': f"{L.moves} sous-PLNE, {L.improved} améliorations ; J {J_before:.2f} → {L.J:.2f}, "
                            f"charges non couvertes {unc_before} → {len(L.unc)} ; par échelle (k : essais, gains, km) "
                            + ', '.join(f"{k}: {v[0]}/{v[1]}/{v[2]:.1f}" for k, v in sorted(L.scale_stats.items()))})
    # ---- 2. LP racine + coupes + élimination d'arcs par coût réduit
    red = milp_compact.reduce_instance(inst)
    ub = c['J'] if c['feasible'] else math.inf
    envr = gurobi_env(threads)
    root_time = min(240.0, 0.12 * budget)
    rt = root_with_rc(red, envr, root_time, ub)
    envr.dispose()
    lb_root = rt['z'] if rt['z'] is not None else -math.inf
    steps.append({'step': 'LP racine + coupes + élimination par coût réduit', 't': round(time.perf_counter() - t0, 1),
                  'LB': lb_root,
                  'detail': f"LP {rt.get('z_first') or 0:.2f} → {lb_root:.2f} avec {len(rt['cuts'])} coupes "
                            f"({rt.get('rounds', 0)} tours) ; {len(rt['fixed'])} arcs sur {len(red.arcs)} éliminés "
                            f"({100 * len(rt['fixed']) / max(1, len(red.arcs)):.1f} %)"})
    # ---- 3. PLNE global sur le modèle réduit
    remaining = budget - (time.perf_counter() - t0)
    gap_now = (ub - max(lb0, lb_root)) / ub if math.isfinite(ub) else None
    params = {'MIPFocus': 2} if gap_now is not None and gap_now <= 0.03 else {}
    big = cls in ('Grand', 'TrèsGrand') or not complete
    r = pipeline.compact_plus(inst, time_limit=remaining, threads=threads, start=trees, cuts=True, backloop=big,
                              red=red, fixed_zero=rt['fixed'], precomputed_cuts=rt['cuts'], params=params,
                              lns_scales=scales if big else None, lns_threads=1, lo=True)
    lb_milp = r.get('LB') if isinstance(r.get('LB'), (int, float)) else -math.inf
    if math.isfinite(ub):
        lb_milp = min(lb_milp, ub)          # le modèle réduit ne borne que les solutions meilleures que UB
    cands = [(trees, c)]
    if r.get('trees') is not None:
        cr = certify(inst, r['trees'])
        cands.append((r['trees'], cr))
    full = [(t, cc) for t, cc in cands if cc['feasible']]
    if full:
        best_t, best_c = min(full, key=lambda tc: tc[1]['J'])
    else:
        best_t, best_c = max(cands, key=lambda tc: (tc[1]['coverage'], -tc[1]['J']))
    steps.append({'step': 'PLNE global (modèle réduit)', 't': round(time.perf_counter() - t0, 1),
                  'J': best_c['J'] if best_c['feasible'] else None, 'LB': lb_milp,
                  'detail': f"statut Gurobi {r.get('gurobi_status')}, {r.get('nodes', 0):.0f} noeuds, "
                            f"{r.get('injected', 0)} solutions LNS injectées, MIPFocus {params.get('MIPFocus', 0)}"})
    LB = max(lb0, lb_root, lb_milp)
    out = {'diag': diag, 'steps': steps, 'time': time.perf_counter() - t0, 'trees': best_t, 'cert': best_c,
           'LB': LB, 'lb_from': 'PLNE de cette expérience' if LB == lb_milp else ('LP racine' if LB == lb_root else lb_src),
           'arcs_fixed': len(rt['fixed']), 'n_arcs': len(red.arcs)}
    if best_c['feasible']:
        J = best_c['J']
        out['J'] = J
        out['gap'] = max(0.0, (J - LB) / J)
        out['status'] = 'OPTIMAL' if J - LB <= TOL + 1e-6 * J else 'FEASIBLE'
        if out['status'] == 'OPTIMAL' and r.get('status') == 'OPTIMAL':
            out['proof'] = 'PLNE global sur le modèle réduit'
        elif out['status'] == 'OPTIMAL':
            out['proof'] = f"solution = borne déjà prouvée ({out['lb_from']})"
    else:
        out['status'] = 'PARTIAL'
        out['J'] = None
        out['partial_coverage'] = best_c['coverage']
    return out


def fiche(row) -> str:
    """Fiche Markdown d'une instance attaquée."""
    d = row.get('diag', {})
    lines = [f"### {row['name']}", '',
             f"- **Instance :** {d.get('n_loads')} charges, {d.get('n_sources')} sources "
             f"({d.get('loads_per_source', 0):.1f} charges par source), {d.get('season')}, ratio de puissance N1b = "
             f"{d.get('n1b_ratio', 0):.2f}, chaque charge atteinte par {d.get('reach_mean', 0):.1f} sources en moyenne "
             f"({d.get('exclusive_loads')} charges n'en ont qu'une).",
             f"- **État avant :** " + (f"meilleure solution {d['start_J']:.2f} km ({d.get('start_method')}), borne "
                                        f"{d['lb_start']:.2f} ({d.get('lb_source')}), écart {100 * d['start_gap']:.2f} %."
                                        if d.get('start') == 'complete' and d.get('start_gap') is not None else
                                        f"aucune solution complète ; meilleure couverture sans violation "
                                        f"{100 * (d.get('start_coverage') or 0):.1f} % ({d.get('start_method')})."),
             f"- **Ce qui posait problème :** {d.get('problem')}.", '',
             '| Étape | Fin (s) | J | Borne | Détail |', '|---|---|---|---|---|']
    for s in row.get('steps', []):
        J = f"{s['J']:.2f}" if isinstance(s.get('J'), (int, float)) else ('' if s.get('coverage') is None else f"couverture {100 * s['coverage']:.1f} %")
        LB = f"{s['LB']:.2f}" if isinstance(s.get('LB'), (int, float)) and math.isfinite(s['LB']) else ''
        lines.append(f"| {s['step']} | {s['t']} | {J} | {LB} | {s.get('detail', '')} |")
    if row['status'] == 'OPTIMAL':
        res = f"**optimum prouvé : {row['J']:.4f} km** ({row.get('proof')})"
    elif row['status'] == 'FEASIBLE':
        res = f"solution {row['J']:.2f} km, borne {row['LB']:.2f}, **écart certifié {100 * row['gap']:.2f} %**"
    elif row['status'] == 'PARTIAL':
        res = f"pas de solution complète ; meilleure couverture sans violation {100 * row.get('partial_coverage', 0):.1f} %"
    else:
        res = row['status']
    lines += ['', f"- **Résultat :** {res}, en {row.get('time', 0) / 60:.1f} min.", '']
    return '\n'.join(lines)
