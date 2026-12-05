import numpy as np
import pandas as pd
import pytest

from mada.positions import (
    CHES_TREND,
    DIMS,
    MAIN_PARTIES,
    WAHLOMAT,
    YEARS,
    build_positions,
    load_party_positions,
    party_positions,
    wahlomat_space,
)

needs_raw = pytest.mark.skipif(
    not (CHES_TREND.exists() and (WAHLOMAT / "2025" / "opinion.json").exists()),
    reason="raw CHES / Wahl-O-Mat files not downloaded (scripts/fetch_data.py)",
)


@pytest.fixture(scope="module", params=YEARS)
def pos(request):
    return request.param, party_positions(request.param)


def test_main_parties_present(pos):
    year, df = pos
    missing = set(MAIN_PARTIES[year]) - set(df.index)
    assert not missing
    assert "Sonstige" in df.index
    assert ("BSW" in df.index) == (year >= 2025)


def test_columns_and_range(pos):
    _, df = pos
    assert list(df.columns) == list(DIMS)
    assert df.notna().all().all()
    assert ((df >= 0) & (df <= 10)).all().all()


def test_econ_ordering(pos):
    _, df = pos
    e = df["econ"]
    assert e["Linke"] < e["SPD"] < e["CDU"] < e["FDP"]
    assert e["Grüne"] < e["CDU"]


def test_galtan_ordering(pos):
    year, df = pos
    g = df["galtan"]
    core = [p for p in ("Grüne", "SPD", "Linke", "FDP", "CDU", "CSU", "AfD", "BSW", "FW") if p in g]
    assert g[core].idxmin() == "Grüne"
    assert g.idxmax() in ("AfD", "dieBasis") and g["AfD"] >= g.drop("AfD").max() - 0.6
    assert g["Grüne"] < g["SPD"] < g["CDU"] < g["CSU"] < g["AfD"]


def test_populism_axis(pos):
    year, df = pos
    p = df["pop"]
    established = ["CDU", "CSU", "SPD", "Grüne", "FDP"]
    assert p["AfD"] > 7 and p["AfD"] > p[established].max() + 4
    if year >= 2025:
        assert p["BSW"] > 7
        top2 = p.drop(["Sonstige"]).nlargest(2).index
        assert set(top2) == {"AfD", "BSW"}
        assert abs(p["AfD"] - p["BSW"]) < 1.5


def test_dims_selection_and_errors():
    df = party_positions(2025, dims=("econ", "galtan"))
    assert list(df.columns) == ["econ", "galtan"]
    with pytest.raises(ValueError):
        party_positions(2019)
    with pytest.raises(ValueError):
        party_positions(2025, dims=("foo",))


def test_reference_table_format():
    tab = load_party_positions()
    assert list(tab.columns) == ["year", "party", *DIMS, "source"]
    assert sorted(tab["year"].unique()) == list(YEARS)
    assert not tab.duplicated(["year", "party"]).any()


@needs_raw
@pytest.mark.parametrize("year", YEARS)
def test_reference_matches_recompute(year):
    ref = party_positions(year)
    new = build_positions(year)[list(DIMS)].astype(float)
    assert set(ref.index) == set(new.index)
    np.testing.assert_allclose(new.loc[ref.index].to_numpy(), ref.to_numpy(), atol=0.011)


@needs_raw
@pytest.mark.parametrize("year", YEARS)
def test_wahlomat_alignment_fit(year):
    sp = wahlomat_space(year)
    assert sp.scores.shape[1] == 3
    assert "CDU/CSU" in sp.anchors.index and len(sp.anchors) >= 6
    assert (sp.fit > 0.8).all()  # in-sample correlation per dimension
    assert sp.fit_loo["econ"] > 0.75
    # AfD lands on the TAN / populist side of the aligned space
    a = sp.aligned
    assert a.loc["AfD", "galtan"] > a.loc["Grüne", "galtan"] + 4
    # the third axis is only weakly identified by Wahl-O-Mat statements: weaker check
    assert a.loc["AfD", "pop"] > a.loc["CDU/CSU", "pop"] + 2
