"""
Ordonnanceur des campagnes restantes : lance chaque campagne dès que ses cœurs sont libres,
par priorité, sans dépasser CAPACITY cœurs. Les campagnes déjà lancées à la main sont
déclarées « externes » avec leurs cœurs et un marqueur de fin dans leur journal.
Journal : results/scheduler.log.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS, keep_awake

CODE = Path(__file__).resolve().parent
V2 = CODE.parent
PY = sys.executable
CAPACITY = 16

EXTERNAL_OLD = [  # (nom, cœurs, fichier journal, marqueur, nombre d'occurrences attendu)
    ('E3_naive', 3, RESULTS / 'E3' / 'naive.log', '=== fin', 2),
    ('E3_naive_ws', 3, RESULTS / 'E3' / 'naive_ws.log', '=== fin', 2),
    ('E3_compact', 3, RESULTS / 'E3' / 'compact.log', '=== fin', 2),
    ('E3_compact_ws', 3, RESULTS / 'E3' / 'compact_ws.log', '=== fin', 2),
    ('E8_bnb', 2, RESULTS / 'E8' / 'bnb.log', '=== fin', 1),
    ('L2', 2, RESULTS / 'queue_queue_L2.log', 'fin E2_groups', 1),
]

PS = '../panel_small.txt'
PP = '../panel_petit.txt'
JOBS_OLD = [  # (priorité, tag, cœurs, arguments de campaign.py)
    (1, 'E9_PM', 5, ['final', '--exp', 'E9', '--classes', 'Petit,Moyen', '--time-limit', '900', '--threads', '4', '--tag', 'final_PM']),
    (1, 'E9_GT', 5, ['final', '--exp', 'E9', '--classes', 'Grand,TrèsGrand', '--time-limit', '300', '--threads', '4', '--tag', 'final_GT']),
    (2, 'E6_cp_plain', 3, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'cp_plain', '--cfg', json.dumps({'cuts': False, 'backloop': False})]),
    (2, 'E6_cp_cuts', 3, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'cp_cuts', '--cfg', json.dumps({'cuts': True, 'backloop': False})]),
    (2, 'E6_cp_start', 3, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'cp_cuts_start', '--cfg', json.dumps({'cuts': True, 'backloop': False, 'start': 'best_init'})]),
    (2, 'E6_cp_bl', 4, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'cp_cuts_start_bl', '--cfg', json.dumps({'cuts': True, 'backloop': True, 'start': 'best_init'})]),
    (2, 'E6_cp_round', 4, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'cp_cuts_start_bl_round', '--cfg', json.dumps({'cuts': True, 'backloop': True, 'start': 'best_init', 'rounding': True})]),
    (2, 'E8_bp', 3, ['bp', '--exp', 'E8', '--names', PS, '--time-limit', '600', '--threads', '3', '--tag', 'bp']),
    (3, 'E5_c', 3, ['decomp', '--exp', 'E5', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'dec_compact', '--cfg', json.dumps({'model': 'compact'})]),
    (3, 'E5_cf', 3, ['decomp', '--exp', 'E5', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'dec_compact_final', '--cfg', json.dumps({'model': 'compact', 'final': True})]),
    (3, 'E5_n', 3, ['decomp', '--exp', 'E5', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'dec_naive', '--cfg', json.dumps({'model': 'naive'})]),
    (3, 'E5_nh', 3, ['decomp', '--exp', 'E5', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'dec_naive_head', '--cfg', json.dumps({'model': 'naive_head'})]),
    (3, 'E5_nf', 3, ['decomp', '--exp', 'E5', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'dec_naive_final', '--cfg', json.dumps({'model': 'naive', 'final': True})]),
    (3, 'E5_nhf', 3, ['decomp', '--exp', 'E5', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag', 'dec_naive_head_final', '--cfg', json.dumps({'model': 'naive_head', 'final': True})]),
    (3, 'E6_sym_none', 3, ['naive', '--exp', 'E6', '--names', PP, '--time-limit', '300', '--threads', '3', '--tag', 'naive_sym_none']),
    (3, 'E6_sym_order', 3, ['naive', '--exp', 'E6', '--names', PP, '--time-limit', '300', '--threads', '3', '--tag', 'naive_sym_order', '--cfg', json.dumps({'symmetry': 'order'})]),
    (3, 'E6_sym_lex', 3, ['naive', '--exp', 'E6', '--names', PP, '--time-limit', '300', '--threads', '3', '--tag', 'naive_sym_lex', '--cfg', json.dumps({'symmetry': 'lex'})]),
    (3, 'E6_sym_head', 3, ['naive', '--exp', 'E6', '--names', PP, '--time-limit', '300', '--threads', '3', '--tag', 'naive_sym_head', '--cfg', json.dumps({'symmetry': 'head'})]),
    (3, 'E8_bp_petit', 3, ['bp', '--exp', 'E8', '--names', PP, '--time-limit', '300', '--threads', '3', '--tag', 'bp_petit']),
    (4, 'E7_none', 3, ['compact_init', '--exp', 'E7', '--names', PS, '--time-limit', '120', '--threads', '3', '--tag', 'start_none']),
] + [
    (4, f'E7_{a}', 3, ['compact_init', '--exp', 'E7', '--names', PS, '--time-limit', '120', '--threads', '3', '--tag', f'start_{a}',
                       '--cfg', json.dumps({'init': a})]) for a in ('random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato')
] + [
    (5, 'E4_panel', 3, ['bounds', '--exp', 'E4', '--names', PS, '--time-limit', '1800', '--threads', '3', '--tag', 'bounds_panel',
                        '--cfg', json.dumps({'cut_time': 120, 'lr1_time': 30, 'lr2': True, 'lr2_time': 120, 'cg': True, 'cg_time': 300})]),
]


EXTERNAL = [
    ('E9_PM', 5, RESULTS / 'E9' / 'final_PM.log', '=== fin', 1),
    ('E9_GT', 5, RESULTS / 'E9' / 'final_GT.log', '=== fin', 1),
    ('E4_panel', 3, RESULTS / 'E4' / 'bounds_panel.log', '=== fin', 1),
]
JOBS = [
    (1, 'E6_cp_strong', 3, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag',
                            'cp_strong', '--cfg', json.dumps({'cuts': True, 'strong_cuts': True, 'lo': True, 'backloop': False})]),
    (1, 'E6_cp_strong_bl', 4, ['compact_plus', '--exp', 'E6', '--names', PS, '--time-limit', '300', '--threads', '3', '--tag',
                               'cp_strong_start_bl', '--cfg', json.dumps({'cuts': True, 'strong_cuts': True, 'lo': True,
                                                                         'start': 'best_init', 'backloop': True})]),
    (1, 'E4c', 2, ['bounds_strong', '--exp', 'E4', '--workers', '1', '--threads', '2', '--tag', 'bounds_strong',
                   '--time-limit', '900', '--cfg', json.dumps({'cut_time': 120})]),
    (2, 'E10', 13, ['@e10_run.py']),
]


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(RESULTS / 'scheduler.log', 'a', encoding='utf-8') as f:
        f.write(line + "\n")


def external_running():
    used, names = 0, []
    for name, cores, path, marker, count in EXTERNAL:
        n = path.read_text(encoding='utf-8', errors='ignore').count(marker) if path.exists() else 0
        if n < count:
            used += cores
            names.append(name)
    return used, names


def main():
    keep_awake(True)
    pending = sorted(JOBS, key=lambda j: j[0])
    running = {}
    log(f"ordonnanceur : {len(pending)} campagnes en attente, capacité {CAPACITY} cœurs")
    last_state = None
    while pending or running:
        for tag in list(running):
            p, cores = running[tag]
            if p.poll() is not None:
                log(f"fin {tag} (code {p.returncode})")
                del running[tag]
        ext, ext_names = external_running()
        used = ext + sum(c for _, c in running.values())
        launched = True
        while launched:
            launched = False
            for job in list(pending):
                prio, tag, cores, args = job
                if used + cores <= CAPACITY:
                    out = open(RESULTS / f'{tag}.out', 'w', encoding='utf-8')
                    cmd = [PY, args[0][1:]] + args[1:] if args[0].startswith('@') else [PY, 'campaign.py'] + args
                    p = subprocess.Popen(cmd, cwd=str(CODE), stdout=out, stderr=subprocess.STDOUT,
                                         env={**__import__('os').environ, 'PYTHONUTF8': '1'})
                    running[tag] = (p, cores)
                    pending.remove(job)
                    used += cores
                    log(f"lance {tag} ({cores} cœurs) ; occupés {used}/{CAPACITY}")
                    launched = True
                    break
                if prio <= 0:
                    break
        state = (tuple(ext_names), tuple(running), len(pending))
        if state != last_state:
            log(f"externes {ext_names} ; en cours {list(running)} ; en attente {len(pending)}")
            last_state = state
        time.sleep(30)
    log("toutes les campagnes sont terminées")
    keep_awake(False)


if __name__ == '__main__':
    main()
