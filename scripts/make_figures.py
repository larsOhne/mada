"""Render election-night figures for the 2025 Bundestag election (vs. 2021).

Usage: python scripts/make_figures.py [--out docs/figures]

Needs data/raw/bwl/btw25_kerg2.csv and btw21w_kerg2.csv (scripts/fetch_data.py).
The Wahlkreis map additionally needs data/raw/geo/btw25_geometrie_wahlkreise_shp.zip
and the ``pyshp`` package; otherwise a tile grid is drawn instead.

Seats are the official results until mada's seat allocation is implemented.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from mada import viz  # noqa: E402
from mada.data import constituency_winners, land_names, load_kerg2, vote_shares  # noqa: E402
from mada.seats import POPULATION, allocate_2020, allocate_2025, result_from_kerg2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

MAIN_PARTIES = ["CDU", "CSU", "SPD", "AfD", "Grüne", "FDP", "Linke", "BSW", "FW"]

SOURCE = "Quelle: Die Bundeswahlleiterin (endgültiges Ergebnis) · Darstellung: mada"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "figures"))
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    d25 = load_kerg2(RAW / "bwl" / "btw25_kerg2.csv")
    d21 = load_kerg2(RAW / "bwl" / "btw21w_kerg2.csv")
    s25 = vote_shares(d25, keep=MAIN_PARTIES)
    s21 = vote_shares(d21, keep=[p for p in MAIN_PARTIES if p != "BSW"])

    # Seats computed from raw votes (validated against the official results in tests/test_seats.py):
    # 2025 under current law; 2021 = the original 736-seat parliament under the 2020 law.
    SEATS_2025 = allocate_2025(result_from_kerg2(
        load_kerg2(RAW / "bwl" / "btw25_kerg2.csv", include_system=True))).seats.to_dict()
    SEATS_2021 = allocate_2020(result_from_kerg2(
        load_kerg2(RAW / "bwl" / "all_years" / "btw2021_kerg2.csv", include_system=True)),
        POPULATION[2021]).seats.to_dict()

    def save(fig, name):
        path = out / f"{name}.png"
        fig.savefig(path, dpi=args.dpi)
        plt.close(fig)
        print(f"wrote {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")

    save(viz.plot_vote_shares(s25, s21, title="Zweitstimmen 2025", source=SOURCE),
         "vote_shares_2025")
    save(viz.plot_gains_losses(s25, s21, title="Gewinne und Verluste 2025", source=SOURCE),
         "gains_losses_2025")
    save(viz.plot_seats_hemicycle(SEATS_2025, title="Sitzverteilung 21. Bundestag",
                                  source=SOURCE), "seats_hemicycle_2025")
    save(viz.plot_seats_hemicycle(SEATS_2021, title="Sitzverteilung 20. Bundestag (2021)",
                                  source=SOURCE), "seats_hemicycle_2021")
    save(viz.plot_coalitions(SEATS_2025, title="Mögliche Koalitionen 2025", source=SOURCE),
         "coalitions_2025")
    save(viz.plot_coalitions(SEATS_2021, title="Mögliche Koalitionen 2021", source=SOURCE),
         "coalitions_2021")

    winners = constituency_winners(d25)
    geo = RAW / "geo" / "btw25_geometrie_wahlkreise_shp.zip"
    geo_src = SOURCE.replace("(endgültiges Ergebnis)", "(Ergebnis, Wahlkreisgeometrie)")
    save(viz.plot_constituency_winners(winners, geo, title="Wahlkreisgewinner 2025",
                                       source=geo_src), "constituency_map_2025")
    save(viz.plot_constituency_winners(winners, kind="grid", land_names=land_names(d25),
                                       title="Wahlkreisgewinner 2025 nach Land",
                                       source=SOURCE), "constituency_grid_2025")

    save(viz.election_night_dashboard(
        s25, SEATS_2025, s21, title="Bundestagswahl 2025 – Ergebnis",
        subtitle="Zweitstimmenanteile und Sitze laut endgültigem amtlichen Ergebnis; "
                 "Vergleich mit der Wahl 2021 (inkl. Berliner Wiederholungswahl 2024)",
        source=SOURCE), "dashboard_2025")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
