"""Download raw election and party-position data into data/raw/.

Usage: python scripts/fetch_data.py [--force]
All sources are public and need no registration. See docs/data_sources.md.
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

BWL = "https://www.bundeswahlleiterin.de"
CHES = "https://github.com/chesdata/chesdata.github.io/releases/download"
WOM = "https://raw.githubusercontent.com/gockelhahn/qual-o-mat-data/master/data"

SOURCES: dict[str, str] = {
    # Official results (Bundeswahlleiterin)
    "bwl/btw25_kerg.csv": f"{BWL}/bundestagswahlen/2025/ergebnisse/opendata/btw25/csv/kerg.csv",
    "bwl/btw25_kerg2.csv": f"{BWL}/bundestagswahlen/2025/ergebnisse/opendata/btw25/csv/kerg2.csv",
    "bwl/ew24_kerg2.csv": f"{BWL}/europawahlen/2024/ergebnisse/opendata/ew24/csv/kerg2.csv",
    "bwl/btw21w_kerg.csv": f"{BWL}/dam/jcr/73cb0955-d638-451c-8cda-44c3eb22d5a5/w-btw21_kerg.csv",
    "bwl/btw21w_kerg2.csv": f"{BWL}/dam/jcr/860495c9-83fb-4068-8a99-c1c985ffffd2/w-btw21_kerg2.csv",
    "bwl/btw17_kerg.csv": f"{BWL}/dam/jcr/72f186bb-aa56-47d3-b24c-6a46f5de22d0/btw17_kerg.csv",
    "bwl/btw17_kerg2.csv": f"{BWL}/dam/jcr/0d1ea773-f3ca-40ea-b8ff-b031712707e1/btw17_kerg2.csv",
    "bwl/btw13_kerg.csv": f"{BWL}/dam/jcr/2ace94c3-15cb-476b-aa98-806b97209353/btw13_kerg.csv",
    # All elections 1949-2025 incl. original (pre-Berlin-repeat) 2021 files
    "bwl/btw_kerg.zip": f"{BWL}/dam/jcr/ce2d2b6a-f211-4355-8eea-355c98cd4e47/btw_kerg.zip",
    # 2021 results recomputed on 2025 constituency boundaries
    "bwl/btwkr25_umrechnung_btw21.csv": f"{BWL}/dam/jcr/201df610-802b-4121-9e6b-5d04504df5c8/btwkr25_umrechnung_btw21.csv",
    # Structural data per constituency
    "bwl/btw25_strukturdaten.csv": f"{BWL}/dam/jcr/181f9e38-38db-4f64-991c-8141dfa0f2cb/btw2025_strukturdaten.csv",
    "bwl/btw21_strukturdaten.csv": f"{BWL}/dam/jcr/b1d3fc4f-17eb-455f-a01c-a0bf32135c5d/btw21_strukturdaten.csv",
    "bwl/btw17_strukturdaten.csv": f"{BWL}/dam/jcr/f7566722-a528-4b18-bea3-ea419371e300/btw2017_strukturdaten.csv",
    "bwl/btw13_strukturdaten.csv": f"{BWL}/dam/jcr/65ef1c2d-4df0-44e2-8881-99a176b4896c/btw2013_strukturdaten.csv",
    # Wahlkreis boundaries 2025 (generalised shapefile, UTM32), used for the winner map
    "geo/btw25_geometrie_wahlkreise_shp.zip": f"{BWL}/dam/jcr/aa735279-6f34-4222-b7e0-2d5192ee29c3/btw25_geometrie_wahlkreise_shp.zip",
    # Repräsentative Wahlstatistik: Erststimme x Zweitstimme (split-ticket) by Land, sex, age
    "bwl/btw25_rws_bst2-kombi.csv": f"{BWL}/dam/jcr/15c2d785-2c7c-4a11-bd98-9fa336086c32/btw25_rws_bst2-kombi.csv",
    "bwl/btw21_rws_bst2-kombi.csv": f"{BWL}/dam/jcr/75bdb1eb-0b1a-4506-ae43-f1054afcfc83/btw21_rws_bst2-kombi.csv",
    "bwl/btw17_rws_bst2-kombi.csv": f"{BWL}/dam/jcr/35969213-4117-4780-82e3-8e52aba7589a/btw17_rws_bst2-kombi.csv",
    "bwl/btw13_rws_tab2.csv": f"{BWL}/dam/jcr/df1ec981-95b4-4bdb-9389-bba647273cf5/btw13_rws_tab2.csv",
    # Party positions: Chapel Hill Expert Survey
    "ches/CHES_2024_final_v2.csv": f"{CHES}/ches-europe/CHES_2024_final_v2.csv",
    "ches/1999-2024_CHES_dataset_meansV2.csv": f"{CHES}/ches-trend/1999-2024_CHES_dataset_meansV2.csv",
}
# Survey microdata (CSES, free, citation required). Large (~100-300 MB each): only with --survey.
SURVEY_SOURCES: dict[str, str] = {
    "survey/cses4_csv.zip": "https://cses.org/wp-content/uploads/2019/03/cses4_csv.zip",  # DEU 2013
    "survey/cses5_csv.zip": "https://cses.org/wp-content/uploads/2023/07/cses5_csv.zip",  # DEU 2017, 2021
    "survey/M6AR3_V6.csv.zip": "https://cses.org/wp-content/uploads/2026/11/M6AR3_V6.csv.zip",  # DEU 2025
}

for _year in (2013, 2017, 2021, 2025):
    for _f in ("party", "statement", "opinion", "answer", "overview"):
        SOURCES[f"wahlomat/{_year}/{_f}.json"] = f"{WOM}/{_year}/deutschland/{_f}.json"


def fetch(rel: str, url: str, force: bool) -> None:
    dest = RAW / rel
    if dest.exists() and not force:
        print(f"skip  {rel}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "mada-data-fetch/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    dest.write_bytes(data)
    print(f"ok    {rel} ({len(data) / 1024:.0f} KB)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    ap.add_argument("--survey", action="store_true", help="also download CSES survey microdata (large)")
    args = ap.parse_args()
    failed = []
    sources = {**SOURCES, **(SURVEY_SOURCES if args.survey else {})}
    for rel, url in sources.items():
        try:
            fetch(rel, url, args.force)
        except Exception as e:  # noqa: BLE001
            print(f"FAIL  {rel}: {e}", file=sys.stderr)
            failed.append(rel)
    zp = RAW / "bwl" / "btw_kerg.zip"
    if zp.exists():
        with zipfile.ZipFile(zp) as z:
            z.extractall(RAW / "bwl" / "all_years")
    for rel in SURVEY_SOURCES:
        zp = RAW / rel
        # cses4_csv.zip -> survey/cses4_csv/, M6AR3_V6.csv.zip -> survey/M6AR3_V6/
        out = RAW / "survey" / zp.stem.removesuffix(".csv")
        if zp.exists() and not out.exists():
            with zipfile.ZipFile(zp) as z:
                z.extractall(out)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
