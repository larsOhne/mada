# mada

Simulating German Bundestag elections from a model of voter preferences, calibrated on
past federal election results, to explore how electoral-system changes (thresholds,
Grundmandatsklausel, backup votes, ranked ballots, …) affect which coalitions are feasible.

## Layout

- `src/mada/` – package (data loading, preference model, seat allocation, coalition analysis)
- `scripts/` – data fetching / pipeline scripts
- `data/raw`, `data/processed` – downloaded and derived data (git-ignored, reproducible)
- `docs/` – research notes and model design
- `tests/` – pytest suite

## Setup

```bash
pip install -e ".[dev,maps]"
python scripts/fetch_data.py            # official results, CHES, Wahl-O-Mat, geometry
python scripts/fetch_data.py --survey   # + CSES survey microdata (large)
python scripts/make_figures.py          # election-night graphics → docs/figures/
pytest
```

![Bundestagswahl 2025](docs/figures/dashboard_2025.png)
