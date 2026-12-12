"""
Campaign of Experiment 9: branch-and-price on feeders, Moyen then Grand
(experiments/experiment_9_feeder_branch_and_price.md).

  python run_feeder_campaign.py validate        gates on instances with known optima (Experiment 8)
  python run_feeder_campaign.py run             the campaign, resumable
  python run_feeder_campaign.py report          tables from the results

Run from projetX/projetX with PYTHONUTF8=1. Output: output/gurobi_campaigns/experiment_9/.
"""
import argparse
import csv
import json
import math
import statistics as st
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from run_compact_campaign import SESSION_CODES, hms, keep_awake, km, load_count, quiet_load, safe

HERE = Path(__file__).resolve().parent
OUT = HERE / "output" / "gurobi_campaigns" / "experiment_9"
RUNS = OUT / "runs"
LOG = OUT / "campaign.log"
VALIDATION = OUT / "validation.csv"
VERIFIED = HERE / "data" / "verified_instances"
EXP8 = HERE / "output" / "gurobi_campaigns" / "experiment_8" / "summary.csv"

BLOCKS = ('Moyen', 'Grand')
TIME_LIMIT = 1800.0
THREADS = 12
COMPACT_TIME = 60.0        # compact MILP start: initial columns and upper bound
MEASURE_TIME = 120.0       # root column generation kept for the bound statistics when the compact start already proved
ENUM_CAP = 20000           # feeders per source in the enumeration of Theorem 9
TARGET = 5                 # time limits within Grand before stopping
MAX_ATTEMPTS = 3
RETRY_WAIT = 30.0
LICENCE_WAIT = 60.0


def log(message: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def exp8() -> dict:
    if not EXP8.exists():
        return {}
    with open(EXP8, encoding="utf-8") as fh:
        return {r['instance']: r for r in csv.DictReader(fh)}


def instance_list() -> list:
    from src.instances import is_instance
    jobs = []
    for block in BLOCKS:
        files = [(load_count(p), p.name, p) for p in VERIFIED.glob(f"{block}_*.json") if is_instance(p)]
        jobs += [(p, block, n) for n, _, p in sorted(files)]
    return jobs


def read_result(stem: str):
    f = RUNS / safe(stem) / "result.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


# ------------------------------------------------------------------------------ one instance

def solve_instance(path: Path, block: str, time_limit: float, compact_proof: bool = True, measure: bool = True) -> dict:
    """The pipeline of section 6. `compact_proof`: a proof by the compact start ends the instance (campaign);
    False: the branch-and-price must prove it alone (validation)."""
    import gurobipy as gp
    import compact_milp as C
    import feeder_cg as F
    from TDA_algos import bounds as tda_bounds
    from verify import check_solution, necessary_conditions
    t0 = time.time()
    graph = quiet_load(path)
    res = dict(instance=path.stem, block=block, n_loads=load_count(path), n_nodes=graph.G.number_of_nodes(),
               n_edges=graph.G.number_of_edges(), status=None, proof=None, J=None, LB=None, gap=None, feasible=None,
               compact_J=None, compact_LB=None, compact_status=None, time_compact=None, root_lp=None, root_lb=None,
               root_converged=None, time_root=None, root_columns=None, enum_threshold=None, enum_columns=None,
               enum_complete=None, time_enum=None, nodes=None, iterations=None, pricings=None, pricings_not_proven=None,
               time_pricing=None, columns=None, max_lb_seen=None, time_total=None, error=None, trace=None)
    reasons = list(necessary_conditions(graph)) + list(tda_bounds.necessary_conditions(graph)['reasons'])
    if reasons:
        res.update(status='INFEASIBLE', proof='necessary condition', error="; ".join(map(str, reasons))[:300], time_total=time.time() - t0)
        return res
    env = gp.Env(empty=True)
    env.setParam('OutputFlag', 0)
    env.start()
    core = C.make_core(graph, reduce=True, env=env)
    log(f"  prep    {graph.G.number_of_nodes()}->{core.G.number_of_nodes()} nodes, {len(core.arcs)} arcs, {len(core.R)} sources, {len(core.T)} loads")
    t = time.time()
    sol = C.solve_direct(core, threads=THREADS, time_limit=COMPACT_TIME, env=env)
    res.update(compact_J=sol['obj_km'], compact_LB=sol['bound_km'], compact_status=sol['status'], time_compact=time.time() - t)
    log(f"  compact status {sol['status']}, J {km(sol['obj_km'])}, bound {km(sol['bound_km'])}, {time.time() - t:.1f} s")
    compact_proved = sol['status'] == gp.GRB.OPTIMAL and sol['arcs_used'] is not None
    watchdog = F.Watchdog()
    watchdog.start()
    bp = F.BranchAndPrice(core, env, threads=THREADS, log=log)
    bp.enumerate_cap = ENUM_CAP
    if sol['arcs_used']:
        bp.add_network(sol['arcs_used'], 'compact MILP start')
    bp.add_paths()
    if compact_proved and compact_proof:
        out = bp.run(min(MEASURE_TIME, time_limit), watchdog) if measure else None
        final_arcs = sol['arcs_used']
        status, proof, lb = 'OPTIMAL', 'compact start', sol['obj_km']
        if out and out['status'] == 'SUSPENDED':
            status = 'SUSPENDED'
    else:
        out = bp.run(max(10.0, time_limit - (time.time() - t0)), watchdog)
        status = out['status']
        proof = 'enumeration' if bp.stats.get('enum_ip_proven') else ('branch-and-price' if status == 'OPTIMAL' else None)
        final_arcs = bp.network()
        lb = out['lb']
        if sol['bound_km'] is not None and lb is not None:
            lb = max(lb, sol['bound_km'])          # both bounds are valid
        if status == 'TIME_LIMIT' and lb is not None and out['ub'] is not None and out['ub'] - lb < 0.995 * (core.delta or 1e-6):
            status, proof = 'OPTIMAL', 'compact bound'
    watchdog.stop = True
    if watchdog.suspended:
        status = 'SUSPENDED'
    if out:
        st_ = out['stats']
        root = out.get('root') or {}
        res.update(root_lp=(root.get('lp') or 0) + core.const if root else None, root_lb=(root.get('lb') or 0) + core.const if root else None,
                   root_converged=root.get('converged'), time_root=root.get('time'), root_columns=root.get('columns'),
                   enum_threshold=st_.get('enum_threshold'), enum_columns=st_.get('enum_new_columns'), enum_complete=st_.get('enum_complete'),
                   time_enum=st_.get('time_enum'), nodes=st_['nodes'], iterations=st_['iterations'], pricings=st_['pricings'],
                   pricings_not_proven=st_['pricings_not_proven'], time_pricing=st_['time_pricing'], columns=len(bp.master.cols),
                   max_lb_seen=st_['max_lb_seen'] + core.const if math.isfinite(st_['max_lb_seen']) else None,
                   trace=[(t_, z + core.const, b + core.const) for t_, z, b in bp.trace[-400:] if math.isfinite(b)])
    if final_arcs:
        trees = C.trees_from_arcs(core, final_arcs)
        cert = check_solution(graph, trees)
        res.update(J=cert['J'], feasible=bool(cert['feasible']))
        if not cert['feasible']:
            status = 'VERIFY_FAILED'
            res['error'] = str(cert.get('errors'))[:300]
        (RUNS / safe(path.stem)).mkdir(parents=True, exist_ok=True)
        (RUNS / safe(path.stem) / "network.json").write_text(json.dumps({str(r): e for r, e in trees.items()}), encoding='utf-8')
    res.update(status=status, proof=proof, LB=lb if status != 'OPTIMAL' else res['J'], time_total=time.time() - t0)
    if res['J'] and res['LB'] is not None:
        res['gap'] = max(0.0, (res['J'] - res['LB']) / res['J'])
    return res


def run_instance(a) -> None:
    path = Path(a.path)
    rundir = RUNS / safe(path.stem)
    rundir.mkdir(parents=True, exist_ok=True)
    try:
        res = solve_instance(path, a.block, a.time_limit)
    except Exception as exc:
        res = dict(instance=path.stem, block=a.block, status='ERROR', error=repr(exc), traceback=traceback.format_exc()[-2000:])
        log(f"  ERROR   {path.stem}: {exc!r}")
    (rundir / "result.json").write_text(json.dumps(res, indent=1, default=str), encoding='utf-8')


# ------------------------------------------------------------------------------ campaign

def wait_for_licence() -> None:
    import gurobipy as gp
    since = None
    while True:
        try:
            env = gp.Env(empty=True)
            env.setParam('OutputFlag', 0)
            env.start()
            env.dispose()
            if since is not None:
                log(f"  licence back after {hms(time.time() - since)}")
            return
        except gp.GurobiError as exc:
            if since is None:
                since = time.time()
                log(f"  licence unavailable, waiting for it: {exc}")
            time.sleep(LICENCE_WAIT)


def run_one(path: Path, block: str, n_loads: int, rank: str, a):
    hard = a.time_limit + COMPACT_TIME + 900
    code = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait_for_licence()
        log(f"LAUNCH  [{rank}] {path.stem} ({block}, {n_loads} loads)" + (f", attempt {attempt}" if attempt > 1 else ""))
        with open(OUT / "errors.txt", "a", encoding="utf-8") as err:
            proc = subprocess.Popen([sys.executable, __file__, '_instance', str(path), '--block', block, '--time-limit', str(a.time_limit)],
                                    cwd=HERE, stdout=subprocess.DEVNULL, stderr=err)
            try:
                proc.wait(timeout=hard)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
                proc.wait(30)
        code = (proc.returncode or 0) & 0xFFFFFFFF
        res = read_result(path.stem)
        if res is None or res['status'] in ('SUSPENDED', 'ERROR') and attempt < MAX_ATTEMPTS:
            reason = "machine suspended" if res and res['status'] == 'SUSPENDED' else (res or {}).get('error') or f"no result, exit code {code:#x}"
            log(f"  retry   {path.stem}: {str(reason)[:150]}")
            (RUNS / safe(path.stem) / "result.json").unlink(missing_ok=True)
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_WAIT)
            continue
        return res
    if code in SESSION_CODES:
        return None
    res = dict(instance=path.stem, block=block, n_loads=n_loads, status='ERROR', error=f'exit code {code:#x}')
    (RUNS / safe(path.stem)).mkdir(parents=True, exist_ok=True)
    (RUNS / safe(path.stem) / "result.json").write_text(json.dumps(res, indent=1), encoding='utf-8')
    return res


def conflict(res: dict, ref: dict):
    """A contradiction with a proven result of Experiment 8, or None."""
    r = ref.get(res['instance'])
    if not r or not r.get('J'):
        return None
    j8 = float(r['J'])
    if res['status'] == 'OPTIMAL' and r['status'] == 'OPTIMAL' and abs(res['J'] - j8) > 1e-3:
        return f"optimum {res['J']:.4f} differs from Experiment 8 {j8:.4f}"
    if res.get('LB') is not None and res['LB'] > j8 + 1e-4:
        return f"bound {res['LB']:.4f} above the Experiment 8 network {j8:.4f}"
    if res.get('max_lb_seen') is not None and res['max_lb_seen'] > j8 + 1e-4:
        return f"an iteration bound {res['max_lb_seen']:.4f} is above the Experiment 8 network {j8:.4f}"
    if res['status'] == 'OPTIMAL' and r['status'] == 'TIME_LIMIT' and r.get('LB') and res['J'] < float(r['LB']) - 1e-4:
        return f"optimum {res['J']:.4f} below the Experiment 8 bound {float(r['LB']):.4f}"
    return None


SUMMARY_COLS = ('instance', 'block', 'n_loads', 'n_nodes', 'n_edges', 'status', 'proof', 'J', 'LB', 'gap', 'feasible', 'compact_J',
                'compact_LB', 'compact_status', 'time_compact', 'root_lp', 'root_lb', 'root_converged', 'time_root', 'root_columns',
                'enum_threshold', 'enum_columns', 'enum_complete', 'time_enum', 'nodes', 'iterations', 'pricings', 'pricings_not_proven',
                'time_pricing', 'columns', 'max_lb_seen', 'time_total', 'error')


def write_summary(results: list) -> None:
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(SUMMARY_COLS)
        for r in results:
            w.writerow([r.get(c) for c in SUMMARY_COLS])


def run_campaign(a) -> None:
    if not VALIDATION.exists() or 'FAIL' in VALIDATION.read_text(encoding='utf-8'):
        sys.exit("The validation has not passed: run `python run_feeder_campaign.py validate` first.")
    RUNS.mkdir(parents=True, exist_ok=True)
    keep_awake()
    t0 = time.time()
    ref = exp8()
    jobs = instance_list()
    results = [r for r in (read_result(p.stem) for p, _, _ in jobs) if r is not None]
    log("=" * 88)
    log(f"CAMPAIGN START: {len(jobs)} instances (Moyen then Grand), {a.time_limit:.0f} s and {THREADS} threads each. "
        f"Stop after {a.target} time limits within Grand. Already done: {len(results)}.")
    for i, (path, block, n_loads) in enumerate(jobs, 1):
        tl_grand = sum(r['status'] == 'TIME_LIMIT' and r['block'] == 'Grand' for r in results)
        if tl_grand >= a.target:
            break
        if read_result(path.stem) is not None:
            continue
        res = run_one(path, block, n_loads, f"{i}/{len(jobs)}", a)
        if res is None:
            log(f"CAMPAIGN INTERRUPTED: the Windows session is closing. Run the same command again to resume.")
            sys.exit(3)
        results.append(res)
        write_summary(results)
        bad = conflict(res, ref)
        if bad:
            log(f"CONFLICT {path.stem}: {bad}. The campaign stops: a result contradicts Experiment 8.")
            sys.exit(4)
        c = {s: sum(r['status'] == s for r in results) for s in ('OPTIMAL', 'TIME_LIMIT', 'ERROR', 'VERIFY_FAILED')}
        log(f"FINISH  {path.stem}: {res['status']} ({res.get('proof')}) | J = {km(res.get('J'))} | bound = {km(res.get('LB'))} | "
            f"gap = {100 * (res.get('gap') or 0):.2f}% | root bound {km(res.get('root_lb'))} | total {hms(res.get('time_total') or 0)}")
        log(f"STATUS  {len(results)}/{len(jobs)} done | {c['OPTIMAL']} optimal | {c['TIME_LIMIT']} time limits "
            f"({sum(r['status'] == 'TIME_LIMIT' and r['block'] == 'Grand' for r in results)}/{a.target} in Grand) | "
            f"{c['ERROR'] + c['VERIFY_FAILED']} errors | elapsed {hms(time.time() - t0)}")
    log(f"CAMPAIGN END after {hms(time.time() - t0)}: {len(results)} instances.")
    print("CAMPAIGN END", flush=True)


# ------------------------------------------------------------------------------ validation

VALIDATION_SET = ['Petit_N60_S1_0.15_Ete', 'Petit_N60_S2_0.25_Hiver', 'Petit_N75_S1_0.20_Hiver', 'Petit_N90_S3_0.25_Hiver',
                  'Petit_N90_S1_0.25_Hiver', 'Moyen_N150_S6_0.25_Ete', 'Moyen_N150_S2_0.15_Hiver', 'Moyen_N200_S4_0.25_Ete']


def validate(a) -> None:
    """The branch-and-price alone (a compact proof does not count) must find the Experiment 8 optimum, and no bound
    of any iteration may exceed it."""
    OUT.mkdir(parents=True, exist_ok=True)
    ref = exp8()
    rows, ok = [], True
    log("VALIDATION: the branch-and-price alone on 8 instances with an optimum proven in Experiment 8")
    for stem in VALIDATION_SET:
        block = stem.split('_')[0]
        res = solve_instance(VERIFIED / f"{stem}.json", block, a.time_limit, compact_proof=False)
        j8 = float(ref[stem]['J'])
        same = res['status'] == 'OPTIMAL' and res['J'] is not None and abs(res['J'] - j8) < 1e-3
        bounds = res['max_lb_seen'] is None or res['max_lb_seen'] <= j8 + 1e-4
        passed = same and bounds and bool(res['feasible']) and res['proof'] in ('enumeration', 'branch-and-price')
        ok &= passed
        rows.append([stem, j8, res['status'], res['proof'], res['J'], res['max_lb_seen'], res['root_lb'], round(res['time_total'], 1), 'PASS' if passed else 'FAIL'])
        log(f"  check   {stem}: expected {j8:.4f}, got {res['status']} {km(res['J'])} by {res['proof']}, root bound {km(res['root_lb'])}, "
            f"largest iteration bound {km(res['max_lb_seen'])}, {res['time_total']:.0f} s -> {'PASS' if passed else 'FAIL'}")
    with open(VALIDATION, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(['instance', 'optimum_exp8', 'status', 'proof', 'J', 'largest_iteration_bound', 'root_bound', 'time', 'result'])
        w.writerows(rows)
    log(f"VALIDATION {'PASSED' if ok else 'FAILED'}")


# ------------------------------------------------------------------------------ report

def report(_) -> None:
    jobs = instance_list()
    results = [r for r in (read_result(p.stem) for p, _, _ in jobs) if r is not None]
    ref = exp8()
    lines = [f"Generated from {len(results)} runs. Lengths in km, times in s.\n"]
    for block in BLOCKS:
        rs = [r for r in results if r['block'] == block]
        if not rs:
            continue
        lines.append(f"## {block}\n")
        lines.append("| Instance | Loads | Status | Proof | J | Bound | Gap % | Compact 60 s | Root bound % | Exp. 8 | Enum. columns | Nodes | Total |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in rs:
            e = ref.get(r['instance'], {})
            pct = f"{100 * r['root_lb'] / r['J']:.2f}" if r.get('root_lb') and r.get('J') else ''
            lines.append(f"| {r['instance']} | {r.get('n_loads')} | {r['status']} | {r.get('proof') or ''} | {km(r.get('J'))} | {km(r.get('LB'))} | "
                         f"{100 * (r.get('gap') or 0):.2f} | {r.get('compact_status')} | {pct} | {e.get('status', '')} {e.get('J', '')[:8]} | "
                         f"{r.get('enum_columns') or ''} | {r.get('nodes') or ''} | {(r.get('time_total') or 0):.0f} |")
        lines.append("")
    (OUT / "report_tables.md").write_text("\n".join(lines), encoding='utf-8')
    print("Written", OUT / "report_tables.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    v = sub.add_parser('validate')
    v.add_argument('--time-limit', type=float, default=900.0)
    v.set_defaults(func=validate)
    r = sub.add_parser('run')
    r.add_argument('--time-limit', type=float, default=TIME_LIMIT)
    r.add_argument('--target', type=int, default=TARGET)
    r.set_defaults(func=run_campaign)
    sub.add_parser('report').set_defaults(func=report)
    i = sub.add_parser('_instance')
    i.add_argument('path')
    i.add_argument('--block', default='Moyen')
    i.add_argument('--time-limit', type=float, default=TIME_LIMIT)
    i.set_defaults(func=run_instance)
    a = ap.parse_args()
    a.func(a)


if __name__ == '__main__':
    main()
