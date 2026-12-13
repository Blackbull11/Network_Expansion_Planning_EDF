"""
Traces pas à pas des algorithmes, pour la démo du tableau de bord.

Les algorithmes ne sont PAS modifiés : pendant une exécution, le gestionnaire de
contexte `hooks` enveloppe quelques points d'entrée et émet des événements
(dicts) vers une fonction `emit` :

  heuristiques (initial.py, voronoi_steiner.py)
    cl     groupes de charges formés (« cluster first ») : [[source, [charges]], ...]
    phase  route / repair / greedy / grow
    ins    une charge (et le chemin qui la relie) rejoint un départ : arêtes ajoutées,
           charges couvertes, longueur cumulée J
    cells  cellules de Voronoi (source et distance de chaque noeud), Voronoi libre
    grow   croissance par distance croissante (Voronoi), par tranches
  PLNE compact (milp_compact.py, pipeline.py, cuts.py, lns.py)
    screen tests de dépistage N1b / N2 de l'algorithme final
    init   solution de départ (meilleure des heuristiques)
    reduce graphe réduit (noeuds, arêtes, arcs)
    lp     borne du LP racine après chaque tour de coupes
    sol    nouvelle solution entière de Gurobi (callback MIPSOL), avec le réseau ;
           src = start (solution de départ), lns (injectée par le LNS) ou milp
    bnd    meilleure valeur et borne de Gurobi (callback MIP, toutes les 0,5 s)
    lns    amélioration trouvée par le LNS (réparation ou boucle parallèle)
  fin
    end    certificat de verify.py (seul juge) : statut, J, borne, écart, départs

Les réseaux sont des indices d'arêtes (ordre de inst.G.edges), transmis en
différence avec le réseau précédent : « a » arêtes ajoutées, « r » retirées.
Le temps « t » est compté depuis le début de la méthode.
"""
import math
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                # racine du dépôt (paquet nep/)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import networkx as nx  # noqa: E402

from nep.common import certify  # noqa: E402

HEURISTICS = ('voronoi_free', 'random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato')
MILPS = ('naive', 'compact', 'compact_ws', 'final')
LABELS = {
    'voronoi_free': 'Voronoi libre + Steiner (E1)',
    'random': 'Aléatoire (E7)',
    'voronoi': 'Voronoi arrêté + réparation (E7)',
    'sweep': 'Balayage angulaire (E7)',
    'savings': 'Économies de Clarke-Wright (E7)',
    'mergetree': 'Arbre de fusion H0, TDA (E7)',
    'tomato': 'ToMATo, TDA (E7)',
    'naive': 'PLNE naïf (E3)',
    'compact': 'PLNE compact (E3)',
    'compact_ws': 'PLNE compact + départ Voronoi (E3)',
    'final': 'Algorithme final (E9)',
}


def _clean(v):
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 4)
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        if v and isinstance(v[0], int) and not isinstance(v[0], bool):
            return list(v)
        return [_clean(x) for x in v]
    if hasattr(v, 'item'):                       # scalaires numpy
        return _clean(v.item())
    return v


def geometry(inst):
    """Géométrie compacte d'une instance : positions, types, demandes, arêtes (indices) et longueurs."""
    G = inst.G
    nodes = list(G)
    idx = {v: i for i, v in enumerate(nodes)}
    lab = {'Source': 'S', 'Conso': 'C', 'Prod': 'P'}
    kind = ''.join(lab.get(G.nodes[v]['label'], 'T') for v in nodes)
    pos = [[round(float(G.nodes[v]['pos'][0]), 3), round(float(G.nodes[v]['pos'][1]), 3)] for v in nodes]
    edges, w, eid = [], [], {}
    for k, (u, v, d) in enumerate(G.edges(data=True)):
        edges.append([idx[u], idx[v]])
        w.append(round(float(d['weight']), 3))
        eid[(u, v)] = k
        eid[(v, u)] = k
    dem = [round(float(inst.D.get(v, 0.0)), 4) for v in nodes]
    lim = [[idx[s], inst.lim[s]['L'], inst.lim[s]['P'], inst.lim[s]['C'], min(inst.lim[s]['n'], 99)] for s in inst.R]
    geo = {'name': inst.name, 'cls': inst.cls, 'season': inst.season, 'density': inst.name.split('_')[3],
           'n_loads': inst.n_loads, 'n_sources': inst.n_sources, 'n_nodes': inst.n_nodes, 'n_edges': inst.n_edges,
           'pos': pos, 'kind': kind, 'dem': dem, 'edges': edges, 'w': w, 'lim': _clean(lim)}
    return geo, idx, eid


def feeders_info(inst, idx, eid, trees):
    """Départs d'une solution (arêtes, longueur, puissance, validité selon verify.py) et charges non couvertes."""
    from nep.verify import check_solution
    trees = {s: [tuple(e) for e in trees.get(s, [])] for s in inst.R}
    cert = check_solution(inst.graph_for_verify(), trees)
    out = []
    for s, edges_s in trees.items():
        if not edges_s or s not in cert['sources']:
            continue
        T = nx.Graph()
        T.add_edges_from(edges_s)
        if s not in T:
            continue
        T2 = T.copy()
        T2.remove_node(s)
        info = {d['head']: d for d in cert['sources'][s]['departs']}
        for h in T[s]:
            comp = nx.node_connected_component(T2, h)
            sub = T.subgraph(comp | {s})
            d = info.get(h, {})
            out.append({'s': idx[s], 'e': sorted(eid[e] for e in sub.edges if e in eid),
                        'ok': bool(d.get('L_ok', True) and d.get('P_ok', True)),
                        'L': round(float(d.get('length', 0.0)), 3), 'P': round(float(d.get('power', 0.0)), 3)})
    covered = {v for e in trees.values() for ed in e for v in ed}
    unc = [idx[t] for t in inst.T if t not in covered]
    return out, unc


class Tracer:
    def __init__(self, inst, emit):
        self.inst = inst
        self._emit = emit
        self.lock = threading.RLock()
        self.geo, self.idx, self.eid = geometry(inst)
        self.begin(None)

    # ---------------------------------------------------------------- état par méthode
    def begin(self, method):
        self.method = method
        self.t0 = time.perf_counter()
        self.net = set()
        self.quiet = 0
        self.phase = None
        self.J = 0.0
        self.main_red = None
        self.lns_J = []
        self.start_J = None
        self.n_sol = 0
        self.last_bnd = -1.0
        self.bb = False
        self.warned = False
        if method is not None:
            self.emit('begin', label=LABELS.get(method, method))

    def now(self):
        return round(time.perf_counter() - self.t0, 3)

    def emit(self, k, t=None, **kw):
        ev = {'k': k, 'm': self.method, 't': self.now() if t is None else round(t, 3)}
        ev.update(kw)
        with self.lock:
            self._emit(_clean(ev))

    def ids(self, edges):
        out = set()
        for e in edges:
            k = self.eid.get((e[0], e[1]))
            if k is not None:
                out.add(k)
        return out

    def net_event(self, k, trees, **kw):
        edges = [e for es in trees.values() for e in es] if isinstance(trees, dict) else list(trees)
        new = self.ids(edges)
        with self.lock:
            add, rem = sorted(new - self.net), sorted(self.net - new)
            self.net = new
            self.emit(k, a=add, r=rem, **kw)

    def add_edges(self, k, edges, **kw):
        new = self.ids(edges)
        with self.lock:
            add = sorted(new - self.net)
            self.net |= new
            self.emit(k, a=add, **kw)

    # ---------------------------------------------------------------- Voronoi : croissance par distance
    def growth(self, trees, frames=36):
        """Arêtes des arbres par distance croissante à leur source (ordre de croissance de Dijkstra)."""
        items = []
        for s, edges in trees.items():
            if not edges:
                continue
            T = nx.Graph()
            T.add_edges_from(edges)
            if s not in T:
                continue
            dist = {s: 0.0}
            for u, v in nx.bfs_edges(T, s):
                dist[v] = dist[u] + self.inst.w(u, v)
                items.append((dist[v], (u, v), v))
        items.sort(key=lambda x: x[0])
        if not items:
            return
        self.phase = 'grow'
        self.emit('phase', name='grow')
        dmax = items[-1][0] or 1.0
        loads = set(self.inst.T)
        i = 0
        for f in range(1, frames + 1):
            thr = dmax * f / frames
            chunk = []
            while i < len(items) and items[i][0] <= thr + 1e-9:
                chunk.append(items[i])
                i += 1
            if not chunk:
                continue
            self.J += sum(self.inst.w(*e) for _, e, _ in chunk)
            self.add_edges('grow', [e for _, e, _ in chunk], d=thr,
                           c=[self.idx[v] for _, _, v in chunk if v in loads], J=self.J)

    # ---------------------------------------------------------------- callbacks Gurobi
    def on_cb(self, model, where):
        from gurobipy import GRB
        from nep.models import milp_compact
        try:
            info = model._tr
        except Exception:
            return
        if info is None or info[0] is not self.main_red:
            return
        if not self.bb:
            self.bb = True
            self.emit('phase', name='bb')
        if where == GRB.Callback.MIPSOL:
            obj = model.cbGet(GRB.Callback.MIPSOL_OBJ)
            bnd = model.cbGet(GRB.Callback.MIPSOL_OBJBND)
            vals = model.cbGetSolution(info[1])
            used = [k for k, v in enumerate(vals) if v > 0.5]
            trees = milp_compact.arcs_to_trees(self.main_red, used)
            src = 'milp'
            if self.n_sol == 0 and self.start_J is not None and abs(obj - self.start_J) < 1e-3:
                src = 'start'
            elif any(abs(obj - J) < 1e-3 for J in self.lns_J[-30:]):
                src = 'lns'
            self.n_sol += 1
            self.net_event('sol', trees, J=obj, lb=bnd if bnd > -1e99 else None, src=src)
        elif where == GRB.Callback.MIP:
            now = time.perf_counter()
            if now - self.last_bnd < 0.5:
                return
            self.last_bnd = now
            ub = model.cbGet(GRB.Callback.MIP_OBJBST)
            lb = model.cbGet(GRB.Callback.MIP_OBJBND)
            n = model.cbGet(GRB.Callback.MIP_NODCNT)
            self.emit('bnd', ub=ub if ub < 1e99 else None, lb=lb if lb > -1e99 else None, n=int(n))


_ACTIVE = None


@contextmanager
def hooks(tr: Tracer):
    """Enveloppe les points d'entrée des algorithmes le temps d'une exécution (rien n'est modifié sur disque)."""
    global _ACTIVE
    from nep.heuristics import initial, lns, voronoi_steiner
    from nep.models import milp_compact, cuts
    from nep import methods, pipeline, feasibility
    saved = []

    def patch(obj, name, new):
        saved.append((obj, name, getattr(obj, name)))
        setattr(obj, name, new)

    # ---- heuristiques constructives
    o_insert = initial.Builder.insert

    def insert(b, opt):
        d, fid, path, absorbed = opt[0], opt[1], opt[2], list(opt[3])
        r = o_insert(b, opt)
        if not tr.quiet and b.inst is tr.inst:
            tr.J += d
            tr.add_edges('ins', list(zip(path, path[1:])), ph=tr.phase or 'route', f=int(r),
                         s=tr.idx[b.feeders[r]['s']], c=[tr.idx[x] for x in absorbed], J=tr.J,
                         new=isinstance(fid, tuple))
        return r
    patch(initial.Builder, 'insert', insert)

    o_repair = initial.Builder.repair

    def repair(b, loads=None):
        prev = tr.phase
        if not tr.quiet and b.inst is tr.inst:
            tr.phase = 'repair'
            tr.emit('phase', name='repair', cov=b.coverage())
        try:
            return o_repair(b, loads)
        finally:
            tr.phase = prev
    patch(initial.Builder, 'repair', repair)

    o_rc = initial.route_clusters

    def route_clusters(inst, clusters, met=None, repair=True):
        if not tr.quiet and inst is tr.inst:
            tr.emit('cl', g=[[tr.idx[s], [tr.idx[t] for t in grp]] for s, grp in clusters])
            tr.phase = 'route'
            tr.emit('phase', name='route')
        return o_rc(inst, clusters, met, repair)
    patch(initial, 'route_clusters', route_clusters)

    o_vs = voronoi_steiner.voronoi_stopped

    def voronoi_stopped(inst, mode='stop'):
        trees = o_vs(inst, mode)
        if not tr.quiet and inst is tr.inst:
            tr.growth(trees)
        return trees
    patch(voronoi_steiner, 'voronoi_stopped', voronoi_stopped)

    # ---- PLNE compact
    o_red = milp_compact.reduce_instance

    def reduce_instance(inst, *a, **k):
        red = o_red(inst, *a, **k)
        if inst is tr.inst:
            tr.main_red = red
            st = red.stats
            tr.emit('reduce', nodes0=st['nodes0'], edges0=st['edges0'], nodes=st['nodes'], edges=st['edges'],
                    arcs=st['arcs'], dt=st['time_reduce'])
        return red
    patch(milp_compact, 'reduce_instance', reduce_instance)

    o_build = milp_compact.build

    def build(red, *a, **k):
        out = o_build(red, *a, **k)
        if red is tr.main_red:
            try:
                out[0]._tr = (red, out[1].tolist())
            except Exception:
                pass
        return out
    patch(milp_compact, 'build', build)

    O_Rec = milp_compact.Recorder

    class Rec(O_Rec):
        def __call__(self, model, where):
            O_Rec.__call__(self, model, where)
            try:
                tr.on_cb(model, where)
            except Exception as e:                       # la démo ne doit jamais casser la résolution
                if not tr.warned:
                    tr.warned = True
                    tr.emit('warn', msg=repr(e))
    patch(milp_compact, 'Recorder', Rec)

    o_root = cuts.root_lp

    def root_lp(red, *a, **k):
        if red is not tr.main_red:
            return o_root(red, *a, **k)
        tr.emit('phase', name='cuts')
        t_start = tr.now()
        out = o_root(red, *a, **k)
        for h in out[0]:
            tr.emit('lp', t=t_start + h[0], lb=h[1], cuts=h[2])
        return out
    patch(cuts, 'root_lp', root_lp)

    o_step = lns.LNS.step

    def step(L):
        ok = o_step(L)
        if ok and L.inst is tr.inst:
            tr.lns_J.append(L.J)
            tr.net_event('lns', L.trees, J=L.J, unc=len(L.unc))
        return ok
    patch(lns.LNS, 'step', step)

    o_run = lns.LNS.run

    def run(L, *a, **k):
        if L.inst is tr.inst:
            tr.emit('phase', name='repair_lns', unc=len(L.unc))
        return o_run(L, *a, **k)
    patch(lns.LNS, 'run', run)

    o_bi = methods._best_init

    def _best_init(inst, *a, **k):
        if inst is not tr.inst:
            return o_bi(inst, *a, **k)
        tr.emit('phase', name='init')
        tr.quiet += 1
        try:
            algo, trees, c = o_bi(inst, *a, **k)
        finally:
            tr.quiet -= 1
        tr.start_J = c['J'] if c['feasible'] else None
        tr.net_event('init', trees, algo=algo, J=c['J'], cov=c['coverage'], feasible=c['feasible'])
        return algo, trees, c
    patch(methods, '_best_init', _best_init)

    o_cp = pipeline.compact_plus

    def compact_plus(inst, *a, **k):
        if inst is tr.inst:
            tr.emit('phase', name='milp')
        return o_cp(inst, *a, **k)
    patch(pipeline, 'compact_plus', compact_plus)

    for nm in ('level1b', 'level2'):
        o = getattr(feasibility, nm)

        def wrapped(inst, *a, _o=o, _nm=nm, **k):
            r = _o(inst, *a, **k)
            if inst is tr.inst:
                tr.emit('screen', test={'level1b': 'N1b', 'level2': 'N2'}[_nm], ok=bool(r['ok']),
                        ratio=r.get('ratio'), far=len(r.get('far', [])))
            return r
        patch(feasibility, nm, wrapped)

    _ACTIVE = tr
    try:
        yield tr
    finally:
        for obj, name, old in reversed(saved):
            setattr(obj, name, old)
        _ACTIVE = None


# ------------------------------------------------------------------ exécution d'une méthode

def _heuristic(tr, method, met=None):
    from nep.heuristics import initial
    from nep.heuristics.voronoi_steiner import voronoi_free
    inst = tr.inst
    if method == 'voronoi_free':
        dist, paths = nx.multi_source_dijkstra(inst.G, set(inst.R), weight='weight')
        owner = [None] * len(tr.idx)
        dd = [None] * len(tr.idx)
        for v, p in paths.items():
            owner[tr.idx[v]] = tr.idx[p[0]]
            dd[tr.idx[v]] = round(dist[v], 2)
        tr.emit('cells', src=owner, d=dd)
        t = time.perf_counter()
        trees = voronoi_free(inst)
        dt = time.perf_counter() - t
        tr.growth(trees)
        return {'trees': trees, 'time': dt}
    t = time.perf_counter()
    t_met = 0.0
    if method in ('sweep', 'savings', 'mergetree', 'tomato') and met is None:
        met = initial.Metric(inst)
        t_met = time.perf_counter() - t
    if method == 'random':
        tr.phase = 'greedy'
        tr.emit('phase', name='greedy')
    b = initial.ALGOS[method](inst, met=met, seed=0)
    return {'trees': b.trees(), 'time': time.perf_counter() - t + (t_met if met is not None else 0.0)}


def run_method(tr: Tracer, method: str, time_limit: float = 60.0, threads: int = 2) -> dict:
    """Exécute une méthode avec les traces ; renvoie le résultat de la méthode (dict)."""
    from nep.models import milp_compact
    from nep import pipeline, methods
    inst = tr.inst
    tr.begin(method)
    t0 = time.perf_counter()
    with hooks(tr):
        if method in HEURISTICS:
            r = _heuristic(tr, method)
            r['status'] = 'HEURISTIC'
        elif method == 'compact':
            r = milp_compact.solve(inst, time_limit=time_limit, threads=threads, start=None, partial=True)
        elif method == 'compact_ws':
            from nep.heuristics.voronoi_steiner import voronoi_stopped
            tr.quiet += 1
            st = voronoi_stopped(inst)
            tr.quiet -= 1
            c = certify(inst, st)
            tr.net_event('init', st, algo='voronoi_stopped', J=c['J'], cov=c['coverage'], feasible=c['feasible'])
            tr.start_J = c['J'] if c['feasible'] else None
            r = milp_compact.solve(inst, time_limit=time_limit - (time.perf_counter() - t0), threads=threads,
                                   start=st, partial=True)
        elif method == 'naive':
            r = methods.REGISTRY['naive'](inst, {'time_limit': time_limit, 'threads': threads})
            # le PLNE naïf n'a pas de point d'accroche : sa trajectoire est rejouée à la fin
            for t, obj, bnd in r.get('traj', []):
                tr.emit('sol', t=t, J=obj, lb=bnd if bnd is not None and bnd > -1e99 else None, src='milp', a=[], r=[])
        elif method == 'final':
            r = pipeline.final_algorithm(inst, time_limit=time_limit, threads=threads)
        else:
            raise ValueError(f'méthode inconnue : {method}')
    r['time'] = r.get('time', time.perf_counter() - t0)
    trees = r.get('trees') or {}
    cert = certify(inst, trees) if trees else None
    feeders, unc = feeders_info(inst, tr.idx, tr.eid, trees) if trees else ([], [tr.idx[t] for t in inst.T])
    tr.net_event('end', trees, status=r.get('status'), J=cert['J'] if cert else None, LB=r.get('LB'),
                 gap=r.get('gap'), time=r['time'], cov=cert['coverage'] if cert else 0.0,
                 feasible=bool(cert and cert['feasible']), viol=cert['n_violations'] if cert else None,
                 feeders=feeders, unc=unc, proof=r.get('proof'), init_algo=r.get('init_algo'),
                 nodes=r.get('nodes'), lns_improved=r.get('lns_improved'), injected=r.get('injected'))
    return r
