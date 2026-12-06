"""Summaries of Monte Carlo results over electoral systems: seats and coalition majorities."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .systems import systems_table

COALITIONS = {
    "Schwarz-Rot": ("CDU/CSU", "SPD"),
    "Kenia": ("CDU/CSU", "SPD", "Grüne"),
    "Schwarz-Grün": ("CDU/CSU", "Grüne"),
    "Deutschland": ("CDU/CSU", "SPD", "FDP"),
    "Jamaika": ("CDU/CSU", "Grüne", "FDP"),
    "CDU/CSU + FDP": ("CDU/CSU", "FDP"),
    "CDU/CSU allein": ("CDU/CSU",),
    "Ampel": ("SPD", "Grüne", "FDP"),
    "Rot-Grün": ("SPD", "Grüne"),
    "Grün-Rot-Rot": ("SPD", "Grüne", "Linke"),
    "Union + SPD + BSW": ("CDU/CSU", "SPD", "BSW"),
    "CDU/CSU + AfD": ("CDU/CSU", "AfD"),
}
PARTY_ORDER = ["Die PARTEI", "Linke", "BSW", "SPD", "Grüne", "Volt", "Tierschutzpartei", "SSW", "FDP",
               "CDU", "CSU", "FW", "AfD", "Sonstige"]


def wide(res: pd.DataFrame) -> pd.DataFrame:
    """One row per (draw, system): seats per party + total."""
    w = res.pivot_table(index=["draw", "system"], columns="party", values="seats", aggfunc="sum").fillna(0)
    w = w.reindex(columns=[p for p in PARTY_ORDER if p in w.columns] +
                  [c for c in w.columns if c not in PARTY_ORDER]).astype(int)
    w["total"] = res.groupby(["draw", "system"]).total.first()
    return w


def coalition_majorities(w: pd.DataFrame, coalitions=COALITIONS) -> pd.DataFrame:
    """Boolean frame (draw, system) x coalition: absolute majority?"""
    union = w.get("CDU", 0) + w.get("CSU", 0)
    out = {}
    for name, members in coalitions.items():
        s = sum(union if m == "CDU/CSU" else w.get(m, 0) for m in members)
        out[name] = s > w["total"] / 2
    return pd.DataFrame(out, index=w.index)


def summarize(res: pd.DataFrame, year: int, outdir, tag: str = "") -> dict[str, pd.DataFrame]:
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    meta = systems_table().set_index("system")
    w = wide(res)
    mc = w[w.index.get_level_values("draw") >= 0]
    base = w.xs(-1, level="draw") if -1 in w.index.get_level_values("draw") else None
    seats_mean = mc.groupby(level="system").mean().round(1)
    q = mc.groupby(level="system")
    seats_lo = q.quantile(0.05)
    seats_hi = q.quantile(0.95)
    maj = coalition_majorities(mc).groupby(level="system").mean()
    order = [k for k in meta.index if k in seats_mean.index]
    tables = {
        "seats_baseline": base.loc[order] if base is not None else None,
        "seats_mean": seats_mean.loc[order],
        "seats_p05": seats_lo.loc[order],
        "seats_p95": seats_hi.loc[order],
        "coalition_prob": maj.loc[order].round(3),
    }
    if base is not None:
        tables["coalition_baseline"] = coalition_majorities(base).loc[order]
    for k, t in tables.items():
        if t is None:
            continue
        t = t.copy()
        t.insert(0, "name", meta.loc[t.index, "name"])
        t.insert(1, "category", meta.loc[t.index, "category"])
        t.to_csv(outdir / f"{k}_{year}{tag}.csv")
    meta.to_csv(outdir / "systems.csv")
    return tables
