"""
Experiment 8 campaign: compact MILP, exact decompositions, five initializations in a race.
Method and proofs: experiments/experiment_8_compact_milp_decomposition.md.

Instances: the Petit, then Moyen, Grand and TrèsGrand of verified_instances (top level
only, so unfeasible/ is excluded), each size class by increasing load count.
The campaign stops after TIMEOUT_TARGET instances reach the time limit without a proof.
Nothing else stops it: an error or a memory stop is recorded and the next instance runs.
If the Windows session closes, the instance is not recorded and a new run resumes it.

Written to output/gurobi_campaigns/experiment_8/:
  campaign.log            one line per event, no solver output
  summary.csv, arms.csv   one line per instance, one line per instance and arm
  validation.csv          the checks required before the campaign
  runs/<instance>/        result.json, one JSON per arm
  gurobi_logs/            one Gurobi log per arm and instance

An instance already in runs/ is not run again, so a stopped campaign resumes.

Usage, from projetX/projetX:
  python run_compact_campaign.py validate
  python run_compact_campaign.py run [--time-limit 1200] [--target 5]
  python run_compact_campaign.py report
"""
import argparse
import contextlib
import csv
import ctypes
import io
import json
import logging
import math
import multiprocessing as mp
import pickle
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "output" / "gurobi_campaigns" / "experiment_8"
RUNS = OUT / "runs"
GUROBI_LOGS = OUT / "gurobi_logs"
LOG = OUT / "campaign.log"
VALIDATION = OUT / "validation.csv"
VERIFIED = HERE / "data" / "verified_instances"
EXP5 = HERE / "output" / "gurobi_lower_bounds_n60" / "results.csv"
EXP6 = HERE / "output" / "gurobi_campaign" / "summary.csv"
UNFEASIBLE = VERIFIED / "unfeasible"

BLOCKS = ('Petit', 'Moyen', 'Grand', 'TrèsGrand')
SESSION_CODES = {0xC000026B, 0xC000013A}     # exit codes of a process killed by a closing session or an interrupt
RETRY_WAIT = 30.0
LICENCE_WAIT = 60.0     # seconds between two attempts to get a Gurobi licence token
TIMEOUT_TARGET = 5
ARMS = ('A0', 'A1', 'A2', 'A3', 'A4', 'A5')
ARM_LABEL = {'A0': 'no start', 'A1': 'savings', 'A2': 'merge tree', 'A3': 'merge tree + LS', 'A4': 'portfolio', 'A5': 'restricted MILP'}
ARM_HEURISTIC = {'A1': 'departs_savings', 'A2': 'departs_mergetree', 'A3': 'mergetree+ls_all', 'A4': 'portfolio'}
THREADS_PER_ARM = 2
MEM_GB, NODEFILE_GB = 3.0, 0.5
HEURISTIC_TIME, FAST_HEURISTIC_TIME = 900.0, 300.0
ROOT_TIME, REGIONAL_BUDGET, RESTRICTED_TIME, PARTS_TIME = 300.0, 120.0, 60.0, 300.0
SUSPEND_JUMP = 30.0     # seconds without a tick of the race loop: the machine was suspended
MAX_ATTEMPTS = 3
PROOF_MARGIN = 0.995    # UB - LB < 0.995 delta closes the gap, since lengths are multiples of delta
GRACE = 30.0            # seconds the other arms keep running after a proof, at least
EPS = 1e-6


def safe(name: str) -> str:
    """File name without accents (Gurobi deforms them in its log file names)."""
    return name.replace('è', 'e').replace('È', 'E')


def log(message: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def hms(seconds: float) -> str:
    seconds = int(round(max(seconds, 0)))
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m{seconds % 60:02d}s"


def km(v) -> str:
    return "none" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:.2f}"


def quiet_load(path):
    from src.instances import load_instance
    logging.disable(logging.INFO)
    with contextlib.redirect_stdout(io.StringIO()):
        return load_instance(path)


def load_count(path: Path) -> int:
    with open(path, encoding="utf-8") as fh:
        return sum(n['type'] in ('Conso', 'Prod') for n in json.load(fh)['nodes'])


def instance_list() -> list:
    """[(path, block, loads)]: Petit, Moyen, Grand, then TrèsGrand, each by increasing load count."""
    from src.instances import is_instance
    jobs = []
    for block in BLOCKS:
        files = [(load_count(p), p.name, p) for p in VERIFIED.glob(f"{block}_*.json") if is_instance(p)]
        jobs += [(p, block, n) for n, _, p in sorted(files)]
    return jobs


def keep_awake() -> None:
    """Asks Windows not to suspend the machine while this process runs (released at exit)."""
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    except (AttributeError, OSError):
        pass


# ------------------------------------------------------------------------------ the five initializations

def _heuristics_job(path: str, out: str, fast: bool) -> None:
    """Process: the TDA heuristics of Experiment 7, written to `out` as {name: {trees, J, feasible, time}}."""
    logging.disable(logging.INFO)
    g = quiet_load(path)
    if fast:
        res = _fast_heuristics(g)
    else:
        import run_tda_plne as RT
        res = {k: dict(trees=v['trees'], J=v['cert']['J'], feasible=bool(v['cert']['feasible']), time=v['time'])
               for k, v in RT.heuristics(g, ls_time=10.0).items()}
    with open(out, 'wb') as fh:
        pickle.dump(res, fh)


def _fast_heuristics(g) -> dict:
    """Fallback when the full portfolio does not finish in time: merge tree, savings, merge tree + local search."""
    from TDA_algos import departs, local_search, partition
    from run_tda_plne import STD
    from verify import check_solution, solution_key
    std = {n: partition.standard_inits(g)[n] for n in STD}
    out, mt = {}, None

    def add(name, trees, t):
        cert = check_solution(g, trees)
        out[name] = dict(trees=trees, J=cert['J'], feasible=bool(cert['feasible']), time=t, key=solution_key(cert))

    for m in ('savings', 'mergetree'):
        t = time.perf_counter()
        best = partition.best_of(g, std, tree_builder=partition.departs_builder(m))
        add(f'departs_{m}', best['trees'], time.perf_counter() - t)
        if m == 'mergetree':
            mt = best
    t = time.perf_counter()
    tr, _ = local_search.local_search(g, mt['trees'], local_search.candidate_insert_edges(g),
                                      local_search.candidate_relocations(g), time_limit=30.0)
    add('mergetree+ls_all', tr, out['departs_mergetree']['time'] + time.perf_counter() - t)
    best = min(out.values(), key=lambda r: r['key'])
    out['portfolio'] = dict(trees=best['trees'], J=best['J'], feasible=best['feasible'], time=sum(r['time'] for r in out.values()))
    return out


def compute_heuristics(path: Path, rundir: Path) -> tuple:
    """(heuristics, source): full portfolio under HEURISTIC_TIME, else the fast fallback, else nothing."""
    target = rundir / "heuristics.pkl"
    for fast, budget, label in ((False, HEURISTIC_TIME, 'portfolio'), (True, FAST_HEURISTIC_TIME, 'fast')):
        proc = mp.Process(target=_heuristics_job, args=(str(path), str(target), fast))
        proc.start()
        proc.join(budget)
        if proc.is_alive():
            proc.terminate()
            proc.join(30)
            continue
        if proc.exitcode == 0 and target.exists():
            with open(target, 'rb') as fh:
                return pickle.load(fh), label
    return {}, 'none'


# ------------------------------------------------------------------------------ race

def run_race(core, cuts, starts: dict, lb_ext: float, cfg: dict, rundir: Path, stem: str) -> dict:
    """Runs the arms and applies the stopping rules S1 to S3. Returns the race summary."""
    import compact_milp as C
    n = len(ARMS)
    shared = mp.Array('d', [math.nan, math.nan, 0.0] * n, lock=False)
    stop = mp.Value('i', 0, lock=False)
    core_path, cuts_path = rundir / "core.pkl", rundir / "cuts.pkl"
    with open(core_path, 'wb') as fh:
        pickle.dump(core, fh)
    with open(cuts_path, 'wb') as fh:
        pickle.dump(cuts, fh)
    procs = []
    for i, arm in enumerate(ARMS):
        arm_cfg = dict(threads=THREADS_PER_ARM, time_limit=cfg['time_limit'], nodefile_gb=NODEFILE_GB, mem_gb=MEM_GB,
                       trace_step=10.0, log_file=str(GUROBI_LOGS / f"{safe(stem)}_{arm}.log"))
        p = mp.Process(target=C.arm_worker, args=(i, arm, str(core_path), str(cuts_path), starts.get(arm), arm_cfg,
                                                  shared, stop, str(rundir / f"arm_{arm}.json")))
        p.start()
        procs.append(p)
    t0 = last = time.time()
    proof, t_proof, proof_rule, suspended = None, None, None, False
    closing = PROOF_MARGIN * core.delta if core.delta else 1e-6     # a gap below this proves optimality (rules S1 to S3)

    def evaluate() -> None:
        """Applies the stopping rules to the values shared by the arms."""
        nonlocal proof, t_proof, proof_rule
        elapsed = time.time() - t0
        ubs = [shared[3 * i] for i in range(n) if math.isfinite(shared[3 * i])]
        lbs = [shared[3 * i + 1] for i in range(n) if math.isfinite(shared[3 * i + 1])]
        ub = min(ubs, default=math.inf)
        lb_solver = max(lbs, default=-math.inf)
        lb = max(lb_solver, lb_ext)
        if proof is None and any(shared[3 * i + 2] == C.STATE_INFEASIBLE for i in range(n)):
            proof, proof_rule, t_proof = 'INFEASIBLE', 'infeasible', elapsed
            stop.value = 1
        if proof is None and ub < math.inf and ub - lb < closing:
            own = [i for i in range(n) if shared[3 * i] - shared[3 * i + 1] < closing]   # an arm closed its own gap
            proof, t_proof = 'OPTIMAL', elapsed
            proof_rule = 'arm_proof' if own else ('external_bound' if lb_ext >= lb_solver else 'combination')

    while any(p.is_alive() for p in procs):
        time.sleep(0.25)
        now = time.time()
        if now - last > SUSPEND_JUMP:
            suspended = True
            stop.value = 1
            break
        last = now
        evaluate()
        elapsed = now - t0
        if proof == 'OPTIMAL' and elapsed >= t_proof + max(t_proof, GRACE):
            stop.value = 1
        if elapsed > cfg['time_limit'] + 300:     # the arms stop themselves; this is only a safety net
            stop.value = 1
    deadline = time.time() + 60
    for p in procs:
        p.join(max(deadline - time.time(), 0.1))
        if p.is_alive():
            p.terminate()
            p.join(5)
    if not suspended:
        evaluate()       # the last arm may have finished between two ticks
    results = {}
    for arm in ARMS:
        f = rundir / f"arm_{arm}.json"
        if f.exists():
            results[arm] = json.loads(f.read_text(encoding='utf-8'))
    return dict(proof=proof, proof_rule=proof_rule, time_proof=t_proof, time_race=time.time() - t0, suspended=suspended, arms=results)


# ------------------------------------------------------------------------------ one instance

def run_instance(path: Path, block: str, a) -> dict:
    """Whole pipeline of one instance (the steps of section 6 of the experiment)."""
    import gurobipy as gp
    import compact_milp as C
    from TDA_algos import bounds as tda_bounds
    from verify import check_solution, necessary_conditions
    from src.instances import instance_size
    t_start = time.time()
    stem = path.stem
    rundir = RUNS / safe(stem)
    rundir.mkdir(parents=True, exist_ok=True)
    GUROBI_LOGS.mkdir(parents=True, exist_ok=True)
    n_nodes, n_edges, n_sources = instance_size(path)
    n_loads = load_count(path)
    res = dict(instance=stem, block=block, n_nodes=n_nodes, n_edges=n_edges, n_sources=n_sources, n_loads=n_loads,
               status=None, proof_rule=None, J=None, LB=None, gap=None, feasible=None, best_arm=None, time_prep=None,
               time_starts=None, time_root=None, time_regional=None, time_restricted=None, time_race=None, time_total=None,
               lp_first=None, lp_root=None, z_dual=None, lb_regional=None, lb_decomposition=None, lb_ext=None, n_directed=None,
               n_feeder_cuts=None, arcs_full=None, arcs_after_reach=None, arcs_eliminated=None, granularity=None, parts=None,
               decomposition=None, error=None, time_limit=a.time_limit)

    def finish(status: str) -> dict:
        res.update(status=status, time_total=time.time() - t_start)
        for pat in ("core.pkl", "cuts.pkl", "heuristics.pkl"):
            (rundir / pat).unlink(missing_ok=True)
        (rundir / "result.json").write_text(json.dumps(res, indent=1, default=str), encoding='utf-8')
        return res

    graph = quiet_load(path)
    reasons = list(necessary_conditions(graph)) + list(tda_bounds.necessary_conditions(graph)['reasons'])
    if reasons:
        res['error'] = "; ".join(str(r) for r in reasons)
        log(f"  screen  infeasible by a necessary condition: {res['error'][:150]}")
        return finish('INFEASIBLE')

    env = gp.Env(empty=True)
    env.setParam('OutputFlag', 0)
    env.start()
    t0 = time.perf_counter()
    core = C.make_core(graph, reduce=True, env=env)
    res.update(time_prep=time.perf_counter() - t0, granularity=core.delta, arcs_full=2 * n_edges, arcs_after_reach=len(core.arcs), **{k: core.stats.get(k) for k in ('pendant_parts', 'pendant_nodes', 'pendant_loads')})
    res['reduced_nodes'], res['reduced_edges'] = core.stats['nodes_after'], core.stats['edges_after']
    log(f"  prep    {n_nodes}->{core.stats['nodes_after']} nodes, {n_edges}->{core.stats['edges_after']} edges, {len(core.arcs)} arcs, "
        f"pendant blocks {core.stats['pendant_parts']} ({core.stats['pendant_loads']} loads absorbed), granularity {core.delta:g} km")

    # the five initializations
    t0 = time.perf_counter()
    heur, heur_source = compute_heuristics(path, rundir)
    res['heuristic_source'] = heur_source
    starts, start_info = {}, {}
    for arm, name in ARM_HEURISTIC.items():
        h = heur.get(name)
        info = dict(valid=bool(h and h['feasible']), J=(h or {}).get('J'), time=(h or {}).get('time'), mapped=False)
        if h and h['feasible']:
            s = C.start_from_trees(core, h['trees'])
            if s is not None:
                starts[arm] = s
                info['mapped'] = True
        start_info[arm] = info
    res['time_starts'] = time.perf_counter() - t0
    valid_j = {arm: start_info[arm]['J'] for arm in starts}
    log(f"  starts  {len(starts)}/4 heuristic starts valid in {res['time_starts']:.1f} s ({heur_source}): " +
        ", ".join(f"{arm}={valid_j[arm]:.2f}" for arm in sorted(valid_j)))

    # root bound
    t0 = time.perf_counter()
    root = C.root_phase(core, graph, time_limit=ROOT_TIME, env=env)
    res.update(time_root=time.perf_counter() - t0, lp_first=root['z0'], lp_root=root['z'], n_directed=root['n_directed'],
               n_feeder_cuts=root['n_feeder'], root_rounds=root['rounds'])
    if root['z'] is None:
        res['error'] = f"root LP status {root['status']}"
        if root['status'] != gp.GRB.INFEASIBLE:
            log(f"  root    LP stopped with status {root['status']}")
            return finish('ERROR')
        check = C.solve_direct(C.make_core(graph, reduce=False, env=env), threads=12, time_limit=600.0, env=env)
        res['infeasibility_check'] = 'confirmed' if check['status'] == gp.GRB.INFEASIBLE else f"not confirmed (status {check['status']})"
        res['proof_rule'] = 'infeasible'
        log(f"  root    LP infeasible; check without reductions: {res['infeasibility_check']}")
        return finish('INFEASIBLE' if check['status'] == gp.GRB.INFEASIBLE else 'INFEASIBLE_UNCONFIRMED')
    z_dual, rc = C.safe_dual_bound(root['lp'])
    lb_ext = z_dual + core.const
    res['z_dual'] = lb_ext
    t0 = time.perf_counter()
    regional = C.regional_bound(core, root, budget=REGIONAL_BUDGET, env=env)
    res['time_regional'] = time.perf_counter() - t0
    if math.isfinite(regional['best']):
        res['lb_regional'] = regional['best'] + core.const
        res['regional'] = dict(per_q={str(q): v + core.const for q, v in regional['per_q'].items()}, stats=regional['stats'])
        lb_ext = max(lb_ext, res['lb_regional'])

    # A5: restricted MILP
    t0 = time.perf_counter()
    if starts:
        best_arm = min(starts, key=lambda k: start_info[k]['J'])
        arcs_r = C.restricted_arcs(core, list(starts.values()))
        res['restricted_arcs'] = len(arcs_r)
        rr = C.solve_direct(core, root['cuts'], start=starts[best_arm], threads=12, time_limit=RESTRICTED_TIME, arcs=arcs_r, env=env)
        res['restricted_status'] = rr['status']
        start5 = None
        if rr['arcs_used'] is not None:
            trees = C.trees_from_arcs(core, rr['arcs_used'])
            cert = check_solution(graph, trees)
            if cert['feasible']:
                start5 = C.start_from_trees(core, trees)
                if start5 is not None:
                    start5['J_core'] = cert['J']
        if start5 is None and best_arm in starts:
            start5 = starts[best_arm]    # fallback recorded by mapped=False
        info = dict(valid=rr['arcs_used'] is not None, J=None if start5 is None else start5['J_core'], time=time.perf_counter() - t0, mapped=start5 is not None)
        start_info['A5'] = info
        if start5 is not None:
            starts['A5'] = start5
    else:
        start_info['A5'] = dict(valid=False, J=None, time=0.0, mapped=False)
    res['time_restricted'] = time.perf_counter() - t0
    res['starts'] = start_info

    # arc elimination, then the exact decomposition of Theorem 3
    ub0 = min((s['J_core'] for s in starts.values()), default=math.inf)
    if math.isfinite(ub0):
        keep = set().union(*(s['on'] for s in starts.values()))
        res['arcs_eliminated'] = C.eliminate_arcs(core, root, z_dual, rc, ub0, keep)
    res['ub_start'] = ub0 if math.isfinite(ub0) else None
    parts = C.split_by_sources(core)
    res['parts'] = len(parts)
    cuts = root['cuts']
    if len(parts) > 1:
        t0 = time.perf_counter()
        bound_sum, proven, used = 0.0, True, []
        for part in parts:
            rp = C.root_phase(part, graph, time_limit=30.0, env=env)
            sol = C.solve_direct(part, rp['cuts'], threads=12, time_limit=max(PARTS_TIME - (time.perf_counter() - t0), 10.0), env=env)
            if sol['status'] != gp.GRB.OPTIMAL:
                proven = False
                if sol['bound_km'] is not None:
                    bound_sum += sol['bound_km']
                else:
                    bound_sum = -math.inf
            else:
                bound_sum += sol['obj_km']
                used += sol['arcs_used']
        res['lb_decomposition'] = bound_sum if math.isfinite(bound_sum) else None
        res['time_decomposition'] = time.perf_counter() - t0
        if proven:
            trees = C.trees_from_arcs(core, used)
            cert = check_solution(graph, trees)
            res['decomposition'] = dict(feasible=bool(cert['feasible']), J=cert['J'])
            if cert['feasible'] and abs(cert['J'] - bound_sum) < 1e-3:
                res.update(J=cert['J'], LB=cert['J'], gap=0.0, feasible=True, proof_rule='source_decomposition', time_race=0.0,
                           trees={str(r): e for r, e in trees.items()}, lb_ext=lb_ext)
                log(f"  bound   root {km(res['z_dual'])}, regional {km(res.get('lb_regional'))}, {len(parts)} components solved exactly")
                log(f"  race    skipped: optimal by source decomposition (Theorem 3), J = {cert['J']:.2f} km")
                return finish('OPTIMAL')
        if res['lb_decomposition'] is not None:
            lb_ext = max(lb_ext, res['lb_decomposition'])
    res['lb_ext'] = lb_ext
    log(f"  bound   LP {km(res['lp_first'])} -> root {km(res['z_dual'])} ({root['n_directed']} directed, {root['n_feeder']} feeder cuts), "
        f"regional {km(res.get('lb_regional'))}, best start {km(ub0)}, arcs eliminated {res['arcs_eliminated']}, components {len(parts)}")

    # race
    race = run_race(core, cuts, starts, lb_ext, vars(a), rundir, stem)
    if race['suspended']:
        log("  race    machine suspended: the run is discarded and the instance will be restarted")
        res['error'] = 'suspended'
        return finish('SUSPENDED')
    arms = race['arms']
    res.update(time_race=race['time_race'], time_proof=race['time_proof'])
    res['arms'] = {arm: {k: arms[arm].get(k) for k in ('status', 'ub', 'lb', 'nodes', 'work', 'time', 'time_gap', 'trace')} for arm in arms}
    ubs = {arm: r['ub'] for arm, r in arms.items() if r.get('ub') is not None}
    lbs = [r['lb'] for r in arms.values() if r.get('lb') is not None]
    lb = max([lb_ext] + lbs) if lb_ext is not None else max(lbs, default=None)
    res.update(LB=lb, best_arm=min(ubs, key=ubs.get) if ubs else None)
    status = race['proof']
    if status == 'INFEASIBLE':
        loose = C.make_core(graph, reduce=False, env=env)
        check = C.solve_direct(loose, threads=12, time_limit=600.0, env=env)
        res['infeasibility_check'] = 'confirmed' if check['status'] == gp.GRB.INFEASIBLE else f"not confirmed (status {check['status']})"
        log(f"  race    infeasible; check without reductions: {res['infeasibility_check']}")
        res['proof_rule'] = 'infeasible'
        return finish('INFEASIBLE' if check['status'] == gp.GRB.INFEASIBLE else 'INFEASIBLE_UNCONFIRMED')
    if ubs:
        best = res['best_arm']
        trees = C.trees_from_arcs(core, [tuple(e) for e in arms[best]['arcs_used']])
        cert = check_solution(graph, trees)
        res.update(J=cert['J'], feasible=bool(cert['feasible']), errors=[str(e) for e in cert['errors']],
                   violations={k: v[0] for k, v in cert['violations'].items()}, trees={str(r): e for r, e in trees.items()})
        res['gap'] = (cert['J'] - lb) / cert['J'] if lb is not None else None
    res['proof_rule'] = race['proof_rule']
    if status == 'OPTIMAL' and res.get('feasible'):
        res['gap'] = 0.0
        res['LB'] = res['J']
        log(f"  race    optimal at {race['time_proof']:.1f} s by {race['proof_rule']}, best arm {res['best_arm']}, J = {res['J']:.2f} km")
        return finish('OPTIMAL')
    if status == 'OPTIMAL' and not res.get('feasible'):
        res['error'] = f"verify.py rejected the network of arm {res['best_arm']}: {res.get('errors')}"
        log(f"  race    ERROR: {res['error']}")
        return finish('VERIFY_FAILED')
    mem = all('MEM_LIMIT' in str(r.get('status')) or r.get('status') == 'STOPPED' for r in arms.values()) and race['time_race'] < a.time_limit - 30
    log(f"  race    no proof at {race['time_race']:.0f} s: best J = {km(res['J'])}, bound = {km(lb)}, gap = {100 * (res['gap'] or 0):.2f}%")
    return finish('MEM_LIMIT' if mem else 'TIME_LIMIT')


# ------------------------------------------------------------------------------ campaign

def read_result(stem: str):
    f = RUNS / safe(stem) / "result.json"
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else None


def write_tables(results: list) -> None:
    columns = ('instance', 'block', 'n_loads', 'n_nodes', 'n_edges', 'n_sources', 'status', 'proof_rule', 'J', 'LB', 'gap', 'feasible',
               'best_arm', 'ub_start', 'lp_first', 'lp_root', 'z_dual', 'lb_regional', 'lb_decomposition', 'lb_ext', 'reduced_nodes',
               'reduced_edges', 'arcs_after_reach', 'arcs_eliminated', 'pendant_parts', 'pendant_loads', 'parts', 'n_directed',
               'n_feeder_cuts', 'time_prep', 'time_starts', 'time_root', 'time_regional', 'time_restricted', 'time_proof', 'time_race',
               'time_total', 'heuristic_source', 'time_limit', 'error')
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, extrasaction='ignore')
        w.writeheader()
        w.writerows(results)
    with open(OUT / "arms.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(['instance', 'arm', 'label', 'start_valid', 'start_mapped', 'J_start', 'status', 'ub', 'lb', 'gap', 'nodes', 'work', 'time', 'time_gap_1pct', 'time_gap_05pct', 'time_gap_01pct'])
        for r in results:
            for arm in ARMS:
                s = (r.get('starts') or {}).get(arm, {})
                m = (r.get('arms') or {}).get(arm, {})
                ub, lb = m.get('ub'), m.get('lb')
                gap = (ub - lb) / ub if ub and lb is not None else None
                tg = m.get('time_gap') or {}
                w.writerow([r['instance'], arm, ARM_LABEL[arm], s.get('valid'), s.get('mapped'), s.get('J'), m.get('status'), ub, lb, gap,
                            m.get('nodes'), m.get('work'), m.get('time'), tg.get('0.01'), tg.get('0.005'), tg.get('0.001')])


def counters(results: list) -> dict:
    return dict(optimal=sum(r['status'] == 'OPTIMAL' for r in results), infeasible=sum(str(r['status']).startswith('INFEASIBLE') for r in results),
                timeouts=sum(r['status'] == 'TIME_LIMIT' for r in results), memory=sum(r['status'] == 'MEM_LIMIT' for r in results),
                errors=sum(r['status'] in ('ERROR', 'VERIFY_FAILED', 'SUSPENDED') for r in results), total=len(results))


def wait_for_licence() -> None:
    """Block until Gurobi obtains a licence token: a network outage is not a failure of the instance."""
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
    """One instance in its own process, with retries. Its result, or None if the Windows session is closing."""
    t = time.time()
    hard = a.time_limit + HEURISTIC_TIME + FAST_HEURISTIC_TIME + ROOT_TIME + REGIONAL_BUDGET + RESTRICTED_TIME + PARTS_TIME + 900
    code = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait_for_licence()
        log(f"LAUNCH [{rank}] {path.stem} ({block}, {n_loads} loads)" + (f", attempt {attempt}" if attempt > 1 else ""))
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
        if res is None or (res['status'] == 'SUSPENDED' and attempt < MAX_ATTEMPTS):
            log(f"  retry   {path.stem}: " + ("machine suspended during the run" if res else f"no result, exit code {code:#x}"))
            (RUNS / safe(path.stem) / "result.json").unlink(missing_ok=True)
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_WAIT)
            continue
        return res
    if code in SESSION_CODES:
        return None
    res = dict(instance=path.stem, block=block, n_loads=n_loads, status='ERROR', error=f'exit code {code:#x}', time_total=time.time() - t)
    (RUNS / safe(path.stem)).mkdir(parents=True, exist_ok=True)
    (RUNS / safe(path.stem) / "result.json").write_text(json.dumps(res, indent=1), encoding='utf-8')
    return res


def run_campaign(a) -> None:
    if not VALIDATION.exists() or 'FAIL' in VALIDATION.read_text(encoding='utf-8'):
        sys.exit("The validation has not passed: run `python run_compact_campaign.py validate` first.")
    RUNS.mkdir(parents=True, exist_ok=True)
    keep_awake()
    t0 = time.time()
    jobs = instance_list()
    results = [r for r in (read_result(p.stem) for p, _, _ in jobs) if r is not None]
    write_tables(results)
    log("=" * 88)
    log(f"CAMPAIGN START: {len(jobs)} instances in order ({', '.join(BLOCKS)}), {len(ARMS)} arms of {THREADS_PER_ARM} threads, "
        f"{a.time_limit:.0f} s race limit. Stop after {a.target} time limits.")
    n_checks = len(VALIDATION.read_text(encoding='utf-8').strip().splitlines()) - 1
    log(f"Validation passed: {n_checks} checks (validation.csv). Already done and skipped: {len(results)}.")
    for i, (path, block, n_loads) in enumerate(jobs, 1):
        c = counters(results)
        if c['timeouts'] >= a.target:
            break
        if read_result(path.stem) is not None:
            continue
        try:
            res = run_one(path, block, n_loads, f"{i}/{len(jobs)}", a)
        except Exception as exc:     # nothing about one instance may stop the campaign
            log(f"  ERROR   {path.stem}: {exc!r}")
            res = dict(instance=path.stem, block=block, n_loads=n_loads, status='ERROR', error=repr(exc), time_total=0.0)
            (RUNS / safe(path.stem)).mkdir(parents=True, exist_ok=True)
            (RUNS / safe(path.stem) / "result.json").write_text(json.dumps(res, indent=1), encoding='utf-8')
        if res is None:
            log(f"CAMPAIGN INTERRUPTED: the Windows session is closing, {path.stem} is not recorded. Run the same command again to resume.")
            sys.exit(3)
        status = res['status']
        results.append(res)
        write_tables(results)
        c = counters(results)
        log(f"FINISH  {path.stem}: {status} | J = {km(res.get('J'))} km | bound = {km(res.get('LB'))} | rule = {res.get('proof_rule')} | "
            f"best arm = {res.get('best_arm')} | race {res.get('time_race') or 0:.0f} s, total {hms(res.get('time_total') or 0)}")
        log(f"STATUS  {c['total']}/{len(jobs)} done | {c['optimal']} optimal | {c['infeasible']} infeasible | {c['timeouts']}/{a.target} time limits | "
            f"{c['memory']} memory stops | {c['errors']} errors | elapsed {hms(time.time() - t0)}")
    c = counters(results)
    reason = "target of time limits reached" if c['timeouts'] >= a.target else "all instances were processed"
    log(f"CAMPAIGN END: {reason}. {c['total']} instances: {c['optimal']} optimal, {c['infeasible']} infeasible, {c['timeouts']} time limits, "
        f"{c['memory']} memory stops, {c['errors']} errors, in {hms(time.time() - t0)}.")
    print("CAMPAIGN END", flush=True)


# ------------------------------------------------------------------------------ validation

def validate(a) -> None:
    """The four checks of section 6 of the experiment. Any failure prevents the campaign."""
    import gurobipy as gp
    import compact_milp as C
    from TDA_algos import bounds as tda_bounds
    from verify import check_solution, necessary_conditions
    OUT.mkdir(parents=True, exist_ok=True)
    env = gp.Env(empty=True)
    env.setParam('OutputFlag', 0)
    env.start()
    rows, ok = [], True

    def record(check, instance, expected, got, note, passed):
        nonlocal ok
        ok &= passed
        rows.append([check, instance, expected, got, note, 'PASS' if passed else 'FAIL'])
        print(f"{check} {instance}: expected {expected}, got {got} {note} {'PASS' if passed else 'FAIL'}", flush=True)

    def solve(graph, reduce_, tl=300.0):
        core = C.make_core(graph, reduce=reduce_, env=env)
        cuts = C.root_phase(core, graph, time_limit=60.0, env=env)
        if cuts['z'] is None:
            return core, cuts, dict(status=cuts['status'], obj_km=None, bound_km=None, arcs_used=None, time=0.0)
        return core, cuts, C.solve_direct(core, cuts['cuts'], threads=12, time_limit=tl, env=env)

    log("VALIDATION: gate 1, the 18 Petit_N60 optima of Experiment 5")
    with open(EXP5, encoding='utf-8') as fh:
        expected = {r['instance']: float(r['gurobi_obj']) for r in csv.DictReader(fh)}
    for stem, value in sorted(expected.items()):
        graph = quiet_load(VERIFIED / f"{stem}.json")
        core, cuts, sol = solve(graph, True)
        trees = C.trees_from_arcs(core, sol['arcs_used'])
        cert = check_solution(graph, trees)
        passed = sol['status'] == gp.GRB.OPTIMAL and bool(cert['feasible']) and abs(cert['J'] - value) < 1e-2
        z_d, _ = C.safe_dual_bound(cuts['lp'])
        bound_ok = z_d + core.const <= cert['J'] + EPS
        record('1_optimum', stem, round(value, 4), round(cert['J'], 4), f"status {sol['status']} {sol['time']:.1f}s", passed)
        record('3_bound', stem, f"<= {cert['J']:.4f}", round(z_d + core.const, 4), '', bound_ok)
    log("VALIDATION: gate 2, the optima proven in Experiment 6, with and without the reductions")
    with open(EXP6, encoding='utf-8') as fh:
        proven = [(r['instance'], float(r['obj'])) for r in csv.DictReader(fh) if r['status'] in ('OPTIMAL', 'OPTIMAL_BY_DP')]
    for stem, value in proven:
        graph = quiet_load(VERIFIED / f"{stem}.json")
        core_r, cuts_r, sr = solve(graph, True)
        core_n, cuts_n, sn = solve(graph, False, tl=120.0)
        jr, jn = sr['obj_km'], sn['obj_km']
        passed = sr['status'] == gp.GRB.OPTIMAL and abs(jr - value) < 1e-2 and (sn['status'] != gp.GRB.OPTIMAL or abs(jr - jn) < 1e-2)
        record('2_reductions', stem, round(value, 4), f"{None if jr is None else round(jr, 4)} / {None if jn is None else round(jn, 4)}",
               f"status reduced {sr['status']} loose {sn['status']}", passed)
        if sr['status'] == gp.GRB.OPTIMAL:
            z_d, _ = C.safe_dual_bound(cuts_r['lp'])
            rg = C.regional_bound(core_r, cuts_r, budget=30.0, env=env)
            bound = max(z_d, rg['best']) + core_r.const
            record('3_bound', stem, f"<= {jr:.4f}", round(bound, 4), f"root {z_d + core_r.const:.4f} regional {rg['best'] + core_r.const:.4f}", bound <= jr + EPS)
    log("VALIDATION: gate 4, the 4 smallest instances proven infeasible independently (Experiment 3)")
    for path in sorted(UNFEASIBLE.glob('*.json'), key=lambda p: p.stat().st_size)[:4]:
        graph = quiet_load(path)
        reasons = list(necessary_conditions(graph)) + list(tda_bounds.necessary_conditions(graph)['reasons'])
        proof = reasons[0][:60] if reasons else 'no necessary condition violated'
        _, _, reduced = solve(graph, True, tl=120.0)
        record('4_infeasible', path.stem, 'INFEASIBLE', reduced['status'], f"reduced model; independent proof: {proof}", reduced['status'] == gp.GRB.INFEASIBLE)
        _, _, loose = solve(graph, False, tl=60.0)      # its weak bounds may not conclude, but it must never find a network
        record('4_no_network', path.stem, 'no network', loose['obj_km'], f"loose model, status {loose['status']}", loose['obj_km'] is None)
    with open(VALIDATION, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['check', 'instance', 'expected', 'got', 'note', 'result'])
        w.writerows(rows)
    log(f"VALIDATION: {'all checks passed' if ok else 'FAILED'} ({len(rows)} checks), details in {VALIDATION.name}")


# ------------------------------------------------------------------------------ report

def passive_rule(trace: list, ub: float, limit: float, start: float = 300.0, step: float = 60.0) -> float:
    """Time at which the logged (not applied) stop would fire: the log-time fit of the bound misses `ub` twice in a row."""
    import numpy as np
    points = [(t, lb) for t, _, lb in trace if lb is not None]
    misses, t_check = 0, start
    while t_check < limit:
        recent = [(t, lb) for t, lb in points if t <= t_check][-8:]
        if len(recent) >= 4 and recent[-1][0] > recent[0][0]:
            slope, intercept = np.polyfit(np.log([t for t, _ in recent]), [lb for _, lb in recent], 1)
            misses = misses + 1 if intercept + slope * math.log(limit) < ub - 1e-6 else 0
            if misses >= 2:
                return t_check
        t_check += step
    return math.inf


def write_report(_) -> None:
    """Markdown tables from the run results: output/gurobi_campaigns/experiment_8/report_tables.md."""
    import statistics as st
    results = [r for r in (read_result(p.stem) for p, _, _ in instance_list()) if r is not None]
    write_tables(results)
    lines = [f"Generated from {len(results)} runs. Times in seconds, lengths in km.\n"]

    def table(header, rows):
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "---|" * len(header))
        lines.extend("| " + " | ".join(str(c) for c in row) + " |" for row in rows)
        lines.append("")

    def fmt(v, digits=2):
        return "" if v is None else f"{v:.{digits}f}"

    def med(values, digits=1):
        return fmt(st.median(values), digits) if values else ""

    # 1. by block
    lines.append("## By block\n")
    rows = []
    for block in BLOCKS:
        rs = [r for r in results if r.get('block') == block]
        if rs:
            c = counters(rs)
            opt = [r for r in rs if r['status'] == 'OPTIMAL']
            rows.append([block, c['total'], c['optimal'], c['infeasible'], c['timeouts'], c['memory'] + c['errors'],
                         f"{min(r['n_loads'] for r in rs)} to {max(r['n_loads'] for r in rs)}",
                         med([r['time_proof'] or 0 for r in opt if r.get('time_proof') is not None]),
                         med([r['time_total'] for r in opt]), hms(sum(r.get('time_total') or 0 for r in rs))])
    table(['Block', 'Runs', 'Optimal', 'Infeasible', 'Time limit', 'Other stops', 'Loads', 'Median race time (proven)', 'Median total time (proven)', 'Total time'], rows)

    # 2. instances
    lines.append("## All instances\n")
    rows = []
    for r in results:
        gap = None if r.get('gap') is None else 100 * r['gap']
        rows.append([r['instance'], r.get('n_loads'), r['status'], r.get('proof_rule') or '', fmt(r.get('J')), fmt(r.get('LB')), fmt(gap, 2) if r['status'] != 'OPTIMAL' else '0',
                     fmt(r.get('ub_start')), r.get('best_arm') or '', fmt(r.get('time_proof'), 1), fmt(r.get('time_race'), 1), fmt(r.get('time_total'), 1)])
    table(['Instance', 'Loads', 'Status', 'Rule', 'J', 'Bound', 'Gap %', 'Best start', 'Best arm', 'Proof (s)', 'Race (s)', 'Total (s)'], rows)

    # 3. bounds
    lines.append("## Lower bounds, relative to the best known J\n")
    rows = []
    for r in results:
        J = r.get('J')
        if not J:
            continue
        ratio = lambda v: "" if v is None else f"{100 * v / J:.2f}"
        rows.append([r['instance'], fmt(J), ratio(r.get('lp_first')), ratio(r.get('z_dual')), ratio(r.get('lb_regional')), ratio(r.get('lb_decomposition')), ratio(r.get('LB')), r.get('n_directed'), r.get('n_feeder_cuts'), r.get('arcs_eliminated')])
    table(['Instance', 'J', 'LP %', 'Root with cuts %', 'Regional %', 'Components %', 'Final bound %', 'Directed cuts', 'Feeder cuts', 'Arcs eliminated'], rows)

    # 4. arms
    lines.append("## Arms\n")
    raced = [r for r in results if r.get('arms')]
    rows = []
    for arm in ARMS:
        n_valid, n_ub, j_gaps, final_gaps, time_opt, solved = 0, 0, [], [], [], 0
        t1, t05 = [], []
        wins = 0
        for r in raced:
            s = (r.get('starts') or {}).get(arm, {})
            m = r['arms'].get(arm, {})
            if s.get('mapped'):
                n_valid += 1
                if r.get('J') and s.get('J'):
                    j_gaps.append(100 * (s['J'] - r['J']) / r['J'])
            if m.get('ub') is not None:
                n_ub += 1
                if r.get('J'):
                    final_gaps.append(100 * (m['ub'] - r['J']) / r['J'])
            tg = m.get('time_gap') or {}
            if '0.01' in tg:
                t1.append(tg['0.01'])
            if '0.005' in tg:
                t05.append(tg['0.005'])
            if m.get('status') == 'OPTIMAL':
                solved += 1
                time_opt.append(m.get('time') or 0)
            wins += bool(m.get('ub') is not None and r.get('J') and abs(m['ub'] - r['J']) < 5e-4)     # ties count for every arm
        rows.append([f"{arm} {ARM_LABEL[arm]}", f"{n_valid}/{len(raced)}", fmt(st.mean(j_gaps), 2) if j_gaps else '', n_ub, fmt(st.mean(final_gaps), 3) if final_gaps else '', wins, solved, med(time_opt), med(t1), med(t05)])
    table(['Arm', 'Valid start', 'Mean excess of the start %', 'Runs with a network', 'Mean excess at the end %', 'Best network', 'Own proof', 'Median time of own proof', 'Median time to 1% gap', 'Median time to 0.5% gap'], rows)

    # 5. rules, reductions
    lines.append("## Stopping rules and reductions\n")
    rules = {}
    for r in results:
        if r['status'] == 'OPTIMAL':
            rules[r.get('proof_rule')] = rules.get(r.get('proof_rule'), 0) + 1
    table(['Rule', 'Instances'], [[k, v] for k, v in sorted(rules.items(), key=lambda x: -x[1])])
    rows = [[r['instance'], f"{r['n_nodes']}->{r.get('reduced_nodes')}", f"{r['n_edges']}->{r.get('reduced_edges')}", r.get('arcs_after_reach'), r.get('arcs_eliminated'), r.get('pendant_parts'), r.get('pendant_loads'), r.get('parts')]
            for r in results if r.get('reduced_nodes') and (r.get('pendant_parts') or r['n_nodes'] != r.get('reduced_nodes') or (r.get('parts') or 1) > 1)]
    table(['Instance', 'Nodes', 'Edges', 'Arcs kept', 'Arcs eliminated', 'Pendant blocks', 'Loads absorbed', 'Components'], rows)

    # 6. passive rule
    lines.append("## Logged early stop (not applied)\n")
    n_fire, false_stop, saved = 0, 0, []
    for r in raced:
        for m in r['arms'].values():
            if m.get('trace') and m.get('ub') is not None:
                t = passive_rule(m['trace'], m['ub'], r.get('time_limit') or 1200.0)
                if math.isfinite(t):
                    n_fire += 1
                    if m.get('status') == 'OPTIMAL':
                        false_stop += 1
                    else:
                        saved.append((r.get('time_limit') or 1200.0) - t)
    lines.append(f"The rule would fire on {n_fire} arm runs. It would have been wrong on {false_stop} (the arm proved optimality later). Mean time saved when correct: {fmt(st.mean(saved), 0) if saved else ''} s.\n")
    (OUT / "report_tables.md").write_text("\n".join(lines), encoding='utf-8')
    print("Written", OUT / "report_tables.md")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = p.add_subparsers(dest="mode", required=True)
    v = sub.add_parser("validate")
    v.set_defaults(func=validate)
    r = sub.add_parser("run")
    r.add_argument("--time-limit", type=float, default=1200.0)
    r.add_argument("--target", type=int, default=TIMEOUT_TARGET)
    r.set_defaults(func=run_campaign)
    sub.add_parser("report").set_defaults(func=write_report)
    i = sub.add_parser("_instance")
    i.add_argument("path")
    i.add_argument("--block", default="Petit")
    i.add_argument("--time-limit", type=float, default=1200.0)
    i.set_defaults(func=lambda a: run_instance(Path(a.path), a.block, a))
    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
