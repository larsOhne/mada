from pathlib import Path

import pytest

from mada.data import constituency_winners, load_kerg2, normalize_party, vote_shares

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "bwl"
K25 = RAW / "btw25_kerg2.csv"


def test_normalize_party():
    assert normalize_party("GRÜNE") == "Grüne"
    assert normalize_party("DIE LINKE") == "Linke"
    assert normalize_party("Die Linke") == "Linke"
    assert normalize_party("FREIE WÄHLER") == "FW"
    assert normalize_party("CDU") == "CDU"


@pytest.fixture(scope="module")
def d25():
    if not K25.exists():
        pytest.skip("raw 2025 kerg2 not downloaded (scripts/fetch_data.py)")
    return load_kerg2(K25)


def test_load_kerg2_columns(d25):
    assert list(d25.columns[:10]) == ["year", "level", "area_id", "area_name", "parent_id",
                                      "party", "group_type", "vote", "votes", "pct"]
    assert set(d25["level"]) == {"Bund", "Land", "Wahlkreis"}
    assert (d25["year"] == 2025).all()


def test_cdu_national_zweitstimmen(d25):
    row = d25[(d25.level == "Bund") & (d25.party == "CDU") & (d25.vote == 2)]
    assert int(row["votes"].iloc[0]) == 11_196_374
    assert row["pct"].iloc[0] == pytest.approx(22.55, abs=0.01)


def test_vote_shares_sum_to_100(d25):
    s = vote_shares(d25, keep=["CDU", "CSU", "SPD", "AfD", "Grüne", "Linke", "BSW", "FDP"])
    assert s.index[-1] == "Sonstige"
    assert s.sum() == pytest.approx(100)


def test_constituency_winners_2025(d25):
    w = constituency_winners(d25)
    assert len(w) == 299
    assert (~w["seated"]).sum() == 23
    assert w["land_id"].between(1, 16).all()


@pytest.mark.parametrize("name", ["btw21w_kerg2.csv", "btw17_kerg2.csv"])
def test_older_files_load(name):
    p = RAW / name
    if not p.exists():
        pytest.skip(f"{name} not downloaded")
    d = load_kerg2(p)
    assert "Linke" in set(d["party"]) and "Grüne" in set(d["party"])
    assert "elected" not in d.columns
