# Comprendre chaque méthode

Ce document explique, à partir de zéro, chaque méthode testée dans `experiments v2/`. Les résultats chiffrés sont dans [RAPPORT.md](RAPPORT.md). Le code correspondant est indiqué à chaque section (dossier `code/`).

## 0. Le problème

On dispose d'un graphe de lignes candidates `G = (V, E)`, de longueur `ℓ_e` par arête. Les nœuds sont des **sources** (postes sources) `R`, des **charges** `T` (consommateurs `Conso`, et producteurs `Prod` dont la demande est négative en été) et des **transits** `W`. On choisit des lignes pour former **une forêt** : un arbre par source, qui alimente chaque charge exactement une fois, en minimisant la longueur totale `J`.

Un **départ** est le sous-arbre accroché à un voisin `h` de la source (sa *tête*). Limites sur les instances vérifiées :

| Limite | Valeur |
|---|---|
| Longueur totale d'un départ | `L = 50 km` |
| Puissance nette d'un départ, en valeur absolue | `P = 8 MW` |
| Puissance nette d'une source, en valeur absolue | `C = 70 MW` |
| Nombre de départs par source | `n = 8` |

Les départs sont disjoints en nœuds et ne traversent pas d'autre source. `verify.py` est le seul juge : toute solution annoncée ici a été acceptée par `verify.check_solution`.

**Pourquoi c'est difficile.** Sans les limites de départ, c'est un problème de Steiner (déjà NP-difficile, mais bien approché). Les limites `L` et `P` ajoutent un problème de **découpage** (quelles charges ensemble dans un même départ), proche du bin packing et du routage de véhicules avec capacité. C'est ce couplage « arbre + découpage » qui rend le problème dur.

## 1. Voronoi + Steiner (expérience 1, `voronoi_steiner.py`)

**(a) Voronoi libre.** Un Dijkstra multi-sources affecte chaque nœud à la source la plus proche (cellules de Voronoi du graphe). Dans chaque cellule, on calcule un arbre de Steiner approché (algorithme de Mehlhorn, 2-approximation) qui relie la source à toutes ses charges. Aucune contrainte n'est regardée : on compte ensuite combien de contraintes sont violées.

**(b) Voronoi arrêté par départ.** La croissance est la même (par distance croissante depuis les sources), mais chaque départ grandit séparément depuis sa tête. Quand la charge suivante ferait dépasser une limite (`L`, `P`, `C` ou `n`), le départ **s'arrête** et cette charge reste libre (un autre départ peut encore la prendre). Chaque départ est ensuite remplacé par un arbre de Steiner calculé dans sa propre cellule, s'il est plus court. La longueur ne peut que baisser et la puissance ne change pas : la solution n'a **jamais** de violation, mais peut laisser des charges non couvertes. On mesure le pourcentage de charges couvertes.

## 2. Tests de faisabilité par niveaux (expérience 2, `feasibility.py`)

Chaque niveau est une **relaxation** : un problème plus facile dont toute solution du vrai problème est solution. Si la relaxation est infaisable, l'instance est **prouvée** infaisable. Si elle est faisable, on ne sait rien. Seul le niveau 6 (une solution trouvée et acceptée par `verify.py`) prouve la faisabilité.

| Niveau | Test | Ce qu'il voit |
|---|---|---|
| N1 agrégé | `|Σ_t D_t| ≤ Σ_s min(C_s, n_s · P_s)` avec `D_t < 0` pour les producteurs en été (charge nette) | la puissance totale |
| **N1b agrégé avec degrés** | `|Σ_t D_t| ≤ Σ_s min(C_s, min(n_s, deg(s)) · P_s)` | un départ commence à un voisin **distinct** de la source : une source de degré 5 n'a que 5 départs possibles, pas 8 |
| N2 distance | chaque charge est à moins de `L` d'au moins une source (sans traverser d'autre source) | la portée |
| N3 transport (LP) | chaque charge est répartie entre les sources qui l'atteignent, chaque source fournit au plus `min(C, n·P)` | la puissance locale |
| N3i affectation entière | idem, une charge entière par source | idem, sans fractionner |
| N3b flot à capacités de nœuds (hiver) | chaque nœud appartient à un seul départ, donc transporte au plus `P` : flot maximal des sources vers les charges | les goulots du réseau |
| N4 bin packing des départs | chaque charge dans un départ `(s, k)` avec `|Σ D| ≤ P` ; deux charges `t, t'` ne partagent pas un départ si `(d(s,t) + d(s,t') + d(t,t')) / 2 > L` | le découpage en départs, sans réseau |
| N5 relaxation continue | le modèle compact (section 3) avec `x ∈ [0, 1]` | tout le modèle, en continu |
| N6 PLNE | une solution validée par `verify.py`, ou l'infaisabilité prouvée par le PLNE | tout |

La borne de N4 vient de ce qu'un arbre contenant `s`, `t` et `t'` contient trois chemins entre ces nœuds qui couvrent chacune de ses arêtes au plus deux fois.

## 3. Les PLNE (expérience 3)

### 3a. PLNE naïf, indexé par départ (`milp_naive.py`)

C'est la formulation « de manuel ». On copie le réseau une fois par **emplacement de départ** : pour chaque source `s` et chaque `k = 1..8`, des variables `x[s,k,a]` (arc utilisé), `y[s,k,v]` (nœud dans le départ) et un flot `f[s,k,a]` qui garantit que chaque nœud du départ est relié à la source :

```text
min  Σ ℓ_a x[s,k,a]
     Σ_{s,k} y[s,k,t] = 1  (charge)          Σ_{s,k} y[s,k,w] ≤ 1  (transit)
     x[s,k](δ⁻(v)) = y[s,k,v]                 un arc entrant par nœud du départ
     x[s,k](δ⁺(s)) ≤ 1                         une seule tête par départ
     f(δ⁻(v)) − f(δ⁺(v)) = y[s,k,v],  f ≤ N·x  connexité à la source
     Σ ℓ x[s,k,·] ≤ L,  |Σ D y[s,k,·]| ≤ P,  |Σ_k Σ D y[s,k,·]| ≤ C
```

« Sans aucune optimisation » : pas de réduction du graphe, pas de borne serrée, pas de brisure de symétrie, Gurobi avec ses paramètres par défaut (seul l'écart toléré est mis à 10⁻⁶ pour exiger une vraie preuve).

Trois défauts :

1. **Taille** : `8 · |R| · (2|A| + |V|)` variables. Une Grand à 9 sources a 72 copies du graphe.
2. **Symétrie** : permuter les numéros `k` des départs d'une source donne la même solution. Il y a jusqu'à `8!` copies de chaque solution, et le branch-and-bound les explore toutes.
3. **Relaxation faible** : en continu, une charge peut être répartie à 1/8 sur huit départs, et chaque départ respecte « en moyenne » `L` et `P`. La borne du LP ignore donc presque les limites de départ, qui sont la difficulté du problème. Le grand M `N` du flot affaiblit encore le LP.

### 3b. PLNE compact (`milp_compact.py`)

**Idée.** Une limite de départ ne dépend que de ce qui pend sous l'arc de tête. Il suffit donc de connaître, pour chaque arc `a`, la longueur et la puissance de tout ce qui est au-delà. On supprime l'indice de départ :

```text
x_a ∈ {0,1}   arc construit
g_a ≥ 0       longueur totale du sous-arbre au-delà de a (a compris)
p_a           puissance nette du sous-arbre au-delà de a

min  Σ ℓ_a x_a
(1)  x(δ⁻(t)) = 1 (charge),   x(δ⁻(w)) ≤ 1 (transit)          → arbres disjoints
(2)  g(δ⁻(v)) − g(δ⁺(v)) = Σ_{a∈δ⁻(v)} ℓ_a x_a                 → longueur sous chaque arc ; interdit les cycles
(3)  p(δ⁻(v)) − p(δ⁺(v)) = D_v · x(δ⁻(v))                       → puissance sous chaque arc
(4)  ℓ_a x_a ≤ g_a ≤ U_a x_a,   −M⁻_a x_a ≤ p_a ≤ M⁺_a x_a
(5)  par source r : x(δ⁺(r)) ≤ n_r,  |p(δ⁺(r))| ≤ C_r ;
     sur un arc de tête (r, h) : U = L_r et M± = P_r           → ce sont exactement les limites du départ
```

Pourquoi (2) interdit les cycles : sur un cycle `C`, la somme de (2) donne `−g(arcs sortant de C) = Σ_C ℓ > 0`, impossible avec `g ≥ 0`. Chaque composante est donc un arbre enraciné à une source, et sur l'arc de tête `g` vaut la longueur du départ et `p` sa puissance.

**Ce qui le rend « compact » :**

| Levier | Effet |
|---|---|
| Plus d'indice de départ | `3|A|` variables au lieu de `8|R|·(2|A|+|V|)` : 15 à 70 fois moins |
| Plus de symétrie | une solution = un seul vecteur `x` |
| Réductions exactes du graphe | nœuds hors de portée supprimés ; transits de degré 1 supprimés ; transits de degré 2 contractés en une arête |
| Élimination d'arcs par la portée | `(i, j)` n'est gardé que si une source `r` vérifie `d_r(i) + ℓ_ij + ν(j) ≤ L_r` (`ν(j)` = distance de `j` à la charge la plus proche) |
| Grands M serrés | `U_a = max_r L_r − d_r(i)` et `M±_a` bornés par la puissance atteignable de `r`, au lieu de constantes arbitraires |

Le modèle compact décrit exactement les mêmes réseaux que `verify.py` (théorème 1 de l'expérience 8 du dossier `experiments/`).

### 3c. Démarrage à chaud par Voronoi + Steiner

La solution **partielle et sans violation** du Voronoi arrêté (section 1b) est donnée à Gurobi comme *MIP start partiel* : les arcs de la solution sont fixés à 1 dans le point de départ, les autres restent libres, et Gurobi essaie de compléter ce point par un petit sous-PLNE. S'il y parvient, le branch-and-bound démarre avec une solution et peut élaguer tout de suite.

## 4. Bornes inférieures (expérience 4, `bounds.py`, `cuts.py`)

Une borne inférieure `LB ≤ J*` certifie la qualité d'une solution : si `J − LB` est petit, la solution est presque optimale, même sans preuve.

**Relaxation continue (LP).** On remplace `x ∈ {0,1}` par `x ∈ [0,1]`. On la calcule pour le PLNE naïf et pour le modèle compact, puis pour le modèle compact renforcé par des **coupes** (inégalités valides pour toutes les solutions entières, violées par la solution LP) :

- *coupes dirigées* : pour tout ensemble `S` de nœuds sans source qui contient une charge, `x(δ⁻(S)) ≥ 1` (le chemin qui alimente la charge entre dans `S`). Séparation exacte par un flot maximal par charge. Une même coupe minimale définit deux ensembles : le côté puits **maximal** (« coupe avant ») et le côté puits **minimal**, au plus près de la charge (« coupe arrière »). Poser les deux est décisif : la racine passe de ~85-88 % à ~96-97 % de l'optimum en Moyen. Les expériences E4 et E6 ont d'abord été faites avec les seules coupes avant (« coupes faibles ») ; les coupes fortes ont été ajoutées ensuite (E4c, E6b, E10) ;
- *longueur minimale au-delà d'un arc* : `g_a ≥ (ℓ_a + ν(j)) x_a`, où `ν(j)` est la distance de `j` à la charge la plus proche (le sous-arbre au-delà d'un transit doit encore atteindre une charge) ;
- *coupes de nombre de départs* : `x(δ⁻(S)) ≥ r(C)` avec `r(C) = max(⌈puissance nette non compensable / P⌉, ⌈borne de Steiner(C ∪ sources) / L⌉)`, sur les groupes `C` de l'arbre de fusion H0 ;
- *coupes de capacité arrondies* (hiver) : `x(δ⁻(S)) ≥ ⌈D(S)/P⌉`, car chaque départ porte au plus `P`. Ensembles candidats : les groupes de charges de l'arbre de fusion H0 (topologie, section 9) ;
- *coupes de base* : pas de 2-cycle, un arc ne sort que d'un nœud alimenté, un transit utilisé n'est pas une feuille.

**Relaxation lagrangienne.** On choisit des contraintes « couplantes », on les retire et on les remet dans l'objectif avec un prix (multiplicateur) `λ`. Pour tout `λ` de bon signe, l'optimum du problème relâché est une borne inférieure (dualité faible). On cherche le meilleur `λ`.

- **LR1, par nœud** : on dualise les conservations de longueur et de puissance (2), (3) et les contraintes de source. Il reste « chaque nœud choisit au plus un arc entrant », qui se résout nœud par nœud en `O(|A|)`. Ce sous-problème a la **propriété d'intégralité** (son LP a des solutions entières), donc d'après Geoffrion (1974) la meilleure borne LR1 est **au plus** la borne LP du modèle compact. Calculée par sous-gradient (pas de Polyak).
- **LR2, par départ** : on dualise la couverture des charges, l'unicité des transits et la capacité des sources. Il reste, pour chaque source, « choisir au plus `n_r` départs **valides** » : le sous-problème (section 8, *pricing*) n'a **pas** la propriété d'intégralité, donc la borne peut dépasser le LP compact. Deux façons d'optimiser `λ` : le sous-gradient, ou la génération de colonnes. La seconde résout exactement le même dual lagrangien par programmation linéaire (Dantzig-Wolfe).

**Comparaison avec Voronoi.** Le Voronoi libre donne une longueur courte mais **invalide** : ce n'est ni une borne inférieure (Steiner n'est qu'approché) ni une borne supérieure (contraintes violées). On la compare quand même aux bornes pour mesurer combien les limites de départ « coûtent ».

## 5. Division en PLNE plus petits (expérience 5, `decomposition.py`)

1. **Régions.** Chaque charge va à sa source la plus proche. Une cellule de plus de `q = 30` charges est découpée en secteurs angulaires de 30 charges au plus. Chaque région reçoit une **part du budget** de sa source : au moins `⌈|D_k|/P⌉` départs, le reste au prorata, et une capacité proportionnelle à sa demande, avec `Σ n_k ≤ n_r` et `Σ C_k ≤ C_r`. Les nœuds non sources sont partagés (chacun va à la région de la charge la plus proche) : les régions sont **disjointes**.
2. **Un petit PLNE par région**, en parallèle. Couverture *souple* : une charge non desservie coûte une pénalité de 1 000 km, ce qui garde le sous-problème faisable.
3. Comme les régions sont disjointes et que les budgets se partagent, **l'union respecte toutes les contraintes**. Seules des charges peuvent rester non couvertes. C'est une **restriction** du problème : elle donne une solution (borne supérieure), jamais une borne inférieure.
4. **Avec PLNE final** : le PLNE compact global repart de l'union (démarrage à chaud) pour recoller les frontières et couvrir les charges restantes.

**Avec ou sans réduction des symétries** : les sous-PLNE sont résolus avec trois modèles, le naïf (symétrie `8!`), le naïf indexé par la tête (section 6, sans symétrie) et le compact (sans symétrie par construction).

## 6. Boucles heuristiques et brisure de symétrie (expérience 6)

**Brisure de symétrie dans le PLNE naïf** (`milp_naive.py`, option `symmetry`) :

| Variante | Contrainte ajoutée | Effet |
|---|---|---|
| `order` | le départ `k` n'est utilisé que si `k − 1` l'est | supprime les permutations qui laissent des trous |
| `lex` | `order` + rang de la tête de `k` < rang de la tête de `k + 1` | une seule numérotation par ensemble de têtes |
| `head` | un emplacement par **voisin** `h` de la source, et `Σ_h utilisé_h ≤ n_s` | le départ est identifié par sa tête : plus aucune symétrie |

**Boucles heuristiques sur le PLNE compact** (`pipeline.py`) :

- *coupes à la racine* (section 4), ajoutées au modèle avant le branch-and-bound ;
- *démarrage* par la meilleure heuristique constructive (section 7) ;
- *backloop LNS* : un fil d'exécution LNS (*Large Neighbourhood Search*, `lns.py`) tourne **en parallèle** du branch-and-bound. À chaque pas il libère les départs autour d'une graine (une charge non couverte, ou au hasard), les réoptimise par un petit PLNE compact, et garde l'amélioration. Il récupère chaque nouvelle solution de Gurobi (callback `MIPSOL`) et lui renvoie ses améliorations (callback `MIPNODE`, `cbSetSolution`). Le solveur élague mieux et le LNS repart de meilleurs points : c'est la boucle ;
- *arrondi aux nœuds* : tous les 200 nœuds, une construction gloutonne guidée par la relaxation du nœud (les arcs à forte valeur LP sont favorisés) est injectée si elle est complète et meilleure.

## 7. Solutions initiales (expérience 7, `initial.py`)

Tous les algorithmes partagent le même **constructeur** : une charge rejoint un départ par le plus court chemin à travers des nœuds libres, seulement si toutes les limites restent respectées. Aucune solution initiale n'a donc de violation. Ils diffèrent par la façon de **grouper** les charges (*cluster first, route second*) :

| Algorithme | Famille | Groupement |
|---|---|---|
| aléatoire | référence | charges dans un ordre aléatoire, option faisable tirée au hasard |
| Voronoi réparé | géométrique | Voronoi arrêté (section 1b), puis insertion la moins chère des charges restantes |
| balayage (*sweep*) | VRP classique (Gillett-Miller) | charges triées par angle autour de leur source, coupées quand la puissance ou la longueur estimée déborde |
| économies (*savings*) | VRP classique (Clarke-Wright) | fusions par économie `d(r,i) + d(r,j) − d(i,j)` décroissante, tant que le groupe reste faisable |
| arbre de fusion H0 | **TDA** | filtration de Rips des charges : fusions par distance croissante (Kruskal), c'est-à-dire l'arbre de fusion de la persistance en degré 0, coupé quand un groupe deviendrait infaisable |
| ToMATo | **TDA** | densité de puissance, montée de gradient sur le graphe des k plus proches voisins, fusion des modes peu persistants (proéminence < τ), puis découpe par capacité |

Après les groupes, les charges restantes sont insérées au moindre coût. Le gain est mesuré en lançant le PLNE compact depuis chaque solution, à temps égal, contre un démarrage aléatoire et sans démarrage.

## 8. Branch-and-bound et branch-and-price (expérience 8)

### Branch-and-bound (`bnb.py`)

Un nœud de l'arbre fixe certaines variables `x_a` à 0 ou 1. On y résout la relaxation continue : sa valeur est une **borne inférieure** de tout son sous-arbre.

- **Élagage** : LP infaisable, ou borne ≥ meilleure solution connue `UB` ;
- **solution** : si le LP est entier, on met `UB` à jour ;
- **branchement** : sinon, sur la variable la plus fractionnaire, deux fils `x_a = 0` et `x_a = 1` ;
- **parcours** : en profondeur jusqu'à la première solution, puis meilleur d'abord (la borne globale est le minimum des bornes des nœuds ouverts).

Gurobi fait un **branch-and-cut** : le même arbre, plus un prétraitement, des coupes générales (Gomory, couvertures, flots…), des heuristiques primales et des règles de branchement fines. Le B&B « de manuel » mesure ce que ces ajouts rapportent.

### Branch-and-price (`branch_price.py`, `pricing.py`)

**Reformulation.** Au lieu de choisir des arcs, on choisit des **départs entiers** parmi tous les départs valides `f` (chacun respecte `L` et `P` par construction) :

```text
min  Σ c_f λ_f
     Σ_{f∋t} λ_f = 1          charge t           (dual π_t)
     Σ_{f∋w} λ_f ≤ 1          transit w          (μ_w ≤ 0)
     Σ_{f∈F_r} λ_f ≤ n_r      source r           (σ_r ≤ 0)
     −C_r ≤ Σ_{f∈F_r} P_f λ_f ≤ C_r              (α_r ≤ 0, β_r ≥ 0)
```

Sa relaxation est bien plus forte que celle du compact : elle ne mélange que des départs **chacun valide**, alors que le LP compact mélange des morceaux de départs.

**Génération de colonnes.** Il y a beaucoup trop de départs pour les écrire tous. On résout le maître sur un petit sous-ensemble (LP), on lit les duaux, puis chaque source cherche un départ de **coût réduit** négatif :

```text
rc_f = c_f − Σ_{t∈f} (π_t + (α_r + β_r) D_t) − Σ_{w∈f} μ_w − σ_r
```

Ce *pricing* est un arbre de Steiner « à prix » avec budget de longueur et fenêtre de puissance, résolu par un PLNE dans la boule de rayon `L` autour de la source, renforcé par un multiflot (une unité de flot de la source vers chaque charge choisie). On ajoute les colonnes trouvées et on recommence jusqu'à ce qu'il n'y en ait plus.

**Borne valide à chaque itération** (dualité lagrangienne : c'est la LR2 de la section 4) :

```text
LB = Σπ + Σμ + Σ_r (n_r σ_r + C_r α_r − C_r β_r) + Σ_r n_r · min(0, rc*_r)
```

où `rc*_r` est une borne prouvée du coût réduit minimal de la source `r`. On n'a donc pas besoin d'attendre la convergence pour avoir une borne. Lissage de Wentges : on évalue le pricing en un point entre le meilleur dual connu et le dual courant, pour limiter les oscillations.

**Branchement.** Si la solution du maître est fractionnaire, on branche sur l'arc `a` dont le flot `Σ_{f∋a} λ_f` est le plus fractionnaire : fils « `a` interdit » (retiré du pricing et des colonnes) et fils « `a` imposé » (ligne `Σ_{f∋a} λ_f ≥ 1`, dont le dual devient un prix sur l'arc dans le pricing). Si tous les flots d'arcs sont entiers, chaque tête ne porte qu'une colonne non nulle, donc la solution est entière. Un PLNE sur toutes les colonnes générées (*price-and-branch*) fournit régulièrement des solutions.

## 9. L'algorithme final (expérience 9, `pipeline.py`)

| Étape | Rôle | Pourquoi |
|---|---|---|
| 1. Dépistage N1b + N2 | prouve l'infaisabilité en ~0 s | 34 instances sur 216 sont infaisables, inutile de lancer un PLNE |
| 2. Portefeuille de 5 heuristiques | meilleure couverture, puis plus petit `J` | aucune heuristique ne domine partout (section 7) |
| 3. Réparation LNS | couvrir les charges restantes (≤ 25 % du temps) | les heuristiques laissent des charges isolées sur les grandes instances |
| 4. PLNE compact + coupes + backloop LNS | preuve, ou écart certifié | le compact est le meilleur modèle exact ; les coupes renforcent la borne, le LNS la solution |

Ce qui est nouveau par rapport aux expériences 1 à 10 du projet : le test N1b (degré des sources), les coupes de capacité sur les groupes H0, la boucle LNS ↔ branch-and-bound par callbacks, et un passage à l'échelle qui donne une solution sans violation (au moins partielle) et une borne certifiée sur toutes les tailles.

## 10. L'attaque ciblée (expérience 10, `attack.py`)

Pour chaque instance non résolue à l'optimum, 30 min :

1. **état initial** : meilleure solution (complète ou partielle) et meilleure borne prouvée, sur toutes les méthodes ; diagnostic (charges par source, saturation en puissance, charges atteintes par une seule source) ;
2. **LNS à plusieurs échelles** : chaque pas tire une taille de voisinage (25, 50 ou 90 charges, avec 10, 25 ou 45 s de sous-PLNE), libère les départs concernés et les réoptimise par un PLNE compact multithread ;
3. **racine avec coupes fortes**, puis **élimination exacte par coût réduit** : pour toute solution `x`, `c·x ≥ z_LP + d_a x_a` (dualité du LP, tous les autres termes sont positifs), donc un arc avec `z_LP + d_a > UB` n'appartient à aucune solution meilleure que la meilleure connue et peut être fixé à 0 ;
4. **PLNE global** sur le modèle réduit, démarré par la meilleure solution, MIPFocus = 2 si l'écart est sous 3 %, boucle LNS parallèle sur les grandes instances ;
5. **preuve combinée** : optimal si `J − (meilleure borne prouvée par n'importe quelle méthode) ≤ 10⁻⁴`.
