# Zielgrößen für die Erststimme

Kalibrierungsziele für den Erststimmen-Teil des Wählermodells (siehe `model_design.md`, Abschnitt 2):
wer die Wahlkreise gewinnt, wie weit Erst- und Zweitstimme auseinanderliegen, wie stark der
Amtsinhaber-Effekt (auf Parteiebene) ist und wie die amtlichen Splitting-Tabellen aussehen.

Code: `src/mada/targets.py`; Erzeugung: `python scripts/build_constituency_targets.py`;
Tests: `tests/test_targets.py`.

## Quellen

| Jahr | Wahlkreisergebnis | Vorperiode (auf aktuellen Grenzen) | Splitting (RWS) |
|---|---|---|---|
| 2013 | `btw13_kerg.csv` (breit, ISO-8859-1; `mada.data.load_kerg`) | 2009 | `btw13_rws_tab2.csv` (nur Land × Geschlecht, Werte in 1000) |
| 2017 | `btw17_kerg2.csv` | 2013 | `btw17_rws_bst2-kombi.csv` |
| 2021 | `all_years/btw2021_kerg2.csv` (Original Sept. 2021, **vor** der Berliner Wiederholungswahl 2024) | 2017 | `btw21_rws_bst2-kombi.csv` |
| 2025 | `btw25_kerg2.csv` | 2021 | `btw25_rws_bst2-kombi.csv` |

Alle Dateien: Die Bundeswahlleiterin / Destatis, Datenlizenz dl-de/by-2-0, Download über
`scripts/fetch_data.py`. Die Vorperiode-Spalten (`VorpAnzahl` bzw. „Vorperiode“) sind von der
Bundeswahlleiterin auf die **jeweils aktuellen** Wahlkreisgrenzen umgerechnet worden; Jahre werden
darüber verknüpft, nie über die Wahlkreisnummer. (`btwkr25_umrechnung_btw21.csv` enthält dieselbe
Umrechnung 2021→2025 in ausführlicher Form; die kerg2-Vorperiode reicht für die Ziele hier.)

## Ausgaben

* `data/processed/constituency_{jahr}.csv` (git-ignoriert): eine Zeile je (Wahlkreis, Partei) mit
  `erst_votes/erst_pct`, `zweit_votes/zweit_pct`, `valid_erst`, `valid_zweit`, `eligible`, `voters`,
  `winner` (relative Mehrheit der Erststimmen), `seated` (2025: Sitz durch Zweitstimmen gedeckt),
  `zweit_first` (stärkste Partei nach Zweitstimmen im WK), `prev_*` (Vorwahl auf aktuellen Grenzen),
  `prev_winner_party` / `prev_winner` (Amtsinhaber-Proxy auf Parteiebene). Einzelbewerber als
  `EB:<Name>` (`group_type = "independent"`); fehlende Werte = nicht angetreten.
* `data/reference/targets/erst_summary_{jahr}.csv`: Kennzahlen je Partei (Definitionen unten).
* `data/reference/targets/split_{jahr}.csv`: RWS-Kreuztabelle Zweitstimme × Erststimme, Bund und
  16 Länder (`share_of_zweit` = % der Zweitstimmen-Wählenden einer Partei, deren Erststimme an
  `erst_party` ging, inkl. ungültig). Feinere Gliederungen (Geschlecht, Geburtsjahrgänge ab 2017)
  über `targets.split_table(jahr, by=("land", "sex", "age"))`.

## Definitionen (`erststimme_summary`)

* `wk_won` – gewonnene Wahlkreise (Erststimmen-Mehrheit, unabhängig von der Zweitstimmendeckung 2025).
* `wins_not_zweit_first` – Siege in Wahlkreisen, in denen die Partei nach Zweitstimmen *nicht* vorn lag;
  Zeile `Insgesamt`: Zahl der WK, in denen Erststimmensieger ≠ stärkste Zweitstimmenpartei.
* `mean_gap_pp` – Mittel über die WK mit Kandidat von (Erst-% − Zweit-%); `gap_pp_national` auf Bundesebene.
* `corr_erst_zweit` – Korrelation von Erst-% und Zweit-% der Partei über die WK mit Kandidat.
* `wk_prev_won`, `wk_retained`, `retention_rate` – WK, die die Partei bei der Vorwahl (auf heutigen
  Grenzen) gewann, und davon gehaltene.
* `rws_same_party_pct` – RWS: Anteil der Zweitstimmen-Wählenden, die auch die Erststimme derselben Partei gaben.

## Kennzahlen

Wahlkreissieger (299 WK je Wahl):

| Jahr | CDU | CSU | SPD | AfD | Grüne | Linke | Sieger ≠ stärkste Zweitstimmenpartei | WK von Vorwahl-Siegerpartei gehalten |
|---|---|---|---|---|---|---|---|---|
| 2013 | 191 | 45 | 58 | – | 1 | 4 | 25 (8,4 %) | 271 (90,6 %) |
| 2017 | 185 | 46 | 59 | 3 | 1 | 5 | 35 (11,7 %) | 279 (93,3 %) |
| 2021 | 98 | 45 | 121 | 16 | 16 | 3 | 51 (17,1 %) | 202 (67,6 %) |
| 2025 | 143 | 47 | 45 | 46 | 12 | 6 | 34 (11,4 %) | 206 (68,9 %) |

2025 erhielten 23 Wahlkreissieger keinen Sitz (fehlende Zweitstimmendeckung, Spalte `seated`).

Mittlere Differenz Erst-% − Zweit-% je WK (Prozentpunkte):

| Jahr | CDU | CSU | SPD | AfD | Grüne | Linke | FDP |
|---|---|---|---|---|---|---|---|
| 2013 | +3,6 | +4,6 | +3,7 | −1,0 | −1,2 | −0,3 | −2,4 |
| 2017 | +4,1 | +5,4 | +4,1 | −0,7 | −0,9 | −0,6 | −3,7 |
| 2021 | +4,3 | +5,2 | +0,7 | −0,1 | −0,9 | +0,1 | −2,7 |
| 2025 | +3,4 | +4,0 | +3,8 | −0,0 | −0,6 | −0,8 | −1,0 |

Splitting laut RWS (national, % der Zweitstimmen-Wählenden der Partei):

| Jahr | FDP→FDP | FDP→CDU/CSU | Grüne→Grüne | Grüne→SPD | Linke→Linke | Linke→SPD | CDU→CDU | SPD→SPD | AfD→AfD | Splitting gesamt¹ |
|---|---|---|---|---|---|---|---|---|---|---|
| 2013 | 27,4 | 63,1 | 51,4 | 34,4 | 69,2 | 15,7 | 89,8 | 84,1 | – | 20,6 % |
| 2017 | 43,6 | 39,9 | 51,7 | 26,1 | 66,5 | 15,8 | 85,2 | 82,4 | 78,5 | 25,8 % |
| 2021 | 55,3 | 25,6 | 69,3 | 17,0 | 63,8 | 14,5 | 88,7 | 78,0 | 83,7 | 23,5 % |
| 2025 | 49,8 | 36,0 | 70,4 | 17,4 | 60,7 | 18,7 | 89,7 | 82,8 | 89,9 | 18,6 % |

¹ Anteil der Zweitstimmen-Wählenden der einzeln ausgewiesenen Parteien (ohne Sonstige/ungültig;
2013 ohne AfD, die dort unter Sonstige steht), deren Erststimme nicht an dieselbe Partei ging.

Muster für die Modellierung: Wähler kleiner Parteien (FDP, Grüne, Linke) geben die Erststimme oft
einem aussichtsreichen Kandidaten der Nachbarpartei (FDP→Union, Grüne/Linke→SPD) – der
Viabilitätsterm γ muss das erzeugen. 2013 (FDP-„Leihstimmen“-Wahl) ist der Extremfall. Die
Großparteien liegen bei der Erststimme um 3–5 Punkte über ihrem Zweitstimmenergebnis; die AfD hat
praktisch keinen Erststimmenbonus mehr. Erst- und Zweit-% korrelieren über die WK mit r ≈ 0,9–1,0
(FDP ≈ 0,7–0,85) – Kandidateneffekte sind also klein gegenüber der Parteistärke im WK.

Der Abgleich mit `data/reference/rws_split_pct_{2017,2021,2025}.csv` ergibt Abweichungen ≤ 0,05 pp
(nur Rundung).

## Vorbehalte

* **RWS ist eine Stichprobe** (ca. 2–3 % der Urnen- und Briefwahlbezirke, hochgerechnet). Kleine
  Zellen, v. a. auf Länderebene und nach Alter, sind unsicher; 2013 sind einzelne Zellen
  unterdrückt (`.`/`X` → NA, z. B. NPD national). 2017 wurde der Bund separat hochgerechnet;
  Länderwerte summieren sich nicht exakt zum Bund. Die RWS-Summen weichen leicht vom amtlichen
  Ergebnis ab.
* **Grenzänderungen**: Wahlkreise werden vor fast jeder Wahl neu zugeschnitten (2017: Thüringen
  −1, Bayern +1; 2025: Sachsen-Anhalt −1, Bayern +1; dazu Zuschnittsänderungen ohne Zahländerung). `prev_*` sind daher
  Umrechnungen der Bundeswahlleiterin, kein tatsächliches Ergebnis in genau diesem Gebiet; der
  „Amtsinhaber“ ist nur die Partei mit den meisten Erststimmen im umgerechneten Gebiet, nicht die
  Person (Kandidatenwechsel sind unbekannt).
* **CDU und CSU treten nie im selben Wahlkreis/Land an** (CSU nur in Bayern). In den
  Splitting-Tabellen sind die CDU×CSU-Zellen leer (= 0); für nationale Kennzahlen ggf. als Union
  zusammenfassen. `n_wk_contested` ist für die CDU 252–254, für die CSU 45–47.
* 2021: Originalergebnis vom September 2021, da sich die RWS darauf bezieht; die Berliner
  Wiederholungswahl (Februar 2024) ist nicht enthalten.
* 2013: Die breite kerg-Datei weist Einzelbewerber nicht getrennt aus (in `Übrige`,
  `group_type = "other"`); die RWS 2013 hat keine Altersgliederung, AfD/Piraten/NPD nur als
  „dar.“-Positionen unter Sonstige.
* „dar. X“-Zeilen und -Spalten sind Teilmengen von Sonstige und dürfen nicht zusätzlich summiert werden.
