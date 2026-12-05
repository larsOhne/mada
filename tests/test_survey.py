import numpy as np
import pandas as pd
import pytest

from mada import survey

RAW = {
    2013: survey.RAW_SURVEY / "cses4_csv" / "cses4.csv",
    2017: survey.RAW_SURVEY / "cses5_csv" / "cses5.csv",
    2021: survey.RAW_SURVEY / "cses5_csv" / "cses5.csv",
    2025: survey.RAW_SURVEY / "M6AR3_V6" / "M6AR3_V6.csv",
}
needs_raw = pytest.mark.skipif(not all(p.exists() for p in RAW.values()),
                               reason="CSES raw data missing (scripts/fetch_data.py --survey)")


# --- pure functions on a toy frame --------------------------------------------
def _toy():
    return pd.DataFrame({
        "vote_list": ["SPD", "SPD", "CDU", "CSU"],
        "land": pd.array([5, 5, 5, 9], dtype="Int64"),
        "weight": [1.0, 3.0, 1.0, 1.0],
        "rating_SPD": [9, 8, 4, 2],
        "rating_Grüne": [7, 6, 2, 1],
        "rating_CDU": [7, 2, 9, 6],
        "rating_CSU": [1, 1, 5, 10],
    })


def test_rating_union_regional():
    r = survey.rating_union(_toy())["rating_CDU/CSU"].tolist()
    assert r == [7, 2, 9, 10]


def test_second_choice_ties_and_weights():
    sc = survey.second_choice_matrix(_toy(), ["SPD", "Grüne", "CDU/CSU"])
    # SPD voter 1 (w=1): tie Grüne/Union 7:7 -> 0.5/0.5; voter 2 (w=3): Grüne
    assert sc.loc["SPD", "Grüne"] == pytest.approx((0.5 + 3) / 4 * 100)
    assert sc.loc["SPD", "CDU/CSU"] == pytest.approx(0.5 / 4 * 100)
    assert sc.loc["CDU/CSU", "SPD"] == pytest.approx(100)
    assert np.isnan(sc.loc["SPD", "SPD"])


# --- real data -----------------------------------------------------------------
@pytest.fixture(scope="module")
def cses():
    return {y: survey.load_cses(y) for y in survey.YEARS}


@needs_raw
def test_sample_sizes(cses):
    assert {y: len(d) for y, d in cses.items()} == {2013: 1889, 2017: 2032, 2021: 3152, 2025: 6796}


@needs_raw
def test_columns_and_codes(cses):
    for y, d in cses.items():
        assert d["land"].between(1, 16).all()
        assert set(d["vote_list"].dropna()) <= {"CDU", "CSU", "CDU/CSU", "SPD", "Grüne", "FDP", "AfD",
                                                 "Linke", "BSW", "FW", "Piraten", "other"}
        assert (d.loc[d["vote_list"].isin(["CSU"]), "land"] == 9).all()
        assert d["weight"].mean() == pytest.approx(1)
        for p in ("CDU", "CSU", "SPD", "Grüne", "FDP", "AfD", "Linke"):
            x = d[f"rating_{p}"].dropna()
            assert x.between(0, 10).all() and len(x) > 0.6 * len(d)  # AfD 2013: 29 % "don't know"
        assert d["lr_self"].dropna().between(0, 10).all()
        # weighted East share close to the population share (~17-19 % excl. Berlin)
        east = (d["east"] * d["weight"]).sum() / d["weight"].sum()
        assert 0.14 < east < 0.22
    assert cses[2025]["rating_BSW"].notna().mean() > 0.9
    # sanity: own party rated highest on average
    mr = survey.mean_ratings(cses[2025], survey.PARTIES[2025])
    assert (mr.values.argmax(axis=1) == np.arange(len(mr))).all()


@needs_raw
def test_second_choice_2025_matches_docs(cses):
    # the first results in docs/research_second_preferences.md used F1103_3, which is
    # constant 1 for Germany 2025 -> unweighted
    sc = survey.second_choice_matrix(cses[2025], survey.PARTIES[2025], weight=None)
    row = sc.loc["CDU/CSU"]
    assert row["FDP"] == pytest.approx(38, abs=2)
    assert row["SPD"] == pytest.approx(30, abs=2)
    assert row["AfD"] == pytest.approx(9, abs=2)


@needs_raw
def test_rows_sum_to_100(cses):
    for y, d in cses.items():
        for w in ("weight", None):
            sc = survey.second_choice_matrix(d, survey.PARTIES[y], weight=w)
            np.testing.assert_allclose(sc.sum(axis=1, skipna=True), 100, atol=1e-9)
