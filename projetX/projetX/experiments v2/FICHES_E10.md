# Fiches des instances difficiles (expérience 10)

Une fiche par instance attaquée : ce qui posait problème, ce qui a été fait, le temps et le résultat.
Toutes les longueurs J ont été acceptées par `verify.py`. Les étapes sont décrites dans [RAPPORT.md](RAPPORT.md) § 12.

### Moyen_N200_S2_0.15_Ete

- **Instance :** 30 charges, 2 sources (15.0 charges par source), Ete, ratio de puissance N1b = 0.09, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 193.06 km (compact), borne 188.21 (E3/compact_ws:LB), écart 2.51 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 193.06 | 188.21 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 203.0 | 193.06 |  | 11 sous-PLNE, 0 améliorations ; J 193.06 → 193.06, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 5/0/0.0, 50: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 206.3 |  | 180.78 | LP 144.99 → 180.78 avec 211 coupes (10 tours) ; 8 arcs sur 1146 éliminés (0.7 %) |
| PLNE global (modèle réduit) | 534.9 | 193.06 | 193.06 | statut Gurobi 2, 36868 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 193.0616 km** (PLNE global sur le modèle réduit), en 8.9 min.

### Moyen_N250_S2_0.15_Ete

- **Instance :** 38 charges, 2 sources (19.0 charges par source), Ete, ratio de puissance N1b = 0.26, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 196.41 km (compact), borne 195.12 (E3/compact_ws:LB), écart 0.66 %.
- **Ce qui posait problème :** borne : solution déjà à ≤ 1 % de la borne, il manque la preuve ; 19 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 196.41 | 195.12 | borne : solution déjà à ≤ 1 % de la borne, il manque la preuve ; 19 charges par source (grandes boules) |
| LNS multi-échelles | 126.1 | 196.41 |  | 6 sous-PLNE, 0 améliorations ; J 196.41 → 196.41, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 3/0/0.0, 50: 2/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 128.9 |  | 191.53 | LP 152.33 → 191.53 avec 383 coupes (17 tours) ; 48 arcs sur 1450 éliminés (3.3 %) |
| PLNE global (modèle réduit) | 150.6 | 196.41 | 196.41 | statut Gurobi 2, 1991 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 196.4096 km** (PLNE global sur le modèle réduit), en 2.5 min.

### Moyen_N250_S2_0.15_Hiver

- **Instance :** 38 charges, 2 sources (19.0 charges par source), Hiver, ratio de puissance N1b = 0.62, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 234.54 km (compact), borne 226.66 (E9/final_PM:LB), écart 3.36 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 19 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 234.54 | 226.66 | borne et solution : écart certifié > 1 % ; 19 charges par source (grandes boules) |
| LNS multi-échelles | 186.4 | 234.54 |  | 9 sous-PLNE, 0 améliorations ; J 234.54 → 234.54, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 4/0/0.0, 50: 4/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 197.1 |  | 221.82 | LP 188.25 → 221.82 avec 1067 coupes (100 tours) ; 1 arcs sur 1447 éliminés (0.1 %) |
| PLNE global (modèle réduit) | 1800.2 | 234.54 | 232.54 | statut Gurobi 9, 30950 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 234.54 km, borne 232.54, **écart certifié 0.85 %**, en 30.0 min.

### Moyen_N250_S4_0.15_Hiver

- **Instance :** 38 charges, 4 sources (9.5 charges par source), Hiver, ratio de puissance N1b = 0.26, chaque charge atteinte par 3.1 sources en moyenne (5 charges n'en ont qu'une).
- **État avant :** meilleure solution 283.20 km (compact), borne 281.40 (E9/final_PM:LB), écart 0.63 %.
- **Ce qui posait problème :** borne : solution déjà à ≤ 1 % de la borne, il manque la preuve.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 283.20 | 281.40 | borne : solution déjà à ≤ 1 % de la borne, il manque la preuve |
| LNS multi-échelles | 126.0 | 283.20 |  | 6 sous-PLNE, 0 améliorations ; J 283.20 → 283.20, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 3/0/0.0, 50: 2/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 134.7 |  | 275.15 | LP 232.80 → 275.15 avec 590 coupes (100 tours) ; 35 arcs sur 1413 éliminés (2.5 %) |
| PLNE global (modèle réduit) | 210.5 | 283.20 | 283.20 | statut Gurobi 2, 4218 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 283.1951 km** (PLNE global sur le modèle réduit), en 3.5 min.

### Moyen_N250_S6_0.15_Ete

- **Instance :** 38 charges, 6 sources (6.3 charges par source), Ete, ratio de puissance N1b = 0.06, chaque charge atteinte par 4.1 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 365.69 km (final), borne 349.42 (E9/final_PM:LB), écart 4.45 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 365.69 | 349.42 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 187.3 | 365.69 |  | 9 sous-PLNE, 0 améliorations ; J 365.69 → 365.69, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 4/0/0.0, 50: 4/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 198.5 |  | 342.82 | LP 274.09 → 342.82 avec 376 coupes (62 tours) ; 0 arcs sur 1359 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 413.0 | 365.69 | 365.69 | statut Gurobi 2, 46213 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** **optimum prouvé : 365.6851 km** (PLNE global sur le modèle réduit), en 6.9 min.

### Moyen_N200_S2_0.20_Ete

- **Instance :** 40 charges, 2 sources (20.0 charges par source), Ete, ratio de puissance N1b = 0.17, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 204.88 km (final), borne 199.24 (E9/final_PM:LB), écart 2.75 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 204.88 | 199.24 | borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules) |
| LNS multi-échelles | 187.7 | 204.88 |  | 9 sous-PLNE, 0 améliorations ; J 204.88 → 204.88, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 4/0/0.0, 50: 4/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 191.7 |  | 196.08 | LP 148.60 → 196.08 avec 277 coupes (11 tours) ; 13 arcs sur 1149 éliminés (1.1 %) |
| PLNE global (modèle réduit) | 585.4 | 204.88 | 204.88 | statut Gurobi 2, 52848 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 204.8763 km** (PLNE global sur le modèle réduit), en 9.8 min.

### Moyen_N250_S2_0.20_Ete

- **Instance :** 50 charges, 2 sources (25.0 charges par source), Ete, ratio de puissance N1b = 0.27, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 220.77 km (final), borne 213.35 (E9/final_PM:LB), écart 3.36 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 220.77 | 213.35 | borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 192.8 | 220.77 |  | 11 sous-PLNE, 0 améliorations ; J 220.77 → 220.77, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 7/0/0.0, 50: 3/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 196.9 |  | 211.68 | LP 170.70 → 211.68 avec 281 coupes (9 tours) ; 13 arcs sur 1446 éliminés (0.9 %) |
| PLNE global (modèle réduit) | 745.5 | 220.77 | 220.77 | statut Gurobi 2, 70599 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** **optimum prouvé : 220.7676 km** (PLNE global sur le modèle réduit), en 12.4 min.

### Moyen_N250_S2_0.20_Hiver

- **Instance :** 50 charges, 2 sources (25.0 charges par source), Hiver, ratio de puissance N1b = 0.58, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 243.25 km (final), borne 236.21 (E9/final_PM:LB), écart 2.89 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 243.25 | 236.21 | borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 190.7 | 243.25 |  | 11 sous-PLNE, 0 améliorations ; J 243.25 → 243.25, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 7/0/0.0, 50: 3/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 200.7 |  | 230.28 | LP 199.67 → 230.28 avec 798 coupes (100 tours) ; 10 arcs sur 1439 éliminés (0.7 %) |
| PLNE global (modèle réduit) | 1800.1 | 243.25 | 240.45 | statut Gurobi 9, 24705 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** solution 243.25 km, borne 240.45, **écart certifié 1.15 %**, en 30.0 min.

### Moyen_N250_S4_0.20_Ete

- **Instance :** 50 charges, 4 sources (12.5 charges par source), Ete, ratio de puissance N1b = 0.10, chaque charge atteinte par 3.1 sources en moyenne (6 charges n'en ont qu'une).
- **État avant :** meilleure solution 315.92 km (final), borne 309.66 (E9/final_PM:LB), écart 1.98 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 315.92 | 309.66 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 191.4 | 315.92 |  | 11 sous-PLNE, 0 améliorations ; J 315.92 → 315.92, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 7/0/0.0, 50: 3/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 193.9 |  | 308.17 | LP 255.25 → 308.17 avec 353 coupes (21 tours) ; 57 arcs sur 1400 éliminés (4.1 %) |
| PLNE global (modèle réduit) | 225.3 | 315.92 | 315.92 | statut Gurobi 2, 5272 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 315.9196 km** (PLNE global sur le modèle réduit), en 3.8 min.

### Moyen_N250_S4_0.20_Hiver

- **Instance :** 50 charges, 4 sources (12.5 charges par source), Hiver, ratio de puissance N1b = 0.33, chaque charge atteinte par 3.0 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** meilleure solution 336.92 km (final), borne 332.45 (E9/final_PM:LB), écart 1.33 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 336.92 | 332.45 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 191.9 | 336.92 |  | 11 sous-PLNE, 0 améliorations ; J 336.92 → 336.92, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 7/0/0.0, 50: 3/0/0.0, 90: 1/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 203.0 |  | 317.98 | LP 270.48 → 317.98 avec 972 coupes (100 tours) ; 2 arcs sur 1413 éliminés (0.1 %) |
| PLNE global (modèle réduit) | 666.9 | 336.92 | 336.92 | statut Gurobi 2, 18602 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 336.9216 km** (PLNE global sur le modèle réduit), en 11.1 min.

### Moyen_N250_S2_0.25_Ete

- **Instance :** 62 charges, 2 sources (31.0 charges par source), Ete, ratio de puissance N1b = 0.17, chaque charge atteinte par 2.0 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** meilleure solution 249.80 km (final), borne 234.83 (E9/final_PM:LB), écart 5.99 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 31 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 249.80 | 234.83 | borne et solution : écart certifié > 1 % ; 31 charges par source (grandes boules) |
| LNS multi-échelles | 202.3 | 249.80 |  | 11 sous-PLNE, 0 améliorations ; J 249.80 → 249.80, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 5/0/0.0, 50: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 205.8 |  | 232.51 | LP 189.21 → 232.51 avec 427 coupes (19 tours) ; 1 arcs sur 1444 éliminés (0.1 %) |
| PLNE global (modèle réduit) | 1800.2 | 249.80 | 244.03 | statut Gurobi 9, 91099 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 249.80 km, borne 244.03, **écart certifié 2.31 %**, en 30.0 min.

### Moyen_N250_S2_0.25_Hiver

- **Instance :** 62 charges, 2 sources (31.0 charges par source), Hiver, ratio de puissance N1b = 0.73, chaque charge atteinte par 2.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 298.54 km (final), borne 292.37 (E9/final_PM:LB), écart 2.07 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 31 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 298.54 | 292.37 | borne et solution : écart certifié > 1 % ; 31 charges par source (grandes boules) |
| LNS multi-échelles | 201.8 | 298.54 |  | 11 sous-PLNE, 0 améliorations ; J 298.54 → 298.54, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 5/0/0.0, 50: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 210.0 |  | 286.72 | LP 253.81 → 286.72 avec 603 coupes (73 tours) ; 5 arcs sur 1447 éliminés (0.3 %) |
| PLNE global (modèle réduit) | 1800.2 | 298.54 | 297.59 | statut Gurobi 9, 7724 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** solution 298.54 km, borne 297.59, **écart certifié 0.32 %**, en 30.0 min.

### Moyen_N250_S4_0.25_Ete

- **Instance :** 62 charges, 4 sources (15.5 charges par source), Ete, ratio de puissance N1b = 0.12, chaque charge atteinte par 3.1 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** meilleure solution 363.24 km (final), borne 350.54 (E9/final_PM:LB), écart 3.49 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 363.24 | 350.54 | borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules) |
| LNS multi-échelles | 202.7 | 363.24 |  | 11 sous-PLNE, 0 améliorations ; J 363.24 → 363.24, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 5/0/0.0, 50: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 208.3 |  | 341.95 | LP 297.89 → 341.95 avec 408 coupes (14 tours) ; 2 arcs sur 1415 éliminés (0.1 %) |
| PLNE global (modèle réduit) | 1800.3 | 363.24 | 359.43 | statut Gurobi 9, 103763 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 363.24 km, borne 359.43, **écart certifié 1.05 %**, en 30.0 min.

### Moyen_N250_S4_0.25_Hiver

- **Instance :** 62 charges, 4 sources (15.5 charges par source), Hiver, ratio de puissance N1b = 0.39, chaque charge atteinte par 3.1 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** meilleure solution 376.41 km (final), borne 368.03 (E9/final_PM:LB), écart 2.22 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 376.41 | 368.03 | borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules) |
| LNS multi-échelles | 201.6 | 376.41 |  | 11 sous-PLNE, 0 améliorations ; J 376.41 → 376.41, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 5/0/0.0, 50: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 213.6 |  | 347.24 | LP 315.69 → 347.24 avec 1218 coupes (100 tours) ; 0 arcs sur 1418 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1800.2 | 376.41 | 369.94 | statut Gurobi 9, 2630 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** solution 376.41 km, borne 369.94, **écart certifié 1.72 %**, en 30.0 min.

### Moyen_N250_S6_0.25_Ete

- **Instance :** 62 charges, 6 sources (10.3 charges par source), Ete, ratio de puissance N1b = 0.07, chaque charge atteinte par 4.1 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 485.51 km (final), borne 464.49 (E9/final_PM:LB), écart 4.33 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 485.51 | 464.49 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 202.9 | 485.51 |  | 11 sous-PLNE, 0 améliorations ; J 485.51 → 485.51, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 5/0/0.0, 50: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 209.2 |  | 454.53 | LP 404.05 → 454.53 avec 343 coupes (18 tours) ; 0 arcs sur 1366 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1422.9 | 485.51 | 485.51 | statut Gurobi 2, 87708 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** **optimum prouvé : 485.5131 km** (PLNE global sur le modèle réduit), en 23.7 min.

### Moyen_N250_S6_0.25_Hiver

- **Instance :** 62 charges, 6 sources (10.3 charges par source), Hiver, ratio de puissance N1b = 0.26, chaque charge atteinte par 4.1 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 461.67 km (compact_init), borne 457.20 (E9/final_PM:LB), écart 0.97 %.
- **Ce qui posait problème :** borne : solution déjà à ≤ 1 % de la borne, il manque la preuve.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 461.67 | 457.20 | borne : solution déjà à ≤ 1 % de la borne, il manque la preuve |
| LNS multi-échelles | 95.9 | 461.67 |  | 5 sous-PLNE, 0 améliorations ; J 461.67 → 461.67, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 2/0/0.0, 50: 3/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 107.4 |  | 429.60 | LP 399.77 → 429.60 avec 628 coupes (100 tours) ; 0 arcs sur 1365 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 465.9 | 461.67 | 461.67 | statut Gurobi 2, 30003 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 461.6690 km** (PLNE global sur le modèle réduit), en 7.8 min.

### Grand_N500_S3_0.15_Hiver

- **Instance :** 75 charges, 3 sources (25.0 charges par source), Hiver, ratio de puissance N1b = 0.62, chaque charge atteinte par 2.8 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 422.48 km (final), borne 398.24 (E6/cp_strong:LB), écart 5.74 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 422.48 | 398.24 | borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 584.9 | 418.92 |  | 25 sous-PLNE, 4 améliorations ; J 422.48 → 418.92, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/4/3.6, 50: 8/0/0.0, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 593.4 |  | 381.19 | LP 335.66 → 381.19 avec 539 coupes (21 tours) ; 0 arcs sur 2915 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1803.9 | 418.92 | 402.00 | statut Gurobi 9, 6897 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 418.92 km, borne 402.00, **écart certifié 4.04 %**, en 30.1 min.

### Grand_N500_S6_0.15_Hiver

- **Instance :** 75 charges, 6 sources (12.5 charges par source), Hiver, ratio de puissance N1b = 0.30, chaque charge atteinte par 3.9 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 492.01 km (final), borne 456.88 (E9/final_GT:LB), écart 7.14 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 492.01 | 456.88 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 543.6 | 492.01 |  | 24 sous-PLNE, 0 améliorations ; J 492.01 → 492.01, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 8/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 623.4 |  | 478.29 | LP 389.20 → 478.29 avec 1426 coupes (100 tours) ; 9 arcs sur 2901 éliminés (0.3 %) |
| PLNE global (modèle réduit) | 1809.7 | 492.01 | 486.57 | statut Gurobi 9, 1981 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** solution 492.01 km, borne 486.57, **écart certifié 1.10 %**, en 30.2 min.

### Grand_N500_S9_0.15_Hiver

- **Instance :** 75 charges, 9 sources (8.3 charges par source), Hiver, ratio de puissance N1b = 0.23, chaque charge atteinte par 4.2 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 591.70 km (final), borne 543.02 (E9/final_GT:LB), écart 8.23 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.4 | 591.70 | 543.02 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 543.0 | 589.68 |  | 24 sous-PLNE, 1 améliorations ; J 591.70 → 589.68, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 8/0/0.0, 90: 5/1/2.0 |
| LP racine + coupes + élimination par coût réduit | 596.7 |  | 548.49 | LP 463.55 → 548.49 avec 1197 coupes (100 tours) ; 0 arcs sur 2775 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1802.1 | 589.68 | 570.09 | statut Gurobi 9, 12567 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 589.68 km, borne 570.09, **écart certifié 3.32 %**, en 30.0 min.

### Grand_N500_S3_0.15_Ete

- **Instance :** 76 charges, 3 sources (25.3 charges par source), Ete, ratio de puissance N1b = 0.20, chaque charge atteinte par 2.6 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 400.97 km (final), borne 329.08 (E9/final_GT:LB), écart 17.93 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.0 | 400.97 | 329.08 | borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 541.3 | 400.97 |  | 24 sous-PLNE, 0 améliorations ; J 400.97 → 400.97, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 8/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 557.6 |  | 368.04 | LP 297.21 → 368.04 avec 820 coupes (20 tours) ; 0 arcs sur 2923 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1804.1 | 395.04 | 374.38 | statut Gurobi 9, 13338 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 395.04 km, borne 374.38, **écart certifié 5.23 %**, en 30.1 min.

### Grand_N500_S6_0.15_Ete

- **Instance :** 76 charges, 6 sources (12.7 charges par source), Ete, ratio de puissance N1b = 0.09, chaque charge atteinte par 3.9 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 451.87 km (final), borne 428.99 (E9/final_GT:LB), écart 5.06 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 451.87 | 428.99 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 544.1 | 451.87 |  | 24 sous-PLNE, 0 améliorations ; J 451.87 → 451.87, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 8/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 563.7 |  | 446.07 | LP 356.88 → 446.07 avec 656 coupes (21 tours) ; 115 arcs sur 2898 éliminés (4.0 %) |
| PLNE global (modèle réduit) | 726.1 | 451.87 | 451.87 | statut Gurobi 2, 2972 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** **optimum prouvé : 451.8675 km** (PLNE global sur le modèle réduit), en 12.1 min.

### Grand_N600_S3_0.15_Ete

- **Instance :** 90 charges, 3 sources (30.0 charges par source), Ete, ratio de puissance N1b = 0.30, chaque charge atteinte par 2.9 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 413.65 km (final), borne 324.74 (E9/final_GT:LB), écart 21.50 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 30 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 413.65 | 324.74 | borne et solution : écart certifié > 1 % ; 30 charges par source (grandes boules) |
| LNS multi-échelles | 545.8 | 408.58 |  | 23 sous-PLNE, 8 améliorations ; J 413.65 → 408.58, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/2/0.9, 50: 9/5/3.4, 90: 5/1/0.8 |
| LP racine + coupes + élimination par coût réduit | 572.5 |  | 379.06 | LP 289.54 → 379.06 avec 958 coupes (14 tours) ; 0 arcs sur 3521 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1831.1 | 404.55 | 382.88 | statut Gurobi 9, 6722 noeuds, 1 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 404.55 km, borne 382.88, **écart certifié 5.36 %**, en 30.5 min.

### Grand_N600_S3_0.15_Hiver

- **Instance :** 90 charges, 3 sources (30.0 charges par source), Hiver, ratio de puissance N1b = 0.60, chaque charge atteinte par 2.8 sources en moyenne (3 charges n'en ont qu'une).
- **État avant :** meilleure solution 415.58 km (final), borne 379.17 (E9/final_GT:LB), écart 8.76 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 30 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 415.58 | 379.17 | borne et solution : écart certifié > 1 % ; 30 charges par source (grandes boules) |
| LNS multi-échelles | 545.2 | 415.58 |  | 23 sous-PLNE, 0 améliorations ; J 415.58 → 415.58, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 9/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 586.1 |  | 378.49 | LP 334.34 → 378.49 avec 1488 coupes (100 tours) ; 0 arcs sur 3526 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 | 415.58 | 396.72 | statut Gurobi 9, 2283 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 415.58 km, borne 396.72, **écart certifié 4.54 %**, en 30.7 min.

### Grand_N600_S6_0.15_Ete

- **Instance :** 90 charges, 6 sources (15.0 charges par source), Ete, ratio de puissance N1b = 0.14, chaque charge atteinte par 3.5 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 529.87 km (final), borne 448.38 (E9/final_GT:LB), écart 15.38 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 529.87 | 448.38 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 547.8 | 527.24 |  | 23 sous-PLNE, 3 améliorations ; J 529.87 → 527.24, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 9/1/0.1, 90: 5/2/2.6 |
| LP racine + coupes + élimination par coût réduit | 590.7 |  | 505.66 | LP 404.30 → 505.66 avec 860 coupes (36 tours) ; 2 arcs sur 3507 éliminés (0.1 %) |
| PLNE global (modèle réduit) | 1803.1 | 526.94 | 514.20 | statut Gurobi 9, 20901 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 526.94 km, borne 514.20, **écart certifié 2.42 %**, en 30.1 min.

### Grand_N600_S6_0.15_Hiver

- **Instance :** 90 charges, 6 sources (15.0 charges par source), Hiver, ratio de puissance N1b = 0.38, chaque charge atteinte par 3.6 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 575.02 km (final), borne 530.31 (E9/final_GT:LB), écart 7.78 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 575.02 | 530.31 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 549.7 | 574.23 |  | 23 sous-PLNE, 3 améliorations ; J 575.02 → 574.23, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/1/0.5, 50: 9/1/0.2, 90: 5/1/0.2 |
| LP racine + coupes + élimination par coût réduit | 695.8 |  | 537.06 | LP 455.69 → 537.06 avec 2394 coupes (100 tours) ; 0 arcs sur 3498 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1809.6 | 574.23 | 551.21 | statut Gurobi 9, 1107 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 574.23 km, borne 551.21, **écart certifié 4.01 %**, en 30.2 min.

### Grand_N600_S9_0.15_Ete

- **Instance :** 90 charges, 9 sources (10.0 charges par source), Ete, ratio de puissance N1b = 0.07, chaque charge atteinte par 4.0 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** meilleure solution 617.80 km (final), borne 583.54 (E9/final_GT:LB), écart 5.55 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 617.80 | 583.54 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 546.1 | 617.80 |  | 23 sous-PLNE, 0 améliorations ; J 617.80 → 617.80, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 9/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 556.8 |  | 601.79 | LP 486.94 → 601.79 avec 717 coupes (15 tours) ; 7 arcs sur 3467 éliminés (0.2 %) |
| PLNE global (modèle réduit) | 1813.0 | 617.80 | 612.22 | statut Gurobi 9, 26600 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** solution 617.80 km, borne 612.22, **écart certifié 0.90 %**, en 30.2 min.

### Grand_N600_S9_0.15_Hiver

- **Instance :** 90 charges, 9 sources (10.0 charges par source), Hiver, ratio de puissance N1b = 0.23, chaque charge atteinte par 3.9 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 657.14 km (final), borne 601.73 (E9/final_GT:LB), écart 8.43 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 657.14 | 601.73 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 550.1 | 657.14 |  | 23 sous-PLNE, 0 améliorations ; J 657.14 → 657.14, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 9/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 647.0 |  | 617.55 | LP 532.73 → 617.55 avec 1784 coupes (100 tours) ; 0 arcs sur 3463 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1804.1 | 657.14 | 634.50 | statut Gurobi 9, 1951 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 657.14 km, borne 634.50, **écart certifié 3.45 %**, en 30.1 min.

### Grand_N500_S3_0.20_Ete

- **Instance :** 100 charges, 3 sources (33.3 charges par source), Ete, ratio de puissance N1b = 0.27, chaque charge atteinte par 2.6 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 518.12 | 387.72 | construction : aucune solution complète connue ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 811.8 | 483.00 |  | 28 sous-PLNE, 10 améliorations ; J 518.12 → 483.00, charges non couvertes 1 → 0 ; par échelle (k : essais, gains, km) 25: 9/4/25.4, 50: 10/5/1008.5, 90: 9/1/1.2 |
| LP racine + coupes + élimination par coût réduit | 823.0 |  | 418.62 | LP 358.04 → 418.62 avec 640 coupes (14 tours) ; 0 arcs sur 2922 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1802.3 | 483.00 | 425.77 | statut Gurobi 9, 6286 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 483.00 km, borne 425.77, **écart certifié 11.85 %**, en 30.0 min.

### Grand_N500_S3_0.20_Hiver

- **Instance :** 100 charges, 3 sources (33.3 charges par source), Hiver, ratio de puissance N1b = 0.85, chaque charge atteinte par 2.6 sources en moyenne (3 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 94.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.85) ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 516.41 | 505.05 | construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.85) ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 814.5 | couverture 97.0 % |  | 18 sous-PLNE, 10 améliorations ; J 516.41 → 561.21, charges non couvertes 6 → 3 ; par échelle (k : essais, gains, km) 25: 7/2/1.1, 50: 8/5/2922.1, 90: 3/3/32.0 |
| LP racine + coupes + élimination par coût réduit | 846.9 |  | 479.90 | LP 455.36 → 479.90 avec 1339 coupes (100 tours) ; 0 arcs sur 2923 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1811.8 |  | 518.45 | statut Gurobi 9, 2196 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 97.0 %, en 30.2 min.

### Grand_N500_S6_0.20_Ete

- **Instance :** 100 charges, 6 sources (16.7 charges par source), Ete, ratio de puissance N1b = 0.13, chaque charge atteinte par 4.1 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 545.91 km (final), borne 490.90 (E9/final_GT:LB), écart 10.08 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.4 | 545.91 | 490.90 | borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 565.7 | 545.91 |  | 24 sous-PLNE, 0 améliorations ; J 545.91 → 545.91, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 7/0/0.0, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 592.5 |  | 527.07 | LP 440.78 → 527.07 avec 831 coupes (22 tours) ; 3 arcs sur 2900 éliminés (0.1 %) |
| PLNE global (modèle réduit) | 1823.6 | 545.91 | 537.14 | statut Gurobi 9, 13187 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 545.91 km, borne 537.14, **écart certifié 1.61 %**, en 30.4 min.

### Grand_N500_S6_0.20_Hiver

- **Instance :** 100 charges, 6 sources (16.7 charges par source), Hiver, ratio de puissance N1b = 0.38, chaque charge atteinte par 3.7 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 571.39 km (final), borne 534.80 (E9/final_GT:LB), écart 6.40 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 571.39 | 534.80 | borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 563.1 | 567.80 |  | 24 sous-PLNE, 1 améliorations ; J 571.39 → 567.80, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 7/1/3.6, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 655.6 |  | 542.11 | LP 471.92 → 542.11 avec 2539 coupes (100 tours) ; 1 arcs sur 2895 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1816.8 | 567.80 | 563.23 | statut Gurobi 9, 2614 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 567.80 km, borne 563.23, **écart certifié 0.80 %**, en 30.3 min.

### Grand_N500_S9_0.20_Hiver

- **Instance :** 100 charges, 9 sources (11.1 charges par source), Hiver, ratio de puissance N1b = 0.31, chaque charge atteinte par 4.5 sources en moyenne (3 charges n'en ont qu'une).
- **État avant :** meilleure solution 726.20 km (final), borne 671.36 (E9/final_GT:LB), écart 7.55 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 726.20 | 671.36 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 562.5 | 726.20 |  | 24 sous-PLNE, 0 améliorations ; J 726.20 → 726.20, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 7/0/0.0, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 628.5 |  | 659.42 | LP 588.15 → 659.42 avec 893 coupes (100 tours) ; 0 arcs sur 2781 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1832.9 | 726.20 | 696.40 | statut Gurobi 9, 3075 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 726.20 km, borne 696.40, **écart certifié 4.10 %**, en 30.5 min.

### Grand_N700_S3_0.15_Ete

- **Instance :** 104 charges, 3 sources (34.7 charges par source), Ete, ratio de puissance N1b = 0.16, chaque charge atteinte par 2.7 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 413.33 km (final), borne 324.93 (E9/final_GT:LB), écart 21.39 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 35 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.0 | 413.33 | 324.93 | borne et solution : écart certifié > 1 % ; 35 charges par source (grandes boules) |
| LNS multi-échelles | 562.5 | 413.29 |  | 24 sous-PLNE, 1 améliorations ; J 413.33 → 413.29, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/1/0.0, 50: 7/0/0.0, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 623.6 |  | 386.46 | LP 284.09 → 386.46 avec 1347 coupes (17 tours) ; 0 arcs sur 4132 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1806.9 | 406.20 | 388.65 | statut Gurobi 9, 3810 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 406.20 km, borne 388.65, **écart certifié 4.32 %**, en 30.1 min.

### Grand_N700_S6_0.15_Ete

- **Instance :** 104 charges, 6 sources (17.3 charges par source), Ete, ratio de puissance N1b = 0.16, chaque charge atteinte par 3.8 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 577.08 km (final), borne 476.76 (E9/final_GT:LB), écart 17.38 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 577.08 | 476.76 | borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 560.3 | 574.35 |  | 24 sous-PLNE, 4 améliorations ; J 577.08 → 574.35, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/3/2.4, 50: 7/0/0.0, 90: 6/1/0.3 |
| LP racine + coupes + élimination par coût réduit | 596.2 |  | 551.26 | LP 415.05 → 551.26 avec 1195 coupes (22 tours) ; 1 arcs sur 4086 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1803.3 | 574.11 | 557.21 | statut Gurobi 9, 7457 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 574.11 km, borne 557.21, **écart certifié 2.94 %**, en 30.1 min.

### Grand_N700_S9_0.15_Ete

- **Instance :** 104 charges, 9 sources (11.6 charges par source), Ete, ratio de puissance N1b = 0.13, chaque charge atteinte par 3.7 sources en moyenne (11 charges n'en ont qu'une).
- **État avant :** meilleure solution 730.01 km (final), borne 613.68 (E9/final_GT:LB), écart 15.94 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 730.01 | 613.68 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 564.6 | 726.88 |  | 24 sous-PLNE, 4 améliorations ; J 730.01 → 726.88, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 7/2/1.8, 90: 6/2/1.3 |
| LP racine + coupes + élimination par coût réduit | 612.0 |  | 679.43 | LP 548.11 → 679.43 avec 823 coupes (17 tours) ; 0 arcs sur 4073 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1801.4 | 723.49 | 685.95 | statut Gurobi 9, 4804 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 723.49 km, borne 685.95, **écart certifié 5.19 %**, en 30.0 min.

### Grand_N700_S6_0.15_Hiver

- **Instance :** 105 charges, 6 sources (17.5 charges par source), Hiver, ratio de puissance N1b = 0.50, chaque charge atteinte par 3.8 sources en moyenne (3 charges n'en ont qu'une).
- **État avant :** meilleure solution 649.15 km (final), borne 578.16 (E9/final_GT:LB), écart 10.94 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 18 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 649.15 | 578.16 | borne et solution : écart certifié > 1 % ; 18 charges par source (grandes boules) |
| LNS multi-échelles | 566.4 | 640.40 |  | 24 sous-PLNE, 3 améliorations ; J 649.15 → 640.40, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/2/1.6, 50: 7/1/7.2, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 702.1 |  | 582.24 | LP 498.23 → 582.24 avec 2066 coupes (100 tours) ; 0 arcs sur 4102 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1827.3 | 634.72 | 601.72 | statut Gurobi 9, 1728 noeuds, 1 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 634.72 km, borne 601.72, **écart certifié 5.20 %**, en 30.5 min.

### Grand_N700_S9_0.15_Hiver

- **Instance :** 105 charges, 9 sources (11.7 charges par source), Hiver, ratio de puissance N1b = 0.27, chaque charge atteinte par 3.8 sources en moyenne (9 charges n'en ont qu'une).
- **État avant :** meilleure solution 741.19 km (final), borne 656.57 (E9/final_GT:LB), écart 11.42 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 741.19 | 656.57 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 564.5 | 741.19 |  | 24 sous-PLNE, 0 améliorations ; J 741.19 → 741.19, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 7/0/0.0, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 698.2 |  | 676.68 | LP 571.78 → 676.68 avec 2079 coupes (100 tours) ; 0 arcs sur 4049 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1821.1 | 736.11 | 696.85 | statut Gurobi 9, 1146 noeuds, 4 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 736.11 km, borne 696.85, **écart certifié 5.33 %**, en 30.4 min.

### Grand_N600_S3_0.20_Ete

- **Instance :** 120 charges, 3 sources (40.0 charges par source), Ete, ratio de puissance N1b = 0.55, chaque charge atteinte par 2.8 sources en moyenne (5 charges n'en ont qu'une).
- **État avant :** meilleure solution 465.05 km (final), borne 383.64 (E9/final_GT:LB), écart 17.51 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 40 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 465.05 | 383.64 | borne et solution : écart certifié > 1 % ; 40 charges par source (grandes boules) |
| LNS multi-échelles | 550.8 | 461.67 |  | 24 sous-PLNE, 4 améliorations ; J 465.05 → 461.67, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 11/4/3.4, 90: 4/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 572.3 |  | 425.63 | LP 343.01 → 425.63 avec 999 coupes (18 tours) ; 0 arcs sur 3521 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1809.1 | 461.67 | 430.04 | statut Gurobi 9, 10007 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 461.67 km, borne 430.04, **écart certifié 6.85 %**, en 30.2 min.

### Grand_N600_S3_0.20_Hiver

- **Instance :** 120 charges, 3 sources (40.0 charges par source), Hiver, ratio de puissance N1b = 0.99, chaque charge atteinte par 2.8 sources en moyenne (5 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 85.8 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.99) ; 40 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 542.14 | 605.75 | construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.99) ; 40 charges par source (grandes boules) |
| LNS multi-échelles | 846.0 | couverture 95.8 % |  | 21 sous-PLNE, 11 améliorations ; J 542.14 → 630.08, charges non couvertes 17 → 5 ; par échelle (k : essais, gains, km) 25: 11/5/2958.2, 50: 7/4/3007.9, 90: 3/2/5946.0 |
| LP racine + coupes + élimination par coût réduit | 905.0 |  | 572.95 | LP 552.59 → 572.95 avec 1494 coupes (100 tours) ; 0 arcs sur 3536 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1812.6 |  | 617.88 | statut Gurobi 9, 1824 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 95.8 %, en 30.2 min.

### Grand_N600_S6_0.20_Ete

- **Instance :** 120 charges, 6 sources (20.0 charges par source), Ete, ratio de puissance N1b = 0.15, chaque charge atteinte par 3.6 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** meilleure solution 614.67 km (compact_plus), borne 592.69 (E6/cp_strong_start_bl:LB), écart 3.58 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 614.67 | 592.69 | borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules) |
| LNS multi-échelles | 554.4 | 614.67 |  | 24 sous-PLNE, 0 améliorations ; J 614.67 → 614.67, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 11/0/0.0, 90: 4/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 598.0 |  | 587.46 | LP 480.72 → 587.46 avec 904 coupes (25 tours) ; 1 arcs sur 3500 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.3 | 614.67 | 593.16 | statut Gurobi 9, 5942 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 614.67 km, borne 593.16, **écart certifié 3.50 %**, en 30.7 min.

### Grand_N600_S6_0.20_Hiver

- **Instance :** 120 charges, 6 sources (20.0 charges par source), Hiver, ratio de puissance N1b = 0.53, chaque charge atteinte par 3.6 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 703.67 km (final), borne 633.43 (E9/final_GT:LB), écart 9.98 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.4 | 703.67 | 633.43 | borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules) |
| LNS multi-échelles | 555.8 | 698.95 |  | 24 sous-PLNE, 3 améliorations ; J 703.67 → 698.96, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/1/3.7, 50: 11/2/1.0, 90: 4/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 698.6 |  | 631.66 | LP 568.23 → 631.66 avec 2254 coupes (100 tours) ; 0 arcs sur 3502 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1811.3 | 692.93 | 657.59 | statut Gurobi 9, 1180 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 692.93 km, borne 657.59, **écart certifié 5.10 %**, en 30.2 min.

### Grand_N600_S9_0.20_Ete

- **Instance :** 120 charges, 9 sources (13.3 charges par source), Ete, ratio de puissance N1b = 0.10, chaque charge atteinte par 3.8 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 740.43 km (final), borne 663.96 (E9/final_GT:LB), écart 10.33 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 740.43 | 663.96 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 553.6 | 735.20 |  | 24 sous-PLNE, 5 améliorations ; J 740.43 → 735.20, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/1/0.2, 50: 11/2/0.2, 90: 4/2/4.8 |
| LP racine + coupes + élimination par coût réduit | 574.5 |  | 694.22 | LP 608.49 → 694.22 avec 765 coupes (14 tours) ; 0 arcs sur 3459 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1815.5 | 733.61 | 703.91 | statut Gurobi 9, 14674 noeuds, 2 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 733.61 km, borne 703.91, **écart certifié 4.05 %**, en 30.3 min.

### Grand_N600_S9_0.20_Hiver

- **Instance :** 120 charges, 9 sources (13.3 charges par source), Hiver, ratio de puissance N1b = 0.30, chaque charge atteinte par 3.9 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 752.92 km (final), borne 704.74 (E9/final_GT:LB), écart 6.40 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 %.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 752.92 | 704.74 | borne et solution : écart certifié > 1 % |
| LNS multi-échelles | 552.4 | 750.33 |  | 24 sous-PLNE, 3 améliorations ; J 752.92 → 750.33, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/0/0.0, 50: 11/3/2.6, 90: 4/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 653.4 |  | 713.95 | LP 634.17 → 713.95 avec 1865 coupes (100 tours) ; 0 arcs sur 3462 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1838.5 | 750.33 | 731.25 | statut Gurobi 9, 1857 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 750.33 km, borne 731.25, **écart certifié 2.54 %**, en 30.6 min.

### Grand_N500_S3_0.25_Ete

- **Instance :** 124 charges, 3 sources (41.3 charges par source), Ete, ratio de puissance N1b = 0.36, chaque charge atteinte par 2.8 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** meilleure solution 567.17 km (final), borne 422.33 (E9/final_GT:LB), écart 25.54 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 41 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 567.17 | 422.33 | borne et solution : écart certifié > 1 % ; 41 charges par source (grandes boules) |
| LNS multi-échelles | 580.3 | 497.13 |  | 25 sous-PLNE, 9 améliorations ; J 567.17 → 497.13, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/3/30.1, 50: 10/4/38.3, 90: 5/2/1.6 |
| LP racine + coupes + élimination par coût réduit | 589.4 |  | 440.97 | LP 402.64 → 440.97 avec 627 coupes (12 tours) ; 0 arcs sur 2927 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1835.6 | 481.83 | 451.41 | statut Gurobi 9, 13698 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 481.83 km, borne 451.41, **écart certifié 6.31 %**, en 30.6 min.

### Grand_N500_S6_0.25_Ete

- **Instance :** 124 charges, 6 sources (20.7 charges par source), Ete, ratio de puissance N1b = 0.17, chaque charge atteinte par 4.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 628.29 km (final), borne 555.83 (E9/final_GT:LB), écart 11.53 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 21 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 628.29 | 555.83 | borne et solution : écart certifié > 1 % ; 21 charges par source (grandes boules) |
| LNS multi-échelles | 583.6 | 628.29 |  | 25 sous-PLNE, 0 améliorations ; J 628.29 → 628.29, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/0/0.0, 50: 10/0/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 605.6 |  | 592.02 | LP 509.66 → 592.02 avec 787 coupes (21 tours) ; 0 arcs sur 2906 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1801.1 | 624.30 | 600.11 | statut Gurobi 9, 11992 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 624.30 km, borne 600.11, **écart certifié 3.87 %**, en 30.0 min.

### Grand_N500_S3_0.25_Hiver

- **Instance :** 125 charges, 3 sources (41.7 charges par source), Hiver, ratio de puissance N1b = 0.93, chaque charge atteinte par 2.6 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 92.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.93) ; 42 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 570.84 | 569.29 | construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.93) ; 42 charges par source (grandes boules) |
| LNS multi-échelles | 824.8 | couverture 92.8 % |  | 18 sous-PLNE, 7 améliorations ; J 570.84 → 579.51, charges non couvertes 10 → 9 ; par échelle (k : essais, gains, km) 25: 8/2/0.8, 50: 6/1/0.2, 90: 4/4/990.3 |
| LP racine + coupes + élimination par coût réduit | 866.1 |  | 537.19 | LP 514.62 → 537.19 avec 1277 coupes (100 tours) ; 0 arcs sur 2928 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1812.9 |  | 583.46 | statut Gurobi 9, 1947 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 92.8 %, en 30.2 min.

### Grand_N500_S6_0.25_Hiver

- **Instance :** 125 charges, 6 sources (20.8 charges par source), Hiver, ratio de puissance N1b = 0.49, chaque charge atteinte par 3.9 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 714.29 km (final), borne 662.31 (E9/final_GT:LB), écart 7.28 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 21 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 714.29 | 662.31 | borne et solution : écart certifié > 1 % ; 21 charges par source (grandes boules) |
| LNS multi-échelles | 582.5 | 710.19 |  | 25 sous-PLNE, 4 améliorations ; J 714.29 → 710.19, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/0/0.0, 50: 10/3/3.1, 90: 5/1/1.0 |
| LP racine + coupes + élimination par coût réduit | 674.0 |  | 654.31 | LP 592.56 → 654.31 avec 1821 coupes (100 tours) ; 0 arcs sur 2897 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1802.9 | 709.14 | 685.11 | statut Gurobi 9, 2395 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 709.14 km, borne 685.11, **écart certifié 3.39 %**, en 30.0 min.

### Grand_N700_S3_0.20_Ete

- **Instance :** 140 charges, 3 sources (46.7 charges par source), Ete, ratio de puissance N1b = 0.48, chaque charge atteinte par 2.7 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.3 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 47 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.9 | 563.39 | 392.45 | construction : aucune solution complète connue ; 47 charges par source (grandes boules) |
| LNS multi-échelles | 835.8 | 506.00 |  | 37 sous-PLNE, 13 améliorations ; J 563.39 → 506.00, charges non couvertes 1 → 0 ; par échelle (k : essais, gains, km) 25: 18/4/1018.7, 50: 11/6/19.2, 90: 8/3/19.5 |
| LP racine + coupes + élimination par coût réduit | 877.8 |  | 441.94 | LP 352.89 → 441.94 avec 1321 coupes (25 tours) ; 0 arcs sur 4121 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1809.2 | 500.72 | 445.16 | statut Gurobi 9, 1849 noeuds, 1 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 500.72 km, borne 445.16, **écart certifié 11.10 %**, en 30.2 min.

### Grand_N700_S6_0.20_Ete

- **Instance :** 140 charges, 6 sources (23.3 charges par source), Ete, ratio de puissance N1b = 0.20, chaque charge atteinte par 3.6 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** meilleure solution 739.65 km (final), borne 616.26 (E9/final_GT:LB), écart 16.68 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 23 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 739.65 | 616.26 | borne et solution : écart certifié > 1 % ; 23 charges par source (grandes boules) |
| LNS multi-échelles | 577.7 | 730.93 |  | 24 sous-PLNE, 5 améliorations ; J 739.65 → 730.93, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/1/0.1, 50: 8/3/3.1, 90: 6/1/5.5 |
| LP racine + coupes + élimination par coût réduit | 647.6 |  | 661.22 | LP 551.16 → 661.22 avec 1075 coupes (21 tours) ; 0 arcs sur 4100 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1801.1 | 716.63 | 667.72 | statut Gurobi 9, 7145 noeuds, 7 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 716.63 km, borne 667.72, **écart certifié 6.83 %**, en 30.0 min.

### Grand_N700_S6_0.20_Hiver

- **Instance :** 140 charges, 6 sources (23.3 charges par source), Hiver, ratio de puissance N1b = 0.55, chaque charge atteinte par 3.8 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** meilleure solution 731.83 km (final), borne 671.37 (E9/final_GT:LB), écart 8.26 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 23 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.4 | 731.83 | 671.37 | borne et solution : écart certifié > 1 % ; 23 charges par source (grandes boules) |
| LNS multi-échelles | 581.7 | 722.61 |  | 24 sous-PLNE, 4 améliorations ; J 731.83 → 722.61, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/2/2.0, 50: 8/2/7.2, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 740.3 |  | 673.14 | LP 612.38 → 673.14 avec 1759 coupes (100 tours) ; 0 arcs sur 4092 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1803.2 | 722.50 | 693.83 | statut Gurobi 9, 900 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 722.50 km, borne 693.83, **écart certifié 3.97 %**, en 30.1 min.

### Grand_N700_S9_0.20_Ete

- **Instance :** 140 charges, 9 sources (15.6 charges par source), Ete, ratio de puissance N1b = 0.09, chaque charge atteinte par 3.5 sources en moyenne (16 charges n'en ont qu'une).
- **État avant :** meilleure solution 803.26 km (final), borne 726.00 (E9/final_GT:LB), écart 9.62 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 803.26 | 726.00 | borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules) |
| LNS multi-échelles | 581.2 | 802.52 |  | 24 sous-PLNE, 2 améliorations ; J 803.26 → 802.52, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/1/0.2, 50: 8/0/0.0, 90: 6/1/0.5 |
| LP racine + coupes + élimination par coût réduit | 624.0 |  | 773.00 | LP 669.07 → 773.00 avec 971 coupes (19 tours) ; 0 arcs sur 4063 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1837.6 | 800.25 | 782.67 | statut Gurobi 9, 7261 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 800.25 km, borne 782.67, **écart certifié 2.20 %**, en 30.6 min.

### Grand_N700_S9_0.20_Hiver

- **Instance :** 140 charges, 9 sources (15.6 charges par source), Hiver, ratio de puissance N1b = 0.43, chaque charge atteinte par 4.0 sources en moyenne (9 charges n'en ont qu'une).
- **État avant :** meilleure solution 898.72 km (final), borne 831.52 (E9/final_GT:LB), écart 7.48 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 898.72 | 831.52 | borne et solution : écart certifié > 1 % ; 16 charges par source (grandes boules) |
| LNS multi-échelles | 578.5 | 889.72 |  | 24 sous-PLNE, 3 améliorations ; J 898.72 → 889.72, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/2/6.4, 50: 8/1/2.6, 90: 6/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 752.2 |  | 830.56 | LP 743.43 → 830.56 avec 2248 coupes (100 tours) ; 0 arcs sur 4061 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1803.3 | 889.72 | 857.53 | statut Gurobi 9, 1136 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 889.72 km, borne 857.53, **écart certifié 3.62 %**, en 30.1 min.

### Grand_N600_S3_0.25_Ete

- **Instance :** 150 charges, 3 sources (50.0 charges par source), Ete, ratio de puissance N1b = 0.25, chaque charge atteinte par 2.9 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** meilleure solution 490.65 km (final), borne 416.88 (E9/final_GT:LB), écart 15.03 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 50 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 490.65 | 416.88 | borne et solution : écart certifié > 1 % ; 50 charges par source (grandes boules) |
| LNS multi-échelles | 540.9 | 487.90 |  | 24 sous-PLNE, 3 améliorations ; J 490.65 → 487.90, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/1/2.4, 50: 8/2/0.3, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 559.2 |  | 461.45 | LP 383.11 → 461.45 avec 1104 coupes (16 tours) ; 0 arcs sur 3528 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1835.9 | 484.13 | 466.00 | statut Gurobi 9, 14393 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 484.13 km, borne 466.00, **écart certifié 3.74 %**, en 30.6 min.

### Grand_N600_S6_0.25_Ete

- **Instance :** 150 charges, 6 sources (25.0 charges par source), Ete, ratio de puissance N1b = 0.22, chaque charge atteinte par 4.0 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 697.32 km (final), borne 623.87 (E9/final_GT:LB), écart 10.53 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.4 | 697.32 | 623.87 | borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 545.4 | 695.42 |  | 24 sous-PLNE, 6 améliorations ; J 697.32 → 695.42, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/1/0.6, 50: 8/4/1.3, 90: 5/1/0.1 |
| LP racine + coupes + élimination par coût réduit | 587.6 |  | 661.42 | LP 575.48 → 661.42 avec 1175 coupes (17 tours) ; 0 arcs sur 3505 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1805.1 | 693.73 | 669.93 | statut Gurobi 9, 5569 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 693.73 km, borne 669.93, **écart certifié 3.43 %**, en 30.1 min.

### Grand_N600_S6_0.25_Hiver

- **Instance :** 150 charges, 6 sources (25.0 charges par source), Hiver, ratio de puissance N1b = 0.56, chaque charge atteinte par 3.7 sources en moyenne (1 charges n'en ont qu'une).
- **État avant :** meilleure solution 787.67 km (final), borne 730.91 (E9/final_GT:LB), écart 7.21 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 787.67 | 730.91 | borne et solution : écart certifié > 1 % ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 542.9 | 785.07 |  | 24 sous-PLNE, 2 améliorations ; J 787.67 → 785.07, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/1/0.3, 50: 8/1/2.3, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 679.3 |  | 724.14 | LP 658.86 → 724.14 avec 2097 coupes (100 tours) ; 0 arcs sur 3505 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1800.5 | 785.07 | 755.01 | statut Gurobi 9, 1897 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 785.07 km, borne 755.01, **écart certifié 3.83 %**, en 30.0 min.

### Grand_N600_S9_0.25_Ete

- **Instance :** 150 charges, 9 sources (16.7 charges par source), Ete, ratio de puissance N1b = 0.11, chaque charge atteinte par 4.0 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 808.86 km (final), borne 749.12 (E9/final_GT:LB), écart 7.39 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 808.86 | 749.12 | borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 543.0 | 807.90 |  | 24 sous-PLNE, 2 améliorations ; J 808.86 → 807.90, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/1/0.5, 50: 8/1/0.4, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 572.4 |  | 793.47 | LP 687.64 → 793.47 avec 1047 coupes (16 tours) ; 12 arcs sur 3470 éliminés (0.3 %) |
| PLNE global (modèle réduit) | 1807.9 | 807.90 | 801.95 | statut Gurobi 9, 9593 noeuds, 0 solutions LNS injectées, MIPFocus 2 |

- **Résultat :** solution 807.90 km, borne 801.95, **écart certifié 0.74 %**, en 30.1 min.

### Grand_N600_S9_0.25_Hiver

- **Instance :** 150 charges, 9 sources (16.7 charges par source), Hiver, ratio de puissance N1b = 0.37, chaque charge atteinte par 3.9 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 903.12 km (final), borne 835.44 (E9/final_GT:LB), écart 7.49 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 903.12 | 835.44 | borne et solution : écart certifié > 1 % ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 542.2 | 902.31 |  | 24 sous-PLNE, 3 améliorations ; J 903.12 → 902.31, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 11/0/0.0, 50: 8/2/0.6, 90: 5/1/0.2 |
| LP racine + coupes + élimination par coût réduit | 686.7 |  | 841.62 | LP 758.80 → 841.62 avec 2624 coupes (100 tours) ; 0 arcs sur 3456 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1805.8 | 901.81 | 865.68 | statut Gurobi 9, 1169 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 901.81 km, borne 865.68, **écart certifié 4.01 %**, en 30.1 min.

### Grand_N700_S6_0.25_Hiver

- **Instance :** 175 charges, 6 sources (29.2 charges par source), Hiver, ratio de puissance N1b = 0.64, chaque charge atteinte par 3.8 sources en moyenne (5 charges n'en ont qu'une).
- **État avant :** meilleure solution 876.79 km (final), borne 811.79 (E9/final_GT:LB), écart 7.41 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 29 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.3 | 876.79 | 811.79 | borne et solution : écart certifié > 1 % ; 29 charges par source (grandes boules) |
| LNS multi-échelles | 549.1 | 876.72 |  | 23 sous-PLNE, 2 améliorations ; J 876.79 → 876.72, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/1/0.0, 50: 9/1/0.0, 90: 5/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 738.2 |  | 792.62 | LP 745.66 → 792.62 avec 2816 coupes (100 tours) ; 0 arcs sur 4095 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1810.4 | 875.99 | 828.01 | statut Gurobi 9, 1538 noeuds, 2 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 875.99 km, borne 828.01, **écart certifié 5.48 %**, en 30.2 min.

### Grand_N700_S9_0.25_Hiver

- **Instance :** 175 charges, 9 sources (19.4 charges par source), Hiver, ratio de puissance N1b = 0.47, chaque charge atteinte par 3.6 sources en moyenne (22 charges n'en ont qu'une).
- **État avant :** meilleure solution 1056.38 km (final), borne 953.91 (E9/final_GT:LB), écart 9.70 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 19 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.4 | 1056.38 | 953.91 | borne et solution : écart certifié > 1 % ; 19 charges par source (grandes boules) |
| LNS multi-échelles | 547.6 | 1045.62 |  | 23 sous-PLNE, 7 améliorations ; J 1056.38 → 1045.62, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/2/2.2, 50: 9/4/7.4, 90: 5/1/1.1 |
| LP racine + coupes + élimination par coût réduit | 739.9 |  | 943.91 | LP 875.18 → 943.91 avec 2280 coupes (100 tours) ; 0 arcs sur 4070 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1809.2 | 1045.13 | 987.11 | statut Gurobi 9, 1215 noeuds, 2 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 1045.13 km, borne 987.11, **écart certifié 5.55 %**, en 30.2 min.

### Grand_N700_S3_0.25_Ete

- **Instance :** 176 charges, 3 sources (58.7 charges par source), Ete, ratio de puissance N1b = 0.45, chaque charge atteinte par 2.8 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 98.9 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 59 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.7 | 677.09 | 481.37 | construction : aucune solution complète connue ; 59 charges par source (grandes boules) |
| LNS multi-échelles | 824.0 | 585.92 |  | 34 sous-PLNE, 17 améliorations ; J 677.09 → 585.92, charges non couvertes 2 → 0 ; par échelle (k : essais, gains, km) 25: 17/7/1008.3, 50: 10/6/1071.1, 90: 7/4/11.8 |
| LP racine + coupes + élimination par coût réduit | 852.6 |  | 518.14 | LP 447.39 → 518.14 avec 1124 coupes (23 tours) ; 0 arcs sur 4127 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1833.9 | 574.89 | 522.46 | statut Gurobi 9, 2530 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 574.89 km, borne 522.46, **écart certifié 9.12 %**, en 30.6 min.

### Grand_N700_S6_0.25_Ete

- **Instance :** 176 charges, 6 sources (29.3 charges par source), Ete, ratio de puissance N1b = 0.23, chaque charge atteinte par 4.1 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.4 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 29 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 895.59 | 703.34 | construction : aucune solution complète connue ; 29 charges par source (grandes boules) |
| LNS multi-échelles | 813.8 | couverture 99.4 % |  | 19 sous-PLNE, 9 améliorations ; J 895.59 → 808.21, charges non couvertes 1 → 1 ; par échelle (k : essais, gains, km) 25: 10/1/4.0, 50: 5/5/20.2, 90: 4/3/63.2 |
| LP racine + coupes + élimination par coût réduit | 832.7 |  | 741.16 | LP 642.72 → 741.16 avec 1169 coupes (17 tours) ; 0 arcs sur 4083 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1816.9 |  | 747.97 | statut Gurobi 9, 6603 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.4 %, en 30.3 min.

### Grand_N700_S9_0.25_Ete

- **Instance :** 176 charges, 9 sources (19.6 charges par source), Ete, ratio de puissance N1b = 0.14, chaque charge atteinte par 3.8 sources en moyenne (19 charges n'en ont qu'une).
- **État avant :** meilleure solution 962.16 km (final), borne 849.73 (E9/final_GT:LB), écart 11.68 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.2 | 962.16 | 849.73 | borne et solution : écart certifié > 1 % ; 20 charges par source (grandes boules) |
| LNS multi-échelles | 549.0 | 952.94 |  | 23 sous-PLNE, 5 améliorations ; J 962.16 → 952.94, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 9/1/0.1, 50: 9/3/8.6, 90: 5/1/0.5 |
| LP racine + coupes + élimination par coût réduit | 586.7 |  | 900.65 | LP 797.03 → 900.65 avec 843 coupes (11 tours) ; 0 arcs sur 4072 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1802.9 | 952.94 | 909.85 | statut Gurobi 9, 2861 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 952.94 km, borne 909.85, **écart certifié 4.52 %**, en 30.0 min.

### TrèsGrand_N2000_S12_0.15_Ete

- **Instance :** 300 charges, 12 sources (25.0 charges par source), Ete, ratio de puissance N1b = 0.20, chaque charge atteinte par 4.8 sources en moyenne (6 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.3 % (compact_plus).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.8 | 1659.45 | 1344.99 | construction : aucune solution complète connue ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 816.3 | couverture 99.3 % |  | 19 sous-PLNE, 6 améliorations ; J 1659.45 → 1589.51, charges non couvertes 2 → 2 ; par échelle (k : essais, gains, km) 25: 10/1/0.8, 50: 5/2/4.0, 90: 4/3/65.2 |
| LP racine + coupes + élimination par coût réduit | 1168.4 |  | 1364.87 | LP 1125.27 → 1364.87 avec 1707 coupes (6 tours) ; 0 arcs sur 11731 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.1 |  | 1379.89 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.3 %, en 30.7 min.

### TrèsGrand_N2000_S12_0.15_Hiver

- **Instance :** 300 charges, 12 sources (25.0 charges par source), Hiver, ratio de puissance N1b = 0.71, chaque charge atteinte par 4.9 sources en moyenne (6 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 98.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.9 | 1812.83 | 1402.82 | construction : aucune solution complète connue ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 820.0 | 1634.36 |  | 35 sous-PLNE, 22 améliorations ; J 1812.83 → 1634.37, charges non couvertes 6 → 0 ; par échelle (k : essais, gains, km) 25: 19/9/5004.2, 50: 9/6/1087.3, 90: 7/7/86.9 |
| LP racine + coupes + élimination par coût réduit | 1258.4 |  | 1484.01 | LP 1292.80 → 1484.01 avec 2973 coupes (36 tours) ; 0 arcs sur 11718 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1825.3 | 1625.86 | 1522.41 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 1625.86 km, borne 1522.41, **écart certifié 6.36 %**, en 30.4 min.

### TrèsGrand_N2000_S15_0.15_Hiver

- **Instance :** 300 charges, 15 sources (20.0 charges par source), Hiver, ratio de puissance N1b = 0.49, chaque charge atteinte par 5.1 sources en moyenne (7 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.3 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 20 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.5 | 2144.95 | 1533.33 | construction : aucune solution complète connue ; 20 charges par source (grandes boules) |
| LNS multi-échelles | 814.8 | couverture 99.7 % |  | 19 sous-PLNE, 4 améliorations ; J 2144.95 → 2091.34, charges non couvertes 2 → 1 ; par échelle (k : essais, gains, km) 25: 10/1/4.8, 50: 5/2/1009.3, 90: 4/1/39.5 |
| LP racine + coupes + élimination par coût réduit | 1253.9 |  | 1609.57 | LP 1401.24 → 1609.57 avec 3527 coupes (39 tours) ; 0 arcs sur 11606 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1818.1 |  | 1646.21 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.7 %, en 30.3 min.

### TrèsGrand_N2000_S18_0.15_Ete

- **Instance :** 300 charges, 18 sources (16.7 charges par source), Ete, ratio de puissance N1b = 0.17, chaque charge atteinte par 4.4 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.7 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 2183.76 | 1441.62 | construction : aucune solution complète connue ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 815.2 | couverture 99.7 % |  | 19 sous-PLNE, 3 améliorations ; J 2183.76 → 2142.75, charges non couvertes 1 → 1 ; par échelle (k : essais, gains, km) 25: 10/1/2.6, 50: 5/1/2.8, 90: 4/1/35.6 |
| LP racine + coupes + élimination par coût réduit | 1132.0 |  | 1681.92 | LP 1388.59 → 1681.92 avec 2525 coupes (12 tours) ; 0 arcs sur 11642 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1801.1 |  | 1694.78 | statut Gurobi 9, 172 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.7 %, en 30.0 min.

### TrèsGrand_N2000_S18_0.15_Hiver

- **Instance :** 300 charges, 18 sources (16.7 charges par source), Hiver, ratio de puissance N1b = 0.39, chaque charge atteinte par 4.6 sources en moyenne (4 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.3 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 17 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.0 | 2186.78 | 1587.69 | construction : aucune solution complète connue ; 17 charges par source (grandes boules) |
| LNS multi-échelles | 816.9 | 1915.16 |  | 28 sous-PLNE, 15 améliorations ; J 2186.78 → 1915.16, charges non couvertes 2 → 0 ; par échelle (k : essais, gains, km) 25: 17/7/42.5, 50: 7/4/1026.6, 90: 4/4/1202.5 |
| LP racine + coupes + élimination par coût réduit | 1202.2 |  | 1724.54 | LP 1485.91 → 1724.54 avec 2868 coupes (26 tours) ; 0 arcs sur 11614 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1815.7 | 1890.52 | 1761.38 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 1890.52 km, borne 1761.38, **écart certifié 6.83 %**, en 30.3 min.

### TrèsGrand_N2000_S12_0.20_Ete

- **Instance :** 400 charges, 12 sources (33.3 charges par source), Ete, ratio de puissance N1b = 0.30, chaque charge atteinte par 4.6 sources en moyenne (12 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 96.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 1885.57 | 1362.55 | construction : aucune solution complète connue ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 886.9 | couverture 99.0 % |  | 15 sous-PLNE, 14 améliorations ; J 1885.57 → 1798.97, charges non couvertes 16 → 4 ; par échelle (k : essais, gains, km) 25: 5/4/9030.4, 50: 3/3/2007.0, 90: 7/7/1049.2 |
| LP racine + coupes + élimination par coût réduit | 1210.7 |  | 1539.18 | LP 1313.10 → 1539.18 avec 2417 coupes (9 tours) ; 0 arcs sur 11764 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 |  | 1553.30 | statut Gurobi 9, 59 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.2 %, en 30.7 min.

### TrèsGrand_N2000_S12_0.20_Hiver

- **Instance :** 400 charges, 12 sources (33.3 charges par source), Hiver, ratio de puissance N1b = 0.92, chaque charge atteinte par 4.8 sources en moyenne (14 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 95.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.92) ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 2091.79 | 1841.93 | construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.92) ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 816.1 | couverture 96.8 % |  | 21 sous-PLNE, 14 améliorations ; J 2091.79 → 2097.35, charges non couvertes 20 → 13 ; par échelle (k : essais, gains, km) 25: 12/8/42.0, 50: 6/3/4978.2, 90: 3/3/1974.3 |
| LP racine + coupes + élimination par coût réduit | 1305.5 |  | 1852.03 | LP 1715.75 → 1852.03 avec 2993 coupes (51 tours) ; 0 arcs sur 11777 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 |  | 1930.16 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 96.8 %, en 30.7 min.

### TrèsGrand_N2000_S18_0.20_Hiver

- **Instance :** 400 charges, 18 sources (22.2 charges par source), Hiver, ratio de puissance N1b = 0.53, chaque charge atteinte par 4.5 sources en moyenne (9 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 98.8 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 22 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.8 | 2690.43 | 2011.39 | construction : aucune solution complète connue ; 22 charges par source (grandes boules) |
| LNS multi-échelles | 814.6 | couverture 99.2 % |  | 18 sous-PLNE, 8 améliorations ; J 2690.43 → 2617.11, charges non couvertes 5 → 3 ; par échelle (k : essais, gains, km) 25: 7/2/1092.7, 50: 8/3/948.9, 90: 3/3/31.7 |
| LP racine + coupes + élimination par coût réduit | 1245.1 |  | 2051.84 | LP 1865.26 → 2051.84 avec 3639 coupes (50 tours) ; 0 arcs sur 11621 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1811.2 |  | 2110.68 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.2 %, en 30.2 min.

### TrèsGrand_N3000_S12_0.15_Ete

- **Instance :** 450 charges, 12 sources (37.5 charges par source), Ete, ratio de puissance N1b = 0.27, chaque charge atteinte par 4.5 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 2114.20 km (final), borne 1302.77 (E4/bounds_GT:lp_cuts), écart 38.38 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 38 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.6 | 2114.20 | 1302.77 | borne et solution : écart certifié > 1 % ; 38 charges par source (grandes boules) |
| LNS multi-échelles | 729.0 | 1875.20 |  | 29 sous-PLNE, 27 améliorations ; J 2114.20 → 1875.20, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 10/9/62.4, 50: 12/12/112.7, 90: 7/6/63.8 |
| LP racine + coupes + élimination par coût réduit | 1248.6 |  | 1555.73 | LP 1302.89 → 1555.73 avec 1272 coupes (3 tours) ; 0 arcs sur 17827 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1802.7 | 1830.90 | 1581.72 | statut Gurobi 9, 1 noeuds, 2 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 1830.90 km, borne 1581.72, **écart certifié 13.61 %**, en 30.0 min.

### TrèsGrand_N3000_S12_0.15_Hiver

- **Instance :** 450 charges, 12 sources (37.5 charges par source), Hiver, ratio de puissance N1b = 0.95, chaque charge atteinte par 4.4 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 96.2 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.95) ; 38 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.6 | 2246.81 | 1645.22 | construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.95) ; 38 charges par source (grandes boules) |
| LNS multi-échelles | 856.7 | couverture 99.1 % |  | 21 sous-PLNE, 20 améliorations ; J 2246.81 → 2162.81, charges non couvertes 17 → 4 ; par échelle (k : essais, gains, km) 25: 12/11/7003.1, 50: 5/5/3075.2, 90: 4/4/3005.7 |
| LP racine + coupes + élimination par coût réduit | 1678.1 |  | 1825.07 | LP 1645.31 → 1825.07 avec 2757 coupes (8 tours) ; 0 arcs sur 17842 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1810.4 |  | 0.00 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.1 %, en 30.2 min.

### TrèsGrand_N3000_S18_0.15_Ete

- **Instance :** 450 charges, 18 sources (25.0 charges par source), Ete, ratio de puissance N1b = 0.16, chaque charge atteinte par 4.6 sources en moyenne (36 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.1 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 2702.06 | 1671.26 | construction : aucune solution complète connue ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 816.1 | couverture 99.6 % |  | 19 sous-PLNE, 9 améliorations ; J 2702.06 → 2594.31, charges non couvertes 4 → 2 ; par échelle (k : essais, gains, km) 25: 10/2/17.9, 50: 5/5/2016.6, 90: 4/2/73.3 |
| LP racine + coupes + élimination par coût réduit | 1349.2 |  | 2015.32 | LP 1671.93 → 2015.32 avec 1711 coupes (4 tours) ; 0 arcs sur 17694 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 |  | 2033.02 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.6 %, en 30.7 min.

### TrèsGrand_N3000_S18_0.15_Hiver

- **Instance :** 450 charges, 18 sources (25.0 charges par source), Hiver, ratio de puissance N1b = 0.58, chaque charge atteinte par 4.7 sources en moyenne (32 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 94.4 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 25 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.0 | 2725.23 | 2101.36 | construction : aucune solution complète connue ; 25 charges par source (grandes boules) |
| LNS multi-échelles | 827.2 | couverture 97.3 % |  | 20 sous-PLNE, 15 améliorations ; J 2725.23 → 2795.68, charges non couvertes 25 → 12 ; par échelle (k : essais, gains, km) 25: 10/6/2022.0, 50: 7/7/9913.7, 90: 3/2/993.9 |
| LP racine + coupes + élimination par coût réduit | 1619.0 |  | 2240.51 | LP 1989.89 → 2240.51 avec 2676 coupes (7 tours) ; 0 arcs sur 17690 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1841.2 |  | 0.00 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 97.6 %, en 30.7 min.

### TrèsGrand_N2000_S12_0.25_Ete

- **Instance :** 500 charges, 12 sources (41.7 charges par source), Ete, ratio de puissance N1b = 0.33, chaque charge atteinte par 4.6 sources en moyenne (16 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 95.6 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 42 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 2275.07 | 1652.50 | construction : aucune solution complète connue ; 42 charges par source (grandes boules) |
| LNS multi-échelles | 815.9 | couverture 98.0 % |  | 18 sous-PLNE, 12 améliorations ; J 2275.07 → 2227.49, charges non couvertes 22 → 10 ; par échelle (k : essais, gains, km) 25: 7/5/6054.2, 50: 8/5/3022.4, 90: 3/2/2970.9 |
| LP racine + coupes + élimination par coût réduit | 1142.9 |  | 1824.98 | LP 1593.72 → 1824.98 avec 3059 coupes (17 tours) ; 0 arcs sur 11795 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.1 |  | 1840.49 | statut Gurobi 9, 14 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 98.2 %, en 30.7 min.

### TrèsGrand_N2000_S15_0.25_Ete

- **Instance :** 500 charges, 15 sources (33.3 charges par source), Ete, ratio de puissance N1b = 0.29, chaque charge atteinte par 4.8 sources en moyenne (21 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 97.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.6 | 2439.45 | 1887.09 | construction : aucune solution complète connue ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 825.0 | couverture 98.8 % |  | 23 sous-PLNE, 16 améliorations ; J 2439.45 → 2424.04, charges non couvertes 15 → 6 ; par échelle (k : essais, gains, km) 25: 15/10/7021.8, 50: 5/3/4.5, 90: 3/3/1989.2 |
| LP racine + coupes + élimination par coût réduit | 1142.3 |  | 2046.61 | LP 1827.95 → 2046.61 avec 2654 coupes (14 tours) ; 0 arcs sur 11610 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1800.4 |  | 2078.75 | statut Gurobi 9, 74 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 98.8 %, en 30.0 min.

### TrèsGrand_N2000_S18_0.25_Ete

- **Instance :** 500 charges, 18 sources (27.8 charges par source), Ete, ratio de puissance N1b = 0.24, chaque charge atteinte par 4.5 sources en moyenne (6 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.8 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 28 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.8 | 3081.47 | 2023.38 | construction : aucune solution complète connue ; 28 charges par source (grandes boules) |
| LNS multi-échelles | 815.2 | couverture 99.8 % |  | 19 sous-PLNE, 2 améliorations ; J 3081.47 → 3063.70, charges non couvertes 1 → 1 ; par échelle (k : essais, gains, km) 25: 10/1/0.4, 50: 5/0/0.0, 90: 4/1/17.4 |
| LP racine + coupes + élimination par coût réduit | 1140.3 |  | 2242.80 | LP 1970.56 → 2242.80 avec 2984 coupes (13 tours) ; 0 arcs sur 11660 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1814.2 |  | 2260.39 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.8 %, en 30.2 min.

### TrèsGrand_N2000_S18_0.25_Hiver

- **Instance :** 500 charges, 18 sources (27.8 charges par source), Hiver, ratio de puissance N1b = 0.69, chaque charge atteinte par 4.6 sources en moyenne (5 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.4 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 28 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 2928.24 | 2281.12 | construction : aucune solution complète connue ; 28 charges par source (grandes boules) |
| LNS multi-échelles | 816.7 | 2680.63 |  | 27 sous-PLNE, 17 améliorations ; J 2928.24 → 2680.63, charges non couvertes 3 → 0 ; par échelle (k : essais, gains, km) 25: 12/6/48.1, 50: 9/5/1095.7, 90: 6/6/2103.8 |
| LP racine + coupes + élimination par coût réduit | 1219.6 |  | 2322.30 | LP 2143.99 → 2322.30 avec 3539 coupes (44 tours) ; 0 arcs sur 11625 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1811.8 | 2608.84 | 2395.53 | statut Gurobi 9, 1 noeuds, 4 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 2608.84 km, borne 2395.53, **écart certifié 8.18 %**, en 30.2 min.

### TrèsGrand_N3000_S12_0.20_Ete

- **Instance :** 600 charges, 12 sources (50.0 charges par source), Ete, ratio de puissance N1b = 0.41, chaque charge atteinte par 4.3 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** meilleure solution 2385.08 km (final), borne 1565.28 (E4/bounds_GT:lp_cuts), écart 34.37 %.
- **Ce qui posait problème :** borne et solution : écart certifié > 1 % ; 50 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.7 | 2385.08 | 1565.28 | borne et solution : écart certifié > 1 % ; 50 charges par source (grandes boules) |
| LNS multi-échelles | 728.5 | 2155.50 |  | 30 sous-PLNE, 25 améliorations ; J 2385.08 → 2155.50, charges non couvertes 0 → 0 ; par échelle (k : essais, gains, km) 25: 13/10/56.1, 50: 9/8/88.9, 90: 8/7/84.6 |
| LP racine + coupes + élimination par coût réduit | 1244.9 |  | 1819.50 | LP 1565.59 → 1819.50 avec 2051 coupes (4 tours) ; 0 arcs sur 17837 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1822.5 | 2069.46 | 1839.96 | statut Gurobi 9, 1 noeuds, 2 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 2069.46 km, borne 1839.96, **écart certifié 11.09 %**, en 30.4 min.

### TrèsGrand_N3000_S18_0.20_Ete

- **Instance :** 600 charges, 18 sources (33.3 charges par source), Ete, ratio de puissance N1b = 0.26, chaque charge atteinte par 4.9 sources en moyenne (47 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 97.2 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.0 | 3193.37 | 2085.12 | construction : aucune solution complète connue ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 815.7 | couverture 99.0 % |  | 19 sous-PLNE, 12 améliorations ; J 3193.37 → 3161.59, charges non couvertes 17 → 6 ; par échelle (k : essais, gains, km) 25: 10/5/4011.2, 50: 5/5/4997.3, 90: 4/2/2023.2 |
| LP racine + coupes + élimination par coût réduit | 1521.1 |  | 2380.74 | LP 2085.39 → 2380.74 avec 1460 coupes (3 tours) ; 0 arcs sur 17687 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1836.2 |  | 2380.74 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.0 %, en 30.6 min.

### TrèsGrand_N3000_S18_0.20_Hiver

- **Instance :** 600 charges, 18 sources (33.3 charges par source), Hiver, ratio de puissance N1b = 0.88, chaque charge atteinte par 4.8 sources en moyenne (29 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 93.5 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.88) ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.9 | 3101.52 | 2667.82 | construction : aucune solution complète connue ; puissance presque saturée (ratio N1b = 0.88) ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 816.4 | couverture 97.0 % |  | 19 sous-PLNE, 12 améliorations ; J 3101.52 → 3149.18, charges non couvertes 39 → 18 ; par échelle (k : essais, gains, km) 25: 10/5/11919.6, 50: 5/4/5051.4, 90: 4/3/3981.4 |
| LP racine + coupes + élimination par coût réduit | 1901.1 |  | 2760.69 | LP 2545.73 → 2760.69 avec 3485 coupes (13 tours) ; 0 arcs sur 17682 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1943.8 |  |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 97.0 %, en 32.4 min.

### TrèsGrand_N4000_S12_0.15_Ete

- **Instance :** 600 charges, 12 sources (50.0 charges par source), Ete, ratio de puissance N1b = 0.53, chaque charge atteinte par 4.4 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 96.2 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 50 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.5 | 2414.81 | 1493.92 | construction : aucune solution complète connue ; 50 charges par source (grandes boules) |
| LNS multi-échelles | 820.5 | couverture 99.5 % |  | 19 sous-PLNE, 16 améliorations ; J 2414.81 → 2320.74, charges non couvertes 23 → 3 ; par échelle (k : essais, gains, km) 25: 10/9/4026.7, 50: 5/3/11986.6, 90: 4/4/4080.8 |
| LP racine + coupes + élimination par coût réduit | 1995.4 |  | 1776.30 | LP 1494.10 → 1776.30 avec 1596 coupes (3 tours) ; 0 arcs sur 23837 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 2037.6 |  |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.5 %, en 34.0 min.

### TrèsGrand_N4000_S15_0.15_Ete

- **Instance :** 600 charges, 15 sources (40.0 charges par source), Ete, ratio de puissance N1b = 0.40, chaque charge atteinte par 4.6 sources en moyenne (13 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 98.2 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 40 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 2796.96 | 1705.14 | construction : aucune solution complète connue ; 40 charges par source (grandes boules) |
| LNS multi-échelles | 830.5 | couverture 99.5 % |  | 18 sous-PLNE, 15 améliorations ; J 2796.96 → 2729.40, charges non couvertes 11 → 3 ; par échelle (k : essais, gains, km) 25: 8/7/3999.8, 50: 6/5/2012.7, 90: 4/3/2055.1 |
| LP racine + coupes + élimination par coût réduit | 2275.8 |  | 2025.29 | LP 1705.46 → 2025.29 avec 1615 coupes (3 tours) ; 0 arcs sur 23801 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 2318.6 |  |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.5 %, en 38.6 min.

### TrèsGrand_N4000_S15_0.15_Hiver

- **Instance :** None charges, None sources (0.0 charges par source), None, ratio de puissance N1b = 0.00, chaque charge atteinte par 0.0 sources en moyenne (None charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 0.0 % (None).
- **Ce qui posait problème :** None.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|

- **Résultat :** KILLED, en 39.5 min.

### TrèsGrand_N4000_S18_0.15_Ete

- **Instance :** 600 charges, 18 sources (33.3 charges par source), Ete, ratio de puissance N1b = 0.27, chaque charge atteinte par 5.0 sources en moyenne (18 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 99.5 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 33 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 3192.73 | 1899.83 | construction : aucune solution complète connue ; 33 charges par source (grandes boules) |
| LNS multi-échelles | 817.5 | 2723.45 |  | 35 sous-PLNE, 32 améliorations ; J 3192.73 → 2723.45, charges non couvertes 3 → 0 ; par échelle (k : essais, gains, km) 25: 21/18/1143.5, 50: 8/8/2103.7, 90: 6/6/222.1 |
| LP racine + coupes + élimination par coût réduit | 2147.7 |  | 2247.05 | LP 1900.32 → 2247.05 avec 1632 coupes (3 tours) ; 0 arcs sur 23724 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 2191.2 | 2723.45 |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 2723.45 km, borne 2247.05, **écart certifié 17.49 %**, en 36.5 min.

### TrèsGrand_N4000_S18_0.15_Hiver

- **Instance :** None charges, None sources (0.0 charges par source), None, ratio de puissance N1b = 0.00, chaque charge atteinte par 0.0 sources en moyenne (None charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 0.0 % (None).
- **Ce qui posait problème :** None.

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|

- **Résultat :** KILLED, en 39.5 min.

### TrèsGrand_N3000_S12_0.25_Ete

- **Instance :** 750 charges, 12 sources (62.5 charges par source), Ete, ratio de puissance N1b = 0.52, chaque charge atteinte par 4.4 sources en moyenne (0 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 95.3 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 62 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 2641.38 | 1879.28 | construction : aucune solution complète connue ; 62 charges par source (grandes boules) |
| LNS multi-échelles | 858.2 | 2566.85 |  | 21 sous-PLNE, 21 améliorations ; J 2641.38 → 2566.85, charges non couvertes 35 → 0 ; par échelle (k : essais, gains, km) 25: 12/12/13962.6, 50: 5/5/15036.8, 90: 4/4/6075.1 |
| LP racine + coupes + élimination par coût réduit | 1586.5 |  | 2114.79 | LP 1879.44 → 2114.79 avec 2195 coupes (4 tours) ; 0 arcs sur 17837 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1831.2 | 2531.79 | 0.00 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** solution 2531.79 km, borne 2114.79, **écart certifié 16.47 %**, en 30.5 min.

### TrèsGrand_N3000_S18_0.25_Ete

- **Instance :** 750 charges, 18 sources (41.7 charges par source), Ete, ratio de puissance N1b = 0.37, chaque charge atteinte par 4.7 sources en moyenne (57 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 94.7 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 42 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.7 | 3311.04 | 2456.06 | construction : aucune solution complète connue ; 42 charges par source (grandes boules) |
| LNS multi-échelles | 858.2 | couverture 96.9 % |  | 20 sous-PLNE, 7 améliorations ; J 3311.04 → 3321.02, charges non couvertes 40 → 23 ; par échelle (k : essais, gains, km) 25: 9/5/3032.7, 50: 8/2/13957.3, 90: 3/0/0.0 |
| LP racine + coupes + élimination par coût réduit | 1454.0 |  | 2698.37 | LP 2369.58 → 2698.37 avec 2233 coupes (4 tours) ; 0 arcs sur 17744 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 |  | 2698.37 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 97.1 %, en 30.7 min.

### TrèsGrand_N4000_S12_0.20_Ete

- **Instance :** 800 charges, 12 sources (66.7 charges par source), Ete, ratio de puissance N1b = 0.56, chaque charge atteinte par 4.3 sources en moyenne (2 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 90.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 67 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 0.7 | 2553.46 | 1853.26 | construction : aucune solution complète connue ; 67 charges par source (grandes boules) |
| LNS multi-échelles | 824.9 | couverture 94.9 % |  | 18 sous-PLNE, 17 améliorations ; J 2553.46 → 2570.58, charges non couvertes 80 → 41 ; par échelle (k : essais, gains, km) 25: 7/7/14995.9, 50: 8/7/19004.0, 90: 3/3/4983.0 |
| LP racine + coupes + élimination par coût réduit | 1775.8 |  | 2046.82 | LP 1853.43 → 2046.82 avec 1061 coupes (2 tours) ; 0 arcs sur 23845 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 |  | 0.00 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 94.9 %, en 30.7 min.

### TrèsGrand_N4000_S15_0.20_Ete

- **Instance :** 800 charges, 15 sources (53.3 charges par source), Ete, ratio de puissance N1b = 0.47, chaque charge atteinte par 4.6 sources en moyenne (8 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 93.0 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 53 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 2993.42 | 2133.03 | construction : aucune solution complète connue ; 53 charges par source (grandes boules) |
| LNS multi-échelles | 812.9 | couverture 98.1 % |  | 20 sous-PLNE, 19 améliorations ; J 2993.42 → 3039.89, charges non couvertes 56 → 15 ; par échelle (k : essais, gains, km) 25: 12/11/34910.2, 50: 4/4/5012.1, 90: 4/4/1031.2 |
| LP racine + coupes + élimination par coût réduit | 1789.6 |  | 2357.76 | LP 2133.21 → 2357.76 avec 1057 coupes (2 tours) ; 0 arcs sur 23810 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1840.2 |  | 0.00 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 98.1 %, en 30.7 min.

### TrèsGrand_N4000_S18_0.20_Ete

- **Instance :** 800 charges, 18 sources (44.4 charges par source), Ete, ratio de puissance N1b = 0.38, chaque charge atteinte par 4.9 sources en moyenne (27 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 95.9 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 44 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 3549.50 | 2413.51 | construction : aucune solution complète connue ; 44 charges par source (grandes boules) |
| LNS multi-échelles | 816.9 | couverture 99.0 % |  | 17 sous-PLNE, 12 améliorations ; J 3549.50 → 3507.10, charges non couvertes 33 → 8 ; par échelle (k : essais, gains, km) 25: 8/5/6024.3, 50: 4/3/18987.9, 90: 5/4/30.2 |
| LP racine + coupes + élimination par coût réduit | 1864.8 |  | 2730.04 | LP 2413.88 → 2730.04 avec 1978 coupes (3 tours) ; 0 arcs sur 23737 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1907.3 |  |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 99.0 %, en 31.8 min.

### TrèsGrand_N4000_S12_0.25_Ete

- **Instance :** 1000 charges, 12 sources (83.3 charges par source), Ete, ratio de puissance N1b = 0.75, chaque charge atteinte par 4.4 sources en moyenne (3 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 91.6 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 83 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.1 | 3038.87 | 2157.26 | construction : aucune solution complète connue ; 83 charges par source (grandes boules) |
| LNS multi-échelles | 822.6 | couverture 96.4 % |  | 15 sous-PLNE, 14 améliorations ; J 3038.87 → 3017.05, charges non couvertes 84 → 36 ; par échelle (k : essais, gains, km) 25: 6/5/23993.1, 50: 3/3/9006.3, 90: 6/6/15022.5 |
| LP racine + coupes + élimination par coût réduit | 2050.5 |  | 2408.99 | LP 2157.53 → 2408.99 avec 2266 coupes (3 tours) ; 0 arcs sur 23842 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 2093.1 |  |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 96.4 %, en 34.9 min.

### TrèsGrand_N4000_S15_0.25_Ete

- **Instance :** 1000 charges, 15 sources (66.7 charges par source), Ete, ratio de puissance N1b = 0.44, chaque charge atteinte par 4.6 sources en moyenne (15 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 96.3 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 67 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.0 | 3540.86 | 2491.05 | construction : aucune solution complète connue ; 67 charges par source (grandes boules) |
| LNS multi-échelles | 821.7 | couverture 98.2 % |  | 19 sous-PLNE, 13 améliorations ; J 3540.86 → 3448.79, charges non couvertes 37 → 18 ; par échelle (k : essais, gains, km) 25: 10/5/11033.3, 50: 5/4/2077.1, 90: 4/4/5981.6 |
| LP racine + coupes + élimination par coût réduit | 1690.3 |  | 2711.33 | LP 2491.34 → 2711.33 avec 1191 coupes (2 tours) ; 0 arcs sur 23786 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 1803.7 |  | 0.00 | statut Gurobi 9, 1 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 98.3 %, en 30.1 min.

### TrèsGrand_N4000_S18_0.25_Ete

- **Instance :** 1000 charges, 18 sources (55.6 charges par source), Ete, ratio de puissance N1b = 0.48, chaque charge atteinte par 4.8 sources en moyenne (45 charges n'en ont qu'une).
- **État avant :** aucune solution complète ; meilleure couverture sans violation 91.9 % (final).
- **Ce qui posait problème :** construction : aucune solution complète connue ; 56 charges par source (grandes boules).

| Étape | Fin (s) | J | Borne | Détail |
|---|---|---|---|---|
| état initial | 1.2 | 3627.14 | 2762.32 | construction : aucune solution complète connue ; 56 charges par source (grandes boules) |
| LNS multi-échelles | 837.9 | couverture 97.3 % |  | 20 sous-PLNE, 19 améliorations ; J 3627.14 → 3712.36, charges non couvertes 81 → 27 ; par échelle (k : essais, gains, km) 25: 11/10/20948.0, 50: 5/5/23968.3, 90: 4/4/8998.5 |
| LP racine + coupes + élimination par coût réduit | 2086.0 |  | 3059.05 | LP 2762.81 → 3059.05 avec 2150 coupes (3 tours) ; 0 arcs sur 23756 éliminés (0.0 %) |
| PLNE global (modèle réduit) | 2130.4 |  |  | statut Gurobi 9, 0 noeuds, 0 solutions LNS injectées, MIPFocus 0 |

- **Résultat :** pas de solution complète ; meilleure couverture sans violation 97.3 %, en 35.5 min.
