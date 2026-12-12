### Tableau E1. Voronoi + Steiner sur les 190 instances

| Classe | Instances | Libre : valides | Libre : violations moy. | Libre : violations max | dont L | dont P | dont source | dont n | Arrêté : couverture 100 % | Arrêté : couverture moy. (%) | Arrêté : couverture min (%) | Arrêté : violations | Temps max (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Petit | 54 | 17 | 1.1 | 4 | 37 | 25 | 0 | 0 | 41 | 97.8 | 81.8 | 0 | 0.6 |
| Moyen | 50 | 2 | 3.0 | 8 | 92 | 57 | 0 | 0 | 19 | 93.8 | 74.2 | 0 | 1.5 |
| Grand | 49 | 0 | 8.3 | 20 | 213 | 188 | 4 | 0 | 0 | 83.2 | 51.4 | 0 | 0.7 |
| TrèsGrand | 37 | 0 | 34.4 | 54 | 646 | 605 | 20 | 0 | 0 | 77.2 | 56.8 | 0 | 0.9 |

![E1](figures/E1_voronoi.png)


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

### Tableau E3. PLNE sur les 190 instances (taille croissante, 900 s, 3 threads, arrêt après 5 échecs)

| Variante | Lancées | Optimum prouvé | Limite de temps avec solution | Limite sans solution | Temps médian des preuves (s) | Plus grande instance prouvée (charges) | Écart médian des échecs (%) | Non atteintes |
|---|---|---|---|---|---|---|---|---|
| PLNE naïf | 18 | 13 | 5 | 0 | 229.7 | 12 | 6.5 | 172 |
| PLNE naïf + démarrage Voronoi | 18 | 13 | 5 | 0 | 255.6 | 12 | 7.6 | 172 |
| PLNE compact | 79 | 74 | 5 | 0 | 4.8 | 38 | 1.5 | 111 |
| PLNE compact + démarrage Voronoi | 79 | 74 | 5 | 0 | 5.8 | 38 | 1.4 | 111 |

![E3](figures/E3_profil.png)

- naive_ws contre naive, sur les 12 instances prouvées par les deux : temps médian × 1.18 (plus rapide sur 4, plus lent sur 8)
  - couverture moyenne du démarrage Voronoi : 98.2 % ; démarrage complet utilisé tel quel : 15 fois
- compact_ws contre compact, sur les 74 instances prouvées par les deux : temps médian × 1.05 (plus rapide sur 30, plus lent sur 44)
  - couverture moyenne du démarrage Voronoi : 97.0 % ; démarrage complet utilisé tel quel : 53 fois

### Tableau E4a. Bornes en % de l'optimum prouvé (médiane par classe, instances dont l'optimum est connu)

| Classe | Instances | LP naïf | LR1 par noeud | LP compact | LP compact + coupes de base | LP compact + toutes coupes | Voronoi libre (invalide) | LP + coupes : 10e centile | LP + coupes FORTES (E4c) | Temps coupes fortes (s, méd.) | Temps LP + coupes (s, méd.) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Petit | 54 | 53.3 | 45.8 | 56.0 | 84.4 | 97.9 | 102.3 | 92.6 | 97.9 | 0.1 | 0.5 |
| Moyen | 44 | 49.9 | 41.3 | 55.5 | 82.9 | 87.7 | 101.1 | 82.8 | 95.7 | 1.0 | 9.2 |
| Grand | 1 |  | 34.7 | 43.5 | 79.0 | 79.9 | 112.7 | 79.9 | 98.7 | 7.5 | 43.6 |
| TrèsGrand | 0 |  |  |  |  |  |  |  |  |  |  |

![E4](figures/E4_bornes.png)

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

### Tableau E9. Algorithme final sur les 190 instances (Petit/Moyen : 900 s ; Grand/TrèsGrand : 300 s ; 4 threads + 1 fil LNS)

| Classe | Instances | Optimalité prouvée | Infaisabilité prouvée | Quasi optimale (écart certifié ≤ 1 %), à prouver | Réalisable, écart certifié > 1 % | Partielle sans violation | Écart certifié méd. (%) | Écart certifié max (%) | Temps méd. (s) |
|---|---|---|---|---|---|---|---|---|---|
| Petit | 54 | 54 | 0 | 0 | 0 | 0 | 0.0 | 0.0 | 9.2 |
| Moyen | 50 | 33 | 0 | 13 | 4 | 0 | 0.0 | 2.3 | 388.7 |
| Grand | 49 | 0 | 3 | 3 | 36 | 7 | 4.5 | 20.4 | 303.6 |
| TrèsGrand | 37 | 0 | 5 | 0 | 2 | 30 | 24.0 | 25.2 | 309.1 |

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

![incrémental 190](figures/incremental_190.png)

![incrémental panel](figures/incremental_panel.png)


### Instances non résolues : 83 sur 182 non prouvées infaisables

| Classe | Non résolues | Avec solution complète | Écart certifié méd. (%) | Écart certifié max (%) | Couverture max méd. sans solution complète (%) |
|---|---|---|---|---|---|
| Moyen | 6.0 | 6.0 | 1.1 | 2.3 | 100.0 |
| Grand | 45.0 | 41.0 | 4.0 | 11.8 | 100.0 |
| TrèsGrand | 32.0 | 7.0 | 11.1 | 17.5 | 99.2 |

![non résolues](figures/non_resolues.png)


![difficulté](figures/difficulte_compact.png)
