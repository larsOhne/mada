"""Calibrate the voter model for one election and store parameters.

Usage: python scripts/calibrate_model.py 2025 [--n 2000]
Writes data/reference/model_{year}.json and prints fit diagnostics.
"""

from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from mada.model import ElectionModel, save_params
from mada.seats import POPULATION, allocate_2020, allocate_2025


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--min-share", type=float, default=0.015,
                    help="model parties individually from this national Zweitstimmen share")
    ap.add_argument("--out", default=None, help="default data/reference/model_{year}.json")
    args = ap.parse_args()
    t = time.time()
    m = ElectionModel.build(args.year, min_share=args.min_share, n=args.n)
    print("Parteien:", m.parties)
    r = m.fit_structural()
    rmse = np.sqrt(np.nanmean((r.fitted.values - r.target.values) ** 2))
    print(f"Struktur: {time.time() - t:.0f}s, RMSE Zweitpräferenzen {rmse:.1f} pp")
    print(r.fitted.round(0).to_string())
    m.fit_valence()
    th = m.fit_erst()
    print(f"Erststimme: {time.time() - t:.0f}s, delta={th['delta']:.2f} gamma={th['gamma']:.2f}")
    z, e = m.expected_votes()
    res = m.election_result(z, e)
    real = m.table[m.table.winner].set_index("wk").party
    pred = res.winners.set_index("wk").party
    print(f"Wahlkreissieger korrekt: {(pred == real.reindex(pred.index)).mean():.1%}")
    law = allocate_2025(res) if args.year >= 2025 else allocate_2020(res, POPULATION[2021])
    print("Sitze (Modellstimmen):", law.seats.to_dict(), law.total)
    save_params(m, args.out or f"data/reference/model_{args.year}.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
