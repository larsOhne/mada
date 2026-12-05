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
BW = "https://wahlen.statistik-bw.de"
RLP = "https://www.wahlen.rlp.de/fileadmin/wahlen.rlp.de/dokumente-wahlen/ltw/Ergebnisdateien"
ST = "https://wahlergebnisse.sachsen-anhalt.de/wahlen/lt26/downloads"
BE = "https://www.wahlen-berlin.de/wahlen"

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
    # --- Official open data (Landeswahlleiter / statistical offices) ---
    # Baden-Württemberg 2026: Wahlkreis + Gemeinde rows, Erst-/Zweitstimmen (D*/F* = party columns)
    "bw/ltw26-ergebnisse.csv": f"{BW}/ltw26/ltw26-ergebnisse.csv",
    "bw/ltw26-gewaehlte.csv": f"{BW}/ltw26/ltw26-gewaehlte.csv",
    "bw/ltw26-Datensatzbeschreibung.pdf": f"{BW}/ltw26/Hinweise-Datensatzbeschreibung.pdf",
    # Rheinland-Pfalz 2026: Wahlkreise, Verbandsgemeinden, Stimmbezirke; 2021 all levels in one workbook
    "rp/LW_2026_Wahlkreise.xlsx": f"{RLP}/2026/Endgueltiges_Ergebnis_LW_2026_Wahlkreise.xlsx",
    "rp/LW_2026_VG_VfG_KS.xlsx": f"{RLP}/2026/Endgueltiges_Ergebnis_LW_2026_VG_VfG_KS.xlsx",
    "rp/LW_2026_Stimmbezirke.csv": f"{RLP}/2026/LW_2026_Endergebnis_Stimmbezirksebene.csv",
    "rp/LW2021_Endgueltiges_Ergebnis.xlsx": f"{RLP}/2021/LW2021_Endgueltiges_Ergebnis.xlsx",
    # Sachsen-Anhalt 2026: Land/Wahlkreise/Kreise, Gemeinden, seat allocation (UTF-8, ';')
    "st/Ergebnisse_Land_RKR_WKR_LT_2026.csv": f"{ST}/Ergebnisse_Land_RKR_WKR_LT_2026.csv",
    "st/Ergebnisse_Gemeinden_LT_2026.csv": f"{ST}/Ergebnisse_Gemeinden_LT_2026.csv",
    "st/Sitzverteilung_LT_2026.csv": f"{ST}/Sitzverteilung_LT_2026.csv",
    "st/DSB_LT_2026.pdf": f"{ST}/DSB_LT_2026.pdf",
    # Berlin: Abgeordnetenhaus + BVV results per Wahlbezirk (2026 not in GERDA yet)
    "be/DL_BE_AGHBVV2026.xlsx": f"{BE}/BE2026/Afspraes/AGH/DL/DL_BE_AGHBVV2026.xlsx",
    "be/DL_BE_AGHBVV2023.xlsx": f"{BE}/BE2023/AFSPRAES/agh/DL/DL_BE_AGHBVV2023.xlsx",
    # Nordrhein-Westfalen: earlier elections (LTW/BTW/EW/KW) recomputed on 2022 Landtagswahlkreise
    "nw/LW22_Ergebnisse_frueherer_Wahlen.csv":
        "https://www.wahlergebnisse.nrw/landtagswahlen/2022/LW22_Ergebnisse_fr%C3%BCherer_Wahlen.csv",
    # Population by Land (Zensus-2022-based, 31.12.2024) for Bundesrat votes (Art. 51(2) GG)
    "destatis/02-bundeslaender.xlsx": "https://www.destatis.de/DE/Themen/Laender-Regionen/Regionales/"
        "Gemeindeverzeichnis/Administrativ/02-bundeslaender.xlsx?__blob=publicationFile",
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
