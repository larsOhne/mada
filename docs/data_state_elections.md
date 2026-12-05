# State elections (Landtagswahlen), state governments and the Bundesrat

Data for extending mada from the Bundestag to the 16 Landtage, the Bundesrat and alternative
second chambers. Status: 2026-12-05.

| What | Where | Tracked |
|---|---|---|
| State-level results, latest + previous Landtagswahl per Land (+ annulled Berlin 2021) | `data/reference/landtag_results.csv` | yes |
| One row per election: turnout, seats, threshold, system, next election | `data/reference/landtag_elections.csv` | yes |
| Current governments + Bundesrat votes (Art. 51(2) GG) | `data/reference/state_governments.csv` | yes |
| Cabinets since 2013 (Bundesrat majorities over time) | `data/reference/state_governments_history.csv` | yes |
| Municipality / Landtagswahlkreis / polling-district data | `data/raw/states/` via `python scripts/fetch_state_data.py` (~135 MB) | no |

Loader: `mada.states` (`load_landtag_results`, `load_landtag_elections`, `load_state_governments`,
`load_state_governments_history`, `bundesrat_votes`, `bundesrat_coalition_votes`). Tests: `tests/test_states.py`.

## 1. State-level results (`landtag_*.csv`)

**Sources.** Party votes and seats were parsed from the German Wikipedia result tables (templates
`Wahl Listen Zwei/Drei` or the rendered result wikitable) of each election article; those tables cite the
official final results (Landeswahlleiter / statistical offices). `source_url` names the article per row.
**Verification:** for 31 of the 33 elections the main-vote party totals were summed from the GERDA
Landtagswahlkreis file (built from the official Landeswahlleiter files) and agree **exactly** with the parsed
numbers, for the total valid votes and for every major party (CDU/CSU, SPD, Grüne, FDP, Linke, AfD, BSW, FW,
SSW, BIW). The two 2026 elections not yet in GERDA were checked directly against official sources:
Berlin 2026 against the Landeswahlleiter's polling-district workbook (`DL_BE_AGHBVV2026.xlsx`, sums
identical; constituency winners 28 Linke / 26 CDU / 13 AfD / 10 Grüne / 1 SPD identical) and
Mecklenburg-Vorpommern 2026 against the official results page `wahlen.mvnet.de/.../l_99.html` (all party
votes identical). Sachsen-Anhalt 2026 seats were additionally checked against the official
`Sitzverteilung_LT_2026.csv`. For these 2026 rows `source_url` is the official page.

Election dates were checked against wahlrecht.de/termine.htm. No snap elections occurred; the 2026
elections were BW 8 Mar, RP 22 Mar, ST 6 Sep, BE and MV 20 Sep.

**Format.** Tidy CSV with `#` header lines (the loader skips them; do not use `comment='#'`, a party name
contains `#`). Columns: `land_id, land, election_date, election_year, party, vote_type, votes, pct, seats,
direct_seats, source_url`. `pct` = votes / sum of valid votes of that `vote_type` × 100 (recomputed, 2 d.p.).
Party names follow mada's short names (`Grüne`, `Linke`, `FW`, `PdH`, `Die PARTEI`, …; `Einzelbewerber`
aggregates independents, first votes only). `seats` and `direct_seats` are only filled on the seat-relevant
row (`main_vote_type` in `landtag_elections.csv`).

| vote_type | meaning | Länder |
|---|---|---|
| `second` | Zweit-/Landes-/Listenstimme (seat-relevant) | most |
| `first` | Erst-/Wahlkreis-/Direktstimme | two-vote Länder |
| `single` | one vote only | SL 2017/2022, BW 2021 |
| `total` | Gesamtstimmen = Erst + Zweit (seat-relevant) | BY |
| `list_5votes` / `wk_5votes` | sum of all 5 Landesliste / Wahlkreis votes | HH (both), HB (`list_5votes` = Bremen + Bremerhaven) |
| `list_bremen` / `list_bremerhaven` | Bremen's two electoral areas, own seats and threshold | HB |

`landtag_elections.csv`: `status` (latest / previous / annulled), `eligible_voters`, `voters`, `turnout_pct`,
`main_vote_type`, `valid_votes_main`, `valid_votes_first`, `total_seats`, `regular_seats`, `extra_seats`
(overhang + compensation), `constituency_seats`, `parties_with_seats`, `threshold`, `electoral_system`
(short), `next_election`, `source_url`, `official_url`, `verification`.

Headline of the 2026 elections (main vote, seats): BW Grüne 30.2 / CDU 29.7 / AfD 18.8 / SPD 5.5 %
(56/56/35/10 of 157; FDP out); RP CDU 31.0 / SPD 25.9 / AfD 19.5 / Grüne 7.9 % (39/32/24/10 of 105);
ST AfD 43.8 / CDU 17.2 % (AfD 39 of 83, majority 42; CDU 15, SPD 8, Grüne 8, Linke 8, BSW 5);
MV AfD 38.2 / SPD 35.5 % (32/29 of 71; Linke 5, Grüne 5; CDU 4.9 % and BSW 4.8 % out);
BE Linke 25.7 / CDU 18.8 / AfD 16.3 / Grüne 14.3 / SPD 12.1 % (45/33/29/25/21 of 153).

## 2. Municipality- and constituency-level data (`scripts/fetch_state_data.py`)

### GERDA – German Election Database (best single source)
Heddesheimer, Hilbig, Sichart & Wiedemann (2025), *Scientific Data* 12:618,
doi:10.1038/s41597-025-04811-5; github.com/awiedem/german_election_data, www.german-elections.com;
R package `gerda` (CRAN), Python package `gerda` (PyPI). Large files are in **Git LFS**: download from
`media.githubusercontent.com/media/awiedem/german_election_data/main/data/...` (raw.githubusercontent.com
returns only the LFS pointer; github.com itself was blocked in this environment, the media host works).
No registration.

**Licence:** CC BY 4.0 applies only to GERDA's *federal* datasets. For the state-election files "the terms
of the original providers apply" (state statistical offices; mostly Datenlizenz Deutschland – Namensnennung
2.0 or similar). Cite GERDA and the Land offices; don't redistribute the raw files in the repo.

| File (`data/raw/states/gerda/`) | Content |
|---|---|
| `ltw_wkr_unharm_long.csv` (20 MB) | Landtagswahlkreis level, long: `state, state_abbr, election_year, election_date, wkr_nr, wkr_name, stimme ∈ {erststimme, zweitstimme, einzelstimme}, eligible_voters, number_voters, valid_votes, invalid_votes, flag_wkr_boundaries_recomputed, flag_wkr_changed_since_prev, turnout, party, votes, vote_share` |
| `ltw_wkr_unharm.csv` (7.5 MB) | same, wide (one column per party, 460 columns) |
| `state_unharm.csv` (90 MB) | municipality level (AGS, original boundaries), wide; party columns are **shares of valid votes** (multiply by `valid_votes`), `other` = residual, `cdu_csu` = derived (do not add), flags `flag_postal_allocated`, `flag_pooled`, … ; 153k rows, 1946–2026 |
| `state_harm_25.csv` (`--harmonized`) | municipality results on 2025 boundaries, 1990–2026 |
| `metadata/*.csv` | column roles (`column_schema`), election coverage (`election_completeness`), known source problems (`source_limitations`), postal-vote allocation rules, party columns per election |

Notes: Bayern rows are Gesamtstimmen (Erst+Zweit summed, as in seat allocation); Hamburg/Bremen are
5-vote sums; Bremen has 2 rows per election (Bremen, Bremerhaven). Pooled postal votes (Amt/Kreis/Wahlkreis
level, mainly in the East) are allocated to municipalities by GERDA (`flag_postal_allocated`) – municipal
counts there are partly modelled; Wahlkreis-level files are not affected. RP 2026: 58 small Gemeinden counted
inside a neighbour (`flag_pooled`). Use `state` as a 2-digit string.

### Official open data (added where machine-readable files were found)
| File (`data/raw/states/`) | Content / format |
|---|---|
| `bw/ltw26-ergebnisse.csv` | BW 2026, Wahlkreis + Gemeinde (+ Bezirk) rows; `;`, columns A/A1–A3 (electorate), B (voters), C/D Erststimmen (D1… = parties), E/F Zweitstimmen; party codes in `ltw26-Datensatzbeschreibung.pdf`; `ltw26-gewaehlte.csv` elected members |
| `rp/LW_2026_Wahlkreise.xlsx`, `rp/LW_2026_VG_VfG_KS.xlsx`, `rp/LW_2026_Stimmbezirke.csv` | RP 2026 by Wahlkreis, Verbandsgemeinde, polling district (CSV: latin-1, title row first) |
| `rp/LW2021_Endgueltiges_Ergebnis.xlsx` | RP 2021, all levels (older years 2001–2016 linked on wahlen.rlp.de) |
| `st/Ergebnisse_Land_RKR_WKR_LT_2026.csv`, `st/Ergebnisse_Gemeinden_LT_2026.csv`, `st/Sitzverteilung_LT_2026.csv` | ST 2026; UTF-8, `;`, columns `A.Wahlberechtigte, B.Wähler, E/F.(Un)Gültige Zweitstimmen, F01.CDU, …` (D* = Erststimmen); `DSB_LT_2026.pdf` = record description |
| `be/DL_BE_AGHBVV2026.xlsx`, `be/DL_BE_AGHBVV2023.xlsx` | Berlin Abgeordnetenhaus (sheets `AGH_W1` Erst-, `AGH_W2` Zweitstimmen) + BVV, per Wahlbezirk incl. Briefwahlbezirke, with AGH-Wahlkreis and Bundestagswahlkreis keys |
| `nw/LW22_Ergebnisse_frueherer_Wahlen.csv` | NRW: earlier LTW/BTW/EW/KW results recomputed on the 2022 Landtagswahlkreise (for linking years) |
| `destatis/02-bundeslaender.xlsx` | population per Land 31.12.2024 (Bundesrat votes) |

Checked but not added: Mecklenburg-Vorpommern 2026 has only HTML/PDF result pages (no file found; MV 2026
is also not in GERDA yet → **no constituency-level MV 2026 data**); Thüringen's `wahlen.thueringen.de`
data files returned error stubs; Bayern/Brandenburg/Sachsen portals did not expose a stable direct file URL
in the time available – GERDA covers them. Further candidates for later: wahlen.sachsen.de, statistik-nord.de
(SH/HH), wahlen.bayern.de (Landesamt PDF/CSV), wahlergebnisse.brandenburg.de (votemanager "Open Data").

### Coverage (Landtagswahlen since 2000)
State-level reference = `landtag_results.csv`; GERDA Gemeinde = `state_unharm`; GERDA WK = `ltw_wkr_unharm*`.

| Land | reference (state level) | GERDA Gemeinde | GERDA Wahlkreis | official files fetched |
|---|---|---|---|---|
| 1 SH | 2017, 2022 | 2000, 05, 09, 12, 17, 22 | 2000, 05, 09, 17, 22 | – |
| 2 HH | 2020, 2025 | 2001, 04, 08, 11, 15, 20, 25 (1 row) | 2008–2025 (5) | – |
| 3 NI | 2017, 2022 | 2003, 08, 13, 17, 22 | 2003, 08, 13, 17, 22 | – |
| 4 HB | 2019, 2023 | 2003–2023 (2 rows: HB, BHV) | 2003–2023 (6) | – |
| 5 NW | 2017, 2022 | 2000, 05, 10, 12, 17, 22 | same | LWK-2022 recomputation |
| 6 HE | 2018, 2023 | 2003, 08, 09, 13, 18, 23 | 2009, 13, 18, 23 | – |
| 7 RP | 2021, 2026 | 2001–2026 (6) | 2001–2026 (6) | 2021, 2026 (WK, VG, Stimmbezirk) |
| 8 BW | 2021, 2026 | 2001–2026 (6) | 2001–2026 (6) | 2026 (WK, Gemeinde) |
| 9 BY | 2018, 2023 | 2003, 08, 13, 18, 23 | 2008, 13, 18, 23 | – |
| 10 SL | 2017, 2022 | 2004, 09, 12, 17, 22 | 2004–2022 (5) | – |
| 11 BE | 2021 (annulled), 2023, 2026 | 2001–2023 (1 row) | 2001–2023 (6) | 2023, 2026 (Wahlbezirk) |
| 12 BB | 2019, 2024 | 2004, 09, 14, 19, 24 | same | – |
| 13 MV | 2021, 2026 | 2002–2021 (5) | 2002–2021 (5) | **2026 missing** |
| 14 SN | 2019, 2024 | 2004, 09, 14, 19, 24 | same | – |
| 15 ST | 2021, 2026 | 2002–2026 (6) | 2002–2026 (6) | 2026 (WK, Gemeinde, seats) |
| 16 TH | 2019, 2024 | 2004, 09, 14, 19, 24 | same | – |

## 3. Governments and Bundesrat (`state_governments*.csv`)

Current governments from the Wikipedia cabinet articles (infobox "Beginn", "Koalition"), cross-checked with
the Wikipedia overview "Landesregierung (Deutschland)" and the Bundesrat's composition page (graphic,
"Stand 16.11.2026" = new MV government). Population: Destatis Gemeindeverzeichnis, Zensus-2022-based
population at 31.12.2024. Bundesrat votes recomputed with `bundesrat_votes()` reproduce the official 69.

The history table (78 rows) lists every cabinet in office since 2013-01-01, with mid-term coalition changes
split out (BB: Grüne left 2024-11-22, BSW coalition ended 2026-01-06, SPD minority until 2026-03-18;
TH: BSW ministers' split-off "Thüringen gerecht" (TG) from 2026-09-06; TH 2020 Kemmerich interlude).
Its year-end Bundesrat aggregates match the Wikipedia "Sitzverteilung nach Regierungsbündnissen" table for
2015–2025 (2013 differs only because Hessen's CDU–Grüne government started 18 Jan 2014). Vote counts per
Land have not changed since 2013 (the same 6/5/4/3 allocation; checked against populations), so current
`bundesrat_votes` can be used for the history.

### Bundesrat arithmetic, 5 Dec 2026 (69 votes; majority 35; two-thirds 46)
Governments: SH CDU+Grüne (4) · HH SPD+Grüne (3) · NI SPD+Grüne (6) · HB SPD+Grüne+Linke (3) ·
NW CDU+Grüne (6) · HE CDU+SPD (5) · RP CDU+SPD (4) · BW Grüne+CDU (6) · BY CSU+FW (6) · SL SPD (3) ·
BE CDU+SPD (4, caretaker) · BB SPD+CDU (4) · MV SPD+Linke+Grüne (3) · SN CDU+SPD minority (4) ·
ST CDU+SPD+FDP (4, caretaker) · TH CDU+SPD+TG minority (4).

Votes of Länder governed **only** by the listed parties (`bundesrat_coalition_votes(..., mode="only")`):

| Camp | votes | ≥ 35? | ≥ 46? |
|---|---|---|---|
| Union + SPD (federal coalition) | 24 (HE, RP, BE, BB, SN, SL) | no | no |
| Union + SPD + FDP | 28 | no | no |
| Union + SPD + FW | 30 | no | no |
| Union + Grüne | 16 | no | no |
| SPD + Grüne + Linke | 18 | no | no |
| Union + SPD + Grüne | 49 | **yes** | **yes** |
| Union + SPD + Grüne + Linke | 55 | yes | yes |
| Union + SPD + Grüne + FDP + FW | 59 | yes | yes |
| all except TG | 65 | yes | yes |

The federal CDU/CSU–SPD coalition therefore needs Länder with Green participation (SH, NW, BW, HH, NI = 25
votes) for consent laws; Länder where the Greens co-govern hold 31 votes, the FW 6 (BY), TG 4, FDP 4 (ST),
Linke 6 (HB, MV). The AfD and BSW are in no state government (0 votes), despite AfD pluralities in ST and MV.
Two pending changes: Berlin (Linke strongest; red-red-green 91/153 or CDU–Grüne–SPD 79/153 possible) and
Sachsen-Anhalt (AfD 39/83, MP election announced for December; CDU refuses talks with the other parties) –
until successors are elected the caretaker CDU-led governments cast the votes.

## 4. Caveats
- **Two votes vs one vote.** SL and BW (until 2021) are one-vote systems (`single`); BW 2021's 50 extra
  seats went to the best losing constituency candidates. All others two votes; in BY seats follow the
  *sum* of both votes (`total`), so first-vote strength matters for seats.
- **Hamburg / Bremen 5-vote systems.** Votes are summed over 5 votes per voter (Hamburg: separate
  Landesliste and Wahlkreis ballots; seats from Landesliste votes). Shares are shares of votes, not of
  voters; `valid_votes` ≈ 5 × valid ballots. Bremen allocates seats separately in Bremen (72 seats in 2023,
  69 in 2019) and Bremerhaven (15), each with its own 5 % threshold – BIW's seats rest on Bremerhaven.
- **Overhang / compensation.** Many Landtage exceed their regular size (BW 157 vs 120, NW 195 vs 181, BY 203
  vs 180, BE 153 vs 130). Sachsen 2019 has 119 of 120 seats (AfD list too short).
  Threshold exemptions: SSW (SH), Sorbian/Wendish lists (BB), 1 constituency (BE, BB), 2 constituencies (SN;
  Linke 2024 entered with 4.5 % via two Leipzig seats); none in RP and MV. FW won one seat in Sachsen 2024
  through a constituency alone.
- **Berlin.** The 26 Sep 2021 election was annulled and fully repeated on 12 Feb 2023 (same constituencies
  and lists); the 2021 rows are kept with status `annulled` and dropped by the loader unless
  `include_annulled=True`.
- **Sachsen-Anhalt 2026** elected a smaller Landtag (83 regular seats, 41 constituencies; 2021: 87 regular,
  97 actual). Turnout/eligible definitions follow the official tables (Bayern 2018 eligible voters from GERDA
  sums = "Stimmberechtigte", consistent with the official 72.3 %).
- Small parties: names as printed; first-vote-only lists and independents have no `second` row.
  Hamburg 2025 Wahlkreis votes in the reference table are 6 short of the official total (independents
  rounding in the source table).
- **Not verified independently**: seat numbers other than ST 2026 and the GERDA-checked elections rely on
  Wikipedia (sums equal the official totals); the exact date BSW ministers in Thüringen moved to TG (taken as
  the party foundation, 2026-09-06); the electoral-system short descriptions are summaries – apportionment
  method and exemptions were checked in the Wikipedia articles for SH, NI, NW, HE, RP, BW, BY, SL, BB, MV, SN,
  ST, TH, HB (not HH, BE: from memory) and not against the Landeswahlgesetze; whether SH also exempts parties
  winning a constituency was not confirmed and is not stated.
