"""
Campaign of Experiment 10: a network and a certified gap by region decomposition, on Grand and TrèsGrand
(experiments/experiment_10_region_decomposition.md). Method in region_decomp.py.

  python run_region_campaign.py validate                 gates on instances with a proven optimum (Experiment 8)
  python run_region_campaign.py run [--blocks Grand,TrèsGrand] [--time-limit 1800] [--shard 0/3]
  python run_region_campaign.py report                   summary.csv and report_tables.md from the results

Run from projetX/projetX with PYTHONUTF8=1. Output: output/gurobi_campaigns/experiment_10/.
A run resumes: an instance with a result.json is skipped. `--shard k/n` keeps the instances of rank k modulo n,
so that n machines sharing (or later merging) the output folder split the campaign without overlap.
"""
import argparse
import csv
import json
import math
import os
import signal
import statistics as st
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from run_compact_campaign import hms, keep_awake, km, load_count, quiet_load, safe

HERE = Path(__file__).resolve().parent
OUT = HERE / "output" / "gurobi_campaigns" / "experiment_10"
RUNS = OUT / "runs"
LOG = OUT / "campaign.log"
VALIDATION = OUT / "validation.csv"
VERIFIED = HERE / "data" / "verified_instances"
EXP8 = HERE / "output" / "gurobi_campaigns" / "experiment_8" / "summary.csv"

BLOCKS = ('Grand', 'TrèsGrand')
TIME_LIMIT = 1800.0
WORKERS, THREADS = 4, 3            # region solves in parallel x Gurobi threads each
SHARE_ENTRY, SHARE_ROOT, SHARE_LNS = 0.10, 0.15, 0.45     # shares of the time limit; the bound takes the rest
ENTRY_CAP, ENTRY_SUB = 300.0, 3.0  # entry-count cuts: seconds in total, seconds per load set
Q_CONSTRUCT, Q_DUAL = 45, 45       # loads per group of source cells: first network, bound
K0, K_MAX, SUB_TIME = 20, 60, 30.0
REGION_TIME = 30.0
MAX_ATTEMPTS = 3
RETRY_WAIT, LICENCE_WAIT = 30.0, 60.0
CLOSING = 0.995                    # J - LB < 0.995 delta proves optimality (rule S1 of Experiment 8)


def log(message: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def instance_list(blocks) -> list:
    from src.instances import is_instance
    jobs = []
    for block in blocks:
        files = [(load_count(p), p.name, p) for p in VERIFIED.glob(f"{block}_*.json") if is_instance(p)]
        jobs += [(p, block, n) for n, _, p in sorted(files)]
    return jobs


def read_result(stem: str):
    f = RUNS / safe(stem) / "result.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


# ------------------------------------------------------------------------------ one instance

def solve_instance(path: Path, block: str, time_limit: float, workers: int = WORKERS, threads: int = THREADS, say=log) -> dict:
    """Steps of the experiment on one instance: entry cuts, root bound, network by regions, bound by regions, verify.py."""
    import gurobipy as gp
    import numpy as np
    import compact_milp as C
    import region_decomp as RD
    from TDA_algos import bounds as tda_bounds
    from verify import necessary_conditions
    t_start = time.time()
    rundir = RUNS / safe(path.stem)
    rundir.mkdir(parents=True, exist_ok=True)
    res = dict(instance=path.stem, block=block, n_loads=load_count(path), status=None, J=None, LB=None, gap=None, feasible=None,
               time_limit=time_limit, workers=workers, threads=threads, error=None)

    def finish(status: str) -> dict:
        res.update(status=status, time_total=time.time() - t_start)
        for f in ("core_lns.pkl", "core_entry.pkl", "regions_dual.pkl"):
            (rundir / f).unlink(missing_ok=True)
        return res

    graph = quiet_load(path)
    reasons = list(necessary_conditions(graph)) + list(tda_bounds.necessary_conditions(graph)['reasons'])
    if reasons:
        res['error'] = "; ".join(str(r) for r in reasons)
        return finish('INFEASIBLE')
    env = gp.Env(empty=True)
    env.setParam('OutputFlag', 0)
    env.start()
    core = C.make_core(graph, reduce=True, env=env)
    geo = RD.Geometry(core)
    res.update(n_nodes=len(core.G), n_arcs=len(core.arcs), n_sources=len(core.R), granularity=core.delta)
    say(f"  prep    {len(core.G)} nodes, {len(core.arcs)} arcs, {len(core.R)} sources, {len(core.T)} loads")

    # entry-count cuts, then the root LP
    t0 = time.time()
    ec = RD.entry_cuts(core, geo, rundir, workers * threads, time_limit=ENTRY_SUB, budget=min(SHARE_ENTRY * time_limit, ENTRY_CAP), log=say)
    res.update(time_entry=time.time() - t0, entry_sets=ec['n_sets'], entry_done=ec['done'], entry_cuts=len(ec['cut_sets']))
    t0 = time.time()
    root = RD.fast_root(core, graph, geo, time_limit=SHARE_ROOT * time_limit, threads=workers * threads, env=env, pool=ec['cut_sets'])
    res.update(time_root=time.time() - t0, lp_first=None if root['z0'] is None else root['z0'] + core.const,
               n_directed=root['n_directed'], n_feeder_cuts=root['n_feeder'], n_entry_used=root['n_pool'], root_rounds=root['rounds'])
    if root['z'] is None:
        res['error'] = f"root LP status {root['status']}"
        return finish('INFEASIBLE_LP' if root['status'] == gp.GRB.INFEASIBLE else 'ERROR')
    z_dual, _ = C.safe_dual_bound(root['lp'])
    lb_root = z_dual + core.const
    res.update(lp_root=root['z'] + core.const, lb_root=lb_root)
    say(f"  root    LP {km(res['lp_first'])} -> {km(lb_root)} with {root['n_directed']} directed, {root['n_feeder']} persistence and "
        f"{root['n_pool']} entry cuts, {root['rounds']} rounds, {res['time_root']:.0f} s")

    # network by regions
    t0 = time.time()
    pool = RD.RegionPool(core, rundir, workers, threads, cuts=RD.soft_cut_rows(core, geo, root['cut_sets']))
    try:
        net = RD.lns(core, graph, geo, pool, SHARE_LNS * time_limit, log=say, q_construct=Q_CONSTRUCT, k0=K0, k_max=K_MAX, sub_time=SUB_TIME)
    finally:
        pool.close()
    state = net['state']
    cert = state['cert']
    res.update(time_network=time.time() - t0, lns_stop=net['stop'], lns_moves=net['moves'], lns_k=net['k'], unconnected=state['uncovered'],
               lns_trace=[(round(t, 1), round(v, 4), u) for t, v, u in net['trace']], feasible=bool(cert['feasible']),
               violations={k: v[0] for k, v in cert['violations'].items()}, errors=[str(e)[:200] for e in cert['errors']])
    if cert['feasible']:
        res.update(J=cert['J'], trees={str(r): e for r, e in state['trees'].items()})
    say(f"  network J {km(res['J'])} ({state['uncovered']} loads unconnected), {net['moves']['improved']}/{net['moves']['tried']} region moves "
        f"improved, stop: {net['stop']}, {res['time_network']:.0f} s")

    # bound by regions
    t0 = time.time()
    incumbent = C.start_from_trees(core, state['trees']) if cert['feasible'] else None
    regions = [geo.source_region(g) for g in geo.source_groups(Q_DUAL)]
    n_workers = max(1, min(workers, len(regions)))
    rd = RD.RegionalDual(core, root, geo, regions, rundir, n_workers, max(threads, workers * threads // n_workers), log=say)
    try:
        budget = max(time_limit - (time.time() - t_start), 0.1 * time_limit)
        dual = rd.run(budget, region_time=REGION_TIME, incumbent=incumbent, ub=res['J'] if res['J'] is not None else math.inf)
    finally:
        rd.close()
    lb = max(lb_root, dual['best']) if math.isfinite(dual['best']) else lb_root
    res.update(time_dual=time.time() - t0, lb_regional_first=dual['first'] if math.isfinite(dual['first']) else None,
               lb_regional=dual['best'] if math.isfinite(dual['best']) else None, dual_iterations=dual['iterations'],
               dual_serious=dual['serious'], dual_stop=dual['stop'], dual_stats=dual['stats'], LB=lb,
               dual_trace=[(round(t, 1), round(b, 4)) for t, b, _, _ in dual['trace']])
    say(f"  bound   root {km(lb_root)}, regions at LP duals {km(res['lb_regional_first'])}, after {dual['iterations']} bundle iterations "
        f"{km(res['lb_regional'])} ({dual['stats']['regions']} regions), {res['time_dual']:.0f} s")
    if res['J'] is None:
        return finish('NO_NETWORK')
    res['gap'] = (res['J'] - lb) / res['J']
    closing = CLOSING * core.delta if core.delta else 1e-6
    return finish('OPTIMAL' if res['J'] - lb < closing else 'GAP')


def run_instance(a) -> None:
    path = Path(a.path)
    rundir = RUNS / safe(path.stem)
    rundir.mkdir(parents=True, exist_ok=True)
    try:
        res = solve_instance(path, a.block, a.time_limit, a.workers, a.threads)
    except Exception as exc:
        res = dict(instance=path.stem, block=a.block, status='ERROR', error=repr(exc), traceback=traceback.format_exc()[-3000:])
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


def kill_tree(proc) -> None:
    """Stops an instance process and its workers, on Windows and on Linux."""
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass


def run_one(path: Path, block: str, n_loads: int, rank: str, a):
    hard = 2.0 * a.time_limit + 1800
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait_for_licence()
        log(f"LAUNCH  [{rank}] {path.stem} ({block}, {n_loads} loads)" + (f", attempt {attempt}" if attempt > 1 else ""))
        with open(OUT / "errors.txt", "a", encoding="utf-8") as err:
            proc = subprocess.Popen([sys.executable, __file__, '_instance', str(path), '--block', block, '--time-limit', str(a.time_limit),
                                     '--workers', str(a.workers), '--threads', str(a.threads)],
                                    cwd=HERE, stdout=subprocess.DEVNULL, stderr=err, start_new_session=os.name != 'nt')
            try:
                proc.wait(timeout=hard)
            except subprocess.TimeoutExpired:
                kill_tree(proc)
                proc.wait(30)
        res = read_result(path.stem)
        if (res is None or res['status'] == 'ERROR') and attempt < MAX_ATTEMPTS:
            log(f"  retry   {path.stem}: {str((res or {}).get('error') or 'no result')[:150]}")
            (RUNS / safe(path.stem) / "result.json").unlink(missing_ok=True)
            time.sleep(RETRY_WAIT)
            continue
        if res is None:
            res = dict(instance=path.stem, block=block, n_loads=n_loads, status='ERROR', error=f'no result, exit code {proc.returncode}')
            (RUNS / safe(path.stem)).mkdir(parents=True, exist_ok=True)
            (RUNS / safe(path.stem) / "result.json").write_text(json.dumps(res, indent=1), encoding='utf-8')
        return res


SUMMARY_COLS = ('instance', 'block', 'n_loads', 'n_nodes', 'n_arcs', 'n_sources', 'status', 'J', 'LB', 'gap', 'feasible', 'unconnected',
                'lp_first', 'lb_root', 'lb_regional_first', 'lb_regional', 'entry_cuts', 'n_entry_used', 'n_directed', 'n_feeder_cuts',
                'root_rounds', 'dual_iterations', 'dual_serious', 'lns_stop', 'time_entry', 'time_root', 'time_network', 'time_dual',
                'time_total', 'time_limit', 'workers', 'threads', 'error')


def all_results() -> list:
    out = []
    for f in sorted(RUNS.glob("*/result.json")):
        out.append(json.loads(f.read_text(encoding='utf-8')))
    return out


def write_summary() -> list:
    results = sorted(all_results(), key=lambda r: (BLOCKS.index(r['block']) if r.get('block') in BLOCKS else -1, r.get('n_loads') or 0, r['instance']))
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(SUMMARY_COLS)
        for r in results:
            w.writerow([r.get(c) for c in SUMMARY_COLS])
    return results


def run_campaign(a) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    keep_awake()
    t0 = time.time()
    blocks = [b for b in a.blocks.split(',') if b]
    jobs = instance_list(blocks)
    k, n = (int(v) for v in a.shard.split('/'))
    mine = [(i, job) for i, job in enumerate(jobs) if i % n == k and (not a.only or a.only in job[0].stem)]
    if a.limit:
        mine = mine[:a.limit]
    log("=" * 88)
    log(f"CAMPAIGN START on {os.environ.get('COMPUTERNAME') or os.uname().nodename}: {len(mine)} of {len(jobs)} instances "
        f"({a.blocks}, shard {a.shard}), {a.time_limit:.0f} s, {a.workers} workers x {a.threads} threads each.")
    done = 0
    for i, (path, block, n_loads) in mine:
        if read_result(path.stem) is not None:
            continue
        res = run_one(path, block, n_loads, f"{i + 1}/{len(jobs)}", a)
        done += 1
        write_summary()
        log(f"FINISH  {path.stem}: {res['status']} | J = {km(res.get('J'))} | bound = {km(res.get('LB'))} | "
            f"gap = {100 * (res.get('gap') or 0):.2f}% | total {hms(res.get('time_total') or 0)} | elapsed {hms(time.time() - t0)}")
    log(f"CAMPAIGN END after {hms(time.time() - t0)}: {done} instances run.")


# ------------------------------------------------------------------------------ validation

VALIDATION_SET = ['Petit_N60_S1_0.15_Ete', 'Petit_N60_S2_0.25_Hiver', 'Petit_N90_S3_0.25_Hiver', 'Petit_N90_S1_0.25_Hiver',
                  'Moyen_N150_S6_0.25_Ete', 'Moyen_N150_S2_0.15_Hiver', 'Moyen_N200_S4_0.25_Ete', 'Moyen_N200_S6_0.25_Hiver',
                  'Moyen_N250_S6_0.20_Ete', 'Moyen_N250_S4_0.20_Hiver']


def validate(a) -> None:
    """On instances with an optimum proven in Experiment 8: every bound must be <= J*, and the network must be valid with J >= J*."""
    with open(EXP8, encoding="utf-8") as fh:
        ref = {r['instance']: r for r in csv.DictReader(fh)}
    OUT.mkdir(parents=True, exist_ok=True)
    rows, ok_all = [], True
    for name in VALIDATION_SET:
        r8 = ref.get(name)
        if not r8 or r8['status'] != 'OPTIMAL':
            continue
        j8 = float(r8['J'])
        log(f"VALIDATE {name} (J* = {j8:.4f})")
        res = solve_instance(VERIFIED / f"{name}.json", name.split('_')[0], a.time_limit, a.workers, a.threads)
        bounds = {k: res.get(k) for k in ('lb_root', 'lb_regional_first', 'lb_regional', 'LB')}
        ok_bound = all(v is None or v <= j8 + 1e-4 for v in bounds.values())
        ok_net = bool(res.get('feasible')) and res['J'] >= j8 - 1e-4
        ok_all &= ok_bound and ok_net
        rows.append([name, j8, res.get('J'), res.get('LB'), bounds['lb_root'], bounds['lb_regional_first'], bounds['lb_regional'],
                     None if res.get('J') is None else 100 * (res['J'] - j8) / j8, 'PASS' if ok_bound and ok_net else 'FAIL'])
        log(f"  {rows[-1][-1]}: J {km(res.get('J'))} (+{rows[-1][-2] or 0:.2f}%), bounds root {km(bounds['lb_root'])}, "
            f"regions {km(bounds['lb_regional_first'])} -> {km(bounds['lb_regional'])}")
    with open(VALIDATION, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(['instance', 'J_star', 'J', 'LB', 'lb_root', 'lb_regional_first', 'lb_regional', 'J_above_opt_pct', 'check'])
        w.writerows(rows)
    log("VALIDATION " + ("PASSED" if ok_all else "FAILED"))


# ------------------------------------------------------------------------------ report

def report(_) -> None:
    results = write_summary()
    lines = ["# Experiment 10: generated tables", ""]

    def pct(v):
        return "" if v is None else f"{100 * v:.2f}"

    lines += ["| Instance | Loads | Sources | Status | J | Bound | Gap % | Root | Regions, LP duals | Regions, bundle | Network (s) | Total (s) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['instance']} | {r.get('n_loads')} | {r.get('n_sources', '')} | {r['status']} | {km(r.get('J'))} | {km(r.get('LB'))} | "
                     f"{pct(r.get('gap'))} | {km(r.get('lb_root'))} | {km(r.get('lb_regional_first'))} | {km(r.get('lb_regional'))} | "
                     f"{(r.get('time_network') or 0):.0f} | {(r.get('time_total') or 0):.0f} |")
    lines += ["", "| Class | Runs | Valid network | Median gap % | Worst gap % | Median total (s) |", "|---|---|---|---|---|---|"]
    for block in BLOCKS:
        rs = [r for r in results if r.get('block') == block]
        gaps = [100 * r['gap'] for r in rs if r.get('gap') is not None]
        if rs:
            lines.append(f"| {block} | {len(rs)} | {sum(bool(r.get('feasible')) for r in rs)} | "
                         f"{st.median(gaps) if gaps else float('nan'):.2f} | {max(gaps) if gaps else float('nan'):.2f} | "
                         f"{st.median([r.get('time_total') or 0 for r in rs]):.0f} |")
    (OUT / "report_tables.md").write_text("\n".join(lines) + "\n", encoding='utf-8')
    print("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('run', 'validate', '_instance'):
        p = sub.add_parser(name)
        p.add_argument('--time-limit', type=float, default=TIME_LIMIT if name != 'validate' else 300.0)
        p.add_argument('--workers', type=int, default=WORKERS)
        p.add_argument('--threads', type=int, default=THREADS)
        if name == 'run':
            p.add_argument('--blocks', default=','.join(BLOCKS))
            p.add_argument('--shard', default='0/1')
            p.add_argument('--only', default='')
            p.add_argument('--limit', type=int, default=0)
        if name == '_instance':
            p.add_argument('path')
            p.add_argument('--block', required=True)
    sub.add_parser('report')
    a = ap.parse_args()
    {'run': run_campaign, 'validate': validate, '_instance': run_instance, 'report': report}[a.cmd](a)


if __name__ == '__main__':
    main()
