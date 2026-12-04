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
pip install -e ".[dev]"
pytest
```
