# START HERE

Repo: `/Users/bdecker/Local Projects/Personal/STV`. Direct push to `main`, no PR workflow.
This file auto-loads every session for this project only. Keep it short and current; when
something here goes stale, fix it here rather than adding a second note elsewhere.

Main-line app work: read `viz/NEXT.md` first (where it stands, what's next); app display rulings are in
`viz/DECISIONS.md`.

Theory: `docs/framework.md` (what the simulation claims, its assumptions, the validation program; outranks the code).
Supporting docs: `docs/METHODOLOGY.md` (how the pipeline works; stale on counts as of 2026-12-07), `docs/EFA_FACTORS.md` (full
factor loadings), `docs/DATA_SOURCES.md` (which file is authoritative for a given number).
`docs/AGENTS.md`, `AGENT_CONTEXT.md` and `PROJECT_GUIDE.md` were deleted 2026-09-12; they
described a two-worktree layout that no longer exists and held nothing the three above lack.

## What this is

A simulation of American elections under proportional representation, built from 2024 CES
survey data. A polychoric EFA reduces 41 policy items to 4 ideological factors; a Dirichlet
Process Gaussian Mixture Model clusters respondents into 9 voter types, and each cluster
becomes a party. Those parties then contest a House, a Senate, a presidency, and a legislative
agenda under several counting rules. The point is that the counting rule changes the answer.

The deliverable is a React + TypeScript + Vite + Tailwind + shadcn app in `viz/`, deployed to
Cloudflare.

## Invariants

| Fact | Value |
|---|---|
| Respondents | **49,431**: every post-weighted respondent who answered at least half of each factor's primary items (available-item scoring, nine-party typology of 2026-11-04). Not 45,214, the old listwise count. |
| Parties | **9**, the cap-9 modal solution of the revised §3c rule on the four plain factor scores (ruled 2026-11-04, `analysis/efa/exploration/listwise_check/DECISIONS.md`): 17 of 20 seeds reach it, 8 of 9 clusters stable under resampling (LP at 0.75). The DPGMM fills every component it is given, so the count is a cap. Borders between neighboring parties are approximate; the re-clustering bootstrap carries that into every interval. No party is protected: a new typology may add, merge or drop parties on the evidence. |
| House chamber | **873 seats** (double magnitude), 1,726 (triple) in every payload, which counts DC as a state. The app's default drops DC's district (2 seats double, 4 triple): **871 / 1,722**. **Not 435.** |
| House districts | 154 double, 278 triple, seats following each district's people (2-9 double, 3-10 triple, the smallest states being one statewide district; big counties cut by ZIP; redrawn 2026-11-11). MMP and Single Race instead use the 436 real 119th-Congress districts. |
| Senate | 51 modelled races (50 states plus DC) in every payload. The app's default drops DC: **100 seats, 51 for a majority**; 102 and 52 with DC statehood on |
| Electoral college | 975 electors |
| Cluster to party | 0 CON, 1 LBR (Labor), 2 STY, 3 NAT, 5 LP, 6 CUP (Civic Union), 7 OAO (Order and Opportunity), 8 DSA, 9 PRG. Slot 4 (DAL) holds no voters. Left-right order is how often the parties vote together (first MDS dimension of party-majority agreement on the 37 Legislation bills, ruled 2026-11-06): DSA PRG LBR CUP STY OAO CON LP NAT (`analysis/coalitions/vote_agreement.py` → `data/processed/party_order.csv` → `party_codes.LEFT_RIGHT`, and it rewrites `F5_ORDER`). IDs stay stable across typologies; scripts get the live parties from `pipeline/party_codes.py`, which reads them off the typology, and keep length-10 arrays only where `prob_cluster_0..9` is positional. |
| App defaults | ballot depth `top7`, turnout gap `5%`, magnitude `double`, field `rawMulti`, DC statehood off (`dc`, ruled 2026-12-03) |

Before quoting any chamber-level count, sum it out of the JSON. Do not reach for 435.

**DC statehood** (settings-bar toggle on Senate, House, Legislation; default off, ruled 2026-12-03). Payloads
stay built with DC as a state; the app drops DC's seats: `viz/src/lib/dc.ts` (Senate rows, bootstrap states,
fusion Senate columns, majorities, labels) and `viz/src/lib/dcHouse.ts` (House configs subtract DC's own
`byState` row; bundled national summaries read `viz/src/data/dcHouseSeats.json` from
`pipeline/build_dc_seats.py`). Legislation computes every passage chance from the DC-free seat maps when DC is
off (the precomputed columns include DC). DC keeps 4 electors under the 23rd Amendment, so the presidency is
unchanged. Bootstrap seat ranges and national shares still include DC, deferred (a range edge moves by at most
DC's own seats). `docs/AGENT_SUMMARY.md` tables count DC and say so in a note.

## The four factors

App keys (`pipeline/factor_keys.py`): F1 Security & Order (= −FS_SO), F2 Government Distrust
(= FS_TR), F4 Cultural Conservatism (= FS_RT), F5 Economic Conservatism (= −FS_PC). F3 retired.
The raw FS_SO and FS_PC scores run high = liberal (r −0.58 with ideo5), so anything that shows
or describes a position uses the keyed `FS_F*` columns of `efa_factor_scores.csv`; clustering,
ballots and the bootstrap use the raw `FS_RT/TR/SO/PC`, which are sign-invariant there.
Parties separate most on F4 (η² 0.74), then F1 and F5 (0.69), least on F2 (0.23).

Scores come from `analysis/efa/pipeline/efa_revised.py` (41 items, pairwise polychoric, PAF +
oblimin, available-item scoring, no residualization). Party IDs are pinned through
`data/processed/party_id_reference.csv`; `dpgmm_clustering.py` keeps seed 52, the best lower
bound in the modal solution. A new typology is rebuilt with `pipeline/rebuild_from_typology.py`:
`check_stale.py --regenerate` covers only the house trees and the payloads.

The quiz has a short (25-item) and long (40-item) version (the 41 factor items less the out-of-date
TikTok item, `QUIZ_EXCLUDE`), keys and classifier built by
`viz/scripts/make_quiz_questions.py` then `analysis/efa/build_quiz_shortform.py`.

## How a voter becomes a ballot

The DPGMM gives each respondent a membership probability across the nine clusters. Rank 1 is
the party with the highest probability (each voter's party). Ranks 2+ order the other parties by
Mahalanobis distance from the voter's raw factor scores (FS_RT/TR/SO/PC) to each party's mean,
under the pooled within-party covariance; means and covariance come from one unweighted M-step on
the posteriors in use (ruled 2026-12-07, `docs/framework.md`). The rule lives in one module,
`pipeline/hybrid_ballots.py`, which every ballot generator imports (presidential and party
ballots, House and Senate runners, representation by choice, quota flows, bootstrap draws,
dissolve scenarios); its `DISTANCE` switch also offers standardized Euclidean. A bootstrap draw
computes its own centers from its refit; a dissolve scenario from its renormalized posteriors.
Slate order within a party is fixed and identical for every voter, so the model represents
slate voting at the strong-discipline limit. A slate's size never comes from the ranking: each
party's expected vote (mean posterior under the turnout-scaled weights of the stop being built)
goes through `n_candidates_for_district()`, in House districts and, with 5 seats, in the
Senate's first round. So slates differ by turnout stop. Single Race party-vs-party races use
the same rule in the browser (`viz/src/lib/singleRace.ts`, geometry shipped by
`pipeline/build_single_race_data.py`); rank 1 is held at the unmoved posterior when the opinion
slider moves scores. The crossover field still ranks lower preferences by the posterior, and so
do Single Race races with a variant or generic DEM/IND/REP candidate.

Two candidate fields exist. **`rawMulti` (pure_multi) is the only one displayed**: pure party
candidates, 1 to 3 per party by local strength. The **crossover** (`factor_deviation`) field
adds ideologically shifted variant candidates and is reachable only via `?lab=crossover`.

## The ten tabs

| Tab | What it simulates |
|---|---|
| **Overview** | Headline results, turnout robustness, the case for the whole thing |
| **Party Quiz** | Answer real CES items, get scored on the 4 factors, land in a party |
| **Parties** | Party platforms, factor positions, comparison against today's DEM/IND/REP |
| **Presidency** | *Qualifying round* (formerly the primary; never "primary" in copy): 27 candidates (9 parties × 3) through a 4-stage rolling-electorate STV winnow (Retail 27→12, Pod A 12→9, Pod C 9→7, Pod B/D 7→5). *Runoff:* national IRV, per-state IRV, and Ranked Pairs Condorcet over the 5 finalists, plus an electoral-college cartogram and a top-two reduction. *Count: Plurality + fusion* swaps in party endorsements, a plurality per state and the college under current law |
| **Senate** | Two stages per state: a rank-7 STV winnow of ~11 candidates (9 to 13, Droop-sized slates) to 5 finalists, then IRV or Condorcet over those 5 **fully ranked**. No depth toggle. *Method: Plurality + fusion* elects by plurality with party endorsements instead |
| **House** | Four systems on the same ballots: **STV** (multi-member, Droop quota, weighted inclusive Gregory), **Party List** (Sainte-Laguë), **MMP** (compensatory, real 119th districts + per-state top-off), and a **~20% per-state reserve** tier layered on STV or List. Toggles: system, magnitude, depth, turnout, reserve |
| **Single Race** | FPTP head-to-head in a real 119th district, with opinion and turnout sliders |
| **Legislation** | Bill-by-bill floor-vote probabilities for House and Senate, baked at rank-7 chambers and depth-7 president. Two models: **chamber vote model** (sum of independent binomials over observed per-party support) and **candidate vote model** (per-bill logistic regression on the 4 factors, predicting from party centroids). Their disagreement is the "divergence" finding |
| **IRV Case Studies** | Real Alaska and Maine cast vote records, not simulation |
| **What Is This?** | Methodology, the nine parties, voting systems, turnout, caveats |

`polarization/` is a separate cross-national study (V-Dem / QoG) with its own README and
FINDINGS; it does not feed the app.

## Turnout and depth

**Turnout** weights each respondent by their cluster's validated 2024 turnout (CES `TS_g2024`,
Spec 1, roughly 59% weighted national). The `part` URL param picks a gap stop: 0, 5, 10, 15,
20, 25, 30. Default 5%. Every stop is a parallel `_turnout` / `_lNN` output tree.

**Ballot depth** is 3 / 5 / 7 / 10 / rank-all, default 7, exposed on House STV and the qualifying round.
Senate, presidential runoff, and Legislation are baked at rank-7.

## Where numbers come from

Displayed numbers live in `viz/src/data/*.json` (bundled) and `viz/public/data/*.json`
(fetched lazily). `viz/scripts/prepare_data.py` converts pipeline CSVs into most of them;
`pipeline/build_*.py` writes the rest.

`docs/AGENT_SUMMARY.md` (every headline result at the app defaults, as tables) and
`PARTY_PROFILES.md` are generated from those payloads by `scripts/build_agent_summary.py` and
`scripts/build_party_profiles.py`. Rerun both after any payload rebuild; never edit them by hand.

**Dissolve scenarios** (`?dissolve=NAT-LP`, the Dissolve dropdown in the settings bar on Presidency,
Senate, House, Legislation): all 510 combinations at every turnout stop, depth and map, built by
`pipeline/build_dissolve_scenarios.py` (~9 h on 6 processes, resumable; `--check` must first reproduce
all 124 committed payload files) into `data/dissolve_store/` (gitignored, ~600 MB gzip). Each file is
the full-field payload of the same name rerun without the dissolved parties, so tabs swap files rather
than special-case views; only bootstrap ranges are missing. Dev serves the store through
`viz/vite.config.ts`; production reads the R2 bucket bound as `DISSOLVE` via
`viz/functions/data/dissolve/[[path]].ts`. A dissolved party's posterior column is zeroed and
renormalized, slates resize to the new shares, turnout stays per person. A new typology means
`--run --force`; `check_stale.py` reads the store's own `manifest.json`. After any store rebuild,
run `pipeline/upload_dissolve_store.sh` without asking (standing, ruled 2026-12-09): production reads the
R2 bucket, never the repo, so an un-uploaded store leaves the live Dissolve dropdown on old results.

**Plurality + fusion** (Senate method, Presidency count): coalitions come from `analysis/fusion/coalitions.py`.
Every party starts alone; the two lines whose factor-space shapes overlap most merge (a line's shape is the
weighted mean and covariance of all its voters, recomputed as parties join; overlap is the Bhattacharyya
coefficient, 0-100), until no two lines overlap by the floor setting; there is no majority target (ruled 2026-12-02:
a support target let a line stop at 51% of voters' favorites with 37% of the vote, a vote target built grand
coalitions). Voters vote their own party's line, which counts for the nominee it endorses (endorsement pull 100%,
ruled 2026-12-08). A party stays on its line when more than half its voters rank the line's nominee above the
strongest rival line's nominee (the other line with the most votes at that point in formation), and otherwise moves
to that rival's line; the same check decides whether a merger holds. Other nominees do not count (ruled 2026-12-08:
checked against every nominee, DSA's lone candidate vetoed the center-left merger). Each line nominates the member whose shape best fits the coalition's (default, ruled 2026-12-03: average
ballot position, the other rule, mostly rewards the largest member and nominated Nationalist, whom half of
Conservative's voters would not vote for). A party no coalition takes in runs its own candidate (DSA nationally at
every setting; under state-by-state coalitions DSA endorses a Progressive or Labor nominee in 7 states at the defaults). Coalitions form once,
nationally, and run in every race by default (each state picks its Senate nominee within each national line); a
toggle lets each state's Senate race form its own. Both form again in every resample. Settings: coalition scope,
overlap floor (21/24.5/28, default 21: midpoints of the overlap ranges that give two blocs, three blocs, and the closest pairs only), endorsement pull (default 100; 0/25/50 are sensitivity stops). The nominee rule (best fit) and how a voter
whose party has no nominee votes (next choice; the split model divided one vote into fractions) have no control on
the page since 2026-12-03, but stay in the payload and reach the page through `frule`/`fmodel` in the URL. Every setting at every turnout stop is precomputed by
`analysis/fusion/fusion_plurality.py` (~29 min) into `viz/public/data/fusion/fusionL<stop>.json`;
`viz/src/lib/fusion.ts` looks settings up, `viz/src/lib/coalitionShapes.ts` redoes the shape math for the
formation chart. The payload also carries each party's makeup by pid3 and 2024/2020 vote, Democratic and
Republican shapes, and how Harris and Trump voters vote at each setting, for `TwoPartyCard.tsx` and the formation
chart's today's-parties toggle (Brayden's thesis: fusion rebuilds the two parties). Tests: `python3 analysis/fusion/test_coalitions.py`. Write-up `docs/analysis/fusion_plurality.md`.

**Trace a number to its JSON, then to the script that writes that JSON, before explaining it.**
Reading a script in `pipeline/` is not evidence the app uses it. Use
`grep -rln <module> pipeline/` to check for a live importer.

## The traps

0. **Approval of actors never enters an item pool.** Presidential, Congress, SCOTUS, governor and
   legislator approval (`CC24_312*`, and ANES equivalents) measure who holds power and how they are
   doing, not ideology. Don't propose them back, including Congress approval on the grounds that its
   party-ID R² is low or that available-item scoring removes its missingness cost. Institutional
   *trust* items are a different category and stay in (`docs/EFA_ITEM_SELECTION_ROBUSTNESS.md` Stage A).

1. **Ballot depth counts CANDIDATES, not parties.** Every party fields at least one candidate
   per district and strong parties field 2 to 4 (11.7 candidates across 9 parties per district
   on the double map, 12.3 triple), so a depth-7 House ballot reaches about **5 parties** at the
   defaults (5.29 on the double map, 4.96 triple; turnout-weighted, measured 2026-12-07 on the
   landed rules), never 7. Sizing is `n_candidates_for_district()` in
   `pipeline/pure_only/run_pure_multi_house_stv.py` (a party expecting k Droop quotas runs k+1) on
   each party's turnout-weighted share at the stop being built; the Senate winnow uses the same
   rule with 5 seats (the old 12/5/1% thresholds are gone).

2. **`pipeline/party_stv.py` is dead code**, but `party_ballots.csv` is NOT. Only
   `run_party_*.py` import the module and nothing displayed reads its output. The ballots file
   is separate: `prepare_data.py` reads `pure_multi/party_ballots.csv` to build
   `houseTransfers.json`, which the House tab imports.

3. **Party List counts each voter's top party on purpose.** `run_pure_multi_house_stv.py`
   scores candidates with `prob_cluster_k`, so STV's rank-1 already *is* the argmax. Matching
   the vote definition makes a list-versus-STV gap purely about the counting rule. Settled.

4. **Join respondent files by `caseid`, never by a re-derived mask.** `efa_factor_scores.csv` and
   `typology_cluster_assignments.csv` are row-aligned and both carry `caseid`; join the DTA with
   `.set_index('caseid').loc[typ.caseid]`. The old `ITEMS_24` `notna()` mask selects 45,214 rows,
   not the 49,431 of the four-factor typology, so a positional join on it is silently wrong.

5. **Below-quota seats come from shallow ballots.** When the continuing candidates run down to
   the seats remaining, the engine elects them regardless of quota (`run_pure_multi_house_stv.py:280`),
   the ordinary STV end-game. How often that fills a seat below quota depends on ballot depth:
   19.6% of seats at top-3 (171 of 873, in 122 of 154 districts), 4.2% at top-5 (37 seats), 0.8%
   at top-7 (7 seats, 7 districts), and none at top-10 or full ranking. Benchmark a figure before
   calling it high: one such seat in each of the 154 districts would be 17.6%. Measured 2026-12-15
   at the 5% stop on the double map by `analysis/about/below_quota_by_depth.py` (CSV beside it;
   DC-dropped shares are the same to a tenth); re-measure after any rebuild.

6. **`id` is the correct FD axis label.** Do not re-run `rename_ae_to_es.py`.

7. **`prepare_data.py` alone is not the whole build.** It writes the pre-rank-7 Legislation and
   Senate files, so it must be followed by `build_legislation_rank7.py` and
   `build_senate_rank7.py` or those tabs silently revert. Full sequence:
   ```
   python3 viz/scripts/prepare_data.py
   python3 pipeline/build_legislation_rank7.py
   python3 pipeline/build_senate_rank7.py
   ```
   **Then run `npm test` in `viz/`, not just `tsc` and `npm run build`.** Several tests assert
   against the real payloads in `viz/src/data/` (the contested-state set in
   `senateDelegations.test.ts`, for one), so a data regeneration can turn the suite red while
   the type check and the build both stay green. That is how a broken test rode along in
   56db6d5 for four commits.

8. **The senate bootstrap and `build_senate_rank7.py` must run at the same depth.**
   `analysis/bootstrap/contests.py` resamples the senate, and `viz/src/data/uncertainty*.json`
   is what the Senate map, the modal winner, and the two-winner split actually render.
   `pureMultiSenate*.json` only supplies the fallback fill. If the two are built at different
   depths the page shows one model and the observed files hold another, which is invisible
   because the map colors by `u.modal`. Note `sen.main(ballot_depth=N)` reassigns its global
   `OUTPUT_DIR` to `<parent>_topN/senate`, so read back where it wrote, not where you pointed it.

   **Every bootstrap draw re-clusters** (`analysis/bootstrap/recluster.py`): the parties are
   refit on the draw's resample, then the draw's elections run on that same resample, so the
   intervals carry party uncertainty as well as vote noise. Fits are cached in
   `data/bootstrap_cache/` (gitignored); delete it after a new typology. `analysis/bootstrap_house.py` reruns only the
   House on those fits for every other map and depth (`viz/public/data/houseSeatRanges.json`);
   `bootstrap_partylist.py` covers all four maps. `--fixed-parties` on
   the three bootstrap scripts restores the old fixed-party harness. The Senate split cutoff
   (`SPLIT_THRESHOLD_PP` in `viz/src/lib/senateDelegations.ts`) was chosen on these draws'
   per-state gaps and must be re-measured whenever the parties change.

9. **Committed outputs drift silently when an input changes and nothing re-runs.** Run
   `python3 pipeline/check_stale.py` (1s) — it hashes every declared input against
   `data/outputs/.verified.json` and names the groups that need rebuilding. `--regenerate`
   (~30 min, mostly fusion) rebuilds everything, diffs, and rewrites the stamp; commit the stamp with the
   outputs. This is what caught nothing in July, when a county-split file changed and
   73 of 74 house trees sat stale for six weeks.

   When verifying a pipeline **edit**, still never diff against HEAD: the runners rewrite their
   own committed output on a no-op re-run. Run the unedited code, snapshot, apply the edit,
   re-run, diff those two. The runners are deterministic (byte-identical across runs and across
   `PYTHONHASHSEED`); it is the committed baseline that lags.

10. **Ties never break on a party's name.** Every STV and IRV count breaks exact ties by the
   Scottish rules (SSI 2007/42 Sch. 1 rules 49 and 51): the most recent earlier stage at which the
   tied candidates differed, then a seeded lot over a name-independent order
   (`pipeline/tiebreak.py`). The old alphabetical tie-break made the POP→LP rename move seats.

## Voice for app copy

Claim-first and mechanism-named. No editorial commentary ("surprisingly", "unlike X", "more
moderate than"). Party labels, never candidate codes (RH, MW, MRJ). Sparse em-dashes, never a
spaced one. Propose moving UI elements rather than removing them. See the user's global
`CLAUDE.md` and the `public-writing` skill.

## Parallel work

| Folder | For | Started | Status | Result |
|---|---|---|---|---|
| `docs/about_refresh/` | About tab copy and numbers brought to the nine-party model | 2026-12-04, DC statehood session; rebriefed 2026-12-14 | done 2026-12-14 | 975ef391, 8c95fb67; open questions in `docs/about_refresh/NEXT.md` |

## Deeper notes

Session memory is at
`~/.claude/projects/-Users-bdecker-Local-Projects-Personal-STV/memory/`, indexed by
`MEMORY.md`. **Open the linked file, not just the index line**, before reasoning about ballots,
depth, EFA factors, or which pipeline is live.
