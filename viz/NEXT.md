# NEXT: STV app, main line   (written 2026-12-04 by the session that added the rule cards, method steps, Condorcet-failure card and party-card labels)

## Where it stands
- Presidency and Senate open with rule cards and a three-step method card (`src/components/shared/RuleCards.tsx`, `MethodSteps.tsx`; commit 019d0fc3). Rulings: `viz/DECISIONS.md` 2026-12-04.
- Senate composition chart shows Today, Condorcet, IRV and Plurality + fusion in every view (`src/components/senate/SenateCompositionCard.tsx`, f968770a).
- Presidency: FPTP and a fusion winner card under "Election Results w/o Ranked Ballots" (`src/tabs/PresidentialTab.tsx`, `FusionPresidencySummary` in `src/components/fusion/FusionPresidencyView.tsx`).
- Senate Condorcet-failure card: 23 of 50 states at the defaults (`src/components/senate/CondorcetFailureCard.tsx`, c0c5f7eb).
- Party cards: endpoints and directional descriptors (`src/components/shared/PartyProfileCard.tsx`, 63b97891).
- DC statehood subtracts each field's own DC seats (e5eaf30b).
- Verified: `npx tsc -b`, 108 tests, `npm run build`, headless Playwright at 390/820/1400 px with 0 console errors. Unverified: dark mode.

## Waiting on the researcher
- What the Condorcet-failure card says about the rate. Scottish council wards (1,070, party level, `analysis/irv_condorcet/scotland_benchmark.py`) with ballots completed: 20% [16-25] at 4+ effective candidates, 18% in 2017 and 17% in 2022 (IRV elects SNP or Conservative where Labour, Lib Dem or an Independent wins head to head). Model finals (ENC median 4.56): 46%. Australian/Alaskan benchmark set aside (Brayden: too few competitive parties).
- Add "most seats outside the two largest parties" to Condorcet's Senate advantages? 26 vs 21 for IRV at the default, holds at every stop (`SENATE_RULES` in `src/tabs/SenateTab.tsx`).
- Economy endpoint: "Less social spending" or "Lower taxes and spending" (`ENDPOINTS` in `PartyProfileCard.tsx`).
- About tab questions: `docs/about_refresh/NEXT.md`.

## Next steps
1. House tab: rule cards and method steps for STV, Party List, MMP and the reserve tier. Reuse `RuleCards`/`MethodSteps` (add `StepMethod` keys); House still uses `MechanismStrip`. Measure every advantage and tradeoff from the payloads before writing it.
2. Senate winner files disagree at non-default stops: `senateIrvRoundsTurnoutL*` vs `pureMultiSenateIRVTurnoutL*` (AZ L20-30, WI L25-30); `senateCondorcetTurnout*` vs `pureMultiSenateCondorcetTurnout*` (CO L0, WA L10-15, OR L20-30). Trace each file to its writer (`grep -rln senateIrvRounds pipeline/ viz/scripts/`) before fixing.
3. Optional: the same failure card for the presidency's states (22 of 51 differ at the default) under "w/o Instructive Ballot".
4. Deferred: bootstrap seat ranges still include DC (memory `dc-statehood-toggle`).

## Handed off in parallel
- `docs/about_refresh/`: About tab refresh, open (CLAUDE.md Parallel work).

## Running
- `cd viz && npx vite --port 5173 --strictPort`

## Don't redo
- Condorcet's card never claims third-party seats; FPTP stays out of the presidency headline and rule cards.
- The fusion negotiation caveat lives in the fusion card's tradeoffs; the separate caveat block was removed on purpose.
- Fusion's accent is indigo `#4338ca` (`SYSTEM_COLORS.Fusion`); teal read as IRV green.
- The failure card reads the full-sample `senateCondorcet` + `senateIrvRounds` files, not the bootstrap modal winners (18/50); deliberate.
- Party-card percentile bars run from the centre (the old left-edge fill was a bug).
- `viz/package.json` and `viz/package-lock.json` are the researcher's uncommitted edits: never commit them.
