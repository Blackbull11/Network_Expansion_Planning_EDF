"""
Expérience 10 : liste des instances non résolues (calculée au lancement), puis attaque de chacune
(attack.py, 30 min, 4 threads, 3 instances en parallèle).
Ordre : Moyen par écart certifié croissant, puis Grand (9, 6 puis 3 sources), puis TrèsGrand.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze
from analyze import META, USABLE, best_known, infeasible_set, all_results
from common import RESULTS
import campaign


def targets():
    ub, lb = best_known()
    inf = infeasible_set()
    proven = {r['name'] for _, _, r in all_results() if r.get('status') == 'OPTIMAL'}
    rows = []
    for n in USABLE:
        if n in inf or n in proven:
            continue
        m = META[n]
        gap = (ub[n] - lb.get(n, 0)) / ub[n] if n in ub else math.inf
        cls_rank = {'Moyen': 0, 'Grand': 1, 'TrèsGrand': 2}.get(m['cls'], 3)
        key = (cls_rank, gap if cls_rank == 0 else -m['n_sources'], gap if cls_rank == 1 else m['n_loads'])
        rows.append((key, n, gap))
    rows.sort()
    return [n for _, n, _ in rows], {n: g for _, n, g in rows}


if __name__ == '__main__':
    names, gaps = targets()
    (RESULTS.parent / 'e10_targets.txt').write_text('\n'.join(names), encoding='utf-8')
    out = RESULTS / 'E10' / 'attack.jsonl'
    logf = RESULTS / 'E10' / 'attack.log'
    logf.parent.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(logf, 'a', encoding='utf-8') as f:
            f.write(msg + "\n")
    log(f"=== E10 : {len(names)} instances non résolues")
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    log(f"workers = {workers}")
    campaign.run('attack', names, out, {'time_limit': 1800, 'threads': 4}, workers=workers, stop_after=None, log=log)
    log("=== fin")
