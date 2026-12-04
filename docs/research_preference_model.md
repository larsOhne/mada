# Research: modelling voter preferences for synthetic Bundestag elections

Goal: a generator of synthetic electorates whose individual voters carry **full preference
information** (utilities over all parties + abstention), calibrated so that aggregate
outcomes reproduce real federal elections (2013, 2017, 2021, 2025). Full preferences are
required so that counterfactual ballots (backup/Ersatzstimme, ranked, approval) can be
derived when we change the electoral system.

## 1. Modelling approaches

| Approach | Full preferences? | Fit to aggregates | Notes |
|---|---|---|---|
| Spatial / proximity (1–2D), U = −w·‖x_i − z_j‖² | yes | moderate alone | Standard tool for voting-rule simulation; Tideman & Plassmann find spatial models reproduce real elections far better than pure valence/impartial-culture models ([Public Choice 2014](https://econpapers.repec.org/RePEc:kap:pubcho:v:158:y:2014:i:3:p:331-357)). Party positions from CHES (econ L-R, GAL-TAN). |
| Random utility (conditional / mixed logit), U_ij = α_j − β·d(x_i,z_j) + ε_ij | yes | good — valence α absorbs level differences, random coefficients give realistic substitution | Political-science workhorse for German vote choice (Mauerer, Thurner & Debus, [WEP 2015](https://epub.ub.uni-muenchen.de/19151/1/LassoParty.TR.pdf); Tutz & Mauerer [arXiv 2011.02688](https://arxiv.org/abs/2011.02688)). |
| Dirichlet-multinomial "top-down" | no (shares only) | very good | Forecasting approach, e.g. the Zweitstimme model (Stoetzer, Neunhoeffer, Gschwend, Munzert et al., [2021](https://www.sowi.uni-mannheim.de/media/Lehrstuehle/sowi/Gschwend/Article/zweitstimme_model_a_dynamic_forecast_of_the_2021_german_federal_election.pdf); [Erfort et al. 2025](https://www.sowi.uni-mannheim.de/media/Lehrstuehle/sowi/Gschwend/Article/Erfort_et_al_PS_2025.pdf)). Useful as calibration target / scenario source, not as preference generator. |
| Latent-class voter types | yes (per-class utility) | good, interpretable | Natural mixture layer on top of random utility. |

Also relevant later: Kedar's compensational / policy-balancing voting (voters target coalition
policy outcomes, not nearest party).

**Choice:** mixed logit = region-specific party valence + 2D spatial distance + random noise.
It yields full utility vectors and can be made to match observed shares exactly.

## 2. Second preferences / party potential

- Best measures: propensity-to-vote (PTV, 0–10) and like/dislike thermometers (Skalometer).
  Van der Eijk & Kroh show using information beyond first choice improves estimation.
- Calibration targets: correlation matrix of party ratings, and "second-highest-rated party"
  matrix conditional on vote choice (e.g. where CDU voters go second).
- Data:
  - **GLES** (ZA7701/ZA7702 etc.): thermometers + recalled Erst-/Zweitstimme. Via GESIS — likely
    needs a free account, academic-use licence (not verified, access page returned 403).
  - **CSES Module 5 (Germany 2021)**: free download; like/dislike + party L-R placements (to confirm in codebook).
  - **European Election Study**: PTVs for German parties (to confirm).
  - **CHES 2024**: expert party positions 1999–2024 (chesdata.eu).
  - **Manifesto Project**: needs free API key.
  - **Wahl-O-Mat**: official bpb datasets since 2021, community archive `gockelhahn/qual-o-mat-data`
    for earlier years; PCA of party answers → party positions.

## 3. Calibration strategy

- **Levels:** party valence per Land (optionally per Wahlkreis), solved by BLP-style share
  inversion (contraction mapping) so simulated Zweitstimme shares match official results exactly.
- **Structure:** spatial weight β, random-coefficient variance, noise scale fitted to survey
  second-preference matrices and the national Erst×Zweitstimme split-ticket table
  (repräsentative Wahlstatistik; e.g. 2021: 92.1 % of CSU list voters also gave CSU their
  Erststimme vs. 27.4 % for FDP — [bpb](https://www.bpb.de/nachschlagen/zahlen-und-fakten/bundestagswahlen/205711/stimmensplitting)).
- **Erststimme:** same utility + candidate/incumbent bonus + strategic viability term
  γ·log P(competitive) (cf. Gschwend 2007 on strategic ticket-splitting); γ fitted to 299 constituency results.
- **Ecological inference caveat:** aggregates cannot identify individual preferences → take
  substitution patterns from surveys, levels from results. R×C EI (PyEI) as an optional tool.
- **Strategic behaviour must be a separate, switchable ballot-formation layer** on top of
  "sincere" utilities — otherwise counterfactuals (e.g. no threshold) inherit behaviour learned
  under the old rules (e.g. FDP Leihstimmen, wasted-vote avoidance).

## 4. Pragmatic v1 plan

1. Party positions in 2D (CHES econ L-R, GAL-TAN), incl. BSW for 2025; cross-check with Wahl-O-Mat PCA.
2. Voters: ideal points from a Gaussian (mixture) per Land; U_ij = α_{j,Land} − β‖x_i − z_j‖² + Gumbel ε; abstention option.
3. Invert α per Land/Wahlkreis to reproduce official Zweitstimme results 2013–2025.
4. Tune β and noise scale to second-preference / split-ticket targets.
5. Erststimme = Zweitstimme utility + incumbent bonus + viability term.
6. Emit utility matrix per voter → derive plurality, approval, ranked, backup ballots → feed seat allocators (2025 law, 2013–21 law, reform variants) → coalition analysis.

Extensions: correlated errors (nested by bloc), latent classes, Bayesian estimation (PyMC),
Zensus covariates per Wahlkreis, coalition-expectation utilities, year-specific positions,
poll-based scenarios.
