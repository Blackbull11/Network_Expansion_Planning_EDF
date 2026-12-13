"""
Generate every number, table and figure of the article from the results of
`experiments/` (read only: no optimisation is run again, every saved network
is re-checked by verify.py, and nothing is written outside `paper/`).

Usage, from the repository root:
    python paper/make_assets.py
Then compile paper/main.tex (or run paper/build_overleaf.py for the Overleaf archive).
All tables, figures and the numbers quoted in the text (macros.tex) follow
from the raw results; statuses and gaps use the single definition given in
the "data" section below.

Outputs:
    tables/*.tex     booktabs tables, \\input by the sections
    figures/*.pdf    vector figures
    macros.tex       \\newcommand for every number quoted in the text
"""
import json
import math
import re
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V2 = ROOT / 'experiments'
INST = ROOT / 'data' / 'instances'
SOL = V2 / 'results' / 'solutions'
TAB = HERE / 'tables'
FIG = HERE / 'figures'
TAB.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

try:  # analyze.py imports common.py, which imports networkx (not needed here)
    import networkx  # noqa: F401
except ImportError:
    sys.modules['networkx'] = types.SimpleNamespace(Graph=object, DiGraph=object)

sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from experiments import analyze as A  # noqa: E402

plt.rcParams.update({'font.family': 'serif', 'font.size': 8, 'axes.titlesize': 8, 'axes.labelsize': 8,
                     'legend.fontsize': 7, 'xtick.labelsize': 7, 'ytick.labelsize': 7,
                     'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False,
                     'savefig.bbox': 'tight', 'pdf.fonttype': 42})
CLS = ['Petit', 'Moyen', 'Grand', 'TrèsGrand']
CLS_EN = {'Petit': 'Small', 'Moyen': 'Medium', 'Grand': 'Large', 'TrèsGrand': 'Very large'}
CLS_COL = {'Petit': '#4477aa', 'Moyen': '#228833', 'Grand': '#ccbb44', 'TrèsGrand': '#ee6677'}
MACROS = {}


def macro(name, value, fmt=None):
    if isinstance(value, float) and fmt is None:
        fmt = '{:.1f}'
    MACROS[name] = (fmt or '{}').format(value)


def fnum(v, nd=1):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return '--'
    if isinstance(v, (int, np.integer)):
        return str(v)
    return f'{v:.{nd}f}'


def write_table(name, caption, label, header, rows, align=None, star=False, size=r'\footnotesize',
                note=None, midrules=()):
    env = 'table*' if star else 'table'
    align = align or 'l' + 'r' * (len(header) - 1)
    out = [rf'\begin{{{env}}}[!t]', r'\centering', size, rf'\caption{{{caption}}}', rf'\label{{{label}}}',
           r'\setlength{\tabcolsep}{3pt}', r'\resizebox{\ifdim\width>\linewidth\linewidth\else\width\fi}{!}{%', rf'\begin{{tabular}}{{{align}}}', r'\toprule',
           ' & '.join(header) + r' \\', r'\midrule']
    for i, r in enumerate(rows):
        if i in midrules:
            out.append(r'\midrule')
        out.append(' & '.join(str(c) for c in r) + r' \\')
    out += [r'\bottomrule', r'\end{tabular}}']
    if note:
        out += [r'\par\smallskip', rf'\parbox{{\linewidth}}{{\scriptsize {note}}}']
    out.append(rf'\end{{{env}}}')
    (TAB / f'{name}.tex').write_text('\n'.join(out) + '\n', encoding='utf-8')


def md_tables():
    """{title prefix: (header, rows)} for every table of resultats_auto.md."""
    text = (V2 / 'resultats_auto.md').read_text(encoding='utf-8')
    out, title, lines = {}, None, []
    for line in text.splitlines() + ['']:
        if line.startswith('### '):
            title = line[4:].split('.')[0].strip()
            lines = []
        elif line.startswith('|') and title:
            lines.append([c.strip() for c in line.strip().strip('|').split('|')])
        elif lines and title:
            out[title] = (lines[0], [l for l in lines[2:]])
            lines, title = [], None
    return out


def col(header, rows, name):
    i = header.index(name)
    return {r[0]: r[i] for r in rows}


def tex(s):
    return s.replace('%', r'\%').replace('_', r'\_').replace('&', r'\&')


# ------------------------------------------------------------------ data
# The article presents one method in two phases: phase 1 = Algorithm 1 on every instance (campaign E9),
# phase 2 = 30 more minutes on the instances still open (campaign E10). One definition for every status
# and gap of the article:
#   "pipeline"       = the network returned by phase 1, with the bounds known before phase 2
#                      (every run of the study except E10);
#   "before phase 2" = the state each phase-2 run started from: best result of every run except E10;
#   "final"          = the best result of the whole study (all runs, E10 included): a proof of optimality by
#                      any run, else the shortest network accepted by verify.py, else the best partial network
#                      without violation. A phase-2 run stopped by the hard limit (KILLED) has no result, so
#                      the instance keeps its earlier result.
#   certified gap = (J - best proved lower bound) / J, both taken over the same set of runs.
ub, lb = A.best_known()
A.LB_BEST.update(lb)
META, USABLE = A.META, A.USABLE
INF = A.infeasible_set()
R9 = A.final_rows()
E10 = A.rows('E10', 'attack')
MD = md_tables()
names_cls = {c: [n for n in USABLE if META[n]['cls'] == c] for c in CLS}
BOUND_KEYS = ('LB', 'cg_lb', 'lp_cuts', 'lp_compact', 'lp_strong', 'lr1', 'lr2')


def study_state(exclude_e10):
    """(best complete J, best proved bound, proved optima, best coverage without violation) over the runs."""
    ub_, lb_, opt_, cov_ = {}, {}, set(), defaultdict(float)
    for exp, tag, r in A.all_results():
        if exclude_e10 and exp == 'E10':
            continue
        n = r['name']
        if tag == 'init':
            for a in ('random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato'):
                d = r.get(a) or {}
                if d.get('feasible'):
                    ub_[n] = min(ub_.get(n, math.inf), d['J'])
                if d and d.get('violations', 0) == 0:
                    cov_[n] = max(cov_[n], d.get('coverage', 0.0))
            continue
        if r.get('status') in ('KILLED', 'ERROR', 'CRASH'):
            continue
        if r.get('feasible') and r.get('J') is not None and r.get('coverage', 1) >= 1 - 1e-9:
            ub_[n] = min(ub_.get(n, math.inf), r['J'])
        if r.get('status') == 'OPTIMAL' and r.get('J') is not None and r.get('feasible', True):
            opt_.add(n)
            lb_[n] = max(lb_.get(n, -math.inf), r['J'])
        if r.get('status') != 'INFEASIBLE':
            for key in BOUND_KEYS:
                v = r.get(key)
                if isinstance(v, (int, float)) and math.isfinite(v):
                    lb_[n] = max(lb_.get(n, -math.inf), v)
        c = r.get('coverage', r.get('partial_coverage'))
        if c is not None and (r.get('n_violations', 0) or 0) == 0:
            cov_[n] = max(cov_[n], c)
    # best complete network = shortest network still saved on disk and accepted by verify.py (a few runs
    # shared a solution folder, so a network quoted in a log may have been overwritten by a later run)
    ub_ = {}
    for n, files in CERTS.items():
        js = [v['J'] for k, v in files.items() if v['feasible'] and not (exclude_e10 and k == 'attack')]
        if js:
            ub_[n] = min(js)
    for n in lb_:
        if n in ub_:
            lb_[n] = min(lb_[n], ub_[n])
    return ub_, lb_, opt_, cov_


def certify_saved_networks():
    """{instance: {run folder: certificate}} for every saved network, checked by verify.py."""
    from nep.common import load, certify
    out = {}
    for n in USABLE:
        inst, out[n] = load(n), {}
        for d in sorted(p for p in SOL.iterdir() if p.is_dir()):
            f = d / f'{n}.json'
            if f.exists():
                sol = {int(s): [tuple(e) for e in es] for s, es in json.loads(f.read_text(encoding='utf-8')).items()}
                c = certify(inst, sol)
                out[n][d.name] = {'feasible': c['feasible'], 'J': c['J'], 'coverage': c['coverage']}
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'build' / 'solution_certificates.json').write_text(json.dumps(out), encoding='utf-8')
    return out


CERTS = certify_saved_networks()
UB0, LB0, OPT0, COV0 = study_state(exclude_e10=True)
UB1, LB1, OPT1, COV1 = study_state(exclude_e10=False)


def gap_of(J, n, lbd):
    return 100 * (J - lbd[n]) / J if n in lbd else None


def status_pipeline(n):
    """(category, certified gap, coverage) of the network returned by Algorithm 1 (E9)."""
    if n in INF:
        return 'INF', None, None
    r = R9.get(n) or {}
    if r.get('status') == 'OPTIMAL':
        return 'OPT', 0.0, 1.0
    if r.get('J') and r.get('feasible'):
        g = gap_of(r['J'], n, LB0)
        return ('POT' if g is not None and g <= 1 else 'GAP'), g, 1.0
    return 'PART', None, r.get('partial_coverage', r.get('coverage'))


def status_final(n):
    """(category, certified gap, coverage) of the best result of the study."""
    if n in INF:
        return 'INF', None, None
    if n in OPT1:
        return 'OPT', 0.0, 1.0
    if n in UB1:
        g = gap_of(UB1[n], n, LB1)
        return ('POT' if g is not None and g <= 1 + 1e-9 else 'GAP'), g, 1.0
    return 'PART', None, COV1.get(n)


def status_before_e10(n):
    """Same as status_final, without the extension: the state each E10 run started from."""
    if n in INF:
        return 'INF', None, None
    if n in OPT0:
        return 'OPT', 0.0, 1.0
    if n in UB0:
        g = gap_of(UB0[n], n, LB0)
        return ('POT' if g is not None and g <= 1 + 1e-9 else 'GAP'), g, 1.0
    return 'PART', None, COV0.get(n)


def host_map():
    """{instance: machine} of the E10 runs, read from the headers of the E10 log."""
    host, out = 'laptop', {}
    for line in (V2 / 'results' / 'E10' / 'attack.log').read_text(encoding='utf-8').splitlines():
        m = re.match(r'=== E10 \[(\w+)\]', line)
        if m:
            host = m.group(1)
            continue
        if line.startswith('=== E10 :'):
            host = 'laptop'
            continue
        m = re.search(r'done  attack (\S+): (\w+)', line)
        if m and m.group(2) not in ('ERROR', 'CRASH'):
            out[m.group(1)] = host
    return out


HOST = host_map()


# ------------------------------------------------------------------ Table: instances
rows = []
for c in CLS:
    ns = names_cls[c]
    m = [META[n] for n in ns]
    nodes = sorted({x['n_nodes'] for x in m})
    srcs = sorted({x['n_sources'] for x in m})
    loads = [x['n_loads'] for x in m]
    lps = [x['n_loads'] / x['n_sources'] for x in m]
    all_c = [x for x in A.instance_table() if x['cls'] == c]
    rows.append([CLS_EN[c], len(all_c), len(ns), ', '.join(map(str, nodes)), ', '.join(map(str, srcs)),
                 f'{min(loads)}--{max(loads)}', fnum(float(np.median(lps)), 1),
                 sum(1 for n in ns if n in INF)])
write_table('instances', r"Benchmark: 216 instances, 190 in the main set (the other 26 were known to be infeasible "
            r"before this study). New inf.: main-set instances proved infeasible here (Section~\ref{sec:screen}).",
            'tab:instances',
            ['Class', 'All', 'Main', '$|V|$', '$|V^s|$', '$|V^c|$', r'$|V^c|/|V^s|$', 'New inf.'], rows,
            align='lrrlrrrr')
macro('NbInst', len(A.instance_table()))
macro('NbMain', len(USABLE))
macro('NbInf', len(INF) + sum(1 for x in A.instance_table() if x['infeasible_folder'] and x['name'] not in INF))
macro('NbInfNew', sum(1 for n in USABLE if n in INF))
macro('MaxLoads', max(META[n]['n_loads'] for n in USABLE))
macro('MaxNodes', max(META[n]['n_nodes'] for n in USABLE))

# ------------------------------------------------------------------ Table: formulations (E3)
h, rs = MD['Tableau E3']
lab = {'PLNE naïf': 'Feeder-indexed (P0)', 'PLNE naïf + démarrage Voronoi': 'P0 + Voronoi start',
       'PLNE compact': 'Compact (P1)', 'PLNE compact + démarrage Voronoi': 'P1 + Voronoi start'}
rows = []
for r in rs:
    d = dict(zip(h, r))
    rows.append([lab.get(d['Variante'], d['Variante']), d['Lancées'], d['Optimum prouvé'],
                 d['Temps médian des preuves (s)'], d['Plus grande instance prouvée (charges)'],
                 d['Écart médian des échecs (%)']])
    key = {'PLNE naïf': 'Naive', 'PLNE compact': 'Compact'}.get(d['Variante'])
    if key:
        macro(f'Form{key}Proved', d['Optimum prouvé'])
        macro(f'Form{key}Time', d['Temps médian des preuves (s)'])
        macro(f'Form{key}Largest', d['Plus grande instance prouvée (charges)'])
write_table('formulations', r'Formulations on the 190 instances, smallest first (900\,s, 3 threads, campaign '
            r'stopped after 5 time limits).', 'tab:formulations',
            ['Model', 'Run', 'Opt.', 'Med. time (s)', r'Max $|V^c|$', r'Gap (\%)'], rows, align='lrrrrr',
            note='Gap: median final gap of the runs stopped by the time limit.')

# ------------------------------------------------------------------ Table: root bounds (E4a)
h, rs = MD['Tableau E4a']
rows = []
for r in rs:
    d = dict(zip(h, r))
    if d['Classe'] == 'TrèsGrand' or not d['LP compact']:
        continue
    rows.append([CLS_EN[d['Classe']], d['Instances'], d['LP naïf'] or '--', d['LR1 par noeud'], d['LP compact'],
                 d['LP compact + toutes coupes'], d['LP + coupes FORTES (E4c)'],
                 d['Temps coupes fortes (s, méd.)']])
    macro('Root' + {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L'}[d['Classe']] + 'Strong', d['LP + coupes FORTES (E4c)'])
    macro('Root' + {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L'}[d['Classe']] + 'Front', d['LP compact + toutes coupes'])
    macro('Root' + {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L'}[d['Classe']] + 'LP', d['LP compact'])
# the same root bounds on every instance with a complete network, in % of the best known network: where the
# optimum is unknown this underestimates the ratio, but it avoids keeping only the easy (proved) instances
RB = A.rows('E4', 'bounds')
RB.update(A.rows('E4', 'bounds_GT'))
RS = A.rows('E4', 'bounds_strong')
n_proved_rows = len(rows)
for c in ('Moyen', 'Grand', 'TrèsGrand'):
    names = [n for n in names_cls[c] if n in UB1 and n not in INF]

    def med(vals):
        vals = [v for v in vals if v is not None]
        return float(np.median(vals)) if vals else None

    def pct(src, n, k):
        v = (src.get(n) or {}).get(k)
        return 100 * v / UB1[n] if isinstance(v, (int, float)) and math.isfinite(v) else None

    lp = med([pct(RB, n, 'lp_compact') for n in names])
    fr = med([pct(RB, n, 'lp_cuts') for n in names])
    st = med([pct(RS, n, 'lp_strong') for n in names])
    ts = med([(RS.get(n) or {}).get('t_lp_strong') for n in names])
    rows.append([CLS_EN[c] + '$^*$', len(names), '--', '--', fnum(lp), fnum(fr), fnum(st), fnum(ts)])
    key = {'Moyen': 'M', 'Grand': 'L', 'TrèsGrand': 'XL'}[c]
    macro(f'RootAll{key}N', len(names))
    macro(f'RootAll{key}Front', fr)
    macro(f'RootAll{key}Strong', st)
write_table('bounds', r'Root lower bounds in \% of the proved optimum (median per class). Front: directed cuts '
            r'on the maximal sink side; F+B: front and back cuts.', 'tab:bounds',
            ['Class', 'Inst.', 'LP(P0)', 'LR1', 'LP(P1)', '+front', '+F+B', 't F+B (s)'], rows,
            align='lrrrrrrr', midrules=(n_proved_rows,),
            note=r'Top: instances with a proved optimum (a single one in the Large class); LP(P0) is computed up '
                 r'to 62 prosumers only. $^*$: every instance with a complete network, in \% of the best known '
                 r'network, which underestimates the ratio when the optimum is unknown.')

# ------------------------------------------------------------------ Table: ablation (E6b)
h, rs = MD['Tableau E6b']
lab = {'compact seul': 'P1 alone', '+ coupes racine (faibles)': '+ front cuts',
       '+ coupes faibles + démarrage': '+ front cuts + start',
       'compact + coupes FORTES': '+ front and back cuts',
       'coupes fortes + démarrage + boucle LNS': '+ F+B cuts + start + LNS loop'}
TAG = {'compact seul': 'cp_plain', '+ coupes racine (faibles)': 'cp_cuts',
       '+ coupes faibles + démarrage': 'cp_cuts_start', 'compact + coupes FORTES': 'cp_strong',
       'coupes fortes + démarrage + boucle LNS': 'cp_strong_start_bl'}


def sgm(times, shift=10.0):
    """Shifted geometric mean, the usual summary of MIP running times (a run stopped by the limit counts
    with its time)."""
    return float(np.exp(np.mean(np.log(np.asarray(times) + shift))) - shift)


rows = []
for r in rs:
    d = dict(zip(h, r))
    runs = A.rows('E6', TAG[d['Étape']])
    t = sgm([x['time'] for x in runs.values()])
    rows.append([lab.get(d['Étape'], d['Étape']), d['Optimum prouvé'], d['Solution complète'],
                 d['Borne / meilleure connue (méd., %)'], d['Écart propre méd. (%)'], fnum(t, 0)])
    macro('AblSgm' + {'cp_plain': 'Plain', 'cp_cuts': 'Front', 'cp_cuts_start': 'FrontStart',
                      'cp_strong': 'Strong', 'cp_strong_start_bl': 'Full'}[TAG[d['Étape']]], round(t), '{}')
write_table('ablation', r'Ablation on the 8-instance frontier panel (5 Medium, 2 Large, 1 Very large; 300\,s, '
            r'3 threads, one run per variant).', 'tab:ablation',
            ['Variant', 'Opt.', 'Full sol.', r'LB (\%)', r'Gap (\%)', 'Time (s)'],
            rows, align='lrrrrr', note=r'LB: median final bound in \% of the best known network (8 instances); '
                                       r'Gap: median own final gap of the 7 instances with a network (the very '
                                       r'large one gets none in 300\,s); Time: shifted geometric mean '
                                       r'(shift 10\,s), a run stopped by the limit counting 300\,s.')

# ------------------------------------------------------------------ Table: final results (phases 1 and 2)
CATS = ['OPT', 'INF', 'POT', 'GAP', 'PART']
KEY = {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L', 'TrèsGrand': 'XL'}
STATUS = {'pipeline': {n: status_pipeline(n) for n in USABLE}, 'final': {n: status_final(n) for n in USABLE},
          'before': {n: status_before_e10(n) for n in USABLE}}
att = Counter(META[n]['cls'] for n in E10)
rows = []
tot = Counter()
for c in CLS:
    ns = names_cls[c]
    k = KEY[c]
    for tag in ('pipeline', 'final'):
        st = [STATUS[tag][n] for n in ns]
        cnt = Counter(s[0] for s in st)
        gaps = [s[1] for s in st if s[1] is not None]
        assert sum(cnt.values()) == len(ns), (c, tag, cnt)
        pre = '' if tag == 'final' else 'Pipe'
        macro(f'{pre}Opt{k}', cnt.get('OPT', 0))
        macro(f'{pre}Full{k}', sum(cnt.get(x, 0) for x in ('OPT', 'POT', 'GAP')))
        macro(f'{pre}Part{k}', cnt.get('PART', 0))
        macro(f'{pre}Gap{k}', float(np.median(gaps)) if gaps else float('nan'))
        macro(f'{pre}GapMax{k}', float(np.max(gaps)) if gaps else float('nan'))
        if tag == 'final':
            macro(f'GapMin{k}', float(np.min([g for g in gaps if g > 0])) if any(g > 0 for g in gaps) else 0.0)
            macro(f'Cand{k}', len(ns) - cnt.get('INF', 0))
            macro(f'Inf{k}', cnt.get('INF', 0))
            for x in CATS:
                tot[x] += cnt.get(x, 0)
            rows.append([CLS_EN[c], len(ns), att.get(c, 0)] + [cnt.get(x, 0) for x in CATS]
                        + [fnum(float(np.median(gaps))) if gaps else '--', fnum(float(np.max(gaps))) if gaps else '--'])
rows.append(['Total', len(USABLE), len(E10)] + [tot[x] for x in CATS] + ['', ''])
for x in CATS:
    macro('Tot' + x, tot[x])
write_table('final', r'Final status of the 190 instances after the two phases.', 'tab:final',
            ['Class', 'Inst.', r'Ph.\,2', 'Opt.', 'Inf.', r'$\le$1\%', r'$>$1\%', 'Part.', 'Gap med.', 'Gap max'],
            rows, align='lrrrrrrrrr', midrules=(4,),
            note=r'Ph.\,2: instances still open after phase 1, which received 30 more minutes. Opt./Inf.: '
                 r'optimality/infeasibility proved. $\le$1\%, $>$1\%: complete network with certified gap '
                 r'$(J-\underline{z})/J$ below or above 1\%, where $\underline{z}$ is the best bound proved by any '
                 r'run. Part.: partial network without any violation (some prosumers left unserved). Gaps in \%, '
                 r'median and maximum over the complete networks, proved optima included.')
# phase 2 (E10)
macro('ExtAttacked', len(E10))
macro('ExtAttM', att['Moyen'])
macro('ExtAttL', att['Grand'])
macro('ExtAttXL', att['TrèsGrand'])
macro('ExtProvedM', sum(1 for n, r in E10.items() if META[n]['cls'] == 'Moyen' and r.get('status') == 'OPTIMAL'))
macro('ExtProvedL', sum(1 for n, r in E10.items() if META[n]['cls'] == 'Grand' and r.get('status') == 'OPTIMAL'))
macro('ExtKilled', sum(1 for r in E10.values() if r.get('status') == 'KILLED'))
macro('ExtRemote', sum(1 for n in E10 if HOST.get(n, 'laptop') != 'laptop'))
macro('ExtRemoteXL', sum(1 for n in E10 if HOST.get(n, 'laptop') != 'laptop' and META[n]['cls'] == 'TrèsGrand'))
macro('ExtRemoteL', sum(1 for n in E10 if HOST.get(n, 'laptop') != 'laptop' and META[n]['cls'] == 'Grand'))
before = {n: status_before_e10(n) for n in E10}
after = {n: status_final(n) for n in E10}
for c in ('Moyen', 'Grand', 'TrèsGrand'):
    k = KEY[c]
    ns = [n for n in E10 if META[n]['cls'] == c]
    macro(f'ExtNewFull{k}', sum(1 for n in ns if before[n][0] == 'PART' and after[n][0] != 'PART'))
    pairs = [(before[n][1], after[n][1]) for n in ns if before[n][1] is not None and after[n][1] is not None]
    if pairs:
        macro(f'ExtGapBefore{k}', float(np.median([p[0] for p in pairs])))
        macro(f'ExtGapAfter{k}', float(np.median([p[1] for p in pairs])))
        macro(f'ExtPairs{k}', len(pairs))
    fx = [100 * r.get('arcs_fixed', 0) / max(1, r.get('n_arcs', 1)) for n, r in E10.items()
          if META[n]['cls'] == c and r.get('n_arcs')]
    macro(f'ExtFixMed{k}', float(np.median(fx)), '{:.1f}')
    macro(f'ExtFixMax{k}', float(np.max(fx)), '{:.1f}')
macro('ExtProved', sum(1 for r in E10.values() if r.get('status') == 'OPTIMAL'))
macro('ExtNewFull', sum(1 for n in E10 if before[n][0] == 'PART' and after[n][0] != 'PART'))
# medium optima: phase 1 + other runs before phase 2 (ablation panel) + phase 2 must add up
abl_m = [n for n in names_cls['Moyen'] if STATUS['before'][n][0] == 'OPT' and STATUS['pipeline'][n][0] != 'OPT']
macro('AblOptM', len(abl_m))
t_m = [E10[n]['time'] / 60 for n in E10 if META[n]['cls'] == 'Moyen' and E10[n].get('status') == 'OPTIMAL']
macro('ExtProvedMTmin', min(t_m), '{:.0f}')
macro('ExtProvedMTmax', max(t_m), '{:.0f}')
# where the progress of phase 2 comes from: network (UB) or bound (LB)
pm = [n for n in E10 if META[n]['cls'] == 'Moyen' and E10[n].get('status') == 'OPTIMAL']
macro('ExtProvedMSameJ', sum(1 for n in pm if n in UB0 and abs(UB0[n] - UB1[n]) < 1e-6))
assert MACROS['ExtProvedMSameJ'] == str(len(pm)), 'the text says phase 2 kept every medium network it proved'
macro('ExtProvedMGapMin', min(before[n][1] for n in pm))
macro('ExtProvedMGapMax', max(before[n][1] for n in pm))
pl = [n for n in E10 if META[n]['cls'] == 'Grand' and before[n][1] is not None and after[n][1] is not None]
macro('ExtLBetterUB', sum(1 for n in pl if UB1[n] < UB0[n] - 1e-6))
macro('ExtLBetterLB', sum(1 for n in pl if LB1[n] > LB0[n] + 1e-6))
macro('ExtLdUB', float(np.median([100 * (UB0[n] - UB1[n]) / UB0[n] for n in pl])))
macro('ExtLdLB', float(np.median([100 * (LB1[n] - LB0[n]) / UB0[n] for n in pl])))
_m = {k: int(v) for k, v in MACROS.items() if re.fullmatch(r'\d+', v)}
assert _m['PipeOptM'] + _m['AblOptM'] + _m['ExtProvedM'] == _m['OptM'], 'medium optima do not add up'
assert _m['PipeOptL'] + _m['ExtProvedL'] == _m['OptL']
for k in ('L', 'XL'):
    assert _m[f'PipeFull{k}'] + _m[f'ExtNewFull{k}'] == _m[f'Full{k}'], f'complete networks {k} do not add up'
# phase 1: time limits, cost of the short limit on large instances, root time on very large instances
p1 = defaultdict(list)
for n, r in R9.items():
    p1[META[n]['cls']].append(r)
tl = {c: p1[c][0]['time_limit'] for c in CLS}
assert tl['Petit'] == tl['Moyen'] and tl['Grand'] == tl['TrèsGrand']
macro('PhOneTimeSM', tl['Moyen'], '{:.0f}')
macro('PhOneTimeLXL', tl['Grand'], '{:.0f}')
macro('PhOneMedS', float(np.median([r['time'] for r in p1['Petit']])), '{:.0f}')
gt = p1['Grand'] + p1['TrèsGrand']
w = [r.get('wall') or r['time'] for r in gt]
macro('PhOneNbLXL', len(gt))
macro('PhOneHoursLXL', sum(w) / 3600)
# estimate at 900 s: runs that stopped at the 300-s limit would have used 900 s, the others are unchanged
macro('PhOneHoursLXLLong', sum(tl['Moyen'] if x >= 0.95 * tl['Grand'] else x for x in w) / 3600, '{:.0f}')
macro('PhOneRootXL', float(np.median([r.get('time_cuts') or 0 for r in p1['TrèsGrand'] if r['status'] != 'INFEASIBLE'])), '{:.0f}')
macro('TotTimeM', (tl['Moyen'] + 1800) / 60, '{:.0f}')
macro('TotTimeL', (tl['Grand'] + 1800) / 60, '{:.0f}')
# where the complete networks of phase 1 come from: the start (best heuristic, then LNS repair) or the solver
full = 1 - 1e-9
for c, key in (('Grand', 'L'), ('TrèsGrand', 'XL')):
    rs_ = [r for r in p1[c] if r['status'] != 'INFEASIBLE']
    done = [r for r in rs_ if r.get('feasible') and r.get('J') and r.get('coverage', 0) >= full]
    from_start = [r for r in done if r.get('start_coverage', 0) >= full]
    assert len(done) == int(MACROS[f'PipeFull{key}']), (c, len(done))
    macro(f'StartHeurFull{key}', sum(r.get('init_coverage', 0) >= full for r in rs_))
    macro(f'StartRepFull{key}', sum(r.get('start_coverage', 0) >= full for r in rs_))
    macro(f'StartFromFull{key}', len(from_start))
    if from_start:
        macro(f'StartShorten{key}', 100 * (1 - float(np.median([r['J'] / r['start_J'] for r in from_start]))),
              '{:.0f}')
    macro(f'RepairTime{key}', float(np.median([r.get('time_repair', 0) for r in rs_])), '{:.0f}')
# what remains open
open_m = [n for n in names_cls['Moyen'] if STATUS['final'][n][0] != 'OPT']
macro('OpenM', len(open_m))
macro('OpenMGapMin', min(STATUS['final'][n][1] for n in open_m), '{:.2f}')
macro('OpenMGapMax', max(STATUS['final'][n][1] for n in open_m), '{:.2f}')
macro('OpenMTwoSrc', sum(1 for n in open_m if META[n]['n_sources'] == 2))
part_l = [n for n in names_cls['Grand'] if STATUS['final'][n][0] == 'PART']
b2 = A.rows('E2', 'feasibility_b')
sat = [n for n in part_l if META[n]['season'] == 'Hiver' and META[n]['n_sources'] == 3]
macro('PartLWinterThree', len(sat))
macro('PartLRatioMin', min(b2[n]['N1b']['ratio'] for n in sat), '{:.2f}')
macro('PartLRatioMax', max(b2[n]['N1b']['ratio'] for n in sat), '{:.2f}')
for S in (3, 6, 9):
    g = [STATUS['final'][n][1] for n in names_cls['Grand'] if META[n]['n_sources'] == S
         and STATUS['final'][n][0] in ('POT', 'GAP')]
    macro('GapLS' + {3: 'iii', 6: 'vi', 9: 'ix'}[S], float(np.median(g)))
part_xl = [STATUS['final'][n][2] for n in names_cls['TrèsGrand'] if STATUS['final'][n][0] == 'PART']
macro('PartXLCovMed', 100 * float(np.median(part_xl)))
macro('PartXLCovMin', 100 * float(np.min(part_xl)))
full_xl = [n for n in names_cls['TrèsGrand'] if n in UB1]
B4 = A.rows('E4', 'bounds')
B4.update(A.rows('E4', 'bounds_GT'))
macro('XLBoundMin', 100 * min(LB1[n] / UB1[n] for n in full_xl))
macro('XLBoundMax', 100 * max(LB1[n] / UB1[n] for n in full_xl))
macro('XLFrontMed', 100 * float(np.median([B4[n]['lp_cuts'] / UB1[n] for n in full_xl if B4.get(n, {}).get('lp_cuts')])))
macro('NbUnsolved', sum(1 for n in USABLE if STATUS['final'][n][0] not in ('OPT', 'INF')))

# ------------------------------------------------------------------ power x distance post-check
def load_graph(name):
    d = json.loads((INST / f'{name}.json').read_text(encoding='utf-8'))
    nodes = {n['id_noeud']: n for n in d['nodes']}
    adj = defaultdict(dict)
    for e in d['edges']:
        u, v, l = e['start_node_idx'], e['end_node_idx'], e['length_km']
        adj[u][v] = adj[v][u] = l
    return nodes, adj, d['electrotechnique']


def dijkstra(adj, s, sources):
    import heapq
    dist, pq = {s: 0.0}, [(0.0, s)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, l in adj[u].items():
            if v in sources and v != s:
                continue
            if d + l < dist.get(v, math.inf):
                dist[v] = d + l
                heapq.heappush(pq, (d + l, v))
    return dist


def feeder_pd(name, sol):
    """[(pd_surrogate, pd_tree, max line flow)] per feeder: sum D_v delta_v, sum_e |flow_e| L_e and
    max_e |flow_e| (the flow on a line is the net demand of the subtree beyond it)."""
    nodes, adj, el = load_graph(name)
    sources = {k for k, n in nodes.items() if n['type'] == 'Source'}
    out = []
    for s, edges in sol.items():
        s = int(s)
        ch = defaultdict(list)
        for u, v in edges:
            ch[u].append(v)
            ch[v].append(u)
        dist = dijkstra(adj, s, sources)
        for h in list(ch[s]):
            par, order, i = {h: s}, [h], 0
            while i < len(order):
                u = order[i]
                i += 1
                for w in ch[u]:
                    if w != par[u] and w not in par:
                        par[w] = u
                        order.append(w)
            D = {u: (nodes[u]['demande'] if nodes[u]['type'] in ('Conso', 'Prod') else 0) for u in order}
            flow = dict(D)
            for u in reversed(order):
                if par[u] != s:
                    flow[par[u]] += flow[u]
            out.append((sum(D[u] * dist[u] for u in order), sum(abs(flow[u]) * adj[par[u]][u] for u in order),
                        max(abs(flow[u]) for u in order)))
    return out, el['PL_max_noeud'], el['puissance_max_ligne']


def best_solution(name):
    """Shortest network accepted by verify.py among the networks saved by all runs."""
    from nep.common import load, certify
    inst, best = load(name), None
    for d in sorted(p for p in SOL.iterdir() if p.is_dir()):
        f = d / f'{name}.json'
        if not f.exists():
            continue
        sol = {int(s): [tuple(e) for e in edges] for s, edges in json.loads(f.read_text(encoding='utf-8')).items()}
        c = certify(inst, sol)
        if c['feasible'] and (best is None or c['J'] < best[0] - 1e-9):
            best = (c['J'], sol)
    if best is not None and name in UB1:
        assert abs(best[0] - UB1[name]) < 1e-3, (name, best[0], UB1[name])
    return None if best is None else {str(s): [list(e) for e in edges] for s, edges in best[1].items()}


rows, pdmax_val = [], None
opt_ok = opt_all = line_opt_ok = 0
line_max = []
for c in CLS:
    nsol = nfd = vs = vt = ss = st = vl = sl = 0
    vals = []
    for n in names_cls[c]:
        cat = STATUS['final'][n][0]
        if cat not in ('OPT', 'POT', 'GAP'):
            continue
        sol = best_solution(n)
        if sol is None:
            continue
        pds, pdmax_val, pline = feeder_pd(n, sol)
        nsol += 1
        nfd += len(pds)
        a = sum(1 for p, _, _ in pds if p > pdmax_val + 1e-6)
        b = sum(1 for _, q, _ in pds if q > pdmax_val + 1e-6)
        ln = [m for _, _, m in pds if m > pline + 1e-6]
        assert not ln or META[n]['season'] == 'Ete', n  # with D >= 0 the head carries the largest flow
        vs, vt, vl = vs + a, vt + b, vl + len(ln)
        ss, st, sl = ss + (a > 0), st + (b > 0), sl + (len(ln) > 0)
        line_max += ln
        vals += [q for _, q, _ in pds]
        if cat == 'OPT':
            opt_all += 1
            opt_ok += a == 0
            line_opt_ok += not ln
    if nsol:
        rows.append([CLS_EN[c], nsol, nfd, f'{ss} ({vs})', f'{st} ({vt})', fnum(float(np.median(vals)), 0),
                     fnum(float(np.max(vals)), 0), f'{sl} ({vl})'])
        key = {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L', 'TrèsGrand': 'XL'}[c]
        macro(f'PDsurr{key}', ss)
        macro(f'PDtree{key}', st)
        macro(f'PDsol{key}', nsol)
        macro(f'Line{key}', sl)
        macro(f'LineFeed{key}', vl)
macro('PDmax', pdmax_val if pdmax_val is not None else 200)
macro('PDoptOK', opt_ok)
macro('PDoptAll', opt_all)
macro('LineOptOK', line_opt_ok)
macro('LineNets', sum(int(MACROS[f'Line{k}']) for k in ('S', 'M', 'L', 'XL') if f'Line{k}' in MACROS))
macro('LineNetsAll', sum(int(MACROS[f'PDsol{k}']) for k in ('S', 'M', 'L', 'XL') if f'PDsol{k}' in MACROS))
macro('LineMaxFlow', max(line_max) if line_max else 0.0)
write_table('pd', r'A posteriori check of the power--distance budget $PD$ on the best networks: networks (feeders) '
            r'exceeding it, and per-line power.', 'tab:pd', ['Class', 'Netw.', 'Feeders', r'$\sum D\delta$',
                                                         r'$\sum |f|L$', r'Med. $\sum |f|L$', 'Max',
                                                         r'$|f|>P_{\max}$'], rows, align='lrrrrrrr',
            note=rf'$PD = {MACROS["PDmax"]}$\,MW$\cdot$km. $\sum D\delta$: surrogate of the reference model '
                 r'(shortest-path distance $\delta$); $\sum|f|L$: power flow times length along the feeder tree; '
                 r'$|f|>P_{\max}$: networks (feeders) with a line carrying more than $P_{\max}$.')

# ------------------------------------------------------------------ appendix tables
h, rs = MD['Tableau E2a']
lab = {'N1': 'N1 aggregate power', 'N1b': 'N1b aggregate, feeders $\\le$ degree', 'N2': 'N2 reach ($L$)',
       'N3': 'N3 transport LP', 'N3i': 'N3i integer assignment', 'N3b': 'N3b node-capacitated flow',
       'N4': 'N4 feeder bin packing', 'N5': 'N5 LP of (P1)'}
rows = [[lab.get(r[0], r[0]), r[1], r[2], r[3], r[4], r[5]] for r in rs]
write_table('app_screen', 'Infeasibility certificates, each level run alone on the 216 instances.', 'tab:screen',
            ['Level', 'Refuted', 'Known', 'New', 'Undecided', 'Mean t (s)'], rows, align='lrrrrr',
            note=r'N1: total demand against $\sum_s\min(K_s,n_s\Pmax)$; N1b: the same with $\min(n_s,\deg(s))$ '
                 r'feeders, \eqref{eq:n1b}; N2: every prosumer within $\Lmax$ of a source; N3/N3i: fractional/'
                 r'integer assignment of the prosumers to the sources that reach them, each source supplying at '
                 r'most $\min(K_s,n_s\Pmax)$; N3b (winter): node-capacitated maximum flow, a node lying in one '
                 r'feeder and carrying at most $\Pmax$; N4: assignment of the prosumers to feeders with the power '
                 r'budget, two prosumers sharing a feeder only if the shortest tree joining them and the source '
                 r'can respect $\Lmax$; N5: LP of (P1). Known: among the 26 instances set aside before this study; '
                 r'New: among the 190 of the main set; Undecided: time limit.')

h, rs = MD['Tableau E7a']
rows = []
for r in rs:
    d = dict(zip(h, r))
    rows.append([{'mergetree': 'H0 merge tree', 'random': 'random', 'savings': 'savings', 'sweep': 'sweep',
                  'tomato': 'ToMATo', 'voronoi': 'repaired Voronoi'}.get(d['Algorithme'], d['Algorithme']),
                 d['Complètes Petit'], d['Complètes Moyen'], d['Complètes Grand'], d['Complètes TrèsGrand'],
                 d['Couverture TrèsGrand (%)'], d['J / meilleur, méd. (%)']])
write_table('app_heur', 'Constructive heuristics on the 182 instances not proved infeasible: complete networks per '
            'class, coverage on Very large, median excess length over the best known.', 'tab:heur',
            ['Heuristic', 'S', 'M', 'L', 'XL', r'Cov. XL (\%)', r'$J$ excess (\%)'], rows, align='lrrrrrr')

h, rs = MD['Tableau E6a']
lab = {'aucune': 'none', 'order (k utilisé ⇒ k−1 utilisé)': r'order ($k$ used $\Rightarrow k-1$ used)',
       'lex (têtes ordonnées)': 'lex (ordered heads)', 'head (départ = sa tête)': 'head (feeder = its head)'}
rows = [[lab.get(r[0], r[0])] + r[2:6] for r in rs]
write_table('app_sym', r'Symmetry breaking in (P0), 12 Small instances, 300\,s.', 'tab:sym',
            ['Breaking', 'Opt.', 'Time (s)', r'Gap (\%)', r'LB (\%)'], rows, align='lrrrr')

h, rs = MD['Tableau E5']
lab = {'régions compact': 'regions, (P1)', 'régions naïf': 'regions, (P0)',
       'régions naïf sans symétrie': 'regions, (P0) head',
       'régions compact + PLNE final': 'regions (P1) + global repair',
       'régions naïf + PLNE final': 'regions (P0) + global repair',
       'régions naïf sans sym. + PLNE final': 'regions (P0) head + repair'}
rows = []
for r in rs:
    d = dict(zip(h, r))
    rows.append([lab.get(d['Variante'], d['Variante']), d['Union complète'], d['Couverture union moy. (%)'],
                 d['Régions résolues à l\'optimum (%)'], d['Solutions complètes'], d['Optimum prouvé'],
                 d['Écart méd. (%)']])
write_table('app_decomp', r'Service-area decomposition on the frontier panel (8 instances, 300\,s).', 'tab:decomp',
            ['Variant', 'Union full', r'Cov. (\%)', r'Reg. opt. (\%)', 'Full', 'Opt.', r'Gap (\%)'], rows,
            align='lrrrrrr')

h, rs = MD['Tableau E1']
rows = []
for r in rs:
    d = dict(zip(h, r))
    rows.append([CLS_EN[d['Classe']], d['Instances'], d['Libre : valides'], d['Libre : violations moy.'],
                 d['Arrêté : couverture 100 %'], d['Arrêté : couverture moy. (%)']])
write_table('app_voronoi', 'Graph Voronoi + Steiner. Free: no limit enforced; stopped: each feeder stops before '
            'its first violation.', 'tab:voronoi',
            ['Class', 'Inst.', 'Free: valid', 'Free: viol./inst.', 'Stopped: full', r'Stopped: cov. (\%)'], rows,
            align='lrrrrr')

def cell(s):
    cat, g, cov = s
    if cat == 'OPT':
        return r'\textbf{opt.}'
    if g is not None:
        return f'{g:.2f}'
    return rf'\textit{{{100 * (cov or 0):.1f}\%}}'


HOST_SHORT = {'laptop': 'L', 'saumon': 'W', 'truite': 'W', 'raie': 'W'}
e10_rows = []
for n in sorted(E10, key=lambda n: (CLS.index(META[n]['cls']), META[n]['n_loads'], n)):
    r = E10[n]
    short = n.replace('TrèsGrand', 'XL').replace('Grand', 'L').replace('Moyen', 'M').replace('_Ete', '_E').replace('_Hiver', '_W')
    t = '--' if r.get('status') == 'KILLED' else f"{r['time'] / 60:.0f}"
    after = cell(status_final(n)) + ('$^\\dagger$' if r.get('status') == 'KILLED' else '')
    e10_rows.append([tex(short), HOST_SHORT.get(HOST.get(n, 'laptop'), 'W'), cell(before[n]), after,
                     fnum(UB1[n], 1) if n in UB1 else '--', t])
half = (len(e10_rows) + 1) // 2
left, right = e10_rows[:half], e10_rows[half:]
out = [r'\begin{table*}[p]', r'\centering', r'\scriptsize',
       r'\caption{Phase 2 instance by instance: the instances still open after phase 1 (30\,min, 4 threads). Before: '
       r'best network and bound known when phase 2 started; after: final result. Numbers are certified gaps in \%, '
       r'\textbf{opt.} a proved optimum, \textit{italics} the coverage of a partial network without violation. $J$: '
       r'best complete network (km). Time in min. Host: L laptop, W school workstation (Xeon w3-2435). Names: '
       r'M/L/XL = Medium/Large/Very large, E/W = summer/winter. $^\dagger$\,run stopped by the hard limit, earlier '
       r'result kept.}',
       r'\label{tab:phase2}', r'\setlength{\tabcolsep}{2.5pt}',
       r'\begin{tabular}{lcrrrr@{\hspace{10pt}}lcrrrr}', r'\toprule',
       r'Instance & H & Before & After & $J$ & t & Instance & H & Before & After & $J$ & t \\', r'\midrule']
for i in range(half):
    a = left[i]
    b = right[i] if i < len(right) else [''] * 6
    out.append(' & '.join(map(str, a + b)) + r' \\')
out += [r'\bottomrule', r'\end{tabular}', r'\end{table*}']
(TAB / 'app_e10.tex').write_text('\n'.join(out) + '\n', encoding='utf-8')

# ------------------------------------------------------------------ figures
# 1. example of an optimal network: a medium summer instance with 4 sources, readable in one column, on which
# several prosumers are served by a source that is not their nearest one (border effect, Section V-B)
ex = 'Moyen_N200_S4_0.25_Ete'
assert ex in OPT1 and (SOL / 'final' / f'{ex}.json').exists(), ex
d = json.loads((INST / f'{ex}.json').read_text(encoding='utf-8'))
xy = {n['id_noeud']: n['geometry'] for n in d['nodes']}
typ = {n['id_noeud']: n['type'] for n in d['nodes']}
dem = {n['id_noeud']: n['demande'] for n in d['nodes']}
sol = json.loads((SOL / 'final' / f'{ex}.json').read_text(encoding='utf-8'))
fig, ax = plt.subplots(figsize=(3.4, 2.9))
for e in d['edges']:
    (x1, y1), (x2, y2) = e['geometry'][0], e['geometry'][-1]
    ax.plot([x1, x2], [y1, y2], color='#e3e3e3', lw=0.4, zorder=1)
palette = plt.get_cmap('tab10').colors
k = 0
served = {}
for s, edges in sol.items():
    s = int(s)
    ch = defaultdict(list)
    for u, v in edges:
        ch[u].append(v)
        ch[v].append(u)
    for h in ch[s]:
        par, order = {h: s}, [h]
        for u in order:
            for w in ch[u]:
                if w != par[u] and w not in par:
                    par[w] = u
                    order.append(w)
        colr = palette[k % 10]
        k += 1
        for u in order:
            served[u] = s
            p, q = xy[par[u]], xy[u]
            ax.plot([p[0], q[0]], [p[1], q[1]], color=colr, lw=1.3, zorder=2)
for n, t in typ.items():
    x, y = xy[n]
    if t == 'Source':
        ax.scatter(x, y, marker='s', s=28, c='k', zorder=4)
    elif t in ('Conso', 'Prod'):
        ax.scatter(x, y, s=3 + 2.5 * abs(dem[n]), facecolor='white' if dem[n] == 0 else '#333333',
                   edgecolor='#333333', lw=0.5, zorder=3)
# prosumers served by a source that is not their nearest one (graph distance, as for the service areas)
_, adj_ex, _ = load_graph(ex)
src_ex = [n for n, t in typ.items() if t == 'Source']
dist_ex = {s: dijkstra(adj_ex, s, set(src_ex)) for s in src_ex}
loads_ex = [n for n, t in typ.items() if t in ('Conso', 'Prod')]
assert all(v in served for v in loads_ex)
not_nearest = [v for v in loads_ex if served[v] != min(src_ex, key=lambda s: dist_ex[s].get(v, math.inf))]
MACROS['ExampleSources'] = str(len(src_ex))
MACROS['ExampleNotNearest'] = str(len(not_nearest))
ax.set_aspect('equal')
ax.axis('off')
fig.savefig(FIG / 'example.pdf', bbox_inches='tight', pad_inches=0.02)
plt.close(fig)
MACROS['ExampleName'] = tex(ex)
MACROS['ExampleFeeders'] = str(k)
MACROS['ExampleLoads'] = str(META[ex]['n_loads'])
MACROS['ExampleJ'] = fnum(float(UB1[ex]), 1) if ex in UB1 else '--'

# 2. proofs vs time, formulations
fig, ax = plt.subplots(figsize=(3.4, 2.1))
for tag, label, st in (('naive', '(P0)', '--'), ('naive_ws', '(P0) + start', ':'), ('compact', '(P1)', '-'),
                       ('compact_ws', '(P1) + start', '-.')):
    rr = A.rows('E3', tag)
    ts = sorted(r['time'] for r in rr.values() if r.get('status') == 'OPTIMAL')
    if not ts:
        continue
    ax.step([0.1] + ts, [0] + list(range(1, len(ts) + 1)), where='post', ls=st, lw=1.2,
            color='#222222' if 'compact' in tag else '#888888', label=label)
ax.set_xscale('log')
ax.set_xlim(0.1, 900)
ax.set_xlabel('time (s)')
ax.set_ylabel('instances proved optimal')
ax.legend(loc='upper left')
fig.savefig(FIG / 'profile.pdf')
plt.close(fig)

# 3. final status by class; hatched: status reached in phase 2 (it differs from the status before phase 2)
from matplotlib.patches import Patch
CAT_EN = {'OPT': 'optimal', 'INF': 'infeasible', 'POT': r'gap $\leq$ 1%', 'GAP': 'gap > 1%', 'PART': 'partial'}
CAT_C = {'OPT': '#1b7837', 'INF': '#2166ac', 'POT': '#7fbf7b', 'GAP': '#fdb863', 'PART': '#e08214'}
plt.rcParams['hatch.linewidth'] = 0.6
fig, ax = plt.subplots(figsize=(3.4, 1.55))
for y, c in enumerate(CLS):
    ns = names_cls[c]
    left = 0
    for kk in CATS:
        v = sum(1 for n in ns if STATUS['final'][n][0] == kk)
        h = sum(1 for n in ns if STATUS['final'][n][0] == kk and STATUS['before'][n][0] != kk)
        ax.barh(y, v - h, left=left, color=CAT_C[kk], height=0.7, edgecolor='white', lw=0.5)
        if h:
            ax.barh(y, h, left=left + v - h, color=CAT_C[kk], height=0.7, edgecolor='#222222', lw=0,
                    hatch='////')
        left += v
    ax.text(left + 0.8, y, str(len(ns)), va='center', fontsize=7)
handles = [Patch(facecolor=CAT_C[kk], edgecolor='white', label=CAT_EN[kk]) for kk in CATS]
handles.append(Patch(facecolor='#dddddd', edgecolor='#222222', lw=0, hatch='////', label='reached in phase 2'))
ax.set_yticks(range(len(CLS)))
ax.set_yticklabels([CLS_EN[c] for c in CLS])
ax.invert_yaxis()
ax.set_xlim(0, 60)
ax.set_xlabel('instances')
ax.legend(handles=handles, ncol=3, loc='lower center', bbox_to_anchor=(0.42, 1.0), handlelength=1.2)
fig.savefig(FIG / 'status.pdf')
plt.close(fig)

# 4. certified gap of unsolved instances vs prosumers per source
fig, ax = plt.subplots(figsize=(3.4, 2.1))
for c in CLS:
    pts = [(META[n]['n_loads'] / META[n]['n_sources'], STATUS['final'][n][1]) for n in names_cls[c]
           if STATUS['final'][n][0] in ('POT', 'GAP')]
    if pts:
        ax.scatter(*zip(*pts), s=10, color=CLS_COL[c], label=CLS_EN[c], alpha=0.85, lw=0)
ax.set_xlabel('prosumers per source')
ax.set_ylabel('certified gap (%)')
ax.set_yscale('log')
ax.legend()
fig.savefig(FIG / 'gaps.pdf')
plt.close(fig)
macro('NbOpenFull', sum(1 for n in USABLE if STATUS['final'][n][0] in ('POT', 'GAP')))

# ------------------------------------------------------------------ macros
lines = ['% generated by make_assets.py -- do not edit']
for k, v in sorted(MACROS.items()):
    lines.append(rf'\newcommand{{\{k}}}{{{v}\xspace}}')
(HERE / 'macros.tex').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print(f'{len(MACROS)} macros, tables in {TAB}, figures in {FIG}')
