"""
Outils communs à toutes les expériences v2.

- Instance : chargement (via src.instances.load_instance, puis cache pickle),
  sources R, charges T (Conso + Prod), transits W, demandes signées D
  (Prod < 0 en été), limites par source (C, P, L, n).
- certify : appelle verify.check_solution, seul juge de la faisabilité.
- coverage : part des charges couvertes par une solution partielle.
- JsonlWriter / read_jsonl : résultats ligne par ligne (reprise possible).
- keep_awake : empêche la mise en veille de Windows pendant une campagne.

Conventions : une solution est {source: [(u, v), ...]} (format de verify.py).
"""
import json
import math
import os
import pickle
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import networkx as nx
import numpy as np

V2 = Path(__file__).resolve().parent.parent          # .../experiments v2
BASE = V2.parent                                      # .../projetX/projetX
DATA = BASE / "data" / "verified_instances"
CACHE = V2 / "cache"
RESULTS = V2 / "results"
FIGURES = V2 / "figures"
for p in (str(BASE), str(V2 / "code")):
    if p not in sys.path:
        sys.path.insert(0, p)

LOAD_LABELS = ('Conso', 'Prod')
CLASSES = ('Petit', 'Moyen', 'Grand', 'TrèsGrand')
TOL = 1e-6


@dataclass
class Instance:
    name: str
    path: str
    infeasible_folder: bool        # True si le fichier est dans unfeasible/
    G: nx.Graph                    # graphe de verify.py ('weight', 'label', 'conso_ete')
    nodes_df: object               # DataFrame des limites (pour verify.source_param)
    R: list = field(default_factory=list)
    T: list = field(default_factory=list)
    W: list = field(default_factory=list)
    D: dict = field(default_factory=dict)      # demande signée des charges
    lim: dict = field(default_factory=dict)    # {s: {C, P, L, n}}

    # ---- descripteurs
    @property
    def cls(self):
        return self.name.split('_')[0]

    @property
    def season(self):
        return self.name.split('_')[-1]

    @property
    def n_sources(self):
        return len(self.R)

    @property
    def n_loads(self):
        return len(self.T)

    @property
    def n_nodes(self):
        return self.G.number_of_nodes()

    @property
    def n_edges(self):
        return self.G.number_of_edges()

    def size_key(self):
        return (CLASSES.index(self.cls), self.n_loads, self.n_nodes, self.name)

    def graph_for_verify(self):
        return SimpleNamespace(G=self.G, nodes=self.nodes_df)

    def w(self, u, v):
        return self.G[u][v]['weight']


def _build(path: Path) -> Instance:
    from src.instances import load_instance
    from verify import source_limits
    import logging
    logging.disable(logging.INFO)
    g = load_instance(path)
    G = g.G
    cols = [c for c in ('p_max_depart', 'l_max_depart', 'n_departs_max') if c in g.nodes.columns]
    df = g.nodes[cols].copy()
    R = sorted(n for n, l in G.nodes('label') if l == 'Source')
    T = sorted(n for n, l in G.nodes('label') if l in LOAD_LABELS)
    W = sorted(n for n, l in G.nodes('label') if l not in LOAD_LABELS and l != 'Source')
    D = {t: float(G.nodes[t]['conso_ete']) for t in T}
    lim = {}
    shim = SimpleNamespace(G=G, nodes=df)
    for s in R:
        l = source_limits(shim, s)
        lim[s] = {'C': l['capacity'], 'P': l['p_max_depart'], 'L': l['l_max_depart'],
                  'n': int(l['n_departs_max']) if l['n_departs_max'] < float('inf') else 10 ** 6}
    return Instance(name=path.stem, path=str(path), infeasible_folder=path.parent.name == 'unfeasible',
                    G=G, nodes_df=df, R=R, T=T, W=W, D=D, lim=lim)


def cache_path(name: str) -> Path:
    return CACHE / f"{name}.pkl"


def load(name_or_path) -> Instance:
    """Instance par nom (cherché dans verified_instances puis unfeasible/) ou par chemin."""
    p = Path(name_or_path)
    name = p.stem if str(name_or_path).endswith('.json') else p.name
    cp = cache_path(name)
    if cp.exists():
        with open(cp, 'rb') as f:
            return Instance(**pickle.load(f))
    if not p.exists():
        cand = DATA / f"{name}.json"
        p = cand if cand.exists() else DATA / "unfeasible" / f"{name}.json"
    inst = _build(p)
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(cp, 'wb') as f:
        pickle.dump(dict(inst.__dict__), f)
    return inst


def instance_files(include_infeasible: bool = False) -> list:
    files = [f for f in DATA.glob("*.json") if f.stem.split('_')[0] in CLASSES]
    if include_infeasible:
        files += [f for f in (DATA / "unfeasible").glob("*.json") if f.stem.split('_')[0] in CLASSES]
    return files


def instance_table() -> list:
    """Liste triée (classe, nb charges, nb noeuds) de dicts {name, cls, n_loads, ...} depuis cache/index.json."""
    with open(CACHE / "index.json", encoding='utf-8') as f:
        rows = json.load(f)
    return sorted(rows, key=lambda r: (CLASSES.index(r['cls']), r['n_loads'], r['n_nodes'], r['name']))


def instance_names(include_infeasible=False, classes=CLASSES, max_loads=None) -> list:
    rows = instance_table()
    return [r['name'] for r in rows if (include_infeasible or not r['infeasible_folder'])
            and r['cls'] in classes and (max_loads is None or r['n_loads'] <= max_loads)]


# ------------------------------------------------------------------ certification

def certify(inst: Instance, trees: dict) -> dict:
    """Certificat de verify.py, résumé : feasible, J, violations, uncovered, coverage."""
    from verify import check_solution
    trees = {s: [tuple(e) for e in edges] for s, edges in trees.items()}
    for s in inst.R:
        trees.setdefault(s, [])
    cert = check_solution(inst.graph_for_verify(), trees)
    n_viol = sum(v[0] for v in cert['violations'].values())
    unc = len(cert['uncovered'])
    struct = [e for e in cert['errors'] if 'charges reliées à aucune source' not in e]
    return {'feasible': bool(cert['feasible']), 'J': float(cert['J']), 'n_violations': int(n_viol),
            'violations': {k: v[0] for k, v in cert['violations'].items()},
            'n_struct_errors': len(struct), 'n_uncovered': unc,
            'coverage': 1.0 - unc / max(1, inst.n_loads), 'excess': float(cert['excess'])}


def trees_from_arcs(inst: Instance, arcs) -> dict:
    """{source: arêtes} à partir d'arcs orientés (i, j) d'une forêt enracinée aux sources."""
    children = {}
    for i, j in arcs:
        children.setdefault(i, []).append(j)
    trees = {s: [] for s in inst.R}
    for s in inst.R:
        stack = [s]
        seen = {s}
        while stack:
            u = stack.pop()
            for v in children.get(u, []):
                if v in seen:
                    continue
                seen.add(v)
                trees[s].append((u, v))
                stack.append(v)
    return trees


def oriented_arcs(inst: Instance, trees: dict) -> list:
    """Arcs (parent, enfant) des arbres orientés depuis leur source."""
    arcs = []
    for s, edges in trees.items():
        T = nx.Graph()
        T.add_node(s)
        T.add_edges_from(edges)
        for u, v in nx.bfs_edges(T, s):
            arcs.append((u, v))
    return arcs


# ------------------------------------------------------------------ distances

def source_distances(inst: Instance, cutoff=None) -> dict:
    """{s: {v: distance de s à v}} en évitant les autres sources (un départ ne traverse pas une source)."""
    out = {}
    for s in inst.R:
        H = inst.G.subgraph([v for v in inst.G if v == s or v not in set(inst.R)])
        out[s] = nx.single_source_dijkstra_path_length(H, s, cutoff=cutoff, weight='weight')
    return out


# ------------------------------------------------------------------ résultats

class JsonlWriter:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, row: dict):
        with open(self.path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False, default=_json_default) + "\n")


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (set, tuple)):
        return list(o)
    return str(o)


def read_jsonl(path) -> list:
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass                      # ligne tronquée (coupure de courant) : ignorée
    return rows


def save_solution(method: str, name: str, trees: dict):
    d = RESULTS / "solutions" / method
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{name}.json", 'w', encoding='utf-8') as f:
        json.dump({str(s): [list(e) for e in edges] for s, edges in trees.items()}, f)


def load_solution(method: str, name: str):
    p = RESULTS / "solutions" / method / f"{name}.json"
    if not p.exists():
        return None
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    return {int(s): [tuple(e) for e in edges] for s, edges in d.items()}


def keep_awake(on: bool = True):
    """Empêche la veille (Windows) pendant les campagnes. Sous « Modern Standby », la veille
    suit l'extinction de l'écran : il faut aussi ES_DISPLAY_REQUIRED. La demande est propre
    au processus et disparaît avec lui (aucun réglage système modifié)."""
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ((ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED) if on else 0))
    except Exception:
        pass


def power_status():
    """(secteur branché ?, pourcentage de batterie) via GetSystemPowerStatus."""
    try:
        import ctypes

        class SPS(ctypes.Structure):
            _fields_ = [('ACLineStatus', ctypes.c_ubyte), ('BatteryFlag', ctypes.c_ubyte),
                        ('BatteryLifePercent', ctypes.c_ubyte), ('SystemStatusFlag', ctypes.c_ubyte),
                        ('BatteryLifeTime', ctypes.c_ulong), ('BatteryFullLifeTime', ctypes.c_ulong)]
        s = SPS()
        ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s))
        return s.ACLineStatus == 1, s.BatteryLifePercent
    except Exception:
        return True, 100


def gurobi_env(threads: int = 1, output: bool = False):
    import gurobipy as gp
    env = gp.Env(empty=True)
    env.setParam('OutputFlag', 1 if output else 0)
    env.setParam('Threads', threads)
    env.start()
    return env


class Timer:
    def __init__(self):
        self.t0 = time.perf_counter()

    def __call__(self):
        return time.perf_counter() - self.t0


# ------------------------------------------------------------------ construction du cache

def _index_row(path):
    inst = load(path)
    return {'name': inst.name, 'cls': inst.cls, 'season': inst.season, 'n_sources': inst.n_sources,
            'n_loads': inst.n_loads, 'n_nodes': inst.n_nodes, 'n_edges': inst.n_edges,
            'infeasible_folder': inst.infeasible_folder,
            'conso': sum(d for d in inst.D.values() if d > 0), 'prod': -sum(d for d in inst.D.values() if d < 0),
            'zero_loads': sum(1 for d in inst.D.values() if d == 0)}


if __name__ == "__main__":
    from multiprocessing import Pool
    files = instance_files(include_infeasible=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    with Pool(14) as pool:
        rows = pool.map(_index_row, files, chunksize=1)
    with open(CACHE / "index.json", 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=0)
    print(len(rows), "instances en cache")
