"""
Generate every number, table and figure of the article from the results of
`experiments v2/` (read only: nothing is computed again, nothing is written
outside `article/`).

Usage, from `projetX/article/` with the project's interpreter:
    python make_assets.py
Then compile main.tex. Re-run after `code/analyze.py` once E10 is finished:
all tables, figures and the numbers quoted in the text (macros.tex) follow.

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
V2 = ROOT / 'experiments v2'
CODE = V2 / 'code'
INST = ROOT / 'data' / 'verified_instances'
SOL = V2 / 'results' / 'solutions'
TAB = HERE / 'tables'
FIG = HERE / 'figures'
TAB.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

try:  # analyze.py imports common.py, which imports networkx (not needed here)
    import networkx  # noqa: F401
except ImportError:
    sys.modules['networkx'] = types.SimpleNamespace(Graph=object, DiGraph=object)

sys.path.insert(0, str(CODE))
import numpy as np  # noqa: E402
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import analyze as A  # noqa: E402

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
ub, lb = A.best_known()
A.LB_BEST.update(lb)
META, USABLE = A.META, A.USABLE
INF = A.infeasible_set()
R9 = A.final_rows()
R10 = A.e10_best_rows()
E10 = A.rows('E10', 'attack')
MD = md_tables()
names_cls = {c: [n for n in USABLE if META[n]['cls'] == c] for c in CLS}


def cert_gap(r):
    if r and r.get('J') and r.get('feasible') and r['name'] in lb:
        return 100 * (r['J'] - lb[r['name']]) / r['J']
    return None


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
            ['Model', 'Run', 'Opt.', 'Med. time (s)', r'Max $|V^c|$', 'Gap (\%)'], rows, align='lrrrrr',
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
write_table('bounds', r'Root lower bounds in \% of the proved optimum (median per class). Front: directed cuts '
            r'on the maximal sink side; F+B: front and back cuts.', 'tab:bounds',
            ['Class', 'Inst.', 'LP(P0)', 'LR1', 'LP(P1)', '+front', '+F+B', 't F+B (s)'], rows,
            align='lrrrrrrr')

# ------------------------------------------------------------------ Table: ablation (E6b)
h, rs = MD['Tableau E6b']
lab = {'compact seul': 'P1 alone', '+ coupes racine (faibles)': '+ front cuts',
       '+ coupes faibles + démarrage': '+ front cuts + start',
       'compact + coupes FORTES': '+ front and back cuts',
       'coupes fortes + démarrage + boucle LNS': '+ F+B cuts + start + LNS loop'}
rows = []
for r in rs:
    d = dict(zip(h, r))
    rows.append([lab.get(d['Étape'], d['Étape']), d['Optimum prouvé'], d['Solution complète'],
                 d['Borne / meilleure connue (méd., %)'], d['Écart propre méd. (%)'], d['Temps méd. (s)']])
write_table('ablation', r'Ablation on the 8-instance frontier panel (5 Medium, 2 Large, 1 Very large; 300\,s, '
            r'3 threads).', 'tab:ablation', ['Variant', 'Opt.', 'Full sol.', 'LB (\%)', 'Gap (\%)', 'Time (s)'],
            rows, align='lrrrrr', note=r'LB: final bound in \% of the best known solution; Gap: own final gap '
                                       r'(medians).')

# ------------------------------------------------------------------ Table: final results (E9, E9+E10)
CATS = ['OPT', 'INF', 'POT', 'GAP', 'PART']
rows = []
tot = Counter()
for c in CLS:
    ns = names_cls[c]
    for tag, R in (('pipeline', R9), ('+ extension', R10)):
        cnt = A.status_counts(R, ns, ub)
        gaps = [g for g in (cert_gap(R.get(n)) for n in ns) if g is not None]
        rows.append([CLS_EN[c] if tag == 'pipeline' else '', tag, len(ns)] + [cnt.get(k, 0) for k in CATS]
                    + [fnum(float(np.median(gaps))) if gaps else '--', fnum(float(np.max(gaps))) if gaps else '--'])
        if tag != 'pipeline':
            for k in CATS:
                tot[k] += cnt.get(k, 0)
            key = {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L', 'TrèsGrand': 'XL'}[c]
            macro(f'Opt{key}', cnt.get('OPT', 0))
            macro(f'Full{key}', sum(cnt.get(k, 0) for k in ('OPT', 'POT', 'GAP')))
            macro(f'Cand{key}', len(ns) - cnt.get('INF', 0))
            macro(f'Gap{key}', float(np.median(gaps)) if gaps else float('nan'))
        else:
            key = {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L', 'TrèsGrand': 'XL'}[c]
            macro(f'PipeOpt{key}', cnt.get('OPT', 0))
            macro(f'PipeGap{key}', float(np.median(gaps)) if gaps else float('nan'))
for k in CATS:
    macro('Tot' + k, tot[k])
write_table('final', r'Final status of the 190 instances: pipeline alone (900\,s Small/Medium, 300\,s Large/Very '
            r'large) and after the 30-min targeted extension.', 'tab:final',
            ['Class', 'Run', 'Inst.', 'Opt.', 'Inf.', r'$\le$1\%', r'$>$1\%', 'Part.', 'Gap med.', 'Gap max'],
            rows, align='llrrrrrrrr', star=True, midrules=(2, 4, 6),
            note=r'Opt./Inf.: optimality/infeasibility proved. $\le$1\%, $>$1\%: complete feasible network with '
                 r'certified gap $(J-\underline{z})/J$ below or above 1\%, $\underline{z}$ being the best bound '
                 r'proved by any method. Part.: partial network without any violation (some prosumers left '
                 r'unconnected). Gaps in \%, over complete networks.')
att = Counter(META[n]['cls'] for n in E10)
macro('ExtAttacked', len(E10))
macro('ExtTargets', sum(1 for l in (V2 / 'e10_targets.txt').read_text(encoding='utf-8').split() if l.strip()))
macro('ExtProvedM', sum(1 for n, r in E10.items() if META[n]['cls'] == 'Moyen' and r.get('status') == 'OPTIMAL'))
macro('ExtProvedL', sum(1 for n, r in E10.items() if META[n]['cls'] == 'Grand' and r.get('status') == 'OPTIMAL'))
macro('ExtAttM', att['Moyen'])
macro('ExtAttL', att['Grand'])
macro('ExtAttXL', att['TrèsGrand'])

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
    """[(pd_surrogate, pd_tree)] per feeder: sum D_v delta_v and sum_e |flow_e| L_e."""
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
            out.append((sum(D[u] * dist[u] for u in order), sum(abs(flow[u]) * adj[par[u]][u] for u in order)))
    return out, el['PL_max_noeud']


def best_solution(name):
    for meth in (('attack',) if name in E10 else ()) + ('final',):
        f = SOL / meth / f'{name}.json'
        if f.exists():
            return json.loads(f.read_text(encoding='utf-8'))
    return None


rows, pdmax_val = [], None
opt_ok = opt_all = 0
for c in CLS:
    nsol = nfd = vs = vt = ss = st = 0
    vals = []
    for n in names_cls[c]:
        r = R10.get(n)
        if not (r and r.get('feasible') and r.get('J')):
            continue
        sol = best_solution(n)
        if sol is None:
            continue
        pds, pdmax_val = feeder_pd(n, sol)
        nsol += 1
        nfd += len(pds)
        a = sum(1 for p, _ in pds if p > pdmax_val + 1e-6)
        b = sum(1 for _, q in pds if q > pdmax_val + 1e-6)
        vs, vt = vs + a, vt + b
        ss, st = ss + (a > 0), st + (b > 0)
        vals += [q for _, q in pds]
        if r.get('status') == 'OPTIMAL':
            opt_all += 1
            opt_ok += a == 0
    if nsol:
        rows.append([CLS_EN[c], nsol, nfd, f'{ss} ({vs})', f'{st} ({vt})', fnum(float(np.median(vals)), 0),
                     fnum(float(np.max(vals)), 0)])
        key = {'Petit': 'S', 'Moyen': 'M', 'Grand': 'L', 'TrèsGrand': 'XL'}[c]
        macro(f'PDsurr{key}', ss)
        macro(f'PDtree{key}', st)
        macro(f'PDsol{key}', nsol)
macro('PDmax', pdmax_val if pdmax_val is not None else 200)
macro('PDoptOK', opt_ok)
macro('PDoptAll', opt_all)
write_table('pd', r'A posteriori check of the power--distance budget $PD$ on the best networks: networks (feeders) '
            r'exceeding it.', 'tab:pd', ['Class', 'Netw.', 'Feeders', r'$\sum D\delta$', r'$\sum |f|L$',
                                         r'Med. $\sum |f|L$', 'Max'], rows, align='lrrrrrr',
            note=rf'$PD = {MACROS["PDmax"]}$\,MW$\cdot$km. $\sum D\delta$: surrogate of the reference model '
                 r'(shortest-path distance $\delta$); $\sum|f|L$: power flow times length along the feeder tree.')

# ------------------------------------------------------------------ appendix tables
h, rs = MD['Tableau E2a']
lab = {'N1': 'N1 aggregate power', 'N1b': 'N1b aggregate, feeders $\\le$ degree', 'N2': 'N2 reach ($L$)',
       'N3': 'N3 transport LP', 'N3i': 'N3i integer assignment', 'N3b': 'N3b node-capacitated flow',
       'N4': 'N4 feeder bin packing', 'N5': 'N5 LP of (P1)'}
rows = [[lab.get(r[0], r[0]), r[1], r[2], r[3], r[4], r[5]] for r in rs]
write_table('app_screen', 'Infeasibility certificates, each level run alone on the 216 instances.', 'tab:screen',
            ['Level', 'Refuted', 'Known', 'New', 'Undecided', 'Mean t (s)'], rows, align='lrrrrr')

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

h, rs = MD['Tableau E10b']
rows = []
for r in rs:
    d = dict(zip(h, r))
    rows.append([tex(d['Instance']), d['Avant'].replace(' %', ''), d['Après'].replace(' %', '').replace(
        'optimal', r'\textbf{opt.}'), d['J final'], d['Temps (min)']])
write_table('app_e10', r'Targeted extension, instance by instance (30\,min, 4 threads): certified gap (\%) before '
            r'and after, final length (km) and time (min).', 'tab:e10',
            ['Instance', 'Before', 'After', '$J$', 'Time'], rows, align='lrrrr', size=r'\scriptsize')

# ------------------------------------------------------------------ figures
# 1. example of an optimal network
ex = 'Petit_N90_S2_0.20_Hiver'
for cand in (ex, 'Petit_N90_S3_0.25_Ete', 'Petit_N75_S2_0.20_Ete'):
    if (SOL / 'final' / f'{cand}.json').exists() and (INST / f'{cand}.json').exists():
        ex = cand
        break
d = json.loads((INST / f'{ex}.json').read_text(encoding='utf-8'))
xy = {n['id_noeud']: n['geometry'] for n in d['nodes']}
typ = {n['id_noeud']: n['type'] for n in d['nodes']}
dem = {n['id_noeud']: n['demande'] for n in d['nodes']}
sol = json.loads((SOL / 'final' / f'{ex}.json').read_text(encoding='utf-8'))
fig, ax = plt.subplots(figsize=(3.4, 2.9))
for e in d['edges']:
    (x1, y1), (x2, y2) = e['geometry'][0], e['geometry'][-1]
    ax.plot([x1, x2], [y1, y2], color='#dddddd', lw=0.5, zorder=1)
palette = plt.get_cmap('tab10').colors
k = 0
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
            p, q = xy[par[u]], xy[u]
            ax.plot([p[0], q[0]], [p[1], q[1]], color=colr, lw=1.6, zorder=2)
for n, t in typ.items():
    x, y = xy[n]
    if t == 'Source':
        ax.scatter(x, y, marker='s', s=40, c='k', zorder=4)
    elif t in ('Conso', 'Prod'):
        ax.scatter(x, y, s=6 + 4 * abs(dem[n]), facecolor='white' if dem[n] == 0 else '#333333',
                   edgecolor='#333333', lw=0.6, zorder=3)
ax.set_aspect('equal')
ax.axis('off')
fig.savefig(FIG / 'example.pdf')
plt.close(fig)
MACROS['ExampleName'] = tex(ex)
MACROS['ExampleFeeders'] = str(k)
MACROS['ExampleLoads'] = str(META[ex]['n_loads'])
MACROS['ExampleJ'] = fnum(float(R10[ex]['J']), 1) if ex in R10 and R10[ex].get('J') else '--'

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

# 3. status by class, pipeline vs extension
CAT_EN = {'OPT': 'optimal', 'INF': 'infeasible', 'POT': r'gap $\leq$ 1%', 'GAP': 'gap > 1%', 'PART': 'partial'}
CAT_C = {'OPT': '#1b7837', 'INF': '#2166ac', 'POT': '#7fbf7b', 'GAP': '#fdb863', 'PART': '#e08214'}
fig, ax = plt.subplots(figsize=(3.4, 1.9))
ylab, ypos, y = [], [], 0
for c in CLS:
    for tag, R in (('pipeline', R9), ('+ ext.', R10)):
        cnt = A.status_counts(R, names_cls[c], ub)
        left = 0
        for kk in CATS:
            v = cnt.get(kk, 0)
            ax.barh(y, v, left=left, color=CAT_C[kk], height=0.75, edgecolor='white', lw=0.5,
                    label=CAT_EN[kk] if y == 0 else None)
            left += v
        ylab.append(f'{CLS_EN[c]}, {tag}')
        ypos.append(y)
        y += 1
    y += 0.4
ax.set_yticks(ypos)
ax.set_yticklabels(ylab)
ax.invert_yaxis()
ax.set_xlabel('instances')
ax.legend(ncol=3, loc='lower center', bbox_to_anchor=(0.45, 1.0), handlelength=1)
fig.savefig(FIG / 'status.pdf')
plt.close(fig)

# 4. certified gap of unsolved instances vs prosumers per source
import csv  # noqa: E402
fig, ax = plt.subplots(figsize=(3.4, 2.1))
with open(V2 / 'instances_non_resolues.csv', encoding='utf-8') as f:
    rd = list(csv.DictReader(f))
for c in CLS:
    pts = [(float(r['Charges / source']), float(r['Écart certifié (%)'])) for r in rd
           if r['Classe'] == c and r['Écart certifié (%)'] not in ('', 'nan')]
    if pts:
        ax.scatter(*zip(*pts), s=10, color=CLS_COL[c], label=CLS_EN[c], alpha=0.85, lw=0)
ax.set_xlabel('prosumers per source')
ax.set_ylabel('certified gap (%)')
ax.set_yscale('log')
ax.legend()
fig.savefig(FIG / 'gaps.pdf')
plt.close(fig)
macro('NbUnsolved', len(rd))

# ------------------------------------------------------------------ macros
lines = ['% generated by make_assets.py -- do not edit']
for k, v in sorted(MACROS.items()):
    lines.append(rf'\newcommand{{\{k}}}{{{v}\xspace}}')
(HERE / 'macros.tex').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print(f'{len(MACROS)} macros, tables in {TAB}, figures in {FIG}')
