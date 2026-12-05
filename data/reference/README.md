# Reference tables (small, transcribed / derived; tracked in git)

Calibration and validation targets for second preferences. Each CSV has `#` header lines with
source, URL, question wording and caveats. See docs/research_second_preferences.md.

| File | What | Quality |
|---|---|---|
| `kas_waehlerpotenzial_btw2025_postelection.csv` | KAS Umfrage 1057 (post-election 2025): % of party X voters who could have imagined voting Y (multiple mentions) + "none" | representative, transcribed from figure (verified) |
| `kas_waehlerpotenzial_btw2025_nov2024.csv` | same question, Nov 2024 (no FDP/Linke rows) | representative |
| `partycheck_ptv_correlations_btw2025.csv` | correlations of PTV (−5..+5) between 9 parties, Party-Check VAA users | non-representative, exact |
| `partycheck_mean_ptv_by_intention_btw2025.csv` | mean PTV per party by vote intention | non-representative, read off chart ±0.15 |
| `bertelsmann_yougov_grossflows_2021_2025.csv` | gross voter flows 2021→2025 (YouGov n=12k) | estimate, partial |
| `infratest_net_flows_btw2025.csv` | infratest dimap net flows 2025 | net only |
| `rws_split_pct_{2017,2021,2025}.csv` | official Erst-×Zweitstimme split (% of Zweitstimme party), national, from Repräsentative Wahlstatistik | official, weak proxy for 2nd preference |
| `landtag_results.csv`, `landtag_elections.csv`, `state_governments.csv`, `state_governments_history.csv` | Landtagswahl results (latest + previous per Land, state level), current state governments + Bundesrat votes, cabinets since 2013 — see docs/data_state_elections.md | Wikipedia tables verified against GERDA/official files; governments from Wikipedia cabinet articles (Dec 2026) |
| `party_positions.csv` | Parteipositionen je Wahl (econ, galtan, pop; 0–10) aus CHES + Wahl-O-Mat, siehe docs/parteipositionen.md | Experten­urteil; Kleinparteien ±2 |
