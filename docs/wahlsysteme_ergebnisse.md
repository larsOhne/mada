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

## Kleinparteien und Rückkehr taktischer Wähler

![Kleinparteien je System und Rückkehrquote](figures/kleinparteien_rueckkehr.png)

### Vorgehen

- **Kleinparteien einzeln:** Ein zweites Modell (`data/reference/model_2025_klein.json`) führt alle Parteien ab 0,4 % einzeln: Volt, Tierschutzpartei und Die PARTEI zusätzlich zu FW und SSW. Nur noch der Rest ist als „Sonstige“ (0,7 %) zusammengefasst.
  - Positionen: Volt und Tierschutzpartei aus dem Wahl-O-Mat. Für Die PARTEI gibt es keinen Wahl-O-Mat-Eintrag, daher eine gesetzte Position (links-liberal, stark anti-establishment).
  - Die Sitzverteilung nach geltendem Recht wird weiterhin exakt reproduziert.
- **Rückkehr der taktischen Wähler:** Unter einer Hürde von 5 % wählen viele Anhänger kleiner Parteien taktisch etwas anderes. Als Maß für die aufrichtige Präferenz dient die Europawahl 2024, die keine Hürde hat:

  | Partei | BTW 2025 | EU 2024 |
  |---|---|---|
  | Volt | 0,72 % | 2,57 % |
  | Die PARTEI | 0,49 % | 1,95 % |
  | Tierschutzpartei | 0,97 % | 1,43 % |
  | FW | 1,55 % | 2,67 % |

  - Der Zielanteil wird geometrisch interpoliert: s(ρ) = s_BTW · (s_EU / s_BTW)^ρ. Dabei steht ρ = 0 für keine, ρ = ½ für halbe und ρ = 1 für volle Rückkehr auf EU-Niveau.
  - Im Modell wird dafür die Valenz der Partei angehoben. Woher die Stimmen kommen, ergibt sich aus dem Wählermodell, vor allem SPD, Linke, Grüne und AfD.
  - „Sonstige“ ist ausgenommen, weil deren EU-Anteil viele Listen enthält, die 2025 nicht angetreten sind.
- **Wann die Rückkehr gilt:** Die Rückkehr gilt nur, wo das Wahlsystem das Problem der verlorenen Stimme beseitigt oder senkt:

  | Systeme | Regel |
  |---|---|
  | ohne Hürde, NLD, Ersatzstimme, Rangfolgewahl, IRV, STV | volle Rückkehr |
  | Systeme mit 2–4 % Hürde | Rückkehr nur für Parteien, die mit der Rückkehr die Hürde schaffen (glaubwürdige Chance) |
  | geltendes Recht und Varianten, frühere Wahlrechte, Mehrheitswahl, Grabenwahl | keine Rückkehr |

- **Umfang:** 400 Ziehungen für ρ = 0, je 300 für ρ = ½ und ρ = 1. Die Tabellen liegen unter `data/reference/results/*_klein_r{0,05,1}.csv`.

### Ergebnisse

Mittlere Sitze aus Monte Carlo; SR = Wahrscheinlichkeit einer Mehrheit für Schwarz-Rot.

| System | ρ | Volt | Tierschutz | PARTEI | FW | BSW | FDP | SR |
|---|---|---|---|---|---|---|---|---|
| Ohne Hürde | 0 / ½ / 1 | 4 / 9 / 16 | 6 / 8 / 9 | 3 / 6 / 12 | 10 / 13 / 17 | 31 / 31 / 29 | 27 / 27 / 26 | 0 % |
| Reine Verhältniswahl (NLD) | 0 / ½ / 1 | 4 / 8 / 16 | 6 / 7 / 9 | 3 / 6 / 12 | 9 / 12 / 16 | 31 / 30 / 29 | 27 / 27 / 26 | 0 % |
| Hürde 2 % (DNK) | 0 / ½ / 1 | 0 / 0 / 18 | 0 | 0 | 0 / 9 / 17 | 33 / 32 / 31 | 29 / 28 / 27 | 0 % |
| Hürde 3 % | alle | 0 | 0 | 0 | 0 | 33 | 29 | 0 % |
| Ersatzstimme | 0 / ½ / 1 | 0 | 0 | 0 | 0 | 17 / 9 / 0 | 0 | 63 / 80 / 99 % |
| Rangfolgewahl | 0 / ½ / 1 | 0 | 0 | 0 | 0 | 34 / 34 / 35 | 2 | 28 / 24 / 16 % |
| Integrierte Stichwahl (AUS) | 0 / ½ / 1 | 0 | 0 | 0 | 0 / 2 / 5 | 0 | 0 | 100 % |
| STV (IRL) | alle | 0 | 0 | 0 | 0 | 1 | 0 | 100 % |

### Befunde

1. **Volt hat nur ohne Hürde oder mit 2 %-Hürde eine Chance.**
   - Ohne Hürde sind es 4 Sitze mit den Stimmen von 2025 und bis zu 16 bei voller Rückkehr.
   - Eine 2 %-Hürde schafft Volt nur bei voller Rückkehr (2,57 %). Bei 3 % reicht auch das nicht.
2. **Die PARTEI und die Tierschutzpartei** kommen auch auf EU-Niveau (1,95 % bzw. 1,43 %) über keine Hürde. Sitze erhalten sie nur in Systemen ganz ohne Hürde.
3. **Freie Wähler** sind die Kleinpartei mit den meisten Möglichkeiten:
   - Bei Hürde 2 % kommen sie schon mit halber Rückkehr hinein. In den Ziehungen ist das unsicher, im Mittel sind es 9 Sitze.
   - Mit spanischem Landeslisten-System erhalten sie 4 Sitze, weil sie in Bayern über 3 % liegen.
   - Mit integrierter Stichwahl gewinnen sie bis zu 5 Wahlkreise in Bayern.
4. **Ersatzstimme, Rangfolgewahl und STV** helfen Kleinparteien nicht zu Sitzen:
   - Bei Ersatzstimme und Rangfolgewahl bleibt die 5 %-Hürde, die Stimmen fließen nur effizienter weiter.
   - Bei STV mit Wahlkreisen von etwa 4 Sitzen ist die faktische Hürde rund 20 %.
   - Bei der Ersatzstimme kostet die Rückkehr das BSW Stimmen, die es zum Überspringen der Hürde braucht (4,98 % → 4,7 %). Schwarz-Rot wird dadurch sicherer (99 %).
5. **Koalitionen:** Mit Kleinparteien im Parlament (ohne Hürde, NLD, 2 % mit Rückkehr) reicht Schwarz-Rot nie. Auch die Deutschland-Koalition verliert ihre Mehrheit. Übrig bleiben Kenia oder Bündnisse mit vier Parteien.

### Einschränkungen dieses Teils

- **Europawahl als Obergrenze:** Bei Europawahlen schneiden Kleinparteien auch ohne Hürde besser ab, weil sie als Wahl zweiter Ordnung gelten und die Wahlbeteiligung niedriger ist. Volle Rückkehr ist deshalb eine Obergrenze, halbe Rückkehr ein plausibler Mittelwert.
- **Schwächere Wahlkreisanpassung:** Das Kleinparteien-Modell trifft die Wahlkreissieger schlechter als das Hauptmodell, mit einer schlechteren Erststimmen-Anpassung (SPD 36 statt 45 Direktmandate). Für Mehrheitswahl, Grabenwahl, Stichwahl und STV gelten deshalb die Zahlen des Hauptmodells weiter oben.
- **Feste Regel für Hürden:** Bei Systemen mit Hürde wird die Glaubwürdigkeitsregel einmal im Basisszenario angewendet und nicht je Ziehung. Taktische Rückwanderung kurz vor der Wahl, wenn eine Partei knapp unter der Hürde liegt, ist nicht modelliert.
