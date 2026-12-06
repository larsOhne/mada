"""End-to-end election model: calibrated electorate -> votes -> seats.

    m = ElectionModel.build(2025)       # data, positions, parties
    m.fit()                             # structural (CSES), valence per Wahlkreis, Erststimme
    res = m.election_result()           # ElectionResult for mada.seats

Zweitstimme: mada.electorate mixed logit, valence per Wahlkreis (exact fit).
Erststimme: same voter utilities plus a candidate term
    c_jw = kappa_j + delta * incumbent_jw + gamma * log(viability_jw)
with viability = expected Erststimme share in the Wahlkreis (fixed point), and
logit errors independent of the Zweitstimme errors (conditional on the voter draw).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import optimize

from .electorate import ABSTAIN, OTHER, Electorate, Params, fit_structural
from .positions import party_positions
from .seats import MINORITY_PARTIES, ElectionResult
from .targets import constituency_table, split_matrix

UNION = "CDU/CSU"
GROUPS = {"CDU": UNION, "CSU": UNION}
NAME_FIX = {"PIRATEN": "Piraten"}
TARGET_DIR = "data/reference/targets"

# Positions for parties without CHES / Wahl-O-Mat coverage (assumptions, documented in
# docs/wählermodell.md). SSW: centre-left, pro-European regional minority party.
FALLBACK_POSITIONS = {
    "SSW": {"econ": 3.5, "galtan": 3.0, "pop": 3.0},
    # satirical party; Wahl-O-Mat answers are close to Linke/Grüne, strongly anti-establishment
    "Die PARTEI": {"econ": 2.0, "galtan": 2.0, "pop": 6.5},
}


def _norm(p: str) -> str:
    return NAME_FIX.get(p, p)


@dataclass
class ElectionModel:
    year: int
    parties: list[str]
    table: pd.DataFrame                  # constituency table (normalised party names)
    positions: pd.DataFrame
    n: int = 3000
    k: int = 2
    seed: int = 0
    electorate: Electorate | None = None
    alpha: pd.DataFrame | None = None    # Zweitstimme valence, Wahlkreis x party
    erst: dict = field(default_factory=dict)
    min_share: float = 0.015             # parties below this national share are pooled as OTHER
    fit_info: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ build
    @classmethod
    def build(cls, year: int, min_share: float = 0.015, n: int = 3000, k: int = 2, seed: int = 0):
        ct = constituency_table(year).copy()
        ct["party"] = ct["party"].map(_norm)
        ct = ct[ct.group_type == "party"]
        nat = ct.groupby("party").zweit_votes.sum()
        valid = ct.drop_duplicates("wk").valid_zweit.sum()
        pos = party_positions(year)
        for p, v in FALLBACK_POSITIONS.items():
            if p not in pos.index:
                pos.loc[p] = pd.Series(v)
        main = [p for p in nat.index if (nat[p] / valid >= min_share or p in MINORITY_PARTIES)
                and p in pos.index]
        order = ["Linke", "BSW", "SPD", "Grüne", "FDP", "CDU", "CSU", "AfD"]
        parties = [p for p in order if p in main] + sorted(p for p in main if p not in order) + [OTHER]
        m = cls(year=year, parties=parties, table=ct, positions=pos.reindex(parties), n=n, k=k, seed=seed,
                min_share=min_share)
        loading_rows = [p for p in parties if p not in GROUPS] + [UNION]
        m.electorate = Electorate(parties, m.positions, Params.default(loading_rows, k=k),
                                  n=n, seed=seed, loading_map=GROUPS)
        return m

    # ----------------------------------------------------------- target data
    def _bucket(self, party: pd.Series) -> pd.Series:
        return party.where(party.isin(self.parties), OTHER)

    def wk_meta(self) -> pd.DataFrame:
        return self.table.drop_duplicates("wk").set_index("wk")[
            ["land", "eligible", "voters", "valid_erst", "valid_zweit"]]

    def shares(self, vote: str = "zweit", level: str = "wk") -> pd.DataFrame:
        """Area x options shares of the electorate (abstention = non-voters + invalid)."""
        t = self.table.assign(bucket=self._bucket(self.table.party))
        key = "wk" if level == "wk" else "land"
        votes = t.pivot_table(index=key, columns="bucket", values=f"{vote}_votes", aggfunc="sum").fillna(0)
        meta = self.wk_meta().reset_index()
        elig = meta.groupby(key).eligible.sum()
        votes[ABSTAIN] = elig - votes.sum(axis=1)
        return votes.reindex(columns=self.electorate.options).fillna(0).astype(float).div(elig.astype(float), axis=0)

    def survey_target(self) -> tuple[pd.DataFrame, pd.Series]:
        sc = pd.read_csv(f"{TARGET_DIR}/cses_{self.year}_second_choice.csv", comment="#").set_index("vote")
        n = pd.read_csv(f"{TARGET_DIR}/cses_{self.year}_n.csv", comment="#").set_index("vote")["n_second_choice"]
        sc = sc.rename(index=_norm, columns=_norm)
        keep = [c for c in sc.columns if c == UNION or c in self.parties]
        sc = sc.loc[[r for r in sc.index if r in keep], keep]
        return sc.astype(float), np.sqrt(n.rename(index=_norm).reindex(sc.index).fillna(1))

    # ------------------------------------------------------------------- fit
    def fit_structural(self, ridge: float = 0.02, maxiter: int = 300, n_struct: int = 1000):
        """Fit spatial scale, idiosyncratic tastes and affective loadings to the CSES
        second-choice matrix (on Land-level shares and ``n_struct`` voter draws for speed)."""
        target, rw = self.survey_target()
        land = self.shares(level="land")
        w = self.wk_meta().groupby("land").eligible.sum().reindex(land.index).to_numpy(dtype=float)
        among = [p for p in self.parties if GROUPS.get(p, p) in target.columns]
        el = self.electorate
        small = Electorate(el.parties, el.positions, el.params, n=min(n_struct, el.n), seed=self.seed + 1,
                           center=el.positions.reindex(el.parties).mean(),
                           scale=el.positions.reindex(el.parties).std(ddof=0).replace(0, 1),
                           loading_map=el.loading_map)
        res = fit_structural(small, land, target, row_weights=rw, weights=w,
                             ridge=ridge, maxiter=maxiter, among=among, groups=GROUPS)
        el.params = res.params
        self.fit_info["structural"] = res
        return res

    def fit_valence(self):
        self.alpha = self.electorate.solve_valence(self.shares(level="wk"))
        return self.alpha

    # -------------------------------------------------------------- Erststimme
    def _erst_inputs(self):
        t = self.table.assign(bucket=self._bucket(self.table.party))
        inc = (t[t.prev_winner].assign(v=1.0)
               .pivot_table(index="wk", columns="bucket", values="v", aggfunc="max"))
        inc = inc.reindex(index=self.alpha.index, columns=self.parties).fillna(0.0)
        return inc

    def _draw_subset(self, n: int) -> Electorate:
        """Shallow copy of the electorate restricted to the first ``n`` voter draws."""
        import copy
        el = copy.copy(self.electorate)
        el.n = min(n, el.n)
        el.xi, el.f, el.eta = el.xi[:el.n], el.f[:el.n], el.eta[:el.n]
        return el

    def _erst_kernel(self, theta, v_exp, base, H, avail, Pz_i):
        """Per-voter quantities for the Erststimme given expectations ``v_exp``.

        Voters who cast a Zweitstimme for party j choose a candidate by logit over
        V^E_k = V_k + kappa_k + delta*inc_k + gamma*log(viability_k) + omega*[k == j]
        (loyalty to the own list party); abstainers abstain. Returns
        (expV (W,n,J), a_j = p_j / denom_j (W,n,J), extra (W,n,J)) so that
        P(Z=j, E=k) = a_j * expV_k * (1 + (e^omega - 1)[k == j]).
        """
        U = base + theta["gamma"] * np.log(np.clip(v_exp, 1e-4, 1))[:, None, :] + H[None, :, :]
        U = np.where(avail[:, None, :], U, -np.inf)
        U = U - U.max(axis=2, keepdims=True)
        expV = np.exp(U)                                             # (W, n, J)
        S = expV.sum(axis=2, keepdims=True)
        bonus = np.expm1(theta.get("omega", 0.0))
        denom = S + bonus * expV                                    # denominators per Zweit party j
        a = Pz_i / denom
        return expV, a, bonus

    def erst_probabilities(self, theta: dict, alpha: pd.DataFrame | None = None, iters: int = 30,
                           el: Electorate | None = None, return_joint: bool = False):
        """Erststimme choice probabilities (W, n, J+1), expectations from a damped fixed point
        started at the Wahlkreis Zweitstimme strength. With ``return_joint`` also the
        national-weight-free joint array J[w, j, k] = sum_i P(Z=j, E=k) / n."""
        alpha = self.alpha if alpha is None else alpha
        el = self.electorate if el is None else el
        inc = self._erst_inputs().reindex(alpha.index).values
        kappa = np.array([theta["kappa"].get(p, 0.0) for p in self.parties])
        a_ = alpha.values
        avail = np.isfinite(a_)
        H = el.heterogeneity()
        Pz_full = el._probs(np.where(avail, a_, 0.0), H, avail)        # (W, n, J+1)
        Pz_i = Pz_full[:, :, 1:]
        base = (np.where(avail, a_, 0.0) + kappa[None, :] + theta["delta"] * inc)[:, None, :]
        pz = Pz_i.mean(axis=1)
        v = pz / pz.sum(axis=1, keepdims=True)
        for it in range(iters):
            expV, a, bonus = self._erst_kernel(theta, v, base, H, avail, Pz_i)
            # marginal E_k = expV_k * (sum_j a_j + bonus * a_k)
            E = expV * (a.sum(axis=2, keepdims=True) + bonus * a)
            sh = E.mean(axis=1)
            sh = sh / sh.sum(axis=1, keepdims=True)
            v = 0.5 * v + 0.5 * sh
        P = np.concatenate([Pz_full[:, :, :1], E], axis=2)
        if not return_joint:
            return P
        Jt = np.einsum("wnj,wnk->wjk", a, expV) / a.shape[1]
        Jt[:, np.arange(Jt.shape[1]), np.arange(Jt.shape[1])] *= (1 + bonus)
        return P, Jt

    def split_from_model(self, theta, el: Electorate | None = None, joint: np.ndarray | None = None) -> pd.DataFrame:
        """National Zweit -> Erst split matrix (% of Zweitstimme party) implied by the model."""
        if joint is None:
            _, joint = self.erst_probabilities(theta, el=el, return_joint=True)
        w = self.wk_meta().reindex(self.alpha.index).eligible.to_numpy(dtype=float)
        M = pd.DataFrame(np.einsum("w,wjk->jk", w, joint), index=self.parties, columns=self.parties)
        return M.div(M.sum(axis=1), axis=0) * 100

    def fit_erst(self, maxiter: int = 150, w_split: float = 1.0, n_sub: int = 300, iters: int = 15):
        """Fit kappa_j, delta, gamma to Wahlkreis Erststimme shares and the RWS split matrix.

        Uses the same fixed-point expectations as prediction (consistent estimation), on the
        first ``n_sub`` voter draws for speed. gamma is bounded to keep equilibria well-behaved.
        """
        obs = self.shares(vote="erst", level="wk")
        obs_p = obs[self.parties].div(obs[self.parties].sum(axis=1), axis=0).values
        split = split_matrix(self.year).rename(index=_norm, columns=_norm)
        rows = [p for p in self.parties if p in split.index and p != OTHER]
        cols = [p for p in self.parties if p in split.columns and p != OTHER]
        S = split.loc[rows, cols].values
        free = [p for p in self.parties if p != OTHER]
        el = self._draw_subset(n_sub)

        def unpack(x):
            return {"delta": x[0], "gamma": x[1], "omega": x[2], "kappa": dict(zip(free, x[3:]))}

        def loss(x):
            th = unpack(x)
            Pe, joint = self.erst_probabilities(th, el=el, iters=iters, return_joint=True)
            sh = Pe.mean(axis=1)[:, 1:]
            sh = sh / sh.sum(axis=1, keepdims=True)
            l_wk = np.nanmean((sh - obs_p) ** 2) * 1e4      # in pp^2
            M = self.split_from_model(th, joint=joint).loc[rows, cols].values
            l_split = np.nanmean((M - S) ** 2)
            return l_wk + w_split * l_split

        x0 = np.concatenate([[0.3, 0.5, 2.0], np.zeros(len(free))])
        bounds = [(-0.5, 1.5), (0.0, 1.0), (0.0, 8.0)] + [(-4, 4)] * len(free)
        res = optimize.minimize(loss, x0, method="L-BFGS-B", bounds=bounds, options={"maxiter": maxiter})
        self.erst = unpack(res.x)
        self.fit_info["erst"] = res
        return self.erst

    def fit(self, **kw):
        self.fit_structural(**kw)
        self.fit_valence()
        self.fit_erst()
        return self

    # --------------------------------------------------------------- outputs
    def expected_votes(self, alpha: pd.DataFrame | None = None, erst_theta: dict | None = None):
        """Expected Zweit- and Erststimmen per Wahlkreis (counts)."""
        alpha = self.alpha if alpha is None else alpha
        elig = self.wk_meta().reindex(alpha.index).eligible.to_numpy(dtype=float)[:, None]
        Pz = self.electorate.probabilities(alpha).mean(axis=1)
        Pe = self.erst_probabilities(erst_theta or self.erst, alpha=alpha).mean(axis=1)
        cols = self.electorate.options
        return (pd.DataFrame(Pz * elig, index=alpha.index, columns=cols),
                pd.DataFrame(Pe * elig, index=alpha.index, columns=cols))

    def election_result(self, zweit: pd.DataFrame | None = None, erst: pd.DataFrame | None = None) -> ElectionResult:
        """Build an ElectionResult (for mada.seats) from per-Wahlkreis vote counts."""
        if zweit is None or erst is None:
            z0, e0 = self.expected_votes()
            zweit = z0 if zweit is None else zweit
            erst = e0 if erst is None else erst
        meta = self.wk_meta().reindex(zweit.index)
        zp = zweit.drop(columns=[ABSTAIN, OTHER], errors="ignore")
        land = zp.groupby(meta.land).sum().round().astype(int)
        ep = erst.drop(columns=[ABSTAIN], errors="ignore")
        valid_e = ep.sum(axis=1)
        win = ep.drop(columns=[OTHER], errors="ignore").idxmax(axis=1)
        winners = pd.DataFrame({
            "wk": zweit.index, "land": meta.land.values, "party": win.values,
            "erst_pct": [ep.at[w, p] / valid_e[w] * 100 for w, p in zip(zweit.index, win)],
            "independent": False,
        })
        valid_z = int(round(zweit.drop(columns=[ABSTAIN]).sum().sum()))
        return ElectionResult(zweit=land, valid_zweit=valid_z, winners=winners,
                              zweit_wk=zp, year=self.year)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def save_params(model: ElectionModel, path) -> None:
    """Store calibrated structural + Erststimme parameters as JSON (valence is re-solved on load)."""
    import json
    p = model.electorate.params
    out = {
        "year": model.year, "parties": model.parties, "min_share": model.min_share, "n": model.n, "k": model.k, "seed": model.seed,
        "tau": p.tau, "L": p.L.tolist(), "loadings": p.loadings.to_dict(orient="index"),
        "erst": {"delta": float(model.erst["delta"]), "gamma": float(model.erst["gamma"]),
                 "omega": float(model.erst.get("omega", 0.0)),
                 "kappa": {k: float(v) for k, v in model.erst["kappa"].items()}},
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)


def load_model(path, n: int | None = None) -> ElectionModel:
    """Rebuild a calibrated model from :func:`save_params` output (re-solves Wahlkreis valence)."""
    import json
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    m = ElectionModel.build(d["year"], min_share=d.get("min_share", 0.015), n=n or d["n"], k=d["k"],
                            seed=d["seed"])
    if m.parties != d["parties"]:
        raise ValueError(f"party set changed: {m.parties} vs {d['parties']}")
    lo = pd.DataFrame.from_dict(d["loadings"], orient="index")
    m.electorate.params = Params(L=np.array(d["L"]), loadings=lo, tau=d["tau"])
    m.erst = d["erst"]
    m.fit_valence()
    return m
