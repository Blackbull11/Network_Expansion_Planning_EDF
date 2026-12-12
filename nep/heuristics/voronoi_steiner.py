"""
Expérience 1 : Voronoi + Steiner.

(a) voronoi_free     : cellules de Voronoi des sources (Dijkstra multi-sources sur
                       les longueurs), SANS tenir compte des contraintes, puis un
                       arbre de Steiner par cellule. On compte les contraintes
                       violées (verify.py).
(b) voronoi_stopped  : croissance simultanée de type Voronoi, mais départ par
                       départ : chaque départ (sous-arbre accroché à un voisin h
                       de la source) grandit par ordre de distance et S'ARRÊTE
                       dès que la charge suivante lui ferait violer une
                       contrainte (longueur 50 km, puissance 8 MW, capacité de la
                       source 70 MW, 8 départs). Puis un arbre de Steiner par
                       départ, dans sa cellule. Résultat : une solution PARTIELLE
                       sans violation ; on mesure le pourcentage de charges
                       couvertes.

Les deux renvoient {source: arêtes} au format de verify.py.
"""
import heapq
import itertools

import networkx as nx
from networkx.algorithms.approximation import steiner_tree

from nep.common import Instance

TOL = 1e-9


def prune_leaves(edges, keep):
    """Retire itérativement les feuilles qui ne sont pas dans `keep` (transits inutiles)."""
    T = nx.Graph()
    T.add_edges_from(edges)
    changed = True
    while changed:
        changed = False
        for v in [v for v in T if T.degree(v) <= 1 and v not in keep]:
            T.remove_node(v)
            changed = True
    return list(T.edges())


def steiner_edges(H: nx.Graph, terminals) -> list:
    """Arbre de Steiner approché (Mehlhorn, 2-approximation) des terminaux dans H, élagué."""
    terminals = [t for t in terminals if t in H]
    if len(terminals) <= 1:
        return []
    if len(terminals) == 2:
        p = nx.dijkstra_path(H, terminals[0], terminals[1], weight='weight')
        return list(zip(p, p[1:]))
    T = steiner_tree(H, terminals, weight='weight', method='mehlhorn')
    # le résultat peut contenir un cycle résiduel rare : on garde un arbre couvrant minimal
    T = nx.minimum_spanning_tree(T, weight='weight')
    return prune_leaves(T.edges(), set(terminals))


def tree_length(inst, edges):
    return sum(inst.w(u, v) for u, v in edges)


# ---------------------------------------------------------------- (a) Voronoi libre

def voronoi_cells(inst: Instance) -> dict:
    """{source: noeuds de sa cellule} par Dijkstra multi-sources (un plus court chemin
    vers v ne traverse jamais une autre source, sinon v serait plus proche de celle-ci)."""
    dist, paths = nx.multi_source_dijkstra(inst.G, set(inst.R), weight='weight')
    cells = {s: set() for s in inst.R}
    for v, p in paths.items():
        cells[p[0]].add(v)
    return cells


def voronoi_free(inst: Instance) -> dict:
    cells = voronoi_cells(inst)
    trees = {}
    loads = set(inst.T)
    for s, cell in cells.items():
        H = inst.G.subgraph(cell)
        terms = [s] + [v for v in cell if v in loads]
        trees[s] = steiner_edges(H, terms)
    return trees


# ---------------------------------------------------------------- (b) Voronoi arrêté par départ

def voronoi_stopped(inst: Instance, mode: str = 'stop') -> dict:
    """
    Croissance de type Dijkstra multi-départs avec arrêt avant violation.

    Chaque départ f = (s, h) démarre au voisin h de s. Les étiquettes (d, v, f)
    sont traitées par distance croissante. Quand une charge libre v est atteinte
    par f, on calcule le chemin qui la relie à l'arbre courant de f :
      - si l'ajout respecte L_f <= L, |P_f| <= P, |P_s| <= C et n_s <= n, la
        charge et son chemin rejoignent f ;
      - sinon le départ f est FERMÉ (mode 'stop' : arrêté avant d'enfreindre) ;
        en mode 'skip' la charge est seulement ignorée par f.
    Une charge ignorée reste libre : un autre départ plus loin peut la prendre.
    Ensuite, chaque départ est remplacé par un arbre de Steiner calculé dans sa
    cellule (ses noeuds + les transits libres qu'il a atteints en premier), si
    celui-ci est plus court. La longueur ne peut que baisser et la puissance ne
    change pas : la solution reste sans violation.
    Renvoie {source: arêtes}.
    """
    G, R = inst.G, set(inst.R)
    loads = set(inst.T)
    owner = {s: ('src', s) for s in R}           # noeud -> départ propriétaire (dans un arbre)
    tree = {}                                     # f -> set de noeuds (hors source)
    Lf, Pf, closed = {}, {}, set()
    Ps = {s: 0.0 for s in R}
    nopen = {s: 0 for s in R}
    first = {}                                    # noeud libre -> (d, f) première étiquette (cellule)
    best, pred = {}, {}
    heap, tie = [], itertools.count()
    Lmax = max(inst.lim[s]['L'] for s in R)
    for s in R:
        for h in G[s]:
            if h in R:
                continue
            f = (s, h)
            tree[f], Lf[f], Pf[f] = set(), 0.0, 0.0
            d = G[s][h]['weight']
            best[(h, f)] = d
            pred[(h, f)] = s
            heapq.heappush(heap, (d, next(tie), h, f))
    settled = set()
    while heap:
        d, _, v, f = heapq.heappop(heap)
        if f in closed or (v, f) in settled or d > best.get((v, f), float('inf')) + TOL:
            continue
        settled.add((v, f))
        s = f[0]
        lim = inst.lim[s]
        o = owner.get(v)
        if o is not None and o != f:
            continue
        if o is None:
            first.setdefault(v, (d, f))
        if v in loads and o is None:
            # chemin de v jusqu'à l'arbre de f (ou la source)
            path, u = [v], pred[(v, f)]
            ok_path = True
            while u != s and u not in tree[f]:
                if owner.get(u) is not None:
                    ok_path = False
                    break
                path.append(u)
                u = pred[(u, f)]
            if not ok_path:
                continue
            nodes = path + [u]
            incr = sum(G[a][b]['weight'] for a, b in zip(nodes, nodes[1:]))
            new_feeder = not tree[f]
            D = inst.D[v]
            ok = (Lf[f] + incr <= lim['L'] + TOL and abs(Pf[f] + D) <= lim['P'] + TOL
                  and abs(Ps[s] + D) <= lim['C'] + TOL and (not new_feeder or nopen[s] + 1 <= lim['n']))
            if not ok:
                if mode == 'stop':
                    closed.add(f)
                continue
            for x in path:
                owner[x] = f
                tree[f].add(x)
            Lf[f] += incr
            Pf[f] += D
            Ps[s] += D
            if new_feeder:
                nopen[s] += 1
        # expansion
        for nb, data in G[v].items():
            if nb in R:
                continue
            on = owner.get(nb)
            if on is not None and on != f:
                continue
            nd = d + data['weight']
            if nd > Lmax + TOL:
                continue
            if nd < best.get((nb, f), float('inf')) - TOL:
                best[(nb, f)] = nd
                pred[(nb, f)] = v
                heapq.heappush(heap, (nd, next(tie), nb, f))
    # arbres des départs (chemins de croissance), puis Steiner dans la cellule
    cell = {f: set(nodes) for f, nodes in tree.items()}
    for v, (d, f) in first.items():
        if v not in owner and f in cell and v not in loads:
            cell[f].add(v)
    trees = {s: [] for s in inst.R}
    for f, nodes in tree.items():
        if not nodes:
            continue
        s, h = f
        # arbre de croissance : union des chemins (pred) restreinte aux noeuds de f
        grow = []
        for x in nodes:
            if x == h:
                continue
            grow.append((pred[(x, f)], x))
        grow = prune_leaves(grow, {h} | (nodes & loads))
        terms = [h] + [x for x in nodes if x in loads]
        H = G.subgraph(cell[f])
        H = H.subgraph(nx.node_connected_component(H, h))
        st = steiner_edges(H, terms) if len(terms) > 1 else []
        if len(terms) > 1 and not set(terms) <= {x for e in st for x in e}:
            st = grow
        best_edges = st if tree_length(inst, st) < tree_length(inst, grow) - TOL else grow
        trees[s].extend([(s, h)] + list(best_edges))
    return trees
