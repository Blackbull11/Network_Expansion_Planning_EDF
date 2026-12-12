"""
Analyse de toutes les expériences v2 : tableaux (Markdown) et figures (PNG).

Classification commune d'un résultat (méthode, instance) :
  OPT      optimalité prouvée (et solution acceptée par verify.py)
  INF      infaisabilité prouvée
  POT      solution réalisable égale (à 1e-4 près) à la meilleure connue, optimalité NON prouvée par la méthode
  GAP      solution réalisable, au-dessus de la meilleure connue ou sans preuve
  PART     solution partielle sans violation (charges non couvertes)
  VIOL     réseau complet mais contraintes violées
  NONE     rien d'exploitable dans le temps imparti
  NA       non tentée (règle d'arrêt, panel)
« Meilleure connue » = min des J validés par verify.py sur TOUTES les méthodes de cette étude.
Borne « certifiée » = max des bornes inférieures prouvées (PLNE, LP, génération de colonnes).
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS, FIGURES, read_jsonl, instance_table, CLASSES

FIGURES.mkdir(parents=True, exist_ok=True)

CATS = ['OPT', 'INF', 'POT', 'GAP', 'PART', 'VIOL', 'NONE', 'NA']
CAT_LABEL = {'OPT': 'Optimalité prouvée', 'INF': 'Infaisabilité prouvée', 'POT': 'Quasi optimale (écart certifié ≤ 1 %), à prouver',
             'GAP': 'Réalisable, écart certifié > 1 %', 'PART': 'Partielle sans violation',
             'VIOL': 'Complète mais avec violations', 'NONE': 'Aucune solution', 'NA': 'Non tentée'}
CAT_COLOR = {'OPT': '#0aac23', 'INF': '#257de0', 'POT': '#00b894', 'GAP': '#fbb315', 'PART': '#f18a59',
             'VIOL': '#dc3c3d', 'NONE': '#9c9c9c', 'NA': '#e6e6e6'}
SERIES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
TXT = '#191919'
TXT2 = '#666666'

plt.rcParams.update({'font.size': 10, 'axes.edgecolor': '#bbbbbb', 'axes.labelcolor': TXT, 'xtick.color': TXT2,
                     'ytick.color': TXT2, 'axes.titleweight': 'bold', 'axes.titlesize': 11,
                     'axes.spines.top': False, 'axes.spines.right': False, 'grid.color': '#eeeeee',
                     'legend.frameon': False, 'figure.dpi': 110, 'savefig.bbox': 'tight'})

META = {r['name']: r for r in instance_table()}
USABLE = [r['name'] for r in instance_table() if not r['infeasible_folder']]


def rows(exp, tag):
    return {r['name']: r for r in read_jsonl(RESULTS / exp / f'{tag}.jsonl')}


def infeasible_set():
    """Instances prouvées infaisables par l'expérience 2 (N1..N5, N1b)."""
    a = rows('E2', 'feasibility')
    b = rows('E2', 'feasibility_b')
    out = {}
    for n, r in a.items():
        why = r.get('proven_infeasible_by')
        if b.get(n, {}).get('N1b', {}).get('ok') is False and why in (None, 'N5'):
            why = 'N1b'
        if why:
            out[n] = why
    return out


# ------------------------------------------------------------------ meilleures bornes connues

def all_results():
    """Toutes les lignes de toutes les expériences : liste de (exp, tag, row)."""
    out = []
    for f in RESULTS.glob('E*/*.jsonl'):
        for r in read_jsonl(f):
            out.append((f.parent.name, f.stem, r))
    return out


def proven_optima():
    opt = {}
    for exp, tag, r in all_results():
        if r.get('status') == 'OPTIMAL' and r.get('J') is not None and r.get('feasible', True):
            opt[r['name']] = min(opt.get(r['name'], math.inf), r['J'])
    return opt


def best_known():
    ub, lb = {}, {}
    for exp, tag, r in all_results():
        n = r['name']
        if tag == 'init':
            for a in ('random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato'):
                d = r.get(a) or {}
                if d.get('feasible'):
                    ub[n] = min(ub.get(n, math.inf), d['J'])
            continue
        if r.get('feasible') and r.get('J') is not None and r.get('coverage', 1) >= 1 - 1e-9:
            ub[n] = min(ub.get(n, math.inf), r['J'])
        for key in ('LB', 'cg_lb', 'lp_cuts', 'lp_compact', 'lr1', 'lr2'):
            v = r.get(key)
            if isinstance(v, (int, float)) and v is not None and math.isfinite(v) and r.get('status') != 'INFEASIBLE':
                lb[n] = max(lb.get(n, -math.inf), v)
        if r.get('status') == 'OPTIMAL' and r.get('J') is not None:
            lb[n] = max(lb.get(n, -math.inf), r['J'])
    for n in lb:
        if n in ub:
            lb[n] = min(lb[n], ub[n])
    return ub, lb


LB_BEST = {}


def classify(r, ub):
    if r is None:
        return 'NA'
    st = r.get('status')
    n = r['name']
    if st == 'INFEASIBLE':
        return 'INF'
    if st == 'OPTIMAL' and r.get('feasible', True):
        return 'OPT'
    J = r.get('J')
    cov = r.get('coverage', r.get('partial_coverage'))
    nviol = r.get('n_violations', 0) or 0
    if J is not None and r.get('feasible'):
        lb = LB_BEST.get(n)
        if lb is not None and (J - lb) <= 0.01 * J:
            return 'POT'
        return 'GAP'
    if nviol > 0:
        return 'VIOL'
    if cov is not None and 0 < cov < 1:
        return 'PART'
    return 'NONE'


def status_counts(res, names, ub):
    c = defaultdict(int)
    for n in names:
        c[classify(res.get(n), ub)] += 1
    return c


# ------------------------------------------------------------------ figures génériques

def stacked_status(stages, names, ub, path, title, infeasible=None, subtitle=None):
    """Barres empilées (une par étape) des catégories de statut."""
    fig, ax = plt.subplots(figsize=(11, 0.55 * len(stages) + 1.8))
    labels = []
    for i, (label, res) in enumerate(stages):
        c = status_counts(res, names, ub)
        left = 0
        for cat in CATS:
            v = c.get(cat, 0)
            if v:
                ax.barh(i, v, left=left, color=CAT_COLOR[cat], edgecolor='white', linewidth=1.5, height=0.7,
                        hatch='//' if cat == 'NA' else None)
                if v >= 6:
                    ax.text(left + v / 2, i, str(v), ha='center', va='center', fontsize=8,
                            color='white' if cat in ('OPT', 'INF', 'VIOL') else TXT)
                left += v
        labels.append(label)
    ax.set_yticks(range(len(stages)))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, len(names))
    ax.set_xlabel(f"Nombre d'instances (sur {len(names)})")
    ax.set_title(title, loc='left', pad=24 if subtitle else 6)
    if subtitle:
        ax.text(0, 1.012, subtitle, transform=ax.transAxes, fontsize=8.5, color=TXT2, va='bottom')
    handles = [Patch(facecolor=CAT_COLOR[c], edgecolor='white', label=CAT_LABEL[c], hatch='//' if c == 'NA' else None)
               for c in CATS]
    ax.legend(handles=handles, ncol=4, loc='upper center', bbox_to_anchor=(0.45, -0.5 / (0.55 * len(stages) + 1.8)),
              fontsize=8.5)
    ax.grid(axis='x')
    ax.set_axisbelow(True)
    fig.savefig(path)
    plt.close(fig)


def perf_profile(series, path, title, xmax=900, names=None):
    """Nombre cumulé d'instances prouvées (OPT ou INF) en fonction du temps (échelle log)."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for i, (label, res) in enumerate(series):
        ts = sorted(r['time'] for n, r in res.items() if (names is None or n in names)
                    and r.get('status') in ('OPTIMAL', 'INFEASIBLE'))
        if not ts:
            continue
        xs = [0.05] + ts + [xmax]
        ys = [0] + list(range(1, len(ts) + 1)) + [len(ts)]
        ax.step(xs, ys, where='post', color=SERIES[i % 8], linewidth=2, label=f"{label} ({len(ts)})")
    ax.set_xscale('log')
    ax.set_xlim(0.1, xmax)
    ax.set_xlabel('Temps (s, échelle log)')
    ax.set_ylabel('Instances prouvées (cumul)')
    ax.set_title(title, loc='left')
    ax.grid(True, which='major')
    ax.legend(loc='upper left', fontsize=9)
    fig.savefig(path)
    plt.close(fig)


def md_table(df, floatfmt=2):
    cols = list(df.columns)
    out = ['| ' + ' | '.join(str(c) for c in cols) + ' |', '|' + '---|' * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, float):
                cells.append('' if math.isnan(v) else f"{v:.{floatfmt}f}")
            else:
                cells.append(str(v))
        out.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(out)



# ------------------------------------------------------------------ E1

def e1(ub):
    out = ['### Tableau E1. Voronoi + Steiner sur les 190 instances\n']
    fr, st = rows('E1', 'voronoi_free'), rows('E1', 'voronoi_stopped')
    tab = []
    for c in CLASSES:
        names = [n for n in USABLE if META[n]['cls'] == c]
        f = [fr[n] for n in names if n in fr]
        g = [st[n] for n in names if n in st]
        nviol = [r['n_violations'] for r in f]
        tab.append({'Classe': c, 'Instances': len(names),
                    'Libre : valides': sum(r['feasible'] for r in f),
                    'Libre : violations moy.': np.mean(nviol), 'Libre : violations max': int(np.max(nviol)),
                    'dont L': sum(r['violations']['L'] for r in f), 'dont P': sum(r['violations']['P'] for r in f),
                    'dont source': sum(r['violations']['source'] for r in f), 'dont n': sum(r['violations']['n'] for r in f),
                    'Arrêté : couverture 100 %': sum(r['coverage'] >= 1 - 1e-9 for r in g),
                    'Arrêté : couverture moy. (%)': 100 * np.mean([r['coverage'] for r in g]),
                    'Arrêté : couverture min (%)': 100 * np.min([r['coverage'] for r in g]),
                    'Arrêté : violations': sum(r['n_violations'] for r in g),
                    'Temps max (s)': max(max(r['time'] for r in f), max(r['time'] for r in g))})
    out.append(md_table(pd.DataFrame(tab), 1))
    # figure : violations par type et couverture
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    ax = axes[0]
    x = np.arange(len(CLASSES))
    bottom = np.zeros(len(CLASSES))
    for i, (k, lab) in enumerate((('L', 'longueur L'), ('P', 'puissance P'), ('source', 'capacité source'))):
        vals = np.array([np.mean([fr[n]['violations'][k] for n in USABLE if META[n]['cls'] == c and n in fr]) for c in CLASSES])
        ax.bar(x, vals, bottom=bottom, color=SERIES[i], width=0.6, edgecolor='white', linewidth=1.5, label=lab)
        bottom += vals
    for xi, b in zip(x, bottom):
        ax.text(xi, b + 0.5, f"{b:.1f}", ha='center', fontsize=9, color=TXT)
    ax.set_xticks(x)
    ax.set_xticklabels(CLASSES)
    ax.set_ylabel('Contraintes violées par instance (moyenne)')
    ax.set_title('(a) Voronoi libre + Steiner : contraintes violées', loc='left')
    ax.legend(fontsize=8.5)
    ax.grid(axis='y'); ax.set_axisbelow(True)
    ax = axes[1]
    data = [[100 * st[n]['coverage'] for n in USABLE if META[n]['cls'] == c and n in st] for c in CLASSES]
    bp = ax.boxplot(data, widths=0.5, patch_artist=True, medianprops={'color': TXT})
    for b in bp['boxes']:
        b.set_facecolor('#b6d5f8'); b.set_edgecolor('#257de0')
    ax.set_xticks(range(1, 5)); ax.set_xticklabels(CLASSES)
    ax.set_ylabel('Charges couvertes (%)')
    ax.set_title('(b) Voronoi arrêté avant violation + Steiner : couverture', loc='left')
    ax.grid(axis='y'); ax.set_axisbelow(True)
    fig.savefig(FIGURES / 'E1_voronoi.png')
    plt.close(fig)
    out.append('\n![E1](figures/E1_voronoi.png)\n')
    return '\n'.join(out)


# ------------------------------------------------------------------ E2

LEVELS = ['N1', 'N1b', 'N2', 'N3', 'N3i', 'N3b', 'N4', 'N5']


def e2():
    a, b = rows('E2', 'feasibility'), rows('E2', 'feasibility_b')
    out = ['### Tableau E2a. Instances prouvées infaisables par chaque niveau (chaque niveau évalué seul)\n']
    tab = []
    for L in LEVELS:
        src = b if L in ('N1b', 'N3b') else a
        ref = [n for n in src if src[n][L]['ok'] is False]
        unk = [n for n in src if src[n][L]['ok'] is None]
        tab.append({'Niveau': L, 'Réfutées / 216': len(ref),
                    'dont dans unfeasible/ (26)': sum(META[n]['infeasible_folder'] for n in ref),
                    'dont parmi les 190 « utilisables »': sum(not META[n]['infeasible_folder'] for n in ref),
                    'Indécis': len(unk),
                    'Temps moyen (s)': np.mean([src[n]['t_' + L] for n in src]),
                    'Temps max (s)': np.max([src[n]['t_' + L] for n in src])})
    out.append(md_table(pd.DataFrame(tab), 3))
    inf = infeasible_set()
    out.append(f"\nAu total **{len(inf)} instances sur 216 sont prouvées infaisables**, dont "
               f"{sum(not META[n]['infeasible_folder'] for n in inf)} parmi les 190 du dossier principal :\n")
    for n in sorted(inf):
        if not META[n]['infeasible_folder']:
            r1 = a[n]['N1']['ratio']
            r1b = b[n]['N1b']['ratio']
            out.append(f"- `{n}` : demande / offre = {r1:.2f} avec 8 départs par source, mais {r1b:.2f} avec "
                       f"min(8, degré) départs (degrés des sources : {b[n]['N1b']['deg']})")
    return '\n'.join(out)


# ------------------------------------------------------------------ E3

def e3(ub):
    out = ['### Tableau E3. PLNE sur les 190 instances (taille croissante, 900 s, 3 threads, arrêt après 5 échecs)\n']
    tab = []
    series = []
    for tag, lab in (('naive', 'PLNE naïf'), ('naive_ws', 'PLNE naïf + démarrage Voronoi'),
                     ('compact', 'PLNE compact'), ('compact_ws', 'PLNE compact + démarrage Voronoi')):
        R = rows('E3', tag)
        series.append((lab, R))
        st = [r['status'] for r in R.values()]
        opt = [r for r in R.values() if r['status'] == 'OPTIMAL']
        fails = [r for r in R.values() if r['status'] not in ('OPTIMAL', 'INFEASIBLE')]
        tab.append({'Variante': lab, 'Lancées': len(R), 'Optimum prouvé': len(opt),
                    'Limite de temps avec solution': sum(s in ('FEASIBLE',) for s in st),
                    'Limite sans solution': sum(s in ('NO_SOLUTION', 'KILLED') for s in st),
                    'Temps médian des preuves (s)': np.median([r['time'] for r in opt]) if opt else float('nan'),
                    'Plus grande instance prouvée (charges)': max((r['n_loads'] for r in opt), default=0),
                    'Écart médian des échecs (%)': 100 * np.median([r['gap'] for r in fails if r.get('gap') is not None]) if fails else float('nan'),
                    'Non atteintes': 190 - len(R)})
    out.append(md_table(pd.DataFrame(tab), 1))
    perf_profile(series, FIGURES / 'E3_profil.png', 'E3. Instances prouvées optimales en fonction du temps (900 s, 3 threads)')
    out.append('\n![E3](figures/E3_profil.png)\n')
    # effet du démarrage : instances communes prouvées par les deux
    for a_, b_ in (('naive', 'naive_ws'), ('compact', 'compact_ws')):
        A, B = rows('E3', a_), rows('E3', b_)
        both = [n for n in A if n in B and A[n]['status'] == 'OPTIMAL' and B[n]['status'] == 'OPTIMAL']
        if both:
            ratio = np.array([B[n]['time'] / max(A[n]['time'], 0.01) for n in both])
            out.append(f"- {b_} contre {a_}, sur les {len(both)} instances prouvées par les deux : temps médian "
                       f"× {np.median(ratio):.2f} (plus rapide sur {int((ratio < 1).sum())}, plus lent sur {int((ratio > 1).sum())})")
        acc = [r for r in B.values() if r.get('first_sol') and r.get('start_J') and abs(r['first_sol'][1] - r['start_J']) < 1e-3]
        cov = [r.get('start_coverage') for r in B.values() if r.get('start_coverage') is not None]
        if cov:
            out.append(f"  - couverture moyenne du démarrage Voronoi : {100*np.mean(cov):.1f} % ; démarrage complet utilisé tel quel : {len(acc)} fois")
    return '\n'.join(out)


# ------------------------------------------------------------------ E4

def e4(ub):
    R = rows('E4', 'bounds')
    R.update(rows('E4', 'bounds_GT'))
    fr = rows('E1', 'voronoi_free')
    inf = infeasible_set()
    keys = [('lp_naive', 'LP naïf'), ('lr1', 'LR1 par noeud'), ('lp_compact', 'LP compact'),
            ('lp_compact_basic', 'LP compact\n+ coupes de base'), ('lp_cuts', 'LP compact\n+ toutes coupes')]
    ubk = ub
    ub = proven_optima()
    out = ["### Tableau E4a. Bornes en % de l'optimum prouvé (médiane par classe, instances dont l'optimum est connu)\n"]
    tab = []
    for c in CLASSES:
        names = [n for n in USABLE if META[n]['cls'] == c and n in R and n in ub and n not in inf]
        row = {'Classe': c, 'Instances': len(names)}
        for k, lab in keys:
            v = [100 * R[n][k] / ub[n] for n in names if isinstance(R[n].get(k), (int, float)) and R[n][k] is not None]
            row[lab] = np.median(v) if v else float('nan')
        v = [100 * fr[n]['J'] / ub[n] for n in names if n in fr]
        row['Voronoi libre (invalide)'] = np.median(v) if v else float('nan')
        v = [100 * R[n]['lp_cuts'] / ub[n] for n in names if R[n].get('lp_cuts')]
        row['LP + coupes : 10e centile'] = np.percentile(v, 10) if v else float('nan')
        S = rows('E4', 'bounds_strong')
        v = [100 * S[n]['lp_strong'] / ub[n] for n in names if n in S and S[n].get('lp_strong')]
        row['LP + coupes FORTES (E4c)'] = np.median(v) if v else float('nan')
        v = [S[n]['t_lp_strong'] for n in names if n in S and S[n].get('lp_strong')]
        row['Temps coupes fortes (s, méd.)'] = np.median(v) if v else float('nan')
        row['Temps LP + coupes (s, méd.)'] = np.median([R[n]['t_lp_cuts'] for n in names]) if names else float('nan')
        tab.append(row)
    df = pd.DataFrame(tab)
    df.columns = [c.replace('\n', ' ') for c in df.columns]
    out.append(md_table(df, 1))
    # figure : boîtes par type de borne, toutes classes
    fig, ax = plt.subplots(figsize=(10, 4))
    data, labels = [], []
    for k, lab in keys:
        v = [100 * R[n][k] / ub[n] for n in R if n in ub and n not in inf and isinstance(R[n].get(k), (int, float))]
        data.append(v)
        labels.append(f"{lab}\n({len(v)})")
    v = [100 * fr[n]['J'] / ub[n] for n in fr if n in ub and n not in inf]
    data.append(v)
    labels.append(f"Voronoi libre\n(invalide, {len(v)})")
    bp = ax.boxplot(data, widths=0.5, patch_artist=True, medianprops={'color': TXT}, showfliers=False)
    for i, b in enumerate(bp['boxes']):
        b.set_facecolor('#b6d5f8' if i < len(keys) else '#fde2cf')
        b.set_edgecolor('#257de0' if i < len(keys) else '#f47230')
    ax.axhline(100, color=TXT2, linewidth=1, linestyle='--')
    ax.text(len(data) + 0.45, 100, 'optimum', fontsize=8, color=TXT2, va='center')
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("% de l'optimum prouvé")
    ax.set_title("E4. Bornes inférieures en % de l'optimum (instances à optimum prouvé) ; Voronoi libre en comparaison",
                 loc='left')
    ax.grid(axis='y'); ax.set_axisbelow(True)
    fig.savefig(FIGURES / 'E4_bornes.png')
    plt.close(fig)
    out.append('\n![E4](figures/E4_bornes.png)\n')
    P = rows('E4', 'bounds_panel')
    if P:
        out.append('### Tableau E4b. Panel : relaxations lagrangiennes et génération de colonnes (% de la meilleure solution)\n')
        tab = []
        for n, r in P.items():
            u = ubk.get(n)
            if not u:
                continue
            f = lambda k: 100 * r[k] / u if isinstance(r.get(k), (int, float)) else float('nan')
            tab.append({'Instance': n, 'LP compact': f('lp_compact'), 'LP + coupes': f('lp_cuts'), 'LR1': f('lr1'),
                        'LR2 sous-gradient': f('lr2'), 'LR2 itérations': r.get('lr2_iters'),
                        'Génération de colonnes': f('cg_lb'), 'CG convergée': r.get('cg_converged'),
                        'Temps CG (s)': r.get('t_cg', float('nan'))})
        out.append(md_table(pd.DataFrame(tab), 1))
    return '\n'.join(out)


# ------------------------------------------------------------------ E5 à E8 (panels)

def panel(name):
    return [l.strip() for l in open(RESULTS.parent / name, encoding='utf-8') if l.strip()]


def gap_to(r, ub, lb):
    n = r['name']
    if r.get('J') is None or not r.get('feasible', True):
        return float('nan')
    return 100 * (r['J'] - lb.get(n, r.get('LB') or 0)) / r['J'] if n in lb else float('nan')


def e5(ub, lb):
    names = panel('panel_small.txt')
    out = ['### Tableau E5. Division en PLNE plus petits (panel de 8 instances, 300 s, 3 threads)\n',
           'Écart = (J − meilleure borne connue) / J. Couverture = charges desservies par l\'union des régions.\n']
    tab = []
    for tag, lab in (('dec_compact', 'régions compact'), ('dec_naive', 'régions naïf'),
                     ('dec_naive_head', 'régions naïf sans symétrie'),
                     ('dec_compact_final', 'régions compact + PLNE final'), ('dec_naive_final', 'régions naïf + PLNE final'),
                     ('dec_naive_head_final', 'régions naïf sans sym. + PLNE final')):
        R = rows('E5', tag)
        if not R:
            continue
        rs = [R[n] for n in names if n in R]
        tab.append({'Variante': lab, 'Instances': len(rs),
                    'Union complète': sum(r.get('union_coverage', 0) >= 1 - 1e-9 for r in rs),
                    'Couverture union moy. (%)': 100 * np.mean([r.get('union_coverage', 0) for r in rs]),
                    'Régions résolues à l\'optimum (%)': 100 * np.sum([r.get('regions_optimal', 0) for r in rs]) / max(1, np.sum([r.get('n_regions', 0) for r in rs])),
                    'Temps des régions (s, méd.)': np.median([r.get('time_decomp', np.nan) for r in rs]),
                    'Solutions complètes': sum(bool(r.get('feasible')) for r in rs),
                    'Optimum prouvé': sum(r.get('status') == 'OPTIMAL' for r in rs),
                    'Écart méd. (%)': np.nanmedian([gap_to(r, ub, lb) for r in rs]) if rs else float('nan'),
                    'Temps total (s, méd.)': np.median([r.get('time', np.nan) for r in rs])})
    out.append(md_table(pd.DataFrame(tab), 1))
    return '\n'.join(out)


def e6(ub, lb):
    out = []
    names = panel('panel_petit.txt')
    tab = []
    for tag, lab in (('naive_sym_none', 'aucune'), ('naive_sym_order', 'order (k utilisé ⇒ k−1 utilisé)'),
                     ('naive_sym_lex', 'lex (têtes ordonnées)'), ('naive_sym_head', 'head (départ = sa tête)')):
        R = rows('E6', tag)
        if not R:
            continue
        rs = [R[n] for n in names if n in R]
        opt = [r for r in rs if r['status'] == 'OPTIMAL']
        tab.append({'Brisure de symétrie': lab, 'Instances': len(rs), 'Optimum prouvé': len(opt),
                    'Temps méd. des preuves (s)': np.median([r['time'] for r in opt]) if opt else float('nan'),
                    'Écart final méd. (%)': np.nanmedian([100 * r.get('gap', np.nan) if r.get('gap') is not None else np.nan for r in rs]),
                    'Borne finale méd. (% meilleure sol.)': np.nanmedian([100 * r['LB'] / ub[r['name']] for r in rs if r.get('LB') and r['name'] in ub]),
                    'Noeuds méd.': np.median([r.get('nodes', np.nan) for r in rs])})
    if tab:
        out.append('### Tableau E6a. PLNE naïf et brisure de symétrie (panel de 12 Petit, 300 s, 3 threads)\n')
        out.append(md_table(pd.DataFrame(tab), 1))
    names = panel('panel_small.txt')
    tab = []
    for tag, lab in (('cp_plain', 'compact seul'), ('cp_cuts', '+ coupes racine (faibles)'),
                     ('cp_cuts_start', '+ coupes faibles + démarrage'), ('cp_strong', 'compact + coupes FORTES'),
                     ('cp_strong_start_bl', 'coupes fortes + démarrage + boucle LNS')):
        R = rows('E6', tag)
        if not R:
            continue
        rs = [R[n] for n in names if n in R]
        tab.append({'Étape': lab, 'Instances': len(rs), 'Optimum prouvé': sum(r['status'] == 'OPTIMAL' for r in rs),
                    'Solution complète': sum(r.get('J') is not None and bool(r.get('feasible')) for r in rs),
                    'J / meilleure connue (méd., %)': np.nanmedian([100 * r['J'] / ub[r['name']] for r in rs if r.get('J') and r['name'] in ub]),
                    'Borne / meilleure connue (méd., %)': np.nanmedian([100 * r['LB'] / ub[r['name']] for r in rs if isinstance(r.get('LB'), (int, float)) and r['name'] in ub and math.isfinite(r['LB'])]),
                    'Écart propre méd. (%)': np.nanmedian([100 * r['gap'] for r in rs if r.get('gap') is not None]),
                    'Solutions injectées (total)': sum(r.get('injected', 0) or 0 for r in rs),
                    'Temps méd. (s)': np.median([r['time'] for r in rs])})
    if tab:
        out.append('\n### Tableau E6b. PLNE compact enrichi, étape par étape (panel de 8 instances, 300 s, 3 threads)\n')
        out.append(md_table(pd.DataFrame(tab), 1))
    return '\n'.join(out)


def e7(ub, lb):
    out = []
    R = rows('E7', 'init')
    inf = infeasible_set()
    algos = ['random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato']
    tab = []
    for a in algos:
        for c in CLASSES:
            names = [n for n in USABLE if META[n]['cls'] == c and n in R and n not in inf]
            d = [R[n][a] for n in names]
            full = [x for x, n in zip(d, names) if x['feasible']]
            gaps = [100 * (x['J'] / ub[n] - 1) for x, n in zip(d, names) if x['feasible'] and n in ub]
            tab.append({'Algorithme': a, 'Classe': c, 'Instances': len(names), 'Solution complète': len(full),
                        'Couverture moy. (%)': 100 * np.mean([x['coverage'] for x in d]) if d else float('nan'),
                        'J au-dessus du meilleur (méd., %)': np.median(gaps) if gaps else float('nan'),
                        'Temps moy. (s)': np.mean([x['time'] for x in d]) if d else float('nan')})
    out.append('### Tableau E7a. Algorithmes de solution initiale (182 instances non prouvées infaisables)\n')
    df = pd.DataFrame(tab)
    piv = df.pivot(index='Algorithme', columns='Classe', values='Solution complète')[list(CLASSES)].reset_index()
    piv.columns = ['Algorithme'] + [f'Complètes {c}' for c in CLASSES]
    cov = df.pivot(index='Algorithme', columns='Classe', values='Couverture moy. (%)')[list(CLASSES)].reset_index()
    for c in CLASSES:
        piv[f'Couverture {c} (%)'] = cov[c].values
    gp = df.groupby('Algorithme')['J au-dessus du meilleur (méd., %)'].median().reindex(piv['Algorithme']).values
    piv['J / meilleur, méd. (%)'] = gp
    tm = df.groupby('Algorithme')['Temps moy. (s)'].max().reindex(piv['Algorithme']).values
    piv['Temps moy. max (s)'] = tm
    out.append(md_table(piv, 1))
    names = panel('panel_small.txt')
    tab = []
    for a in ['none'] + algos:
        Rr = rows('E7', f'start_{a}')
        if not Rr:
            continue
        rs = [Rr[n] for n in names if n in Rr]
        def t_within(r, eps=0.01):
            u = ub.get(r['name'])
            if not u or not r.get('traj'):
                return float('nan')
            for t, obj, bnd in r['traj']:
                if obj <= u * (1 + eps):
                    return t
            return float('nan')
        tab.append({'Démarrage': a, 'Instances': len(rs), 'Optimum prouvé (120 s)': sum(r['status'] == 'OPTIMAL' for r in rs),
                    'Couverture du démarrage (moy., %)': 100 * np.mean([r.get('init_coverage', 0) for r in rs]) if a != 'none' else float('nan'),
                    'J final / meilleur (méd., %)': np.nanmedian([100 * r['J'] / ub[r['name']] for r in rs if r.get('J') and r['name'] in ub]),
                    'Solution complète à 120 s': sum(r.get('J') is not None and bool(r.get('feasible')) for r in rs),
                    'Temps pour finir à 1 % (méd., s)': np.nanmedian([t_within(r) for r in rs]),
                    'Première solution (méd., s)': np.nanmedian([r['first_sol'][0] for r in rs if r.get('first_sol')])})
    if tab:
        out.append('\n### Tableau E7b. PLNE compact démarré par chaque algorithme (panel de 8 instances, 120 s, 3 threads)\n')
        out.append(md_table(pd.DataFrame(tab), 1))
    return '\n'.join(out)


def e8(ub, lb):
    out = []
    names = panel('panel_petit.txt')
    B = rows('E8', 'bnb')
    C = rows('E3', 'compact')
    P = rows('E8', 'bp_petit')
    tab = []
    for n in names:
        row = {'Instance': n, 'Charges': META[n]['n_loads']}
        for lab, R in (('B&B manuel', B), ('Gurobi B&C (compact)', C), ('Branch-and-price', P)):
            r = R.get(n)
            if r is None:
                row[lab] = 'non lancé'
                continue
            if r['status'] == 'OPTIMAL':
                row[lab] = f"optimal, {r['time']:.1f} s"
            elif r.get('J') is not None:
                row[lab] = f"écart {100*(r['J']-r['LB'])/r['J']:.1f} % à {r.get('time_limit', 300):.0f} s"
            else:
                row[lab] = f"aucune solution, borne {100*r['LB']/ub[n]:.0f} %" if r.get('LB') and n in ub else 'aucune solution'
            if lab == 'B&B manuel':
                row['Noeuds B&B'] = r.get('nodes')
        tab.append(row)
    if B:
        out.append('### Tableau E8a. Branch-and-bound manuel, branch-and-cut de Gurobi et branch-and-price (12 Petit)\n')
        out.append('B&B manuel : 300 s, 1 thread. Gurobi : campagne E3 (900 s, 3 threads). Branch-and-price : 300 s, 3 threads.\n')
        out.append(md_table(pd.DataFrame(tab), 1))
    P2 = rows('E8', 'bp')
    if P2:
        names = panel('panel_small.txt')
        tab = []
        E6p = rows('E6', 'cp_cuts')
        for n in names:
            r = P2.get(n)
            if not r:
                continue
            u = ub.get(n)
            okb = lambda v: isinstance(v, (int, float)) and math.isfinite(v) and 0 < v <= 1.0001 * (u or 0)
            tab.append({'Instance': n, 'Statut B&P': r['status'],
                        'Borne racine (% meilleure)': 100 * r['root_lb'] / u if u and okb(r.get('root_lb')) else 'inutilisable',
                        'LP maître racine (%)': (100 * r['root_lp'] / u if r.get('root_lp') <= 1.0001 * u else 'avec artificielles') if r.get('root_lp') and u else float('nan'),
                        'Racine convergée': r.get('root_converged'),
                        'Borne finale (%)': 100 * r['LB'] / u if u and okb(r.get('LB')) else 'inutilisable',
                        'J (% meilleure)': 100 * r['J'] / u if r.get('J') and u else float('nan'),
                        'Noeuds': r.get('nodes'), 'Colonnes': r.get('columns'),
                        'Part du pricing (%)': 100 * r.get('time_pricing', 0) / max(1, r.get('time', 1)),
                        'Borne compact + coupes, 300 s (%)': 100 * E6p[n]['LB'] / u if n in E6p and isinstance(E6p[n].get('LB'), (int, float)) and u else float('nan')})
        out.append('\n### Tableau E8b. Branch-and-price sur le panel frontière (600 s, 3 threads)\n')
        out.append(md_table(pd.DataFrame(tab), 1))
    return '\n'.join(out)


# ------------------------------------------------------------------ E9, diagrammes incrémentaux, non résolues

def final_rows():
    R = rows('E9', 'final_PM')
    R.update(rows('E9', 'final_GT'))
    return R


def portfolio_rows(include_random=False):
    R = rows('E7', 'init')
    out = {}
    for n, r in R.items():
        best = None
        for a in (['random'] if include_random else ['voronoi', 'sweep', 'savings', 'mergetree', 'tomato']):
            d = r.get(a)
            if not d:
                continue
            key = (-d['coverage'], d['J'])
            if best is None or key < best[0]:
                best = (key, d)
        if best:
            d = best[1]
            out[n] = {'name': n, 'status': 'HEURISTIC', 'J': d['J'] if d['feasible'] else None, 'feasible': d['feasible'],
                      'coverage': d['coverage'], 'n_violations': d['violations']}
    return out


def e9(ub, lb):
    R = final_rows()
    if not R:
        return ''
    out = ['### Tableau E9. Algorithme final sur les 190 instances (Petit/Moyen : 900 s ; Grand/TrèsGrand : 300 s ; 4 threads + 1 fil LNS)\n']
    tab = []
    C3 = rows('E3', 'compact')
    for c in CLASSES:
        names = [n for n in USABLE if META[n]['cls'] == c]
        cnt = status_counts(R, names, ub)
        rs = [R[n] for n in names if n in R]
        gaps = [100 * (r['J'] - lb[r['name']]) / r['J'] for r in rs if r.get('J') and r.get('feasible') and r['name'] in lb]
        row = {'Classe': c, 'Instances': len(names)}
        for k in CATS:
            row[CAT_LABEL[k]] = cnt.get(k, 0)
        row['Écart certifié méd. (%)'] = np.median(gaps) if gaps else float('nan')
        row['Écart certifié max (%)'] = np.max(gaps) if gaps else float('nan')
        row['Temps méd. (s)'] = np.median([r['time'] for r in rs]) if rs else float('nan')
        tab.append(row)
    df = pd.DataFrame(tab)
    df = df[[c for c in df.columns if not (df[c].dtype != object and (df[c] == 0).all())]]
    out.append(md_table(df, 1))
    return '\n'.join(out)


def incremental(ub, lb):
    names = USABLE
    inf_rows = {n: {'name': n, 'status': 'INFEASIBLE'} for n in infeasible_set() if n in names}
    E2rows = dict(inf_rows)
    stages = [
        ('1. Voronoi libre + Steiner', rows('E1', 'voronoi_free')),
        ('2. Voronoi arrêté + Steiner', rows('E1', 'voronoi_stopped')),
        ('3. Heuristique aléatoire', portfolio_rows(True)),
        ('4. Meilleure de 5 heuristiques', portfolio_rows()),
        ('5. Tests de faisabilité N1-N5', E2rows),
        ('6. PLNE naïf (E3)', rows('E3', 'naive')),
        ('7. PLNE naïf + démarrage Voronoi', rows('E3', 'naive_ws')),
        ('8. PLNE compact (E3)', rows('E3', 'compact')),
        ('9. PLNE compact + démarrage Voronoi', rows('E3', 'compact_ws')),
        ('10. Algorithme final (E9)', final_rows()),
        ('11. E9 + attaque ciblée E10 (30 min)', e10_best_rows()),
    ]
    stacked_status(stages, names, ub, FIGURES / 'incremental_190.png',
                   'Progrès incrémental sur les 190 instances du dossier principal',
                   subtitle="Chaque barre = une technologie seule. PLNE : 900 s, arrêt après 5 échecs (le reste est « non tenté ») ; "
                            "final : 900 s (Petit, Moyen) / 300 s (Grand, TrèsGrand).")
    # panel frontière
    pn = panel('panel_small.txt')
    pstages = [('PLNE compact seul', rows('E6', 'cp_plain')), ('+ coupes faibles (avant)', rows('E6', 'cp_cuts')),
               ('+ coupes faibles + démarrage', rows('E6', 'cp_cuts_start')),
               ('+ coupes FORTES (avant + arrière)', rows('E6', 'cp_strong')),
               ('+ coupes fortes + démarrage + LNS', rows('E6', 'cp_strong_start_bl')),
               ('Décomposition (régions compactes)', rows('E5', 'dec_compact')),
               ('Décomposition + PLNE final', rows('E5', 'dec_compact_final')),
               ('Branch-and-price (600 s)', rows('E8', 'bp')), ('Algorithme final (E9)', final_rows()),
               ('Attaque ciblée E10 (30 min)', e10_best_rows())]
    pstages = [(l, r) for l, r in pstages if r]
    if pstages:
        fig, axes = plt.subplots(1, 2, figsize=(13, 0.5 * len(pstages) + 2), gridspec_kw={'width_ratios': [1.1, 1]})
        ax = axes[0]
        for i, (label, res) in enumerate(pstages):
            c = status_counts(res, pn, ub)
            left = 0
            for cat in CATS:
                v = c.get(cat, 0)
                if v:
                    ax.barh(i, v, left=left, color=CAT_COLOR[cat], edgecolor='white', linewidth=1.5, height=0.7,
                            hatch='//' if cat == 'NA' else None)
                    ax.text(left + v / 2, i, str(v), ha='center', va='center', fontsize=8,
                            color='white' if cat in ('OPT', 'INF', 'VIOL') else TXT)
                    left += v
        ax.set_yticks(range(len(pstages)))
        ax.set_yticklabels([l for l, _ in pstages])
        ax.invert_yaxis()
        ax.set_xlim(0, len(pn))
        ax.set_xlabel(f'Instances du panel (sur {len(pn)})')
        ax.set_title('(a) Statut', loc='left')
        ax = axes[1]
        for i, (label, res) in enumerate(pstages):
            gs = []
            for n in pn:
                r = res.get(n)
                if r and r.get('J') and r.get('feasible') and n in lb:
                    gs.append(100 * (r['J'] - lb[n]) / r['J'])
            ax.scatter(gs, [i] * len(gs), s=28, color=SERIES[0], alpha=0.75, edgecolor='white', linewidth=0.8, zorder=3)
            if gs:
                ax.plot([np.median(gs)] * 2, [i - 0.3, i + 0.3], color=TXT, linewidth=2, zorder=4)
        ax.set_yticks(range(len(pstages)))
        ax.set_yticklabels([])
        ax.invert_yaxis()
        ax.set_xlabel('Écart à la meilleure borne connue (%) ; trait = médiane')
        ax.set_title('(b) Qualité des solutions complètes', loc='left')
        ax.grid(axis='x'); ax.set_axisbelow(True)
        handles = [Patch(facecolor=CAT_COLOR[c], label=CAT_LABEL[c]) for c in CATS if c not in ('INF', 'VIOL')]
        fig.legend(handles=handles, ncol=6, loc='lower center', bbox_to_anchor=(0.5, -0.06), fontsize=8.5)
        fig.suptitle('Progrès incrémental sur le panel frontière (8 instances difficiles ; 300 s sauf mention)',
                     x=0.01, ha='left', fontweight='bold')
        fig.savefig(FIGURES / 'incremental_panel.png')
        plt.close(fig)
    return '![incrémental 190](figures/incremental_190.png)\n\n![incrémental panel](figures/incremental_panel.png)\n'


def unsolved(ub, lb):
    inf = infeasible_set()
    proven = set()
    for exp, tag, r in all_results():
        if r.get('status') == 'OPTIMAL':
            proven.add(r['name'])
    b = rows('E2', 'feasibility_b')
    R9 = final_rows()
    best_cov = defaultdict(float)
    for exp, tag, r in all_results():
        if tag == 'init':
            for a in ('voronoi', 'sweep', 'savings', 'mergetree', 'tomato', 'random'):
                if r.get(a):
                    best_cov[r['name']] = max(best_cov[r['name']], r[a]['coverage'])
        else:
            c = r.get('coverage', r.get('partial_coverage'))
            if c is not None and (r.get('n_violations', 0) or 0) == 0:
                best_cov[r['name']] = max(best_cov[r['name']], c)
    rowsu = []
    for n in USABLE:
        if n in inf or n in proven:
            continue
        m = META[n]
        u, l = ub.get(n), lb.get(n)
        rowsu.append({'Instance': n, 'Classe': m['cls'], 'Charges': m['n_loads'], 'Sources': m['n_sources'],
                      'Charges / source': m['n_loads'] / m['n_sources'], 'Saison': m['season'],
                      'Ratio N1b': b[n]['N1b']['ratio'] if n in b else float('nan'),
                      'Meilleure J': u if u else float('nan'), 'Meilleure borne': l if l is not None else float('nan'),
                      'Écart certifié (%)': 100 * (u - l) / u if u and l is not None else float('nan'),
                      'Couverture max sans violation (%)': 100 * best_cov.get(n, 0)})
    df = pd.DataFrame(rowsu)
    out = [f"### Instances non résolues : {len(df)} sur {len(USABLE) - sum(1 for n in inf if n in USABLE)} non prouvées infaisables\n"]
    if df.empty:
        return '\n'.join(out)
    g = df.groupby('Classe').agg(n=('Instance', 'size'), sol=('Meilleure J', lambda v: v.notna().sum()),
                                 gap_med=('Écart certifié (%)', 'median'), gap_max=('Écart certifié (%)', 'max'),
                                 cov=('Couverture max sans violation (%)', 'median')).reindex(CLASSES).dropna(how='all').reset_index()
    g.columns = ['Classe', 'Non résolues', 'Avec solution complète', 'Écart certifié méd. (%)', 'Écart certifié max (%)',
                 'Couverture max méd. sans solution complète (%)']
    out.append(md_table(g, 1))
    df.sort_values(['Classe', 'Charges'], inplace=True)
    df.to_csv(RESULTS.parent / 'instances_non_resolues.csv', index=False)
    # figure : écart certifié en fonction de la taille
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    ax = axes[0]
    for i, c in enumerate(CLASSES):
        d = df[(df.Classe == c) & df['Écart certifié (%)'].notna()]
        if len(d):
            ax.scatter(d['Charges'], d['Écart certifié (%)'], s=30, color=SERIES[i], label=c, edgecolor='white', linewidth=0.8)
    ax.set_xscale('log')
    ax.set_xlabel('Nombre de charges (log)')
    ax.set_ylabel('Écart certifié (%)')
    ax.set_title('(a) Instances avec solution complète mais sans preuve', loc='left')
    ax.legend(fontsize=8.5); ax.grid(True); ax.set_axisbelow(True)
    ax = axes[1]
    d = df[df['Meilleure J'].isna()]
    for i, c in enumerate(CLASSES):
        dd = d[d.Classe == c]
        if len(dd):
            ax.scatter(dd['Charges'], dd['Couverture max sans violation (%)'], s=30, color=SERIES[i], label=c,
                       edgecolor='white', linewidth=0.8)
    ax.set_xscale('log')
    ax.set_xlabel('Nombre de charges (log)')
    ax.set_ylabel('Meilleure couverture sans violation (%)')
    ax.set_title('(b) Instances sans aucune solution complète', loc='left')
    ax.legend(fontsize=8.5); ax.grid(True); ax.set_axisbelow(True)
    fig.savefig(FIGURES / 'non_resolues.png')
    plt.close(fig)
    out.append('\n![non résolues](figures/non_resolues.png)\n')
    # difficulté du compact (E3) selon les charges par source
    C = rows('E3', 'compact')
    if C:
        fig, ax = plt.subplots(figsize=(8, 4))
        for i, s_ in enumerate(sorted({META[n]['n_sources'] for n in C})):
            d = [(META[n]['n_loads'], C[n]['time']) for n in C if META[n]['n_sources'] == s_]
            ax.scatter([x for x, _ in d], [y for _, y in d], s=26, color=SERIES[i % 8], label=f'{s_} source(s)',
                       edgecolor='white', linewidth=0.8)
        ax.set_yscale('log')
        ax.axhline(900, color=TXT2, linestyle='--', linewidth=1)
        ax.text(ax.get_xlim()[0], 900, ' limite 900 s', va='bottom', fontsize=8, color=TXT2)
        ax.set_xlabel('Nombre de charges')
        ax.set_ylabel('Temps du PLNE compact (s, log)')
        ax.set_title('Difficulté du PLNE compact (E3) : peu de sources = grandes boules = dur', loc='left')
        ax.legend(fontsize=8, ncol=2); ax.grid(True); ax.set_axisbelow(True)
        fig.savefig(FIGURES / 'difficulte_compact.png')
        plt.close(fig)
        out.append('\n![difficulté](figures/difficulte_compact.png)\n')
    return '\n'.join(out)


# ------------------------------------------------------------------ E10

def e10_best_rows():
    """Résultat final par instance : E9, remplacé par E10 quand l'instance a été attaquée."""
    R = dict(final_rows())
    for n, r in rows('E10', 'attack').items():
        r2 = dict(r)
        if r2.get('status') == 'PARTIAL':
            r2['status'] = 'NO_SOLUTION'
            r2['coverage'] = r.get('partial_coverage')
        R[n] = r2
    return R


def e10(ub, lb):
    A = rows('E10', 'attack')
    if not A:
        return ''
    import attack
    out = ['### Tableau E10. Attaque ciblée des instances non résolues (30 min, 4 threads, 2 à 3 instances en parallèle)\n']
    tab = []
    for c in CLASSES:
        rs = [r for r in A.values() if r['cls'] == c]
        if not rs:
            continue
        before = [100 * r['diag']['start_gap'] for r in rs if r.get('diag', {}).get('start_gap') is not None]
        after = [100 * r['gap'] for r in rs if r.get('gap') is not None]
        tab.append({'Classe': c, 'Attaquées': len(rs), 'Optimum prouvé': sum(r['status'] == 'OPTIMAL' for r in rs),
                    'Solution sans preuve': sum(r['status'] == 'FEASIBLE' for r in rs),
                    'Sans solution complète': sum(r['status'] == 'PARTIAL' for r in rs),
                    'Solutions complètes nouvelles': sum(r['status'] in ('OPTIMAL', 'FEASIBLE') and r.get('diag', {}).get('start') == 'partial' for r in rs),
                    'Écart avant (méd., %)': np.median(before) if before else float('nan'),
                    'Écart après (méd., %)': np.median(after) if after else float('nan'),
                    'Temps des preuves (méd., min)': np.median([r['time'] / 60 for r in rs if r['status'] == 'OPTIMAL']) if any(r['status'] == 'OPTIMAL' for r in rs) else float('nan'),
                    'Arcs éliminés (méd., %)': np.median([100 * r.get('arcs_fixed', 0) / max(1, r.get('n_arcs', 1)) for r in rs])})
    out.append(md_table(pd.DataFrame(tab), 1))
    # fiches
    order = sorted(A.values(), key=lambda r: (CLASSES.index(r['cls']), r['n_loads'], r['name']))
    fiches = ['# Fiches des instances difficiles (expérience 10)', '',
              'Une fiche par instance attaquée : ce qui posait problème, ce qui a été fait, le temps et le résultat.',
              'Toutes les longueurs J ont été acceptées par `verify.py`. Les étapes sont décrites dans [RAPPORT.md](RAPPORT.md) § 12.', '']
    for r in order:
        try:
            fiches.append(attack.fiche(r))
        except Exception as ex:
            fiches.append(f"### {r['name']}\n\n(fiche indisponible : {ex!r})\n")
    (RESULTS.parent / 'FICHES_E10.md').write_text('\n'.join(fiches), encoding='utf-8')
    out.append('\nFiches détaillées de chaque instance : [FICHES_E10.md](FICHES_E10.md).\n')
    # tableau compact par instance
    out.append("\n### Tableau E10b. Résultat de l'attaque, instance par instance\n")
    tab = []
    for r in order:
        d = r.get('diag', {})
        tab.append({'Instance': r['name'], 'Blocage': (d.get('problem') or '').split(' ;')[0].split(' :')[0],
                    'Avant': (f"{100 * d['start_gap']:.2f} %" if d.get('start_gap') is not None else
                              f"couv. {100 * (d.get('start_coverage') or 0):.1f} %"),
                    'Après': ('optimal' if r['status'] == 'OPTIMAL' else
                              (f"{100 * r['gap']:.2f} %" if r.get('gap') is not None else
                               f"couv. {100 * (r.get('partial_coverage') or 0):.1f} %")),
                    'J final': r.get('J') if r.get('J') else float('nan'), 'Temps (min)': r['time'] / 60,
                    'Preuve': r.get('proof', '')})
    out.append(md_table(pd.DataFrame(tab), 2))
    return '\n'.join(out)

if __name__ == '__main__':
    ub, lb = best_known()
    LB_BEST.update(lb)
    print(len(ub), 'instances avec une solution validée ;', len(lb), 'avec une borne')
    parts = {}
    for key, f in (('E1', lambda: e1(ub)), ('E2', e2), ('E3', lambda: e3(ub)), ('E4', lambda: e4(ub)),
                   ('E5', lambda: e5(ub, lb)), ('E6', lambda: e6(ub, lb)), ('E7', lambda: e7(ub, lb)),
                   ('E8', lambda: e8(ub, lb)), ('E9', lambda: e9(ub, lb)), ('E10', lambda: e10(ub, lb)),
                   ('INC', lambda: incremental(ub, lb)),
                   ('NONRES', lambda: unsolved(ub, lb))):
        try:
            parts[key] = f()
        except Exception as ex:
            import traceback
            parts[key] = f"(erreur d'analyse : {ex!r})"
            traceback.print_exc()
    (RESULTS.parent / 'resultats_auto.md').write_text('\n\n'.join(parts.values()), encoding='utf-8')
    # rapport : gabarit + tableaux (les images sont placées dans le gabarit)
    tpl = (RESULTS.parent / 'RAPPORT_template.md').read_text(encoding='utf-8')
    inf = infeasible_set()
    tpl = tpl.replace('{{N_FEAS}}', str(sum(1 for n in ub if n in USABLE and n not in inf)))
    for key, txt in parts.items():
        txt = '\n'.join(l for l in txt.splitlines() if not l.startswith('!['))
        tpl = tpl.replace('{{' + key + '}}', txt.strip())
    (RESULTS.parent / 'RAPPORT.md').write_text(tpl, encoding='utf-8')
    print('ok')
