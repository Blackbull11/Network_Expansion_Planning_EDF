// Contenu rédigé du tableau de bord : méthodologie, pseudo-code, descriptions des expériences.
window.CONTENT = {
  problem: `On choisit des lignes dans un graphe de lignes candidates pour former <b>une forêt</b> : un arbre par poste source,
    qui alimente chaque charge (consommateur, ou producteur en été) exactement une fois, à <b>longueur totale J minimale</b>.
    Un <b>départ</b> est le sous-arbre accroché à un voisin de la source. Chaque départ fait au plus <b>50 km</b> et porte au plus
    <b>8 MW</b> nets ; chaque source fournit au plus <b>70 MW</b> et a au plus <b>8 départs</b>. Les départs sont disjoints.
    Sans ces limites, ce serait un arbre de Steiner ; avec elles, il faut aussi <b>découper</b> les charges en départs
    (un problème de bin packing caché), et c'est ce couplage qui rend le problème dur.`,

  protocol: [
    ['Instances', '216 fichiers : 190 au niveau principal de <code>data/verified_instances</code>, 26 dans <code>unfeasible/</code> (utilisées seulement pour les tests de faisabilité).'],
    ['Juge', '<code>verify.check_solution</code> : toute longueur affichée a été acceptée par <code>verify.py</code>.'],
    ['Machine', 'Portable Intel Core Ultra X7 358H, 16 cœurs, 31 Go, Gurobi 13.0.3.'],
    ['Parallélisme', 'Chaque instance tourne dans son propre processus ; jusqu\'à 16 cœurs occupés par 4 ou 5 campagnes de 3 à 4 threads ; un ordonnanceur lance chaque campagne dès que ses cœurs sont libres.'],
    ['Temps limites', 'PLNE de l\'E3 : 900 s, 3 threads, arrêt après 5 échecs. Panels : 120 à 600 s. E9 : 900 s (Petit, Moyen), 300 s (Grand, TrèsGrand). E10 : 30 min par instance.'],
    ['Veilles et batterie', 'Un saut d\'horloge > 30 s (veille) relance l\'instance sans enregistrer de résultat ; la licence Gurobi est attendue au réveil ; aucun lancement sous 20 % de batterie. Aucun temps publié n\'inclut une veille.'],
    ['Écart certifié', '(J − meilleure borne inférieure prouvée par n\'importe quelle méthode) / J.'],
  ],

  statuses: [
    ['OPT', 'Optimalité prouvée', 'le solveur (ou une borne d\'une autre méthode) prouve que J est optimal'],
    ['INF', 'Infaisabilité prouvée', 'une relaxation de l\'instance est infaisable, donc l\'instance aussi'],
    ['POT', 'Quasi optimale, à prouver', 'solution complète à au plus 1 % de la meilleure borne prouvée'],
    ['GAP', 'Réalisable, écart > 1 %', 'solution complète, mais l\'écart certifié reste supérieur à 1 %'],
    ['PART', 'Partielle sans violation', 'toutes les limites sont respectées, mais des charges restent non desservies'],
    ['VIOL', 'Complète mais avec violations', 'toutes les charges sont desservies, mais des limites sont dépassées'],
    ['NONE', 'Aucune solution', 'rien d\'exploitable dans le temps imparti'],
    ['NA', 'Non tentée', 'instance jamais atteinte (règle d\'arrêt après 5 échecs, ou hors panel)'],
  ],

  algorithms: [
    {id: 'voronoi', title: 'Voronoi + Steiner (E1)', why: 'Point de départ géométrique : chaque charge va à la source la plus proche.',
     code: `VORONOI_LIBRE(G):
  cellules ← Dijkstra multi-sources (chaque noeud → source la plus proche)
  pour chaque source s :
      arbre[s] ← Steiner_Mehlhorn(cellule(s), {s} ∪ charges(s))   # 2-approximation
  renvoyer arbre                                                  # contraintes ignorées

VORONOI_ARRÊTÉ(G):
  pour chaque voisin h de chaque source s : départ f=(s,h) ouvert, file ← (ℓ(s,h), h, f)
  tant que file non vide :
      (d, v, f) ← plus petite distance
      si f fermé ou v pris par un autre départ : continuer
      si v est une charge libre :
          chemin ← de v jusqu'à l'arbre de f ; Δ ← longueur du chemin
          si L_f+Δ ≤ 50 et |P_f+D_v| ≤ 8 et |P_s+D_v| ≤ 70 et départs(s) ≤ 8 :
              ajouter le chemin à f
          sinon : fermer f                        # « arrêté avant d'enfreindre »
      relâcher les voisins de v pour f
  chaque départ ← Steiner dans sa cellule s'il est plus court   # jamais de violation`},
    {id: 'feas', title: 'Tests de faisabilité par niveaux (E2)', why: 'Chaque niveau est une relaxation : s\'il est infaisable, l\'instance l\'est.',
     code: `N1   |Σ D_t| ≤ Σ_s min(C_s, n_s·P)                 (D_t < 0 pour les producteurs en été)
N1b  |Σ D_t| ≤ Σ_s min(C_s, min(n_s, deg(s))·P)       ← un départ commence à un voisin distinct
N2   ∀ charge t : ∃ s, d(s,t) ≤ L                     (sans traverser d'autre source)
N3   LP de transport : charges → sources qui les atteignent, |Σ| ≤ min(C, n·P)
N3b  flot max, capacité P par noeud (hiver)           ← un noeud n'est que dans un départ
N4   bin packing des départs + conflits : t,t' ensemble seulement si (d(s,t)+d(s,t')+d(t,t'))/2 ≤ L
N5   relaxation continue du modèle compact
N6g  pour chaque paire de sources G : les charges atteintes seulement par G doivent être couvertes par G`},
    {id: 'naive', title: 'PLNE naïf indexé par départ (E3a)', why: 'Formulation « de manuel » : une copie du réseau par emplacement de départ.',
     code: `variables : x[s,k,a], y[s,k,v] ∈ {0,1}, f[s,k,a] ≥ 0    (k = 1..8 par source)
min Σ ℓ_a x[s,k,a]
  Σ_{s,k} y[s,k,t] = 1 (charge),  ≤ 1 (transit)
  x[s,k](δ⁻(v)) = y[s,k,v] ;  x[s,k](δ⁺(s)) ≤ 1        # un arc entrant, une tête
  f(δ⁻(v)) − f(δ⁺(v)) = y[s,k,v] ;  f ≤ N·x             # connexité
  Σ ℓ x[s,k,·] ≤ L ;  |Σ D y[s,k,·]| ≤ P ;  |Σ_k Σ D y| ≤ C
défauts : 8·|R| copies, symétrie 8! entre départs, LP qui étale chaque charge`},
    {id: 'compact', title: 'PLNE compact (E3b)', why: 'Plus d\'indice de départ : on suit la longueur g et la puissance p au-delà de chaque arc.',
     code: `variables : x_a ∈ {0,1}, g_a ≥ 0 (longueur au-delà de a), p_a (puissance au-delà de a)
min Σ ℓ_a x_a
  x(δ⁻(t)) = 1 (charge),  x(δ⁻(w)) ≤ 1 (transit)
  g(δ⁻(v)) − g(δ⁺(v)) = Σ_{δ⁻(v)} ℓ x                  # interdit les cycles
  p(δ⁻(v)) − p(δ⁺(v)) = D_v · x(δ⁻(v))
  Lo_a x_a ≤ g_a ≤ U_a x_a ;  −M⁻ x ≤ p ≤ M⁺ x          # Lo = ℓ + distance à la charge la plus proche
  arc de tête (r,h) : U = L, M± = P  → limites du départ ;  source : x(δ⁺(r)) ≤ n, |p(δ⁺(r))| ≤ C
réductions exactes : hors portée, transits de degré 1 et 2, arcs inutiles (d_r(i)+ℓ+ν(j) > L)
→ 3|A| variables, aucune symétrie`},
    {id: 'cuts', title: 'Coupes (E4, E6, E10)', why: 'Inégalités valides qui rapprochent le LP de l\'enveloppe des solutions entières.',
     code: `COUPES_DIRIGÉES(x_LP) :
  pour chaque charge t :
      v ← flot max (sources → t) avec capacités x_LP
      si v < 1 :
          S_avant  ← noeuds NON atteignables depuis les sources dans le résiduel
          S_arrière← noeuds qui ATTEIGNENT t dans le résiduel        ← la clé (97 % au lieu de 85 %)
          ajouter x(δ⁻(S)) ≥ 1 pour S_avant et S_arrière
COUPES_NOMBRE_DE_DÉPARTS(x_LP) :
  pour chaque groupe C de l'arbre de fusion H0 des charges :
      r(C) ← max(⌈puissance nette non compensable / P⌉, ⌈Steiner_LB(C ∪ sources) / L⌉)
      si coupe_min(sources → C) < r(C) : ajouter x(δ⁻(S)) ≥ r(C)`},
    {id: 'lagr', title: 'Relaxations lagrangiennes (E4)', why: 'On remet des contraintes dans l\'objectif avec un prix : borne valide pour tout prix.',
     code: `LR1 (par noeud) : dualiser conservations de g et p + contraintes de source
   sous-problème : chaque noeud choisit son arc entrant le moins cher   O(|A|)
   propriété d'intégralité ⇒ max LR1 ≤ LP compact            (Geoffrion 1974, vérifié sur 190 instances)
LR2 (par départ) : dualiser la couverture des charges (π), l'unicité des transits (μ), la capacité (α,β)
   sous-problème par source : meilleur départ VALIDE (pricing)
   L(π) = Σπ + Σμ + Σ_r C_r(α_r−β_r) + Σ_r n_r · min(0, rc*_r)   ≤ J*
   max par sous-gradient (lent, oscille) ou par génération de colonnes (maître LP)`},
    {id: 'decomp', title: 'Division en PLNE plus petits (E5)', why: 'Résoudre des régions indépendantes, puis recoller.',
     code: `RÉGIONS(q=30) :
  charge → source la plus proche ; cellule > q charges → secteurs angulaires
  budget de chaque région : n_k ≥ ⌈|D_k|/P⌉ départs, C_k ∝ |D_k|  (Σ n_k ≤ n_r, Σ C_k ≤ C_r)
  noeuds non sources → région de la charge la plus proche   (régions disjointes)
pour chaque région, en parallèle : PLNE à couverture souple (charge non couverte = 1000 km)
union ← réunion des solutions                 # respecte toutes les limites (restriction)
[option] PLNE global démarré avec l'union     # recolle les frontières`},
    {id: 'lns', title: 'LNS multi-échelles et boucle avec le PLNE (E6, E9, E10)', why: 'Réoptimiser exactement de petites zones, et échanger les solutions avec Gurobi.',
     code: `LNS_PAS(solution) :
  k ← tirer une échelle parmi {25 charges, 50 charges, 90 charges}
  graine ← charge non couverte s'il en reste, sinon au hasard
  zone ← départs contenant les k charges les plus proches (+ tous les départs des sources
         qui atteignent la graine si elle est non couverte) + noeuds libres proches
  sous-PLNE compact (couverture souple) sur la zone, budgets restants des sources
  accepter si J + 1000·(non couvertes) baisse
BOUCLE (callbacks Gurobi) :
  MIPSOL  : nouvelle solution de Gurobi → transmise au fil LNS
  MIPNODE : meilleure solution du LNS → cbSetSolution (le solveur élague mieux)`},
    {id: 'init', title: 'Solutions initiales (E7)', why: 'Grouper les charges, puis tracer chaque départ avec un constructeur qui ne viole jamais rien.',
     code: `CONSTRUCTEUR(groupes) :
  pour chaque groupe (s, charges) : ouvrir un départ de s, insérer les charges par plus court chemin
      libre si L, P, C, n restent respectés, sinon la mettre de côté
  insertion la moins chère des charges restantes (file paresseuse)
GROUPEMENTS :
  aléatoire   : ordre et option faisable tirés au hasard
  Voronoi     : Voronoi arrêté + réparation
  balayage    : tri angulaire autour de la source, coupe quand P ou la longueur estimée déborde
  économies   : fusions par d(r,i)+d(r,j)−d(i,j) décroissant (Clarke-Wright)
  H0 (TDA)    : fusions par distance croissante = arbre de fusion de la persistance en degré 0
  ToMATo (TDA): modes de densité de puissance, fusion des modes peu persistants`},
    {id: 'bnb', title: 'Branch-and-bound et branch-and-price (E8)', why: 'Deux façons d\'explorer un arbre de décisions en élaguant avec des bornes.',
     code: `BRANCH_AND_BOUND :
  file ← {racine} ; UB ← +∞
  tant que file non vide :
      noeud ← plus petite borne (en profondeur tant qu'aucune solution)
      z ← LP(noeud) ; si infaisable ou z ≥ UB : élaguer
      si x entier : UB ← z ; sinon brancher sur x_a le plus fractionnaire (x_a=0 | x_a=1)

BRANCH_AND_PRICE :
  maître : min Σ c_f λ_f  sur des départs VALIDES f   (couverture, transits, n, C)
  répéter : LP du maître → duaux (π, μ, σ, α, β)
            par source, en parallèle : départ de coût réduit < 0 ?   (PLNE « pricing »)
            borne lagrangienne valide à chaque itération
  jusqu'à : plus de colonne → brancher sur le flot d'un arc fractionnaire (interdit | imposé)
  PLNE sur les colonnes générées → solutions (price-and-branch)`},
    {id: 'final', title: 'Algorithme final (E9) et attaque ciblée (E10)', why: 'Combiner ce qui marche à chaque taille.',
     code: `FINAL(instance, budget) :
  si N1b ou N2 infaisable : renvoyer INFAISABLE                    # 0 s
  sol ← meilleure de {Voronoi, balayage, économies, H0, ToMATo}
  si sol partielle : LNS de réparation (≤ 25 % du budget)
  PLNE compact + coupes + boucle LNS, démarré par sol

ATTAQUE(instance, 30 min) :                                         # E10
  état ← meilleure solution et meilleure borne de TOUTES les méthodes
  LNS multi-échelles (5 à 45 % du budget selon le blocage)
  racine LP + coupes FORTES ; fixer x_a = 0 si z_LP + coût_réduit(a) > UB   (exact)
  PLNE global sur le modèle réduit, MIPFocus = preuve si écart ≤ 3 %
  optimal si J − (meilleure borne prouvée, toutes méthodes) ≤ 1e-4`},
  ],

  experiments: [
    {id: 'E1', title: 'E1 · Voronoi + Steiner', q: 'Une méthode géométrique suffit-elle ?', tables: ['E1'], chart: 'e1',
     concl: [`Sans contraintes, le réseau est valide sur 19 instances sur 190 seulement, et viole en moyenne 1,1 (Petit) à 34 (TrèsGrand) contraintes : longueur et puissance des départs.`,
             `Sa longueur reste proche de l'optimum (102 % en médiane) : respecter les limites coûte peu en kilomètres. La difficulté est ailleurs.`,
             `Arrêté avant violation, il ne viole jamais rien mais laisse 2 % (Petit) à 23 % (TrèsGrand) des charges sans courant.`]},
    {id: 'E2', title: 'E2 · Faisabilité par niveaux', q: 'Quelles instances sont prouvablement infaisables, et à quel niveau de détail ?', tables: ['E2a'],
     concl: [`34 instances sur 216 sont prouvées infaisables, dont 8 parmi les 190 réputées utilisables.`,
             `Le test qui les révèle est agrégé et prend 0 s : une source de degré d n'a que min(8, d) départs possibles (N1b).`,
             `Les tests plus fins (transport, flot, bin packing, relaxation continue, paires de sources) ne trouvent rien de plus.`]},
    {id: 'E3', title: 'E3 · PLNE naïf contre compact', q: 'Quelle formulation ? Le démarrage Voronoi aide-t-il ?', tables: ['E3'], chart: 'e3',
     concl: [`Le PLNE compact prouve 74 instances (jusqu'à 38 charges) contre 13 pour le naïf (12 charges), et 50 fois plus vite en médiane.`,
             `Le démarrage Voronoi partiel ne change pas le nombre de preuves : Gurobi trouve seul une bonne solution, et ce qui manque est la borne.`,
             `Le compact cale sur les instances à 2 sources : une grande boule de charges à découper en départs.`]},
    {id: 'E4', title: 'E4 · Bornes inférieures', q: 'Quelle relaxation donne la meilleure borne ?', tables: ['E4a', 'E4b'], chart: 'e4',
     concl: [`Le LP compact seul vaut ~56 % de l'optimum. Les coupes dirigées « avant » ne portent la racine qu'à 88 % en Moyen (médiane) ; avec les coupes « arrière » (ensemble minimal autour de chaque charge), elle atteint 98 % en Petit et 96 % en Moyen, en 1 s. C'est le levier principal (colonne « coupes FORTES »).`,
             `La lagrangienne par noeud est toujours sous le LP (Geoffrion, vérifié sur les 190 instances).`,
             `La lagrangienne par départ peut dépasser le LP (100 % sur une Moyen) quand la génération de colonnes converge ; par sous-gradient elle oscille et reste inutilisable.`]},
    {id: 'E5', title: 'E5 · Division en PLNE plus petits', q: 'Découper aide-t-il ? Faut-il un PLNE final ? Briser les symétries ?', tables: ['E5'],
     concl: [`Les régions seules : solution complète sur 5 des 8 instances du panel, à 7,8 % de la borne.`,
             `Avec le PLNE global final : 7 sur 8, à 0,1 % en médiane. Le recollage final est indispensable.`,
             `Sous-PLNE naïfs : bien moins souvent résolus (17 % des régions contre 44 % en compact) ; les indexer par tête aide un peu.`]},
    {id: 'E6', title: 'E6 · Symétries et boucles heuristiques', q: 'Briser la symétrie du naïf ? Enrichir le compact ?', tables: ['E6a', 'E6b'],
     concl: [`PLNE naïf : indexer les départs par leur tête (ou ordonner les têtes) fait passer de 4 à 7 preuves sur 12 Petit ; l'ordre simple « k ⇒ k−1 » ne suffit pas.`,
             `PLNE compact : les coupes faibles et le démarrage ne changent rien en 300 s. Les coupes fortes doublent les preuves du panel (4 sur 8 au lieu de 2) et portent la borne médiane à 100 %. Le fil LNS injecte des solutions (6 sur le panel) sans changer la borne.`]},
    {id: 'E7', title: 'E7 · Solutions initiales', q: 'Quelle heuristique pour démarrer ? Gain par rapport à l\'aléatoire ?', tables: ['E7a', 'E7b'], chart: 'e7',
     concl: [`Balayage et Voronoi réparé couvrent le mieux ; les économies donnent les réseaux les plus courts quand elles sont complètes. Les méthodes TDA ne dominent pas : les charges n'ont pas d'amas naturels.`,
             `Gain pour le PLNE : faible, Gurobi trouve seul une solution en 1 à 2 s. Un bon démarrage apporte surtout une solution complète sur les grosses instances (7/8 contre 5/8 sans démarrage). L'aléatoire n'apporte rien.`]},
    {id: 'E8', title: 'E8 · Branch-and-bound et branch-and-price', q: 'Que fait Gurobi de plus qu\'un B&B ? Le branch-and-price passe-t-il à l\'échelle ?', tables: ['E8a', 'E8b'],
     concl: [`B&B manuel : 1 Petit sur 12 en 300 s, 20 000 à 80 000 noeuds sans conclure ; Gurobi : 12 sur 12 en 1 à 11 s. Sans coupes, la borne ne permet presque aucun élagage.`,
             `Branch-and-price : 11 sur 12 Petit ; borne racine excellente quand elle converge (99,8 %), mais 99 % du temps part dans le pricing : trop lent au-delà de ~40 charges.`]},
    {id: 'E9', title: 'E9 · Algorithme final', q: 'Jusqu\'où va une combinaison de tout ce qui marche ?', tables: ['E9'],
     concl: [`Toutes les tailles sont traitées : 54/54 Petit et 33 Moyen prouvées, 8 infaisabilités en 0 s, 39 Grand sur 46 avec une solution complète certifiée, ~97 % de couverture sans violation sur les TrèsGrand.`,
             `Sur Moyen, autant de preuves que le compact seul : son apport est le passage à l'échelle, pas la preuve.`]},
    {id: 'E10', title: 'E10 · Attaque ciblée des instances non résolues', q: 'Avec 30 min et les coupes fortes, combien d\'instances de plus ?', tables: ['E10', 'E10b'], chart: 'e10',
     concl: [`Chaque instance non résolue reçoit 30 min : LNS multi-échelles, racine avec coupes fortes, élimination exacte d'arcs par coût réduit, PLNE global sur le modèle réduit. Les fiches (page « Instances difficiles ») détaillent ce qui bloquait et ce qui a marché.`,
             `Moyen : 10 sur 16 prouvées optimales en 2,5 à 24 min ; les 6 restantes (2 ou 4 sources, 38 à 62 charges) sont à 0,3-2,3 %.`,
             `Grand : première preuve (Grand_N500_S6_0.15_Ete, 12 min) ; écart médian divisé par deux (7,5 % → 3,7 %) sur les 24 Grand à 6 et 9 sources traitées.`,
             `En cours : les Grand à 3 sources et les TrèsGrand n'ont pas encore été attaquées (campagne interrompue par veilles et batterie).`]},
  ],
};
