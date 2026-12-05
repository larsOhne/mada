# Spec: Bundestag seat allocation (for implementation + reform simulation)

Primary sources: BWahlG [§4](https://www.gesetze-im-internet.de/bwahlg/__4.html),
[§5](https://www.gesetze-im-internet.de/bwahlg/__5.html), [§6](https://www.gesetze-im-internet.de/bwahlg/__6.html);
official Sitzberechnungen of the Bundeswahlleiterin (used as validation fixtures):

- BTW25, current law: https://bundeswahlleiterin.de/dam/jcr/7f69d540-a0cd-4bb4-a8ab-86edaa6f1258/btw25_sitzberechnung.pdf
- BTW25 votes under 2020 law: https://bundeswahlleiterin.de/dam/jcr/099c2094-2785-49d6-9567-94abc8bfcb19/bwg2020_sitzberechnung_erg2025.pdf
- BTW21 official (2020 law): https://www.bundeswahlleiterin.de/dam/jcr/bf33c285-ee92-455a-a9c3-8d4e3a1ee4b4/btw21_sitzberechnung.pdf
- BTW21 votes (post-Berlin-repeat) under 2025 law: https://www.bundeswahlleiterin.de/dam/jcr/05f98632-634d-4582-8507-ab3267d66c01/bwg2025_sitzberechnung_erg2021.pdf
- BTW25 unseated constituency winners: https://bundeswahlleiterin.de/dam/jcr/cc1f3ef8-37a7-4e48-b766-7a7d9bacfd5b/btw25_nicht-gewaehlte-wahlkreissitze-vorlaeufig.pdf

## Sainte-Laguë/Schepers (§5)
seats_i = round(votes_i / D), divisor D chosen so Σ seats = total; ties at .5 by lot.
Implement via highest quotients with divisors 0.5, 1.5, 2.5, … (equivalent).

## 1. Current law (2023 reform + BVerfG 2 BvF 1/23 of 30.07.2024) — used in 2025
1. **Independents** (§6(2)): independent constituency winners are elected; subtract from 630.
2. **Subtract** Zweitstimmen of voters whose Erststimme went to a successful independent
   (§4(2) Nr.1) — needs a cross-tab; in the model we have it per voter.
3. **Threshold**: party participates iff ≥ 5 % of all valid Zweitstimmen nationally
   **or** ≥ 3 constituency wins (Grundmandatsklausel, reinstated by BVerfG).
   National-minority parties (SSW) exempt. CDU and CSU are separate parties.
4. **Oberverteilung**: remaining seats by Sainte-Laguë nationally among qualifying parties.
5. **Majority clause** (§4(4)): party with > 50 % of counted Zweitstimmen but ≤ half the seats
   gets extra seats up to half+1 (house grows).
6. **Unterverteilung** (§4(3)): each party's seats to its Landeslisten by Sainte-Laguë.
7. **Zweitstimmendeckung** (§6(1)): within each Land list, rank the party's constituency winners
   by Erststimmen percentage (descending); top k (= list seats) get seats, rest not seated
   (constituency "verwaist").
8. Remaining list seats go to list candidates in order (irrelevant for party-level seat counts).

Edge: a winner of a party failing both criteria gets no seat. Ties by lot.

**2025 validation:** 23 winners not seated (CDU 15, CSU 3, AfD 4, SPD 1);
counted Zweitstimmen 42,833,356; divisor 68,100.

## 2. Previous law (2013 rules as amended 2020) — used in 2021
1. Start at 598; subtract seats of successful independents, of winners from sub-threshold parties,
   and of winners from parties without a Landesliste in that Land (these keep their seats);
   remove their voters' Zweitstimmen.
2. **1st Oberverteilung**: 598 to the 16 Länder by German population (Sainte-Laguë).
3. **1st Unterverteilung**: per Land, quota among qualifying parties' lists by Zweitstimmen.
4. **Mindestsitzzahl** per list = max(Direktmandate, ceil((Sitzkontingent + Direktmandate)/2)).
5. **Mindestsitzanspruch** per party = max(Σ Sitzkontingente, Σ Mindestsitzzahlen).
6. **Increase house**: raise total, distribute nationally by Sainte-Laguë, until every party without
   threatened overhang reaches its Mindestsitzanspruch and for parties with threatened overhang
   Σ max(0, Mindestsitzanspruch − seats) ≤ 3 (those ≤ 3 remain as unbalanced overhang).
7. **2nd Unterverteilung**: per party to lists by Sainte-Laguë, each list ≥ its Mindestsitzzahl.

2013/2017 variant: full compensation, no rounded-mean rule, no 3-overhang allowance
(→ 631 seats in 2013, 709 in 2017).

**2021 validation:** divisor 57,898 → 733 + 3 CSU overhang = 736.
**2025 votes under 2020 law:** 633 seats (SPD 120, CDU 164, Grüne 85, AfD 152, CSU 47, Linke 64, SSW 1).

## 3. Reform levers to simulate
| Lever | Options | Notes / source |
|---|---|---|
| Threshold | 0, 3, 4, 5 % | BVerfG: legislator may modify ([press release](https://www.bundesverfassungsgericht.de/SharedDocs/Pressemitteilungen/DE/2024/bvg24-064.html)); 2023 Wahlrechtskommission discussed lowering |
| Grundmandatsklausel | none, 3, 5 constituencies | dropped in 2023 law, reinstated as interim rule by court |
| Joint threshold for allied parties | CDU+CSU counted together | explicitly allowed by BVerfG 2024; cf. Listenverbindungen BVerfGE 82, 322 |
| Ersatzstimme / Eventualstimme | backup party if first choice fails threshold | Mehr Demokratie, Grüne/Linke proposals |
| Ranked ballot | iterative elimination of weakest sub-threshold party | generalisation of Ersatzstimme |
| Regional threshold | 5 % in ≥ 1 Land (1949), East/West separate (1990) | |
| Apportionment | D'Hondt (to 1983), Hare/Niemeyer (1987–2005), Sainte-Laguë (2009–) | |
| House size | 598 / 630 / 656 / uncapped compensation | |
| Seat all constituency winners | overhang with/without compensation | goal of current coalition |

## 4. Validation data
**2025** (valid Zweitstimmen 49,649,512):

| Party | Zweitstimmen | % | Seats (Direkt) |
|---|---|---|---|
| CDU | 11,196,374 | 22.6 | 164 (128) |
| AfD | 10,328,780 | 20.8 | 152 (42) |
| SPD | 8,149,124 | 16.4 | 120 (44) |
| Grüne | 5,762,380 | 11.6 | 85 (12) |
| Linke | 4,356,532 | 8.8 | 64 (6) |
| CSU | 2,964,028 | 6.0 | 44 (44) |
| SSW | 76,138 | 0.2 | 1 |
| BSW | 2,472,947 | 4.981 | 0 (missed by 9,529 votes) |
| FDP | 2,148,757 | 4.3 | 0 |
| FW | 769,279 | 1.5 | 0 |

**2021 original** (736 seats): SPD 206, CDU 152, Grüne 118, FDP 92, AfD 83, CSU 45, Linke 39 (4.9 %, via 3 Direktmandate), SSW 1.
Counted Zweitstimmen 42,436,276. Note: bundeswahlleiterin.de now shows post-Berlin-repeat (Feb 2024) figures (FDP 91, total 735).
2021 post-repeat votes under 2025 law: 630 seats, 28 unseated winners — CDU 130, SPD 177, Grüne 101, FDP 79, AfD 72, CSU 36, Linke 34, SSW 1 (divisor 67,250).

## Implementation status
`src/mada/seats.py` implements `allocate_2025` (current law, with reform parameters: size,
threshold, min_direct, method, joint_threshold, majority_clause) and `allocate_2020`
(2020 law; `mean_rule=False, max_unbalanced=0` → 2013/17 rules). `tests/test_seats.py` checks,
from raw kerg2 vote counts, exact agreement with:
- 2025 under current law: party seats, the 23 unseated constituency winners (one-to-one with the
  official `Gewählt` column), sample Landeslisten seats;
- 2025 votes under 2020 law: 633 seats;
- 2021 original under 2020 law: 736 seats incl. 3 unbalanced CSU overhangs, Linke via Grundmandate;
- 2021 (post-Berlin-repeat) under current law: 630 seats, 28 unseated winners.
Not yet validated: 2013/2017 rules (needs 2013/2017 population figures), independent-winner
handling (no independent won in 2013-2025; Zweitstimmen of their voters are removed by a
proportional approximation).
