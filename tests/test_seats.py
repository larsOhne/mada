from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mada.seats import (
    POPULATION, ElectionResult, allocate_2020, allocate_2025, apportion,
)

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "bwl"


# --- apportionment methods -------------------------------------------------

def _highest_averages(votes, seats, first, step):
    """Reference implementation: hand out seats one by one by highest quotient."""
    alloc = {p: 0 for p in votes}
    for _ in range(seats):
        p = max(votes, key=lambda q: votes[q] / (first + step * alloc[q]))
        alloc[p] += 1
    return alloc


@pytest.mark.parametrize("seed", range(30))
@pytest.mark.parametrize("method,first,step", [("sainte-lague", 0.5, 1.0), ("dhondt", 1.0, 1.0)])
def test_divisor_methods_match_reference(seed, method, first, step):
    rng = np.random.default_rng(seed)
    votes = {f"P{i}": int(v) for i, v in enumerate(rng.integers(1_000, 1_000_000, size=rng.integers(2, 9)))}
    seats = int(rng.integers(1, 700))
    assert apportion(votes, seats, method).to_dict() == _highest_averages(votes, seats, first, step)


def test_hare():
    s = apportion({"A": 47, "B": 33, "C": 20}, 10, "hare")
    assert s.to_dict() == {"A": 5, "B": 3, "C": 2}


def test_minimum_floor():
    s = apportion({"A": 50, "B": 50}, 10, minimum={"A": 7})
    assert s["A"] == 7 and s.sum() == 10


# --- toy election ------------------------------------------------------------

def toy(direct_party="B"):
    zweit = pd.DataFrame({"A": [600, 400], "B": [30, 20], "C": [200, 300]}, index=[1, 2])
    winners = pd.DataFrame({
        "wk": [1, 2, 3, 4], "land": [1, 1, 2, 2],
        "party": ["A", direct_party, direct_party, direct_party],
        "erst_pct": [40.0, 35.0, 30.0, 33.0], "independent": [False] * 4,
    })
    return ElectionResult(zweit=zweit, valid_zweit=1550, winners=winners)


def test_threshold_and_grundmandat():
    a = allocate_2025(toy(), size=100)
    assert "B" in a.qualified  # 3 direct wins despite 3.2 %
    a = allocate_2025(toy(), size=100, min_direct=None)
    assert "B" not in a.qualified
    assert len(a.unseated) == 3  # B's winners lose their seats
    a = allocate_2025(toy(), size=100, threshold=0.03)
    assert "B" in a.qualified


def test_joint_threshold():
    r = toy()
    a = allocate_2025(r, size=100, min_direct=None, joint_threshold={"AB": ["A", "B"]})
    assert "B" in a.qualified


# --- validation against official results ----------------------------------

def _load(name):
    p = RAW / name
    if not p.exists():
        pytest.skip(f"{p} missing (run scripts/fetch_data.py)")
    from mada.data import load_kerg2
    return load_kerg2(p, include_system=True)


def test_2025_current_law_matches_official():
    from mada.seats import result_from_kerg2
    d = _load("btw25_kerg2.csv")
    a = allocate_2025(result_from_kerg2(d))
    assert a.seats.to_dict() == {"CDU": 164, "AfD": 152, "SPD": 120, "Grüne": 85,
                                 "Linke": 64, "CSU": 44, "SSW": 1}
    assert a.total == 630
    # exactly the 23 constituency winners the Bundeswahlleiterin marked as not seated
    off = d[d.level == "Wahlkreis"].groupby("area_id").elected.first()
    assert set(a.unseated.wk) == set(off[off == "–"].index)
    assert a.lists.at[1, "AfD"] == 5 and a.lists.at[2, "AfD"] == 2


def test_2025_votes_under_2020_law():
    from mada.seats import result_from_kerg2
    a = allocate_2020(result_from_kerg2(_load("btw25_kerg2.csv")), POPULATION[2025])
    assert a.seats.to_dict() == {"CDU": 164, "AfD": 152, "SPD": 120, "Grüne": 85,
                                 "Linke": 64, "CSU": 47, "SSW": 1}
    assert a.total == 633


def test_2021_original_under_2020_law():
    from mada.seats import result_from_kerg2
    a = allocate_2020(result_from_kerg2(_load("all_years/btw2021_kerg2.csv")), POPULATION[2021])
    assert a.seats.to_dict() == {"SPD": 206, "CDU": 152, "Grüne": 118, "FDP": 92, "AfD": 83,
                                 "CSU": 45, "Linke": 39, "SSW": 1}
    assert a.total == 736 and a.info["unbalanced"] == 3
    assert "Linke" in a.qualified  # 4.9 %, via Grundmandatsklausel


def test_2021_repeat_under_2025_law():
    from mada.seats import result_from_kerg2
    a = allocate_2025(result_from_kerg2(_load("btw21w_kerg2.csv")))
    assert a.seats.to_dict() == {"SPD": 177, "CDU": 130, "Grüne": 101, "FDP": 79, "AfD": 72,
                                 "CSU": 36, "Linke": 34, "SSW": 1}
    assert len(a.unseated) == 28
