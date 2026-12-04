import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from mada import viz  # noqa: E402

SHARES = {"CDU": 22.6, "AfD": 20.8, "SPD": 16.4, "Grüne": 11.6, "Linke": 8.8, "CSU": 6.0,
          "BSW": 5.0, "FDP": 4.3, "Sonstige": 4.5}
PREV = {"SPD": 25.7, "CDU": 19.0, "Grüne": 14.7, "FDP": 11.4, "AfD": 10.4, "CSU": 5.2,
        "Linke": 4.9, "Sonstige": 8.7}
SEATS = {"CDU": 164, "AfD": 152, "SPD": 120, "Grüne": 85, "Linke": 64, "CSU": 44, "SSW": 1}


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def test_vote_shares_returns_figure_and_orders_sonstige_last():
    fig = viz.plot_vote_shares(pd.Series(SHARES), PREV)
    assert isinstance(fig, Figure)
    labels = [t.get_text() for t in fig.axes[0].get_xticklabels()]
    assert labels[0] == "CDU" and labels[-1] == "Sonstige"


def test_vote_shares_without_prev():
    assert isinstance(viz.plot_vote_shares(SHARES, threshold=None), Figure)


def test_gains_losses_marks_new_party():
    fig = viz.plot_gains_losses(SHARES, PREV, color_mode="sign")
    labels = [t.get_text() for t in fig.axes[0].get_xticklabels()]
    assert "BSW\nneu" in labels


def test_hemicycle_draws_one_dot_per_seat():
    fig = viz.plot_seats_hemicycle(SEATS)
    coll = fig.axes[0].collections[0]
    assert len(coll.get_paths()) == sum(SEATS.values())


@pytest.mark.parametrize("n", [1, 7, 299, 630, 736])
def test_hemicycle_layout_sizes(n):
    pts, r = viz._hemicycle_layout(n)
    assert pts.shape == (n, 3) and r > 0


def test_majority_threshold():
    assert viz.majority_threshold(630) == 316
    assert viz.majority_threshold(736) == 369
    assert viz.majority_threshold(5) == 3


def test_enumerate_coalitions_toy():
    # 100 seats, majority 51. A+B=60, A+C=55, B+C=45, B+C+D=55
    seats = {"A": 35, "B": 25, "C": 20, "D": 10, "E": 10}
    got = {frozenset(c) for c in viz.enumerate_coalitions(seats, blocs={})}
    expected = {
        frozenset(x)
        for x in [("A", "B"), ("A", "C"), ("A", "D", "E"), ("B", "C", "D"), ("B", "C", "E")]
    }
    assert got == expected
    # non-minimal: A+B+C contains A+B -> excluded; with minimal=False it appears
    allc = {frozenset(c) for c in viz.enumerate_coalitions(seats, blocs={}, minimal=False)}
    assert frozenset(("A", "B", "C")) in allc and expected <= allc


def test_enumerate_coalitions_merges_blocs():
    combos = viz.enumerate_coalitions(SEATS)
    assert ("CDU/CSU", "SPD") in combos
    assert ("CDU/CSU", "AfD") in combos
    assert all("CDU" not in c and "CSU" not in c for c in combos)
    # SSW (1 seat) can never be part of a minimal winning coalition here
    assert all("SSW" not in c for c in combos)


def test_build_coalitions_drops_incomplete_and_dedupes():
    co = viz.build_coalitions(SEATS)
    assert "Ampel" not in co and "Jamaika" not in co  # no FDP seats
    assert co["Schwarz-Rot"] == ("CDU/CSU", "SPD")
    assert len({frozenset(v) for v in co.values()}) == len(co)
    # default: named only; auto adds minimal majorities
    assert set(co) <= set(viz.NAMED_COALITIONS)
    co_auto = viz.build_coalitions(SEATS, auto=True)
    assert set(co) <= set(co_auto)


def test_plot_coalitions_auto_and_explicit():
    assert isinstance(viz.plot_coalitions(SEATS), Figure)
    fig = viz.plot_coalitions(SEATS, [("CDU/CSU", "SPD"), ("SPD", "Grüne", "Linke")])
    assert isinstance(fig, Figure)


def test_constituency_grid_and_map_fallback():
    winners = pd.DataFrame({
        "area_id": range(1, 11),
        "land_id": [1] * 4 + [2] * 6,
        "party": ["CDU", "SPD", "CDU", "Grüne", "SPD", "SPD", "CDU", "AfD", "AfD", "Linke"],
        "seated": [True] * 9 + [False],
    })
    assert isinstance(viz.plot_constituency_winners(winners, kind="grid"), Figure)
    # auto falls back to grid when geometry is missing
    assert isinstance(viz.plot_constituency_winners(winners, "does/not/exist.zip"), Figure)
    with pytest.raises(FileNotFoundError):
        viz.plot_constituency_winners(winners, "does/not/exist.zip", kind="map")


def test_dashboard():
    fig = viz.election_night_dashboard(SHARES, SEATS, PREV, source="test")
    assert isinstance(fig, Figure) and len(fig.axes) == 4
