"""Voter preference model: a synthetic electorate with full utilities over parties.

Model (per voter i in area w, party j; option 0 = abstention):

    V_ij = alpha_wj + xi_i' L' z_j + f_i' lambda_j + tau * eta_ij   (systematic utility)
    U_ij = V_ij + eps_ij,  eps ~ Gumbel(0, 1)                (realised utility)

- z_j: party positions (standardised policy space, e.g. econ / galtan / pop).
- xi_i ~ N(0, I): voter ideal points; L (lower triangular) scales/correlates the
  policy dimensions. The quadratic spatial loss -||x - z||^2_W reduces to this
  bilinear form because the terms constant across parties cancel and the party-only
  terms are absorbed by alpha.
- f_i ~ N(0, I_k): affective factors (e.g. rejection of a party regardless of
  issues), lambda_j their party loadings.
- eta_ij ~ N(0, 1): idiosyncratic party tastes (persistent per voter, unlike eps,
  which is the logit choice noise); tau scales them (mixed logit with iid normal
  random party effects).
- alpha_wj: valence per area and party, solved so that expected shares reproduce
  official results exactly (BLP-style contraction). alpha_w0 = 0 (abstention).

Because eps is Gumbel, choices are logit and full rankings are Plackett-Luce given
(xi, f). Hence second preferences, backup-vote transfers and ranked-ballot
eliminations have closed forms conditional on each voter draw — no ballot sampling
noise in calibration or counterfactuals.

See docs/model_design.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
from scipy import optimize

ABSTAIN = "Nichtwähler"
OTHER = "Sonstige"


# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------

@dataclass
class Params:
    """Structural parameters (shared across areas)."""

    L: np.ndarray                      # (d, d) lower-triangular spatial scale
    loadings: pd.DataFrame             # party x k affective loadings
    tau: float = 0.0                   # sd of idiosyncratic party tastes

    @property
    def d(self) -> int:
        return self.L.shape[0]

    @property
    def k(self) -> int:
        return self.loadings.shape[1]

    @classmethod
    def default(cls, parties: Sequence[str], d: int = 3, k: int = 2, scale: float = 1.0) -> "Params":
        return cls(L=np.eye(d) * scale,
                   loadings=pd.DataFrame(0.0, index=list(parties), columns=[f"f{i+1}" for i in range(k)]),
                   tau=0.5)

    # flat vector <-> params (for optimisation)
    def to_vector(self) -> np.ndarray:
        tri = self.L[np.tril_indices(self.d)]
        return np.concatenate([[self.tau], tri, self.loadings.values.ravel()])

    def from_vector(self, v: np.ndarray) -> "Params":
        d, k = self.d, self.k
        n_tri = d * (d + 1) // 2
        L = np.zeros((d, d))
        L[np.tril_indices(d)] = v[1:1 + n_tri]
        lo = pd.DataFrame(v[1 + n_tri:].reshape(-1, k), index=self.loadings.index, columns=self.loadings.columns)
        return Params(L=L, loadings=lo, tau=float(abs(v[0])))

    @property
    def n_structural(self) -> int:
        """Number of leading vector entries that are not loadings (tau + L)."""
        return 1 + self.d * (self.d + 1) // 2


# ---------------------------------------------------------------------------
# Electorate
# ---------------------------------------------------------------------------

@dataclass
class Electorate:
    """A set of voter draws (shared by all areas) plus party positions.

    parties:   ordered party list (abstention is added internally as option 0).
    positions: DataFrame party x dims (raw scale); standardised internally using
               ``center``/``scale`` (default: unweighted mean / sd over parties).
    n:         number of voter draws (common random numbers for all areas).
    """

    parties: list[str]
    positions: pd.DataFrame
    params: Params
    n: int = 4000
    seed: int = 0
    center: pd.Series | None = None
    scale: pd.Series | None = None
    loading_map: dict[str, str] | None = None   # party -> loadings row (e.g. CDU, CSU -> "CDU/CSU")
    xi: np.ndarray = field(init=False, repr=False)
    f: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        self.parties = list(self.parties)
        pos = self.positions.reindex(self.parties)
        if pos.isna().any().any():
            missing = pos.index[pos.isna().any(axis=1)].tolist()
            raise ValueError(f"missing positions for {missing}")
        c = pos.mean() if self.center is None else self.center
        s = pos.std(ddof=0).replace(0, 1) if self.scale is None else self.scale
        self.z = ((pos - c) / s).values                       # (J, d)
        rng = np.random.default_rng(self.seed)
        self.xi = rng.standard_normal((self.n, self.z.shape[1]))
        self.f = rng.standard_normal((self.n, self.params.k))
        self.eta = rng.standard_normal((self.n, len(self.parties)))

    # -- utilities ------------------------------------------------------------
    @property
    def options(self) -> list[str]:
        return [ABSTAIN] + self.parties

    def heterogeneity(self, params: Params | None = None) -> np.ndarray:
        """Voter-specific part of utility, (n, J) — excludes valence."""
        p = self.params if params is None else params
        rows = [(self.loading_map or {}).get(q, q) for q in self.parties]
        lam = p.loadings.reindex(rows).fillna(0.0).values           # (J, k)
        return self.xi @ p.L.T @ self.z.T + self.f @ lam.T + p.tau * self.eta

    @staticmethod
    def _probs(alpha: np.ndarray, H: np.ndarray, available: np.ndarray | None = None) -> np.ndarray:
        """Choice probabilities incl. abstention. alpha (A, J), H (n, J) -> (A, n, J+1)."""
        V = alpha[:, None, :] + H[None, :, :]
        if available is not None:
            V = np.where(available[:, None, :], V, -np.inf)
        V = np.concatenate([np.zeros(V.shape[:2] + (1,)), V], axis=2)
        V -= V.max(axis=2, keepdims=True)
        E = np.exp(V)
        return E / E.sum(axis=2, keepdims=True)

    # -- valence calibration ----------------------------------------------------
    def solve_valence(
        self,
        shares: pd.DataFrame,
        params: Params | None = None,
        tol: float = 1e-10,
        max_iter: int = 100,
        alpha0: np.ndarray | None = None,
    ) -> pd.DataFrame:
        """Valence per area so expected shares match ``shares`` exactly.

        shares: DataFrame area x options (incl. ABSTAIN), rows summing to 1. Parties with a
        zero share in an area (not on the ballot) get alpha = -inf there.
        """
        H = self.heterogeneity(params)
        S = shares.reindex(columns=self.options).fillna(0.0).to_numpy(dtype=float)
        avail = S[:, 1:] > 0
        logS = np.log(np.where(S > 0, S, 1.0))
        alpha = np.zeros((S.shape[0], len(self.parties))) if alpha0 is None else alpha0.copy()
        # start from plain logit inversion
        if alpha0 is None:
            alpha = np.where(avail, logS[:, 1:] - logS[:, [0]], 0.0)
        J = len(self.parties)
        eye = np.eye(J)
        for _ in range(max_iter):
            Pi = self._probs(alpha, H, avail)[:, :, 1:]                 # (A, n, J)
            P = Pi.mean(axis=1)                                          # (A, J)
            resid = np.where(avail, np.log(np.where(P > 0, P, 1.0)) - logS[:, 1:], 0.0)
            if np.abs(resid).max() < tol:
                break
            # Newton step on log-shares: d log s_j / d alpha_k = (diag(P) - E[p p']) / s_j
            jac = (np.einsum("anj,ank->ajk", Pi, Pi) / Pi.shape[1]) * -1
            jac[:, np.arange(J), np.arange(J)] += P
            jac = jac / np.where(P > 0, P, 1.0)[:, :, None]
            m = avail[:, :, None] & avail[:, None, :]
            jac = np.where(m, jac, eye)
            step = -np.linalg.solve(jac, resid[..., None])[..., 0]
            step = np.clip(step, -2.0, 2.0)
            alpha = alpha + np.where(avail, step, 0.0)
        alpha = np.where(avail, alpha, -np.inf)
        return pd.DataFrame(alpha, index=shares.index, columns=self.parties)

    def probabilities(self, alpha: pd.DataFrame, params: Params | None = None) -> np.ndarray:
        """(A, n, J+1) choice probabilities for every area and voter draw."""
        a = alpha.reindex(columns=self.parties).values
        avail = np.isfinite(a)
        return self._probs(np.where(avail, a, 0.0), self.heterogeneity(params), avail)

    def expected_shares(self, alpha: pd.DataFrame, params: Params | None = None) -> pd.DataFrame:
        P = self.probabilities(alpha, params).mean(axis=1)
        return pd.DataFrame(P, index=alpha.index, columns=self.options)

    # -- preference structure ---------------------------------------------------
    def second_choice(
        self,
        alpha: pd.DataFrame,
        among: Sequence[str] | None = None,
        weights: Sequence[float] | None = None,
        params: Params | None = None,
        groups: dict[str, str] | None = None,
    ) -> pd.DataFrame:
        """Second-choice matrix (rows: first choice, cols: best other party in ``among``), in %.

        Uses the Plackett-Luce closed form: given voter draw i with option probabilities p,
        P(first = j, best of S \\ {j} = k) = p_j * p_k / sum_{l in S \\ {j}} p_l.
        Averaged over draws and areas (areas weighted by ``weights``, e.g. electorate size).
        ``groups`` merges parties into reporting groups (e.g. CDU and CSU -> "CDU/CSU");
        transitions within a group are dropped.
        """
        among = list(among or self.parties)
        P = self.probabilities(alpha, params)                       # (A, n, J+1)
        w = np.ones(P.shape[0]) if weights is None else np.asarray(weights, float)
        idx = [self.options.index(p) for p in among]
        Ps = P[:, :, idx]                                           # (A, n, m)
        tot = Ps.sum(axis=2, keepdims=True)                         # (A, n, 1)
        denom = tot - Ps                                            # sum over S \ {j}
        # joint[a, i, j, k] = p_j * p_k / denom_j  (k != j)
        joint = Ps[..., :, None] * Ps[..., None, :] / np.where(denom > 0, denom, np.inf)[..., :, None]
        m = len(among)
        joint[..., np.arange(m), np.arange(m)] = 0.0
        J = pd.DataFrame(np.einsum("a,aijk->jk", w, joint) / P.shape[1], index=among, columns=among)
        if groups:
            g = [groups.get(q, q) for q in among]
            order = list(dict.fromkeys(g))
            G = np.array([[gi == o for o in order] for gi in g], dtype=float)   # (m, groups)
            Jg = G.T @ J.values @ G
            np.fill_diagonal(Jg, 0.0)
            J = pd.DataFrame(Jg, index=order, columns=order)
        return J.div(J.sum(axis=1), axis=0) * 100

    def sample_utilities(self, alpha: pd.Series, rng=None, params: Params | None = None) -> pd.DataFrame:
        """Realised utilities for the voter draws in one area (n x options), for ballot rules."""
        rng = np.random.default_rng(rng)
        a = alpha.reindex(self.parties).values
        V = a[None, :] + self.heterogeneity(params)
        V = np.concatenate([np.zeros((self.n, 1)), V], axis=1)
        U = V + rng.gumbel(size=V.shape)
        return pd.DataFrame(U, columns=self.options)


# ---------------------------------------------------------------------------
# Ballot rules (closed forms on choice probabilities)
# ---------------------------------------------------------------------------

def transfer_votes(P: np.ndarray, options: Sequence[str], eliminated: Iterable[str]) -> np.ndarray:
    """Expected vote shares when ballots for ``eliminated`` parties transfer to the voter's
    best remaining party (Ersatzstimme / one round of ranked counting).

    P: (..., n, J+1) choice probabilities incl. abstention at index 0 (abstainers stay home).
    Returns (..., J+1) expected shares after transfer (eliminated parties get 0).
    Under Plackett-Luce, a voter whose first choice j is eliminated gives the transfer to
    remaining party k with probability p_k / sum_{l remaining parties} p_l.
    """
    options = list(options)
    elim = np.array([o in set(eliminated) for o in options])
    elim[0] = False
    keep = ~elim
    keep_party = keep.copy()
    keep_party[0] = False
    p_elim = (P * elim).sum(axis=-1, keepdims=True)                 # prob. first choice eliminated
    rem = P * keep_party
    rem_share = rem / np.where(rem.sum(axis=-1, keepdims=True) > 0, rem.sum(axis=-1, keepdims=True), np.inf)
    out = P * keep + p_elim * rem_share
    return out.mean(axis=-2)


def ranked_elimination(
    P: np.ndarray,
    options: Sequence[str],
    qualifies,
    max_rounds: int = 50,
) -> tuple[np.ndarray, list[str]]:
    """Iterative elimination (ranked list vote): drop the weakest party failing
    ``qualifies(shares: pd.Series) -> set`` until all remaining parties qualify.

    P: (n, J+1) or (A, n, J+1). Returns final expected shares (aggregated over areas by sum
    of per-area means, i.e. unweighted) and the elimination order.
    """
    options = list(options)
    eliminated: list[str] = []
    for _ in range(max_rounds):
        sh = transfer_votes(P, options, eliminated)
        if sh.ndim > 1:
            sh = sh.sum(axis=tuple(range(sh.ndim - 1)))
        s = pd.Series(sh, index=options).drop(ABSTAIN)
        s = s[~s.index.isin(eliminated)]
        ok = qualifies(s)
        failing = s[~s.index.isin(ok)]
        if failing.empty:
            return sh, eliminated
        eliminated.append(failing.idxmin())
    raise RuntimeError("ranked elimination did not converge")


# ---------------------------------------------------------------------------
# Structural calibration
# ---------------------------------------------------------------------------

@dataclass
class FitResult:
    params: Params
    alpha: pd.DataFrame
    target: pd.DataFrame
    fitted: pd.DataFrame
    loss: float
    opt: optimize.OptimizeResult


def fit_structural(
    electorate: Electorate,
    shares: pd.DataFrame,
    target: pd.DataFrame,
    row_weights: pd.Series | None = None,
    weights: Sequence[float] | None = None,
    ridge: float = 0.05,
    maxiter: int = 300,
    seed: int = 0,
    method: str = "L-BFGS-B",
    among: Sequence[str] | None = None,
    groups: dict[str, str] | None = None,
) -> FitResult:
    """Fit L and affective loadings so the simulated second-choice matrix matches ``target``.

    shares:  area x options target shares (e.g. one national row) — valence is re-solved
             for every parameter vector, so first choices always match exactly.
    target:  second-choice matrix in % (rows/cols = parties, as from survey data).
    row_weights: weight per row (e.g. sqrt of respondents per vote group).
    ridge:   L2 penalty on loadings (prefer spatial explanations).
    """
    among = list(among or target.columns)
    cols = list(target.columns)
    rows = list(target.index)
    rw = (pd.Series(1.0, index=rows) if row_weights is None else row_weights.reindex(rows).fillna(1.0)).values
    T = target.loc[rows, cols].values
    mask = ~np.isnan(T)
    p0 = electorate.params
    n_tri = p0.n_structural

    def loss(v):
        # cold-started, tightly converged valence -> smooth, deterministic loss
        p = p0.from_vector(v)
        alpha = electorate.solve_valence(shares, p, tol=1e-11)
        M = electorate.second_choice(alpha, among=among, weights=weights, params=p,
                                     groups=groups).loc[rows, cols].values
        err = np.where(mask, M - T, 0.0)
        return float((rw[:, None] * err ** 2).sum() / rw.sum()) + ridge * float((v[n_tri:] ** 2).sum())

    x0 = p0.to_vector()
    if np.allclose(x0[n_tri:], 0):  # break the symmetry between affective factors
        x0[n_tri:] = np.random.default_rng(seed).normal(0, 0.5, x0.size - n_tri)
    res = optimize.minimize(loss, x0, method=method, options={"maxiter": maxiter})
    p = p0.from_vector(res.x)
    alpha = electorate.solve_valence(shares, p)
    fitted = electorate.second_choice(alpha, among=among, weights=weights, params=p,
                                      groups=groups).loc[rows, cols]
    electorate.params = p
    return FitResult(params=p, alpha=alpha, target=target.loc[rows, cols], fitted=fitted, loss=res.fun, opt=res)
