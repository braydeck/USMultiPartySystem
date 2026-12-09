# Methodology

How 45,214 survey responses become a ten-party legislature. Every step uses a
published method; the goal is a transparent, reproducible pipeline, not a forecast.

## Data

**2024 Cooperative Election Study (CES)**, Harvard/YouGov. The CES is one of the
largest academic surveys of US political opinion (~60,000 respondents). The analysis
sample is **N = 45,214** after listwise deletion on the 24 policy items used for the
factor model plus the post-stratification weight (`commonpostweight`). Raw CES
microdata is downloaded from the source (Harvard Dataverse), not redistributed here;
see [`DATA_SOURCES.md`](DATA_SOURCES.md).

## 1. Factor analysis (5 ideological dimensions)

Polychoric exploratory factor analysis (EFA) with oblique (oblimin) rotation reduces
24 policy items to **5 latent dimensions**:

| Factor | Reads as |
|--------|----------|
| F1 — Security & Order | policing, border enforcement, surveillance |
| F2 — Institutional Distrust | belief that elections are run fairly |
| F3 — Government Distrust | general trust in federal and state government |
| F4 — Religious Traditionalism | church attendance, abortion, same-sex marriage |
| F5 — Populist Conservatism | immigration, fiscal, and racial-traditionalism cluster |

These are latent factors, not imposed categories: they are the patterns that emerge
from how responses actually correlate. Full item loadings are in
[`EFA_FACTORS.md`](EFA_FACTORS.md).

## 2. Clustering (the parties)

A Dirichlet Process Gaussian Mixture Model (DPGMM) groups respondents by their 5
factor scores into **9 clusters**, each kept as a party. Parties are not named by hand; the
labels are assigned afterward from each cluster's factor profile.

The number of clusters is a cap, and the DPGMM fills whatever cap it is given (all 15 at a cap
of 15), so the cap is chosen on stability (`analysis/efa/exploration/k_stability/fair_compare.py`).
At 9, the 20 seeds reach 3 distinct solutions and no party dissolves when respondents are
resampled. At 10 they reach 6, and the tenth party, Order & Opportunity (a law-and-order,
economically progressive bloc), dissolves under resampling and folds mostly into CON at 9. The
published typology is the solution most seeds reach (11 of 20), best lower bound within it. Most
voters sit in one continuous mass (HDBSCAN finds only the hard right and the left as separate
dense groups), so the borders between neighboring parties are approximate. The bootstrap carries
that into every interval: each draw refits the parties on its resample before its election runs
(`analysis/bootstrap/recluster.py`).

Party IDs keep the ten-party numbering (CON 0 ... PRG 9) with slot 7 unused. Scripts take the
parties that hold voters from `pipeline/party_codes.py`, so an empty slot fields no candidates
and appears in no output.

## 3. Ballot generation

The rule lives in `pipeline/hybrid_ballots.py`, which every party-line ballot generator imports
(House and Senate runners, presidential and party ballots, bootstrap draws, dissolve scenarios);
the theory is `docs/framework.md`, "A ballot ranks the voter's own party first, then the rest by
distance".

- **Rank 1** is the voter's own party: the highest DPGMM membership probability, the same one
  that assigns respondents to parties.
- **Ranks 2+** order the other parties by Mahalanobis distance from the voter's raw factor scores
  (`FS_RT/TR/SO/PC`) to each party's mean, under the pooled within-party covariance, so no party
  gains from being large or broad. Means and covariance come from one unweighted M-step on the
  posteriors in use: the saved typology, a bootstrap draw's refit, or a dissolve scenario's
  renormalized posteriors. `DISTANCE = "euclidean"` switches ranks 2+ to standardized Euclidean.

`hybrid_scores()` returns scores whose descending order is the party ranking; the values only
order parties and never size a slate. Within a party the slate order is fixed and identical for
every voter, so a ballot reads as a sequence of party blocks and models slate voting at the
strong-discipline limit.

**Slate size** follows the Droop rule on each party's expected vote, its mean membership
probability under the turnout weights of the stop being built (`n_candidates_for_district()` in
`pipeline/pure_only/run_pure_multi_house_stv.py`): a party expecting *k* quotas runs *k*+1
candidates, capped at half the seats plus one, and every party with voters runs at least one.
House districts apply it with their own magnitude; the Senate's first round, which winnows each
state's field to five finalists, applies it with five seats (one to three candidates per party,
about 11 per state). Slates therefore differ by turnout stop.

The crossover field and its variant candidates keep posterior scoring with factor-space proximity
(`compute_candidate_scores_hybrid()` in `pipeline/generate_factor_deviation_ballots.py`). Single
Race party-against-party races use the hybrid rule: a voter whose own party is running votes for
it, and any other voter votes for the nearer party by the same pooled distance
(`viz/src/lib/singleRace.ts`, geometry from `pipeline/build_single_race_data.py`).

Two candidate fields are generated:
- **Party-line** — one or more candidates per party, sized by the rule above (`STY_1`, `STY_2`, …).
- **Crossover** — 10 base candidates plus 28 variants, each shifted ±25% of the
  inter-party standard deviation on one axis (e.g. `STY_hi_so`, `CON_lo_pc`).

## 3b. Ballot depth

Real voters rank only their top few candidates, not the whole field. A **ballot-depth**
control models this by truncating each ballot to its top *N* ranks (3 / 5 / 7 / 10 / rank-all;
default **7**). Truncated ballots **exhaust**: once all *N* ranked choices are elected or
eliminated, the ballot goes dead and can no longer transfer. Depth has two distinct effects:

- **Multi-seat (STV House):** exhaustion makes the field *collapse* before every seat reaches
  the Droop quota, so late seats are filled **below quota**. This tracks vote *concentration*,
  not district magnitude — it is worst in homogeneous/rural districts where the field genuinely
  collapses (≈35% below quota at top-3 vs an ≈8% floor at full ranking; the app surfaces this as
  "seats won below quota"). It is *not* mainly an exhaustion artifact: concentrated districts sit
  well above the floor even at full ranking.
- **Single-winner finalist selection (Senate, President):** a top-*N* winnow can eliminate the
  broad-appeal (Condorcet) candidate before the final round — a center-squeeze — changing which
  five finalists advance. The Senate winnows its field (about 11 candidates per state) at rank-7; the presidential
  general takes the rank-7 primary finalists. Both then **full-rank the final five** (there is
  nothing to truncate past five). At top-3 the consensus party (STY) drops out of several
  contests and the concentrated-base party (LP) gains — e.g. three Senate seats shift, and the
  general-election Condorcet winner flips from STY to LBR.

House and Primary expose the depth toggle; Senate and the presidential general are baked at
rank-7 (their finalists reflect it, the final five are ranked fully). Implementation: the pipeline
reads `BALLOT_DEPTH=N` / `--depth=N` and writes parallel `*_topN` output trees; the viz reads the
`housePartyList`, `primaryDepth`, `generalDepth`, and `houseVoteModelDepth` bundles.

## 4. Elections

| Office | Method | Output |
|--------|--------|--------|
| House (873 seats, 150 multi-member districts; 1,726 over 243 under the triple Wyoming rule) | STV — Droop quota, weighted inclusive Gregory surplus transfers | `pure_multi/house/`, `factor_deviation/house/` |
| Senate (51 seats) | IRV and Ranked-Pairs Condorcet | `pure_multi/senate/`, `factor_deviation/senate/` |
| President | Rolling STV primary, then IRV + Condorcet general | `pure_multi/`, `factor_deviation/` |

Each office is run under both candidate fields and (for single-seat offices) both
counting methods, producing the four scenarios the app compares.

## Reproducibility

- Pipeline scripts live in [`../pipeline/`](../pipeline); the published per-party
  numbers come from the viz data files (see [`DATA_SOURCES.md`](DATA_SOURCES.md)).
- `python pipeline/print_canonical_numbers.py` prints the canonical House and Senate
  results straight from the viz data, so any figure quoted in a write-up can be checked.
- Apportionment: Hamilton method, ~380,000 people per seat (2020 Census).

## Caveats

This is a simulation, not a prediction. It assumes **sincere voting** (no strategic
ranking), a **static ideological space** (the factor structure is fit once and held
fixed), a fixed **ballot depth** (voters rank a set number of candidates rather than a
behavioral distribution of depths), and **perfect party cohesion** in the legislation model. Party formation,
candidate emergence, campaign dynamics, money, and media are all absent. The CES sample
also skews more educated and engaged than the voting public. Full limitations are in
the app's "What Is This?" page under Caveats.
