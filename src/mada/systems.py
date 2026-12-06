"""Catalogue of electoral systems applied to the simulated electorate.

Every system is a function ``fn(ctx) -> (seats: pd.Series, total: int)`` working on a
:class:`Context` (one simulated election: valence, expected Zweit-/Erststimmen, choice
probabilities). :func:`run_systems` evaluates all systems over Monte Carlo draws.

Ballots are derived from the voter model:
- list vote (Zweitstimme) and constituency vote (Erststimme, incl. tactical voting) as calibrated;
- ranked ballots (IRV, STV, Ersatzstimme, ranking list) from the full utility order
  (Plackett-Luce, closed form); for ranked candidate ballots the tactical term is switched off
  (sincere candidate utilities), because ranking removes the wasted-vote problem.

See docs/wahlsysteme_ergebnisse.md for definitions and results.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from .electorate import ABSTAIN, OTHER, transfer_votes
from .model import ElectionModel
from .seats import MINORITY_PARTIES, POPULATION, allocate_2020, allocate_2025, apportion
from .simulate import Shocks, perturb, zweit_with_backup

UNION = ("CDU", "CSU")
TOTAL = 630


# ---------------------------------------------------------------------------
# Context: one simulated election
# ---------------------------------------------------------------------------

@dataclass
class Context:
    model: ElectionModel
    alpha: pd.DataFrame
    zweit: pd.DataFrame                       # expected Zweitstimmen per WK (counts, incl. abstention)
    erst: pd.DataFrame                        # expected Erststimmen per WK (tactical, calibrated)
    _cache: dict = field(default_factory=dict)

    @property
    def parties(self) -> list[str]:
        return self.model.parties

    @property
    def options(self) -> list[str]:
        return self.model.electorate.options

    @property
    def land(self) -> pd.Series:
        return self.model.wk_meta().reindex(self.alpha.index).land

    @property
    def eligible(self) -> np.ndarray:
        return self.model.wk_meta().reindex(self.alpha.index).eligible.to_numpy(float)

    def result(self, zweit=None):
        key = ("result", id(zweit))
        if zweit is not None:
            return self.model.election_result(zweit, self.erst)
        if key not in self._cache:
            self._cache[key] = self.model.election_result(self.zweit, self.erst)
        return self._cache[key]

    def P_list(self) -> np.ndarray:
        """(W, n, J+1) list-vote choice probabilities."""
        if "P_list" not in self._cache:
            self._cache["P_list"] = self.model.electorate.probabilities(self.alpha)
        return self._cache["P_list"]

    def P_cand(self) -> np.ndarray:
        """(W, n, J+1) sincere candidate probabilities (no tactical term, no list loyalty)."""
        if "P_cand" not in self._cache:
            th = {**self.model.erst, "gamma": 0.0, "omega": 0.0}
            self._cache["P_cand"] = self.model.erst_probabilities(th, alpha=self.alpha, iters=1)
        return self._cache["P_cand"]

    def national_list(self) -> pd.Series:
        return self.zweit.drop(columns=[ABSTAIN]).sum()

    def winners(self) -> pd.Series:
        """Plurality winner per WK (calibrated Erststimme behaviour)."""
        return self.erst.drop(columns=[ABSTAIN, OTHER], errors="ignore").idxmax(axis=1)


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

def pr_national(votes: pd.Series, seats: int, threshold: float = 0.05, method: str = "sainte-lague",
                exempt=MINORITY_PARTIES, extra_qualified=(), joint_union: bool = False,
                include_other: bool = False) -> pd.Series:
    """National PR. ``include_other``: treat the pooled small parties ("Sonstige") as one list —
    appropriate only without an effective threshold, where those parties would win seats
    individually (their seats are then reported as "Sonstige")."""
    v = votes.drop(labels=[ABSTAIN] + ([] if include_other else [OTHER]), errors="ignore")
    total = votes.drop(labels=[ABSTAIN], errors="ignore").sum()
    share = v / total
    if joint_union:
        u = [p for p in UNION if p in share]
        share[u] = share[u].sum()
    q = set(share[share >= threshold].index) | (set(exempt) & set(v.index)) | set(extra_qualified)
    return apportion(v[sorted(q)], seats, method)


def fptp(ctx: Context) -> pd.Series:
    return ctx.winners().value_counts()


def _irv_winner(P: np.ndarray, options: list[str]) -> str:
    """Instant-runoff winner for one WK. P: (n, J+1) incl. abstention at 0."""
    eliminated: list[str] = []
    avail = [o for o, s in zip(options, P.mean(axis=0)) if o != ABSTAIN and s > 0]
    while True:
        sh = pd.Series(transfer_votes(P, options, eliminated), index=options).drop(ABSTAIN)
        sh = sh[[o for o in avail if o not in eliminated]]
        if sh.max() > sh.sum() / 2 or len(sh) <= 2:
            return sh.idxmax()
        eliminated.append(sh.idxmin())


def _runoff_winner(P: np.ndarray, options: list[str]) -> str:
    """Two-round system: majority in round 1, else head-to-head of the top two (pairwise PL)."""
    sh = pd.Series(P.mean(axis=0), index=options).drop(ABSTAIN)
    sh = sh[sh > 0]
    if sh.max() > sh.sum() / 2:
        return sh.idxmax()
    a, b = sh.nlargest(2).index
    ia, ib = options.index(a), options.index(b)
    pa, pb = P[:, ia], P[:, ib]
    share_a = np.mean(pa / (pa + pb))
    return a if share_a >= 0.5 else b


def _party_stv(votes: pd.Series, seats: int, P: np.ndarray, options: list[str]) -> pd.Series:
    """Party-level STV (Droop quota) with Plackett-Luce transfers from eliminated parties.

    Parties field enough candidates and surpluses stay within the party, so each party wins
    one seat per full quota. For the open seats, parties without a seat whose remainder is
    not among the ``open`` largest are eliminated one by one (smallest first) and their votes
    transferred; finally the open seats go to the largest remainders.
    """
    opts = list(options)
    total = votes.sum()
    q = total / (seats + 1)
    eliminated: list[str] = []
    while True:
        sh = pd.Series(transfer_votes(P, opts, eliminated), index=opts).drop(ABSTAIN)
        v = (sh * total / sh.sum()).drop(labels=eliminated)
        v = v[v > 0]
        full = np.floor(v / q).astype(int)
        open_seats = seats - int(full.sum())
        if open_seats <= 0:
            return apportion(v, seats, "dhondt")
        rem = (v - full * q).sort_values(ascending=False)
        top = set(rem.index[:open_seats])
        hopeless = [p for p in rem.index if full[p] == 0 and p not in top]
        if not hopeless:
            won = full.copy()
            won[list(rem.index[:open_seats])] += 1
            return won
        eliminated.append(min(hopeless, key=lambda p: v[p]))


def stv_districts(ctx: Context, wk_per_district: int = 2) -> pd.Series:
    """STV in multi-member districts: consecutive Wahlkreise (by number) within each Land,
    district magnitudes apportioned from 630 seats by electorate (≈ 4 seats each)."""
    meta = ctx.model.wk_meta().reindex(ctx.alpha.index)
    dist = []
    for land, g in meta.groupby("land"):
        ids = sorted(g.index)
        k = max(1, round(len(ids) / wk_per_district))
        for chunk in np.array_split(ids, k):
            dist.append(list(chunk))
    elig = pd.Series([meta.loc[d, "eligible"].sum() for d in dist], dtype=float)
    mag = apportion(elig, TOTAL)
    P = ctx.P_list()
    idx = {w: i for i, w in enumerate(ctx.alpha.index)}
    out = pd.Series(0, index=ctx.parties, dtype=int)
    for d, m in zip(dist, mag):
        rows = [idx[w] for w in d]
        Pd = P[rows].reshape(-1, P.shape[2])              # pool voters of the district
        w_el = np.repeat(meta.loc[d, "eligible"].to_numpy(float) / P.shape[1], P.shape[1])
        Pd_w = Pd * (w_el / w_el.mean())[:, None]          # weight by WK electorate
        votes = pd.Series(Pd_w.sum(axis=0), index=ctx.options).drop(ABSTAIN)
        out = out.add(_party_stv(votes, int(m), Pd_w, ctx.options), fill_value=0)
    return out.astype(int)


# ---------------------------------------------------------------------------
# Systems
# ---------------------------------------------------------------------------

def _seats(alloc):
    return alloc.seats, alloc.total


def s_current(ctx):
    return _seats(allocate_2025(ctx.result()))


def s_threshold(t):
    return lambda ctx: _seats(allocate_2025(ctx.result(), threshold=t))


def s_no_grundmandat(ctx):
    return _seats(allocate_2025(ctx.result(), min_direct=None))


def s_joint_union(ctx):
    return _seats(allocate_2025(ctx.result(), joint_threshold={"Union": list(UNION)}))


def s_method(m):
    return lambda ctx: _seats(allocate_2025(ctx.result(), method=m))


def s_backup(ranked):
    def f(ctx):
        z = zweit_with_backup(ctx.model, ctx.alpha, ctx.erst, 0.05, 3, ranked=ranked)
        return _seats(allocate_2025(ctx.model.election_result(z, ctx.erst)))
    return f


def s_law2020(ctx):
    return _seats(allocate_2020(ctx.result(), POPULATION[2025]))


def s_law2013(ctx):
    return _seats(allocate_2020(ctx.result(), POPULATION[2025], mean_rule=False, max_unbalanced=0))


def s_all_winners_overhang(ctx):
    """NZ-style: list seats as now, but every constituency winner keeps the seat (uncompensated)."""
    a = allocate_2025(ctx.result())
    extra = a.unseated.groupby("party").size() if a.unseated is not None and len(a.unseated) else pd.Series(dtype=int)
    seats = a.seats.add(extra, fill_value=0).astype(int)
    return seats, int(a.total + extra.sum())


def s_fptp(ctx):
    s = fptp(ctx)
    return s, int(s.sum())


def s_grabenwahl(ctx):
    """Parallel: 299 constituency seats (plurality) + 331 list seats (5 %, no compensation)."""
    wk = fptp(ctx)
    lst = pr_national(ctx.national_list(), TOTAL - 299, 0.05)
    s = wk.add(lst, fill_value=0).astype(int)
    return s, TOTAL


def s_irv(ctx):
    P = ctx.P_cand()
    w = [_irv_winner(P[i], ctx.options) for i in range(P.shape[0])]
    s = pd.Series(w).value_counts()
    return s, int(s.sum())


def s_two_round(ctx):
    P = ctx.P_cand()
    w = [_runoff_winner(P[i], ctx.options) for i in range(P.shape[0])]
    s = pd.Series(w).value_counts()
    return s, int(s.sum())


def s_greek_bonus(ctx):
    """Greek sliding bonus (2023 law scaled to 630): largest list (CDU/CSU jointly) with ≥ 25 %
    gets 20/300 seats, +1/300 per 0.5 pp, max 50/300 at 40 %; rest by Sainte-Laguë, 3 % threshold."""
    v = ctx.national_list()
    total = v.sum()
    blocs = v.drop(labels=[OTHER], errors="ignore").copy()
    u = [p for p in UNION if p in blocs]
    blocs = blocs.drop(labels=u)
    blocs["CDU/CSU"] = v[u].sum()
    top = blocs.idxmax()
    s_top = blocs[top] / total * 100
    bonus300 = 0 if s_top < 25 else min(50, 20 + int((s_top - 25) / 0.5))
    bonus = round(bonus300 * TOTAL / 300)
    seats = pr_national(v, TOTAL - bonus, 0.03)
    if bonus:
        if top == "CDU/CSU":
            split = apportion(v[u], bonus)
            seats = seats.add(split, fill_value=0)
        else:
            seats[top] = seats.get(top, 0) + bonus
    return seats.astype(int), TOTAL


def s_regional_dhondt(ctx):
    """Spain-like: seats per Land by population, D'Hondt per Land, 3 % threshold per Land."""
    land_seats = apportion(pd.Series(POPULATION[2025], dtype=float), TOTAL)
    z = ctx.zweit.drop(columns=[ABSTAIN]).groupby(ctx.land).sum()
    out = pd.Series(0, index=ctx.parties, dtype=int)
    for land, row in z.iterrows():
        out = out.add(pr_national(row, int(land_seats[land]), 0.03, method="dhondt"), fill_value=0)
    return out.astype(int), TOTAL


def s_national_pr(threshold, method="sainte-lague", include_other=False):
    def f(ctx):
        return pr_national(ctx.national_list(), TOTAL, threshold, method, include_other=include_other), TOTAL
    return f


def s_stv(ctx):
    s = stv_districts(ctx)
    return s, int(s.sum())


@dataclass
class System:
    key: str
    name: str
    category: str
    fn: Callable
    description: str
    # Return of strategically deserting voters (see ReturnScenario): None = no return (wasted-vote
    # logic as under current law), 0.0 = full return for every small party, t > 0 = return only for
    # parties whose returned share reaches t (threshold credible), applied per party.
    returns: float | None = None


SYSTEMS: list[System] = [
    # A. geltendes Recht und Parameter
    System("current", "Geltendes Recht (2025)", "Geltendes Recht & Varianten", s_current,
           "5 %-Hürde, Grundmandatsklausel (3), Zweitstimmendeckung, Sainte-Laguë, 630 Sitze"),
    System("t4", "Hürde 4 %", "Geltendes Recht & Varianten", s_threshold(0.04), "wie geltendes Recht, Hürde 4 %",
           returns=0.04),
    System("t3", "Hürde 3 %", "Geltendes Recht & Varianten", s_threshold(0.03), "wie geltendes Recht, Hürde 3 %",
           returns=0.03),
    System("t0", "Ohne Hürde", "Geltendes Recht & Varianten", s_national_pr(0.0, include_other=True),
           "keine Sperrklausel; Parteien unter 0,4 % zusammengefasst als „Sonstige“", returns=0.0),
    System("nogm", "Ohne Grundmandatsklausel", "Geltendes Recht & Varianten", s_no_grundmandat, "nur 5 %-Hürde"),
    System("joint", "Gemeinsame Hürde CDU/CSU", "Geltendes Recht & Varianten", s_joint_union, "CDU und CSU gemeinsam an der Hürde gemessen"),
    System("dhondt", "D'Hondt", "Geltendes Recht & Varianten", s_method("dhondt"), "Verteilung nach D'Hondt statt Sainte-Laguë"),
    System("hare", "Hare-Niemeyer", "Geltendes Recht & Varianten", s_method("hare"), "Verteilung nach Hare-Niemeyer"),
    # B. neue Stimmzettel
    System("backup", "Ersatzstimme", "Neue Stimmzettel", s_backup(False), "Stimmen für Parteien unter der Hürde gehen an die nächstliebste Partei", returns=0.0),
    System("ranked", "Rangfolgewahl (Liste)", "Neue Stimmzettel", s_backup(True), "schwächste Partei unter der Hürde scheidet aus, Übertragung, neu zählen", returns=0.0),
    # C. frühere / Überhang-Varianten
    System("law2020", "Wahlrecht 2020", "Frühere Wahlrechte & Überhang", s_law2020, "Überhang + Ausgleich, bis 3 unausgeglichene Überhänge (598 Basis)"),
    System("law2013", "Wahlrecht 2013/17", "Frühere Wahlrechte & Überhang", s_law2013, "voller Ausgleich aller Überhänge (598 Basis)"),
    System("overhang", "Alle Wahlkreissieger, Überhang ohne Ausgleich", "Frühere Wahlrechte & Überhang", s_all_winners_overhang, "Neuseeland-ähnlich: kein Wahlkreis verwaist, Überhänge bleiben"),
    # D. Mehrheits- und Mischsysteme
    System("graben", "Grabenwahlsystem", "Mehrheits- & Mischsysteme", s_grabenwahl, "299 Wahlkreissitze (relative Mehrheit) + 331 Listensitze (5 %), ohne Verrechnung"),
    System("fptp", "Relative Mehrheitswahl (UK)", "Mehrheits- & Mischsysteme", s_fptp, "nur 299 Wahlkreise, relative Mehrheit"),
    System("irv", "Integrierte Stichwahl (AUS)", "Mehrheits- & Mischsysteme", s_irv, "299 Wahlkreise, Rangfolge, Übertragung bis absolute Mehrheit", returns=0.0),
    System("tworound", "Zwei Wahlgänge (FRA)", "Mehrheits- & Mischsysteme", s_two_round, "299 Wahlkreise, Stichwahl der zwei Stärksten"),
    System("greek", "Mehrheitsbonus (GRC)", "Mehrheits- & Mischsysteme", s_greek_bonus, "Bonus 20–50 von 300 Sitzen für stärkste Liste ab 25 %, 3 %-Hürde", returns=0.03),
    # E. Verhältniswahl-Varianten
    System("regional", "Verhältniswahl je Land, D'Hondt (ESP)", "Verhältniswahl-Varianten", s_regional_dhondt, "Sitze je Land nach Bevölkerung, D'Hondt, 3 % je Land", returns=0.03),
    System("dk", "Bundesweite Verhältniswahl, 2 % (DNK/SWE)", "Verhältniswahl-Varianten", s_national_pr(0.02), "Ausgleich national, Hürde 2 %", returns=0.02),
    System("nl", "Reine Verhältniswahl (NLD)", "Verhältniswahl-Varianten", s_national_pr(1 / TOTAL, "dhondt", include_other=True),
           "D'Hondt, natürliche Hürde (1 Sitz); Parteien unter 0,4 % als „Sonstige“", returns=0.0),
    System("stv", "Übertragbare Einzelstimme (IRL)", "Verhältniswahl-Varianten", s_stv, "≈ 4er-Wahlkreise (je 2 Wahlkreise zusammengelegt), Rangfolge, Droop-Quote", returns=0.0),
]


# ---------------------------------------------------------------------------
# Return of strategically deserting voters
# ---------------------------------------------------------------------------

def eu_shares(path="data/raw/bwl/ew24_kerg2.csv", parties=None) -> pd.Series:
    """National list shares (of valid votes) at the European election 2024 (no threshold).

    With ``parties``, parties outside that set are pooled as OTHER."""
    from .data import load_kerg2
    from .model import _norm
    d = load_kerg2(path)
    z = d[(d.level == "Bund") & (d.group_type == "party")].groupby("party").votes.sum()
    z.index = z.index.map(_norm)
    if parties is not None:
        z = z.groupby(z.index.where(z.index.isin(parties), OTHER)).sum()
    return z / z.sum()


@dataclass
class ReturnScenario:
    """Sincere vote of small parties freed from the wasted-vote problem.

    Observed Bundestag shares contain strategic desertion from parties without a realistic chance
    of 5 %. For each small party j (Bundestag share below ``max_share``) the sincere target is
    interpolated geometrically between the Bundestag 2025 and the European election 2024 share,
    s_j(rho) = s_BTW * (s_EU / s_BTW) ** rho, and a uniform valence boost is solved so the
    baseline electorate reaches it. rho = 0: no return, rho = 1: European election level. The EU
    level is an upper bound (second-order election effects also favour small parties).
    """
    rho: float = 0.5
    max_share: float = 0.02
    reference: pd.Series | None = None        # EU shares; default eu_shares()

    def boost(self, model: ElectionModel, iters: int = 8) -> pd.Series:
        """Log-valence boost per party (0 for parties without return)."""
        eu = self.reference if self.reference is not None else eu_shares(parties=model.parties)
        el = model.electorate
        nat = model.expected_votes()[0].drop(columns=[ABSTAIN]).sum()
        btw = nat / nat.sum()
        # OTHER is excluded: its EU share pools many lists that did not stand in 2025
        small = [p for p in model.parties if btw[p] < self.max_share and p not in MINORITY_PARTIES
                 and p != OTHER and eu.get(p, 0) > btw[p]]
        target = pd.Series({p: btw[p] * (eu[p] / btw[p]) ** self.rho for p in small})
        b = pd.Series(0.0, index=model.parties)
        if self.rho == 0 or not small:
            return b
        elig = model.wk_meta().reindex(model.alpha.index).eligible.to_numpy(float)[:, None]

        def log_share(b):
            P = el.probabilities(model.alpha + b.reindex(model.alpha.columns).fillna(0)).mean(axis=1)
            v = pd.Series((P * elig).sum(axis=0), index=el.options).drop(ABSTAIN)
            return np.log(v[small] / v.sum())

        # per-party secant iteration on log share (d log s / d b < 1 with heterogeneity)
        goal = np.log(target)
        ls = log_share(b)
        slope = pd.Series(1.0, index=small)
        for _ in range(iters):
            step = (goal - ls) / slope
            b[small] += step
            new = log_share(b)
            moved = step.abs() > 1e-9
            slope[moved] = ((new - ls)[moved] / step[moved]).clip(0.1, 1.5)
            ls = new
            if (goal - ls).abs().max() < 1e-5:
                break
        return b

    @staticmethod
    def shares(model: ElectionModel, b: pd.Series) -> pd.Series:
        z = model.expected_votes(model.alpha + b.reindex(model.alpha.columns).fillna(0))[0]
        v = z.drop(columns=[ABSTAIN]).sum()
        return v / v.sum()


def _returning(system: System, b: pd.Series, returned: pd.Series) -> frozenset:
    """Parties whose voters return under ``system`` (credible threshold rule)."""
    if system.returns is None:
        return frozenset()
    cand = b[b != 0].index
    return frozenset(p for p in cand if returned[p] >= system.returns)


# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------

def run_systems(model: ElectionModel, systems=SYSTEMS, n_draws: int = 100, shocks: Shocks | None = None,
                seed: int = 0, include_baseline: bool = True, progress: bool = True,
                returns: ReturnScenario | None = None) -> pd.DataFrame:
    """Long table: draw (-1 = baseline), system key, party, seats, total.

    With ``returns``, systems that remove (or lower) the wasted-vote problem see the small parties'
    returning voters: their valence is raised by the scenario's boost (computed once on the baseline,
    then shocked like every other valence)."""
    rng = np.random.default_rng(seed)
    shocks = shocks or Shocks()
    rows = []
    draws = ([-1] if include_baseline else []) + list(range(n_draws))
    if returns is not None and returns.rho > 0:
        b = returns.boost(model)
        full = ReturnScenario.shares(model, b)
        sets = {s.key: _returning(s, b, full) for s in systems}
    else:
        b, sets = None, {s.key: frozenset() for s in systems}
    t0 = time.time()
    for d in draws:
        alpha0 = model.alpha if d == -1 else perturb(model, rng, shocks)
        ctxs: dict[frozenset, Context] = {}

        def ctx_for(ret: frozenset) -> Context:
            if ret not in ctxs:
                a = alpha0
                if ret:
                    a = alpha0 + b.where(b.index.isin(list(ret)), 0.0).reindex(alpha0.columns).fillna(0)
                z, e = model.expected_votes(a)
                ctxs[ret] = Context(model, a, z, e)
            return ctxs[ret]

        for s in systems:
            ctx = ctx_for(sets[s.key])
            seats, total = s.fn(ctx)
            for p, v in seats.items():
                if v > 0:
                    rows.append((d, s.key, p, int(v), int(total)))
        if progress and (d % 10 == 0 or d == -1):
            print(f"draw {d}: {time.time() - t0:.0f}s", flush=True)
    return pd.DataFrame(rows, columns=["draw", "system", "party", "seats", "total"])


def systems_table() -> pd.DataFrame:
    return pd.DataFrame([(s.key, s.name, s.category, s.description) for s in SYSTEMS],
                        columns=["system", "name", "category", "description"])
