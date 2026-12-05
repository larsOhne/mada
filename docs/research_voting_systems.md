# Research: catalogue of electoral systems for the simulated electorate

Goal: a menu of seat-allocation rules (Bundestag reforms, foreign national systems, German
Landtag systems, second chambers) that we can apply to the synthetic electorate (voter × party
utility vectors, located in one of 299 Wahlkreise / 16 Länder) to see **which coalitions become
arithmetically available**. Status of facts: December 2026.

Abbreviations: **WK** = Wahlkreis (299), **L** = Land (16), **RB** = Regierungsbezirk / NUTS-2
region, **SL** = Sainte-Laguë, **DH** = D'Hondt, **HN** = Hare/Niemeyer (largest remainder),
**E/Z** = Erst-/Zweitstimme. Effort: **S** = parameters of `allocate_2025`/`allocate_2020`,
**M** = new allocation function on existing ballot types and districts, **L** = new ballot type
*and* new districting, or a new data source.

Ballots we can derive from the utility vector `U_i·` (model_design §2): plurality (argmax),
E/Z split (with candidate bonus), full ranking (sort), truncated ranking (top-k), approval
(e.g. `U_ij > mean_j U_ij`, or "every party within δ of the best"), scores (`U` rescaled to
0–10 per voter). **Candidate-level preferences inside a party (open lists) are not in the
model.** They change who sits for a party, not how many seats it gets, except where they feed
party totals (Bavaria). Open lists are therefore low priority for coalition questions.

---

## A. Proposed reforms for the Bundestag

Context. The 2023 Ampel law (fixed 630, Zweitstimmendeckung, no Grundmandatsklausel) was upheld
by the BVerfG except for the Grundmandatsklausel, which the court reinstated
([2 BvF 1/23, press release](https://www.bundesverfassungsgericht.de/SharedDocs/Pressemitteilungen/DE/2024/bvg24-064.html)).
In 2025, 23 constituency winners were left without a seat
([Bundestag](https://www.bundestag.de/dokumente/textarchiv/2025/kw09-wahlkreis-unbesetzt-1055568)).
The 2025 CDU/CSU–SPD coalition agreement asked a commission to propose "in 2025" a way for
"jeder Bewerber mit Erststimmenmehrheit" to get a seat while the house "grundsätzlich bei der
aktuellen Größe verbleiben kann". That commission (4 CDU, 4 SPD, 2 CSU members, no opposition, no
experts) began in October 2025
([Grotz/Vehrkamp, Bertelsmann Einwurf 08/2025](https://www.bertelsmann-stiftung.de/fileadmin/files/BSt/Publikationen/GrauePublikationen/EINWURF_08_2025_Beste_Sieger_im_Wahlkreis.pdf)).
By March 2026 it was stalled
([berlinstory/Stern](https://www.berlinstory.de/news/bilger-draengt-auf-zuegige-loesung-bei-wahlrechtsreform)).
In June 2026 the SPD said its work was finished without agreement and the question went to the
coalition committee ([t-online, 7.6.2026](https://www.t-online.de/nachrichten/deutschland/id_101286162/wahlrechtsreform-stockt-csu-pocht-auf-koalitionsvertrag.html)).
I found no bill as of December 2026. Separately, the
[Wahlkreiskommission report of June 2026](https://www.bundeswahlleiterin.de/mitteilungen/bundestagswahlen/2029/20260618_wkk_bericht.html)
(Drs. 21/6800) redraws the 299 WK for 2029.

The 2023 Ampel commission ([final report, Drs. 20/6400](https://dserver.bundestag.de/btd/20/064/2006400.pdf);
[summary](https://www.bundestag.de/dokumente/textarchiv/2023/kw19-abschlussbericht-wahlrechtskommission-947854))
recommended voting age 16 and a 5-year term, with no consensus on parity. It did not debate the
threshold ([K-Drs 30](https://www.bundestag.de/resource/blob/905376/K-Drs-030-Wawzyniak-Stellungnahme-zur-K-Drs-20-31-029.pdf)).
The Ersatzstimme was covered in its interim report and in a
[WD 3 – 117/22 opinion](https://www.bundestag.de/resource/blob/916908/b6b6d93b8c360555df03d65038f7c630/WD-3-117-22-pdf-data.pdf).

| # | Reform | Proposed by / status | Ballot | Districts | Seat formula | Eff. | Expected effect (DE) |
|---|---|---|---|---|---|---|---|
| A1 | **Lower threshold** (3 %, 4 %, 0 %) | Linke, Greens, small parties. Revived in July 2026 by ex-BVerfG president Papier, backed by Linke; rejected by CDU (Krings, Lammert) ([ZDF 30.7.2026](https://www.zdfheute.de/politik/deutschland/fuenf-prozent-huerde-wahlen-union-100.html)) | Z | as now | 2025 law, `threshold=` | S | More parties. On 2025 votes at 3 %, BSW (33) and FDP (29) enter; Union+SPD falls from 328 to 296 seats, so no majority |
| A2 | **Grundmandatsklausel variants** (0/1/3/5 WK) | 3 WK reinstated by BVerfG 2024; Ampel had abolished it | E+Z | as now | `min_direct=` | S | Decides whether Linke- or CSU-type regional parties survive below 5 % |
| A3 | **Joint CDU/CSU threshold** | Allowed in obiter by BVerfG 2024 | Z | as now | `joint_threshold=` | S | Protects CSU at <5 % nationally. Matters only in low-CSU scenarios |
| A4 | **Ersatzstimme / Eventualstimme** (backup party if the first choice misses the threshold) | Mehr Demokratie, Greens/Linke, discussed by 2022–23 commission (WD 3-117/22). Not adopted | Z + 2nd preference | as now | Re-count votes of sub-threshold parties to their backup, then 2025 law | M | Almost no wasted votes. Small parties lose their "wasted vote" stigma, so sincere support may rise. Typically strengthens the Union/SPD/Greens bloc that receives FDP/BSW backups |
| A5 | **Ranked list vote (Präferenzwahl)** | Academic (e.g. Grotz/Vehrkamp variants). Not adopted | Full or top-k ranking | as now | Iteratively eliminate the weakest sub-threshold party and transfer, until all remaining parties are ≥ threshold | M | Generalises A4. Effect like A4, plus order effects when several parties sit near 5 % |
| A6 | **Preferential constituency vote** (Ersatzstimme / RCV in the WK, winner must still be Zweitstimmen-covered: "verbundene Mehrheitsregel") | Grotz & Vehrkamp ([Bertelsmann 08/2025](https://www.bertelsmann-stiftung.de/fileadmin/files/BSt/Publikationen/GrauePublikationen/EINWURF_08_2025_Beste_Sieger_im_Wahlkreis.pdf)). Average winner share rises from 36 % to ≈50 % (backup vote) or 62 % (RCV-3) in their simulation | E as ranking | WK | IRV per WK restricted to covered candidates. Party seats as 2025 law | M | Party seats unchanged. Changes which WKs are "verwaist" and **who** wins them, typically away from AfD in the East (AfD gets few transfers) |
| A7 | **Seat all winners, uncompensated overhang** ("Grabenwahl light" / return to 2020 law with ≤3 or ≤15 unbalanced overhang, 299 → 280 WK) | Union fallback position (t-online 6/2026). The 2020 law's cut to 280 WK (planned from 2024) was repealed in 2023 | E+Z | 299 or 280 WK (280 needs re-districting) | `allocate_2020(max_unbalanced=3…15)` | S/M | Gives CDU/CSU a bonus of a few seats. With 15 unbalanced seats it can create or kill a majority |
| A8 | **Fixed size, all winners seated, partial compensation** (overhang offset against the party's other Land lists, *interne Verrechnung*; compensation capped) | 2020 law contained it. Discussed again in 2025 (Bertelsmann) | E+Z | WK/L | `allocate_2020` with cap, or 2025 law with overhang | M | Between A7 and the 2025 law. Moves seats from strong-list Länder to overhang Länder inside a party; the CSU is unaffected |
| A9 | **Grabenwahlsystem (parallel voting)**: about half the seats to WK winners by plurality, half by Zweitstimmen, no offset | Union proposal 2026 (t-online). SPD, Greens and FDP oppose ("einziger Profiteur … die Union"). Constitutional per [Verfassungsblog](https://verfassungsblog.de/wahlrecht-bundestag-grabenwahlrecht/) | E+Z | 299 WK + national list (or 315 WK, which needs re-districting) | WK by FPTP; list seats by SL among parties ≥5 %, no compensation | S/M | Large boost for the plurality party. 2025 back-of-envelope (299 WK + 331 SL list seats): Union 299/630 (47.5 %), AfD 126, SPD 108, Greens 56, Linke 40; Union+SPD 407 seats (65 %) against 328 actual |
| A10 | **Fewer WK** (280, 270, 250, ≈200–210) with the 2025 law | 280 was in the 2020 law. Grotz/Vehrkamp: about 200–210 would be needed to make overhang rare | E+Z | merge WKs inside each Land | 2025 law or 2020 law | M | Fewer unseated winners and less overhang; party seats nearly unchanged under the 2025 law |
| A11 | **Bigger regular size** (650/660/700) or **50:50 seats per WK ratio** | various | E+Z | as now | `size=` | S | More room for winners. Proportionality unchanged |
| A12 | **Majority bonus / "Mehrheitsprämie"** | Fringe in DE (essays on government stability, sometimes Union-adjacent). Not on the agenda | Z (+ declared alliances) | as now | see B13/B14 | M | Turns a 30 % plurality into near-majorities. Strongly favours the Union or AfD as largest party |
| A13 | **Open lists / Personenwahl in lists** (Bavaria model) | ÖDP, Freie Wähler, Mehr Demokratie | candidate votes | L | Party seats from (E+Z) sums or Z; ranking by personal votes | L | Party level: none (unless E+Z are summed, see C2). Needs a candidate model |
| A14 | **Apportionment method** (DH/HN) | historical (DH to 1983, HN 1987–2005). Hessen StGH (28.1.2026) voided a return from HN to DH for local elections as a move to a "more distorting" method ([Pukelsheim, HessVBl 4/2026](https://www.math.uni-augsburg.de/htdocs/emeriti/pukelsheim/2026a.pdf)) | Z | as now | `method=` | S | DH gives the largest party +1 or +2 seats (2025: CDU 165 vs 164, CSU 43 vs 44). Marginal, but decides razor-thin majorities |
| A15 | **Parity rules** (zipper lists, two-person WKs) | SPD/Greens (2023 and 2026), rejected by Union/FDP | as now | as now / paired WKs | party seats unchanged | – | Personnel only. Ignore for coalitions |

---

## B. National systems worldwide (distinct and implementable)

| # | System | Where | Ballot | District structure (buildable from 299 WK / 16 L?) | Seat formula | Eff. | Expected effect in DE |
|---|---|---|---|---|---|---|---|
| B1 | **MMP, national compensation, overhang kept + compensated**; 5 % or 1 electorate seat | New Zealand, 120 seats (72 electorates + 48 list) ([Electoral Act 1993](https://www.legislation.govt.nz/act/public/1993/0087/latest/), [NZ Electoral Commission](https://elections.nz/democracy-in-nz/what-is-new-zealands-system-of-government/what-is-mmp/)) | E+Z | WK + national list ✔ | National SL on Z; overhang stays (house grows), others not topped up | S | ≈ 2020 law with `max_unbalanced=∞`, no extra levelling. 1-seat Grundmandat helps Linke/CSU-type parties |
| B2 | **AMS (regional, partial compensation)** | Scotland: 73 constituencies + 56 regional seats (8 × 7), modified DH counting constituency seats ([Scottish Parliament](https://www.parliament.scot/about/how-parliament-works/elections)). Wales used AMS 40+20 until 2021 | E+Z | WK + regions = Länder or groups of RB ✔ | per region: DH on Z with divisor (constituency seats + 1); no overhang compensation | M | Not fully proportional when list seats are few. Big parties gain; no threshold, but the effective threshold is high in small regions |
| B3 | **Parallel / MMM** | Japan: 289 SMD + 176 PR in 11 blocks, DH ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_Japan)); Lithuania: 71 two-round SMD + 70 PR, 5 % ([Wikipedia](https://en.wikipedia.org/wiki/Elections_to_the_Seimas)) | E+Z (Lithuania: E with runoff) | WK + national or block list ✔ (blocks = Länder groups) | FPTP + separate DH/SL | S/M | = A9. Union dominance; AfD sweeps the East SMDs |
| B4 | **Mixed with fused vote (Rosatellum)** | Italy 2017 law: 147 SMD + 245 PR (+8 abroad) in the Chamber; one vote counts for candidate and linked list(s); thresholds 3 % list / 10 % coalition ([Wikipedia](https://en.wikipedia.org/wiki/Rosatellum)) | single vote; candidate shared by pre-election coalition | WK + Land-level PR ✔ | FPTP + HN/largest remainder, no compensation | M | Rewards pre-electoral alliances. Needs declared coalitions (e.g. Union+FW, or a left bloc) |
| B5 | **Mixed with surplus compensation (Hungary)** | 199 = 106 SMD + 93 national list; compensation votes = losers' votes **plus winners' surplus** (margin − 1); thresholds 5/10/15 % for single/two-/multi-party lists; DH ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_Hungary)) | single SMD vote + list vote | WK + national ✔ | FPTP; list DH on (list votes + compensation votes) | M | Super-majoritarian. Union would gain a large bonus |
| B6 | **Open-list PR, single national district** | Netherlands: 150 seats, DH, threshold = 1 quota (0.67 %), preference votes ≥ 25 % of a quota ([Kiesraad](https://www.kiesraad.nl/verkiezingen/tweede-kamer/uitslagen)) | party (+ candidate) | national ✔ | DH nationally, no threshold beyond the quota | S | Extreme fragmentation (Tierschutz, FW, Volt, … enter). Coalitions of 4+ parties |
| B7 | **Open-list PR, multi-member districts** | Finland: 200 seats, 13 districts, DH, mandatory candidate vote ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_Finland)) | party (+ candidate) | Länder or RB as districts ✔ | DH per district, no legal threshold | M | Effective threshold from district magnitude (≈3–8 %). Regional parties do well |
| B8 | **Closed list PR, small districts** | Spain: 350 seats, 52 provinces (min 2 each), DH, 3 % per district ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_Spain)) | Z | districts = RB (38 NUTS-2) or groups of 2–5 WK (needs adjacency) | DH per district, malapportioned minimum | M | Strong large-party bias and East/West regionalisation: AfD over-represented in the East, Greens/Linke punished in rural areas |
| B9 | **PR with compensatory national tier** | Denmark: 135 district + 40 compensatory seats, 2 % ([Folketinget](https://www.thedanishparliament.dk/en/democracy/elections)); Sweden: 310 fixed + 39 adjustment seats, 4 % national or 12 % in a district, modified SL with first divisor 1.2 ([Valmyndigheten](https://www.val.se/servicelankar/otherlanguages/englishengelska/electionsinsweden.4.html)) | Z | Länder/RB as districts + national tier ✔ | SL per district, then adjustment seats restore national proportionality | M | Near-proportional with a lower threshold (2 or 4 %). Allows testing Danish 2 % vs Swedish 4 % |
| B10 | **Three-tier PR (Austria)** | Nationalrat: 183 seats, 39 regional constituencies (Hare quota), 9 Länder (Hare quota), federal DH; 4 % **or** 1 regional Grundmandat ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_Austria)) | Z (+ preference votes) | regions = groups of WK, Länder, nation ✔ | Hare quota tiers 1–2, DH on the rest | M | ≈ proportional, slight big-party bias from DH; a 4 % threshold would let the 2025 BSW (4.98 %) in |
| B11 | **Biproportional apportionment ("doppelter Pukelsheim")** | Zurich, Aargau, Schaffhausen, Zug, Nidwalden, Schwyz, Wallis, Uri ([Wikipedia](https://en.wikipedia.org/wiki/Biproportional_apportionment)); proposed for the Bundestag by Pukelsheim (Oberzuteilung national, Unterzuteilung to Länder with matched divisors) | Z | Länder (or RB) × parties ✔ | National SL per party and per district; alternate scaling (IPF-like) until both margins hold | M | Exactly proportional by party **and** by Land. With a WK "best-in-Land" rule it seats winners without overhang. Party seats ≈ 2025 law |
| B12 | **STV** | Ireland: 43 constituencies of 3–5 seats, Droop quota ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_the_Republic_of_Ireland)); Malta: 13 × 5 seats plus a majority/proportionality correction ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_Malta)) | full ranking | merge 3–5 contiguous WKs inside a Land into about 60–100 districts (needs WK adjacency from the Bundeswahlleiterin shapefiles) | STV (Gregory/Meek), seats ≈ magnitude | L | Effective threshold 17–25 %, softened by transfers. Isolated parties (AfD) lose seats, centrist transfer-friendly parties gain; tests the "Brandmauer through ballots" hypothesis |
| B13 | **Alternative vote / IRV** | Australia House: 150 single-member, full preferential ([AEC](https://www.aec.gov.au/learn/preferential-voting.htm)) | full ranking | WK ✔ | IRV per WK; seats = WK wins (299-seat house) | S/M | Single-party/bloc majorities. Compared with FPTP, AfD loses many East seats where others rank it last |
| B14 | **Two-round system** | France: 577 single-member, ≥12.5 % of registered voters to advance ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_France)) | plurality, then plurality among survivors | WK ✔ | 2 rounds. Optional withdrawal agreements (*front républicain*) | M | Like B13, plus withdrawal pacts. Needs a turnout model |
| B15 | **FPTP** | UK House of Commons, 650 seats ([Wikipedia](https://en.wikipedia.org/wiki/Elections_in_the_United_Kingdom)) | E | WK ✔ | plurality | S | 2025 E-votes: Union 190/299 (63.5 %) WKs, so a single-party majority; AfD ≈46, SPD 45, Greens 12, Linke 6 |
| B16 | **Majority bonus, sliding** | Greece: 3 % threshold; first party gets 20 bonus seats at 25 % plus 1 seat per 0.5 pp up to 50 at 40 %; rest by PR ([Wikipedia](https://en.wikipedia.org/wiki/Apportionment_in_the_Hellenic_Parliament)) | Z | national ✔ | bonus to the largest party, then HN/PR on the remaining 250–280 of 300 | S | 2025 scaled to 630: Union 28.6 % → bonus ≈ 57 seats (27/300 × 630). Union+SPD comfortably above majority; Union+Greens close |
| B17 | **Majority bonus, guaranteed (Italian Porcellum 2005–13, Italicum)** | coalition with a plurality got 340/630 (54 %) ([Wikipedia](https://en.wikipedia.org/wiki/Porcellum)); Italicum: 40 % or runoff | Z with declared coalitions (+ runoff) | national ✔ | bonus to the plurality coalition | M | Forces bloc formation; needs coalition declarations as input |
| B18 | **Approval voting** | proposals only (St. Louis/Fargo locally, academic for PR) ([Wikipedia](https://en.wikipedia.org/wiki/Approval_voting)); proportional variants: PAV/SPAV, Phragmén | approval set | WK (single-winner) or national (PAV) | single-winner: most approvals; PR: PAV/Phragmén on party approvals | M | Single-winner: centrist "Condorcet-ish" winners (CDU/SPD/Greens), AfD rarely wins. Approval-weighted list PR with PAV: broad-acceptance parties gain |
| B19 | **Score / STAR voting** | proposals ([Wikipedia](https://en.wikipedia.org/wiki/STAR_voting)) | 0–5/0–10 scores | WK | highest mean score (STAR: top-2 runoff) | S/M | Similar to approval; sensitive to the utility-to-score map |
| B20 | **Condorcet (Schulze/Ranked Pairs)** | used by some organisations; benchmark | ranking | WK | pairwise winner | S | Benchmark: who is the "median" party per WK |

---

## C. German Landtag systems (where they differ from the federal law)

Overview of all 16 states: [wahlrecht.de/landtage](https://www.wahlrecht.de/landtage/).

| # | Land | Key differences | Ballot | Districts | Formula | Eff. |
|---|---|---|---|---|---|---|
| C1 | **Baden-Württemberg, old (to 2021)** | One vote; 70 WK winners plus "Zweitmandate" for the best losing candidates of each party per Regierungsbezirk (*Zweitauszählung*); compensation per RB; SL | E only | WK + 4 RB (BW has 38 Bundestag WK, so map WKs to RB) ✔ | Proportional seats per RB on summed E-votes, filled by best % losers | M |
| C2 | **Baden-Württemberg, new (from 2026)** | Two votes, closed Landesliste, 120 base seats, 70 WK, 5 %, SL, full overhang compensation: 157 seats in 2026 (Greens 56, CDU 56, AfD 35, SPD 10) ([BW Innenministerium](https://im.baden-wuerttemberg.de/de/land-kommunen/lebendige-demokratie/wahlen/landtagswahl-2026/), [bpb](https://www.bpb.de/kurz-knapp/hintergrund-aktuell/575886/landtagswahl-baden-wuerttemberg-2026-gruene-mit-den-meisten-stimmen/)) | E+Z | WK + L | = 2013/17 federal rules per Land (`allocate_2020(mean_rule=False, max_unbalanced=0)`) | S |
| C3 | **Bavaria** | **Erst- + Zweitstimme summed** (Gesamtstimmen) for party seats; 7 Wahlkreise = Regierungsbezirke each with their own allocation and compensation; open lists (order by personal Gesamtstimmen); 5 % statewide; SL since 2023 (HN 1994–2018); 180 base seats → 203 in 2023 ([wahlrecht.de](https://www.wahlrecht.de/landtage/bayern.htm), [LfStat](https://www.statistik.bayern.de/mam/produkte/veroffentlichungen/statistische_berichte/b7244c_202351.pdf)) | E+Z | WK → 7 RB ✔ (Bavarian Bundestag WKs nest in RBs, apart from minor issues) | per RB: SL on E+Z with compensation | M |
| C4 | **Hamburg** | 10 votes: 5 for Landesliste, 5 in 17 multi-member WKs (3–5 seats; 71 of 121 seats), cumulation/panachage; SL; 5 % ([wahlrecht.de](https://www.wahlrecht.de/landtage/hamburg.htm)) | 5 votes × 2 (scores/approval-like) | multi-member WK (Bundestag WKs too coarse) | SL in WKs, then statewide compensation | L |
| C5 | **Bremen** | 5 votes, pure list PR (party + candidates), two electoral areas (Bremen, Bremerhaven) with **separate 5 % thresholds**; SL; 87 seats ([wahlrecht.de](https://www.wahlrecht.de/landtage/bremen.htm)) | 5 cumulable votes | 2 areas | SL per area | M |
| C6 | **Saarland** | One vote, no WKs, 3 regional lists + Landesliste, DH, 51 seats, 5 % ([wahlrecht.de](https://www.wahlrecht.de/landtage/saarland.htm)) | Z | regions = groups of WK ✔ | DH statewide; regional list seats by DH | S/M |
| C7 | **Hare/Niemeyer states** | Berlin, Brandenburg, Hessen, MV, Sachsen-Anhalt, Thüringen (HN); BB, BE, SH: Grundmandat **1** WK; SN: **2** WK; SH/BB: threshold waived for SSW/Sorbs | E+Z | WK + L | 2013/17 rules with `method="hare"`, `min_direct=1/2` | S |
| C8 | **Berlin** | Threshold measured including invalid votes; 1-WK Grundmandat; HN; 130 base seats | E+Z | WK + L | as C7 | S |

Notes. (i) Landtag rules matter twice: as **alternative Bundestag rules** (e.g. "Bavarian
summing nationally": seats on E+Z, which favours parties with strong candidates, i.e. the Union)
and as the **input to the Bundesrat** (D1), via counterfactual Landtag elections on the simulated
electorate. (ii) Bundestag WKs do not nest exactly in Landtag WKs, so only the Land/RB level is
usable for Landtag counterfactuals.

---

## D. Second chambers

Data we always need: population by Land ([Destatis](https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Bevoelkerung/Bevoelkerungsstand/Tabellen/bevoelkerung-nichtdeutsch-laender.html)),
which we already use in `allocate_2020`. Land-level party votes come from the simulated electorate.

| # | System | How members are chosen | Ballot / data needed | Eff. | Expected effect (DE) |
|---|---|---|---|---|---|
| D1 | **Bundesrat (status quo)** | Art. 51 GG: 3 votes per Land, 4 if >2 M inhabitants, 5 if >6 M, 6 if >7 M; 69 in total ([GG Art. 51](https://www.gesetze-im-internet.de/gg/art_51.html), [Bundesrat](https://www.bundesrat.de/DE/bundesrat/verteilung/verteilung-node.html)). Votes cast **en bloc** by the state government; decisions need an **absolute majority (35)** (Art. 52(3)), so abstentions count as No. Coalition agreements' *Bundesratsklausel*: abstain if partners disagree ([bpb](https://www.bpb.de/kurz-knapp/lexika/handwoerterbuch-politisches-system/201993/bundesrat/), [APuZ "Konflikt und Konsens"](https://www.bpb.de/apuz/27910/konflikt-und-konsens-im-bundesrat)) | (a) current **state government compositions** (16 coalitions, a dated table) and (b) for counterfactuals Landtag allocation (C-rules) plus a **government-formation rule** per Land. Classify each Land as "federal coalition only", "mixed/neutral" (abstains) or "opposition" | M | Federal coalitions seldom have 35 "pure" votes; most Zustimmungsgesetze depend on mixed Länder. Key output: does coalition X hold 35 own-only votes, or how many mixed Länder does it need? |
| D2 | **US-Senate model** | 2 per state, FPTP (staggered) ([senate.gov](https://www.senate.gov/about/origins-foundations/senate-and-constitution/constitution.htm)) | plurality per Land (simulated electorate) | S | 32 seats; Union wins most western Länder, AfD the eastern, SPD maybe HB/HH/SL. Strongly majoritarian with small-state over-weight |
| D3 | **Australian Senate** | 12 per state (+2 per territory), STV, optional preferential (above the line since 2016) ([AEC](https://www.aec.gov.au/learn/senate.htm)) | ranking per Land | M (STV code shared with B12) | 16 × k seats (k = 6 if half-senate). Proportional-ish with a quota of about 7.7–14 %; small parties survive with transfers |
| D4 | **Swiss Ständerat** | 2 per canton (1 per half-canton), mostly majority vote with runoff; Jura/Neuchâtel PR ([Wikipedia](https://en.wikipedia.org/wiki/Council_of_States_(Switzerland))) | approval-like 2-vote plurality + runoff per Land | M | Centre-favouring (two-vote majority). Union + SPD/Greens win; AfD needs >50 % in round 2 |
| D5 | **Austrian Bundesrat** | Delegates elected by Landtage **in proportion to Landtag strength** (DH, the second-largest party gets ≥1 seat); 3–12 per Land by citizens ([Parlament.gv.at](https://www.parlament.gv.at/verstehen/bundesrat)) | Landtag compositions (actual or simulated), population | S | Mirrors the Landtage proportionally, so no en-bloc veto; coalitions counted by party. Typically closer to the Bundestag picture |
| D6 | **Italian Senate** | 200 elected on a regional basis, mixed Rosatellum (≈1/3 SMD, 2/3 regional PR), 3 % national threshold ([Wikipedia](https://en.wikipedia.org/wiki/Senate_of_the_Republic_(Italy))) | as B4 per Land | M | Like B4, with Land-level PR noise |
| D7 | **French Senate** | 348, indirect: about 162,000 *grands électeurs* (mostly municipal councillors) per département; majority vote in 1–2-seat départements, PR (highest average) in 3+ ([Sénat](https://www.senat.fr/role/fiche/election.html)) | municipal/district council compositions (Kommunalwahlen), which are not in our model | L | Rural/municipal bias, so CDU/CSU and FW over-represented. Data-heavy; low priority |
| D8 | **Spanish Senado** | 4 per mainland province; voter marks ≤3 candidates (**limited vote**), top 4 elected; plus ~57 appointed by regional parliaments ([Wikipedia](https://en.wikipedia.org/wiki/Senate_of_Spain)) | approval of ≤3 candidates per Land (party slates of 3) | S/M | Usually 3:1 split to the two largest parties per Land: Union/AfD or Union/SPD |
| D9 | **German "Senatsmodell"** (Bundesrat reform) | Recurrent proposal since the Herrenchiemsee draft (1948): senators elected by the people of each Land or by the Landtage; CDU/FDP once proposed a mixed half-government, half-senator chamber ([APuZ "Zur Reform des Bundesrates"](https://www.bpb.de/apuz/27503/zur-reform-des-bundesrates), [APuZ Verfassungsfragen](https://www.bpb.de/shop/zeitschriften/apuz/archiv/530540/verfassungsfragen-des-bundesrates-und-der-kommunalen-ebene/)). No current initiative | parametrise: seats per Land (equal, Art. 51 weights, or population), election rule (FPTP / D4 / D3 / PR), direct or by Landtag | M | Popular election ends en-bloc voting and abstention-as-veto. Depending on the rule it ranges from Union/AfD dominance (FPTP) to proportional |

---

## E. Compact catalogue (one row per system)

Columns: ballot (Z = party vote, E = constituency candidate vote, R = ranking, A = approval,
S = scores, C = candidate preference), districts (✔ = buildable from WK/L/RB lookups; ✱ = needs
WK adjacency or new boundaries), effort, effect on fragmentation (− fewer parties / more
majoritarian, 0 neutral, + more parties).

| System | Where | Ballot | Districts | Formula | Eff. | Frag. / coalitions |
|---|---|---|---|---|---|---|
| 2025 law, threshold 0–5 % | DE reform | Z | WK, L ✔ | SL, Zweitstimmendeckung | S | + below 5 %; Union+SPD lose majority at 3 % (2025 votes) |
| Grundmandat 0/1/2/3/5 | DE, BB/SN/SH | E+Z | ✔ | as above | S | ± regional parties |
| D'Hondt / HN | DE historic, Länder | Z | ✔ | DH/HN | S | − (DH) / 0 (HN) |
| Ersatzstimme | DE proposal | Z + R2 | ✔ | transfer, then SL | M | 0/+, fewer wasted votes; bloc-dependent |
| Ranked list vote | DE proposal | R | ✔ | iterative elimination | M | as above |
| WK-IRV with Zweitstimmendeckung | Grotz/Vehrkamp | R (E) | WK ✔ | IRV per WK | M | 0 at party level; fewer AfD WK seats |
| 2020 law, ≤3/≤15 overhang, 299/280 WK | Union fallback | E+Z | ✔ / ✱ (280) | SL with partial compensation | S/M | − slight Union bonus |
| Grabenwahl / parallel 50:50 | Union 2026; Japan, Lithuania | E+Z | ✔ | FPTP + SL | S | −− Union ≈ 47 % of seats on 28.6 % |
| Fewer WK (270/250/210) | DE debate | E+Z | ✱ | 2025 law | M | 0 (fewer orphaned WKs) |
| MMP NZ-style | NZ | E+Z | ✔ | SL + uncompensated overhang | S | 0/− |
| AMS regional | Scotland | E+Z | L ✔ | DH with WK seats counted | M | − |
| Fused vote mixed | Italy | E (single) | ✔ | FPTP + HN, coalitions | M | −, forces blocs |
| Hungary surplus compensation | HU | E+Z | ✔ | FPTP + DH incl. surplus | M | −− |
| Netherlands national PR | NL | Z | ✔ | DH, quota threshold | S | ++ |
| Finland/Spain district PR | FI, ES | Z | L/RB ✔, small ✱ | DH per district | M | − (ES) / 0 (FI) |
| Compensatory tier 2 %/4 % | DK, SE | Z | L/RB ✔ | SL + adjustment seats | M | + |
| Austria 3-tier | AT | Z | groups ✔ | Hare tiers + DH | M | 0, 4 % threshold |
| Biproportional | Zurich; Pukelsheim | Z (+E) | L ✔ | biproportional SL | M | 0 (exact party and Land proportionality) |
| STV 3–5 seats | IE, MT | R | ✱ merged WKs | STV Droop | L | −, transfer-averse parties lose |
| IRV | AU House | R | WK ✔ | IRV | S/M | −− centre-bloc majorities |
| Two-round | FR | Z ×2 | WK ✔ | 12.5 % registered rule | M | −− with withdrawal pacts |
| FPTP | UK | E | WK ✔ | plurality | S | −−− Union single-party majority (2025) |
| Greek sliding bonus | GR | Z | ✔ | bonus 20–50/300 + PR | S | − largest party ≈ +9 pp seats |
| Coalition majority bonus | IT 2005–13 | Z + alliances | ✔ | 54 % to plurality coalition | M | −−, bloc politics |
| Approval / PAV | proposals | A | WK / national ✔ | approvals / PAV | M | − single-winner; 0 PR |
| Score / STAR / Condorcet | proposals | S / R | WK ✔ | mean score / pairwise | S/M | −, centrist winners |
| Bavaria E+Z sum, 7 RB | BY | E+Z | RB ✔ | SL per RB | M | 0, slight Union bonus |
| BW old Zweitmandate | BW to 2021 | E | RB ✔ | best losers | M | 0 |
| Hamburg/Bremen 5 votes | HH, HB | S-like (5 votes) | ✱ / 2 areas | SL | M/L | + (cumulation helps small parties marginally) |
| Bundesrat status quo | DE | Landtag compositions | L ✔ | Art. 51 weights, en bloc, 35/69 | M | key veto-player test |
| US-style Senate 2/Land | US | E per Land | L ✔ | FPTP | S | −−− |
| STV Senate 6–12/Land | AU | R | L ✔ | STV | M | 0 |
| Ständerat 2/Land, majority | CH | 2 votes + runoff | L ✔ | majority, runoff | M | − centre |
| Austrian Bundesrat | AT | Landtag compositions | L ✔ | DH per Landtag | S | 0 (mirror of Landtage) |
| Spanish limited vote | ES | A (≤3) | L ✔ | top-4 | S/M | − two-party |

---

## Recommended first ~10 implementations

**1. Parameter changes of the existing allocator (do first, little work)**
1. **Threshold sweep 0/3/4/5 % × Grundmandat 0/1/3** (A1/A2, also covers C7). The single most
   coalition-relevant lever: at 3 % in 2025 Union+SPD loses its majority.
2. **Apportionment method SL/DH/HN** (A14), already supported; report the swing seats.
3. **2020 law with 0/3/15 unbalanced overhang** (A7) plus **BW-2026/2013-style full compensation**
   (C2), both via `allocate_2020`. This is the Union's realistic fallback.
4. **Grabenwahl / parallel** (A9 = B3) with list share 50 % or 331/630: a few lines (FPTP on E +
   `apportion` on Z). This is the live Union proposal, with the largest coalition effect.
5. **Pure FPTP and Greek sliding bonus** (B15, B16) as majoritarian benchmarks.

**2. Need new ballot types (derived from utilities)**
6. **Ersatzstimme and ranked list vote** (A4/A5): transfer of sub-threshold votes, followed by
   the 2025 law. Must be paired with switching strategic desertion off and on (model_design §2).
7. **IRV per WK, with and without Zweitstimmendeckung** (B13, A6). This shows how much of the
   AfD's WK strength survives second preferences; it also feeds the two-round system (B14) and
   the Swiss model (D4).
8. **Approval (single-winner and PAV) and Condorcet benchmark** (B18–B20), sensitive to the
   approval cut-off. Run as a robustness grid.

**3. Need new districting**
9. **Regional district PR (L/RB) with an optional national compensatory tier** (B8/B9/B10/B11:
   Spain-like DH per Land, Danish/Swedish adjustment seats, biproportional). Needs only the
   WK→RB lookup. Then **STV in 3–5-WK districts** (B12), which needs WK adjacency from the
   Bundeswahlleiterin WK geometry (shapefile) and a simple contiguous greedy merge within
   Länder.

**4. Second chamber**
10. **Bundesrat status quo** (D1): a table of current state governments (party composition) and
    Art. 51 weights, coalition classification (own / mixed-abstain / opposition), test against
    35 of 69. Counterfactual Landtage come from the simulated electorate with C-rules. Then
    **Senatsmodell variants** (D2 FPTP 2/Land, D3 STV, D5 Austrian proportional delegation),
    which reuse the FPTP/STV/DH code above.

Data gaps to fill: WK→Regierungsbezirk lookup; WK adjacency (geometry); a dated table of the 16
state governments and Landtag seat compositions; declared pre-electoral alliances (for B4/B17)
as a scenario input; turnout model between rounds (B14).
