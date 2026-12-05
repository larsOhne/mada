"""Bundestag seat allocation: current law (2025), previous law (2020/2021) and reform variants.

All allocators work on an :class:`ElectionResult` (Zweitstimmen per Land and party plus
constituency winners) so they can be fed official results or simulated elections.
See docs/spec_seat_allocation.md for the legal rules and validation figures.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

import numpy as np
import pandas as pd

LAND_CODES = {
    1: "SH", 2: "HH", 3: "NI", 4: "HB", 5: "NW", 6: "HE", 7: "RP", 8: "BW",
    9: "BY", 10: "SL", 11: "BE", 12: "BB", 13: "MV", 14: "SN", 15: "ST", 16: "TH",
}

# Parties of national minorities, exempt from the threshold (§4(2) Nr.2 BWahlG / §6(3) old).
MINORITY_PARTIES = frozenset({"SSW"})

# "Deutsche Bevölkerung" per Land used for the first Oberverteilung under the 2020 law
# (from the official Sitzberechnungen of the Bundeswahlleiterin).
POPULATION = {
    2021: {  # as of 31.05.2021
        1: 2_659_792, 2: 1_537_766, 3: 7_207_587, 4: 548_941, 5: 15_415_642, 6: 5_222_158,
        7: 3_610_865, 8: 9_313_413, 9: 11_328_866, 10: 865_191, 11: 2_942_960,
        12: 2_397_701, 13: 1_532_412, 14: 3_826_905, 15: 2_056_177, 16: 1_996_822,
    },
    2025: {  # as of 31.08.2024
        1: 2_657_134, 2: 1_502_059, 3: 7_082_149, 4: 544_084, 5: 15_193_402, 6: 5_127_211,
        7: 3_559_811, 8: 9_202_907, 9: 11_152_851, 10: 861_425, 11: 2_851_986,
        12: 2_376_793, 13: 1_477_841, 14: 3_723_328, 15: 1_979_000, 16: 1_933_156,
    },
}


# ---------------------------------------------------------------------------
# Apportionment methods
# ---------------------------------------------------------------------------

def apportion(
    votes: Mapping[str, float] | pd.Series,
    seats: int,
    method: str = "sainte-lague",
    minimum: Mapping[str, int] | None = None,
) -> pd.Series:
    """Distribute ``seats`` proportionally to ``votes``.

    method: "sainte-lague" (divisors 0.5, 1.5, …; standard rounding), "dhondt"
    (1, 2, 3, …; rounding down) or "hare" (largest remainder / Hare-Niemeyer).
    ``minimum`` gives per-party floors (used for Mindestsitzzahlen); with floors
    the divisor method assigns max(floor, quotient) and adjusts the divisor.
    Ties at the last seat are broken deterministically by vote count, then name
    (the law prescribes a lot).
    """
    v = pd.Series(votes, dtype=float)
    v = v[v > 0]
    out = pd.Series(0, index=v.index, dtype=int)
    if seats <= 0 or v.empty:
        return out
    if method == "hare":
        if minimum:
            raise NotImplementedError("minimum seats not supported for Hare-Niemeyer")
        q = v / v.sum() * seats
        out = np.floor(q).astype(int)
        rest = seats - out.sum()
        order = (q - out).sort_values(ascending=False, kind="stable").index[:rest]
        out[order] += 1
        return out.astype(int)
    if method not in ("sainte-lague", "dhondt"):
        raise ValueError(f"unknown method {method!r}")
    floor = pd.Series(minimum or {}, dtype=float).reindex(v.index).fillna(0).astype(int)
    if floor.sum() >= seats:
        return floor
    offset = 0.5 if method == "sainte-lague" else 1.0
    # divisor search: count_i(D) = max(floor_i, round(v_i / D)); bisect for the
    # largest divisor whose total does not exceed ``seats``.
    def counts(d: float) -> pd.Series:
        if method == "sainte-lague":
            c = np.floor(v / d + 0.5)
        else:
            c = np.floor(v / d)
        return np.maximum(c.astype(int), floor)

    lo, hi = 1e-9, v.sum() * 2 + 1
    for _ in range(200):
        mid = (lo + hi) / 2
        if counts(mid).sum() > seats:
            lo = mid
        else:
            hi = mid
    alloc = counts(hi)
    n = int(alloc.sum())
    if n < seats:  # exact ties at the boundary: hand out remaining seats by next quotient
        nxt = v / (alloc + offset)
        order = sorted(nxt.index, key=lambda p: (-nxt[p], -v[p], p))
        for p in order[: seats - n]:
            alloc[p] += 1
    return alloc.astype(int)


# ---------------------------------------------------------------------------
# Input data
# ---------------------------------------------------------------------------

@dataclass
class ElectionResult:
    """Minimal result data needed for seat allocation.

    zweit:        DataFrame index=Land (1-16), columns=party, Zweitstimmen (lists only).
    valid_zweit:  all valid Zweitstimmen nationally (threshold denominator).
    winners:      DataFrame [wk, land, party, erst_pct, independent] — plurality winner per Wahlkreis.
    zweit_wk:     optional DataFrame index=wk, columns=party (needed to subtract the
                  Zweitstimmen of voters of successful independents).
    """

    zweit: pd.DataFrame
    valid_zweit: int
    winners: pd.DataFrame
    zweit_wk: pd.DataFrame | None = None
    year: int | None = None

    @property
    def national(self) -> pd.Series:
        return self.zweit.sum().astype(int)

    def direct_wins(self) -> pd.Series:
        w = self.winners[~self.winners.independent]
        return w.groupby("party").size()


def result_from_kerg2(df: pd.DataFrame) -> ElectionResult:
    """Build an :class:`ElectionResult` from :func:`mada.data.load_kerg2` (include_system=True)."""
    year = int(df.year.iloc[0])
    land = df[(df.level == "Land") & (df.vote == 2) & (df.group_type == "party")]
    zweit = land.pivot_table(index="area_id", columns="party", values="votes", aggfunc="sum").fillna(0).astype(int)
    zweit = zweit.loc[:, zweit.sum() > 0]
    bund = df[(df.level == "Bund") & (df.party == "Gültige") & (df.vote == 2)]
    valid = int(bund.votes.iloc[0])
    wk = df[(df.level == "Wahlkreis") & (df.vote == 1) & (df.group_type != "system") & df.votes.notna()]
    idx = wk.groupby("area_id").votes.idxmax()
    w = wk.loc[idx, ["area_id", "parent_id", "party", "pct", "group_type"]].rename(
        columns={"area_id": "wk", "parent_id": "land", "pct": "erst_pct"})
    w["independent"] = w.group_type == "independent"
    w = w.drop(columns="group_type").astype({"land": int}).reset_index(drop=True)
    z = df[(df.level == "Wahlkreis") & (df.vote == 2) & (df.group_type == "party")]
    zweit_wk = z.pivot_table(index="area_id", columns="party", values="votes", aggfunc="sum").fillna(0)
    return ElectionResult(zweit=zweit, valid_zweit=valid, winners=w, zweit_wk=zweit_wk, year=year)


def _subtract_independent_voters(res: ElectionResult, erst_wk: pd.Series | None = None) -> pd.DataFrame:
    """Zweitstimmen per Land after removing voters of successful independents.

    Aggregate data has no Erst×Zweit cross-tab; we remove, in each such Wahlkreis, a share
    of every party's Zweitstimmen equal to the independent's Erststimmen share (approximation).
    """
    ind = res.winners[res.winners.independent]
    zweit = res.zweit.astype(float).copy()
    if ind.empty:
        return zweit
    if res.zweit_wk is None:
        raise ValueError("zweit_wk needed to handle successful independents")
    for _, r in ind.iterrows():
        removed = res.zweit_wk.loc[r.wk] * (r.erst_pct / 100)
        zweit.loc[r.land] = zweit.loc[r.land].sub(removed.reindex(zweit.columns).fillna(0))
    return zweit


# ---------------------------------------------------------------------------
# Allocation outcome
# ---------------------------------------------------------------------------

@dataclass
class Allocation:
    seats: pd.Series                       # party -> seats
    total: int
    qualified: list[str]
    lists: pd.DataFrame | None = None      # Land x party list seats (where computed)
    direct: pd.Series | None = None        # party -> constituency winners
    direct_seated: pd.Series | None = None # party -> seated constituency winners
    unseated: pd.DataFrame | None = None   # constituency winners without seat (2025 law)
    independents: int = 0
    info: dict = field(default_factory=dict)

    @property
    def majority(self) -> int:
        return self.total // 2 + 1

    def summary(self) -> pd.DataFrame:
        df = pd.DataFrame({"seats": self.seats})
        if self.direct is not None:
            df["direct"] = self.direct.reindex(df.index).fillna(0).astype(int)
        if self.direct_seated is not None:
            df["direct_seated"] = self.direct_seated.reindex(df.index).fillna(0).astype(int)
        return df.sort_values("seats", ascending=False)


def _qualified(
    national: pd.Series,
    valid: int,
    direct: pd.Series,
    threshold: float,
    min_direct: int | None,
    minority: Iterable[str],
    joint: Mapping[str, Iterable[str]] | None,
) -> list[str]:
    share = national / valid
    if joint:  # parties that share a parliamentary group may pass the threshold jointly
        for members in joint.values():
            members = [m for m in members if m in share.index]
            s = share[members].sum()
            for m in members:
                share[m] = max(share[m], s)
    q = set(share[share >= threshold].index)
    if min_direct:
        q |= set(direct[direct >= min_direct].index)
    q |= set(minority) & set(national[national > 0].index)
    return sorted(q, key=lambda p: -national[p])


# ---------------------------------------------------------------------------
# Current law (2023 reform as modified by BVerfG 2024) – used in 2025
# ---------------------------------------------------------------------------

def allocate_2025(
    res: ElectionResult,
    size: int = 630,
    threshold: float = 0.05,
    min_direct: int | None = 3,
    method: str = "sainte-lague",
    minority: Iterable[str] = MINORITY_PARTIES,
    joint_threshold: Mapping[str, Iterable[str]] | None = None,
    majority_clause: bool = True,
) -> Allocation:
    """Seat allocation under §§4-6 BWahlG (2025): fixed size, Zweitstimmendeckung."""
    winners = res.winners
    n_ind = int(winners.independent.sum())
    zweit = _subtract_independent_voters(res)
    national = zweit.sum()
    direct = res.direct_wins()
    qual = _qualified(national, res.valid_zweit, direct, threshold, min_direct, minority, joint_threshold)

    seats = apportion(national[qual], size - n_ind, method)
    total = size
    if majority_clause:
        counted = national[qual].sum()
        for p in qual:
            if national[p] > counted / 2 and seats[p] <= (size - n_ind) / 2:
                extra = (size - n_ind) // 2 + 1 - seats[p]
                seats[p] += extra
                total += extra

    # Unterverteilung to Landeslisten
    lists = pd.DataFrame(0, index=zweit.index, columns=qual, dtype=int)
    for p in qual:
        lists[p] = apportion(zweit[p], int(seats[p]), method).reindex(zweit.index).fillna(0).astype(int)

    # Zweitstimmendeckung: per Land list, top-k constituency winners by Erststimmen %
    w = winners[~winners.independent].copy()
    w["seated"] = False
    for (land, party), g in w.groupby(["land", "party"]):
        k = int(lists.at[land, party]) if party in qual else 0
        top = g.sort_values("erst_pct", ascending=False).index[:k]
        w.loc[top, "seated"] = True
    seated = w[w.seated].groupby("party").size()
    out = seats.copy()
    return Allocation(
        seats=out.sort_values(ascending=False),
        total=int(total),
        qualified=qual,
        lists=lists,
        direct=direct,
        direct_seated=seated,
        unseated=w[~w.seated].reset_index(drop=True),
        independents=n_ind,
        info={"law": "2025", "threshold": threshold, "min_direct": min_direct, "method": method},
    )


# ---------------------------------------------------------------------------
# Previous law (2013 rules; 2020 amendment) – used in 2013, 2017, 2021
# ---------------------------------------------------------------------------

def allocate_2020(
    res: ElectionResult,
    population: Mapping[int, int],
    base: int = 598,
    threshold: float = 0.05,
    min_direct: int | None = 3,
    method: str = "sainte-lague",
    minority: Iterable[str] = MINORITY_PARTIES,
    mean_rule: bool = True,
    max_unbalanced: int = 3,
    max_size: int = 2000,
) -> Allocation:
    """Seat allocation under §6 BWahlG as amended 2020 (overhang + compensation).

    ``mean_rule=False, max_unbalanced=0`` gives the 2013/2017 rules (full compensation).
    """
    winners = res.winners
    zweit = _subtract_independent_voters(res)
    national = zweit.sum()
    direct_all = res.direct_wins()
    qual = _qualified(national, res.valid_zweit, direct_all, threshold, min_direct, minority, None)

    # seats won by independents / sub-threshold parties / parties without a list in the Land
    has_list = {(l, p) for l in zweit.index for p in zweit.columns if zweit.at[l, p] > 0}
    w = winners.copy()
    w["deducted"] = w.independent | ~w.party.isin(qual) | ~w.apply(lambda r: (r.land, r.party) in has_list, axis=1)
    n_deduct = int(w.deducted.sum())
    w_party = w[~w.deducted]

    # 1st Oberverteilung: Länder by population; 1st Unterverteilung: lists per Land
    pop = pd.Series(population, dtype=float)
    kontingent = apportion(pop, base - n_deduct, method)
    first = pd.DataFrame(0, index=zweit.index, columns=qual, dtype=int)
    for land in zweit.index:
        first.loc[land] = apportion(zweit.loc[land, qual], int(kontingent[land]), method).reindex(qual).fillna(0)
    D = w_party.groupby(["land", "party"]).size().unstack(fill_value=0).reindex(index=zweit.index, columns=qual, fill_value=0)
    if mean_rule:
        mindest_list = np.maximum(D, np.ceil((first + D) / 2)).astype(int)
    else:
        mindest_list = np.maximum(D, first).astype(int)
    anspruch = np.maximum(first.sum(), mindest_list.sum()).astype(int)
    overhang_part = np.maximum(D - first, 0).sum()  # threatened overhang per party

    # increase house size until compensation holds (up to max_unbalanced overhang)
    for total in range(base - n_deduct, max_size):
        sl = apportion(national[qual], total, method)
        short = (anspruch - sl).clip(lower=0)
        unbal = np.minimum(short, overhang_part)
        if (short - unbal).sum() == 0 and unbal.sum() <= max_unbalanced:
            break
    else:
        raise RuntimeError("no house size found")
    seats = np.maximum(sl, anspruch).astype(int)

    # 2nd Unterverteilung: each list at least its Mindestsitzzahl
    lists = pd.DataFrame(0, index=zweit.index, columns=qual, dtype=int)
    for p in qual:
        lists[p] = apportion(zweit[p], int(seats[p]), method,
                             minimum=mindest_list[p].to_dict()).reindex(zweit.index).fillna(0)
    return Allocation(
        seats=(seats.sort_values(ascending=False)),
        total=int(seats.sum()) + n_deduct,
        qualified=qual,
        lists=lists,
        direct=direct_all,
        direct_seated=direct_all,
        independents=int(w.independent.sum()),
        info={"law": "2020" if mean_rule else "2013", "kontingent": kontingent,
              "first": first, "mindest_list": mindest_list, "anspruch": anspruch,
              "unbalanced": int(unbal.sum()), "deducted": n_deduct},
    )
