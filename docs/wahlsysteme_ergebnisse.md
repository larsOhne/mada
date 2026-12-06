# 22 Wahlsysteme für die Bundestagswahl 2025 – Ergebnisse

Video: [`docs/video/wahlsysteme_2025.mp4`](video/wahlsysteme_2025.mp4) (1080p, ca. 110 s).
Zahlen: `data/reference/results/*_2025.csv`.

## Methode

- **Wählermodell:** das kalibrierte Modell aus [`wählermodell.md`](wählermodell.md) (`data/reference/model_2025.json`), mit 500 Wählerziehungen je Wahlkreis.
- **Basisszenario:** reproduziert die amtlichen Zweitstimmen 2025 exakt.
- **Monte Carlo:** 400 Ziehungen mit Valenzschocks in Log-Odds. Die Schocks sind normalverteilt mit Standardabweichung 0,10 bundesweit, 0,05 je Land und 0,05 je Wahlkreis.
  - Jede Ziehung wird mit allen 22 Systemen ausgezählt.
  - Rechenzeit: 37 Minuten auf 4 Kernen.
- **Mehrheit:** mehr als die Hälfte der Sitze des jeweiligen Parlaments. Für Koalitionen werden CDU und CSU zusammengezählt.
- **Reproduzieren:**
  ```
  python scripts/run_systems.py --draws 400 --workers 4
  python scripts/make_video.py
  ```

## Sitze im Basisszenario

| System | Linke | BSW | SPD | Grüne | FDP | CDU/CSU | FW | AfD | Sonst. | Summe |
|---|---|---|---|---|---|---|---|---|---|---|
| Geltendes Recht | 64 | – | 120 | 85 | – | 208 | – | 152 | – | 630 |
| Hürde 4 % / 3 % / 2 % (DNK) | 58 | 33 | 108 | 76 | 29 | 188 | – | 137 | – | 630 |
| Ohne Hürde | 55 | 31 | 104 | 73 | 27 | 180 | 10 | 131 | 18 | 630 |
| Ersatzstimme | 79 | – | 115 | 82 | – | 206 | – | 147 | – | 630 |
| Rangfolgewahl (Liste) | 64 | 41 | 109 | 80 | – | 199 | – | 136 | – | 630 |
| Wahlrecht 2020 | 62 | – | 117 | 83 | – | 207 | – | 148 | – | 618 |
| Wahlrecht 2013/17 | 68 | – | 126 | 89 | – | 220 | – | 160 | – | 664 |
| Überhang ohne Ausgleich | 64 | – | 124 | 85 | – | 226 | – | 156 | – | 656 |
| Grabenwahl | 38 | – | 112 | 58 | – | 294 | – | 127 | – | 630 |
| Relative Mehrheitswahl (UK) | 4 | – | 49 | 14 | – | 185 | – | 47 | – | 299 |
| Integrierte Stichwahl (AUS) | 7 | – | 79 | 25 | – | 179 | – | 9 | – | 299 |
| Zwei Wahlgänge (FRA) | 5 | – | 101 | 23 | – | 160 | – | 10 | – | 299 |
| Mehrheitsbonus (GRC) | 53 | 30 | 98 | 69 | 26 | 228 | – | 125 | – | 630 |
| Verhältniswahl je Land (ESP) | 57 | 27 | 110 | 74 | 22 | 194 | 4 | 141 | – | 630 |
| Reine Verhältniswahl (NLD) | 55 | 31 | 104 | 73 | 27 | 181 | 9 | 132 | 18 | 630 |
| Übertragbare Einzelstimme (IRL) | 42 | 2 | 126 | 86 | – | 217 | – | 157 | – | 630 |

Nicht aufgeführt sind die Varianten, die im Basisszenario dieselben Sitze ergeben wie das geltende Recht. Abweichungen sind höchstens ein Sitz zwischen CDU und CSU.
- **Ohne Grundmandatsklausel:** greift 2025 nicht, weil die Linke ohnehin über 5 % liegt.
- **Gemeinsame Hürde CDU/CSU:** ebenfalls keine Wirkung im Basisszenario.
- **D'Hondt, Hare-Niemeyer:** nur ein Sitz zwischen CDU und CSU verschoben.

SSW: 1 Sitz in allen Verhältnis- und Mischsystemen außer NLD und IRL. In den Mehrheitssystemen erhält er keinen Sitz.

## Wahrscheinlichkeit einer absoluten Mehrheit (Monte Carlo, in %)

| System | Schwarz-Rot | Deutschland | Jamaika | Schwarz-Grün | Union+SPD+BSW | CDU/CSU allein |
|---|---|---|---|---|---|---|
| Geltendes Recht | 57 | 61 | 1 | 0 | 96 | 0 |
| Hürde 4 % | 5 | 82 | 0 | 0 | 98 | 0 |
| Hürde 3 % / 2 % | 0 | 95 | 0 | 0 | 98 | 0 |
| Ohne Hürde | 0 | 17 | 0 | 0 | 44 | 0 |
| Ersatzstimme | 44 | 48 | 0 | 0 | 88 | 0 |
| Rangfolgewahl | 9 | 11 | 0 | 0 | 99 | 0 |
| Wahlrecht 2020 | 61 | 65 | 1 | 0 | 97 | 0 |
| Wahlrecht 2013/17 | 58 | 62 | 1 | 0 | 96 | 0 |
| Überhang ohne Ausgleich | 87 | 90 | 2 | 1 | 99 | 0 |
| Grabenwahl | 100 | 100 | 96 | 96 | 100 | 12 |
| UK / AUS / FRA | 100 | 100 | 100 | 100 | 100 | 100 / 98 / 84 |
| Mehrheitsbonus (GRC) | 92 | 100 | 83 | 0 | 100 | 0 |
| Je Land (ESP) | 4 | 92 | 0 | 0 | 97 | 0 |
| Reine Verhältniswahl (NLD) | 0 | 21 | 0 | 0 | 50 | 0 |
| STV (IRL) | 98 | 98 | 21 | 21 | 99 | 0 |

Kenia hat in allen Systemen sicher eine Mehrheit. Ampel, Rot-Grün und Grün-Rot-Rot haben in keinem System eine realistische Chance. Rein rechnerisch hätte CDU/CSU + AfD fast überall eine Mehrheit; politisch ist das keine verfügbare Koalition.

## Kernaussagen

1. **Die Hürde entscheidet über Schwarz-Rot.**
   - Nach geltendem Recht ist die Mehrheit knapp: 57 %, weil BSW (4,98 %) und FDP an der Hürde scheitern.
   - Schon mit 4 % zieht das BSW ein, Schwarz-Rot verliert die Mehrheit und braucht einen dritten Partner. Möglich wären dann Deutschland-Koalition oder Kenia.
2. **Ersatzstimme ≈ Status quo, Rangfolgewahl ≠ Status quo.**
   - Bei der Ersatzstimme gehen die Stimmen gescheiterter Parteien vor allem an die Linke (+15 Sitze). Schwarz-Rot bleibt bei 44 %.
   - Bei der Rangfolgewahl wird schrittweise ausgeschieden. Das BSW kommt dann in 99 % der Ziehungen über 5 %, weil es Übertragungen von Kleinstparteien erhält, und Schwarz-Rot fällt auf 9 %.
3. **Frühere Wahlrechte** (2020, 2013/17) vergrößern den Bundestag auf 618–664 bzw. im Mittel 646–689 Sitze. An den Mehrheiten ändern sie kaum etwas.
4. **Mehrheitswahlsysteme** geben der Union allein eine Mehrheit.
   - Bei relativer Mehrheitswahl hat die Union 185 von 299 Sitzen.
   - Mit Stichwahl (AUS, FRA) bricht die AfD auf 9–10 Sitze ein, weil sie bei Übertragungen kaum Zweitpräferenzen erhält. Die SPD gewinnt dabei.
5. **Mehrheitsbonus (GRC) und Grabenwahl** begünstigen die stärkste Liste stark. Jamaika oder Schwarz-Grün werden dadurch mehrheitsfähig.
6. **STV in 4er-Wahlkreisen** wirkt wie eine hohe faktische Hürde von etwa 20 % je Wahlkreis. BSW und FDP fallen heraus, Schwarz-Rot hat eine sichere Mehrheit.

## Einschränkungen

- **Präferenzen fest auf 2025:** Die Präferenzen der Wählerinnen und Wähler sind auf 2025 kalibriert. Strategisches Verhalten ist in den Valenzen enthalten, so wie es *unter geltendem Recht* beobachtet wurde. Unter Systemen ohne Hürde dürften kleine Parteien deshalb unterschätzt sein, unter Mehrheitswahl dürfte taktisches Wählen unterschätzt sein. Eine Sensitivitätsanalyse mit Rückkehrquoten wäre der nächste Schritt.
- **Rangfolgen aus dem Modell:** Die Rangfolgen für IRV, STV, Stichwahl und Ersatzstimme folgen aus dem Plackett-Luce-Modell, das an die CSES-Zweitpräferenzen angepasst ist (RMSE 1,5 Pp.). Belastbare Daten zu Dritt- und Viertpräferenzen gibt es nicht.
- **Wahlkreiseinteilung:** Mehrheitssysteme mit 299 Sitzen verwenden die heutigen Wahlkreise. Den STV-Wahlkreisen liegt eine schematische Zusammenlegung zugrunde.
