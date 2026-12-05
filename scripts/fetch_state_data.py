"""Download raw state-election (Landtagswahl) data into data/raw/states/.

Usage: python scripts/fetch_state_data.py [--force] [--harmonized]
All sources are public and need no registration. See docs/data_state_elections.md.

Main source: GERDA - German Election Database (Heddesheimer, Hilbig, Sichart & Wiedemann
2025, Scientific Data 12:618), municipality- and Landtagswahlkreis-level results for all 16
Länder. Its large files are stored in Git LFS, so they are fetched from
media.githubusercontent.com (raw.githubusercontent.com only serves LFS pointer files).
Official per-Land open-data files complement it (2026 elections, constituency detail).
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "states"

GERDA = "https://media.githubusercontent.com/media/awiedem/german_election_data/main/data/state_elections"

SOURCES: dict[str, str] = {
    # GERDA, unharmonized (original boundaries). Shares of valid votes + counts; all Länder.
    # Landtagswahlkreis level, long format (state, wkr_nr, election_year, stimme, party, votes)
    "gerda/ltw_wkr_unharm_long.csv": f"{GERDA}/final/ltw_wkr_unharm_long.csv",
    # Landtagswahlkreis level, wide format
    "gerda/ltw_wkr_unharm.csv": f"{GERDA}/final/ltw_wkr_unharm.csv",
    # Municipality level (AGS), wide, list/second vote (Bayern: Gesamtstimmen), ~90 MB
    "gerda/state_unharm.csv": f"{GERDA}/final/state_unharm.csv",
    # Metadata: column roles, election coverage, known source problems
    "gerda/metadata/column_schema.csv": f"{GERDA}/metadata/column_schema.csv",
    "gerda/metadata/election_completeness.csv": f"{GERDA}/metadata/election_completeness.csv",
    "gerda/metadata/source_limitations.csv": f"{GERDA}/metadata/source_limitations.csv",
    "gerda/metadata/state_party_columns.csv": f"{GERDA}/metadata/state_party_columns.csv",
    "gerda/metadata/postal_allocation_rules.csv": f"{GERDA}/metadata/postal_allocation_rules.csv",
    "gerda/README_final.md": "https://raw.githubusercontent.com/awiedem/german_election_data/main/data/state_elections/final/README.md",
}

# Harmonized to fixed 2025 municipal boundaries (1990-2026): only with --harmonized.
HARMONIZED_SOURCES: dict[str, str] = {
    "gerda/state_harm_25.csv": f"{GERDA}/final/state_harm_25.csv",
}


def fetch(rel: str, url: str, force: bool) -> None:
    dest = RAW / rel
    if dest.exists() and not force:
        print(f"skip  {rel}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "mada-data-fetch/0.1"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    if data[:40].startswith(b"version https://git-lfs"):
        raise RuntimeError("got a Git LFS pointer instead of the file")
    dest.write_bytes(data)
    print(f"ok    {rel} ({len(data) / 1024:.0f} KB)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    ap.add_argument("--harmonized", action="store_true",
                    help="also download GERDA results harmonized to 2025 boundaries (large)")
    args = ap.parse_args()
    failed = []
    sources = {**SOURCES, **(HARMONIZED_SOURCES if args.harmonized else {})}
    for rel, url in sources.items():
        try:
            fetch(rel, url, args.force)
        except Exception as e:  # noqa: BLE001
            print(f"FAIL  {rel}: {e}", file=sys.stderr)
            failed.append(rel)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
