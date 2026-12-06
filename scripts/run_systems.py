"""Monte Carlo over all electoral systems (mada.systems) for one calibrated election.

Usage: python scripts/run_systems.py --year 2025 --draws 400 --workers 4
Writes data/processed/systems_{year}.csv (long: draw, system, party, seats, total; draw -1 = baseline)
and tracked summaries in data/reference/results/.
"""

from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _worker(args):
    year, n, start, count, seed, baseline = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    from mada.model import load_model
    from mada.systems import run_systems
    m = load_model(ROOT / f"data/reference/model_{year}.json", n=n)
    res = run_systems(m, n_draws=count, seed=seed, include_baseline=baseline, progress=False)
    res.loc[res.draw >= 0, "draw"] += start
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--draws", type=int, default=400)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--n", type=int, default=500, help="voter draws per Wahlkreis")
    args = ap.parse_args()
    per = -(-args.draws // args.workers)
    jobs = [(args.year, args.n, i * per, min(per, args.draws - i * per), 1000 + i, i == 0)
            for i in range(args.workers) if args.draws - i * per > 0]
    t = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        parts = list(ex.map(_worker, jobs))
    res = pd.concat(parts, ignore_index=True)
    out = ROOT / f"data/processed/systems_{args.year}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(out, index=False)
    print(f"{res.draw.nunique()} Ziehungen in {time.time() - t:.0f}s -> {out}")

    from mada.results import summarize
    summarize(res, args.year, ROOT / "data/reference/results")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
