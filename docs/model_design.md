# Model design (v1)

Pipeline:

```
official results ─┐
party positions ──┼─► calibrated electorate ─► ballots under rule R ─► seat allocation under law L ─► coalitions
survey targets ───┘   (voters × utilities)     (sincere / strategic)   (2025, 2020, reforms)          (majorities)
```

## 1. Electorate (preference model)
Each synthetic voter i lives in a Wahlkreis w (Land l). For each party j (plus abstention):

    U_ij = α_{j,w} − β_i · ‖x_i − z_j‖²_W + ε_ij,    ε ~ Gumbel(σ)

- z_j: party position in 2D (econ left-right, GAL-TAN) from CHES, cross-checked with Wahl-O-Mat PCA.
- x_i: voter ideal point drawn from a per-Land (later per-Wahlkreis) Gaussian mixture.
- α_{j,w}: valence by party and Wahlkreis, solved by share inversion (BLP contraction) so the expected
  Zweitstimme shares reproduce the official result exactly. Abstention = outside option (α_0 = 0)
  calibrated to turnout.
- β_i (random coefficient), σ, W: control how concentrated second preferences are; fitted to
  second-preference / split-ticket targets (survey data if obtainable, otherwise published
  split-ticket tables from the repräsentative Wahlstatistik and bpb summaries).
- Output: a utility matrix per voter, so plurality, approval, ranked and backup ballots can all be derived.

Scale: utilities are computed for a weighted sample (e.g. 1–5k voters per Wahlkreis); shares are
expectations under logit choice, so sampling noise only affects higher-order statistics.

## 2. Ballot formation (separate, switchable layer)
- **Zweitstimme, sincere**: argmax U.
- **Strategic threshold behaviour**: optional desertion from parties expected to miss the threshold,
  with expectations taken from the sincere outcome (+ noise). Must be off/on independently so reforms
  aren't evaluated with behaviour learned under the old rules.
- **Erststimme**: U + candidate/incumbent bonus + γ·viability term (strategic, fitted to the
  299 constituency results).
- **Backup vote / ranked ballot**: derived from the utility order.

## 3. Seat allocation
Implement and validate against the official Sitzberechnungen (see `spec_seat_allocation.md`):
2025 law, 2020 law (2021), 2013/2017 law, plus parametrised reforms (threshold, Grundmandatsklausel,
joint CDU/CSU threshold, backup vote, apportionment method, house size).

## 4. Coalition analysis
For each simulated parliament: enumerate minimal winning coalitions, flag politically plausible ones
(configurable exclusions, e.g. AfD Brandmauer), and aggregate over Monte Carlo draws
(perturbing valence with poll-like noise) → probability that each coalition has a majority under each law.

## Calibration and validation
- In-sample: reproduce 2013–2025 Zweitstimme shares at Wahlkreis level (exact by construction),
  Erststimme winners (target ≥ 95 % correct), split-ticket rates.
- Seat allocator: exact match with official seat counts for 2021 and 2025, plus the cross-law
  recomputations published by the Bundeswahlleiterin.
- Out-of-sample: fit structural parameters (β, σ, γ) on 2013–2021, check 2025 Erststimme winners
  given 2025 Zweitstimme shares.

## Build order
1. `mada.data`: parsers → tidy table (year, level, area, parent, party, vote, count).
2. `mada.seats`: Sainte-Laguë + 2025 law + 2020 law, with validation tests.
3. `mada.positions`: CHES/Wahl-O-Mat → party coordinates per year.
4. `mada.electorate`: voter sampling, share inversion, ballot generation.
5. `mada.coalitions` + reform scenarios.

## Open questions
- Survey data for second preferences: can someone register at GESIS (GLES) or CSES and drop the
  files into `data/raw/survey/`? Without it, second preferences rely on the spatial structure plus
  aggregate split-ticket numbers.
- Which "plausible coalition" rules to apply (Brandmauer etc.)? Keep configurable.
