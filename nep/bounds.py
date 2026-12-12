"""
Expérience 4 : bornes inférieures.

Relaxations continues (LP) :
  lp_naive      : PLNE naïf indexé par départ, x ∈ [0,1]
  lp_compact    : modèle compact, x ∈ [0,1]
  lp_cuts       : modèle compact + coupes de base, dirigées et de capacité (cuts.py)

Relaxations lagrangiennes :
  LR1 « par noeud » (modèle compact) : on dualise les conservations de longueur
      (λ_v) et de puissance (ν_v) et les contraintes de source (ρ_r, ω±_r). Il reste
      « chaque noeud choisit au plus un arc entrant », avec les boîtes
      ℓx ≤ g ≤ Ux, −M⁻x ≤ p ≤ M⁺x. Ce sous-problème se résout noeud par noeud en
      O(|A|) et possède la propriété d'intégralité : d'après Geoffrion (1974), la
      meilleure borne LR1 est AU PLUS la borne LP du modèle compact. On la calcule
      par sous-gradient (pas de Polyak).
  LR2 « par départ » : on dualise la couverture des charges (π_t), l'unicité des
      transits (μ_w ≤ 0) et la capacité des sources (α_r ≤ 0, β_r ≥ 0) ; il reste,
      pour chaque source, « choisir au plus n_r départs VALIDES » : le
      sous-problème n'a PAS la propriété d'intégralité (chaque départ doit
      respecter L et P), donc la borne peut dépasser le LP compact. Sous-problème
      = pricing (pricing.py), un PLNE par source, en parallèle.
      L(π) = Σπ + Σμ + Σ_r C_r(α_r − β_r) + Σ_r n_r min(0, rc*_r)
      Le maximum de L est la borne de la génération de colonnes (branch_price.py).
"""
import math
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import gurobipy as gp
from gurobipy import GRB

from nep.models import milp_compact
from nep.common import gurobi_env


# ------------------------------------------------------------------ LP

def lp_compact(red, env, basic=False):
    t = time.perf_counter()
    m, x, g, p = milp_compact.build(red, env=env, relax=True, basic_cuts=basic)
    m.optimize()
    val = m.ObjVal if m.Status == GRB.OPTIMAL else (math.inf if m.Status == GRB.INFEASIBLE else None)
    m.dispose()
    return val, time.perf_counter() - t


def lp_naive(inst, env, time_limit=600):
    from nep.models import milp_naive
    t = time.perf_counter()
    m, X, Y, slots = milp_naive.build(inst, env=env, relax=True)
    m.Params.TimeLimit = time_limit
    m.optimize()
    val = m.ObjVal if m.Status == GRB.OPTIMAL else (math.inf if m.Status == GRB.INFEASIBLE else None)
    m.dispose()
    return val, time.perf_counter() - t


# ------------------------------------------------------------------ LR1 par noeud

class LR1:
    def __init__(self, red):
        self.red = red
        Rset = set(red.R)
        self.nodes = [v for v in red.G if v not in Rset]
        self.vid = {v: i for i, v in enumerate(self.nodes)}
        self.rid = {r: i for i, r in enumerate(red.R)}
        A = red.arcs
        self.ai = np.array([self.vid.get(i, -1) for i, j in A])           # -1 si i est une source
        self.aj = np.array([self.vid[j] for i, j in A])
        self.ar = np.array([self.rid.get(i, -1) for i, j in A])           # source de tête, -1 sinon
        self.ell, self.U, self.Mp, self.Mm = red.ell, red.U, red.Mp, red.Mm
        self.Dv = np.array([red.D.get(v, 0.0) if v in set(red.T) else 0.0 for v in self.nodes])
        self.is_load = np.array([v in set(red.T) for v in self.nodes])
        self.n_r = np.array([red.lim[r]['n'] for r in red.R], dtype=float)
        self.C_r = np.array([red.lim[r]['C'] for r in red.R], dtype=float)

    def evaluate(self, lam, nu, rho, wp, wm):
        ai, aj, ar = self.ai, self.aj, self.ar
        li = np.where(ai >= 0, lam[np.maximum(ai, 0)], 0.0)
        ni = np.where(ai >= 0, nu[np.maximum(ai, 0)], 0.0)
        head = ar >= 0
        rr = np.maximum(ar, 0)
        cx = self.ell - lam[aj] * self.ell - nu[aj] * self.Dv[aj] + np.where(head, rho[rr], 0.0)
        cg = lam[aj] - li
        cp = nu[aj] - ni + np.where(head, wp[rr] - wm[rr], 0.0)
        gval = np.where(cg >= 0, self.ell, self.U)
        pval = np.where(cp >= 0, -self.Mm, self.Mp)
        r = cx + cg * gval + cp * pval
        # chaque noeud choisit son arc entrant de coût réduit minimal
        nV = len(self.nodes)
        best = np.full(nV, np.inf)
        np.minimum.at(best, aj, r)
        choose = np.zeros(len(r), dtype=bool)
        # arc choisi = premier arc atteignant le minimum
        order = np.lexsort((np.arange(len(r)), r))
        taken = np.zeros(nV, dtype=bool)
        for k in order:
            v = aj[k]
            if taken[v]:
                continue
            taken[v] = True
            if self.is_load[v] or r[k] < 0:
                choose[k] = True
        val = r[choose].sum() - rho @ self.n_r - (wp + wm) @ self.C_r
        x = choose.astype(float)
        g = np.where(choose, gval, 0.0)
        p = np.where(choose, pval, 0.0)
        # sous-gradients (membre gauche − droit des contraintes dualisées)
        s_lam = np.zeros(nV); s_nu = np.zeros(nV)
        np.add.at(s_lam, aj, g - self.ell * x)
        np.add.at(s_lam, np.maximum(ai, 0), np.where(ai >= 0, -g, 0.0))
        np.add.at(s_nu, aj, p - self.Dv[aj] * x)
        np.add.at(s_nu, np.maximum(ai, 0), np.where(ai >= 0, -p, 0.0))
        nR = len(self.n_r)
        s_rho = -self.n_r.copy(); s_wp = -self.C_r.copy(); s_wm = -self.C_r.copy()
        np.add.at(s_rho, rr[head], x[head])
        np.add.at(s_wp, rr[head], p[head])
        np.add.at(s_wm, rr[head], -p[head])
        # sous-gradient de L par rapport à (lam, nu, rho, wp, wm) = valeur des contraintes dualisées
        return val, (s_lam, s_nu, s_rho, s_wp, s_wm)

    def run(self, ub, iters=300, time_limit=60):
        nV, nR = len(self.nodes), len(self.n_r)
        lam, nu = np.zeros(nV), np.zeros(nV)
        rho, wp, wm = np.zeros(nR), np.zeros(nR), np.zeros(nR)
        best, beta, stall = -math.inf, 2.0, 0
        hist = []
        t0 = time.perf_counter()
        for it in range(iters):
            val, (sl, sn, sr, sp, sm) = self.evaluate(lam, nu, rho, wp, wm)
            if val > best + 1e-6:
                best, stall = val, 0
            else:
                stall += 1
                if stall >= 20:
                    beta, stall = beta / 2, 0
            hist.append(best)
            norm = (sl @ sl) + (sn @ sn) + (sr @ sr) + (sp @ sp) + (sm @ sm)
            if norm < 1e-12 or beta < 1e-4 or time.perf_counter() - t0 > time_limit:
                break
            step = beta * (ub - val) / norm
            lam = lam + step * sl
            nu = nu + step * sn
            rho = np.maximum(0.0, rho + step * sr)
            wp = np.maximum(0.0, wp + step * sp)
            wm = np.maximum(0.0, wm + step * sm)
        return best, hist, time.perf_counter() - t0


# ------------------------------------------------------------------ LR2 par départ (sous-gradient)

def lr2_subgradient(red, ub, time_limit=300, price_time=10.0, threads=4, log=None):
    """Borne lagrangienne par départs, multiplicateurs mis à jour par sous-gradient (Polyak)."""
    from nep.bnp.pricing import Pricer, Column
    envs = {r: gurobi_env(1) for r in red.R}
    pricers = {r: Pricer(red, r, envs[r]) for r in red.R}
    pool = ThreadPoolExecutor(max_workers=max(1, min(threads, len(red.R))))
    pi = {t: 0.0 for t in red.T}
    mu = {w: 0.0 for w in red.W}
    # initialisation : prix = distance à la source la plus proche (coût d'un départ dédié)
    for t in red.T:
        pi[t] = min(red.dsrc[r].get(t, math.inf) for r in red.R)
        if not math.isfinite(pi[t]):
            pi[t] = 0.0
    alpha = {r: 0.0 for r in red.R}
    beta_ = {r: 0.0 for r in red.R}
    best, step_scale, stall = -math.inf, 1.0, 0
    hist = []
    t0 = time.perf_counter()
    it = 0
    while time.perf_counter() - t0 < time_limit:
        it += 1

        def job(r):
            return r, pricers[r].price(pi, mu, alpha[r] + beta_[r], 0.0, None, time_limit=price_time, n_sols=1)
        res = dict(pool.map(job, red.R))
        if any(b == -math.inf for b, c in res.values()):
            break
        const = sum(pi.values()) + sum(mu.values()) + sum(red.lim[r]['C'] * (alpha[r] - beta_[r]) for r in red.R)
        L = const + sum(red.lim[r]['n'] * min(0.0, b) for r, (b, c) in res.items())
        if L > best + 1e-6:
            best, stall = L, 0
        else:
            stall += 1
            if stall >= 5:
                step_scale, stall = step_scale / 2, 0
        hist.append((time.perf_counter() - t0, best))
        # sous-gradient : 1 − (nombre de fois où t est couvert dans la solution du sous-problème)
        cover = {t: 0.0 for t in red.T}
        used_w = {w: 0.0 for w in red.W}
        pw = {r: 0.0 for r in red.R}
        for r, (b, cols) in res.items():
            if not cols or b >= 0:
                continue
            col = Column(red, r, min(cols)[1])
            k = red.lim[r]['n']
            for t in col.loads:
                cover[t] += k
            for w in col.transits:
                used_w[w] += k
            pw[r] += k * col.power
        g_pi = {t: 1.0 - cover[t] for t in red.T}
        g_mu = {w: 1.0 - used_w[w] for w in red.W}
        g_a = {r: red.lim[r]['C'] - pw[r] for r in red.R}      # ≤ : α ≤ 0
        g_b = {r: -red.lim[r]['C'] - pw[r] for r in red.R}     # ≥ : β ≥ 0
        norm = sum(v * v for v in g_pi.values()) + sum(v * v for v in g_mu.values() if v < 0) + 1e-9
        step = step_scale * max(ub - L, 1e-3) / norm
        for t in red.T:
            pi[t] += step * g_pi[t]
        for w in red.W:
            mu[w] = min(0.0, mu[w] + step * g_mu[w])
        for r in red.R:
            alpha[r] = min(0.0, alpha[r] + step * g_a[r] * 0.0)
            beta_[r] = max(0.0, beta_[r] + step * g_b[r] * 0.0)
        if step_scale < 1e-3:
            break
        if log:
            log(f"  LR2 it {it}: L={L:.3f} best={best:.3f}")
    pool.shutdown(wait=False)
    for p in pricers.values():
        p.m.dispose()
    for e in envs.values():
        e.dispose()
    return best, hist, it
