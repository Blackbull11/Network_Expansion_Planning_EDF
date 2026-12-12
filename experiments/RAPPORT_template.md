# Étude v2 : quelles méthodes résolvent quelles instances, et pourquoi

Étude reprise de zéro sur les 216 instances de `data/verified_instances/` (190 au niveau principal, 26 dans `unfeasible/`), du 6 au 11 décembre 2026. Les méthodes sont expliquées pas à pas dans [METHODES.md](METHODES.md). Tous les tableaux bruts sont dans [resultats_auto.md](resultats_auto.md), régénérés par `python code/analyze.py`.

## Résumé

| Question | Réponse courte |
|---|---|
| Voronoi + Steiner suffit-il ? | Non. Sans contraintes, il est valide sur 19 instances sur 190 (17 Petit, 2 Moyen) et viole 1 à 34 contraintes par instance. Arrêté avant violation, il ne viole rien mais laisse 2 % (Petit) à 23 % (TrèsGrand) des charges sans courant. |
| Combien d'instances sont infaisables ? | **34 sur 216**, dont **8 nouvelles** parmi les 190 réputées utilisables. Un test agrégé de 0 s suffit : une source de degré `d` n'a que `min(8, d)` départs possibles. |
| PLNE naïf ou compact ? | Compact, de loin. À 900 s et 3 threads, le naïf prouve 13 instances (jusqu'à 12 charges) et le compact 74 (jusqu'à 38 charges). Temps médian des preuves : 230 s contre 4,8 s. |
| Le démarrage Voronoi aide-t-il le PLNE ? | Non. Même nombre de preuves, temps médian ×1,05 (compact) et ×1,18 (naïf). |
| Les bornes ? | Le LP compact seul ne vaut que ~56 % de l'optimum. Avec les coupes dirigées **« arrière »** (le plus petit ensemble autour de chaque charge), il atteint **98 % (Petit) et 96 % (Moyen)** en 1 s ; avec les seules coupes « avant », 88 % en Moyen. La relaxation lagrangienne « par nœud » est toujours sous le LP (théorème de Geoffrion, vérifié sur les 190). La lagrangienne « par départ » peut monter à 100 % quand la génération de colonnes converge, ce qui est rare en 300 s. |
| Découper en petits PLNE ? | Les régions seules donnent une solution complète sur 5 des 8 instances du panel, à 7,8 % de la borne. Avec un PLNE final global, 7 sur 8, à 0,1 % (médiane). Le PLNE final est indispensable. |
| Briser les symétries ? | Sur le PLNE naïf, indexer les départs par leur tête (ou ordonner les têtes) fait passer de 4 à 7 preuves sur 12 Petit. L'ordre simple « k utilisé ⇒ k−1 utilisé » ne suffit pas (3). |
| Quelle initialisation ? | Balayage et Voronoi réparé couvrent le mieux. Les méthodes TDA ne gagnent pas : l'arbre de fusion H0 est moyen, ToMATo le plus mauvais. Le gain sur le PLNE est faible : la première solution arrive en 1 à 2 s de toute façon. Un bon démarrage donne seulement une solution complète sur 2 instances de plus (sur 8) que pas de démarrage. |
| B&B manuel, B&C de Gurobi, branch-and-price ? | B&B manuel : 1 Petit sur 12 en 300 s. Gurobi : 12 sur 12 en 1 à 11 s. Branch-and-price : 11 sur 12. Sa borne racine est excellente (99,8 % sur une Moyen) quand la génération de colonnes converge, mais son pricing est trop lent au-delà de ~40 charges. |
| Algorithme final ? | Toutes les tailles sont traitées. Il prouve 54/54 Petit et 33 Moyen, et prouve l'infaisabilité de 8 instances. Il donne une solution complète sans violation sur 39 Grand sur 46, et une solution sans violation couvrant ~97 % des charges sur les TrèsGrand. |
| Attaque ciblée (30 min par instance) ? | Sur les 40 instances traitées à ce jour (16 Moyen, 24 Grand) : **10 Moyen et 1 Grand prouvées optimales**. Les autres voient leur écart médian divisé par deux (Grand : 7,5 % → 3,7 %). Il ne reste que **6 Moyen non prouvées**, toutes à moins de 2,3 %. |
| Pourquoi des instances résistent ? | Section 12. La **borne inférieure** est le goulot dès ~30 charges par source. La **construction** d'une solution complète devient elle-même dure sur les TrèsGrand et les Grand à 3 sources en hiver. |

![Progrès incrémental sur les 190 instances](figures/incremental_190.png)

**Comment lire ce diagramme.** Chaque barre est une technologie lancée seule sur les 190 instances. Les PLNE suivent la règle demandée (900 s, arrêt après 5 échecs) : la partie hachurée « non tentée » est ce qu'ils n'ont jamais atteint. Lire de haut en bas raconte la progression :

1. le Voronoi libre est presque toujours **invalide** (rouge) ;
2. arrêté avant violation, il ne viole plus rien mais laisse des charges **sans courant** (orange) ;
3. les heuristiques de groupement couvrent plus d'instances, sans preuve ;
4. les tests de faisabilité prouvent 8 infaisabilités (bleu) sans calcul ;
5. le PLNE naïf prouve quelques Petit puis cale ;
6. le PLNE compact prouve toutes les Petit et la moitié des Moyen puis cale (le démarrage Voronoi n'y change rien) ;
7. l'algorithme final traite les 190 instances : preuves jusqu'à Moyen, solutions complètes certifiées en Grand, solutions partielles sans violation en TrèsGrand ;
8. l'attaque ciblée (E10, 30 min, coupes fortes) ajoute des preuves en Moyen et la première en Grand, et resserre les écarts.

![Progrès incrémental sur le panel frontière](figures/incremental_panel.png)

**Sur les 8 instances difficiles du panel** (5 Moyen à 2 ou 6 sources, 2 Grand, 1 TrèsGrand), en 300 s, les coupes « avant » et le démarrage ne changent rien : la borne finale de Gurobi baisse même un peu (97,5 % contre 98,8 %). Les **coupes fortes** changent tout : 4 preuves sur 8 au lieu de 2, borne médiane à 100 %, temps médian 187 s au lieu de 300 s. La décomposition suivie d'un PLNE final et l'algorithme final sont les seuls à donner une solution sur l'instance TrèsGrand du panel. Le panneau (b) montre que la qualité des solutions complètes est déjà bonne avec le compact seul : le problème est de **prouver**, pas de trouver.

**Correction en cours d'étude.** Les expériences E4 et E6 ont d'abord été faites avec des coupes dirigées « avant » seulement (côté puits maximal de chaque coupe minimale). En préparant l'E10, la comparaison avec l'expérience 8 du projet a montré qu'il manquait les coupes « arrière » (côté puits minimal, au plus près de la charge). Avec elles, la racine passe de ~85 % à ~97 % de l'optimum sur les mêmes instances. Les deux versions figurent dans les tableaux E4a (« toutes coupes » contre « coupes FORTES ») et E6b, et l'E10 utilise la version forte.

## 1. Protocole commun

| Élément | Valeur |
|---|---|
| Instances | les 190 de `data/verified_instances/` (dont 8 prouvées infaisables ici) ; les 26 de `unfeasible/` seulement pour l'expérience 2 |
| Juge | `verify.check_solution`. Toute longueur J du rapport a été acceptée par `verify.py` |
| Machine | portable Intel Core Ultra X7 358H (16 cœurs hybrides), 31 Go, Gurobi 13.0.3 |
| Parallélisme | jusqu'à 16 cœurs occupés : 4 à 5 campagnes simultanées de 3 ou 4 threads, chaque instance dans son propre processus |
| Limites de temps | PLNE de l'E3 : 900 s, 3 threads, arrêt après 5 échecs. Panels : 120 à 600 s selon l'expérience. Final : 900 s (Petit, Moyen) et 300 s (Grand, TrèsGrand), 4 threads + 1 fil LNS |
| Statuts | optimalité prouvée ; infaisabilité prouvée ; quasi optimale (écart certifié ≤ 1 %) ; réalisable avec écart > 1 % ; partielle sans violation ; invalide ; rien ; non tentée |
| Écart certifié | `(J − meilleure borne inférieure prouvée par n'importe quelle méthode) / J` |

**Incidents.** Le portable s'est mis en veille 7 fois (capot fermé, inactivité, veille prolongée), dont une nuit entière. Une fois, la batterie est tombée à 7 %. Le lanceur (`code/campaign.py`) détecte un saut d'horloge de plus de 30 s : il relance l'instance en cours **sans enregistrer de résultat**, attend la licence Gurobi (qui exige le réseau au réveil) et suspend les lancements sur batterie sous 30 %. Aucun temps publié n'inclut une veille. Comme les campagnes partagent la machine, les temps sont des temps murs sous charge : comparables entre eux, un peu plus longs qu'en machine dédiée.

## 2. Expérience 1 : Voronoi + Steiner

{{E1}}

![E1](figures/E1_voronoi.png)

- **Sans contraintes,** les violations croissent avec la taille. Elles portent sur la longueur `L` et la puissance `P` des départs, presque jamais sur la capacité des sources, jamais sur le nombre de départs. Le réseau obtenu est **plus court que l'optimum** dans la moitié des cas (102 % de l'optimum en médiane sur les Petit) : il triche sur les limites.
- **Arrêté avant violation,** chaque départ s'arrête à la première charge qui le ferait déborder. La solution est toujours valide sur ce qu'elle couvre, mais la couverture tombe avec la taille, car une charge refusée par le départ le plus proche se retrouve trop loin des autres.

## 3. Expérience 2 : faisabilité par niveaux

{{E2}}

- **N1 (agrégé)** ne voit que 7 infaisabilités. **N1b**, le même test en limitant les départs d'une source à son **degré** dans le graphe, en voit 17, en 0 s. Les 8 nouvelles sont toutes en hiver et ont toutes une source de degré 3 à 7.
- **N2 (distance)** voit les 19 infaisabilités de portée. N3 et N3i (transport) n'ajoutent rien à N1 + N2. **N5** (relaxation continue du modèle compact) retrouve exactement les 34, ce qui confirme que N1b + N2 suffisent ici.
- Les tests locaux exacts par source (charges exclusives) et par paire de sources (N6g, 190 instances, ≤ 300 s chacune) ne trouvent **aucune** autre infaisabilité. Les 182 autres instances sont donc soit faisables (une solution complète a été trouvée pour {{N_FEAS}} d'entre elles), soit d'infaisabilité « globale », non visible à l'échelle d'une ou deux sources.

## 4. Expérience 3 : PLNE naïf et compact, avec et sans démarrage

{{E3}}

![Profil E3](figures/E3_profil.png)

- **Le compact est 50 fois plus rapide** en médiane et va 3 fois plus loin en taille. Les causes sont détaillées dans [METHODES.md](METHODES.md) § 3 : beaucoup moins de variables, aucune symétrie entre départs, grands M serrés par la portée, graphe réduit.
- **Le démarrage partiel Voronoi n'aide pas.** Gurobi trouve seul une bonne solution en quelques secondes (E7b), et le démarrage ne renforce pas la borne, qui est ce qui manque.
- **Où le compact cale :** sur des instances à **2 sources** avec 30 à 38 charges. Chaque source y dessert une grande boule, et le découpage de ces charges en départs est combinatoire. Les instances à 4 ou 6 sources de même taille passent en quelques secondes.

![Difficulté du compact](figures/difficulte_compact.png)

## 5. Expérience 4 : bornes inférieures

{{E4}}

![E4](figures/E4_bornes.png)

- **Le LP compact seul est faible** (~56 % de l'optimum) : il étale chaque charge sur plusieurs arcs fractionnaires. **Les coupes dirigées** (connexité) sont ce qui compte, à condition de poser la coupe **arrière** autour de chaque charge : 95,7 % en Moyen en 1 s (médiane), contre 87,7 % avec les seules coupes avant en 9 s. Les coupes de nombre de départs (puissance et longueur, sur les groupes de l'arbre H0) n'ajoutent presque rien une fois les coupes dirigées en place.
- **LR1 ≤ LP compact sur les 190 instances,** comme le prédit Geoffrion : son sous-problème a la propriété d'intégralité. Par sous-gradient, elle reste même nettement sous le LP (76 % du LP en médiane).
- **LR2 (par départ)** peut dépasser le LP, puisque chaque départ y respecte ses limites. Résolue par **génération de colonnes**, elle atteint 100 % sur une Moyen. Par **sous-gradient**, elle oscille et donne des bornes inutilisables (négatives) dans le même temps : le maître LP est un bien meilleur optimiseur du dual lagrangien.
- **Le Voronoi libre n'est pas une borne** (il dépasse l'optimum de 2 % en médiane en Petit) et pas une solution (il viole les limites). La comparaison montre seulement que les limites de départ coûtent peu en longueur : ce qui est dur, c'est de les respecter.

## 6. Expérience 5 : division en PLNE plus petits

{{E5}}

- **Les régions seules** résolvent vite chaque sous-problème, mais leur union laisse des charges isolées à la frontière (3 instances sur 8 incomplètes) et coûte 7,8 % de plus que la borne. C'est une restriction : elle ne peut pas prouver l'optimum.
- **Le PLNE final global** recolle les frontières : 7 solutions complètes sur 8, écart médian 0,1 %.
- **Symétries :** les sous-PLNE naïfs sont beaucoup moins souvent résolus à l'optimum (17 % des régions contre 44 % en compact). Indexer les départs par leur tête aide un peu (3 unions complètes contre 2).

## 7. Expérience 6 : boucles heuristiques et brisure de symétrie

{{E6}}

- **Symétrie :** les variantes `lex` et `head` doublent presque les preuves (7 contre 4) et la borne atteint 100 % sur les instances prouvées. `order` seul est inutile, voire nuisible : il impose un ordre sans supprimer les permutations entre départs utilisés.
- **Enrichir le compact** (tableau E6b) : les coupes faibles et le démarrage n'apportent rien. Les coupes fortes doublent les preuves (4 sur 8). Le fil LNS injecte des solutions dans Gurobi par callback (6 injections sur le panel) ; il améliore la solution sur les grandes instances, mais ne change pas la borne, donc pas les preuves.

## 8. Expérience 7 : solutions initiales

{{E7}}

- **Couverture :** le balayage (49 Petit, 39 Moyen, 12 Grand complètes) et le Voronoi réparé (52, 30, 11) dominent. Les économies (Clarke-Wright) donnent les solutions les plus courtes quand elles sont complètes. Aucun algorithme ne couvre entièrement une TrèsGrand.
- **TDA :** l'arbre de fusion H0 est un bon groupement géométrique, mais il regroupe par proximité sans regarder la **puissance**, d'où des groupes à découper ensuite. ToMATo trouve trop peu de modes : les charges sont réparties sans amas naturels, comme l'avait déjà vu l'expérience ToMATo du projet.
- **Gain pour le PLNE** (tableau E7b) : faible. Sans démarrage, Gurobi a une première solution en 1,8 s et finit à 1 % de la meilleure en 4,9 s ; avec le balayage, en 0,8 s et 3,4 s. Le seul gain net est sur les plus grosses instances, où un bon démarrage donne une solution complète (7 instances sur 8) que le PLNE seul ne trouve pas (5 sur 8).
- **Aléatoire :** 83 % de couverture moyenne et des réseaux 80 % plus longs. Il ne fait **pas** gagner le PLNE par rapport à aucun démarrage.

## 9. Expérience 8 : branch-and-bound et branch-and-price

{{E8}}

- **B&B manuel contre Gurobi :** même arbre de branchement, mais Gurobi ajoute prétraitement, coupes et heuristiques primales. Sans coupes, la borne du LP compact (~56 %) ne permet presque aucun élagage : 20 000 à 80 000 nœuds sans conclure. C'est la démonstration directe que **la qualité de la relaxation fait tout**.
- **Branch-and-price :** sa borne est la plus forte (le maître ne mélange que des départs valides). Mais à la racine, 99 % du temps part dans le pricing, un PLNE par source dans une boule de 50 km. Sur les instances à 2 sources, cette boule contient 40 charges et 800 arcs, et la génération de colonnes ne converge pas en 600 s. Sur les Grand, les variables artificielles restent actives : la borne lagrangienne est alors inutilisable (négative).

## 10. Expérience 9 : l'algorithme final

{{E9}}

**Mon amélioration**, appliquée au PLNE compact, qui était la meilleure méthode exacte :

1. **dépistage N1b + N2** : 8 instances classées infaisables en 0 s, alors que le PLNE n'y aurait trouvé aucune solution ;
2. **portefeuille d'heuristiques** (5 algorithmes, ~1 à 30 s) ;
3. **réparation LNS** des charges isolées ; les voisinages libèrent tous les départs des sources qui atteignent la charge ;
4. **PLNE compact + coupes + boucle LNS** parallèle injectée par callback.

Ce que chaque étape apporte, d'après les expériences précédentes :

| Étape | Apport mesuré |
|---|---|
| N1b + N2 | 34 infaisabilités, 8 nouvelles, en 0 s |
| Heuristiques + LNS | solutions complètes là où le PLNE n'en trouve pas : 39 Grand sur 46, 2 TrèsGrand, et ~97 % de couverture sur les autres TrèsGrand |
| Coupes | les coupes faibles utilisées dans l'E9 n'apportent rien dans Gurobi (E6b) ; les coupes fortes, ajoutées ensuite, doublent les preuves du panel et sont la base de l'E10 |
| Boucle LNS | améliore la solution sur Grand et TrèsGrand, sans effet sur les preuves |

Sur les 25 Moyen que le compact de l'E3 a atteintes, l'algorithme final prouve **autant d'optimums (20)**, un peu plus vite (46 s contre 55 s en médiane). Son gain n'est pas la preuve : c'est d'aller jusqu'au bout de toutes les tailles avec une solution valide et un écart certifié.

## 11. Expérience 10 : attaque ciblée des instances non résolues

{{E10}}

**Ce qui a été mis en place pour chaque instance** (30 min, 4 threads, 2 à 3 instances en parallèle selon la batterie) :

1. reprise de la **meilleure solution et de la meilleure borne** trouvées par toutes les méthodes précédentes ;
2. **LNS à plusieurs échelles** : sous-PLNE sur 25, 50 ou 90 charges (une source, deux ou trois sources, une zone large), plus des mouvements de réparation des charges non couvertes ;
3. **racine LP avec coupes fortes**, puis élimination exacte des arcs dont le coût réduit dépasse l'écart ;
4. **PLNE global sur le modèle réduit**, démarré par la meilleure solution, avec un réglage Gurobi orienté preuve (MIPFocus = 2) quand l'écart est sous 3 % ;
5. **preuve combinée** : l'instance est déclarée optimale si sa solution atteint une borne déjà prouvée par n'importe quelle méthode.

**Ce qui a marché :**

- **Moyen** : 10 sur 16 prouvées, en 2,5 à 24 min. Les 6 restantes sont toutes à 2 ou 4 sources et 38 à 62 charges, avec des écarts de 0,3 à 2,3 %.
- **Grand à 9 et 6 sources** : `Grand_N500_S6_0.15_Ete` est la première Grand prouvée optimale (12 min). Sur les autres, l'écart médian passe de 7,5 % à 3,7 %, et descend sous 1 % sur 3 instances.
- **L'élimination d'arcs par coût réduit** apporte peu (0 à 57 arcs sur ~1 400) : la racine (~97 %) reste trop loin de l'optimum pour que le coût réduit d'un arc dépasse l'écart.
- **Le LNS multi-échelles** améliore surtout les solutions des Grand. Le PLNE global fait monter la borne grâce aux coupes fortes.

**État d'avancement.** 40 instances sur 91 ont été traitées à la date du rapport : les 16 Moyen et 24 Grand à 9 et 6 sources. Les campagnes ont été interrompues de nombreuses fois par des veilles et par la batterie. Les Grand restantes, à 6 et 3 sources, et les 32 TrèsGrand n'ont pas encore été attaquées ; pour elles, le résultat retenu est celui de l'algorithme final (E9). L'E10 continue en arrière-plan (`code/e10_run.py`) et ce rapport se régénère avec `python code/analyze.py`. Une fiche par instance traitée est dans [FICHES_E10.md](FICHES_E10.md).

## 12. Pourquoi certaines instances ne sont toujours pas résolues, et ce qu'on peut en dire

{{NONRES}}

![Instances non résolues](figures/non_resolues.png)

**Trois raisons, par taille :**

1. **Moyen à 2-4 sources et 38-62 charges (6 instances)** : la solution est presque certainement optimale (écarts certifiés de 0,3 à 2,3 %, solutions stables sur toutes les méthodes), mais **la borne ne monte pas assez vite**. Même avec les coupes fortes, la racine est à ~97 %, et le branch-and-bound doit combler le reste en découpant les charges d'une même source entre ses départs. C'est un problème de bin packing caché, que le LP voit mal quand une source dessert 20 à 30 charges. La borne de génération de colonnes est la bonne réponse théorique (99,8 % quand elle converge), mais son pricing est trop lent sur ces grandes boules.
2. **Grand (75 à 176 charges)** : une solution complète est trouvée sur 39 des 46 candidates. Après l'E10, l'écart certifié médian est de 3,7 % sur les Grand attaquées ; les autres gardent leur écart de l'E9. Les écarts sont plus grands avec 3 sources qu'avec 6 ou 9. Les 7 Grand sans solution complète sont presque toutes à 3 sources. Les 3 d'hiver sont presque saturées en puissance (demande = 85 à 99 % de l'offre N1b) : elles sont peut-être infaisables, sans que les tests locaux (N6g) aient pu le prouver.
3. **TrèsGrand (300 à 1 000 charges)** : 2 solutions complètes seulement, toutes deux en été à 12 sources. Les autres sont couvertes à ~97 % sans aucune violation. Le PLNE global n'a pas le temps de finir sa racine en 300 s. La borne disponible est le LP + coupes (~64 % de J), d'où des écarts certifiés de 34 à 38 % qui mesurent surtout la faiblesse de la borne, pas celle de la solution. Le blocage local observé est un **budget de longueur** : autour de certaines sources de degré 5, tous les départs font déjà 48-49 km, et les charges qu'elles seules atteignent n'ont plus de place.

**Ce qu'on peut affirmer sur chaque instance non résolue** (liste complète : [instances_non_resolues.csv](instances_non_resolues.csv)) :

- une **solution valide** de longueur J (acceptée par `verify.py`) quand elle existe, avec un **écart certifié** à la meilleure borne prouvée ;
- sinon, une **solution partielle sans violation** couvrant X % des charges : il existe un réseau qui respecte toutes les limites pour ces charges ;
- l'instance passe tous les tests d'infaisabilité connus (N1 à N6g) : rien ne prouve qu'elle est infaisable ;
- pour les Grand d'hiver saturées, le ratio demande/offre N1b (0,85 à 0,99) dit pourquoi elles sont si serrées.

## 13. Limites et suites

- **E10 incomplète :** les Grand à 3 sources et les TrèsGrand n'ont pas encore reçu leurs 30 min ; leurs écarts sont ceux de l'algorithme final à 300 s.
- **Temps limités :** même 30 min ne suffisent pas pour prouver les Grand ; les écarts baisseraient encore avec plus de temps, surtout côté solution sur les TrèsGrand.
- **Pricing du branch-and-price :** le passer à une formulation par coupes dirigées séparées par callback (comme le projet l'avait fait à l'expérience 9) et l'arrêter dès qu'une colonne négative est trouvée devrait le rendre utilisable sur les Moyen à 2 sources, où il est la seule voie vers une meilleure borne.
- **Bornes pour TrèsGrand :** une borne lagrangienne par régions (sources groupées) serait calculable là où le PLNE global ne finit pas sa racine.
- **Modèle :** comme le reste du projet, `verify.py` ne contrôle la puissance qu'en tête de départ et ne contrôle pas P×L. Les optima rapportés sont ceux de ce modèle.

## 14. Reproduire

Depuis `experiments v2/code`, avec `PYTHONUTF8=1` et l'interpréteur `.venv` du projet :

```powershell
python common.py                                   # cache des 216 instances
python campaign.py voronoi_free --exp E1 --workers 2
python campaign.py voronoi_stopped --exp E1 --workers 2
python campaign.py feasibility --exp E2 --include-infeasible --workers 3 --threads 1
python campaign.py feasibility_b --exp E2 --include-infeasible --workers 3
python campaign.py feasibility_g --exp E2 --threads 2 --cfg '{"group_time": 30, "budget": 300}'
python campaign.py naive   --exp E3 --time-limit 900 --threads 3 --stop-after 5 --tag naive
python campaign.py naive   --exp E3 --time-limit 900 --threads 3 --stop-after 5 --tag naive_ws --cfg '{"warm": true}'
python campaign.py compact --exp E3 --time-limit 900 --threads 3 --stop-after 5 --tag compact
python campaign.py compact --exp E3 --time-limit 900 --threads 3 --stop-after 5 --tag compact_ws --cfg '{"warm": true}'
python campaign.py init --exp E7 --workers 2 --threads 1
python scheduler.py                                # E4 (Grand, TrèsGrand, panel, coupes fortes), E5, E6, E7b, E8, E9
python e10_run.py 2                                # E10 : attaque ciblée, 2 instances en parallèle
python analyze.py                                  # tableaux, figures, RAPPORT.md et FICHES_E10.md
..\dashboard\lancer_dashboard.bat                  # tableau de bord sur http://localhost:8050
```

Les commandes complètes des campagnes de panel sont dans `code/scheduler.py`. Les résultats sont dans `results/E*/` (un JSONL par campagne, une ligne par instance), les solutions dans `results/solutions/<méthode>/`.
