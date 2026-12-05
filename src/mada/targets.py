"""Calibration targets for the Erststimme (constituency vote) part of the voter model.

* :func:`constituency_table` – one row per (Wahlkreis, party) with Erst- and
  Zweitstimmen, winner flags and the previous election **on current
  boundaries** (``VorpAnzahl`` in kerg2, "Vorperiode" in the wide kerg file),
  which serves as a party-level incumbency proxy.
* :func:`split_table` / :func:`split_matrix` – the official Erst × Zweitstimme
  cross-tabulation of the Repräsentative Wahlstatistik (RWS).
* :func:`erststimme_summary` – derived per-party statistics per year.

Raw files live in ``data/raw/bwl/`` (``scripts/fetch_data.py``). Years: 2013,
2017, 2021 (original result of Sept 2021, *before* the 2024 Berlin repeat –
the RWS refers to that election too) and 2025.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from mada.data import load_kerg, load_kerg2, normalize_party

__all__ = [
    "YEARS",
    "KERG_FILES",
    "RWS_FILES",
    "LAND_CODES",
    "constituency_table",
    "load_rws",
    "split_table",
    "split_matrix",
    "compare_split_reference",
    "erststimme_summary",
]

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "bwl"
REF = ROOT / "data" / "reference"

YEARS = (2013, 2017, 2021, 2025)

#: Result file per year (2013 only exists in the wide kerg format).
KERG_FILES: dict[int, Path] = {
    2013: RAW / "btw13_kerg.csv",
    2017: RAW / "btw17_kerg2.csv",
    2021: RAW / "all_years" / "btw2021_kerg2.csv",
    2025: RAW / "btw25_kerg2.csv",
}

RWS_FILES: dict[int, Path] = {
    2013: RAW / "btw13_rws_tab2.csv",
    2017: RAW / "btw17_rws_bst2-kombi.csv",
    2021: RAW / "btw21_rws_bst2-kombi.csv",
    2025: RAW / "btw25_rws_bst2-kombi.csv",
}

#: Land number (Gebietsnummer) -> abbreviation used in the RWS files.
LAND_CODES: dict[int, str] = {
    1: "SH", 2: "HH", 3: "NI", 4: "HB", 5: "NW", 6: "HE", 7: "RP", 8: "BW",
    9: "BY", 10: "SL", 11: "BE", 12: "BB", 13: "MV", 14: "SN", 15: "ST", 16: "TH",
}
_LAND_NAMES_2013 = {
    "Schleswig-Holstein": "SH", "Hamburg": "HH", "Niedersachsen": "NI", "Bremen": "HB",
    "Nordrhein-Westfalen": "NW", "Hessen": "HE", "Rheinland-Pfalz": "RP",
    "Baden-Württemberg": "BW", "Bayern": "BY", "Saarland": "SL", "Berlin": "BE",
    "Brandenburg": "BB", "Mecklenburg-Vorpommern": "MV", "Sachsen": "SN",
    "Sachsen-Anhalt": "ST", "Thüringen": "TH", "Deutschland": "Bund",
}
_LAND_ORDER = ["Bund"] + list(LAND_CODES.values())
_SEX = {"Summe": "Summe", "Insgesamt": "Summe", "m": "m", "m|d|o": "m", "Männer": "m",
        "w": "w", "Frauen": "w"}


def _require(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"{path} missing – run scripts/fetch_data.py")
    return path


# ---------------------------------------------------------------------------
# Constituency table
# ---------------------------------------------------------------------------

def _load_results(year: int) -> pd.DataFrame:
    if year not in KERG_FILES:
        raise ValueError(f"year must be one of {sorted(KERG_FILES)}")
    path = _require(KERG_FILES[year])
    if year == 2013:
        return load_kerg(path, year=2013, include_system=True)
    return load_kerg2(path, include_system=True)


@lru_cache(maxsize=None)
def _constituency_table(year: int) -> pd.DataFrame:
    df = _load_results(year)
    wk = df[df["level"] == "Wahlkreis"]

    sysr = wk[wk["group_type"] == "system"]

    def sys_col(names: tuple[str, ...], vote, col: str) -> pd.Series:
        s = sysr[sysr["party"].isin(names)]
        s = s[s["vote"].isna()] if vote is None else s[s["vote"] == vote]
        return s.groupby("area_id")[col].sum(min_count=1)

    meta = pd.DataFrame({
        "eligible": sys_col(("Wahlberechtigte",), None, "votes"),
        "voters": sys_col(("Wähler", "Wählende"), None, "votes"),
        "valid_erst": sys_col(("Gültige",), 1, "votes"),
        "valid_zweit": sys_col(("Gültige",), 2, "votes"),
        "prev_valid_erst": sys_col(("Gültige",), 1, "prev_votes"),
        "prev_valid_zweit": sys_col(("Gültige",), 2, "prev_votes"),
    })
    names = wk.groupby("area_id").agg(wk_name=("area_name", "first"), land=("parent_id", "first"))
    meta = names.join(meta)

    p = wk[(wk["group_type"] != "system") & wk["vote"].isin([1, 2])]
    gtype = p.groupby("party")["group_type"].first()
    grp = p.groupby(["area_id", "party", "vote"])
    cur = grp["votes"].sum(min_count=1).unstack("vote")  # keeps NA = "did not stand"
    prev = grp["prev_votes"].sum(min_count=1).unstack("vote")
    t = pd.DataFrame(index=cur.index.union(prev.index))
    t["erst_votes"] = cur.get(1)
    t["zweit_votes"] = cur.get(2)
    t["prev_erst_votes"] = prev.get(1)
    t["prev_zweit_votes"] = prev.get(2)
    t = t.reset_index().rename(columns={"area_id": "wk"})

    # previous winner on current boundaries (computed before dropping groups
    # that only stood last time)
    pe = t.dropna(subset=["prev_erst_votes"])
    pe = pe[pe["prev_erst_votes"] > 0]
    prev_win = pe.loc[pe.groupby("wk")["prev_erst_votes"].idxmax()].set_index("wk")["party"]

    t = t[t["erst_votes"].notna() | t["zweit_votes"].notna()].copy()
    t["group_type"] = t["party"].map(gtype)
    # 2021 lists independents without the "EB:" prefix used in 2017/2025
    ind = (t["group_type"] == "independent") & ~t["party"].str.startswith("EB:")
    t.loc[ind, "party"] = "EB:" + t.loc[ind, "party"]
    t = t.join(meta, on="wk")
    for c in ["erst_votes", "zweit_votes", "prev_erst_votes", "prev_zweit_votes", "eligible",
              "voters", "valid_erst", "valid_zweit", "prev_valid_erst", "prev_valid_zweit"]:
        t[c] = t[c].astype("Int64")
    f = lambda a, b: 100 * t[a].astype("Float64") / t[b].astype("Float64")  # noqa: E731
    t["erst_pct"] = f("erst_votes", "valid_erst")
    t["zweit_pct"] = f("zweit_votes", "valid_zweit")
    t["prev_erst_pct"] = f("prev_erst_votes", "prev_valid_erst")
    t["prev_zweit_pct"] = f("prev_zweit_votes", "prev_valid_zweit")

    ev = t["erst_votes"].astype("Float64").fillna(-1)
    t["winner"] = False
    t.loc[ev.groupby(t["wk"]).idxmax(), "winner"] = True
    zv = t["zweit_votes"].astype("Float64").fillna(-1)
    t["zweit_first"] = False
    t.loc[zv.groupby(t["wk"]).idxmax(), "zweit_first"] = True
    if "elected" in df.columns:  # 2025: winners not covered by Zweitstimmen
        el = wk.groupby("area_id")["elected"].first()
        t["seated"] = t["winner"] & t["wk"].map(el).ne("–")
    else:
        t["seated"] = t["winner"]
    t["prev_winner_party"] = t["wk"].map(prev_win)
    t["prev_winner"] = t["party"].eq(t["prev_winner_party"])

    t.insert(0, "year", year)
    t["land"] = t["land"].astype(int)
    t["land_code"] = t["land"].map(LAND_CODES)
    cols = ["year", "wk", "wk_name", "land", "land_code", "party", "group_type",
            "erst_votes", "erst_pct", "zweit_votes", "zweit_pct", "valid_erst", "valid_zweit",
            "eligible", "voters", "winner", "seated", "zweit_first",
            "prev_erst_votes", "prev_erst_pct", "prev_zweit_votes", "prev_zweit_pct",
            "prev_valid_erst", "prev_valid_zweit", "prev_winner_party", "prev_winner"]
    t = t[cols].sort_values(["wk", "erst_votes", "zweit_votes"], ascending=[True, False, False])
    return t.reset_index(drop=True)


def constituency_table(year: int) -> pd.DataFrame:
    """One row per (Wahlkreis, party) for ``year`` in 2013, 2017, 2021, 2025.

    Columns: ``year, wk, wk_name, land, land_code, party, group_type,
    erst_votes, erst_pct, zweit_votes, zweit_pct, valid_erst, valid_zweit,
    eligible, voters, winner, seated, zweit_first, prev_erst_votes,
    prev_erst_pct, prev_zweit_votes, prev_zweit_pct, prev_valid_erst,
    prev_valid_zweit, prev_winner_party, prev_winner``.

    * ``party`` is normalised like :mod:`mada.data`; independents appear as
      ``EB:<Name>`` with ``group_type == "independent"`` (2017+; in 2013 they
      are part of ``Übrige``, group_type "other").
    * ``erst_votes`` is missing when the party had no candidate,
      ``zweit_votes`` when it had no Landesliste.
    * ``winner`` = Erststimme plurality; ``seated`` additionally requires the
      seat to be covered by Zweitstimmen (only differs in 2025);
      ``zweit_first`` = strongest party by Zweitstimmen in the Wahlkreis.
    * ``prev_*`` = previous election on the *current* boundaries
      (2013: 2009, 2017: 2013, 2021: 2017, 2025: 2021 – each re-aggregated
      by the Bundeswahlleiterin); ``prev_winner_party`` is the party with
      most previous Erststimmen (incumbency proxy at party level).
    2021 is the original result (Sept 2021, before the Berlin repeat).
    """
    return _constituency_table(int(year)).copy()


# ---------------------------------------------------------------------------
# Repräsentative Wahlstatistik: Erst × Zweitstimme
# ---------------------------------------------------------------------------

def _norm_split_party(name: str) -> str:
    name = str(name).strip()
    if name.lower() == "ungültig":
        return "Ungültig"
    if name.startswith("dar."):
        return "dar. " + normalize_party(name[4:].strip())
    return normalize_party(name)


def _load_rws_new(path: Path, year: int) -> pd.DataFrame:
    lines = [ln for ln in path.read_text(encoding="utf-8-sig").splitlines() if not ln.startswith("#")]
    from io import StringIO

    raw = pd.read_csv(StringIO("\n".join(lines)), sep=";", dtype=str, keep_default_na=False)
    raw.columns = [c.strip() for c in raw.columns]
    erst_cols = [c for c in raw.columns if c.startswith("Erststimme:") and c != "Erststimme: Summe"]
    raw = raw[raw["Partei Zweitstimme"].str.strip() != "Summe"]
    long = raw.melt(id_vars=["Land", "Geschlecht", "Geburtsjahresgruppe", "Partei Zweitstimme",
                             "Erststimme: Summe"], value_vars=erst_cols,
                    var_name="erst_party", value_name="votes")
    # empty cells are structural zeros (CDU and CSU never stand in the same Land)
    out = pd.DataFrame({
        "year": year,
        "land": long["Land"].str.strip(),
        "sex": long["Geschlecht"].str.strip().map(_SEX),
        "age": long["Geburtsjahresgruppe"].str.strip(),
        "zweit_party": long["Partei Zweitstimme"].map(_norm_split_party),
        "erst_party": long["erst_party"].str.replace("Erststimme:", "").map(_norm_split_party),
        "votes": pd.to_numeric(long["votes"].replace("", "0"), errors="coerce"),
        "zweit_total": pd.to_numeric(long["Erststimme: Summe"], errors="coerce"),
    })
    return out


def _load_rws_2013(path: Path) -> pd.DataFrame:
    import csv

    rows = list(csv.reader(path.read_text(encoding="latin-1").splitlines(), delimiter=";"))
    hdr_i = next(i for i, r in enumerate(rows) if r and r[0] == "Partei")
    names = rows[hdr_i + 1]
    erst = [(j, names[j].strip()) for j in range(3, len(names), 2) if names[j].strip()]

    def num(v: str) -> float:
        v = v.strip()
        if v in ("", ".", "X", "-"):
            return np.nan
        return float(v.replace(",", ".")) * 1000

    recs, land, sex = [], None, None
    for r in rows[hdr_i + 3:]:
        if not r or not any(x.strip() for x in r):
            continue
        if not r[0].strip():
            label = r[1].strip()
            if label in _SEX:
                sex = _SEX[label]
            elif label:
                land = _LAND_NAMES_2013.get(label)  # None for West/Ost aggregates
            continue
        if land is None or r[0].strip() == "Zusammen":
            continue
        zp = _norm_split_party(r[0])
        total = num(r[1])
        for j, ep in erst:
            recs.append((2013, land, sex, "Summe", zp, _norm_split_party(ep), num(r[j]), total))
    return pd.DataFrame(recs, columns=["year", "land", "sex", "age", "zweit_party", "erst_party",
                                       "votes", "zweit_total"])


@lru_cache(maxsize=None)
def _load_rws(year: int) -> pd.DataFrame:
    if year not in RWS_FILES:
        raise ValueError(f"year must be one of {sorted(RWS_FILES)}")
    path = _require(RWS_FILES[year])
    df = _load_rws_2013(path) if year == 2013 else _load_rws_new(path, year)
    df = df[df["land"].isin(_LAND_ORDER)]  # drops BE-O / BE-W and 2013 West/Ost
    # 2013: a Land's table omits CDU (Bayern) / CSU (others) rows; those are zeros
    df = df[~((df["zweit_total"].fillna(0) == 0) & (df["votes"].fillna(0) == 0))]
    df["votes"] = df["votes"].round().astype("Int64")
    df["zweit_total"] = df["zweit_total"].round().astype("Int64")
    return df.reset_index(drop=True)


def load_rws(year: int) -> pd.DataFrame:
    """Full tidy RWS split table: ``year, land, sex, age, zweit_party,
    erst_party, votes, zweit_total`` (``land`` is "Bund" or a Land code,
    ``sex``/``age`` "Summe" for totals; 2013 has no age groups and gives
    weighted counts in 1000 – converted to persons here). Party names are
    normalised; ``dar. X`` rows/columns are sub-items of ``Sonstige``;
    ``Ungültig`` is an invalid vote. Suppressed cells (2013 ``.``/``X``) are NA.
    """
    return _load_rws(int(year)).copy()


def split_table(year: int, by: tuple[str, ...] = ("land",)) -> pd.DataFrame:
    """Tidy Erst × Zweitstimme table aggregated over the dimensions not in ``by``.

    ``by`` ⊆ {"land", "sex", "age"}. With "land" the national rows
    (``land == "Bund"``) are included next to the 16 Länder; without it only
    national rows are returned. Columns: ``year, land, [sex], [age],
    zweit_party, erst_party, votes, zweit_total, share_of_zweit`` where
    ``share_of_zweit`` = % of the Zweitstimme party's voters who cast their
    Erststimme for ``erst_party`` (incl. invalid; ``dar.`` columns are part
    of ``Sonstige`` so a row sums to 100 without them).
    """
    by = tuple(by)
    bad = set(by) - {"land", "sex", "age"}
    if bad:
        raise ValueError(f"unknown dimensions {bad}")
    if year == 2013 and "age" in by:
        raise ValueError("the 2013 RWS split table has no age breakdown")
    df = load_rws(year)
    if "land" not in by:
        df = df[df["land"] == "Bund"]
    for d in ("sex", "age"):
        if d not in by:
            df = df[df[d] == "Summe"]
        else:
            df = df[df[d] != "Summe"]
    df = df.copy()
    df["share_of_zweit"] = 100 * df["votes"].astype("Float64") / df["zweit_total"].astype("Float64")
    keep = ["year", "land"] + [d for d in ("sex", "age") if d in by] + [
        "zweit_party", "erst_party", "votes", "zweit_total", "share_of_zweit"]
    df["land"] = pd.Categorical(df["land"], categories=_LAND_ORDER, ordered=True)
    df = df[keep].sort_values(["land"] + [d for d in ("sex", "age") if d in by], kind="stable")
    df["land"] = df["land"].astype(str)
    return df.reset_index(drop=True)


def split_matrix(year: int) -> pd.DataFrame:
    """National % matrix: rows Zweitstimme party, columns Erststimme party
    (share of the row party's Zweitstimme voters), plus ``n_zweit``."""
    t = split_table(year, by=())
    rows = list(dict.fromkeys(t["zweit_party"]))
    cols = list(dict.fromkeys(t["erst_party"]))
    m = t.set_index(["zweit_party", "erst_party"])["share_of_zweit"].astype(float).unstack()
    m = m.reindex(index=rows, columns=cols)
    m["n_zweit"] = t.groupby("zweit_party")["zweit_total"].first().reindex(rows).astype(float)
    m.index.name, m.columns.name = "zweit_party", "erst_party"
    return m


def compare_split_reference(year: int, ref_path: str | Path | None = None) -> pd.DataFrame:
    """Compare :func:`split_matrix` with ``data/reference/rws_split_pct_{year}.csv``.

    Returns long rows ``zweit_party, erst_party, ref, ours, diff``.
    """
    p = Path(ref_path or REF / f"rws_split_pct_{year}.csv")
    ref = pd.read_csv(p, comment="#")
    ref["zweit_party"] = ref["zweitstimme_party"].map(_norm_split_party)
    ref = ref.drop(columns=["year", "zweitstimme_party", "n_zweit"]).set_index("zweit_party")
    ref.columns = [_norm_split_party(c[len("erst_"):]) for c in ref.columns]
    ours = split_matrix(year)
    long = ref.stack().rename("ref").reset_index()
    long.columns = ["zweit_party", "erst_party", "ref"]
    long["ours"] = [ours.at[r, c] if r in ours.index and c in ours.columns else np.nan
                    for r, c in zip(long["zweit_party"], long["erst_party"])]
    long["diff"] = long["ours"] - long["ref"]
    return long


# ---------------------------------------------------------------------------
# Summary statistics
# ---------------------------------------------------------------------------

def _corr(a: pd.Series, b: pd.Series) -> float:
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


def erststimme_summary(year: int, min_pct: float = 1.0) -> pd.DataFrame:
    """Per-party Erststimme statistics for one year.

    Parties with ≥ ``min_pct`` % of Erst- or Zweitstimmen nationally or at
    least one Wahlkreis win are listed, plus ``Einzelbewerber`` (all
    independents) and ``Insgesamt``. Columns:

    * ``n_wk_contested`` – Wahlkreise with an Erststimme candidate
    * ``wk_won`` – plurality wins; ``wk_zweit_first`` – WK where strongest by Zweitstimmen
    * ``wins_not_zweit_first`` / ``share_wins_not_zweit_first`` – wins in WK where the
      party was not strongest by Zweitstimmen (``Insgesamt``: WK where the winner's
      party ≠ strongest Zweitstimme party)
    * ``wk_prev_won`` / ``wk_retained`` / ``retention_rate`` – incumbency proxy
      (previous election on current boundaries)
    * ``erst_votes, zweit_votes, erst_pct, zweit_pct`` – national totals / shares of valid votes
    * ``gap_pp_national`` – erst_pct − zweit_pct
    * ``mean_gap_pp`` – mean over contested WK of (Erst% − Zweit%)
    * ``corr_erst_zweit`` – Pearson correlation of Erst% and Zweit% over contested WK
    * ``rws_same_party_pct`` – RWS: % of the party's Zweitstimme voters whose
      Erststimme went to the same party (national)
    """
    ct = constituency_table(year)
    wkm = ct.drop_duplicates("wk")
    valid_e, valid_z = float(wkm["valid_erst"].sum()), float(wkm["valid_zweit"].sum())

    try:
        diag = split_matrix(year)
    except FileNotFoundError:
        diag = None

    def stats(g: pd.DataFrame, name: str) -> dict:
        e = g["erst_pct"].astype(float)
        z = g["zweit_pct"].astype(float)
        both = e.notna() & z.notna()
        won = g["winner"]
        zf = g["zweit_first"]
        prev = g["prev_winner"]
        n_won = int(won.sum())
        ev = float(g["erst_votes"].astype(float).sum())
        zv = float(g["zweit_votes"].astype(float).sum())
        same = np.nan
        if diag is not None and name in diag.index and name in diag.columns:
            same = float(diag.at[name, name])
        return {
            "year": year, "party": name,
            "n_wk_contested": int(g["erst_votes"].notna().sum()),
            "wk_won": n_won, "wk_zweit_first": int(zf.sum()),
            "wins_not_zweit_first": int((won & ~zf).sum()),
            "share_wins_not_zweit_first": (won & ~zf).sum() / n_won if n_won else np.nan,
            "wk_prev_won": int(prev.sum()), "wk_retained": int((prev & won).sum()),
            "retention_rate": (prev & won).sum() / prev.sum() if prev.sum() else np.nan,
            "erst_votes": int(ev), "zweit_votes": int(zv),
            "erst_pct": 100 * ev / valid_e, "zweit_pct": 100 * zv / valid_z,
            "gap_pp_national": 100 * ev / valid_e - 100 * zv / valid_z,
            "mean_gap_pp": float((e[both] - z[both]).mean()) if both.any() else np.nan,
            "corr_erst_zweit": _corr(e[both], z[both]),
            "rws_same_party_pct": same,
        }

    parties = ct[ct["group_type"] == "party"]
    rows = []
    for party, g in parties.groupby("party", sort=False):
        s = stats(g, party)
        if s["wk_won"] > 0 or max(s["erst_pct"], s["zweit_pct"]) >= min_pct:
            rows.append(s)
    ind = ct[ct["group_type"] == "independent"]
    if len(ind):
        s = stats(ind, "Einzelbewerber")
        s.update(wk_zweit_first=0, mean_gap_pp=np.nan, corr_erst_zweit=np.nan, zweit_pct=np.nan,
                 gap_pp_national=np.nan, rws_same_party_pct=np.nan)
        rows.append(s)
    out = pd.DataFrame(rows).sort_values(["wk_won", "erst_votes"], ascending=False)
    win = ct[ct["winner"]].set_index("wk")["party"]
    zf = ct[ct["zweit_first"]].set_index("wk")["party"]
    diff = int((win != zf.reindex(win.index)).sum())
    total = {
        "year": year, "party": "Insgesamt", "n_wk_contested": int(ct["wk"].nunique()),
        "wk_won": int(len(win)), "wk_zweit_first": int(len(zf)),
        "wins_not_zweit_first": diff, "share_wins_not_zweit_first": diff / len(win),
        "wk_prev_won": int(ct["prev_winner"].sum()),
        "wk_retained": int((ct["prev_winner"] & ct["winner"]).sum()),
        "erst_votes": int(valid_e), "zweit_votes": int(valid_z), "erst_pct": 100.0, "zweit_pct": 100.0,
    }
    total["retention_rate"] = total["wk_retained"] / total["wk_prev_won"]
    out = pd.concat([out, pd.DataFrame([total])], ignore_index=True)
    return out[list(rows[0].keys())] if rows else out
