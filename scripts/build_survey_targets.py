"""Build CSES calibration targets for the preference model (2013, 2017, 2021, 2025).

Reads the German CSES respondents (see ``mada.survey``; raw files via
``python scripts/fetch_data.py --survey``) and writes

- ``data/reference/targets/cses_{year}_second_choice.csv``  vote × highest-rated other party (% per row)
- ``data/reference/targets/cses_{year}_mean_ratings.csv``   vote × mean like/dislike (0–10)
- ``data/reference/targets/cses_{year}_rating_corr.csv``    correlations of party ratings (all respondents)
- ``data/reference/targets/cses_{year}_n.csv``              respondents per vote group
- ``data/processed/cses_de.parquet`` (``.csv`` if pyarrow is missing): respondent file

All statistics use the demographic weight (column ``weight``; no political weight exists
for the German studies) and the list vote (Zweitstimme).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from mada import survey

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ROOT / "data" / "reference" / "targets"
PROCESSED = ROOT / "data" / "processed"


def main() -> int:
    TARGETS.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    frames = []
    for year in survey.YEARS:
        df = survey.rating_union(survey.load_cses(year))
        frames.append(df)
        parties = survey.PARTIES[year]
        sc = survey.second_choice_matrix(df, parties)
        mr = survey.mean_ratings(df, parties)
        rc = survey.rating_correlations(df, parties)
        n = survey.group_sizes(df, parties)
        sc.round(1).to_csv(TARGETS / f"cses_{year}_second_choice.csv")
        mr.round(2).to_csv(TARGETS / f"cses_{year}_mean_ratings.csv")
        rc.round(3).rename_axis("party").to_csv(TARGETS / f"cses_{year}_rating_corr.csv")
        n.round(2).to_csv(TARGETS / f"cses_{year}_n.csv")
        print(f"{year}: N={len(df)}, voters in party set={int(n['n'].sum())}")
        print(sc.round(0).to_string(), "\n")
    allr = pd.concat(frames, ignore_index=True)
    try:
        import pyarrow  # noqa: F401

        out = PROCESSED / "cses_de.parquet"
        allr.to_parquet(out, index=False)
    except ImportError:
        out = PROCESSED / "cses_de.csv"
        allr.to_csv(out, index=False)
    print(f"wrote {out.relative_to(ROOT)} ({len(allr)} respondents) and targets in "
          f"{TARGETS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
