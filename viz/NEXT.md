# NEXT: STV app, main line   (written 2026-12-09 by the session that rolled hybrid ballots through the pipeline, put Single Race on the hybrid rule, ruled fusion line-following and dissolve centers, and moved the turnout card to the 100-seat Senate)

## Where it stands
- Hybrid ballots (own party first, the rest by pooled Mahalanobis distance) and turnout-weighted Droop slates run in every ballot generator through `pipeline/hybrid_ballots.py`: House, Senate (about 11 candidates per state, 9 to 13), presidency, bootstrap, and dissolve store (95755d35, b6005261, c04278ba, 12d7235d). Payloads, `docs/AGENT_SUMMARY.md`, and `PARTY_PROFILES.md` are rebuilt.
- At the defaults: Senate Condorcet failures are 29 of 49 races, `SPLIT_THRESHOLD_PP` stays 21 (re-measured), the president is CON under IRV and STY under Condorcet.
- Single Race party-vs-party races use the hybrid rule in the browser (`src/lib/singleRace.ts`, `pipeline/build_single_race_data.py`, 5931e469). Variant and generic DEM/IND/REP races keep the posterior.
- Fusion: voters vote their party's line, and an endorser passes against the strongest rival line's nominee. A failing endorser moves only to a line where it would pass, and majorities count by line (c921f523, 3a297724). Defaults give three lines: DSA alone, STY with CUP, LBR, OAO, LP, and PRG, and CON with NAT. STY wins the presidency in 100% of resamples, and every race settles.
- Dissolve store: centers are recomputed from absorbed voters, all 510 combinations are rebuilt, and the store is uploaded to R2.
- Copy and prose pass over the hybrid and fusion strings (5dca2a51, 9cbc1343). The turnout card counts the 100-seat Senate (72a0e33b), and the About-tab Senate turnout sentence matches it (ba6b2e85).
- `python3 pipeline/check_stale.py` reports all groups current, including the new Single Race group (stamp c367e29c). Verified: 109 tests, `tsc -b`, and the build. Unverified: dark mode.
- Rulings for this stage are in `viz/DECISIONS.md` (2026-12-07 section, entries dated 12-08 and 12-09) and `docs/framework.md` (fusion paragraph).

## Waiting on the researcher
- Add "most seats outside the two largest parties" to Condorcet's Senate advantages (`SENATE_RULES` in `src/tabs/SenateTab.tsx`)? The old 26-vs-21 count predates hybrid ballots, so re-measure it before deciding.
- Economy endpoint: "Less social spending" or "Lower taxes and spending" (`ENDPOINTS` in `src/components/shared/PartyProfileCard.tsx`).
- About tab questions: `docs/about_refresh/NEXT.md`.

## Next steps
1. House tab: add rule cards and method steps for STV, Party List, MMP, and the reserve tier, reusing `RuleCards`/`MethodSteps`. Measure each advantage and tradeoff from the payloads first.
2. Re-check whether the Senate winner files still disagree at non-default stops after the rebuild. Two pairs to compare: `senateIrvRoundsTurnoutL*` vs `pureMultiSenateIRVTurnoutL*`, and `senateCondorcetTurnout*` vs `pureMultiSenateCondorcetTurnout*`. Trace each file to its writer before fixing it.
3. `--fixed-parties` in the three bootstrap scripts: check it still runs, and that it uses the hybrid ballots consistently.
4. Compute the turnout card's fixed headings from the data (`src/components/shared/TurnoutRobustnessCard.tsx`).
5. Leftovers from the About refresh: copy still built on `SLATE_THRESHOLDS` 7..3 and "largest districts elect 7". Route them through `docs/about_refresh/`.
6. `docs/METHODOLOGY.md`: update the stale counts, including the §3b depth-flip claim, to nine parties, four factors, 41 items, and 49,431 respondents.
7. Crossover field (`?lab=crossover`) and Single Race variant candidates still rank lower preferences by the posterior. Decide whether to move them to the hybrid rule.
8. Optional: ship 5 decimals in the Single Race file to cut its size.
9. Dissolve indicator (ruled 2026-12-07): mark parties whose seat return is under 0.5 on the selected map, as a preset. Before showing OAO's fold (seat return 0.470 on the double map), count how often it folds on the bootstrap fits.
10. Fusion view: lead with the count claim (two competitive lines plus DSA), with `TwoPartyCard` as the composition evidence.
11. Optional: a failure card for the presidency's states.
12. Deferred: bootstrap seat ranges still include DC.
13. Validation backlog (`docs/framework.md`): rerun 2018 and 2020 on the nine-party typology (2022 stays held back), NZ retrodiction, and the ESS check.

## Handed off in parallel
- `docs/about_refresh/`: About tab refresh, open (CLAUDE.md Parallel work).

## Running
- `cd viz && npx vite --port 5173 --strictPort`

## Don't redo
- Never hand-edit `data/outputs/.verified.json`; `check_stale.py --regenerate` (about 30 min with fusion) is the only way to write it.
- After any dissolve-store rebuild, run `pipeline/upload_dissolve_store.sh` without asking.
- Fusion majorities count by line, not by party. Neighbors are factor-space overlap, not left-right adjacency. There is no left-right connectedness filter.
- Fusion endorsements compare only against the strongest rival line's nominee. Checking against every nominee let DSA's lone candidate veto the center-left merger.
- Condorcet ties break by Ranked Pairs. Cycle states leave the failure denominator (49, not 50).
- The turnout card shows Condorcet only. IRV's largest delegation is CON at every stop (51 at 0%, 42 at 20-30%).
- Condorcet's card never claims third-party seats, and FPTP stays out of the presidency headline.
- The failure benchmark is Scottish multi-party STV, not US or Australian single-member data.
- `viz/package.json` and `viz/package-lock.json` are the researcher's uncommitted edits: never commit them.
