"""
Construit dashboard/data.js (window.DATA) à partir des résultats bruts (experiments/results/).
Depuis la racine du dépôt :
    python dashboard/build_data.py               # relance d'abord experiments/analyze.py
    python dashboard/build_data.py --no-analyze  # lit experiments/resultats_auto.md tel quel
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                # racine du dépôt
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import numpy as np
from experiments import analyze as A  # noqa: E402
from experiments.analyze import (  # noqa: E402
                     rows, infeasible_set, best_known, classify, status_counts, CATS, CAT_LABEL, CAT_COLOR, META,
                     USABLE, panel, final_rows, e10_best_rows, portfolio_rows, proven_optima, CLASSES)
from nep.common import load, certify, load_solution, RESULTS  # noqa: E402
from nep.verify import check_solution  # noqa: E402

EXAMPLES = ['Petit_N60_S2_0.25_Ete', 'Petit_N60_S1_0.15_Ete', 'Moyen_N250_S6_0.25_Hiver', 'Moyen_N250_S4_0.15_Hiver',
            'Moyen_N200_S2_0.25_Hiver', 'Grand_N600_S6_0.20_Ete', 'Grand_N500_S3_0.15_Hiver', 'Grand_N700_S3_0.15_Hiver',
            'TrèsGrand_N2000_S12_0.15_Ete']
METHODS = [('voronoi_free', 'E1 · Voronoi libre + Steiner'), ('voronoi_stopped', 'E1 · Voronoi arrêté + Steiner'),
           ('init_random', 'E7 · Aléatoire'), ('init_voronoi', 'E7 · Voronoi réparé'), ('init_sweep', 'E7 · Balayage'),
           ('init_savings', 'E7 · Économies (Clarke-Wright)'), ('init_mergetree', 'E7 · Arbre de fusion H0 (TDA)'),
           ('init_tomato', 'E7 · ToMATo (TDA)'), ('naive', 'E3 · PLNE naïf'), ('compact', 'E3 · PLNE compact'),
           ('decomp', 'E5 · Décomposition'), ('compact_plus', 'E6 · PLNE compact enrichi'), ('bp', 'E8 · Branch-and-price'),
           ('final', 'E9 · Algorithme final'), ('attack', 'E10 · Attaque ciblée')]


def clean(v):
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 4)
    if isinstance(v, (np.floating,)):
        return clean(float(v))
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    return v


# ------------------------------------------------------------------ tableaux (depuis resultats_auto.md)

def parse_tables():
    txt = (ROOT / 'experiments' / 'resultats_auto.md').read_text(encoding='utf-8')
    out, cur = {}, None
    for line in txt.splitlines():
        if line.startswith('### '):
            title = line[4:].strip()
            m = re.match(r'Tableau (E\d+[a-z]?)\.', title)
            key = m.group(1) if m else ('NONRES' if 'non résolues' in title else title[:20])
            cur = {'title': title, 'columns': None, 'rows': [], 'notes': []}
            out[key] = cur
            continue
        if cur is None:
            continue
        if line.startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if all(re.fullmatch(r'-*', c) for c in cells):
                continue
            if cur['columns'] is None:
                cur['columns'] = cells
            else:
                cur['rows'].append(cells)
        elif line.strip() and not line.startswith('!['):
            cur['notes'].append(line.strip())
    return out


# ------------------------------------------------------------------ séries pour les graphiques

def stage_counts(stages, names, ub):
    out = []
    for label, res in stages:
        c = status_counts(res, names, ub)
        per = {}
        for n in names:
            per.setdefault(classify(res.get(n), ub), []).append(n)
        out.append({'label': label, 'counts': {k: c.get(k, 0) for k in CATS},
                    'examples': {k: v[:6] for k, v in per.items()}})
    return out


def charts(ub, lb):
    ch = {}
    names = USABLE
    inf_rows = {n: {'name': n, 'status': 'INFEASIBLE'} for n in infeasible_set() if n in names}
    stages = [
        ('Voronoi libre + Steiner', rows('E1', 'voronoi_free')),
        ('Voronoi arrêté + Steiner', rows('E1', 'voronoi_stopped')),
        ('Heuristique aléatoire', portfolio_rows(True)),
        ('Meilleure de 5 heuristiques', portfolio_rows()),
        ('Tests de faisabilité (N1-N5)', inf_rows),
        ('PLNE naïf (900 s)', rows('E3', 'naive')),
        ('PLNE naïf + démarrage Voronoi', rows('E3', 'naive_ws')),
        ('PLNE compact (900 s)', rows('E3', 'compact')),
        ('PLNE compact + démarrage Voronoi', rows('E3', 'compact_ws')),
        ('Algorithme final E9', final_rows()),
        ('E9 + attaque ciblée E10 (30 min)', e10_best_rows()),
    ]
    ch['incremental'] = stage_counts(stages, names, ub)
    pn = panel('panel_small.txt')
    pst = [('Compact seul', rows('E6', 'cp_plain')), ('+ coupes faibles', rows('E6', 'cp_cuts')),
           ('+ coupes faibles + démarrage', rows('E6', 'cp_cuts_start')), ('+ coupes fortes', rows('E6', 'cp_strong')),
           ('+ coupes fortes + démarrage + LNS', rows('E6', 'cp_strong_start_bl')),
           ('Décomposition seule', rows('E5', 'dec_compact')), ('Décomposition + PLNE final', rows('E5', 'dec_compact_final')),
           ('Branch-and-price (600 s)', rows('E8', 'bp')), ('Algorithme final E9', final_rows()),
           ('Attaque ciblée E10', e10_best_rows())]
    pst = [(l, r) for l, r in pst if any(n in r for n in pn)]
    ch['panel'] = stage_counts(pst, pn, ub)
    gaps = []
    for label, res in pst:
        g = []
        for n in pn:
            r = res.get(n)
            if r and r.get('J') and r.get('feasible') and n in lb:
                g.append({'name': n, 'gap': 100 * (r['J'] - lb[n]) / r['J']})
        gaps.append({'label': label, 'points': g})
    ch['panel_gaps'] = gaps
    ch['panel_names'] = pn
    # E1
    fr, st = rows('E1', 'voronoi_free'), rows('E1', 'voronoi_stopped')
    ch['e1'] = [{'cls': c,
                 'L': float(np.mean([fr[n]['violations']['L'] for n in names if META[n]['cls'] == c])),
                 'P': float(np.mean([fr[n]['violations']['P'] for n in names if META[n]['cls'] == c])),
                 'source': float(np.mean([fr[n]['violations']['source'] for n in names if META[n]['cls'] == c])),
                 'cov': sorted(100 * st[n]['coverage'] for n in names if META[n]['cls'] == c)} for c in CLASSES]
    # E3 profil
    prof = []
    for tag, lab in (('naive', 'PLNE naïf'), ('naive_ws', 'PLNE naïf + démarrage'), ('compact', 'PLNE compact'),
                     ('compact_ws', 'PLNE compact + démarrage')):
        R = rows('E3', tag)
        prof.append({'label': lab, 'times': sorted(r['time'] for r in R.values() if r['status'] == 'OPTIMAL'),
                     'launched': len(R)})
    ch['e3_profile'] = prof
    C = rows('E3', 'compact')
    ch['e3_scatter'] = [{'name': n, 'loads': META[n]['n_loads'], 'sources': META[n]['n_sources'], 'time': r['time'],
                         'status': r['status']} for n, r in C.items()]
    # E4 bornes (instances à optimum prouvé)
    opt = proven_optima()
    R = rows('E4', 'bounds')
    R.update(rows('E4', 'bounds_GT'))
    S = rows('E4', 'bounds_strong')
    inf = infeasible_set()
    bounds = []
    for key, lab, src in (('lp_naive', 'LP naïf', R), ('lr1', 'LR1 par noeud', R), ('lp_compact', 'LP compact', R),
                          ('lp_compact_basic', 'LP + coupes de base', R), ('lp_cuts', 'LP + coupes faibles', R),
                          ('lp_strong', 'LP + coupes fortes', S)):
        v = sorted(100 * src[n][key] / opt[n] for n in src if n in opt and n not in inf
                   and isinstance(src[n].get(key), (int, float)))
        bounds.append({'label': lab, 'values': v})
    v = sorted(100 * fr[n]['J'] / opt[n] for n in fr if n in opt)
    bounds.append({'label': 'Voronoi libre (invalide)', 'values': v})
    ch['e4'] = bounds
    # E7 couverture
    I = rows('E7', 'init')
    e7 = []
    for a, lab in (('random', 'Aléatoire'), ('voronoi', 'Voronoi réparé'), ('sweep', 'Balayage'), ('savings', 'Économies'),
                   ('mergetree', 'Arbre H0 (TDA)'), ('tomato', 'ToMATo (TDA)')):
        e7.append({'label': lab, 'full': {c: sum(1 for n in I if META[n]['cls'] == c and n not in inf and I[n][a]['feasible'])
                                          for c in CLASSES},
                   'cov': {c: float(np.mean([100 * I[n][a]['coverage'] for n in I if META[n]['cls'] == c and n not in inf]))
                           for c in CLASSES}})
    ch['e7'] = e7
    # E10 avant / après
    E10 = rows('E10', 'attack')
    ch['e10'] = [{'name': n, 'cls': r['cls'], 'status': r['status'],
                  'before': (100 * r['diag']['start_gap'] if r.get('diag', {}).get('start_gap') is not None else None),
                  'before_cov': r.get('diag', {}).get('start_coverage'),
                  'after': (0.0 if r['status'] == 'OPTIMAL' else (100 * r['gap'] if r.get('gap') is not None else None)),
                  'after_cov': r.get('partial_coverage'), 'time': r['time'] / 60} for n, r in E10.items()]
    return ch


def kpis(ub, lb):
    inf = infeasible_set()
    opt = proven_optima()
    best = e10_best_rows()
    usable_ok = [n for n in USABLE if n not in inf]
    full = [n for n in usable_ok if n in ub]
    by = {}
    for c in CLASSES:
        names = [n for n in USABLE if META[n]['cls'] == c]
        by[c] = {'total': len(names), 'infeasible': sum(n in inf for n in names),
                 'optimal': sum(n in opt for n in names), 'feasible': sum(n in ub for n in names if n not in inf)}
    return {'instances': 216, 'usable': len(USABLE), 'infeasible_total': len(inf),
            'infeasible_new': sum(1 for n in inf if not META[n]['infeasible_folder']),
            'optimal': sum(1 for n in USABLE if n in opt), 'feasible': len(full),
            'unsolved': len([n for n in usable_ok if n not in opt]), 'by_class': by}


# ------------------------------------------------------------------ instances (cartes)

def instance_maps():
    out = {}
    for name in EXAMPLES:
        try:
            inst = load(name)
        except Exception:
            continue
        G = inst.G
        nodes = list(G)
        idx = {v: i for i, v in enumerate(nodes)}
        pos = [[round(G.nodes[v]['pos'][0], 2), round(G.nodes[v]['pos'][1], 2)] for v in nodes]
        kind = ['S' if G.nodes[v]['label'] == 'Source' else ('C' if G.nodes[v]['label'] == 'Conso' else
                                                             ('P' if G.nodes[v]['label'] == 'Prod' else 'T')) for v in nodes]
        dem = [inst.D.get(v, 0) for v in nodes]
        edges = [[idx[u], idx[v]] for u, v in G.edges]
        sols = {}
        for meth, lab in METHODS:
            tr = load_solution(meth, name)
            if tr is None:
                continue
            cert = check_solution(inst.graph_for_verify(), {s: [tuple(e) for e in tr.get(s, [])] for s in inst.R})
            c = certify(inst, tr)
            feeders = []
            # arêtes par départ, avec validité
            import networkx as nx
            for s, edges_s in tr.items():
                if not edges_s or s not in cert['sources']:
                    continue
                T = nx.Graph()
                T.add_edges_from(edges_s)
                T2 = T.copy()
                T2.remove_node(s)
                info = {d['head']: d for d in cert['sources'][s]['departs']}
                for h in T[s]:
                    comp = nx.node_connected_component(T2, h)
                    sub = T.subgraph(comp | {s})
                    d = info.get(h, {})
                    feeders.append({'e': [[idx[a], idx[b]] for a, b in sub.edges], 'ok': bool(d.get('L_ok', True) and d.get('P_ok', True)),
                                    'L': round(d.get('length', 0), 2), 'P': d.get('power', 0), 's': idx[s]})
            covered = {v for e in tr.values() for ed in e for v in ed}
            unc = [idx[t] for t in inst.T if t not in covered]
            sols[meth] = {'label': lab, 'J': round(c['J'], 3), 'feasible': c['feasible'], 'coverage': round(c['coverage'], 4),
                          'violations': c['violations'], 'n_feeders': len(feeders), 'feeders': feeders, 'uncovered': unc}
        out[name] = {'name': name, 'cls': inst.cls, 'n_loads': inst.n_loads, 'n_sources': inst.n_sources,
                     'n_nodes': inst.n_nodes, 'n_edges': inst.n_edges, 'season': inst.season,
                     'pos': pos, 'kind': ''.join(kind), 'dem': dem, 'edges': edges, 'solutions': sols}
    return out


def fiches():
    E10 = rows('E10', 'attack')
    out = []
    for n, r in sorted(E10.items(), key=lambda kv: (CLASSES.index(kv[1]['cls']), kv[1]['n_loads'])):
        out.append({'name': n, 'cls': r['cls'], 'status': r['status'], 'J': r.get('J'), 'LB': r.get('LB'),
                    'gap': r.get('gap'), 'time': r.get('time'), 'proof': r.get('proof'),
                    'partial_coverage': r.get('partial_coverage'), 'diag': r.get('diag'), 'steps': r.get('steps')})
    return out


# ------------------------------------------------------------------ comparaison des méthodes (page « Comparer »)

CMP_METHODS = [
    # clé, libellé, famille, expérience, budget
    ('voronoi_free', 'Voronoi libre + Steiner', 'heur', 'E1', 'sans limite'),
    ('voronoi_stopped', 'Voronoi arrêté', 'heur', 'E1', 'sans limite'),
    ('random', 'Aléatoire', 'heur', 'E7', 'sans limite'),
    ('voronoi', 'Voronoi réparé', 'heur', 'E7', 'sans limite'),
    ('sweep', 'Balayage', 'heur', 'E7', 'sans limite'),
    ('savings', 'Économies (Clarke-Wright)', 'heur', 'E7', 'sans limite'),
    ('mergetree', 'Arbre de fusion H0 (TDA)', 'heur', 'E7', 'sans limite'),
    ('tomato', 'ToMATo (TDA)', 'heur', 'E7', 'sans limite'),
    ('naive', 'PLNE naïf', 'exact', 'E3', '900 s, 3 threads'),
    ('compact', 'PLNE compact', 'exact', 'E3', '900 s, 3 threads'),
    ('compact_ws', 'PLNE compact + départ Voronoi', 'exact', 'E3', '900 s, 3 threads'),
    ('final', 'Algorithme final', 'hybrid', 'E9', '900 s (Petit, Moyen), 300 s (Grand, TrèsGrand)'),
    ('attack', 'Attaque ciblée', 'hybrid', 'E10', '1 800 s, 4 threads, instances non résolues'),
]


def _code(status, feasible, coverage, violations=0):
    """O optimum prouvé, I infaisabilité prouvée, F complète et valide, P partielle sans violation,
    V complète mais avec violations, N aucune solution."""
    if status == 'INFEASIBLE':
        return 'I'
    if status == 'OPTIMAL' and feasible:
        return 'O'
    if feasible and (coverage is None or coverage >= 1 - 1e-9):
        return 'F'
    if coverage is not None and coverage < 1 - 1e-9 and coverage > 0 and not violations:
        return 'P'
    if violations:
        return 'V'
    return 'N'


def compare(ub, lb):
    from build_traces import SHOWCASE
    inf = infeasible_set()
    opt = proven_optima()
    E1f, E1s, E7 = rows('E1', 'voronoi_free'), rows('E1', 'voronoi_stopped'), rows('E7', 'init')
    milp = {'naive': rows('E3', 'naive'), 'compact': rows('E3', 'compact'), 'compact_ws': rows('E3', 'compact_ws'),
            'final': final_rows(), 'attack': rows('E10', 'attack')}
    best = e10_best_rows()
    out = []
    for n in USABLE:
        m = META[n]
        res = {}
        r = E1f.get(n)
        if r:
            res['voronoi_free'] = [_code(r['status'], r['feasible'], r['coverage'], r.get('n_violations')), r['J'], r['coverage'], r['time'], r.get('n_violations')]
        r = E1s.get(n)
        if r:
            res['voronoi_stopped'] = [_code(r['status'], r['feasible'], r['coverage'], r.get('n_violations')), r['J'], r['coverage'], r['time'], r.get('n_violations')]
        r = E7.get(n)
        if r:
            for a in ('random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato'):
                d = r.get(a)
                if d:
                    res[a] = [_code('HEURISTIC', d['feasible'], d['coverage'], d.get('violations')), d['J'], d['coverage'], d['time'], d.get('violations')]
        traj = {}
        for k, R in milp.items():
            r = R.get(n)
            if not r:
                continue
            cov = r.get('coverage')
            if r.get('status') in ('PARTIAL', 'NO_SOLUTION'):
                cov = r.get('partial_coverage', cov)
            res[k] = [_code(r.get('status'), r.get('feasible'), cov, r.get('n_violations')),
                      r.get('J') if r.get('feasible') else None, cov, r.get('time'), r.get('LB')]
            if n in SHOWCASE and r.get('traj'):
                traj[k] = r['traj']
        b = best.get(n) or {}
        out.append({'name': n, 'cls': m['cls'], 'dens': n.split('_')[3], 'season': m['season'],
                    'loads': m['n_loads'], 'sources': m['n_sources'], 'nodes': m['n_nodes'],
                    'inf': n in inf, 'opt': n in opt, 'ub': ub.get(n), 'lb': lb.get(n),
                    'cat': classify(b, ub) if n not in inf else 'INF', 'res': res, 'traj': traj})
    return {'methods': [{'key': k, 'label': l, 'family': f, 'exp': e, 'budget': b} for k, l, f, e, b in CMP_METHODS],
            'instances': out, 'showcase': SHOWCASE}


def report():
    """L'article compilé (paper/article.pdf, versionné), lien relatif au tableau de bord."""
    f = ROOT / 'paper' / 'article.pdf'
    if not f.is_file():
        return None
    st = f.stat()
    return {'file': '../paper/' + f.name, 'name': f.name, 'kb': round(st.st_size / 1024),
            'date': __import__('time').strftime('%d/%m/%Y %H:%M', __import__('time').localtime(st.st_mtime))}


def main():
    if '--no-analyze' not in sys.argv:
        subprocess.run([sys.executable, '-m', 'experiments.analyze'], cwd=str(ROOT), check=False)
    ub, lb = best_known()
    A.LB_BEST.update(lb)
    data = {'generated': __import__('time').strftime('%d/%m/%Y %H:%M'), 'cats': CATS, 'cat_label': CAT_LABEL,
            'cat_color': CAT_COLOR, 'kpis': kpis(ub, lb), 'tables': parse_tables(), 'charts': charts(ub, lb),
            'instances': instance_maps(), 'fiches': fiches(), 'compare': compare(ub, lb), 'report': report()}
    js = 'window.DATA = ' + json.dumps(clean(data), ensure_ascii=False, separators=(',', ':')) + ';\n'
    (HERE / 'data.js').write_text(js, encoding='utf-8')
    # numéro de version sur les scripts : le navigateur recharge les fichiers modifiés au lieu de son cache
    v = __import__('time').strftime('%Y%m%d%H%M%S')
    html = (HERE / 'index.html').read_text(encoding='utf-8')
    html = re.sub(r'src="(data|content|app|demo|lab)\.js(\?v=\d+)?"', lambda m: f'src="{m.group(1)}.js?v={v}"', html)
    (HERE / 'index.html').write_text(html, encoding='utf-8')
    print(f"data.js : {len(js) / 1e6:.1f} Mo")


if __name__ == '__main__':
    main()
