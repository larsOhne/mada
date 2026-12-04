# Data sources

`python scripts/fetch_data.py` downloads everything below into `data/raw/` (git-ignored).
All verified reachable without registration (Dec 2026).

## Official results — Bundeswahlleiterin
| File | Content |
|---|---|
| `bwl/btw25_kerg.csv`, `btw25_kerg2.csv` | 2025 results (wide / long) |
| `bwl/btw21w_kerg*.csv` | 2021 final, **after** the Feb 2024 Berlin partial repeat |
| `bwl/all_years/btw2021_kerg*.csv` | 2021 original (Feb 2022) — use these to validate the 736-seat allocation |
| `bwl/btw17_kerg*.csv`, `btw13_kerg.csv` | 2017, 2013 (no kerg2 for 2013) |
| `bwl/all_years/` | every election 1949–2025 (kerg) |
| `bwl/btwkr25_umrechnung_btw21.csv` | 2021 results on 2025 constituency boundaries |
| `bwl/btw{13,17,21,25}_strukturdaten.csv` | socio-demographic indicators per constituency |

### kerg2 (long format, 2017+)
UTF-8 BOM, `;`, decimal comma, 9 preamble lines (header on line 10). Columns:
`Wahlart;Wahltag;Gebietsart;Gebietsnummer;Gebietsname;UegGebietsart;UegGebietsnummer;Gruppenart;Gruppenname;Gruppenreihenfolge;Stimme;Anzahl;Prozent;VorpAnzahl;VorpProzent;DiffProzent;DiffProzentPkt;Bemerkung[;Gewählt]`
- Gebietsart ∈ {Bund (99), Land (01–16), Wahlkreis (001–299)} — zero-padded strings.
- Gruppenart ∈ {System-Gruppe (Wahlberechtigte, Wählende/Wähler, Ungültige, Gültige), Partei, Einzelbewerber/Wählergruppe (`EB:Name`)}.
- Stimme: 1 = Erststimme, 2 = Zweitstimme, empty for electorate/turnout rows.
- Vorp* = previous election **on current boundaries** (link years via Vorp/umrechnung, never by Wahlkreis number).
- 2025 only: `Gewählt` column (winner's party, `–` for the 23 unseated winners).

### kerg (wide format, all years)
3 header rows (party / Erst-Zweit / Endgültig-Vorperiode → 4 columns per party). Constituencies, Länder
and Bund mixed; Land rows have `gehört zu` = 99; Bund row is `Nr` 99 — don't key on `Nr` alone.
2013: ISO-8859-1, short party names. 2025: 6 plain preamble lines, `Gewählt` column.

### Year differences to normalise
- Encoding: 2013 kerg latin1, 2013/17 Strukturdaten cp1252, rest UTF-8 BOM.
- `Wähler` (2017) vs `Wählende` (2021+); `DIE LINKE` vs `Die Linke`; `GRÜNE`.
- New in 2025: BSW, WerteUnion, BÜNDNIS DEUTSCHLAND, MERA25. SSW contests 2021+. Volt, dieBasis 2021+.
- CSU only in Bayern, CDU everywhere else.

## Party positions
- **CHES** (Chapel Hill Expert Survey): `ches/CHES_2024_final_v2.csv` (Germany = country 3, includes BSW),
  `ches/1999-2024_CHES_dataset_meansV2.csv` (trend file). Key dims: `lrecon`, `galtan`, plus issue scales.
- **Wahl-O-Mat** (via `gockelhahn/qual-o-mat-data`): `wahlomat/{year}/{party,statement,opinion,answer}.json`.
  answer: 0 = agree, 1 = disagree, 2 = neutral. CDU/CSU combined. → PCA for party positions.

## Not accessible from this environment / need registration
- **GLES** (GESIS): survey microdata incl. party thermometers and vote recall — free account,
  academic licence; Cloudflare-blocked here. Would be the best source for second preferences.
- **CSES Module 5** (Germany 2021): free download after accepting terms (cses.org) — to check.
- **Manifesto Project**: free API key; host unreachable from this container.
- **Politbarometer**: only HTML poll tables (forschungsgruppe.de, wahlrecht.de); microdata via GESIS.
