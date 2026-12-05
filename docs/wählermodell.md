# Wählermodell

Code: `src/mada/electorate.py` (Kern), `src/mada/model.py` (Pipeline je Wahl),
`src/mada/simulate.py` (Szenarien), Kalibrierung: `python scripts/calibrate_model.py 2025`.

## Idee
Jede Wählerin bzw. jeder Wähler hat einen vollständigen Nutzenvektor über alle Parteien (und
Nichtwahl). Daraus lassen sich beliebige Stimmzettel ableiten – Erst-/Zweitstimme, Ersatzstimme,
Rangfolge, Zustimmung. Das Modell wird so kalibriert, dass es die amtlichen Ergebnisse
**exakt** reproduziert und die Präferenzstruktur (Zweitpräferenzen, Stimmensplitting) aus
Umfrage- und Wahlstatistik möglichst gut trifft.

## Nutzenfunktion (Zweitstimme)

    V_ij = α_wj  +  ξ_i' L' z_j  +  f_i' λ_j  +  τ·η_ij          U_ij = V_ij + ε_ij

| Term | Bedeutung | Quelle / Schätzung |
|---|---|---|
| α_wj | Stärke von Partei j im Wahlkreis w | exakt invertiert (Newton) aus den 299 Wahlkreisergebnissen |
| z_j | Parteiposition (Wirtschaft, GAL–TAN, Populismus/EU) | CHES + Wahl-O-Mat (`docs/parteipositionen.md`) |
| ξ_i ~ N(0, I), L | Idealpunkt; L skaliert/korreliert die Achsen | an CSES-Zweitpräferenzen geschätzt |
| f_i ~ N(0, I₂), λ_j | affektive Faktoren (z. B. „AfD-Ablehnung“) | an CSES geschätzt (Ridge-Penalty) |
| η_ij ~ N(0, 1), τ | individuelle, dauerhafte Parteivorlieben | an CSES geschätzt |
| ε_ij ~ Gumbel | Entscheidungsrauschen (Logit) | – |

CDU und CSU haben eigene Positionen, aber gemeinsame affektive Ladungen; sie stehen nie im
selben Wahlkreis zur Wahl. Nichtwahl ist Referenzoption (α = 0); ungültige Stimmen zählen als Nichtwahl.

**Geschlossene Formen:** Gegeben (ξ, f, η) sind Rangfolgen Plackett-Luce-verteilt. Zweitpräferenzen,
Ersatzstimmen-Übertragungen und Rangfolge-Auszählungen werden daher analytisch je Wählerziehung
berechnet – ohne Stimmzettel-Stichprobenrauschen.

## Erststimme

    V^E_ijw = V_ij + κ_j + δ·Amtsinhaber_jw + γ·log(Erfolgsaussicht_jw) + ω·[j = eigene Zweitstimmenpartei]

Erfolgsaussicht = erwarteter Erststimmenanteil im Wahlkreis (bei Simulation als Fixpunkt:
Erwartung = Ergebnis). κ_j: Kandidatenstärke je Partei, δ: Bonus der Partei, die den Wahlkreis
zuvor gewann, γ: taktisches Wählen, ω: Treue zur eigenen Listenpartei (bedingtes Logit gegeben die
Zweitstimme; Nichtwähler bleiben Nichtwähler). Schätzung und Vorhersage nutzen dasselbe
Fixpunktverfahren (Start bei der Zweitstimmenstärke im Wahlkreis), sonst drohen falsche Gleichgewichte. Geschätzt an den Erststimmenanteilen aller Wahlkreise und an
der amtlichen Stimmensplitting-Matrix (repräsentative Wahlstatistik).

## Kalibrierungsergebnis 2025
| Prüfgröße | Ergebnis |
|---|---|
| Zweitstimmen je Wahlkreis | exakt (per Konstruktion) |
| CSES-Zweitpräferenz-Matrix | RMSE 2,6 pp (z. B. Union→AfD 9 % vs. 9,5 % Umfrage) |
| CSES-Zweitpräferenz-Matrix (finale Kalibrierung) | RMSE 1,5 pp (2021: 1,3 pp) |
| Wahlkreissieger | 284/299 korrekt (95 %); 2021: 88 % |
| Out-of-sample: Erststimmen-Parameter 2021 → Wahlkreissieger 2025 | 87 % korrekt |
| Stimmensplitting (Treue Erst-=Zweitstimme) | SPD 81/83, Grüne 70/70, Linke 59/61, FDP 60/50, CSU 93/91, AfD 94/90 (Modell/amtlich, %) |
| Sitze aus Modellstimmen (geltendes Recht) | identisch mit amtlichem Ergebnis |

## Erste Szenarioergebnisse 2025 (Basislauf ohne Unsicherheit)
Präferenzen wie beobachtet (inkl. taktischem Verhalten unter 5 %-Hürde, s. Grenzen).

| Szenario | Linke | BSW | SPD | Grüne | FDP | CDU | CSU | AfD | Schwarz-Rot (Mehrheit 316) |
|---|---|---|---|---|---|---|---|---|---|
| Geltendes Recht | 64 | 0 | 120 | 85 | 0 | 164 | 44 | 152 | 328 ✓ |
| Hürde 3 % | 58 | 33 | 108 | 76 | 29 | 149 | 39 | 137 | 296 ✗ |
| Ohne Grundmandatsklausel | 64 | 0 | 120 | 85 | 0 | 164 | 44 | 152 | 328 ✓ |
| Ersatzstimme | 82 | 0 | 114 | 80 | 0 | 165 | 43 | 145 | 322 ✓ |
| Rangfolgewahl (Liste) | 65 | 42 | 108 | 79 | 0 | 158 | 41 | 136 | 307 ✗ |
| Wahlrecht 2020 | 62 | 0 | 117 | 83 | 0 | 161 | 46 | 148 | 324 ✓ (Mehrheit 317) |

Rangfolgewahl: FDP scheidet zuerst aus; ihre Übertragungen heben das BSW über 5 %.

## Szenarien (`mada.simulate`)
- **Unsicherheit:** Schocks auf α (log-odds) national (0,10), je Land (0,05), je Wahlkreis (0,05).
- **Stimmzettelregeln:** einfache Stimme, Ersatzstimme (eine Übertragung), Rangfolgewahl
  (schwächste nicht qualifizierte Partei ausscheiden, neu zählen).
- **Wahlrecht:** `allocate_2025` (Hürde, Grundmandate, Verfahren, gemeinsame Hürde …), `allocate_2020`.
- **Koalitionen:** Mehrheitswahrscheinlichkeit benannter Koalitionen über Monte-Carlo-Ziehungen.

## Bekannte Grenzen / nächste Schritte
- **Taktisches Wählen bei der Zweitstimme** (Abwanderung von Parteien knapp unter der Hürde) ist in
  den kalibrierten α bereits *enthalten* (beobachtetes Verhalten unter 5 %). Für Reformen mit anderer
  Hürde braucht es eine „aufrichtige“ Basis: zuschaltbarer Abwanderungsschritt mit Rückrechnung –
  noch offen, Parameter (Abwanderungsquote) nicht aus Daten identifiziert → Sensitivitätsanalyse.
- Idealpunkt-Verteilung bundesweit gleich; regionale Unterschiede nur über α (Niveaus), nicht über
  Substitutionsmuster (Ost/West-Unterschiede in Zweitpräferenzen fehlen).
- Positionen von Kleinparteien unsicher (±2); SSW-Position gesetzt (Annahme).
- Erststimme: keine individuellen Kandidateneffekte je Wahlkreis.
- CSES überrepräsentiert politisch Interessierte; FDP/AfD 2013 kleine Fallzahlen.
