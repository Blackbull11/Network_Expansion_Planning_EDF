"""
Lanceur de campagnes : une méthode sur une liste d'instances triées par taille.

- chaque instance tourne dans son propre processus (spawn), tué s'il dépasse
  time_limit × 1.25 + 120 s (construction de modèle trop longue, mémoire...) ;
- `workers` instances en parallèle, `threads` threads Gurobi chacune ;
- règle d'arrêt : après `stop_after` instances « en échec » (limite de temps
  atteinte sans preuve d'optimalité ni d'infaisabilité), on ne lance plus de
  nouvelle instance ; celles en cours terminent ;
- reprise : les instances déjà présentes dans le JSONL sont sautées ;
- les solutions sont écrites dans results/solutions/<method>/.

Usage : python campaign.py <method> --exp E3 --time-limit 900 --threads 3 --workers 1 --stop-after 5
"""
import argparse
import json
import multiprocessing as mp
import os
import queue
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (RESULTS, JsonlWriter, read_jsonl, instance_names, instance_table, load, save_solution,
                    keep_awake, power_status)

PROVEN = ('OPTIMAL', 'INFEASIBLE')


def _job(method, name, cfg, q):
    try:
        os.environ.setdefault('PYTHONUTF8', '1')
        import methods
        inst = load(name)
        t0 = time.perf_counter()
        res = methods.REGISTRY[method](inst, cfg)
        res.setdefault('time', time.perf_counter() - t0)
        trees = res.pop('trees', None)
        if trees is not None:
            save_solution(method, name, trees)
        cert = res.pop('cert', None)
        if cert:
            res['feasible'] = cert['feasible']
            res['coverage'] = cert['coverage']
            res['n_violations'] = cert['n_violations']
            res['violations'] = cert['violations']
        q.put(res)
    except Exception as e:
        q.put({'status': 'ERROR', 'error': repr(e), 'trace': traceback.format_exc()[-2000:]})


LICENCE_MARKERS = ('token.gurobi.com', '10022', '10009', '10030', 'Overage', 'Could not resolve host', 'licen')


def is_licence_error(row):
    return row.get('status') == 'ERROR' and any(m in (row.get('error', '') + row.get('trace', '')) for m in LICENCE_MARKERS)


def wait_for_licence(log, max_wait=3600):
    """Attend que la licence Gurobi (WLS, réseau) soit disponible."""
    import gurobipy as gp
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            e = gp.Env(empty=True)
            e.setParam('OutputFlag', 0)
            e.start()
            e.dispose()
            return True
        except Exception as ex:
            log(f"[{time.strftime('%H:%M:%S')}] licence indisponible ({ex}), nouvel essai dans 30 s")
            time.sleep(30)
    return False


def is_failure(row):
    return row.get('status') not in PROVEN and row.get('status') not in ('HEURISTIC', 'BOUND')


def run(method, names, out, cfg, workers=1, stop_after=None, log=print):
    keep_awake(True)
    meta = {r['name']: r for r in instance_table()}
    done = {r['name']: r for r in read_jsonl(out)}
    writer = JsonlWriter(out)
    failures = sum(1 for r in done.values() if is_failure(r))
    todo = [n for n in names if n not in done]
    ctx = mp.get_context('spawn')
    running = {}
    hard = cfg.get('time_limit', 900) * 1.25 + 120
    stopped = stop_after is not None and failures >= stop_after
    last_tick = time.time()
    while (todo and not stopped) or running:
        time.sleep(0.5)
        now = time.time()
        if now - last_tick > 30:
            # la machine a dormi : les temps des jobs en cours sont faux, on les relance
            log(f"[{time.strftime('%H:%M:%S')}] VEILLE détectée ({now - last_tick:.0f} s) : relance de {list(running)}")
            for name, (p, q, t0) in list(running.items()):
                p.kill()
                p.join(timeout=5)
                todo.insert(0, name)
            running.clear()
            wait_for_licence(log)
            last_tick = time.time()
            continue
        last_tick = now
        ac, pct = power_status()
        if ((not ac and pct < 30) or pct < 20) and todo and not stopped:
            if int(now) % 300 == 0:
                log(f"[{time.strftime('%H:%M:%S')}] batterie {pct} % ({'secteur' if ac else 'sur batterie'}) : aucun nouveau lancement")
            if not running:
                time.sleep(5)
                last_tick = time.time()
            continue_launch = False
        else:
            continue_launch = True
        while continue_launch and todo and not stopped and len(running) < workers:
            name = todo.pop(0)
            q = ctx.Queue()
            p = ctx.Process(target=_job, args=(method, name, cfg, q), daemon=True)
            p.start()
            running[name] = (p, q, time.time())
            log(f"[{time.strftime('%H:%M:%S')}] start {method} {name}")
        for name in list(running):
            p, q, t0 = running[name]
            res = None
            try:
                res = q.get_nowait()
            except queue.Empty:
                if not p.is_alive():
                    res = {'status': 'CRASH', 'exitcode': p.exitcode}
                elif time.time() - t0 > hard:
                    p.kill()
                    res = {'status': 'KILLED', 'time': time.time() - t0}
            if res is None:
                continue
            p.join(timeout=5)
            del running[name]
            if is_licence_error(res):
                log(f"[{time.strftime('%H:%M:%S')}] erreur de licence sur {name} : attente puis relance")
                wait_for_licence(log)
                todo.insert(0, name)
                continue
            m = meta.get(name, {})
            row = {'name': name, 'method': method, 'cls': m.get('cls'), 'n_loads': m.get('n_loads'),
                   'n_nodes': m.get('n_nodes'), 'n_sources': m.get('n_sources'), 'season': m.get('season'),
                   'time_limit': cfg.get('time_limit'), 'threads': cfg.get('threads'), 'wall': time.time() - t0}
            row.update(res)
            writer.write(row)
            if is_failure(row):
                failures += 1
            J = row.get('J')
            log(f"[{time.strftime('%H:%M:%S')}] done  {method} {name}: {row.get('status')} J={J if J is None else round(J, 3)} "
                f"LB={row.get('LB') if row.get('LB') is None else round(row['LB'], 3)} t={row.get('time', 0):.1f}s "
                f"failures={failures}")
            if stop_after is not None and failures >= stop_after and not stopped:
                stopped = True
                log(f"[{time.strftime('%H:%M:%S')}] STOP: {failures} échecs, {len(todo)} instances non lancées")
    keep_awake(False)
    return stopped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('method')
    ap.add_argument('--exp', default='misc')
    ap.add_argument('--time-limit', type=float, default=900)
    ap.add_argument('--threads', type=int, default=3)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--stop-after', type=int, default=None)
    ap.add_argument('--classes', default='Petit,Moyen,Grand,TrèsGrand')
    ap.add_argument('--include-infeasible', action='store_true')
    ap.add_argument('--names', default=None, help='fichier texte : une instance par ligne')
    ap.add_argument('--max-loads', type=int, default=None)
    ap.add_argument('--tag', default=None, help='nom de sortie (défaut : method)')
    ap.add_argument('--cfg', default='{}', help='JSON de paramètres supplémentaires')
    a = ap.parse_args()
    if a.names:
        names = [l.strip() for l in open(a.names, encoding='utf-8') if l.strip()]
    else:
        names = instance_names(include_infeasible=a.include_infeasible, classes=a.classes.split(','),
                               max_loads=a.max_loads)
    cfg = {'time_limit': a.time_limit, 'threads': a.threads, **json.loads(a.cfg)}
    tag = a.tag or a.method
    out = RESULTS / a.exp / f"{tag}.jsonl"
    logf = RESULTS / a.exp / f"{tag}.log"
    logf.parent.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(logf, 'a', encoding='utf-8') as f:
            f.write(msg + "\n")
    log(f"=== {tag}: {len(names)} instances, cfg={cfg}, workers={a.workers}, stop_after={a.stop_after}")
    run(a.method, names, out, cfg, workers=a.workers, stop_after=a.stop_after, log=log)
    log("=== fin")


if __name__ == "__main__":
    main()
