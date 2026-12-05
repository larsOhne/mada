"""Loaders for official Bundeswahlleiterin result files.

The main entry point is :func:`load_kerg2`, which turns a ``kerg2.csv``
("Ergebnisse nach Wahlkreisen", long format) into a tidy DataFrame.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

__all__ = [
    "PARTY_ALIASES",
    "normalize_party",
    "load_kerg2",
    "vote_shares",
    "constituency_winners",
    "land_names",
]

#: Mapping from official spellings to the short names used throughout mada.
PARTY_ALIASES: dict[str, str] = {
    "GRÜNE": "Grüne",
    "BÜNDNIS 90/DIE GRÜNEN": "Grüne",
    "DIE LINKE": "Linke",
    "Die Linke": "Linke",
    "DIE LINKE.": "Linke",
    "FREIE WÄHLER": "FW",
    "BSW": "BSW",
}

LEVELS = {"Bund": "Bund", "Land": "Land", "Wahlkreis": "Wahlkreis"}
_PREAMBLE_LINES = 9  # header is on line 10


GROUP_TYPES = {
    "Partei": "party",
    "Einzelbewerber/Wählergruppe": "independent",
    "System-Gruppe": "system",
}


def normalize_party(name: str) -> str:
    """Return mada's short party name for an official group name."""
    if not isinstance(name, str):
        return name
    name = name.strip()
    return PARTY_ALIASES.get(name, name)


def _to_float(s: pd.Series) -> pd.Series:
    """Parse German-formatted numbers ("1.234,5") to float."""
    s = s.astype("string").str.strip()
    s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s.replace({"": pd.NA, "–": pd.NA, "-": pd.NA}), errors="coerce")


def load_kerg2(path: str | Path, include_system: bool = False) -> pd.DataFrame:
    """Load a ``kerg2.csv`` result file into a tidy DataFrame.

    Parameters
    ----------
    path
        Path to e.g. ``data/raw/bwl/btw25_kerg2.csv``.
    include_system
        If True, keep the "System-Gruppe" rows (Wahlberechtigte, Wählende,
        Ungültige, Gültige) as pseudo-parties; their ``vote`` may be missing.

    Returns
    -------
    DataFrame with columns ``year, level, area_id, area_name, parent_id,
    party, group_type, vote, votes, pct`` (``group_type`` is "party",
    "independent" or "system"; plus ``elected`` – the party of the seated
    constituency winner, or "–" if the winner was not seated – when the
    file has a ``Gewählt`` column, i.e. 2025 onwards).
    """
    raw = pd.read_csv(
        path,
        sep=";",
        skiprows=_PREAMBLE_LINES,
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False,
        na_values=[""],
    )
    raw.columns = [c.strip() for c in raw.columns]
    if not include_system:
        raw = raw[raw["Gruppenart"] != "System-Gruppe"]

    out = pd.DataFrame(
        {
            "year": pd.to_datetime(raw["Wahltag"], format="%d.%m.%Y").dt.year.astype(int),
            "level": raw["Gebietsart"].map(LEVELS),
            "area_id": pd.to_numeric(raw["Gebietsnummer"]).astype(int),
            "area_name": raw["Gebietsname"].str.strip(),
            "parent_id": pd.to_numeric(raw["UegGebietsnummer"], errors="coerce").astype("Int64"),
            "party": raw["Gruppenname"].map(normalize_party),
            "group_type": raw["Gruppenart"].map(GROUP_TYPES).fillna("other"),
            "vote": pd.to_numeric(raw["Stimme"], errors="coerce").astype("Int64"),
            "votes": _to_float(raw["Anzahl"]).astype("Int64"),
            "pct": _to_float(raw["Prozent"]),
        }
    )
    if "Gewählt" in raw.columns:
        out["elected"] = raw["Gewählt"].map(normalize_party)
    return out.reset_index(drop=True)


def vote_shares(
    df: pd.DataFrame,
    vote: int = 2,
    level: str = "Bund",
    area_id: int | None = None,
    keep: list[str] | None = None,
    min_pct: float | None = None,
    other: str = "Sonstige",
) -> pd.Series:
    """Percent shares per party for one area, small parties folded into ``other``.

    By default the national (``level="Bund"``) Zweitstimme result is returned.
    Parties in ``keep`` are always shown; with ``min_pct`` every party at or
    above that share is shown too. If neither is given, parties with >= 1 %
    are kept. Result is sorted descending with ``other`` last.
    """
    sel = df[(df["level"] == level) & (df["vote"] == vote)]
    if area_id is not None:
        sel = sel[sel["area_id"] == area_id]
    s = sel.groupby("party")["votes"].sum().astype(float)
    s = 100 * s / s.sum()
    if keep is None and min_pct is None:
        min_pct = 1.0
    shown = set(keep or [])
    if min_pct is not None:
        shown |= set(s.index[s >= min_pct])
    main = s[s.index.isin(shown)].sort_values(ascending=False)
    rest = s[~s.index.isin(shown)].sum()
    if rest > 0:
        main[other] = rest
    return main


def constituency_winners(df: pd.DataFrame) -> pd.DataFrame:
    """One row per Wahlkreis with the Erststimme plurality winner.

    Columns: ``area_id, area_name, land_id, party, pct, seated``. ``seated``
    is False for 2025 winners who did not receive their seat because their
    party's Zweitstimmen did not cover it (``Gewählt == "–"``); for files
    without a ``Gewählt`` column it is always True.
    """
    wk = df[(df["level"] == "Wahlkreis") & (df["vote"] == 1) & df["votes"].notna()]
    idx = wk.groupby("area_id")["votes"].idxmax()
    top = wk.loc[idx]
    res = pd.DataFrame(
        {
            "area_id": top["area_id"].to_numpy(),
            "area_name": top["area_name"].to_numpy(),
            "land_id": top["parent_id"].astype(int).to_numpy(),
            "party": top["party"].to_numpy(),
            "pct": top["pct"].to_numpy(),
        }
    )
    if "elected" in df.columns:
        el = df[df["level"] == "Wahlkreis"].groupby("area_id")["elected"].first()
        res["seated"] = res["area_id"].map(el).ne("–").to_numpy()
    else:
        res["seated"] = True
    return res.sort_values("area_id").reset_index(drop=True)


def land_names(df: pd.DataFrame) -> dict[int, str]:
    """Map Land number (1-16) to its name."""
    lands = df[df["level"] == "Land"][["area_id", "area_name"]].drop_duplicates()
    return dict(zip(lands["area_id"].astype(int), lands["area_name"]))

