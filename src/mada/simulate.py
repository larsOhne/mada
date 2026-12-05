"""Scenario simulation: perturbed elections, ballot rules, electoral laws, coalitions.

    m = load_model("data/reference/model_2025.json")
    sims = simulate(m, laws=LAWS, n_draws=200)
    coalition_table(sims)

Uncertainty: party valence shocks (log-odds) at national, Land and Wahlkreis level,
mimicking polling / campaign uncertainty around the calibrated election.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Callable, Mapping

import numpy as np
import pandas as pd

from .electorate import ABSTAIN, OTHER, transfer_votes
from .model import ElectionModel
from .seats import MINORITY_PARTIES, POPULATION, Allocation, allocate_2020, allocate_2025

UNION_BLOC = ("CDU", "CSU")


@dataclass
class Shocks:
    """Standard deviations of valence shocks (log-odds). 0.10 nationally ≈ ±1–2 pp for a 15–20 % party."""
    national: float = 0.10
    land: float = 0.05
    wk: float = 0.05


def perturb(model: ElectionModel, rng, shocks: Shocks) -> pd.DataFrame:
    a = model.alpha
    J = len(model.parties)
    land = model.wk_meta().reindex(a.index).land.values
    e = (rng.normal(0, shocks.national, J)[None, :]
         + rng.normal(0, shocks.land, (17, J))[land]
         + rng.normal(0, shocks.wk, a.shape))
    return a + e  # -inf stays -inf


# ---------------------------------------------------------------------------
# Ballot rules -> per-Wahlkreis Zweitstimmen
# ---------------------------------------------------------------------------

def _qualified_parties(zweit: pd.DataFrame, winners: pd.Series, threshold: float, min_direct: int | None):
    nat = zweit.drop(columns=[ABSTAIN, OTHER], errors="ignore").sum()
    valid = zweit.drop(columns=[ABSTAIN]).sum().sum()
    q = set(nat[nat / valid >= threshold].index) | (set(MINORITY_PARTIES) & set(nat.index))
    if min_direct:
        wins = winners.value_counts()
        q |= set(wins[wins >= min_direct].index)
    return q


def zweit_with_backup(model: ElectionModel, alpha: pd.DataFrame, erst: pd.DataFrame,
                      threshold: float = 0.05, min_direct: int | None = 3, ranked: bool = False) -> pd.DataFrame:
    """Zweitstimmen after Ersatzstimme (one transfer) or full ranked elimination (ranked=True)."""
    P = model.electorate.probabilities(alpha)                     # (W, n, J+1)
    opts = model.electorate.options
    elig = model.wk_meta().reindex(alpha.index).eligible.to_numpy(float)[:, None]
    winners = erst.drop(columns=[ABSTAIN, OTHER], errors="ignore").idxmax(axis=1)
    first = pd.DataFrame(P.mean(axis=1) * elig, index=alpha.index, columns=opts)
    eliminated: list[str] = []
    cur = first
    while True:
        q = _qualified_parties(cur, winners, threshold, min_direct)
        failing = [p for p in model.parties if p not in q and p not in eliminated]
        if not failing:
            return cur
        if ranked:  # eliminate the weakest failing party, then recount
            nat = cur[failing].sum()
            eliminated.append(nat.idxmin())
        else:
            eliminated += failing
        cur = pd.DataFrame(transfer_votes(P, opts, eliminated) * elig, index=alpha.index, columns=opts)
        if not ranked:
            return cur


# ---------------------------------------------------------------------------
# Laws
# ---------------------------------------------------------------------------

def law_2025(**kw) -> Callable:
    return lambda res: allocate_2025(res, **kw)


def law_2020(year: int = 2025, **kw) -> Callable:
    pop = POPULATION[max(y for y in POPULATION if y <= max(year, 2021))]
    return lambda res: allocate_2020(res, pop, **kw)


@dataclass
class Scenario:
    name: str
    law: Callable                     # ElectionResult -> Allocation
    ballot: str = "single"            # single | backup | ranked
    threshold: float = 0.05           # used by backup/ranked transfer rules
    min_direct: int | None = 3


DEFAULT_SCENARIOS = [
    Scenario("Geltendes Recht (2025)", law_2025()),
    Scenario("Hürde 3 %", law_2025(threshold=0.03), threshold=0.03),
    Scenario("Ohne Grundmandatsklausel", law_2025(min_direct=None), min_direct=None),
    Scenario("Ersatzstimme", law_2025(), ballot="backup"),
    Scenario("Rangfolgewahl (Liste)", law_2025(), ballot="ranked"),
    Scenario("Wahlrecht 2020", law_2020()),
]


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------

def simulate(model: ElectionModel, scenarios=DEFAULT_SCENARIOS, n_draws: int = 100,
             shocks: Shocks | None = None, seed: int = 0, include_baseline: bool = True) -> pd.DataFrame:
    """Monte Carlo over perturbed elections; returns long table (draw, scenario, party, seats, total)."""
    rng = np.random.default_rng(seed)
    shocks = shocks or Shocks()
    rows = []
    draws = ([None] if include_baseline else []) + list(range(n_draws))
    for d in draws:
        alpha = model.alpha if d is None else perturb(model, rng, shocks)
        zweit, erst = model.expected_votes(alpha)
        for sc in scenarios:
            z = zweit
            if sc.ballot in ("backup", "ranked"):
                z = zweit_with_backup(model, alpha, erst, sc.threshold, sc.min_direct, ranked=sc.ballot == "ranked")
            alloc: Allocation = sc.law(model.election_result(z, erst))
            for p, s in alloc.seats.items():
                rows.append((-1 if d is None else d, sc.name, p, int(s), alloc.total))
    return pd.DataFrame(rows, columns=["draw", "scenario", "party", "seats", "total"])


def merge_bloc(seats: pd.Series, bloc=UNION_BLOC, name="CDU/CSU") -> pd.Series:
    s = seats.copy()
    present = [b for b in bloc if b in s]
    if present:
        s[name] = s[present].sum()
        s = s.drop(present)
    return s


NAMED = {
    "Schwarz-Rot": ("CDU/CSU", "SPD"),
    "Kenia": ("CDU/CSU", "SPD", "Grüne"),
    "Schwarz-Grün": ("CDU/CSU", "Grüne"),
    "Deutschland": ("CDU/CSU", "SPD", "FDP"),
    "Jamaika": ("CDU/CSU", "Grüne", "FDP"),
    "Ampel": ("SPD", "Grüne", "FDP"),
    "Grün-Rot-Rot": ("SPD", "Grüne", "Linke"),
    "CDU/CSU + BSW + SPD": ("CDU/CSU", "SPD", "BSW"),
    "CDU/CSU + AfD": ("CDU/CSU", "AfD"),
}


def coalition_table(sims: pd.DataFrame, coalitions: Mapping[str, tuple] = NAMED) -> pd.DataFrame:
    """Share of draws (excl. baseline) in which each coalition has an absolute majority,
    plus the baseline (draw -1) seat total."""
    out = {}
    for (sc, d), g in sims.groupby(["scenario", "draw"]):
        s = merge_bloc(g.set_index("party").seats)
        total = g.total.iloc[0]
        for name, members in coalitions.items():
            seats = sum(s.get(m, 0) for m in members)
            out.setdefault((sc, name), []).append((d, seats, seats > total / 2))
    rows = []
    for (sc, name), vals in out.items():
        base = [v for v in vals if v[0] == -1]
        mc = [v for v in vals if v[0] != -1]
        rows.append({"scenario": sc, "coalition": name,
                     "seats_baseline": base[0][1] if base else np.nan,
                     "majority_baseline": base[0][2] if base else np.nan,
                     "p_majority": np.mean([v[2] for v in mc]) if mc else np.nan})
    return pd.DataFrame(rows)


def seat_table(sims: pd.DataFrame, draw: int = -1) -> pd.DataFrame:
    g = sims[sims.draw == draw]
    t = g.pivot_table(index="scenario", columns="party", values="seats", aggfunc="sum").fillna(0).astype(int)
    order = [p for p in ["Linke", "BSW", "SPD", "Grüne", "SSW", "FDP", "CDU", "CSU", "FW", "AfD"] if p in t]
    return t[order + [c for c in t if c not in order]]
