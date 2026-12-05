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
    "load_kerg",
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

#: Spellings of the system groups in the wide ``kerg.csv`` files (all years).
_SYSTEM_ALIASES: dict[str, str] = {
    "Wahlberechtigte": "Wahlberechtigte",
    "Wähler": "Wähler",
    "Wählende": "Wählende",
    "Ungültige": "Ungültige",
    "Ungültige Stimmen": "Ungültige",
    "Gültige": "Gültige",
    "Gültige Stimmen": "Gültige",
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
    file has a ``Gewählt`` column, i.e. 2025 onwards). Column ``prev_votes``
    holds ``VorpAnzahl``: the previous election's count **on the current
    boundaries** (missing for groups that did not stand last time and for
    independents).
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
            "prev_votes": _to_float(raw["VorpAnzahl"]).astype("Int64")
            if "VorpAnzahl" in raw.columns
            else pd.Series(pd.NA, index=raw.index, dtype="Int64"),
        }
    )
    if "Gewählt" in raw.columns:
        out["elected"] = raw["Gewählt"].map(normalize_party)
    return out.reset_index(drop=True)


def _read_text(path: str | Path) -> str:
    data = Path(path).read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _ffill(row: list[str]) -> list[str]:
    out, last = [], ""
    for v in row:
        v = v.strip()
        last = v or last
        out.append(last)
    return out


def load_kerg(path: str | Path, year: int | None = None, include_system: bool = False) -> pd.DataFrame:
    """Load a wide ``kerg.csv`` (3 header rows, 4 columns per group) into tidy rows.

    Works for the 2013 file (ISO-8859-1, Land rows numbered 901–916, Bund 999)
    and the newer UTF-8 files (Land rows 1–16 with ``gehört zu`` = 99, Bund 99,
    2025 with an extra ``Gewählt`` column). Returns the same columns as
    :func:`load_kerg2` up to ``pct`` plus ``prev_votes`` (the "Vorperiode"
    columns, i.e. the previous election on the current boundaries). Party
    names are passed through :func:`normalize_party`; long official names in
    the 2017+ wide files are *not* shortened. Independents are not listed
    separately in the older files (they are part of ``Übrige``, group_type
    "other"). ``pct`` is computed from ``Gültige`` of the same area and vote.
    """
    import csv
    import io
    import re

    text = _read_text(path)
    lines = text.splitlines()
    hdr = next(i for i, ln in enumerate(lines) if ln.startswith("Nr;"))
    if year is None:
        pre = "\n".join(lines[:hdr])
        m = re.search(r"\(\d{1,2}\.\s*\w+\s+(\d{4})\)", pre) or re.search(r"Bundestagswahl\s+(\d{4})", pre)
        if not m:
            raise ValueError(f"cannot infer election year from {path}; pass year=")
        year = int(m.group(1))
    rows = list(csv.reader(io.StringIO("\n".join(lines[hdr:])), delimiter=";"))
    h1, h2, h3 = _ffill(rows[0]), _ffill(rows[1]), [v.strip() for v in rows[2]]
    first = next(j for j, v in enumerate(rows[0]) if v.strip() == "Wahlberechtigte")
    cols = []  # (col index, group, vote, period)
    for j in range(first, len(h1)):
        stimme = h2[j] if j < len(h2) else ""
        period = h3[j] if j < len(h3) else ""
        if not h1[j] or not stimme or not period:
            continue
        vote = 1 if stimme.startswith("Erst") else 2 if stimme.startswith("Zweit") else None
        cols.append((j, h1[j], vote, "prev" if period.startswith("Vorp") else "cur"))

    recs: dict[tuple, dict] = {}
    for r in rows[3:]:
        if not r or not r[0].strip():
            continue
        nr = int(r[0])
        name = r[1].strip()
        parent = r[2].strip()
        if parent == "99":
            level, area_id, parent_id = "Land", nr - 900 if nr > 900 else nr, 99
        elif not parent:
            level, area_id, parent_id = "Bund", 99, pd.NA
        else:
            level, area_id, parent_id = "Wahlkreis", nr, int(parent)
        for j, group, vote, period in cols:
            v = r[j].strip() if j < len(r) else ""
            sysname = _SYSTEM_ALIASES.get(group)
            if sysname in ("Wahlberechtigte", "Wähler", "Wählende"):
                if vote == 2:
                    continue
                vote = None
            if sysname:
                party, gtype = sysname, "system"
            elif group.startswith("EB:") or group.startswith("Einzelbewerber"):
                party, gtype = group, "independent"
            elif group == "Übrige":
                party, gtype = group, "other"
            else:
                party, gtype = normalize_party(group), "party"
            key = (level, area_id, party, vote)
            rec = recs.setdefault(key, {
                "year": year, "level": level, "area_id": area_id, "area_name": name,
                "parent_id": parent_id, "party": party, "group_type": gtype, "vote": vote,
                "votes": "", "prev_votes": ""})
            rec["votes" if period == "cur" else "prev_votes"] = v
    out = pd.DataFrame(list(recs.values()))
    out["parent_id"] = pd.to_numeric(out["parent_id"], errors="coerce").astype("Int64")
    out["vote"] = pd.to_numeric(out["vote"], errors="coerce").astype("Int64")
    out["votes"] = _to_float(out["votes"]).astype("Int64")
    out["prev_votes"] = _to_float(out["prev_votes"]).astype("Int64")
    out = out[out["votes"].notna() | out["prev_votes"].notna()]
    valid = out[out["party"] == "Gültige"].set_index(["level", "area_id", "vote"])["votes"]
    key = pd.MultiIndex.from_frame(out[["level", "area_id", "vote"]])
    denom = valid.reindex(key).to_numpy(dtype="float64", na_value=float("nan"))
    out["pct"] = 100 * out["votes"].to_numpy(dtype="float64", na_value=float("nan")) / denom
    out.loc[out["group_type"] == "system", "pct"] = float("nan")
    if not include_system:
        out = out[out["group_type"] != "system"]
    order = ["year", "level", "area_id", "area_name", "parent_id", "party", "group_type",
             "vote", "votes", "pct", "prev_votes"]
    return out[order].reset_index(drop=True)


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

