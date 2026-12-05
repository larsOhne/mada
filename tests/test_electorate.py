import numpy as np
import pandas as pd
import pytest

from mada.electorate import (
    ABSTAIN, Electorate, Params, fit_structural, ranked_elimination, transfer_votes,
)

PARTIES = ["A", "B", "C", "D"]
POS = pd.DataFrame({"econ": [1, 4, 6, 9], "galtan": [2, 3, 7, 8]}, index=PARTIES, dtype=float)


def make(n=4000, tau=0.5, seed=1):
    p = Params.default(PARTIES, d=2, k=1)
    p.loadings.loc["D", "f1"] = -1.5
    p.tau = tau
    return Electorate(PARTIES, POS, p, n=n, seed=seed)


SHARES = pd.DataFrame(
    [[0.25, 0.30, 0.20, 0.15, 0.10], [0.30, 0.10, 0.30, 0.0, 0.30]],
    index=["w1", "w2"], columns=[ABSTAIN] + PARTIES,
)


def test_valence_reproduces_shares_exactly():
    el = make()
    alpha = el.solve_valence(SHARES)
    fit = el.expected_shares(alpha)
    assert np.allclose(fit.values, SHARES.reindex(columns=el.options).values, atol=1e-9)
    assert np.isneginf(alpha.at["w2", "C"])  # not on the ballot


def test_second_choice_closed_form_matches_monte_carlo():
    el = make(n=3000)
    alpha = el.solve_valence(SHARES.iloc[[0]])
    M = el.second_choice(alpha, among=PARTIES)
    rng = np.random.default_rng(0)
    counts = pd.DataFrame(0.0, index=PARTIES, columns=PARTIES)
    for _ in range(40):
        U = el.sample_utilities(alpha.iloc[0], rng)
        first = U.idxmax(axis=1)
        Up = U[PARTIES]
        voted = first != ABSTAIN
        for j in PARTIES:
            sel = Up[(first == j) & voted].drop(columns=j)
            counts.loc[j, sel.columns] += sel.idxmax(axis=1).value_counts().reindex(sel.columns).fillna(0)
    mc = counts.div(counts.sum(axis=1), axis=0) * 100
    assert np.abs((M - mc).values).max() < 2.0  # percentage points


def test_rows_sum_to_100():
    el = make()
    M = el.second_choice(el.solve_valence(SHARES), among=PARTIES, weights=[2, 1])
    assert np.allclose(M.sum(axis=1), 100)


def test_transfer_votes_conserves_voters():
    el = make()
    alpha = el.solve_valence(SHARES.iloc[[0]])
    P = el.probabilities(alpha)[0]
    out = transfer_votes(P, el.options, ["D"])
    before = P.mean(axis=0)
    assert out[el.options.index("D")] == 0
    assert out[0] == pytest.approx(before[0])          # abstainers stay home
    assert out.sum() == pytest.approx(1.0)
    assert all(out[i] >= before[i] - 1e-12 for i in range(1, 4))


def test_ranked_elimination_until_all_qualify():
    el = make()
    alpha = el.solve_valence(SHARES.iloc[[0]])
    P = el.probabilities(alpha)[0]

    def qualifies(s):
        return set(s[s / s.sum() >= 0.25].index)

    sh, order = ranked_elimination(P, el.options, qualifies)
    remaining = [p for p in PARTIES if p not in order]
    shares = pd.Series(sh, index=el.options)[remaining]
    assert (shares / shares.sum() >= 0.25).all()
    assert len(order) >= 1


def test_fit_recovers_known_structure():
    # generate a target from known params, perturb start, refit
    truth = make(n=2000, tau=0.8)
    nat = SHARES.iloc[[0]]
    T = truth.second_choice(truth.solve_valence(nat), among=PARTIES).to_numpy(copy=True)
    np.fill_diagonal(T, np.nan)
    target = pd.DataFrame(T, index=PARTIES, columns=PARTIES)
    el = Electorate(PARTIES, POS, Params.default(PARTIES, d=2, k=1), n=2000, seed=1)
    res = fit_structural(el, nat, target, ridge=0.0, maxiter=200)
    rmse = np.sqrt(np.nanmean((res.fitted.values - target.values) ** 2))
    assert rmse < 1.5
