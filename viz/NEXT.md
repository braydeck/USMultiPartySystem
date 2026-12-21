# NEXT: STV app, main line   (written 2026-12-16 by the session that built the House and Senate rule tables, laid the site out for phones, made houseDepthNational.json the one STV seat source, and added each rule's own measure to the framework)

## Where it stands
- Every STV count uses the exact Droop quota, votes ÷ (seats + 1) plus a negligible margin (`droop_quota()` in `pipeline/pure_only/run_pure_multi_house_stv.py`). All trees, bootstraps and the 510-file dissolve store are rebuilt, and the store is uploaded to R2 (79f0802b). `SPLIT_THRESHOLD_PP` stays 21 after re-measuring. Senate Condorcet failures are still 29 of 49.
- The House tab opens with one comparison table (`src/components/house/HouseRuleTable.tsx`, numbers from `src/data/houseRuleTable.json` written by `analysis/house_rule_cards/house_rule_card_measures.py`). The rows are STV, Party List and MMP, with the reserve and 10% local switching as indented changes. Method steps follow the selected system. The three mechanism cards are removed.
- The Senate tab's top cards are replaced by a table (`src/components/senate/SenateRuleTable.tsx`). Fit is the average place voters give their senators' party among all nine (`src/data/senateFit.json` from `analysis/senate_fit/senate_fit.py`). The "FPTP today vs. multi-party Senate" panel is unchanged. Presidency keeps `RuleCards`.
- Strategic MMP (`pipeline/build_house_mmp_strategic.py` → `public/data/houseMmpStrategic.json`) is measured against sincere first choices. The 2024 House baseline comes from the Clerk's statistics (`pipeline/build_current_house_baseline.py` → `src/data/currentHouseBaseline.json`).
- `wasted_votes.py` has its own stale-check group and rebuild step; its outputs reproduce byte-identically.
- Unverified: dark mode for the rule tables and the phone layouts.
- Phones (2026-12-14/15, 38bf79b0 through 88ddfbe7): every tab measures 390 px wide at 390. Rule tables use the P1 phone grid; Parties positions use Q1; the Legislation and Party Overlap matrices are full 9×9 with codes as row labels; the electoral-college and House maps hide labels below 640 px and show the state on tap; Chamber composition and the coalition-formation chart draw text at 10.5 px or more (the coalition chart crops to the data and places labels by collision, desktop too).
- One STV seat source (88ddfbe7, deba11bf): every displayed STV seat count reads `src/data/houseDepthNational.json` through `defaultStvSeats` (`src/lib/dcHouse.ts`) or the House tab's depth selector. `houseSeats*`, `houseSeatsTurnout*`, `houseSeatsTriple*`, `houseSeatsProbBased` and `clusterProfiles.seatsHouse` are deleted along with their writers; copies stay in the dissolve store and R2, unread. The quiz reads 137 of 871 for Solidarity.
- Below-quota seats: STV 171 / 37 / 7 / 0 / 0 of 873 at top-3 / 5 / 7 / 10 / full (`analysis/about/below_quota_by_depth.py`, CLAUDE.md trap 5). Party List 436 of 873 and MMP top-off 112 of 437 against a Droop quota (`analysis/about/below_quota_partylist.py`); those count rounding seats, not exhausted ballots, and are not shown on the site.
- Verified on deba11bf: `check_stale.py` all groups current (stamp at 88ddfbe7 working tree), dissolve `--check` reproduces 110 payloads, 113 tests, `tsc -b`, build.
- Framework (3037e990, theory repo 12a1a89): each House rule answers to its own measure (seats out of line is Party List's, wasted votes is STV's; the House table's column "?" says so); fixed slates hide STV's candidate-level choice; STV's ballot carries each voter's position relative to every party, in order not strength.
- Rulings: `viz/DECISIONS.md` 2026-12-10 through 2026-12-16 sections; `docs/framework.md` (exact Droop, strategic MMP measure, Senate representation paragraph; synced to the theory repo as f330185).
- Design mockups: `docs/design/rule_card_mockups.html` (House C4 and Senate C3 are the built designs).

## Waiting on the researcher
- Economy endpoint: "Less social spending" or "Lower taxes and spending" (`ENDPOINTS` in `src/components/shared/PartyProfileCard.tsx`).
- About tab: open questions in `docs/about_refresh/NEXT.md`.

## Next steps
0. Tab intros: Legislation, Parties, Overview, and Alaska and Maine drafts are with the researcher (2026-12-20 conversation); build them with `TabIntro` once marked up. The House Districts line does not follow the system toggle (MMP uses 436 real districts); needs a ruling if it should.
1. Add `analysis/presidency_fit/presidency_fit.py` to `pipeline/check_stale.py` as its own group (`src/data/presidencyFit.json` drifts silently otherwise). The Presidency table and instructive-ballot steps shipped in 1e1f0da8.
2. Re-check whether the Senate winner files still disagree at non-default stops. Two pairs to compare: `senateIrvRoundsTurnoutL*` vs `pureMultiSenateIRVTurnoutL*`, and `senateCondorcetTurnout*` vs `pureMultiSenateCondorcetTurnout*`. Trace each file to its writer first.
3. `--fixed-parties` in the three bootstrap scripts: check it still runs on hybrid ballots.
4. Compute the turnout card's fixed headings from the data (`src/components/shared/TurnoutRobustnessCard.tsx`).
5. Leftovers from the About refresh: copy still built on `SLATE_THRESHOLDS` 7..3 and "largest districts elect 7". Route them through `docs/about_refresh/`.
6. `docs/METHODOLOGY.md`: update the stale counts to nine parties, four factors, 41 items, 49,431 respondents, and the exact Droop quota.
7. Crossover field and Single Race variant candidates still rank lower preferences by the posterior. Decide whether to move them to the hybrid rule.
8. Dissolve indicator (ruled 2026-12-07): before showing OAO's fold, count how often it folds on the bootstrap fits.
9. Fusion view: lead with the count claim, with `TwoPartyCard` as the composition evidence.
10. Deferred: bootstrap seat ranges still include DC. The rule tables are computed at the defaults only and say "at the defaults" when settings differ.
11. Validation backlog (`docs/framework.md`): rerun 2018 and 2020 on the nine-party typology, NZ retrodiction, and the ESS check.

## Handed off in parallel
- None open. The About tab refresh finished 2026-12-14; its open questions and proposals for this file's owner are in `docs/about_refresh/NEXT.md`.

## Running
- `cd viz && npx vite --port 5183 --strictPort`

## Don't redo
- Never hand-edit `data/outputs/.verified.json`. `check_stale.py --regenerate` (about 85 min with the wasted-vote step) is the only way to write it, and it has no per-group option.
- After any dissolve-store rebuild, run `pipeline/upload_dissolve_store.sh` without asking.
- Wasted votes use one definition for every House row: a vote is wasted when it helped elect no one in its district and, under a statewide count, its first-choice party won no seat in the state. STV + reserve is 4.3% under it. The first-choice-only 8.6% is rejected.
- No floors or "closest possible" benchmarks on the rule tables. Senate fit reads as a rank ("3.8th of 9") under a key line that says a party picked at random averages 5th.
- Don't reintroduce a second STV seat file: read `houseDepthNational.json`.
- The framework's Cox M+1 sentence ("districts of four to nine seats") stays as written (ruled 2026-12-16). Don't propose rewording it.
- Below-quota is an STV measure only; Party List's count stays off the site.
- The TikTok item (CC24_340d) is out of "What sets X apart" (`_KEYPOS_EXCLUDE` in `prepare_data.py`) but stays in factor loadings and influences.
- Senate fit uses all nine parties, not the five-finalist ballot. Senate representation is never shown as party seat shares.
- Rule tables use neutral colors (system colors collide with party colors). Definitions sit behind the "?" (`InfoTip`), never in notes under a table.
- Strategic MMP disproportionality is measured against sincere first choices, not counted votes.
- Condorcet ties break by Ranked Pairs, and cycle states leave the failure denominator (49, not 50). The failure benchmark is Scottish multi-party STV.
- `MechanismStrip.tsx` stays because the IRV tab uses it.
- `viz/package.json` and `viz/package-lock.json` are the researcher's uncommitted edits: never commit them.
