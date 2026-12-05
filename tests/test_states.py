import numpy as np
import pandas as pd
import pytest

from mada.states import (
    BUNDESRAT_TOTAL,
    LAND_IDS,
    bundesrat_coalition_votes,
    bundesrat_votes,
    load_landtag_elections,
    load_landtag_results,
    load_state_governments,
    load_state_governments_history,
)


@pytest.fixture(scope="module")
def res():
    return load_landtag_results(include_annulled=True)


@pytest.fixture(scope="module")
def el():
    return load_landtag_elections()


@pytest.fixture(scope="module")
def gov():
    return load_state_governments()


def test_bundesrat_votes_rule():
    assert bundesrat_votes(680_000) == 3
    assert bundesrat_votes(2_000_000) == 3  # "more than" two million
    assert bundesrat_votes(2_000_001) == 4
    assert bundesrat_votes(6_500_000) == 5
    assert bundesrat_votes(7_000_001) == 6
    assert list(bundesrat_votes(np.array([1e6, 3e6, 6.2e6, 18e6]))) == [3, 4, 5, 6]


def test_bundesrat_votes_sum_to_69(gov):
    assert len(gov) == 16 and set(gov.land_id) == set(LAND_IDS)
    computed = bundesrat_votes(gov["population"])
    assert (computed == gov["bundesrat_votes"]).all()
    assert gov["bundesrat_votes"].sum() == BUNDESRAT_TOTAL == 69


def test_coalition_votes(gov):
    # every Land is governed by some combination of these parties
    allp = set().union(*gov["parties"])
    assert bundesrat_coalition_votes(allp, gov) == 69
    assert bundesrat_coalition_votes(["AfD"], gov, mode="any") == 0


def test_all_lands_have_two_elections(el):
    regular = el[~el.status.str.startswith("annulled")]
    assert regular.groupby("land_id").size().eq(2).all()
    assert set(regular.land_id) == set(LAND_IDS)
    assert (regular.groupby("land_id").status.apply(set) == {"latest", "previous"}).all()


def test_shares_sum_to_100(res):
    s = res.groupby(["land_id", "election_date", "vote_type"])["pct"].sum()
    assert ((s - 100).abs() < 0.2).all(), s[(s - 100).abs() >= 0.2]


def test_votes_match_valid_totals(res, el):
    main = res.merge(el[["land_id", "election_date", "main_vote_type", "valid_votes_main"]],
                     on=["land_id", "election_date"])
    main = main[main.vote_type == main.main_vote_type]
    tot = main.groupby(["land_id", "election_date"]).agg(v=("votes", "sum"), valid=("valid_votes_main", "first"))
    assert (tot.v == tot.valid).all()


def test_seats_sum_to_total_seats(res, el):
    main = res.merge(el[["land_id", "election_date", "main_vote_type", "total_seats"]],
                     on=["land_id", "election_date"])
    main = main[main.vote_type == main.main_vote_type]
    s = main.groupby(["land_id", "election_date"]).agg(seats=("seats", "sum"), total=("total_seats", "first"))
    assert (s.seats == s.total).all(), s[s.seats != s.total]
    # Bremen: the two electoral areas add up as well
    hb = res[(res.land_id == 4) & res.vote_type.isin(["list_bremen", "list_bremerhaven"])]
    hb_tot = hb.groupby("election_date").seats.sum()
    assert (hb_tot.values == el.set_index("election_date").loc[hb_tot.index, "total_seats"].values).all()


def test_loader_filters():
    latest = load_landtag_results(latest_only=True, main_only=True)
    assert latest.groupby("land_id").election_date.nunique().eq(1).all()
    assert latest.groupby("land_id").vote_type.nunique().eq(1).all()
    assert latest[latest.land_id == 9].vote_type.iloc[0] == "total"
    assert pd.Timestamp("2021-09-26") not in set(load_landtag_results()[lambda d: d.land_id == 11].election_date)


def test_history_covers_current(gov):
    h = load_state_governments_history()
    current = h[h.end.isna()]
    assert set(current.land_id) == set(LAND_IDS) and len(current) == 16
    m = current.set_index("land_id").government_parties
    assert (m.loc[gov.land_id].values == gov.government_parties.values).all()
    # no gaps or overlaps per Land
    for _, g in h.sort_values("start").groupby("land_id"):
        assert (g.end.iloc[:-1].values == g.start.iloc[1:].values).all()
