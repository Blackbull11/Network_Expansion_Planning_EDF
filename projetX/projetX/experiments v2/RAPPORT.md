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

### Tableau E1. Voronoi + Steiner sur les 190 instances

| Classe | Instances | Libre : valides | Libre : violations moy. | Libre : violations max | dont L | dont P | dont source | dont n | Arrêté : couverture 100 % | Arrêté : couverture moy. (%) | Arrêté : couverture min (%) | Arrêté : violations | Temps max (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Petit | 54 | 17 | 1.1 | 4 | 37 | 25 | 0 | 0 | 41 | 97.8 | 81.8 | 0 | 0.6 |
| Moyen | 50 | 2 | 3.0 | 8 | 92 | 57 | 0 | 0 | 19 | 93.8 | 74.2 | 0 | 1.5 |
| Grand | 49 | 0 | 8.3 | 20 | 213 | 188 | 4 | 0 | 0 | 83.2 | 51.4 | 0 | 0.7 |
| TrèsGrand | 37 | 0 | 34.4 | 54 | 646 | 605 | 20 | 0 | 0 | 77.2 | 56.8 | 0 | 0.9 |

![E1](figures/E1_voronoi.png)

- **Sans contraintes,** les violations croissent avec la taille. Elles portent sur la longueur `L` et la puissance `P` des départs, presque jamais sur la capacité des sources, jamais sur le nombre de départs. Le réseau obtenu est **plus court que l'optimum** dans la moitié des cas (102 % de l'optimum en médiane sur les Petit) : il triche sur les limites.
- **Arrêté avant violation,** chaque départ s'arrête à la première charge qui le ferait déborder. La solution est toujours valide sur ce qu'elle couvre, mais la couverture tombe avec la taille, car une charge refusée par le départ le plus proche se retrouve trop loin des autres.

## 3. Expérience 2 : faisabilité par niveaux

### Tableau E2a. Instances prouvées infaisables par chaque niveau (chaque niveau évalué seul)

| Niveau | Réfutées / 216 | dont dans unfeasible/ (26) | dont parmi les 190 « utilisables » | Indécis | Temps moyen (s) | Temps max (s) |
|---|---|---|---|---|---|---|
| N1 | 7 | 7 | 0 | 0 | 0.000 | 0.000 |
| N1b | 17 | 9 | 8 | 0 | 0.000 | 0.000 |
| N2 | 19 | 19 | 0 | 0 | 0.035 | 0.250 |
| N3 | 26 | 26 | 0 | 0 | 0.008 | 0.060 |
| N3i | 26 | 26 | 0 | 0 | 0.006 | 0.063 |
| N3b | 17 | 9 | 8 | 108 | 0.077 | 0.829 |
| N4 | 21 | 21 | 0 | 9 | 11.639 | 165.247 |
| N5 | 34 | 26 | 8 | 0 | 1.428 | 9.754 |

Au total **34 instances sur 216 sont prouvées infaisables**, dont 8 parmi les 190 du dossier principal :

- `Grand_N600_S3_0.25_Hiver` : demande / offre = 0.93 avec 8 départs par source, mais 1.39 avec min(8, degré) départs (degrés des sources : [6, 5, 5])
- `Grand_N700_S3_0.15_Hiver` : demande / offre = 0.64 avec 8 départs par source, mais 1.40 avec min(8, degré) départs (degrés des sources : [4, 4, 3])
- `Grand_N700_S3_0.20_Hiver` : demande / offre = 0.88 avec 8 départs par source, mais 1.24 avec min(8, degré) départs (degrés des sources : [5, 7, 5])
- `TrèsGrand_N2000_S12_0.25_Hiver` : demande / offre = 0.78 avec 8 départs par source, mais 1.02 avec min(8, degré) départs (degrés des sources : [7, 6, 5, 4, 8, 6, 7, 6, 6, 7, 6, 5])
- `TrèsGrand_N3000_S12_0.20_Hiver` : demande / offre = 0.93 avec 8 départs par source, mais 1.26 avec min(8, degré) départs (degrés des sources : [6, 5, 7, 8, 8, 4, 6, 5, 5, 6, 5, 6])
- `TrèsGrand_N3000_S18_0.25_Hiver` : demande / offre = 0.79 avec 8 départs par source, mais 1.03 avec min(8, degré) départs (degrés des sources : [5, 6, 7, 6, 6, 7, 5, 6, 5, 7, 6, 6, 9, 8, 8, 6, 5, 4])
- `TrèsGrand_N4000_S12_0.15_Hiver` : demande / offre = 0.93 avec 8 départs par source, mais 1.16 avec min(8, degré) départs (degrés des sources : [7, 8, 6, 7, 5, 6, 6, 8, 7, 7, 5, 5])
- `TrèsGrand_N4000_S18_0.20_Hiver` : demande / offre = 0.83 avec 8 départs par source, mais 1.12 avec min(8, degré) départs (degrés des sources : [7, 4, 7, 5, 6, 5, 5, 7, 6, 5, 5, 8, 6, 7, 6, 6, 6, 6])

- **N1 (agrégé)** ne voit que 7 infaisabilités. **N1b**, le même test en limitant les départs d'une source à son **degré** dans le graphe, en voit 17, en 0 s. Les 8 nouvelles sont toutes en hiver et ont toutes une source de degré 3 à 7.
- **N2 (distance)** voit les 19 infaisabilités de portée. N3 et N3i (transport) n'ajoutent rien à N1 + N2. **N5** (relaxation continue du modèle compact) retrouve exactement les 34, ce qui confirme que N1b + N2 suffisent ici.
- Les tests locaux exacts par source (charges exclusives) et par paire de sources (N6g, 190 instances, ≤ 300 s chacune) ne trouvent **aucune** autre infaisabilité. Les 182 autres instances sont donc soit faisables (une solution complète a été trouvée pour 153 d'entre elles), soit d'infaisabilité « globale », non visible à l'échelle d'une ou deux sources.

## 4. Expérience 3 : PLNE naïf et compact, avec et sans démarrage

### Tableau E3. PLNE sur les 190 instances (taille croissante, 900 s, 3 threads, arrêt après 5 échecs)

| Variante | Lancées | Optimum prouvé | Limite de temps avec solution | Limite sans solution | Temps médian des preuves (s) | Plus grande instance prouvée (charges) | Écart médian des échecs (%) | Non atteintes |
|---|---|---|---|---|---|---|---|---|
| PLNE naïf | 18 | 13 | 5 | 0 | 229.7 | 12 | 6.5 | 172 |
| PLNE naïf + démarrage Voronoi | 18 | 13 | 5 | 0 | 255.6 | 12 | 7.6 | 172 |
| PLNE compact | 79 | 74 | 5 | 0 | 4.8 | 38 | 1.5 | 111 |
| PLNE compact + démarrage Voronoi | 79 | 74 | 5 | 0 | 5.8 | 38 | 1.4 | 111 |


- naive_ws contre naive, sur les 12 instances prouvées par les deux : temps médian × 1.18 (plus rapide sur 4, plus lent sur 8)
  - couverture moyenne du démarrage Voronoi : 98.2 % ; démarrage complet utilisé tel quel : 15 fois
- compact_ws contre compact, sur les 74 instances prouvées par les deux : temps médian × 1.05 (plus rapide sur 30, plus lent sur 44)
  - couverture moyenne du démarrage Voronoi : 97.0 % ; démarrage complet utilisé tel quel : 53 fois

![Profil E3](figures/E3_profil.png)

- **Le compact est 50 fois plus rapide** en médiane et va 3 fois plus loin en taille. Les causes sont détaillées dans [METHODES.md](METHODES.md) § 3 : beaucoup moins de variables, aucune symétrie entre départs, grands M serrés par la portée, graphe réduit.
- **Le démarrage partiel Voronoi n'aide pas.** Gurobi trouve seul une bonne solution en quelques secondes (E7b), et le démarrage ne renforce pas la borne, qui est ce qui manque.
- **Où le compact cale :** sur des instances à **2 sources** avec 30 à 38 charges. Chaque source y dessert une grande boule, et le découpage de ces charges en départs est combinatoire. Les instances à 4 ou 6 sources de même taille passent en quelques secondes.

![Difficulté du compact](figures/difficulte_compact.png)

## 5. Expérience 4 : bornes inférieures

### Tableau E4a. Bornes en % de l'optimum prouvé (médiane par classe, instances dont l'optimum est connu)

| Classe | Instances | LP naïf | LR1 par noeud | LP compact | LP compact + coupes de base | LP compact + toutes coupes | Voronoi libre (invalide) | LP + coupes : 10e centile | LP + coupes FORTES (E4c) | Temps coupes fortes (s, méd.) | Temps LP + coupes (s, méd.) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Petit | 54 | 53.3 | 45.8 | 56.0 | 84.4 | 97.9 | 102.3 | 92.6 | 97.9 | 0.1 | 0.5 |
| Moyen | 44 | 49.9 | 41.3 | 55.5 | 82.9 | 87.7 | 101.1 | 82.8 | 95.7 | 1.0 | 9.2 |
| Grand | 1 |  | 34.7 | 43.5 | 79.0 | 79.9 | 112.7 | 79.9 | 98.7 | 7.5 | 43.6 |
| TrèsGrand | 0 |  |  |  |  |  |  |  |  |  |  |


### Tableau E4b. Panel : relaxations lagrangiennes et génération de colonnes (% de la meilleure solution)

| Instance | LP compact | LP + coupes | LR1 | LR2 sous-gradient | LR2 itérations | Génération de colonnes | CG convergée | Temps CG (s) |
|---|---|---|---|---|---|---|---|---|
| Moyen_N150_S2_0.15_Ete | 40.0 | 91.0 | 28.4 | -39.4 | 14 | 100.0 | True | 217.5 |
| Moyen_N150_S2_0.20_Ete | 44.3 | 93.4 | 34.0 | -6.8 | 13 | 79.6 | False | 304.3 |
| Moyen_N150_S2_0.25_Ete | 42.4 | 92.6 | 35.4 | 44.4 | 18 | 95.2 | False | 302.0 |
| Moyen_N200_S2_0.25_Hiver | 67.7 | 90.3 | 42.9 | -164.1 | 13 | 43.8 | False | 304.9 |
| Moyen_N250_S6_0.25_Hiver | 65.1 | 87.6 | 53.7 | 51.7 | 20 | 99.0 | True | 236.2 |
| Grand_N500_S3_0.15_Hiver | 65.8 | 80.4 | 26.2 | -4472.8 | 12 | -947.9 | False | 316.0 |
| Grand_N600_S6_0.20_Ete | 46.8 | 78.8 | 35.4 | -224.8 | 7 | -115.4 | False | 314.6 |

![E4](figures/E4_bornes.png)

- **Le LP compact seul est faible** (~56 % de l'optimum) : il étale chaque charge sur plusieurs arcs fractionnaires. **Les coupes dirigées** (connexité) sont ce qui compte, à condition de poser la coupe **arrière** autour de chaque charge : 95,7 % en Moyen en 1 s (médiane), contre 87,7 % avec les seules coupes avant en 9 s. Les coupes de nombre de départs (puissance et longueur, sur les groupes de l'arbre H0) n'ajoutent presque rien une fois les coupes dirigées en place.
- **LR1 ≤ LP compact sur les 190 instances,** comme le prédit Geoffrion : son sous-problème a la propriété d'intégralité. Par sous-gradient, elle reste même nettement sous le LP (76 % du LP en médiane).
- **LR2 (par départ)** peut dépasser le LP, puisque chaque départ y respecte ses limites. Résolue par **génération de colonnes**, elle atteint 100 % sur une Moyen. Par **sous-gradient**, elle oscille et donne des bornes inutilisables (négatives) dans le même temps : le maître LP est un bien meilleur optimiseur du dual lagrangien.
- **Le Voronoi libre n'est pas une borne** (il dépasse l'optimum de 2 % en médiane en Petit) et pas une solution (il viole les limites). La comparaison montre seulement que les limites de départ coûtent peu en longueur : ce qui est dur, c'est de les respecter.

## 6. Expérience 5 : division en PLNE plus petits

### Tableau E5. Division en PLNE plus petits (panel de 8 instances, 300 s, 3 threads)

Écart = (J − meilleure borne connue) / J. Couverture = charges desservies par l'union des régions.

| Variante | Instances | Union complète | Couverture union moy. (%) | Régions résolues à l'optimum (%) | Temps des régions (s, méd.) | Solutions complètes | Optimum prouvé | Écart méd. (%) | Temps total (s, méd.) |
|---|---|---|---|---|---|---|---|---|---|
| régions compact | 8 | 5 | 96.0 | 43.9 | 60.3 | 5 | 0 | 5.0 | 61.6 |
| régions naïf | 8 | 2 | 89.0 | 17.1 | 90.3 | 2 | 0 | 7.1 | 91.4 |
| régions naïf sans symétrie | 8 | 3 | 94.3 | 17.1 | 90.2 | 3 | 0 | 9.2 | 91.6 |
| régions compact + PLNE final | 8 | 5 | 95.6 | 46.3 | 60.4 | 7 | 1 | 0.0 | 300.1 |
| régions naïf + PLNE final | 8 | 2 | 84.7 | 17.1 | 90.3 | 6 | 0 | 0.0 | 300.1 |
| régions naïf sans sym. + PLNE final | 8 | 3 | 90.7 | 17.1 | 90.3 | 6 | 0 | 0.0 | 300.1 |

- **Les régions seules** résolvent vite chaque sous-problème, mais leur union laisse des charges isolées à la frontière (3 instances sur 8 incomplètes) et coûte 7,8 % de plus que la borne. C'est une restriction : elle ne peut pas prouver l'optimum.
- **Le PLNE final global** recolle les frontières : 7 solutions complètes sur 8, écart médian 0,1 %.
- **Symétries :** les sous-PLNE naïfs sont beaucoup moins souvent résolus à l'optimum (17 % des régions contre 44 % en compact). Indexer les départs par leur tête aide un peu (3 unions complètes contre 2).

## 7. Expérience 6 : boucles heuristiques et brisure de symétrie

### Tableau E6a. PLNE naïf et brisure de symétrie (panel de 12 Petit, 300 s, 3 threads)

| Brisure de symétrie | Instances | Optimum prouvé | Temps méd. des preuves (s) | Écart final méd. (%) | Borne finale méd. (% meilleure sol.) | Noeuds méd. |
|---|---|---|---|---|---|---|
| aucune | 12 | 4 | 148.1 | 3.8 | 96.7 | 960.0 |
| order (k utilisé ⇒ k−1 utilisé) | 12 | 3 | 122.3 | 8.9 | 91.1 | 870.0 |
| lex (têtes ordonnées) | 12 | 7 | 111.8 | 0.0 | 100.0 | 1.0 |
| head (départ = sa tête) | 12 | 7 | 99.3 | 0.0 | 100.0 | 996.0 |

### Tableau E6b. PLNE compact enrichi, étape par étape (panel de 8 instances, 300 s, 3 threads)

| Étape | Instances | Optimum prouvé | Solution complète | J / meilleure connue (méd., %) | Borne / meilleure connue (méd., %) | Écart propre méd. (%) | Solutions injectées (total) | Temps méd. (s) |
|---|---|---|---|---|---|---|---|---|
| compact seul | 8 | 2 | 7 | 100.0 | 98.8 | 1.2 | 0 | 300.8 |
| + coupes racine (faibles) | 8 | 2 | 7 | 100.0 | 97.5 | 3.5 | 0 | 301.2 |
| + coupes faibles + démarrage | 8 | 1 | 7 | 100.0 | 97.3 | 2.7 | 0 | 300.1 |
| compact + coupes FORTES | 8 | 4 | 7 | 100.0 | 100.0 | 0.0 | 0 | 187.4 |
| coupes fortes + démarrage + boucle LNS | 8 | 4 | 7 | 100.0 | 100.0 | 0.0 | 6 | 208.8 |

- **Symétrie :** les variantes `lex` et `head` doublent presque les preuves (7 contre 4) et la borne atteint 100 % sur les instances prouvées. `order` seul est inutile, voire nuisible : il impose un ordre sans supprimer les permutations entre départs utilisés.
- **Enrichir le compact** (tableau E6b) : les coupes faibles et le démarrage n'apportent rien. Les coupes fortes doublent les preuves (4 sur 8). Le fil LNS injecte des solutions dans Gurobi par callback (6 injections sur le panel) ; il améliore la solution sur les grandes instances, mais ne change pas la borne, donc pas les preuves.

## 8. Expérience 7 : solutions initiales

### Tableau E7a. Algorithmes de solution initiale (182 instances non prouvées infaisables)

| Algorithme | Complètes Petit | Complètes Moyen | Complètes Grand | Complètes TrèsGrand | Couverture Petit (%) | Couverture Moyen (%) | Couverture Grand (%) | Couverture TrèsGrand (%) | J / meilleur, méd. (%) | Temps moy. max (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| mergetree | 43 | 16 | 5 | 0 | 96.8 | 94.3 | 89.2 | 82.8 | 19.5 | 6.0 |
| random | 35 | 11 | 0 | 0 | 96.1 | 89.0 | 80.0 | 67.6 | 82.7 | 0.3 |
| savings | 42 | 26 | 8 | 0 | 96.3 | 96.7 | 93.4 | 87.5 | 15.2 | 4.7 |
| sweep | 49 | 39 | 12 | 0 | 99.1 | 99.0 | 95.8 | 90.6 | 18.5 | 2.5 |
| tomato | 26 | 7 | 0 | 0 | 90.4 | 84.6 | 72.4 | 54.3 | 37.2 | 5.9 |
| voronoi | 52 | 30 | 11 | 0 | 99.8 | 98.4 | 93.4 | 90.9 | 31.5 | 0.7 |

### Tableau E7b. PLNE compact démarré par chaque algorithme (panel de 8 instances, 120 s, 3 threads)

| Démarrage | Instances | Optimum prouvé (120 s) | Couverture du démarrage (moy., %) | J final / meilleur (méd., %) | Solution complète à 120 s | Temps pour finir à 1 % (méd., s) | Première solution (méd., s) |
|---|---|---|---|---|---|---|---|
| none | 8 | 0 |  | 100.0 | 5 | 4.9 | 1.8 |
| random | 8 | 0 | 83.5 | 100.0 | 5 | 4.1 | 0.9 |
| voronoi | 8 | 0 | 95.7 | 100.0 | 7 | 3.9 | 0.7 |
| sweep | 8 | 0 | 96.7 | 100.0 | 7 | 3.4 | 0.8 |
| savings | 8 | 0 | 96.1 | 100.0 | 7 | 3.5 | 1.3 |
| mergetree | 8 | 0 | 90.4 | 100.0 | 6 | 3.9 | 1.7 |
| tomato | 8 | 0 | 69.8 | 100.0 | 6 | 5.2 | 1.9 |

- **Couverture :** le balayage (49 Petit, 39 Moyen, 12 Grand complètes) et le Voronoi réparé (52, 30, 11) dominent. Les économies (Clarke-Wright) donnent les solutions les plus courtes quand elles sont complètes. Aucun algorithme ne couvre entièrement une TrèsGrand.
- **TDA :** l'arbre de fusion H0 est un bon groupement géométrique, mais il regroupe par proximité sans regarder la **puissance**, d'où des groupes à découper ensuite. ToMATo trouve trop peu de modes : les charges sont réparties sans amas naturels, comme l'avait déjà vu l'expérience ToMATo du projet.
- **Gain pour le PLNE** (tableau E7b) : faible. Sans démarrage, Gurobi a une première solution en 1,8 s et finit à 1 % de la meilleure en 4,9 s ; avec le balayage, en 0,8 s et 3,4 s. Le seul gain net est sur les plus grosses instances, où un bon démarrage donne une solution complète (7 instances sur 8) que le PLNE seul ne trouve pas (5 sur 8).
- **Aléatoire :** 83 % de couverture moyenne et des réseaux 80 % plus longs. Il ne fait **pas** gagner le PLNE par rapport à aucun démarrage.

## 9. Expérience 8 : branch-and-bound et branch-and-price

### Tableau E8a. Branch-and-bound manuel, branch-and-cut de Gurobi et branch-and-price (12 Petit)

B&B manuel : 300 s, 1 thread. Gurobi : campagne E3 (900 s, 3 threads). Branch-and-price : 300 s, 3 threads.

| Instance | Charges | B&B manuel | Noeuds B&B | Gurobi B&C (compact) | Branch-and-price |
|---|---|---|---|---|---|
| Petit_N60_S1_0.15_Ete | 8 | aucune solution, borne 41 % | 59941 | optimal, 11.0 s | optimal, 18.7 s |
| Petit_N60_S1_0.25_Hiver | 15 | aucune solution, borne 45 % | 62440 | optimal, 6.0 s | optimal, 100.6 s |
| Petit_N60_S2_0.15_Ete | 8 | écart 27.9 % à 300 s | 24184 | optimal, 1.7 s | optimal, 1.1 s |
| Petit_N60_S2_0.20_Hiver | 12 | écart 39.8 % à 300 s | 44692 | optimal, 1.2 s | optimal, 2.8 s |
| Petit_N60_S2_0.25_Ete | 16 | écart 49.8 % à 300 s | 25109 | optimal, 1.9 s | optimal, 10.1 s |
| Petit_N60_S3_0.15_Ete | 8 | optimal, 136.5 s | 19394 | optimal, 0.9 s | optimal, 0.8 s |
| Petit_N60_S3_0.20_Hiver | 12 | écart 50.3 % à 300 s | 47631 | optimal, 1.4 s | optimal, 1.2 s |
| Petit_N60_S3_0.25_Ete | 16 | écart 46.9 % à 300 s | 55990 | optimal, 1.5 s | optimal, 1.6 s |
| Petit_N75_S1_0.15_Hiver | 11 | écart 48.0 % à 300 s | 52394 | optimal, 4.6 s | écart 3.6 % à 300 s |
| Petit_N75_S2_0.20_Ete | 16 | aucune solution, borne 57 % | 81133 | optimal, 2.4 s | optimal, 4.4 s |
| Petit_N75_S3_0.25_Hiver | 19 | écart 29.0 % à 300 s | 49416 | optimal, 3.4 s | optimal, 35.7 s |
| Petit_N90_S2_0.15_Ete | 14 | aucune solution, borne 45 % | 64265 | optimal, 6.0 s | optimal, 23.7 s |

### Tableau E8b. Branch-and-price sur le panel frontière (600 s, 3 threads)

| Instance | Statut B&P | Borne racine (% meilleure) | LP maître racine (%) | Racine convergée | Borne finale (%) | J (% meilleure) | Noeuds | Colonnes | Part du pricing (%) | Borne compact + coupes, 300 s (%) |
|---|---|---|---|---|---|---|---|---|---|---|
| Moyen_N150_S2_0.15_Ete | TIME_LIMIT | 99.8 | 100.0 | False | 99.8 | 100.0 | 1 | 125 | 99.4 | 100.0 |
| Moyen_N150_S2_0.20_Ete | TIME_LIMIT | 79.3 | 100.0 | False | 79.3 | 100.0 | 1 | 236 | 99.7 | 100.0 |
| Moyen_N150_S2_0.25_Ete | TIME_LIMIT | 95.8 | 98.1 | False | 95.8 | 100.0 | 1 | 290 | 99.5 | 98.2 |
| Moyen_N200_S2_0.25_Hiver | TIME_LIMIT | 55.8 | avec artificielles | False | 55.8 | 106.3 | 1 | 298 | 99.7 | 97.5 |
| Moyen_N250_S6_0.25_Hiver | TIME_LIMIT | 96.1 | 99.0 | False | 96.1 | 101.2 | 1 | 468 | 99.4 | 96.0 |
| Grand_N500_S3_0.15_Hiver | NO_SOLUTION | inutilisable | avec artificielles | False | inutilisable |  | 1 | 260 | 88.3 | 91.1 |
| Grand_N600_S6_0.20_Ete | TIME_LIMIT | inutilisable | avec artificielles | False | inutilisable | 120.9 | 1 | 680 | 96.1 | 88.0 |
| TrèsGrand_N2000_S12_0.15_Ete | NO_SOLUTION | inutilisable |  | False | inutilisable |  | 1 | 1572 | 36.2 |  |

- **B&B manuel contre Gurobi :** même arbre de branchement, mais Gurobi ajoute prétraitement, coupes et heuristiques primales. Sans coupes, la borne du LP compact (~56 %) ne permet presque aucun élagage : 20 000 à 80 000 nœuds sans conclure. C'est la démonstration directe que **la qualité de la relaxation fait tout**.
- **Branch-and-price :** sa borne est la plus forte (le maître ne mélange que des départs valides). Mais à la racine, 99 % du temps part dans le pricing, un PLNE par source dans une boule de 50 km. Sur les instances à 2 sources, cette boule contient 40 charges et 800 arcs, et la génération de colonnes ne converge pas en 600 s. Sur les Grand, les variables artificielles restent actives : la borne lagrangienne est alors inutilisable (négative).

## 10. Expérience 9 : l'algorithme final

### Tableau E9. Algorithme final sur les 190 instances (Petit/Moyen : 900 s ; Grand/TrèsGrand : 300 s ; 4 threads + 1 fil LNS)

| Classe | Instances | Optimalité prouvée | Infaisabilité prouvée | Quasi optimale (écart certifié ≤ 1 %), à prouver | Réalisable, écart certifié > 1 % | Partielle sans violation | Écart certifié méd. (%) | Écart certifié max (%) | Temps méd. (s) |
|---|---|---|---|---|---|---|---|---|---|
| Petit | 54 | 54 | 0 | 0 | 0 | 0 | 0.0 | 0.0 | 9.2 |
| Moyen | 50 | 33 | 0 | 13 | 4 | 0 | 0.0 | 2.3 | 388.7 |
| Grand | 49 | 0 | 3 | 3 | 36 | 7 | 4.5 | 20.4 | 303.6 |
| TrèsGrand | 37 | 0 | 5 | 0 | 2 | 30 | 24.0 | 25.2 | 309.1 |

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

### Tableau E10. Attaque ciblée des instances non résolues (30 min, 4 threads, 2 à 3 instances en parallèle)

| Classe | Attaquées | Optimum prouvé | Solution sans preuve | Sans solution complète | Solutions complètes nouvelles | Écart avant (méd., %) | Écart après (méd., %) | Temps des preuves (méd., min) | Arcs éliminés (méd., %) |
|---|---|---|---|---|---|---|---|---|---|
| Moyen | 16 | 10 | 6 | 0 | 0 | 2.6 | 0.0 | 8.3 | 0.2 |
| Grand | 46 | 1 | 41 | 4 | 3 | 9.6 | 4.0 | 12.1 | 0.0 |
| TrèsGrand | 32 | 0 | 7 | 23 | 5 | 36.4 | 11.1 |  | 0.0 |

Fiches détaillées de chaque instance : [FICHES_E10.md](FICHES_E10.md).


### Tableau E10b. Résultat de l'attaque, instance par instance

| Instance | Blocage | Avant | Après | J final | Temps (min) | Preuve |
|---|---|---|---|---|---|---|
| Moyen_N200_S2_0.15_Ete | borne et solution | 2.51 % | optimal | 193.06 | 8.91 | PLNE global sur le modèle réduit |
| Moyen_N250_S2_0.15_Ete | borne | 0.66 % | optimal | 196.41 | 2.51 | PLNE global sur le modèle réduit |
| Moyen_N250_S2_0.15_Hiver | borne et solution | 3.36 % | 0.85 % | 234.54 | 30.00 |  |
| Moyen_N250_S4_0.15_Hiver | borne | 0.63 % | optimal | 283.20 | 3.51 | PLNE global sur le modèle réduit |
| Moyen_N250_S6_0.15_Ete | borne et solution | 4.45 % | optimal | 365.69 | 6.88 | PLNE global sur le modèle réduit |
| Moyen_N200_S2_0.20_Ete | borne et solution | 2.75 % | optimal | 204.88 | 9.76 | PLNE global sur le modèle réduit |
| Moyen_N250_S2_0.20_Ete | borne et solution | 3.36 % | optimal | 220.77 | 12.42 | PLNE global sur le modèle réduit |
| Moyen_N250_S2_0.20_Hiver | borne et solution | 2.89 % | 1.15 % | 243.25 | 30.00 |  |
| Moyen_N250_S4_0.20_Ete | borne et solution | 1.98 % | optimal | 315.92 | 3.75 | PLNE global sur le modèle réduit |
| Moyen_N250_S4_0.20_Hiver | borne et solution | 1.33 % | optimal | 336.92 | 11.12 | PLNE global sur le modèle réduit |
| Moyen_N250_S2_0.25_Ete | borne et solution | 5.99 % | 2.31 % | 249.80 | 30.00 |  |
| Moyen_N250_S2_0.25_Hiver | borne et solution | 2.07 % | 0.32 % | 298.54 | 30.00 |  |
| Moyen_N250_S4_0.25_Ete | borne et solution | 3.49 % | 1.05 % | 363.24 | 30.00 |  |
| Moyen_N250_S4_0.25_Hiver | borne et solution | 2.22 % | 1.72 % | 376.41 | 30.00 |  |
| Moyen_N250_S6_0.25_Ete | borne et solution | 4.33 % | optimal | 485.51 | 23.71 | PLNE global sur le modèle réduit |
| Moyen_N250_S6_0.25_Hiver | borne | 0.97 % | optimal | 461.67 | 7.76 | PLNE global sur le modèle réduit |
| Grand_N500_S3_0.15_Hiver | borne et solution | 5.74 % | 4.04 % | 418.92 | 30.07 |  |
| Grand_N500_S6_0.15_Hiver | borne et solution | 7.14 % | 1.10 % | 492.01 | 30.16 |  |
| Grand_N500_S9_0.15_Hiver | borne et solution | 8.23 % | 3.32 % | 589.68 | 30.04 |  |
| Grand_N500_S3_0.15_Ete | borne et solution | 17.93 % | 5.23 % | 395.04 | 30.07 |  |
| Grand_N500_S6_0.15_Ete | borne et solution | 5.06 % | optimal | 451.87 | 12.10 | PLNE global sur le modèle réduit |
| Grand_N600_S3_0.15_Ete | borne et solution | 21.50 % | 5.36 % | 404.55 | 30.52 |  |
| Grand_N600_S3_0.15_Hiver | borne et solution | 8.76 % | 4.54 % | 415.58 | 30.67 |  |
| Grand_N600_S6_0.15_Ete | borne et solution | 15.38 % | 2.42 % | 526.94 | 30.05 |  |
| Grand_N600_S6_0.15_Hiver | borne et solution | 7.78 % | 4.01 % | 574.23 | 30.16 |  |
| Grand_N600_S9_0.15_Ete | borne et solution | 5.55 % | 0.90 % | 617.80 | 30.22 |  |
| Grand_N600_S9_0.15_Hiver | borne et solution | 8.43 % | 3.45 % | 657.14 | 30.07 |  |
| Grand_N500_S3_0.20_Ete | construction | couv. 99.0 % | 11.85 % | 483.00 | 30.04 |  |
| Grand_N500_S3_0.20_Hiver | construction | couv. 94.0 % | couv. 97.0 % |  | 30.20 |  |
| Grand_N500_S6_0.20_Ete | borne et solution | 10.08 % | 1.61 % | 545.91 | 30.39 |  |
| Grand_N500_S6_0.20_Hiver | borne et solution | 6.40 % | 0.80 % | 567.80 | 30.28 |  |
| Grand_N500_S9_0.20_Hiver | borne et solution | 7.55 % | 4.10 % | 726.20 | 30.55 |  |
| Grand_N700_S3_0.15_Ete | borne et solution | 21.39 % | 4.32 % | 406.20 | 30.12 |  |
| Grand_N700_S6_0.15_Ete | borne et solution | 17.38 % | 2.94 % | 574.11 | 30.05 |  |
| Grand_N700_S9_0.15_Ete | borne et solution | 15.94 % | 5.19 % | 723.49 | 30.02 |  |
| Grand_N700_S6_0.15_Hiver | borne et solution | 10.94 % | 5.20 % | 634.72 | 30.46 |  |
| Grand_N700_S9_0.15_Hiver | borne et solution | 11.42 % | 5.33 % | 736.11 | 30.35 |  |
| Grand_N600_S3_0.20_Ete | borne et solution | 17.51 % | 6.85 % | 461.67 | 30.15 |  |
| Grand_N600_S3_0.20_Hiver | construction | couv. 85.8 % | couv. 95.8 % |  | 30.21 |  |
| Grand_N600_S6_0.20_Ete | borne et solution | 3.58 % | 3.50 % | 614.67 | 30.67 |  |
| Grand_N600_S6_0.20_Hiver | borne et solution | 9.98 % | 5.10 % | 692.93 | 30.19 |  |
| Grand_N600_S9_0.20_Ete | borne et solution | 10.33 % | 4.05 % | 733.61 | 30.26 |  |
| Grand_N600_S9_0.20_Hiver | borne et solution | 6.40 % | 2.54 % | 750.33 | 30.64 |  |
| Grand_N500_S3_0.25_Ete | borne et solution | 25.54 % | 6.31 % | 481.83 | 30.59 |  |
| Grand_N500_S6_0.25_Ete | borne et solution | 11.53 % | 3.87 % | 624.30 | 30.02 |  |
| Grand_N500_S3_0.25_Hiver | construction | couv. 92.0 % | couv. 92.8 % |  | 30.21 |  |
| Grand_N500_S6_0.25_Hiver | borne et solution | 7.28 % | 3.39 % | 709.14 | 30.05 |  |
| Grand_N700_S3_0.20_Ete | construction | couv. 99.3 % | 11.10 % | 500.72 | 30.15 |  |
| Grand_N700_S6_0.20_Ete | borne et solution | 16.68 % | 6.83 % | 716.63 | 30.02 |  |
| Grand_N700_S6_0.20_Hiver | borne et solution | 8.26 % | 3.97 % | 722.50 | 30.05 |  |
| Grand_N700_S9_0.20_Ete | borne et solution | 9.62 % | 2.20 % | 800.25 | 30.63 |  |
| Grand_N700_S9_0.20_Hiver | borne et solution | 7.48 % | 3.62 % | 889.72 | 30.06 |  |
| Grand_N600_S3_0.25_Ete | borne et solution | 15.03 % | 3.74 % | 484.13 | 30.60 |  |
| Grand_N600_S6_0.25_Ete | borne et solution | 10.53 % | 3.43 % | 693.73 | 30.08 |  |
| Grand_N600_S6_0.25_Hiver | borne et solution | 7.21 % | 3.83 % | 785.07 | 30.01 |  |
| Grand_N600_S9_0.25_Ete | borne et solution | 7.39 % | 0.74 % | 807.90 | 30.13 |  |
| Grand_N600_S9_0.25_Hiver | borne et solution | 7.49 % | 4.01 % | 901.81 | 30.10 |  |
| Grand_N700_S6_0.25_Hiver | borne et solution | 7.41 % | 5.48 % | 875.99 | 30.17 |  |
| Grand_N700_S9_0.25_Hiver | borne et solution | 9.70 % | 5.55 % | 1045.13 | 30.15 |  |
| Grand_N700_S3_0.25_Ete | construction | couv. 98.9 % | 9.12 % | 574.89 | 30.56 |  |
| Grand_N700_S6_0.25_Ete | construction | couv. 99.4 % | couv. 99.4 % |  | 30.28 |  |
| Grand_N700_S9_0.25_Ete | borne et solution | 11.68 % | 4.52 % | 952.94 | 30.05 |  |
| TrèsGrand_N2000_S12_0.15_Ete | construction | couv. 99.3 % | couv. 99.3 % |  | 30.67 |  |
| TrèsGrand_N2000_S12_0.15_Hiver | construction | couv. 98.0 % | 6.36 % | 1625.86 | 30.42 |  |
| TrèsGrand_N2000_S15_0.15_Hiver | construction | couv. 99.3 % | couv. 99.7 % |  | 30.30 |  |
| TrèsGrand_N2000_S18_0.15_Ete | construction | couv. 99.7 % | couv. 99.7 % |  | 30.02 |  |
| TrèsGrand_N2000_S18_0.15_Hiver | construction | couv. 99.3 % | 6.83 % | 1890.52 | 30.26 |  |
| TrèsGrand_N2000_S12_0.20_Ete | construction | couv. 96.0 % | couv. 99.2 % |  | 30.67 |  |
| TrèsGrand_N2000_S12_0.20_Hiver | construction | couv. 95.0 % | couv. 96.8 % |  | 30.67 |  |
| TrèsGrand_N2000_S18_0.20_Hiver | construction | couv. 98.8 % | couv. 99.2 % |  | 30.19 |  |
| TrèsGrand_N3000_S12_0.15_Ete | borne et solution | 38.38 % | 13.61 % | 1830.90 | 30.04 |  |
| TrèsGrand_N3000_S12_0.15_Hiver | construction | couv. 96.2 % | couv. 99.1 % |  | 30.17 |  |
| TrèsGrand_N3000_S18_0.15_Ete | construction | couv. 99.1 % | couv. 99.6 % |  | 30.67 |  |
| TrèsGrand_N3000_S18_0.15_Hiver | construction | couv. 94.4 % | couv. 97.6 % |  | 30.69 |  |
| TrèsGrand_N2000_S12_0.25_Ete | construction | couv. 95.6 % | couv. 98.2 % |  | 30.67 |  |
| TrèsGrand_N2000_S15_0.25_Ete | construction | couv. 97.0 % | couv. 98.8 % |  | 30.01 |  |
| TrèsGrand_N2000_S18_0.25_Ete | construction | couv. 99.8 % | couv. 99.8 % |  | 30.24 |  |
| TrèsGrand_N2000_S18_0.25_Hiver | construction | couv. 99.4 % | 8.18 % | 2608.84 | 30.20 |  |
| TrèsGrand_N3000_S12_0.20_Ete | borne et solution | 34.37 % | 11.09 % | 2069.46 | 30.38 |  |
| TrèsGrand_N3000_S18_0.20_Ete | construction | couv. 97.2 % | couv. 99.0 % |  | 30.60 |  |
| TrèsGrand_N3000_S18_0.20_Hiver | construction | couv. 93.5 % | couv. 97.0 % |  | 32.40 |  |
| TrèsGrand_N4000_S12_0.15_Ete | construction | couv. 96.2 % | couv. 99.5 % |  | 33.96 |  |
| TrèsGrand_N4000_S15_0.15_Ete | construction | couv. 98.2 % | couv. 99.5 % |  | 38.64 |  |
| TrèsGrand_N4000_S15_0.15_Hiver |  | couv. 0.0 % | couv. 0.0 % |  | 39.51 |  |
| TrèsGrand_N4000_S18_0.15_Ete | construction | couv. 99.5 % | 17.49 % | 2723.45 | 36.52 |  |
| TrèsGrand_N4000_S18_0.15_Hiver |  | couv. 0.0 % | couv. 0.0 % |  | 39.51 |  |
| TrèsGrand_N3000_S12_0.25_Ete | construction | couv. 95.3 % | 16.47 % | 2531.79 | 30.52 |  |
| TrèsGrand_N3000_S18_0.25_Ete | construction | couv. 94.7 % | couv. 97.1 % |  | 30.67 |  |
| TrèsGrand_N4000_S12_0.20_Ete | construction | couv. 90.0 % | couv. 94.9 % |  | 30.67 |  |
| TrèsGrand_N4000_S15_0.20_Ete | construction | couv. 93.0 % | couv. 98.1 % |  | 30.67 |  |
| TrèsGrand_N4000_S18_0.20_Ete | construction | couv. 95.9 % | couv. 99.0 % |  | 31.79 |  |
| TrèsGrand_N4000_S12_0.25_Ete | construction | couv. 91.6 % | couv. 96.4 % |  | 34.88 |  |
| TrèsGrand_N4000_S15_0.25_Ete | construction | couv. 96.3 % | couv. 98.3 % |  | 30.06 |  |
| TrèsGrand_N4000_S18_0.25_Ete | construction | couv. 91.9 % | couv. 97.3 % |  | 35.51 |  |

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

### Instances non résolues : 83 sur 182 non prouvées infaisables

| Classe | Non résolues | Avec solution complète | Écart certifié méd. (%) | Écart certifié max (%) | Couverture max méd. sans solution complète (%) |
|---|---|---|---|---|---|
| Moyen | 6.0 | 6.0 | 1.1 | 2.3 | 100.0 |
| Grand | 45.0 | 41.0 | 4.0 | 11.8 | 100.0 |
| TrèsGrand | 32.0 | 7.0 | 11.1 | 17.5 | 99.2 |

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
