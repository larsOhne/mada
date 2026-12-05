"""Build Erststimme calibration targets (constituency results, split-ticket tables).

Usage: python scripts/build_constituency_targets.py [--years 2013 2017 2021 2025]

Needs the raw Bundeswahlleiterin files in data/raw/bwl/ (scripts/fetch_data.py). Writes
* data/reference/targets/split_{year}.csv        – RWS Erst × Zweitstimme, national + per Land (tracked)
* data/reference/targets/erst_summary_{year}.csv – per-party Erststimme statistics (tracked)
* data/processed/constituency_{year}.csv          – one row per (Wahlkreis, party) (git-ignored)
See docs/zielgroessen_erststimme.md for definitions.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from mada import targets

ROOT = Path(__file__).resolve().parents[1]
OUT_REF = ROOT / "data" / "reference" / "targets"
OUT_PROC = ROOT / "data" / "processed"

SPLIT_HEADER = """\
# Repräsentative Wahlstatistik {year}: Stimmabgabe nach Kombination von Erst- und Zweitstimme
# Quelle: Die Bundeswahlleiterin / Destatis, {file} (dl-de/by-2-0); erzeugt von scripts/build_constituency_targets.py
# land: Bund oder Länderkürzel; votes: hochgerechnete Stimmen (Stichprobe!); zweit_total: alle Wählenden mit dieser Zweitstimme
# share_of_zweit: % der Zweitstimmen-Wählenden von zweit_party, deren Erststimme an erst_party ging (inkl. Ungültig); 'dar. X' sind Teil von Sonstige
"""

SUMMARY_HEADER = """\
# Erststimmen-Kennzahlen {year} je Partei (Wahlkreisebene, amtliches Endergebnis{note})
# Quelle: Die Bundeswahlleiterin, {file}; rws_same_party_pct aus der Repräsentativen Wahlstatistik
# Definitionen: docs/zielgroessen_erststimme.md; erzeugt von scripts/build_constituency_targets.py
"""


def _write(df, path: Path, header: str = "") -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(header)
        df.to_csv(f, index=False, float_format="%.4f", lineterminator="\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=list(targets.YEARS))
    args = ap.parse_args()
    OUT_REF.mkdir(parents=True, exist_ok=True)
    OUT_PROC.mkdir(parents=True, exist_ok=True)
    for year in args.years:
        ct = targets.constituency_table(year)
        _write(ct, OUT_PROC / f"constituency_{year}.csv")

        note = " (Original Sept. 2021, vor der Berliner Wiederholungswahl)" if year == 2021 else ""
        kfile = targets.KERG_FILES[year].name
        summ = targets.erststimme_summary(year)
        _write(summ, OUT_REF / f"erst_summary_{year}.csv",
               SUMMARY_HEADER.format(year=year, note=note, file=kfile))

        split = targets.split_table(year, by=("land",))
        _write(split, OUT_REF / f"split_{year}.csv",
               SPLIT_HEADER.format(year=year, file=targets.RWS_FILES[year].name))

        wins = summ.set_index("party")["wk_won"]
        wins = wins[(wins > 0) & (wins.index != "Insgesamt")].to_dict()
        print(f"{year}: {ct['wk'].nunique()} WK, wins {wins}, split rows {len(split)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
