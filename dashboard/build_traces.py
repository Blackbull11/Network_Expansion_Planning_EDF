"""
Précalcule les traces animées des 12 instances vitrines (4 classes x 3 densités).

Pour chaque instance : les 7 heuristiques constructives, le PLNE compact seul
(E3, sans départ) et l'algorithme final (E9), avec le même budget de temps.
Sortie : dashboard/traces/<instance>.js (chargé à la demande par la page) et
dashboard/traces/index.js (résumé pour les cartes de sélection).

Usage (depuis la racine du dépôt) :
    python dashboard/build_traces.py                  # tout ce qui manque
    python dashboard/build_traces.py --force          # tout recalculer
    python dashboard/build_traces.py --only Petit_N60_S2_0.15_Ete --time-limit 60
    python dashboard/build_traces.py --index          # reconstruit seulement l'index
Reprise : une instance déjà écrite est sautée (sauf --force).
"""
import argparse
import json
import os
import platform
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))           # racine du dépôt (paquet nep/)
import tracer as T  # noqa: E402

OUT = HERE / 'traces'
SHOWCASE = [
    'Petit_N60_S2_0.15_Ete', 'Petit_N75_S3_0.20_Ete', 'Petit_N90_S1_0.25_Hiver',
    'Moyen_N250_S6_0.15_Hiver', 'Moyen_N200_S4_0.20_Hiver', 'Moyen_N250_S4_0.25_Ete',
    'Grand_N500_S6_0.15_Ete', 'Grand_N600_S6_0.20_Ete', 'Grand_N700_S6_0.25_Hiver',
    'TrèsGrand_N3000_S12_0.15_Ete', 'TrèsGrand_N3000_S12_0.20_Ete', 'TrèsGrand_N2000_S18_0.25_Hiver',
]
RUNS = list(T.HEURISTICS) + ['compact', 'final']


def slug(name):
    return name.replace('è', 'e')


def trace_one(args):
    name, time_limit, threads = args
    from nep.common import load, keep_awake, power_status
    keep_awake(True)
    while True:                                     # sur batterie faible : on attend le secteur
        ac, pct = power_status()
        if ac or pct >= 25:
            break
        time.sleep(60)
    t0 = time.time()
    inst = load(name)
    runs = {m: [] for m in RUNS}

    def emit(ev):
        m = ev.pop('m')
        runs[m].append(ev)
    tr = T.Tracer(inst, emit)
    for m in RUNS:
        try:
            T.run_method(tr, m, time_limit=time_limit, threads=threads)
        except Exception as e:                      # une méthode en échec n'empêche pas les autres
            runs[m].append({'k': 'end', 't': 0, 'status': 'ERROR', 'error': repr(e), 'a': [], 'r': [],
                            'feeders': [], 'unc': [], 'J': None, 'cov': 0, 'feasible': False})
    try:
        import gurobipy
        grb = '.'.join(map(str, gurobipy.gurobi.version()))
    except Exception:
        grb = None
    data = {'geo': tr.geo, 'runs': runs,
            'meta': {'time_limit': time_limit, 'threads': threads, 'date': time.strftime('%Y-%m-%d %H:%M'),
                     'python': platform.python_version(), 'gurobi': grb, 'wall': round(time.time() - t0, 1)}}
    OUT.mkdir(exist_ok=True)
    tmp = OUT / f'{slug(name)}.js.tmp'
    tmp.write_text('(window.TRACES = window.TRACES || {})[' + json.dumps(name, ensure_ascii=False) + '] = '
                   + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')
    os.replace(tmp, OUT / f'{slug(name)}.js')
    return name, round(time.time() - t0), {m: runs[m][-1].get('status') for m in RUNS}


def summary(name):
    """Résumé d'un fichier de traces : J, couverture, temps et statut de chaque méthode."""
    p = OUT / f'{slug(name)}.js'
    if not p.exists():
        return None
    txt = p.read_text(encoding='utf-8')
    data = json.loads(txt[txt.index('] = ') + 4:].rstrip().rstrip(';'))
    g = data['geo']
    res = {}
    for m, evs in data['runs'].items():
        e = evs[-1] if evs else {}
        res[m] = {k: e.get(k) for k in ('status', 'J', 'LB', 'gap', 'time', 'cov', 'feasible', 'viol')}
    return {'name': name, 'file': f'traces/{slug(name)}.js', 'cls': g['cls'], 'season': g['season'],
            'density': g['density'], 'n_loads': g['n_loads'], 'n_sources': g['n_sources'], 'n_nodes': g['n_nodes'],
            'n_edges': g['n_edges'], 'meta': data['meta'], 'res': res, 'kb': round(p.stat().st_size / 1024)}


def write_index():
    items = [s for s in (summary(n) for n in SHOWCASE) if s]
    OUT.mkdir(exist_ok=True)
    (OUT / 'index.js').write_text('window.TRACE_INDEX = ' + json.dumps(items, ensure_ascii=False) + ';\n',
                                  encoding='utf-8')
    print(f'index : {len(items)} instances')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--time-limit', type=float, default=300)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--index', action='store_true')
    a = ap.parse_args()
    if a.index:
        write_index()
        return
    names = a.only or SHOWCASE
    todo = [n for n in names if a.force or not (OUT / f'{slug(n)}.js').exists()]
    # petites d'abord (visibles vite), puis les plus longues en premier pour équilibrer les deux files
    small = [n for n in todo if n.startswith('Petit')]
    rest = sorted((n for n in todo if not n.startswith('Petit')), key=lambda n: -int(n.split('_')[1][1:]))
    todo = small + rest
    print(f'{len(todo)} instances, {a.workers} en parallèle x {a.threads} threads, {a.time_limit:.0f} s par PLNE', flush=True)
    with Pool(a.workers) as pool:
        for name, dt, st in pool.imap_unordered(trace_one, [(n, a.time_limit, a.threads) for n in todo]):
            print(time.strftime('%H:%M:%S'), f'{name:34s} {dt:5d} s  compact={st["compact"]}  final={st["final"]}',
                  flush=True)
            write_index()
    write_index()


if __name__ == '__main__':
    main()
