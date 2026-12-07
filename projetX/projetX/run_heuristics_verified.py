"""
Merge-tree heuristics on the verified instances, judged in the full model (Experiment 11).

For each instance of data/verified_instances/ (top level, unfeasible/ excluded):
  mergetree     variable distance (TDA_algos.partition) with merge-tree feeders
                (TDA_algos.departs), from the unweighted start: the 3 fixed weightings are
                identical on these instances (every source has 70 MW, Experiment 8).
                Stops on, and ranks by, the full model.
  mergetree+ls  local search (TDA_algos.local_search, all insert and relocate candidates,
                full-model score) from the mergetree network, until no move improves or
                the budget is spent.
The budget (--budget, s) covers both steps of one instance. verify.py judges every network.

Written to --out (default output/heuristics_verified/):
  results.jsonl  one line per instance, with the trees of both networks (a stopped run resumes)
  results.csv    one line per instance and method
  report.md      tables by class, against Voronoi (Experiment 8) and the known optima

Usage, from projetX/projetX:
  python run_heuristics_verified.py --budget 600 --workers 4
  python run_heuristics_verified.py --report
"""
import argparse
import contextlib
import csv
import io
import json
import logging
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
logging.disable(logging.INFO)

from src.instances import load_instance, verified_files, SIZE_CLASSES
from TDA_algos import local_search, partition
from verify import check_solution

HERE = Path(__file__).resolve().parent
OUT = HERE / "output" / "heuristics_verified"
VORONOI = HERE / "output" / "voronoi_verified_190" / "results.jsonl"
OPT_FULL = HERE / "output" / "gurobi_full_model" / "petit_n60" / "summary.csv"
OPT_FULL_EXP6 = HERE / "output" / "gurobi_full_model" / "experiment_6" / "summary.csv"
CAMPAIGN_RUNS = HERE / "output" / "gurobi_campaign" / "runs"
METHODS = ('mergetree', 'mergetree+ls')
LOAD_LABELS = ('Conso', 'Prod')
CSV_COLS = ('instance', 'classe', 'n_nodes', 'n_edges', 'n_sources', 'n_loads', 'method', 'J',
            'feasible', 'feasible_full', 'n_violations', 'n_violations_full', 'excess_full',
            'P_line_max', 'PL_max', 'time', 'vd_iterations', 'ls_rounds', 'ls_accepted')


def load(path):
    with contextlib.redirect_stdout(io.StringIO()):
        return load_instance(path)


def summary(cert: dict) -> dict:
    return {'J': cert['J'], 'feasible': cert['feasible'], 'feasible_full': cert['feasible_full'],
            'n_violations': sum(v[0] for v in cert['violations'].values()) + len(cert['errors']),
            'n_violations_full': sum(v[0] for v in cert['violations_full'].values()),
            'excess_full': cert['excess_full'], 'P_line_max': cert['P_line_max'], 'PL_max': cert['PL_max'],
            'errors': cert['errors'][:5]}


def job(path: str, budget: float) -> dict:
    path = Path(path)
    g = load(path)
    G = g.G
    rec = {'instance': path.stem, 'classe': path.stem.split('_')[0], 'n_nodes': len(G),
           'n_edges': G.number_of_edges(), 'n_sources': sum(l == 'Source' for _, l in G.nodes('label')),
           'n_loads': sum(l in LOAD_LABELS for _, l in G.nodes('label')), 'budget': budget, 'methods': {}}
    t0 = time.perf_counter()
    init = partition.standard_inits(g)['none']
    mt = partition.variable_distance(g, init, tree_builder=partition.departs_builder('mergetree'),
                                     full=True, time_limit=budget)
    t_mt = time.perf_counter() - t0
    rec['methods']['mergetree'] = {**summary(mt['cert']), 'time': t_mt, 'vd_iterations': mt['n_iter'],
                                   'trees': mt['trees']}
    t = time.perf_counter()
    ins = local_search.candidate_insert_edges(g)
    rel = local_search.candidate_relocations(g)
    remaining = max(budget - (time.perf_counter() - t0), 0.0)
    trees, st = local_search.local_search(g, mt['trees'], ins, rel, max_rounds=1000,
                                          time_limit=remaining, full=True)
    cert = check_solution(g, trees)
    rec['methods']['mergetree+ls'] = {**summary(cert), 'time': t_mt + time.perf_counter() - t,
                                      'ls_rounds': st['rounds'],
                                      'ls_accepted': st['accepted_insert'] + st['accepted_relocate'],
                                      'trees': trees}
    return rec


def to_builtin(o):
    if hasattr(o, 'item'):
        return o.item()
    return str(o)


def read_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def write_csv(records: list, path: Path) -> None:
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLS, extrasaction='ignore')
        w.writeheader()
        for r in sorted(records, key=lambda r: (SIZE_CLASSES.index(r['classe']), r['n_nodes'], r['instance'])):
            for m, v in r['methods'].items():
                w.writerow({**r, **v, 'method': m})


# ------------------------------------------------------------------------------ references

def voronoi_reference() -> dict:
    """{instance: best J valid in the full model over the Voronoi distances of Experiment 8, or None}."""
    out = {}
    for r in read_jsonl(VORONOI):
        valid = [m['J'] for m in r['methods'].values() if m.get('feasible_full')]
        out[r['instance']] = min(valid) if valid else None
    return out


def known_optima() -> dict:
    """
    {instance: J*} proven in the full model: Experiment 10 (gurobi_full_model), and the proven
    optima of Experiment 6 whose network is valid in the full model (checked again here).
    """
    out = {}
    for f in (OPT_FULL, OPT_FULL_EXP6):
        if f.exists():
            with open(f, encoding='utf-8') as fh:
                for r in csv.DictReader(fh):
                    if r['status'] in ('OPTIMAL', 'OPTIMAL_BY_DP') and r['feasible_full'] == 'True':
                        out[r['instance']] = float(r['obj'])
    by_stem = {p.stem: p for p in verified_files()}
    for f in sorted(CAMPAIGN_RUNS.glob('*.json')):
        d = json.loads(f.read_text(encoding='utf-8'))
        if d['instance'] in out or d.get('status') not in ('OPTIMAL', 'OPTIMAL_BY_DP') or d['instance'] not in by_stem:
            continue
        g = load(by_stem[d['instance']])
        trees = {int(s) if str(s).isdigit() else s: [tuple(e) for e in edges] for s, edges in d['trees'].items()}
        if check_solution(g, trees)['feasible_full']:
            out[d['instance']] = float(d['obj'])
    return out


# ------------------------------------------------------------------------------ report

def pct(a, b):
    return f"{a}/{b}"


def report(out: Path) -> None:
    recs = read_jsonl(out / "results.jsonl")
    write_csv(recs, out / "results.csv")
    vor = voronoi_reference()
    opt = known_optima()
    budget = recs[0]['budget'] if recs else None
    L = [f"# Merge-tree heuristics on the verified instances (full model)", "",
         f"{len(recs)} instances, budget {budget:.0f} s per instance. Generated by `run_heuristics_verified.py --report`.", ""]
    L += ["## Valid networks by class", "",
          "| Class | Nodes | Instances | Voronoi (Exp. 8, full) | mergetree (current) | mergetree (full) | +ls (current) | +ls (full) |",
          "|---|---|---|---|---|---|---|---|"]
    rows = {}
    for r in recs:
        rows.setdefault((r['classe'], r['n_nodes']), []).append(r)
    for (c, n), rs in sorted(rows.items(), key=lambda kv: (SIZE_CLASSES.index(kv[0][0]), kv[0][1])):
        k = len(rs)
        v = sum(vor.get(r['instance']) is not None for r in rs)
        cnt = lambda m, key: sum(r['methods'][m][key] for r in rs)
        L.append(f"| {c} | {n} | {k} | {v} | {cnt('mergetree', 'feasible')} | {cnt('mergetree', 'feasible_full')} "
                 f"| {cnt('mergetree+ls', 'feasible')} | {cnt('mergetree+ls', 'feasible_full')} |")
    tot = lambda m, key: sum(r['methods'][m][key] for r in recs)
    L.append(f"| **All** | | {len(recs)} | {sum(vor.get(r['instance']) is not None for r in recs)} "
             f"| {tot('mergetree', 'feasible')} | {tot('mergetree', 'feasible_full')} "
             f"| {tot('mergetree+ls', 'feasible')} | {tot('mergetree+ls', 'feasible_full')} |")
    L += ["", "## Time by class (s)", "", "| Class | mergetree mean | mergetree max | +ls mean | +ls max | +ls stopped by budget |",
          "|---|---|---|---|---|---|"]
    for c in SIZE_CLASSES:
        rs = [r for r in recs if r['classe'] == c]
        if not rs:
            continue
        a = [r['methods']['mergetree']['time'] for r in rs]
        b = [r['methods']['mergetree+ls']['time'] for r in rs]
        stopped = sum(t >= r['budget'] - 1 for t, r in zip(b, rs))
        L.append(f"| {c} | {sum(a)/len(a):.1f} | {max(a):.1f} | {sum(b)/len(b):.1f} | {max(b):.1f} | {stopped}/{len(rs)} |")
    L += ["", "## Distance to the proven optimum (full model)", ""]
    gaps = [(r['instance'], r['methods']['mergetree+ls']['J'] / opt[r['instance']] - 1)
            for r in recs if r['instance'] in opt and r['methods']['mergetree+ls']['feasible_full']]
    if gaps:
        g = [x for _, x in gaps]
        L.append(f"{len(opt)} instances have a proven full-model optimum; mergetree+ls is valid on {len(gaps)} of them, "
                 f"on average {100*sum(g)/len(g):.1f}% above the optimum (min {100*min(g):.1f}%, max {100*max(g):.1f}%).")
    L += ["", "## Against Voronoi where both are valid (full model)", ""]
    both = [(r['instance'], r['methods']['mergetree+ls']['J'], vor[r['instance']]) for r in recs
            if vor.get(r['instance']) is not None and r['methods']['mergetree+ls']['feasible_full']]
    if both:
        d = [a / b - 1 for _, a, b in both]
        L.append(f"{len(both)} instances: mergetree+ls is on average {100*sum(d)/len(d):+.1f}% against Voronoi "
                 f"(shorter on {sum(x < -1e-9 for x in d)}).")
    L += ["", "## Remaining violations of mergetree+ls (invalid networks, full model)", "",
          "| Class | Invalid | Mean violated constraints | Median |", "|---|---|---|---|"]
    for c in SIZE_CLASSES:
        rs = [r['methods']['mergetree+ls'] for r in recs if r['classe'] == c and not r['methods']['mergetree+ls']['feasible_full']]
        if rs:
            nv = sorted(m['n_violations'] + m['n_violations_full'] for m in rs)
            L.append(f"| {c} | {len(rs)} | {sum(nv)/len(nv):.1f} | {nv[len(nv)//2]} |")
    (out / "report.md").write_text("\n".join(L) + "\n", encoding='utf-8')
    print("\n".join(L))


# ------------------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--budget', type=float, default=600.0, help="seconds per instance (both steps)")
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--prefix', default="", help="only the instances whose name starts with it")
    ap.add_argument('--out', default=str(OUT))
    ap.add_argument('--report', action='store_true', help="rebuild results.csv and report.md only")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not a.report:
        done = {r['instance'] for r in read_jsonl(out / "results.jsonl")}
        files = [f for f in verified_files(a.prefix) if f.stem not in done]
        files = files[::-1]          # largest first, for a better balance between the workers
        print(f"{len(files)} instances to run ({len(done)} already done), budget {a.budget:.0f} s, {a.workers} workers",
              flush=True)
        with ProcessPoolExecutor(a.workers) as pool:
            futs = {pool.submit(job, str(f), a.budget): f.stem for f in files}
            for i, fut in enumerate(as_completed(futs), 1):
                rec = fut.result()
                with open(out / "results.jsonl", 'a', encoding='utf-8') as fh:
                    fh.write(json.dumps(rec, default=to_builtin) + "\n")
                m, l = rec['methods']['mergetree'], rec['methods']['mergetree+ls']
                print(f"[{i}/{len(files)}] {rec['instance']}: mergetree {m['J']:.1f} full={m['feasible_full']} "
                      f"({m['time']:.0f}s), +ls {l['J']:.1f} full={l['feasible_full']} "
                      f"viol={l['n_violations'] + l['n_violations_full']} ({l['time']:.0f}s)", flush=True)
    report(out)


if __name__ == '__main__':
    main()
