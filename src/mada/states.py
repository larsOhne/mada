"""State elections (Landtagswahlen), state governments and the Bundesrat.

Small reference tables live in ``data/reference/`` (tracked, see docs/data_state_elections.md):

- ``landtag_results.csv``   – state-level votes/% /seats per party, latest + previous election per Land
- ``landtag_elections.csv`` – one row per election (turnout, total seats, threshold, system, next election)
- ``state_governments.csv`` – current governments and Bundesrat votes (Art. 51(2) GG)
- ``state_governments_history.csv`` – cabinets since 2013 (for Bundesrat majorities over time)

Municipality / constituency-level data (GERDA, official open data) are downloaded with
``scripts/fetch_state_data.py`` into ``data/raw/states/`` and are not loaded here.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

__all__ = [
    "LAND_IDS",
    "LAND_ABBR",
    "load_landtag_results",
    "load_landtag_elections",
    "load_state_governments",
    "load_state_governments_history",
    "bundesrat_votes",
    "bundesrat_coalition_votes",
    "BUNDESRAT_TOTAL",
    "BUNDESRAT_MAJORITY",
]

REF = Path(__file__).resolve().parents[2] / "data" / "reference"

#: Official Land numbering (as in the Bundeswahlleiterin files).
LAND_IDS: dict[int, str] = {
    1: "Schleswig-Holstein", 2: "Hamburg", 3: "Niedersachsen", 4: "Bremen", 5: "Nordrhein-Westfalen",
    6: "Hessen", 7: "Rheinland-Pfalz", 8: "Baden-Württemberg", 9: "Bayern", 10: "Saarland",
    11: "Berlin", 12: "Brandenburg", 13: "Mecklenburg-Vorpommern", 14: "Sachsen", 15: "Sachsen-Anhalt",
    16: "Thüringen",
}
LAND_ABBR: dict[int, str] = {
    1: "SH", 2: "HH", 3: "NI", 4: "HB", 5: "NW", 6: "HE", 7: "RP", 8: "BW", 9: "BY", 10: "SL",
    11: "BE", 12: "BB", 13: "MV", 14: "SN", 15: "ST", 16: "TH",
}

BUNDESRAT_TOTAL = 69  # with current populations
BUNDESRAT_MAJORITY = 35  # absolute majority of 69 votes (two-thirds: 46)


def _read(name: str, path: str | Path | None) -> pd.DataFrame:
    """Read a reference CSV, skipping its leading '#' header lines (not comment='#': '#' occurs in data)."""
    p = Path(path or REF / name)
    with p.open(encoding="utf-8") as f:
        skip = 0
        for line in f:
            if not line.startswith("#"):
                break
            skip += 1
    return pd.read_csv(p, skiprows=skip)


def load_landtag_elections(path: str | Path | None = None) -> pd.DataFrame:
    """One row per Landtagswahl (latest, previous, and the annulled Berlin 2021 election)."""
    df = _read("landtag_elections.csv", path)
    df["election_date"] = pd.to_datetime(df["election_date"])
    return df


def load_landtag_results(path: str | Path | None = None, *, latest_only: bool = False,
                         main_only: bool = False, include_annulled: bool = False) -> pd.DataFrame:
    """Tidy state-level Landtagswahl results.

    Columns: ``land_id, land, election_date, election_year, party, vote_type, votes, pct, seats,
    direct_seats, source_url``.

    Parameters
    ----------
    latest_only:
        keep only the most recent election per Land.
    main_only:
        keep only the seat-relevant vote type per election (Zweitstimme; ``single`` in one-vote
        systems; Bayern ``total`` = Erst+Zweit; Hamburg/Bremen ``list_5votes``).
    include_annulled:
        keep the annulled Berlin 2021 election (dropped by default).
    """
    df = _read("landtag_results.csv", path)
    df["election_date"] = pd.to_datetime(df["election_date"])
    for c in ("votes", "seats", "direct_seats"):
        df[c] = df[c].astype("Int64")
    el = load_landtag_elections()
    if not include_annulled:
        keep = el.loc[~el["status"].str.startswith("annulled"), ["land_id", "election_date"]]
        df = df.merge(keep, on=["land_id", "election_date"])
    if main_only:
        df = df.merge(el[["land_id", "election_date", "main_vote_type"]], on=["land_id", "election_date"])
        df = df[df["vote_type"] == df["main_vote_type"]].drop(columns="main_vote_type")
    if latest_only:
        last = df.groupby("land_id")["election_date"].transform("max")
        df = df[df["election_date"] == last]
    return df.reset_index(drop=True)


def load_state_governments(path: str | Path | None = None) -> pd.DataFrame:
    """Current state governments with Bundesrat votes.

    ``government_parties`` is a ``+``-separated list (first = party of the head of government).
    A ``parties`` column with the parsed list is added.
    """
    df = _read("state_governments.csv", path)
    df["parties"] = df["government_parties"].str.split("+")
    return df


def load_state_governments_history(path: str | Path | None = None) -> pd.DataFrame:
    """State cabinets in office since 1 Jan 2013 (``start``/``end`` as datetimes, end NaT = in office)."""
    df = _read("state_governments_history.csv", path)
    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["parties"] = df["government_parties"].str.split("+")
    return df


def bundesrat_votes(population):
    """Bundesrat votes per Art. 51(2) GG for a population (scalar or array-like).

    At least 3 votes; more than 2 million inhabitants: 4; more than 6 million: 5;
    more than 7 million: 6.
    """
    p = np.asarray(population, dtype=float)
    v = np.select([p > 7_000_000, p > 6_000_000, p > 2_000_000], [6, 5, 4], default=3)
    if np.ndim(population) == 0:
        return int(v)
    if isinstance(population, pd.Series):
        return pd.Series(v, index=population.index, name="bundesrat_votes")
    return v


def bundesrat_coalition_votes(parties: Iterable[str], governments: pd.DataFrame | None = None,
                              mode: str = "only") -> int:
    """Bundesrat votes of Länder whose government consists of the given parties.

    mode="only": every governing party is in ``parties`` (a reliable 'yes' bloc);
    mode="any":  at least one governing party is in ``parties`` (Länder with a veto player).
    CDU and CSU are treated as distinct names; pass both for the Union.
    """
    gov = load_state_governments() if governments is None else governments
    ps = set(parties)
    sets = gov["government_parties"].str.split("+").map(set)
    if mode == "only":
        mask = sets.map(lambda s: s <= ps)
    elif mode == "any":
        mask = sets.map(lambda s: bool(s & ps))
    else:
        raise ValueError("mode must be 'only' or 'any'")
    return int(gov.loc[mask, "bundesrat_votes"].sum())
