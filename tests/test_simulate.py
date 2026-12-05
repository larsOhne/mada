from pathlib import Path

import numpy as np
import pytest

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "bwl" / "btw25_kerg2.csv"
pytestmark = pytest.mark.skipif(not RAW.exists(), reason="raw 2025 results missing")


@pytest.fixture(scope="module")
def model():
    from mada.model import ElectionModel
    m = ElectionModel.build(2025, n=150)
    m.fit_valence()
    m.erst = {"delta": 0.3, "gamma": 0.5, "omega": 2.0, "kappa": {}}
    return m


def test_model_reproduces_zweitstimmen_exactly(model):
    from mada.electorate import ABSTAIN
    z, _ = model.expected_votes()
    ct = model.table
    real = ct[ct.party == "CDU"].set_index("wk").zweit_votes
    assert np.allclose(z["CDU"].reindex(real.index).fillna(0), real, rtol=1e-6)
    assert "SSW" in model.parties


def test_backup_vote_removes_failing_parties(model):
    from mada.simulate import zweit_with_backup
    z, e = model.expected_votes()
    zb = zweit_with_backup(model, model.alpha, e, threshold=0.05)
    assert zb[["BSW", "FDP"]].sum().sum() == pytest.approx(0, abs=1e-6)
    assert zb.sum().sum() == pytest.approx(z.sum().sum(), rel=1e-9)   # nobody lost
    assert zb["SSW"].sum() > 0                                        # minority exempt


def test_simulate_baseline_seats(model):
    from mada.simulate import Scenario, law_2025, seat_table, simulate
    sims = simulate(model, [Scenario("2025", law_2025())], n_draws=1)
    t = seat_table(sims)
    assert t.loc["2025"].sum() == 630
    assert t.loc["2025", "SSW"] == 1


def test_erst_joint_consistent_with_marginal(model):
    th = model.erst
    P, joint = model.erst_probabilities(th, return_joint=True, iters=5)
    marg = P.mean(axis=1)[:, 1:]                       # (W, J) Erststimme shares
    assert np.allclose(joint.sum(axis=1), marg, atol=1e-10)
    Pz = model.electorate.probabilities(model.alpha).mean(axis=1)[:, 1:]
    assert np.allclose(joint.sum(axis=2), Pz, atol=1e-10)   # rows = Zweitstimme shares
    split = model.split_from_model(th)
    assert np.allclose(split.sum(axis=1), 100)
    # loyalty bonus raises straight-ticket voting
    lo = model.split_from_model({**th, "omega": 0.0})
    assert np.diag(split.values).mean() > np.diag(lo.values).mean()
