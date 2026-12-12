"""
Regression tests, run from the repository root:  python tests/test_regression.py  (or pytest tests/)

1. data: 190 + 26 instances, and the cache index lists all 216.
2. checker: every stored network gets the same verdict and length J as recorded in
   tests/judge_reference.json (computed with the code that produced the paper).
3. smoke (needs a Gurobi licence): the compact model re-proves 3 small optima of E3 in 60 s each.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nep.common import DATA, RESULTS, instance_table, load, load_solution, certify, read_jsonl  # noqa: E402

REF = Path(__file__).resolve().parent / 'judge_reference.json'
SMOKE = ['Petit_N60_S2_0.15_Ete', 'Petit_N60_S2_0.20_Hiver', 'Petit_N75_S3_0.25_Ete']


def test_data():
    assert len(list(DATA.glob('*.json'))) == 190
    assert len(list((DATA / 'infeasible').glob('*.json'))) == 26
    assert len(instance_table()) == 216


def _check(key):
    method, name = key.split('/', 1)
    c = certify(load(name), load_solution(method, name))
    return key, [c['feasible'], round(c['J'], 6), c['n_violations'], c['n_uncovered']]


def test_checker():
    ref = json.loads(REF.read_text(encoding='utf-8'))
    with Pool() as pool:
        got = dict(pool.map(_check, sorted(ref), chunksize=8))
    diff = [k for k in ref if got[k] != ref[k]]
    assert not diff, f"{len(diff)} verdicts differ, e.g. {diff[:3]}"
    print(f"checker: {len(ref)} stored networks, same verdicts")


def test_smoke():
    try:
        import gurobipy as gp
        gp.Env().dispose()
    except Exception as e:  # no licence: skip
        print('smoke: skipped (no Gurobi licence):', e)
        return
    from nep import methods
    opt = {r['name']: r['J'] for r in read_jsonl(RESULTS / 'E3' / 'compact.jsonl') if r.get('status') == 'OPTIMAL'}
    for name in SMOKE:
        r = methods.REGISTRY['compact'](load(name), {'time_limit': 60, 'threads': 2})
        assert r['status'] == 'OPTIMAL' and abs(r['J'] - opt[name]) < 1e-4, (name, r.get('status'), r.get('J'), opt[name])
        print(f"smoke: {name} J={r['J']:.3f} = E3 optimum")


if __name__ == '__main__':
    test_data()
    test_checker()
    test_smoke()
    print('all tests passed')
