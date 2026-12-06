from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mada.electorate import ABSTAIN
from mada.systems import SYSTEMS, _party_stv, _runoff_winner, pr_national, systems_table

ROOT = Path(__file__).resolve().parents[1]


def test_pr_national_threshold_and_minority():
    v = pd.Series({ABSTAIN: 50, "A": 60, "B": 30, "C": 4, "SSW": 1, "Sonstige": 5})
    s = pr_national(v, 100, threshold=0.05)
    assert set(s.index) == {"A", "B", "SSW"} and s.sum() == 100
    s0 = pr_national(v, 100, threshold=0.0, include_other=True)
    assert "Sonstige" in s0.index and s0["C"] == 4


def test_runoff_head_to_head():
    opts = [ABSTAIN, "A", "B", "C"]
    # A leads round one, but C voters all prefer B -> B wins the runoff
    P = np.array([[0, .9, .05, .05]] * 40 + [[0, .05, .9, .05]] * 35 + [[0, .01, .5, .49]] * 25)
    assert _runoff_winner(P, opts) == "B"


def test_party_stv_full_quotas_and_transfers():
    opts = [ABSTAIN, "A", "B", "C"]
    P = np.array([[0, .98, .01, .01]] * 50 + [[0, .01, .98, .01]] * 30 + [[0, .01, .79, .2]] * 20)
    v = pd.Series(P.sum(axis=0), index=opts).drop(ABSTAIN)
    won = _party_stv(v, 4, P, opts)
    assert won.sum() == 4 and won.get("C", 0) == 0 and won["B"] >= 2


def test_systems_table_matches_registry():
    t = systems_table()
    assert len(t) == len(SYSTEMS) == t.system.nunique()


MODEL = ROOT / "data/reference/model_2025.json"


@pytest.mark.skipif(not (ROOT / "data/raw/bwl/btw25_kerg2.csv").exists() or not MODEL.exists(),
                    reason="raw 2025 results missing")
def test_all_systems_run_and_current_law_matches_official():
    from mada.model import load_model
    from mada.systems import run_systems
    m = load_model(MODEL, n=150)
    res = run_systems(m, n_draws=0, include_baseline=True, progress=False)
    assert set(res.system) == {s.key for s in SYSTEMS}
    tot = res.groupby("system").seats.sum()
    first = res.groupby("system").total.first()
    assert (tot == first).all()
    cur = res[res.system == "current"].set_index("party").seats
    official = {"CDU": 164, "CSU": 44, "AfD": 152, "SPD": 120, "Grüne": 85, "Linke": 64, "SSW": 1}
    assert {k: int(v) for k, v in cur[cur > 0].items()} == official
    assert tot["fptp"] == 299 and tot["current"] == 630


@pytest.mark.skipif(not (ROOT / "data/raw/bwl/ew24_kerg2.csv").exists() or not MODEL.exists(),
                    reason="raw 2025/EU 2024 results missing")
def test_return_scenario_hits_interpolated_target():
    from mada.model import load_model
    from mada.systems import ReturnScenario, eu_shares
    m = load_model(MODEL, n=150)
    eu = eu_shares(parties=m.parties)
    base = ReturnScenario.shares(m, ReturnScenario(rho=0).boost(m))
    for rho in (0.5, 1.0):
        b = ReturnScenario(rho=rho).boost(m)
        sh = ReturnScenario.shares(m, b)
        target = base["FW"] * (eu["FW"] / base["FW"]) ** rho
        assert sh["FW"] == pytest.approx(target, rel=1e-3)
        assert b["Sonstige"] == 0 and b["CDU"] == 0
