# NEXT: STV app, main line   (written 2026-12-07 by the session that added the rule cards, method steps, Condorcet-failure card with its Scottish benchmark, party-card labels and issue-area bill grouping)

## Where it stands
- Presidency and Senate open with rule cards and a three-step method card (`src/components/shared/RuleCards.tsx`, `MethodSteps.tsx`; 019d0fc3). Rulings: `viz/DECISIONS.md` 2026-12-04.
- Senate composition chart shows Today, Condorcet, IRV and Plurality + fusion in every view (`src/components/senate/SenateCompositionCard.tsx`, f968770a).
- Presidency: FPTP and a fusion winner card under "Election Results w/o Ranked Ballots" (`src/tabs/PresidentialTab.tsx`, `FusionPresidencySummary` in `src/components/fusion/FusionPresidencyView.tsx`).
- Senate Condorcet-failure card: 23 of 50 states at the defaults, with the Scottish rate (about 1 in 5 wards at 4+ competitive parties) in the hint and footnote (`src/components/senate/CondorcetFailureCard.tsx`, c0c5f7eb, cb85c020).
- Analysis behind the card: `analysis/irv_condorcet/condorcet_failure_swing.py` (factor-space size of each failure, dissolved fields) and `scotland_benchmark.py` (1,070 Scottish wards; raw data in `data/raw/irv_real/scot/`, gitignored); outputs in `data/outputs/condorcet_failures/`.
- Party cards: endpoints and directional descriptors (`src/components/shared/PartyProfileCard.tsx`, 63b97891).
- Legislation: bill passage grouped by issue area, areas ordered by share likely to pass both chambers (`src/components/legislation/UnifiedBillTable.tsx`, 212fe5e3, 43c51256). At the defaults Immigration (5 of 5) leads and Abortion (1 of 3) is last.
- Verified: `npx tsc -b`, 108 tests, headless Playwright at 390/820/1400 px with 0 console errors. Unverified: dark mode.

## Waiting on the researcher
- Add "most seats outside the two largest parties" to Condorcet's Senate advantages? 26 vs 21 for IRV at the default, holds at every stop (`SENATE_RULES` in `src/tabs/SenateTab.tsx`).
- Economy endpoint: "Less social spending" or "Lower taxes and spending" (`ENDPOINTS` in `PartyProfileCard.tsx`).
- About tab questions: `docs/about_refresh/NEXT.md`.


## Next steps
1. House tab: rule cards and method steps for STV, Party List, MMP and the reserve tier. Reuse `RuleCards`/`MethodSteps` (add `StepMethod` keys); House still uses `MechanismStrip`. Measure every advantage and tradeoff from the payloads before writing it.
2. Senate winner files disagree at non-default stops: `senateIrvRoundsTurnoutL*` vs `pureMultiSenateIRVTurnoutL*` (AZ L20-30, WI L25-30); `senateCondorcetTurnout*` vs `pureMultiSenateCondorcetTurnout*` (CO L0, WA L10-15, OR L20-30). Trace each file to its writer (`grep -rln senateIrvRounds pipeline/ viz/scripts/`) before fixing.
3. Optional: the same failure card for the presidency's states (22 of 51 differ at the default) under "w/o Instructive Ballot".
4. Deferred: bootstrap seat ranges still include DC (memory `dc-statehood-toggle`).
5. Dissolve indicator (ruled 2026-12-07): mark parties whose seat return is under 0.5 on the selected map and offer them as a preset. Consolidation prototype in `analysis/consolidation/` (rules in `docs/framework.md`).
5a. Consolidation: OAO's fold on the double map is marginal (seat return 0.470, cutoff 0.5). Run the fold rule on the bootstrap fits to report how often it folds before showing it in the app.
5b. Fusion view: lead with the count claim (two competitive lines; right forms in one merge, center and left in five), with `TwoPartyCard` as the composition evidence.
6. Validation backlog (`docs/framework.md`): cross-wave rerun on 2018/2020 with the nine-party typology (2022 stays held back); NZ retrodiction; European Social Survey check on whether opinion is one continuous mass in PR countries.
4a. Hybrid ballots (ruled 2026-12-07, `viz/DECISIONS.md`): carry them into the pipeline (House, Senate, presidency, Legislation, dissolve store, bootstrap), rebuild payloads and summaries, re-measure the Senate Condorcet-failure count and split cutoff. Slates on turnout-weighted shares per stop, Senate winnow on the Droop rule with 5 seats (ruled 2026-12-07). Prototypes: `analysis/theory_checks/equal_prior/run_hybrid_ballots.py`, `run_slate_rules.py`. Update CLAUDE.md's ballot section and trap 1 when it lands.
7. Bring `docs/METHODOLOGY.md` to nine parties, four factors, 41 items, 49,431 respondents.

## Handed off in parallel
- `docs/about_refresh/`: About tab refresh, open (CLAUDE.md Parallel work).

## Running
- `cd viz && npx vite --port 5173 --strictPort`

## Don't redo
- Condorcet's card never claims third-party seats; FPTP stays out of the presidency headline and rule cards.
- The fusion negotiation caveat lives in the fusion card's tradeoffs; the separate caveat block was removed on purpose.
- Fusion's accent is indigo `#4338ca` (`SYSTEM_COLORS.Fusion`); teal read as IRV green.
- The failure card reads the full-sample `senateCondorcet` + `senateIrvRounds` files, not the bootstrap modal winners (18/50); deliberate.
- The failure benchmark is Scottish multi-party STV. Don't reach for US, Alaskan or Australian single-member data (too few competitive parties), and don't rerun model ballots truncated at rank 3 (rank 5 is the design).
- Every Senate final is five finalists from a per-state rank-7 STV winnow; measure field size by finalists' distinct parties, not parties on the national ballot.
- Party-card percentile bars run from the centre (the old left-edge fill was a bug).
- `viz/package.json` and `viz/package-lock.json` are the researcher's uncommitted edits: never commit them.
