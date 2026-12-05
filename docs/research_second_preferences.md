# Research: how voters of party X rank the other parties

We need conditional preference data — for each party's voters, how they rate/rank the
others — to calibrate the non-first-choice part of the preference model (needed for backup
votes, ranked ballots, threshold desertion).

## Primary source: CSES (free, no login, all four elections)
The German CSES component is fielded within the GLES post-election study (same respondents).
Every respondent rates 7–8 parties on a 0–10 like/dislike scale and reports their list vote.
`python scripts/fetch_data.py --survey` downloads it into `data/raw/survey/`.

| Election | Module / file | Filter | N | List vote | Like/dislike (0–10; ≥96 missing) | Party letters |
|---|---|---|---|---|---|---|
| 2013 | CSES 4 `cses4.csv` | D1004 = DEU_2013 | 1,889 | D3006_LH_PL | D3011_A–H | A CDU, B SPD, C Linke, D Grüne, E CSU, F FDP, G AfD, H Piraten |
| 2017 | CSES 5 `cses5.csv` | E1004 = DEU_2017 | 2,032 | E3013_LH_PL | E3017_A–G | A CDU, B SPD, C AfD, D FDP, E Linke, F Grüne, G CSU |
| 2021 | CSES 5 `cses5.csv` | E1004 = DEU_2021 | 3,152 | E3013_LH_PL | E3017_A–G | A SPD, B CDU, C Grüne, D FDP, E AfD, F CSU, G Linke |
| 2025 | CSES 6 AR3 `M6AR3_V6.csv` | F1004 = DEU_2025 | 6,796 | F3011_LH_PL | F3018_A–H | A CDU, B AfD, C SPD, D Grüne, E Linke, F CSU, G BSW, H FDP |

Constituency vote in `*_LH_DC` (→ split-ticket). Weights: polity weights `F1103_1..3`
(sample/demographic/political) in CSES 6, analogous in earlier modules. Module 6 values are
labelled strings (`"276001. DEU - …"`): take the leading number. Vote codes: CDU and CSU share
one code; ratings are separate (we use max(CDU, CSU) as the Union rating).
Licence: free use, citation required.

Note: even with the political weight the sample over-represents Grüne/Linke and under-represents
AfD voters. Since we condition on vote choice and reweight to official results, this matters
less, but within-party selection bias (more engaged voters) remains.

### First results, 2025 (de facto unweighted — F1103_3 is constant 1 in this release; see correction below)
Second choice = highest-rated other party (ties split equally), % of each party's voters:

| voted ↓ / 2nd → | Linke | BSW | SPD | Grüne | FDP | CDU/CSU | AfD |
|---|---|---|---|---|---|---|---|
| Linke | – | 13 | 28 | 49 | 2 | 7 | 1 |
| BSW | 42 | – | 14 | 3 | 6 | 18 | 17 |
| SPD | 16 | 2 | – | 46 | 3 | 32 | 1 |
| Grüne | 30 | 1 | 55 | – | 2 | 13 | 0 |
| FDP | 3 | 3 | 7 | 5 | – | 72 | 11 |
| CDU/CSU | 5 | 4 | 30 | 14 | 38 | – | 9 |
| AfD | 8 | 38 | 4 | 1 | 15 | 33 | – |

Mean like/dislike (0–10) by vote:

| voted ↓ / rating of → | Linke | BSW | SPD | Grüne | FDP | CDU/CSU | AfD |
|---|---|---|---|---|---|---|---|
| Linke | 8.5 | 2.8 | 5.8 | 5.8 | 1.9 | 3.2 | 0.5 |
| BSW | 5.4 | 8.3 | 4.1 | 2.1 | 2.9 | 4.3 | 3.1 |
| SPD | 4.4 | 1.8 | 7.9 | 6.0 | 2.3 | 5.5 | 0.4 |
| Grüne | 5.2 | 1.1 | 6.6 | 8.7 | 2.0 | 4.1 | 0.1 |
| FDP | 1.7 | 1.9 | 3.8 | 2.6 | 7.9 | 7.1 | 2.6 |
| CDU/CSU | 2.0 | 1.5 | 4.7 | 3.3 | 5.0 | 8.3 | 1.6 |
| AfD | 2.2 | 4.5 | 1.9 | 0.4 | 3.4 | 4.3 | 8.6 |

Observations relevant to reform simulation:
- **BSW voters** (the 4.98 % party) split their second choice Linke 42 / CDU/CSU 18 / AfD 17 / SPD 14 —
  a backup vote would distribute them across both camps.
- **FDP voters** go overwhelmingly to the Union (72 %), AfD 11 %.
- **CDU/CSU voters** rank FDP (38) and SPD (30) far above AfD (9) — whereas Wahl-O-Mat issue
  agreement puts AfD closest to CDU/CSU (68 %). Issue distance alone mispredicts rankings →
  affective / non-spatial components needed.
- Ratings are asymmetric (AfD voters like CDU 4.3; CDU voters like AfD 1.6).

### Dimensionality of individual ratings (2025, 7 parties)
PCA of respondent like/dislike vectors: cumulative variance 40 / 64 / 78 / 85 % for 1–4 components.
Two dimensions are not enough; three capture most structure. Cf. CHES: econ L-R and GAL-TAN nearly
collapse all issue scales, except EU / Russia (where AfD and BSW align) — a candidate third axis,
together with populism / anti-establishment (CHES `people_vs_elite`).

## Published aggregate tables (in `data/reference/`)
1. **KAS "Wahlmotive bei der Bundestagswahl 2025"** (Dec 2025, Umfrage 1057, Abb. 16) —
   [PDF](https://www.kas.de/documents/d/guest/wahlmotive-bei-der-bundestagswahl-2025).
   "Could you have imagined voting for another party? Which?" (multiple mentions), 7×7 + "none".
   Best representative "consideration set | vote" target. Examples: FDP→Union 46, FDP→BSW 18,
   Grüne→SPD 39, Linke→Grüne 45, BSW→Linke 24, BSW→AfD 19, AfD→none 59, Union→none 53.
   Note: differs from the CSES "top-rated other party" because it measures a consideration *set*
   (e.g. FDP→BSW 18 % here vs 3 % top-rated in CSES) — both are useful, as different moments.
2. **Party-Check PTV data** (Thomeczek, [regierungsforschung.de](https://regierungsforschung.de/ueberlappende-potenziale-und-zweitpraeferenzen-bei-der-bundestagswahl-2025/), Feb 2025):
   PTV correlations (9 parties) and mean PTV by intention; ~27k VAA users, non-representative → relative structure only.
3. **Bertelsmann/YouGov gross flows 2021→2025** ([Einwurf 01/2026](https://www.bertelsmann-stiftung.de/fileadmin/files/BSt/Publikationen/GrauePublikationen/EINWURF_01_2026_Waehlerwanderung.pdf)) —
   proximity / volatility check. **Infratest dimap net flows 2025** ([tagesschau](https://www.tagesschau.de/wahl/archiv/2025-02-23-BT-DE/analyse-wanderung.shtml)) — net only.
4. **Repräsentative Wahlstatistik** Erst × Zweitstimme tables 2013–2025 (official, by Land/sex/age; raw files via
   `fetch_data.py`, national % in `rws_split_pct_*.csv`). Only official series for all four elections, but
   Erststimme is driven by candidate viability → weak proxy; best as a target for the Erststimme model.
5. Exit-poll coalition preferences (Infratest 2025: Union voters' preferred partner SPD 39, FDP 27,
   Grüne 11, AfD 9) and Wahl-O-Mat party agreement → priors only.

Not found: forsa/Mehr Demokratie Ersatzstimme poll tables, YouGov second-preference crosstabs, a
party×party alternatives matrix for 2021 (for 2021 use CSES).

## Secondary sources (need a GESIS account, manual download, academic use)
- **GLES** post-election cross-sections ZA5701 (2013), ZA6801 (2017), ZA7701 (2021), ZA10100 (2025);
  Rolling Cross-Section (e.g. ZA10101 for 2025). Party Skalometer −5..+5 for more parties (≈11 in 2025:
  q17b–m; vote q114b). No explicit second-preference question found. Campaign dynamics via RCS/Panel.
- **European Election Study** 2014 (ZA5160), 2019 (ZA7581), 2024 (ZA8868): 0–10 propensity-to-vote
  per German party, ~1,000 German respondents, BSW included in 2024.
- **Politbarometer** monthly Skalometer + vote intention (GESIS cumulations) — between-election dynamics.
- ESS / SOEP: no cross-party ratings → not usable. ALLBUS: occasional Skalometer, small, low priority.
- Approval-voting field experiments at the 2008 Hessen and 2009 Bundestag elections (Alós-Ferrer & Granić,
  SCW 2012) — no public replication data found.

## Modelling implications
1. Calibrate structural parameters on CSES rating vectors for 2013/2017/2021/2025, not just
   aggregates: fit so that the simulated "second choice | vote" matrix and mean ratings match.
   Hold out KAS 2025 consideration sets (e.g. share with utility gap below a cutoff) and
   Bertelsmann flows as validation targets; RWS split tables as targets for the Erststimme layer.
2. Utility = valence + spatial distance (3 dims: econ, GAL-TAN, EU/populism) + low-rank
   voter-level affective factors (e.g. AfD rejection) — the factors are identified by these ratings.
3. Like/dislike → utility: treat ratings as noisy, ordinal measures of utility (ordered-probit link
   or rank-based likelihood), since scale use differs between respondents.

## Aufbereitete Zielgrößen (CSES)

Erzeugt mit `python scripts/build_survey_targets.py` (Loader: `mada.survey.load_cses`;
Rohdaten via `python scripts/fetch_data.py --survey` nach `data/raw/survey/`). Ausgabe in
`data/reference/targets/cses_{jahr}_second_choice.csv`, `…_mean_ratings.csv`,
`…_rating_corr.csv`, `…_n.csv`; Befragtendatei `data/processed/cses_de.parquet` (bzw. `.csv`).

Zweitpräferenz = am besten bewertete *andere* Partei (Skalometer 0–10, Gleichstände geteilt),
gewichteter Anteil in % je Zweitstimmen-Gruppe; n = ungewichtete Befragte der Gruppe.

| Jahr | gewählt ↓ / 2. → | Linke | BSW | SPD | Grüne | FDP | CDU/CSU | AfD | n |
|---|---|---|---|---|---|---|---|---|---|
| 2013 | Linke | – |  | 40 | 34 | 1 | 14 | 10 | 178 |
| 2013 | SPD | 19 |  | – | 42 | 3 | 33 | 4 | 436 |
| 2013 | Grüne | 15 |  | 50 | – | 1 | 31 | 2 | 133 |
| 2013 | FDP | 1 |  | 16 | 5 | – | 75 | 4 | 38 |
| 2013 | CDU/CSU | 6 |  | 44 | 16 | 27 | – | 7 | 579 |
| 2013 | AfD | 12 |  | 17 | 19 | 15 | 38 | – | 63 |
| 2017 | Linke | – |  | 42 | 34 | 9 | 10 | 5 | 188 |
| 2017 | SPD | 14 |  | – | 36 | 13 | 34 | 3 | 338 |
| 2017 | Grüne | 20 |  | 46 | – | 10 | 23 | 0 | 224 |
| 2017 | FDP | 7 |  | 13 | 14 | – | 63 | 3 | 200 |
| 2017 | CDU/CSU | 5 |  | 34 | 24 | 33 | – | 4 | 504 |
| 2017 | AfD | 19 |  | 20 | 6 | 28 | 27 | – | 162 |
| 2021 | Linke | – |  | 30 | 56 | 9 | 2 | 3 | 180 |
| 2021 | SPD | 11 |  | – | 47 | 12 | 26 | 3 | 785 |
| 2021 | Grüne | 24 |  | 53 | – | 11 | 12 | 1 | 540 |
| 2021 | FDP | 4 |  | 17 | 17 | – | 53 | 8 | 323 |
| 2021 | CDU/CSU | 1 |  | 31 | 16 | 49 | – | 3 | 589 |
| 2021 | AfD | 12 |  | 16 | 4 | 48 | 20 | – | 183 |
| 2025 | Linke | – | 11 | 30 | 47 | 3 | 7 | 2 | 715 |
| 2025 | BSW | 40 | – | 14 | 3 | 7 | 17 | 19 | 333 |
| 2025 | SPD | 15 | 2 | – | 44 | 3 | 34 | 1 | 966 |
| 2025 | Grüne | 29 | 0 | 55 | – | 2 | 13 | 0 | 1058 |
| 2025 | FDP | 4 | 5 | 7 | 5 | – | 67 | 12 | 268 |
| 2025 | CDU/CSU | 5 | 4 | 33 | 14 | 35 | – | 10 | 1749 |
| 2025 | AfD | 9 | 40 | 6 | 2 | 16 | 27 | – | 818 |

Hinweise und Einschränkungen:
- **Gewichtung:** Für keine der vier deutschen Studien gibt es ein politisches Gewicht (CSES-Variable
  konstant 1). Verwendet wird das demografische Gewicht (Design inkl. Ost-Oversampling, Alter,
  Geschlecht, Bildung, Gemeindegröße): `D1012_2` (2013), `E1012_2` (2017/2021), für 2025 `F1101_2`
  (in AR3 sind die Polity-Gewichte `F1103_*` alle 1), jeweils auf Mittelwert 1 normiert.
  Die „ersten Ergebnisse 2025“ oben (mit `F1103_3`) sind daher faktisch *ungewichtet*; mit
  Demografiegewicht verschieben sich Werte um bis zu ~5 Punkte (z. B. Union → FDP 37 → 35,
  → SPD 31 → 33; FDP → Union 71 → 67).
- **Union:** Die Wahlentscheidung kennt nur „CDU/CSU“; zugeordnet wird CSU in Bayern, sonst CDU
  (Land ist in allen vier Jahren bekannt). Die Union-Bewertung `rating_CDU/CSU` ist die
  CSU-Bewertung in Bayern und die CDU-Bewertung sonst (bisher: max(CDU, CSU); das ändert
  einzelne Zellen um 1–6 Punkte, v. a. AfD → Union 2025: 33 → 27).
- **Parteibuchstaben** je Studie aus Codebuch Teil 3 und den Partei-IDs `?5000_A–I` geprüft; die
  Tabelle oben ist korrekt. 2013 fehlen 29 % der AfD- und 20 % der Piraten-Bewertungen
  („kenne ich nicht“/„weiß nicht“), sonst < 5 %. Bewertungen ≥ 96 und Links-rechts-Codes ≥ 95 → fehlend.
- **Fallzahlen** teils klein (2013: FDP 38, AfD 63; 2017: AfD 162) → Standardfehler einzelner
  Zellen bis ~7 Punkte; bei der Kalibrierung nach n gewichten.
- **Stichprobe:** GLES-Nachwahl (2025 überwiegend online), Grüne/Linke über-, AfD
  unterrepräsentiert; Selektion engagierter Befragter innerhalb der Parteien bleibt.
  Wahlentscheidung ist Rückerinnerung. „Ost“ = Länder 12–16 (Berlin zählt zum Westen).
- Zusätzlich im Befragtendatensatz: Links-rechts-Selbsteinstufung `lr_self` und
  Parteieinstufungen `lr_<partei>` (0–10), Erststimme `vote_const`, Alter, Geschlecht, ISCED-Bildung.
