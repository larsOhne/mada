# Parteipositionen (3-D-Politikraum)

Code: `src/mada/positions.py` · Skript: `scripts/build_party_positions.py` ·
Ergebnis: `data/reference/party_positions.csv` (Spalten `year, party, econ, galtan, pop, source`) ·
Abbildungen: `docs/figures/party_positions_{2013,2017,2021,2025}.png`.

```python
from mada.positions import party_positions, wahlomat_space
party_positions(2025)                 # Index = Partei, Spalten econ, galtan, pop (0–10)
party_positions(2025, recompute=True) # aus den Rohdaten neu berechnen
wahlomat_space(2025).fit              # Gegenprobe Wahl-O-Mat ↔ CHES
```

## Quellen
- **Chapel Hill Expert Survey (CHES)**, Trenddatei `1999-2024_CHES_dataset_meansV2.csv`
  (Deutschland = `country` 3; Wellen 2014, 2019, 2024). Die Datei `CHES_2024_final_v2.csv` enthält
  für Deutschland dieselben Werte wie die Welle 2024 der Trenddatei und wird nicht gesondert genutzt.
- **Wahl-O-Mat** (bpb) 2013, 2017, 2021, 2025: Antworten aller Parteien auf je 38 Thesen
  (stimme zu = +1, neutral = 0, stimme nicht zu = −1).

## Achsen (alle 0–10, hoch = rechts / autoritär / populistisch)
| Achse | Definition |
|---|---|
| `econ` | CHES `lrecon` (wirtschaftlich links–rechts) |
| `galtan` | CHES `galtan` (grün-alternativ-libertär – traditionell-autoritär-nationalistisch) |
| `pop` | Mittelwert der verfügbaren Komponenten: **Anti-EU** = (7 − `eu_position`)/6·10; **Anti-Elite** = Mittel aus `people_vs_elite` (2019, 2024) und `antielite_salience` (2014–2024; 2014 nur dieses Item); **Russlandnähe** = `eu_russia` (nur 2024; 10 = gegen harte EU-Russlandpolitik) |

Die dritte Achse ist die, auf der AfD und BSW zusammenfallen (2025: 8,5 bzw. 8,3), während sie auf
`econ` weit auseinanderliegen. Andere CHES-Skalen (Migration, Nationalismus, Klima …) korrelieren
in Deutschland stark mit `galtan` und bringen keine eigene Dimension.

## Zuordnung Wahljahr → CHES-Welle
Lineare Interpolation in der Zeit zwischen den umgebenden Wellen:

| Wahl | CHES |
|---|---|
| 2013 | 2014 |
| 2017 | 0,4 · 2014 + 0,6 · 2019 |
| 2021 | 0,6 · 2019 + 0,4 · 2024 |
| 2025 | 2024 |

Fehlt eine Partei in einer der beiden Wellen, wird die vorhandene genommen (FW 2021 → CHES 2024).
BSW erst ab 2025. Weil `eu_russia` nur 2024 erhoben wurde, enthält `pop` 2013/2017 keine
Russland-Komponente und 2021 nur anteilig (Gewicht 0,4); die Linke steigt dadurch 2025 deutlich (6,4).

## Kleine Parteien und „Sonstige"
- CHES-Werte werden für CDU, CSU, SPD, Grüne, FDP, AfD, Linke, BSW und FW genutzt.
- Piraten, Tierschutzpartei, Volt, dieBasis, ÖDP (und FW 2013/2017, die CHES erst 2024 erfasst)
  werden aus dem Wahl-O-Mat platziert: PCA (3 Komponenten) der Parteien×Thesen-Matrix aller
  teilnehmenden Parteien, dann orthogonale Procrustes-Rotation mit Skalierung und Verschiebung auf
  die CHES-Positionen der Parteien, die in beiden Quellen vorkommen („Anker"). CDU/CSU antworten im
  Wahl-O-Mat gemeinsam; Anker ist das 0,75/0,25-gewichtete Mittel von CDU und CSU. Piraten und NPD
  (CHES 2014/2019, wenige Experten) dienen nur als zusätzliche Anker; die Tierschutzpartei nicht,
  weil ihre CHES-Anti-Elite-Werte (10) unplausibel sind und den Fit verschlechtern.
- **Sonstige** = ungewichtetes Mittel der für das Jahr platzierten Kleinparteien (pragmatischer
  Default; 2025: 1,6 / 4,6 / 4,8).

## Gegenprobe Wahl-O-Mat ↔ CHES
Korrelation der Procrustes-Positionen mit CHES über die Anker (in-sample / leave-one-out):

| Wahl | Anker | erkl. Varianz (3 PC) | econ | galtan | pop | LOO-RMSE econ/galtan/pop |
|---|---|---|---|---|---|---|
| 2013 | 8 | 56 % | 0,92 / 0,84 | 0,88 / 0,75 | 0,85 / 0,59 | 1,7 / 1,8 / 2,5 |
| 2017 | 8 | 51 % | 0,95 / 0,91 | 0,91 / 0,83 | 0,95 / 0,78 | 1,3 / 1,7 / 2,0 |
| 2021 | 8 | 54 % | 0,91 / 0,83 | 0,92 / 0,86 | 0,92 / 0,09 | 1,5 / 1,4 / 2,4 |
| 2025 | 8 | 64 % | 0,96 / 0,83 | 0,89 / 0,44 | 0,84 / 0,79 | 1,5 / 2,8 / 1,7 |

Die Wirtschaftsachse wird vom Wahl-O-Mat gut reproduziert, GAL–TAN meist ordentlich; die dritte
Achse ist in den Thesen nur schwach abgebildet (im Wahl-O-Mat-Raum wird sie gestaucht: AfD 2025
7,1 statt 8,5, FW 2,9 statt 5,1). Die aus dem Wahl-O-Mat geschätzten Kleinparteien haben daher
eine Unsicherheit von etwa ±1,5–2,5 Skalenpunkten, auf `pop` eher am oberen Ende.

## Vorbehalte
- **Expertenurteile ≠ Wählerwahrnehmung.** CHES misst, wo Experten die Parteiführung verorten;
  Wähler nehmen Parteien teils anders wahr (z. B. BSW wirtschaftlich, FDP gesellschaftspolitisch).
  Für das Wählermodell sind die Positionen ein Startwert; Gewichte `W` und ggf. Verschiebungen
  sollten an Umfragedaten (CSES/GLES-Skalometer) kalibriert werden.
- **CDU/CSU im Wahl-O-Mat gemeinsam** — die Unterscheidung CDU vs. CSU stammt allein aus CHES.
- Wahl-O-Mat-Thesen werden pro Wahl neu ausgewählt und sind progressiv/regierungsbezogen formuliert;
  kleine progressive Parteien (Volt, Tierschutzpartei, Piraten, ÖDP) landen dadurch wirtschaftlich
  sehr weit links (≈ 1–1,5, nahe der Linken), was für Volt wohl zu weit links ist.
- FW 2013/2017 kommen aus dem Wahl-O-Mat und haben vermutlich einen zu niedrigen `pop`-Wert
  (≈ 2; CHES 2024: 5,1) — der Wahl-O-Mat-Raum unterschätzt die FW auf dieser Achse auch 2025.
- Die AfD 2013 (CHES 2014, Lucke-Phase) ist bereits als stark EU-skeptisch und TAN verortet.
- Die Zusammensetzung von `pop` ändert sich über die Wellen (Russland erst 2024, `people_vs_elite`
  erst ab 2019); Vergleiche über die Zeit auf dieser Achse sind daher nur grob.
- Interpolierte Positionen 2017/2021 sind eine Annahme (lineare Drift zwischen den Expertenwellen).
