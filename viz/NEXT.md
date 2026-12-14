# NEXT: STV app, main line   (written 2026-12-12 by the session that moved every STV count to the exact Droop quota, built the House and Senate rule tables, and measured strategic MMP and Senate fit)

## Where it stands
- Every STV count uses the exact Droop quota, votes ÷ (seats + 1) plus a negligible margin (`droop_quota()` in `pipeline/pure_only/run_pure_multi_house_stv.py`). All trees, bootstraps and the 510-file dissolve store are rebuilt, and the store is uploaded to R2 (79f0802b). `SPLIT_THRESHOLD_PP` stays 21 after re-measuring. Senate Condorcet failures are still 29 of 49.
- The House tab opens with one comparison table (`src/components/house/HouseRuleTable.tsx`, numbers from `src/data/houseRuleTable.json` written by `analysis/house_rule_cards/house_rule_card_measures.py`). The rows are STV, Party List and MMP, with the reserve and 10% local switching as indented changes. Method steps follow the selected system. The three mechanism cards are removed.
- The Senate tab's top cards are replaced by a table (`src/components/senate/SenateRuleTable.tsx`). Fit is the average place voters give their senators' party among all nine (`src/data/senateFit.json` from `analysis/senate_fit/senate_fit.py`). The "FPTP today vs. multi-party Senate" panel is unchanged. Presidency keeps `RuleCards`.
- Strategic MMP (`pipeline/build_house_mmp_strategic.py` → `public/data/houseMmpStrategic.json`) is measured against sincere first choices. The 2024 House baseline comes from the Clerk's statistics (`pipeline/build_current_house_baseline.py` → `src/data/currentHouseBaseline.json`).
- `wasted_votes.py` has its own stale-check group and rebuild step; its outputs reproduce byte-identically.
- Verified on 79f0802b: `check_stale.py` all groups current, 113 tests, `tsc -b`, build, and Playwright at 1280 and 390 px. Unverified: dark mode for the new tables.
- Rulings: `viz/DECISIONS.md` 2026-12-10 and 2026-12-11 sections; `docs/framework.md` (exact Droop, strategic MMP measure, Senate representation paragraph; synced to the theory repo as f330185).
- Design mockups: `docs/design/rule_card_mockups.html` (House C4 and Senate C3 are the built designs).

## Waiting on the researcher
- Economy endpoint: "Less social spending" or "Lower taxes and spending" (`ENDPOINTS` in `src/components/shared/PartyProfileCard.tsx`).
- About tab: five questions in `docs/about_refresh/NEXT.md` (η² rounding, one citation, three unsourced claims).

## Next steps
1. Presidency: decide whether its rule cards move to the table design. Check first; don't remove them unasked.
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
- No floors or "closest possible" benchmarks on the rule tables. Senate fit columns anchor on "Party at random: 5th".
- Senate fit uses all nine parties, not the five-finalist ballot. Senate representation is never shown as party seat shares.
- Rule tables use neutral colors (system colors collide with party colors). Definitions sit behind the "?" (`InfoTip`), never in notes under a table.
- Strategic MMP disproportionality is measured against sincere first choices, not counted votes.
- Condorcet ties break by Ranked Pairs, and cycle states leave the failure denominator (49, not 50). The failure benchmark is Scottish multi-party STV.
- `MechanismStrip.tsx` stays because the IRV tab uses it.
- `viz/package.json` and `viz/package-lock.json` are the researcher's uncommitted edits: never commit them.
