"""Party positions in a common 3-D policy space (CHES, cross-checked with Wahl-O-Mat).

Dimensions (all on a 0–10 scale, higher = right / authoritarian / populist):

``econ``
    CHES ``lrecon`` (0 = extreme left, 10 = extreme right on economic issues).
``galtan``
    CHES ``galtan`` (0 = green/alternative/libertarian, 10 = traditional/authoritarian/nationalist).
``pop``
    Composite "anti-establishment / EU / Russia" axis on which AfD and BSW align, the mean of
    the available components (each 0–10):

    * anti-EU: ``(7 - eu_position) / 6 * 10`` (``eu_position`` is 1–7, 7 = strongly in favour);
    * anti-elite: mean of ``people_vs_elite`` (2019, 2024) and ``antielite_salience``
      (2014, 2019, 2024); in 2014 only the salience item exists;
    * Russia-friendliness: ``eu_russia`` (2024 only; 10 = strongly opposes a tough EU policy
      towards Russia).

Election years are mapped to CHES waves (trend file ``1999-2024_CHES_dataset_meansV2.csv``,
waves 2014, 2019, 2024) by linear interpolation in time between the bracketing waves
(:data:`WAVE_WEIGHTS`): 2013 → 2014, 2017 → 0.4·2014 + 0.6·2019, 2021 → 0.6·2019 + 0.4·2024,
2025 → 2024. If a party is in only one of the bracketing waves, that wave is used.

CHES is used for the *core* parties (:data:`CHES_PARTIES`). Small parties (Piraten,
Tierschutzpartei, Volt, dieBasis, ÖDP — and FW in 2013/2017, which CHES only covers from 2024)
are placed from their Wahl-O-Mat answers: a PCA of the party × statement matrix, aligned to the
CHES positions of the parties present in both by an orthogonal Procrustes rotation with scaling
(:func:`wahlomat_space`). The few-expert CHES values of Piraten and NPD enter only as additional
alignment anchors. CDU and CSU answer jointly in the Wahl-O-Mat; the anchor for "CDU/CSU"
is the 0.75/0.25 weighted mean of the CHES positions of CDU and CSU (roughly their vote ratio).

"Sonstige" gets the unweighted mean of the small parties placed for that year.

The tracked output of ``scripts/build_party_positions.py`` is ``data/reference/party_positions.csv``;
:func:`party_positions` reads it when the raw CHES / Wahl-O-Mat files are not available.
See docs/parteipositionen.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import orthogonal_procrustes

__all__ = [
    "DIMS",
    "YEARS",
    "WAVE_WEIGHTS",
    "CHES_PARTIES",
    "SMALL_PARTIES",
    "MAIN_PARTIES",
    "ches_wave",
    "ches_positions",
    "wahlomat_matrix",
    "wahlomat_space",
    "WahlomatSpace",
    "build_positions",
    "party_positions",
    "load_party_positions",
]

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CHES_TREND = RAW / "ches" / "1999-2024_CHES_dataset_meansV2.csv"
WAHLOMAT = RAW / "wahlomat"
REFERENCE_CSV = ROOT / "data" / "reference" / "party_positions.csv"

DIMS: tuple[str, ...] = ("econ", "galtan", "pop")
YEARS: tuple[int, ...] = (2013, 2017, 2021, 2025)
GERMANY = 3

#: Election year → {CHES wave: weight} (linear interpolation in time).
WAVE_WEIGHTS: dict[int, dict[int, float]] = {
    2013: {2014: 1.0},
    2017: {2014: 0.4, 2019: 0.6},
    2021: {2019: 0.6, 2024: 0.4},
    2025: {2024: 1.0},
}

#: CHES party abbreviations → mada short names.
CHES_NAMES: dict[str, str] = {
    "CDU": "CDU", "CSU": "CSU", "SPD": "SPD", "Grunen": "Grüne", "FDP": "FDP",
    "AfD": "AfD", "LINKE": "Linke", "DL": "Linke", "BSW": "BSW", "FW": "FW",
    "Piraten": "Piraten", "DieTier": "Tierschutzpartei", "NPD": "NPD",
}

#: Parties taken from CHES (when CHES covers them in the relevant waves).
CHES_PARTIES: tuple[str, ...] = ("CDU", "CSU", "SPD", "Grüne", "FDP", "AfD", "Linke", "BSW", "FW")

#: First Bundestag election a party contested (CHES 2024 covers BSW, founded in January 2024).
FIRST_ELECTION: dict[str, int] = {"BSW": 2025}

#: Small parties whose (few-expert) CHES positions are used only as extra alignment anchors.
#: Tierschutzpartei is left out: its CHES anti-elite scores (10 in 2014/2019, very few experts)
#: are implausible and worsen the leave-one-out fit of the third axis.
ANCHOR_EXTRA: tuple[str, ...] = ("Piraten", "NPD")

#: Small parties placed from the Wahl-O-Mat, per election (only if they took part).
SMALL_PARTIES: dict[int, tuple[str, ...]] = {
    2013: ("FW", "Piraten", "Tierschutzpartei", "ÖDP"),
    2017: ("FW", "Piraten", "Tierschutzpartei", "ÖDP"),
    2021: ("Piraten", "Tierschutzpartei", "Volt", "dieBasis", "ÖDP"),
    2025: ("Piraten", "Tierschutzpartei", "Volt", "dieBasis", "ÖDP"),
}

#: Parties that must be present for each year (tests rely on this).
MAIN_PARTIES: dict[int, tuple[str, ...]] = {
    2013: ("CDU", "CSU", "SPD", "Grüne", "FDP", "AfD", "Linke", "FW", "Piraten"),
    2017: ("CDU", "CSU", "SPD", "Grüne", "FDP", "AfD", "Linke", "FW"),
    2021: ("CDU", "CSU", "SPD", "Grüne", "FDP", "AfD", "Linke", "FW"),
    2025: ("CDU", "CSU", "SPD", "Grüne", "FDP", "AfD", "Linke", "BSW", "FW"),
}

#: Weight of CDU in the joint Wahl-O-Mat anchor "CDU/CSU".
CDU_WEIGHT = 0.75

WAHLOMAT_NAMES: dict[str, str] = {
    "CDU / CSU": "CDU/CSU", "CDU/CSU": "CDU/CSU", "GRÜNE": "Grüne", "DIE LINKE": "Linke",
    "Die Linke": "Linke", "FREIE WÄHLER": "FW", "PIRATEN": "Piraten",
}

#: Wahl-O-Mat answer code → numeric position (0 agree, 1 disagree, 2 neutral).
ANSWER_VALUE = {0: 1.0, 1: -1.0, 2: 0.0}


# ---------------------------------------------------------------------------
# CHES
# ---------------------------------------------------------------------------

def _load_ches(path: str | Path | None = None) -> pd.DataFrame:
    df = pd.read_csv(path or CHES_TREND)
    return df[df["country"] == GERMANY].copy()


def ches_wave(wave: int, path: str | Path | None = None) -> pd.DataFrame:
    """CHES positions of German parties in one wave on the three dims (index = mada name).

    Extra columns give the components of ``pop`` (``anti_eu``, ``anti_elite``, ``russia``).
    """
    df = _load_ches(path)
    df = df[df["year"] == wave].copy()
    df["party"] = df["party"].map(CHES_NAMES).fillna(df["party"])
    df = df.set_index("party")
    out = pd.DataFrame(index=df.index)
    out["econ"] = df["lrecon"]
    out["galtan"] = df["galtan"]
    out["anti_eu"] = (7.0 - df["eu_position"]) / 6.0 * 10.0
    out["anti_elite"] = df[["people_vs_elite", "antielite_salience"]].mean(axis=1, skipna=True)
    out["russia"] = df["eu_russia"]
    out["pop"] = out[["anti_eu", "anti_elite", "russia"]].mean(axis=1, skipna=True)
    return out


def ches_positions(year: int, parties: tuple[str, ...] | None = CHES_PARTIES,
                   path: str | Path | None = None) -> pd.DataFrame:
    """CHES-based positions for an election year (interpolated between waves).

    Parties covered by only one of the bracketing waves get that wave's values; parties that did
    not yet exist (:data:`FIRST_ELECTION`) are dropped.
    ``parties=None`` returns every German party in the relevant waves.
    """
    weights = WAVE_WEIGHTS[year]
    waves = {w: ches_wave(w, path)[list(DIMS)] for w in weights}
    names = sorted(set().union(*[set(d.index) for d in waves.values()]))
    if parties is not None:
        names = [p for p in parties if p in names]
    names = [p for p in names if FIRST_ELECTION.get(p, 0) <= year]
    rows = {}
    for p in names:
        num = np.zeros(len(DIMS))
        den = 0.0
        for w, wt in weights.items():
            if p in waves[w].index and waves[w].loc[p].notna().all():
                num += wt * waves[w].loc[p].to_numpy(float)
                den += wt
        if den > 0:
            rows[p] = num / den
    return pd.DataFrame.from_dict(rows, orient="index", columns=list(DIMS))


def _ches_source(year: int, party: str, path: str | Path | None = None) -> str:
    waves = [w for w in WAVE_WEIGHTS[year]
             if party in ches_wave(w, path).dropna(subset=list(DIMS)).index]
    return "CHES " + "/".join(str(w) for w in waves)


# ---------------------------------------------------------------------------
# Wahl-O-Mat
# ---------------------------------------------------------------------------

def _read_json(year: int, name: str, root: Path) -> list[dict]:
    with open(root / str(year) / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)


def wahlomat_matrix(year: int, root: str | Path | None = None) -> pd.DataFrame:
    """Party × statement matrix of Wahl-O-Mat answers (+1 agree, 0 neutral, −1 disagree)."""
    root = Path(root or WAHLOMAT)
    parties = {p["id"]: WAHLOMAT_NAMES.get(p["name"].strip(), p["name"].strip())
               for p in _read_json(year, "party", root)}
    ops = pd.DataFrame(_read_json(year, "opinion", root))
    ops["value"] = ops["answer"].map(ANSWER_VALUE)
    m = ops.pivot(index="party", columns="statement", values="value")
    m.index = [parties[i] for i in m.index]
    m.index.name = "party"
    return m


def _ches_anchors(year: int, path: str | Path | None = None) -> pd.DataFrame:
    """CHES anchors in Wahl-O-Mat units (CDU+CSU → weighted 'CDU/CSU').

    Core parties plus :data:`ANCHOR_EXTRA` where CHES covers them (more and more spread-out
    anchors make the alignment markedly more stable in leave-one-out tests).
    """
    c = ches_positions(year, parties=CHES_PARTIES + ANCHOR_EXTRA, path=path)
    if {"CDU", "CSU"} <= set(c.index):
        c.loc["CDU/CSU"] = CDU_WEIGHT * c.loc["CDU"] + (1 - CDU_WEIGHT) * c.loc["CSU"]
        c = c.drop(index=["CDU", "CSU"])
    return c


@dataclass
class WahlomatSpace:
    """Result of :func:`wahlomat_space`."""

    year: int
    scores: pd.DataFrame            #: PCA scores of all Wahl-O-Mat parties
    explained_variance: np.ndarray  #: share of variance per component
    anchors: pd.DataFrame           #: CHES positions of parties in both sources
    aligned: pd.DataFrame           #: Procrustes-aligned positions of all parties (CHES scale)
    fit: pd.Series                  #: Pearson r per dim, aligned vs. CHES (anchors, in-sample)
    fit_loo: pd.Series              #: same, each anchor predicted with itself left out
    rmse_loo: pd.Series             #: leave-one-out RMSE per dim (CHES units)
    rotation: np.ndarray = field(repr=False)
    scale: float = 1.0


def _procrustes(X: np.ndarray, Y: np.ndarray) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    """Fit Y ≈ s·(X − mx)·R + my, R the first columns of an orthogonal matrix (zero-padding)."""
    k, d = X.shape[1], Y.shape[1]
    mx, my = X.mean(0), Y.mean(0)
    Xc, Yc = X - mx, Y - my
    K = max(k, d)
    Yp = np.zeros((len(Y), K))
    Yp[:, :d] = Yc
    Xp = np.zeros((len(X), K))
    Xp[:, :k] = Xc
    R, _ = orthogonal_procrustes(Xp, Yp)
    R = R[:k, :d]  # rows of padded X columns are irrelevant (zero inputs)
    XR = Xc @ R
    s = float((XR * Yc).sum() / (XR * XR).sum())
    return R, s, mx, my


def wahlomat_space(year: int, n_components: int = 3, *, ches_path: str | Path | None = None,
                   wahlomat_root: str | Path | None = None) -> WahlomatSpace:
    """PCA of the Wahl-O-Mat answers of all parties in ``year`` aligned to CHES.

    The first ``n_components`` principal components (of all parties that took part) are rotated,
    scaled and shifted onto the CHES positions (:func:`ches_positions`) of the parties present in
    both sources (orthogonal Procrustes; for ``n_components > 3`` the rotation is fitted in the
    larger space and the first three axes are kept). ``fit`` reports the in-sample correlation per
    dimension; ``fit_loo``/``rmse_loo`` the leave-one-anchor-out accuracy, which is the relevant
    figure for placing parties missing from CHES.
    """
    m = wahlomat_matrix(year, wahlomat_root)
    X = m.to_numpy(float)
    Xc = X - X.mean(0)
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    scores = pd.DataFrame(U[:, :n_components] * S[:n_components], index=m.index,
                          columns=[f"pc{i + 1}" for i in range(n_components)])
    ev = (S ** 2 / (S ** 2).sum())[:n_components]

    anchors = _ches_anchors(year, ches_path)
    anchors = anchors[anchors.index.isin(scores.index)]
    A = scores.loc[anchors.index].to_numpy()
    Y = anchors[list(DIMS)].to_numpy()
    R, s, mx, my = _procrustes(A, Y)
    aligned = pd.DataFrame(s * (scores.to_numpy() - mx) @ R + my, index=scores.index,
                           columns=list(DIMS))
    fitted = aligned.loc[anchors.index]
    fit = pd.Series({d: np.corrcoef(fitted[d], anchors[d])[0, 1] for d in DIMS})

    loo = np.zeros_like(Y)
    for i in range(len(Y)):
        keep = np.arange(len(Y)) != i
        Ri, si, mxi, myi = _procrustes(A[keep], Y[keep])
        loo[i] = si * (A[i] - mxi) @ Ri + myi
    fit_loo = pd.Series({d: np.corrcoef(loo[:, j], Y[:, j])[0, 1] for j, d in enumerate(DIMS)})
    rmse_loo = pd.Series({d: float(np.sqrt(((loo[:, j] - Y[:, j]) ** 2).mean()))
                          for j, d in enumerate(DIMS)})
    return WahlomatSpace(year, scores, ev, anchors[list(DIMS)], aligned, fit, fit_loo, rmse_loo,
                         R, s)


# ---------------------------------------------------------------------------
# Combined positions
# ---------------------------------------------------------------------------

def build_positions(year: int, n_components: int = 3, *, ches_path: str | Path | None = None,
                    wahlomat_root: str | Path | None = None) -> pd.DataFrame:
    """Compute positions for ``year`` from the raw files.

    Returns a DataFrame indexed by party with columns ``econ, galtan, pop, source``.
    """
    ches = ches_positions(year, path=ches_path)
    ches["source"] = [_ches_source(year, p, ches_path) for p in ches.index]
    space = wahlomat_space(year, n_components, ches_path=ches_path, wahlomat_root=wahlomat_root)
    rows = [ches]
    small = [p for p in SMALL_PARTIES[year] if p not in ches.index and p in space.aligned.index]
    if small:
        wom = space.aligned.loc[small].copy()
        wom["source"] = "Wahl-O-Mat → CHES (Procrustes)"
        rows.append(wom)
    out = pd.concat(rows)
    out[list(DIMS)] = out[list(DIMS)].clip(0.0, 10.0)
    if small:
        sonst = out.loc[small, list(DIMS)].mean()
    else:  # pragma: no cover - every year has small parties
        sonst = out[list(DIMS)].mean()
    out.loc["Sonstige", list(DIMS)] = sonst.to_numpy()
    out.loc["Sonstige", "source"] = "mean of small parties"
    out.index.name = "party"
    return out


def load_party_positions(path: str | Path | None = None) -> pd.DataFrame:
    """Read the tracked table ``data/reference/party_positions.csv`` (long format)."""
    return pd.read_csv(path or REFERENCE_CSV, comment="#")


def party_positions(year: int, dims: tuple[str, ...] = DIMS, *, recompute: bool | None = None,
                    path: str | Path | None = None) -> pd.DataFrame:
    """Party positions for an election year: index = party, columns = ``dims`` (0–10 scale).

    By default the tracked reference table is used (fast, works without raw data); with
    ``recompute=True`` (or if the table is missing) positions are rebuilt from the raw CHES and
    Wahl-O-Mat files via :func:`build_positions`.
    """
    if year not in WAVE_WEIGHTS:
        raise ValueError(f"no positions for {year}; available: {sorted(WAVE_WEIGHTS)}")
    unknown = set(dims) - set(DIMS)
    if unknown:
        raise ValueError(f"unknown dims {sorted(unknown)}; available: {DIMS}")
    ref = Path(path or REFERENCE_CSV)
    if recompute is None:
        recompute = not ref.exists()
    if recompute:
        df = build_positions(year)
    else:
        tab = load_party_positions(ref)
        df = tab[tab["year"] == year].set_index("party")
    return df[list(dims)].astype(float)
