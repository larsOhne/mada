"""CSES survey microdata (German component = GLES post-election cross-section).

Loads the German respondents of the CSES modules 4 (2013), 5 (2017, 2021) and 6
(2025, advance release AR3) into one tidy respondent table and computes the target
statistics used to calibrate the preference model (second choice given vote, mean
like/dislike ratings, rating correlations).

Raw files are expected where ``scripts/fetch_data.py --survey`` puts them::

    data/raw/survey/cses4_csv/cses4.csv
    data/raw/survey/cses5_csv/cses5.csv
    data/raw/survey/M6AR3_V6/M6AR3_V6.csv

Variable / party-letter mapping (verified against codebook part 3 and, for modules
5/6, the per-study party identifiers ``?5000_A..I`` in the data):

=====  ======  ===========  ============  ==========================================
Year   Module  List vote    Like/dislike  Party letters (ratings, L-R placements)
=====  ======  ===========  ============  ==========================================
2013   CSES 4  D3006_LH_PL  D3011_A–H     A CDU B SPD C Linke D Grüne E CSU F FDP
                                          G AfD H Piraten
2017   CSES 5  E3013_LH_PL  E3017_A–G     A CDU B SPD C AfD D FDP E Linke F Grüne
                                          G CSU
2021   CSES 5  E3013_LH_PL  E3017_A–G     A SPD B CDU C Grüne D FDP E AfD F CSU
                                          G Linke
2025   CSES 6  F3011_LH_PL  F3018_A–H     A CDU B AfD C SPD D Grüne E Linke F CSU
                                          G BSW H FDP
=====  ======  ===========  ============  ==========================================

Weights: none of the four German studies supplies a *political* weight (the CSES
political weight is constant 1). ``weight`` is therefore the demographic weight
(GLES: sample design incl. East oversampling + age/gender/education/community
size): polity weight ``D1012_2`` / ``E1012_2``; for 2025 the polity weights
``F1103_*`` are all 1 in AR3, so the original demographic weight ``F1101_2`` is used,
rescaled to mean 1.  ``weight_sample`` holds the design-only weight.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

__all__ = [
    "YEARS",
    "PARTIES",
    "RAW_SURVEY",
    "LAND_FROM_CSES",
    "load_cses",
    "load_cses_all",
    "rating_union",
    "vote_group",
    "second_choice_matrix",
    "mean_ratings",
    "rating_correlations",
    "top2_gap_distribution",
    "group_sizes",
]

ROOT = Path(__file__).resolve().parents[2]
RAW_SURVEY = ROOT / "data" / "raw" / "survey"

YEARS = (2013, 2017, 2021, 2025)

#: Party set for the target statistics per election.
PARTIES: dict[int, list[str]] = {
    2013: ["Linke", "SPD", "Grüne", "FDP", "CDU/CSU", "AfD"],
    2017: ["Linke", "SPD", "Grüne", "FDP", "CDU/CSU", "AfD"],
    2021: ["Linke", "SPD", "Grüne", "FDP", "CDU/CSU", "AfD"],
    2025: ["Linke", "BSW", "SPD", "Grüne", "FDP", "CDU/CSU", "AfD"],
}

#: CSES region codes (alphabetical English names, identical in modules 4–6) →
#: official Land number (1 SH … 16 TH).
LAND_FROM_CSES = {
    1: 8,  # Baden-Württemberg
    2: 9,  # Bayern
    3: 11,  # Berlin
    4: 12,  # Brandenburg
    5: 4,  # Bremen
    6: 2,  # Hamburg
    7: 6,  # Hessen
    8: 13,  # Mecklenburg-Vorpommern
    9: 3,  # Niedersachsen
    10: 5,  # Nordrhein-Westfalen
    11: 7,  # Rheinland-Pfalz
    12: 10,  # Saarland
    13: 14,  # Sachsen
    14: 15,  # Sachsen-Anhalt
    15: 1,  # Schleswig-Holstein
    16: 16,  # Thüringen
}
EAST_LAENDER = {12, 13, 14, 15, 16}  # Berlin (11) counted as West, see load_cses
BAYERN = 9

# --- per-study specification -------------------------------------------------
_MODULE = {
    2013: dict(file="cses4_csv/cses4.csv", study="D1004", code="DEU_2013", p="D"),
    2017: dict(file="cses5_csv/cses5.csv", study="E1004", code="DEU_2017", p="E"),
    2021: dict(file="cses5_csv/cses5.csv", study="E1004", code="DEU_2021", p="E"),
    2025: dict(file="M6AR3_V6/M6AR3_V6.csv", study="F1004", code="DEU_2025", p="F"),
}

_VARS = {
    "D": dict(id="D1005", w="D1012_2", ws="D1012_1", turnout="D3005_LH", pl="D3006_LH_PL",
              dc="D3006_LH_DC", rating="D3011", lr="D3013", lr_self="D3014",
              region="D2028", birth="D2001_Y", gender="D2002", educ="D2003"),
    "E": dict(id="E1005", w="E1012_2", ws="E1012_1", turnout="E3012_LH", pl="E3013_LH_PL",
              dc="E3013_LH_DC", rating="E3017", lr="E3019", lr_self="E3020",
              region="E2020", age="E2001_A", gender="E2002", educ="E2003"),
    "F": dict(id="F1003_1", w="F1101_2", ws="F1101_1", turnout="F3010_LH", pl="F3011_LH_PL",
              dc="F3011_LH_DC", rating="F3018", lr="F3020", lr_self="F3020_R",
              region="F2018", age="F2001_A", gender="F2002", educ="F2003"),
}

#: Like/dislike and left-right letters → party.
LETTERS: dict[int, dict[str, str]] = {
    2013: dict(A="CDU", B="SPD", C="Linke", D="Grüne", E="CSU", F="FDP", G="AfD", H="Piraten"),
    2017: dict(A="CDU", B="SPD", C="AfD", D="FDP", E="Linke", F="Grüne", G="CSU"),
    2021: dict(A="SPD", B="CDU", C="Grüne", D="FDP", E="AfD", F="CSU", G="Linke"),
    2025: dict(A="CDU", B="AfD", C="SPD", D="Grüne", E="Linke", F="CSU", G="BSW", H="FDP"),
}

#: Vote codes (list and constituency vote) → party. CDU and CSU share one code.
#: Codes not listed: 1–88 / 276xxx → "other"; special codes see _vote_party.
VOTE_CODES: dict[int, dict[int, str]] = {
    2013: {1: "CDU/CSU", 2: "CDU", 3: "CSU", 4: "SPD", 5: "Linke", 6: "Grüne", 7: "FDP",
           8: "AfD", 9: "Piraten", 11: "FW"},
    2017: {276001: "CDU/CSU", 276002: "SPD", 276003: "AfD", 276004: "FDP", 276005: "Linke",
           276006: "Grüne", 276007: "CSU", 276008: "FW", 276013: "Piraten"},
    2021: {276101: "SPD", 276102: "CDU/CSU", 276103: "Grüne", 276104: "FDP", 276105: "AfD",
           276106: "CSU", 276107: "Linke", 276108: "FW", 276113: "Piraten"},
    2025: {276001: "CDU/CSU", 276002: "AfD", 276003: "SPD", 276004: "Grüne", 276005: "Linke",
           276006: "CSU", 276007: "BSW", 276008: "FDP", 276009: "FW", 276019: "Piraten"},
}
# special codes: "other party / independent (not specified)" → "other";
# none / invalid / blank / refused / don't know / missing (incl. non-voters) → NaN
_OTHER_SPECIAL = {89, 90, 999989, 999992}


def _num(s: pd.Series) -> pd.Series:
    """Leading number of CSES values (module 6 stores ``"276001. DEU - …"``)."""
    if not pd.api.types.is_numeric_dtype(s):
        s = s.astype(str).str.extract(r"^\s*(-?(?:\d+\.?\d*|\.\d+))", expand=False)
    return pd.to_numeric(s, errors="coerce")


def _vote_party(codes: pd.Series, year: int) -> pd.Series:
    table = VOTE_CODES[year]
    big = year >= 2017

    def one(c: float):
        if pd.isna(c):
            return np.nan
        c = int(c)
        if c in table:
            return table[c]
        if c in _OTHER_SPECIAL:
            return "other"
        if (big and 276000 < c < 276900) or (not big and 1 <= c <= 88):
            return "other"
        return np.nan

    return codes.map(one)


def _split_union(vote: pd.Series, land: pd.Series) -> pd.Series:
    out = vote.copy()
    m = vote == "CDU/CSU"
    out[m & (land == BAYERN)] = "CSU"
    out[m & land.notna() & (land != BAYERN)] = "CDU"
    return out


def _read_module(path: Path, study: str, code: str, cols: list[str]) -> pd.DataFrame:
    parts = []
    for ch in pd.read_csv(path, usecols=lambda c: c in set(cols) | {study}, dtype=str,
                          chunksize=50_000, low_memory=False):
        parts.append(ch[ch[study] == code])
    return pd.concat(parts, ignore_index=True)


@functools.lru_cache(maxsize=None)
def _load_cached(year: int, raw_dir: str) -> pd.DataFrame:
    spec = _MODULE[year]
    v = _VARS[spec["p"]]
    letters = LETTERS[year]
    rat = {f"{v['rating']}_{k}": p for k, p in letters.items()}
    lrs = {f"{v['lr']}_{k}": p for k, p in letters.items()}
    cols = [x for k, x in v.items() if k not in ("rating", "lr")] + list(rat) + list(lrs)
    path = Path(raw_dir) / spec["file"]
    if not path.exists():
        raise FileNotFoundError(f"{path} missing - run scripts/fetch_data.py --survey")
    raw = _read_module(path, spec["study"], spec["code"], cols)

    df = pd.DataFrame({"year": year, "resp_id": raw[v["id"]].astype(str)})
    w = _num(raw[v["w"]])
    df["weight"] = w / w.mean()
    ws = _num(raw[v["ws"]])
    df["weight_sample"] = ws / ws.mean()

    reg = _num(raw[v["region"]])
    df["land"] = reg.map(LAND_FROM_CSES).astype("Int64")
    df["east"] = df["land"].isin(list(EAST_LAENDER)).astype(bool)
    df.loc[df["land"].isna(), "east"] = False

    turnout = _num(raw[v["turnout"]])
    df["voted"] = (turnout == 1).to_numpy()
    land = df["land"].astype("float")
    for col, src in (("vote_list", "pl"), ("vote_const", "dc")):
        vote = _vote_party(_num(raw[v[src]]), year)
        df[col] = _split_union(vote, land).to_numpy()
    # a reported vote choice implies a cast ballot even if turnout is missing
    df.loc[df["vote_list"].notna(), "voted"] = True

    for c, p in rat.items():
        x = _num(raw[c])
        df[f"rating_{p}"] = x.where((x >= 0) & (x <= 10))
    x = _num(raw[v["lr_self"]])
    df["lr_self"] = x.where((x >= 0) & (x <= 10))
    for c, p in lrs.items():
        x = _num(raw[c])
        df[f"lr_{p}"] = x.where((x >= 0) & (x <= 10))

    if "age" in v:
        age = _num(raw[v["age"]])
    else:
        by = _num(raw[v["birth"]])
        age = year - by.where((by > 1900) & (by < year))
    df["age"] = age.where((age >= 14) & (age <= 110))
    g = _num(raw[v["gender"]])
    if year == 2025:  # 0 male, 1 female
        df["gender"] = g.map({0: "m", 1: "f"})
    else:  # 1 male, 2 female
        df["gender"] = g.map({1: "m", 2: "f"})
    e = _num(raw[v["educ"]])  # 01..09 = ISCED 0..8, 96 = no education
    df["educ_isced"] = (e - 1).where(e.between(1, 9)).where(e != 96, 0)
    return df


def load_cses(year: int, raw_dir: str | Path | None = None) -> pd.DataFrame:
    """German CSES respondents of one Bundestag election (2013, 2017, 2021, 2025).

    One row per respondent with ``year, resp_id, weight, weight_sample, land, east,
    voted, vote_list, vote_const, rating_<party>, lr_self, lr_<party>, age, gender,
    educ_isced``. Votes use mada party names (CDU, CSU, SPD, Grüne, FDP, AfD, Linke,
    BSW, FW, Piraten, "other"); the joint Union code is split into CSU (Land 9) and
    CDU (other Länder) — "CDU/CSU" only if the Land is unknown. Non-voters, refused,
    don't know, invalid/blank ballots → NaN. Ratings 0–10 (codes ≥ 96 → NaN).
    ``east`` = Länder 12–16 (Berlin, which straddles East/West, counts as West).
    """
    if year not in _MODULE:
        raise ValueError(f"no German CSES study for {year}; available: {YEARS}")
    raw_dir = str(Path(raw_dir) if raw_dir is not None else RAW_SURVEY)
    return _load_cached(year, raw_dir).copy()


def load_cses_all(raw_dir: str | Path | None = None) -> pd.DataFrame:
    """All four German CSES studies stacked (columns: union of all years)."""
    return pd.concat([load_cses(y, raw_dir) for y in YEARS], ignore_index=True)


# --- derived variables -------------------------------------------------------
def rating_union(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``rating_CDU/CSU``: CSU rating in Bayern, CDU rating elsewhere.

    Falls back to max(CDU, CSU) where the Land is unknown or the relevant rating is
    missing.
    """
    out = df.copy()
    cdu, csu = out["rating_CDU"], out["rating_CSU"]
    fallback = pd.concat([cdu, csu], axis=1).max(axis=1)
    land = out["land"].astype("float")
    r = pd.Series(np.where(land == BAYERN, csu, np.where(land.notna(), cdu, np.nan)),
                  index=out.index)
    out["rating_CDU/CSU"] = r.fillna(fallback)
    return out


def vote_group(df: pd.DataFrame, parties: Sequence[str], col: str = "vote_list") -> pd.Series:
    """Vote mapped onto ``parties`` (CDU and CSU → "CDU/CSU" if that is in the set)."""
    v = df[col]
    if "CDU/CSU" in parties:
        v = v.replace({"CDU": "CDU/CSU", "CSU": "CDU/CSU"})
    return v.where(v.isin(list(parties)))


def _prep(df: pd.DataFrame, parties: Sequence[str]) -> pd.DataFrame:
    if "CDU/CSU" in parties and "rating_CDU/CSU" not in df:
        df = rating_union(df)
    return df


def _ratings(df: pd.DataFrame, parties: Sequence[str]) -> np.ndarray:
    return df[[f"rating_{p}" for p in parties]].to_numpy(dtype=float)


def second_choice_matrix(df: pd.DataFrame, parties: Sequence[str], *,
                         vote_col: str = "vote_list", weight: str | None = "weight") -> pd.DataFrame:
    """Weighted % of each party's voters whose highest-rated *other* party is j.

    Rows = vote, columns = second choice (diagonal NaN). Ties among the top-rated
    other parties are split equally. Respondents without any rating of another party
    are dropped. Rows sum to 100.
    """
    parties = list(parties)
    df = _prep(df, parties)
    g = vote_group(df, parties, vote_col)
    R = _ratings(df, parties)
    w = df[weight].to_numpy(float) if weight else np.ones(len(df))
    out = pd.DataFrame(np.nan, index=pd.Index(parties, name="vote"),
                       columns=pd.Index(parties, name="second"))
    for i, p in enumerate(parties):
        m = (g == p).to_numpy()
        X = R[m].copy()
        X[:, i] = np.nan
        ok = ~np.all(np.isnan(X), axis=1)
        X, wi = X[ok], w[m][ok]
        if len(X) == 0:
            continue
        top = np.nanmax(X, axis=1, keepdims=True)
        hit = (X == top).astype(float)
        hit /= hit.sum(axis=1, keepdims=True)
        share = (hit * wi[:, None]).sum(axis=0) / wi.sum() * 100
        share[i] = np.nan
        out.loc[p] = share
    return out


def mean_ratings(df: pd.DataFrame, parties: Sequence[str], *, vote_col: str = "vote_list",
                 weight: str | None = "weight") -> pd.DataFrame:
    """Weighted mean like/dislike (0–10): rows = vote, columns = rated party."""
    parties = list(parties)
    df = _prep(df, parties)
    g = vote_group(df, parties, vote_col)
    R = _ratings(df, parties)
    w = df[weight].to_numpy(float) if weight else np.ones(len(df))
    out = pd.DataFrame(np.nan, index=pd.Index(parties, name="vote"),
                       columns=pd.Index(parties, name="rating"))
    for p in parties:
        m = (g == p).to_numpy()
        X, wi = R[m], w[m]
        W = np.where(np.isnan(X), 0.0, wi[:, None])
        with np.errstate(invalid="ignore"):
            out.loc[p] = np.nansum(np.nan_to_num(X) * W, axis=0) / W.sum(axis=0)
    return out


def rating_correlations(df: pd.DataFrame, parties: Sequence[str], *,
                        weight: str | None = "weight", voters_only: bool = False) -> pd.DataFrame:
    """Weighted Pearson correlations of party ratings across respondents (pairwise complete)."""
    parties = list(parties)
    df = _prep(df, parties)
    if voters_only:
        df = df[vote_group(df, parties).notna()]
    R = _ratings(df, parties)
    w = df[weight].to_numpy(float) if weight else np.ones(len(df))
    k = len(parties)
    C = np.eye(k)
    for a in range(k):
        for b in range(a + 1, k):
            m = ~np.isnan(R[:, a]) & ~np.isnan(R[:, b])
            x, y, ww = R[m, a], R[m, b], w[m]
            mx, my = np.average(x, weights=ww), np.average(y, weights=ww)
            cov = np.average((x - mx) * (y - my), weights=ww)
            sx = np.sqrt(np.average((x - mx) ** 2, weights=ww))
            sy = np.sqrt(np.average((y - my) ** 2, weights=ww))
            C[a, b] = C[b, a] = cov / (sx * sy)
    return pd.DataFrame(C, index=parties, columns=parties)


def top2_gap_distribution(df: pd.DataFrame, parties: Sequence[str], *,
                          vote_col: str = "vote_list", weight: str | None = "weight") -> pd.DataFrame:
    """Weighted % distribution of gap = rating(voted party) − max rating(other parties).

    Rows = vote, columns = gap −10..10 (negative: another party rated higher than the
    one voted for). Respondents missing the own-party rating or all others dropped.
    """
    parties = list(parties)
    df = _prep(df, parties)
    g = vote_group(df, parties, vote_col)
    R = _ratings(df, parties)
    w = df[weight].to_numpy(float) if weight else np.ones(len(df))
    gaps = np.arange(-10, 11)
    out = pd.DataFrame(0.0, index=pd.Index(parties, name="vote"), columns=gaps)
    for i, p in enumerate(parties):
        m = (g == p).to_numpy()
        X, wi = R[m], w[m]
        own = X[:, i]
        others = np.delete(X, i, axis=1)
        ok = ~np.isnan(own) & ~np.all(np.isnan(others), axis=1)
        gap = own[ok] - np.nanmax(others[ok], axis=1)
        tot = wi[ok].sum()
        for gp in gaps:
            out.loc[p, gp] = wi[ok][gap == gp].sum() / tot * 100 if tot else np.nan
    return out


def group_sizes(df: pd.DataFrame, parties: Sequence[str], *, vote_col: str = "vote_list",
                weight: str = "weight") -> pd.DataFrame:
    """Respondents per vote group: unweighted n, n with ≥1 other-party rating, weighted %."""
    parties = list(parties)
    df = _prep(df, parties)
    g = vote_group(df, parties, vote_col)
    R = _ratings(df, parties)
    rows = []
    wtot = df.loc[g.notna(), weight].sum()
    for i, p in enumerate(parties):
        m = (g == p).to_numpy()
        n_sc = int((~np.all(np.isnan(np.delete(R[m], i, axis=1)), axis=1)).sum())
        rows.append(dict(vote=p, n=int(m.sum()), n_second_choice=n_sc,
                         pct_weighted=df.loc[m, weight].sum() / wtot * 100))
    return pd.DataFrame(rows).set_index("vote")
