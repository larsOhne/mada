import pytest

from mada import targets as T
from mada.data import load_kerg

YEARS = list(T.YEARS)


def _need(path):
    if not path.exists():
        pytest.skip(f"{path.name} not downloaded (scripts/fetch_data.py)")


@pytest.fixture(scope="module", params=YEARS)
def ct(request):
    _need(T.KERG_FILES[request.param])
    return T.constituency_table(request.param)


def test_299_constituencies(ct):
    assert ct["wk"].nunique() == 299
    assert ct["winner"].sum() == 299
    assert ct["zweit_first"].sum() == 299
    assert ct.groupby("wk")["land"].nunique().eq(1).all()
    assert ct["land"].between(1, 16).all()


def test_previous_winner_on_current_boundaries(ct):
    per_wk = ct.drop_duplicates("wk")
    assert per_wk["prev_winner_party"].notna().all()
    assert ct["prev_winner"].sum() == 299


def test_erst_totals_match_official_national(ct):
    year = int(ct["year"].iloc[0])
    path = T.KERG_FILES[year]
    if year == 2013:
        df = load_kerg(path, year=2013)
    else:
        df = T.load_kerg2(path)
    bund = df[(df["level"] == "Bund") & (df["vote"] == 1) & (df["group_type"] == "party")]
    official = bund.groupby("party")["votes"].sum()
    ours = ct[ct["group_type"] == "party"].groupby("party")["erst_votes"].sum()
    official = official[official > 0]
    assert (ours.reindex(official.index) == official).all()
    if year > 2013:
        eb_official = df[(df["level"] == "Bund") & (df["vote"] == 1)
                         & (df["group_type"] == "independent")]["votes"].sum()
        assert ct.loc[ct["group_type"] == "independent", "erst_votes"].sum() == eb_official
        assert ct.loc[ct["group_type"] == "independent", "party"].str.startswith("EB:").all()


def test_2025_wins():
    _need(T.KERG_FILES[2025])
    ct = T.constituency_table(2025)
    wins = ct[ct["winner"]]["party"].value_counts().to_dict()
    assert wins == {"CDU": 143, "CSU": 47, "AfD": 46, "SPD": 45, "Grüne": 12, "Linke": 6}
    assert (ct["winner"] & ~ct["seated"]).sum() == 23
    # incumbency proxy: 2021 winners on 2025 boundaries
    prev = ct.drop_duplicates("wk")["prev_winner_party"].value_counts()
    assert prev["SPD"] > prev["CDU"] > prev["CSU"]


@pytest.mark.parametrize("year,expected", [
    (2013, {"CDU": 191, "SPD": 58, "CSU": 45, "Linke": 4, "Grüne": 1}),
    (2017, {"CDU": 185, "SPD": 59, "CSU": 46, "Linke": 5, "AfD": 3, "Grüne": 1}),
    (2021, {"SPD": 121, "CDU": 98, "CSU": 45, "AfD": 16, "Grüne": 16, "Linke": 3}),
])
def test_older_wins(year, expected):
    _need(T.KERG_FILES[year])
    ct = T.constituency_table(year)
    assert ct[ct["winner"]]["party"].value_counts().to_dict() == expected


def test_2013_vorperiode_is_2009():
    _need(T.KERG_FILES[2013])
    prev = T.constituency_table(2013).drop_duplicates("wk")["prev_winner_party"].value_counts()
    # 2009 direct mandates: CDU 173, SPD 64, CSU 45, Linke 16, Grüne 1
    assert prev.to_dict() == {"CDU": 173, "SPD": 64, "CSU": 45, "Linke": 16, "Grüne": 1}


@pytest.mark.parametrize("year", YEARS)
def test_split_matrix_rows_sum_to_100(year):
    _need(T.RWS_FILES[year])
    m = T.split_matrix(year)
    main = [c for c in m.columns if not c.startswith("dar.") and c != "n_zweit"]
    assert m[main].sum(axis=1).sub(100).abs().max() < 0.05
    assert {"CDU", "CSU", "SPD", "FDP", "Grüne", "Linke", "Ungültig"} <= set(m.index)


@pytest.mark.parametrize("year", [2017, 2021, 2025])
def test_split_matrix_matches_reference(year):
    _need(T.RWS_FILES[year])
    if not (T.REF / f"rws_split_pct_{year}.csv").exists():
        pytest.skip("reference table missing")
    c = T.compare_split_reference(year)
    assert c["ours"].notna().all()
    assert c["diff"].abs().max() <= 0.1


@pytest.mark.parametrize("year", YEARS)
def test_split_table_by_land(year):
    _need(T.RWS_FILES[year])
    t = T.split_table(year, by=("land",))
    assert set(t["land"]) == {"Bund", *T.LAND_CODES.values()}
    # CDU and CSU never compete in the same Land
    by = t.set_index(["land", "zweit_party", "erst_party"])["votes"]
    assert by.get(("BY", "CSU", "CDU"), 0) == 0
    assert "CSU" not in set(t.loc[t["land"] == "NW", "zweit_party"])
    if year != 2013:
        s = T.split_table(year, by=("sex", "age"))
        assert set(s["sex"]) == {"m", "w"} and s["age"].nunique() == 6


def test_erststimme_summary_2025():
    _need(T.KERG_FILES[2025])
    s = T.erststimme_summary(2025).set_index("party")
    assert s.loc["Insgesamt", "wk_won"] == 299
    assert s.loc["CDU", "wk_won"] == 143
    # SPD candidates run ahead of their list, FDP candidates behind
    assert s.loc["SPD", "mean_gap_pp"] > 2 > 0 > s.loc["FDP", "mean_gap_pp"]
    assert 0 < s.loc["Insgesamt", "share_wins_not_zweit_first"] < 0.3
    assert s.loc["CDU", "corr_erst_zweit"] > 0.9
