# NEXT: About tab refresh   (written 2026-12-04 by the session that shipped the DC statehood toggle)

## Goal
Bring the "What Is This?" tab up to the nine-party, four-factor model. Every number should trace to a payload, and the copy should follow the voice rules in CLAUDE.md. The readers are the app's public visitors.

## Why now (what the spawning session found)
A read-through of `viz/src/tabs/AboutTab.tsx` (931 lines) found these. Line numbers are as of commit e5eaf30b.
- **Respondent count:** "60,000" appears at lines 101, 222, 262, and 279. The model uses 49,431 respondents (CLAUDE.md invariants). Line 101 also says "~100 policy questions"; the item pool is 41.
- **Party count:** "10 Active parties" at 280 and "10 electoral forces" at 566. There are 9 parties.
- **Factor count:** "5 factor scores" at 111 (done 2026-12-09, concordance pass) and "The 5 Ideological Dimensions" at 350. `viz/src/data/factorLoadings.json` has 4 factors.
- **Stability claim:** line 111 says "at 10 the tenth party dissolves". The ruled evidence is 17 of 20 seeds reaching the cap-9 solution, with 8 of 9 clusters stable (LP at 0.75), per CLAUDE.md and `analysis/efa/exploration/listwise_check/DECISIONS.md`.
- **Party order:** lines 560-562 say the cards run along F5 (Economic Conservatism). They actually follow `F5_ORDER`, which `analysis/coalitions/vote_agreement.py` rewrites to the vote-agreement order (CLAUDE.md, cluster-to-party row).
- **Distrust factor:** line 409 calls it "Institutional Distrust" and says it is the axis that cuts across the parties. The factor is named Government Distrust, and it separates the parties least (η² 0.23 against 0.69-0.75 for the others, in the `docs/AGENT_SUMMARY.md` party table). The climate and culture-war sentence also predates the four-factor solution. Re-derive the card or drop it.
- **Turnout:** lines 840-841 and 903-911 give Progressive 81%, Nationalist 74%, Solidarity 33%, and a 32-81% spread. `viz/src/data/partyPopulation.json` (`turnoutPresidential`) gives Progressive 84.7, Nationalist 78.9, Solidarity 31.6, so the spread is 31.6 to 84.7. The "as high as 41%" upper bound for Solidarity needs a source or a re-measure.
- **Done 2026-12-09 (concordance pass): "How to read it" card (891-893).** Rewritten from `generalDepth.json`, the full-ranking presidential payloads, `housePartyList.json` and `uncertainty*.json`; sources are in a code comment on the card. The original note follows. It is wrong at the defaults. It says Labor wins IRV in all 35 combinations. `docs/AGENT_SUMMARY.md` (General: winners by turnout stop) shows Solidarity winning both IRV and Condorcet at every turnout stop at rank 7, with Labor winning only first-choice plurality. Re-measure all 35 depth × stop cells from `viz/public/data/generalDepth.json`, plus the House plurality and Senate plurality claims, before rewriting.
- **Done 2026-12-09 (concordance pass): below-quota shares (501).** Now 24.4 / 8.5 / 3.7 / 2.1 / 1.8% from `housePartyList.json` (double, 5% stop), with the 3-to-5 and 5-to-7 drops in points. The original note follows. The 34/18/13/9/8% figures predate the rescore and the 2026-11-11 redraw (CLAUDE.md trap 5).
- **District size:** line 511 says "the largest districts elect 7". The double map runs 4-9 seats, so `SLATE_THRESHOLDS` at line 130 should cover 9..4, not 7..3. The "half the seats plus one" cap matches `n_candidates_for_district()` in `pipeline/pure_only/run_pure_multi_house_stv.py` (`n_seats // 2 + 1`; checked 2026-12-09). Still open: `SLATE_THRESHOLDS` and the "largest districts elect 7" sentence.
- **Missing systems:** the Voting Systems section (610) says "Five counting methods" and lacks MMP, the reserve tier, and Plurality + fusion (Senate method and Presidency count). Step 5 at line 123 has the same gap.
- **Tab guide (296-304):**
  - It has no Single Race row; the Scenarios menu in `viz/src/App.tsx` lists it.
  - The House row covers STV only.
  - The Legislation row says "Normal approximation". The models are a sum of per-party binomials plus a per-bill logistic candidate model (CLAUDE.md tab table).
  - "Condorcet tends to favor centrists; IRV often produces more polarized chambers" needs evidence or cutting.
- **"Frequently disagree" (742):** check this against the real-ballot rate in `docs/analysis/irv_vs_condorcet_real_ballots.md` before keeping "frequently".
- **Copy-rule violations:**
  - Spaced em-dashes at lines 118 and 891 (done 2026-12-09).
  - "Labour" at 891-893; the party is Labor (done 2026-12-09).
  - "surprising" at 255.
  - "greatest good for the greatest number" at 264.
  - "-16%" at 509 should read as points (done 2026-12-09).
  - The sentence at 535-536 is broken ("rank at least 5. from 1 to 5.").
- **Caveats section** (`viz/src/components/about/CaveatsSection.tsx`, 607 lines, only grepped so far):
  - Line 217 says the Senate splits a state within 12 points, and that gaps cluster below 11. The cutoff is 21 points (`SPLIT_THRESHOLD_PP` in `viz/src/lib/senateDelegations.ts`).
  - Line 217 also has a spaced em-dash.
  - The rest of the file is unaudited.
- **Lab-only section:** "Two Scenarios" (crossover, `?lab=crossover`) is lowest priority.

## Owns and returns
- **Writes:** `viz/src/tabs/AboutTab.tsx` and `viz/src/components/about/CaveatsSection.tsx`.
- **Does not write:**
  - Payloads or pipeline scripts.
  - `docs/AGENT_SUMMARY.md` and `PARTY_PROFILES.md`, which are generated.
  - The shared `TurnoutRobustnessCard.tsx` and `TurnoutVerificationCard.tsx`, which compute from payloads.
  - `viz/package.json` and `viz/package-lock.json`, the researcher's uncommitted edits.
- **Result:** a commit pushed to main. Mark this file done when it lands.

## Waiting on the researcher
- Should the About tab explain Plurality + fusion and the DC statehood toggle, or only list them in the tab guide?
- If the distrust card doesn't survive re-derivation, should it be cut or replaced with the η² ordering?

## Next steps
1. Fix the counts first (respondents, parties, factors, turnout, district sizes, party order). Each value comes from the file named above. Never type a number without summing it out of the JSON.
2. Done 2026-12-09: the turnout claims (891-893) are re-measured and the card is rewritten.
3. Done 2026-12-09: below-quota shares by depth are re-measured.
4. Add MMP, reserve, and Plurality + fusion to the systems list and step 5, and Single Race to the tab guide.
5. Audit `CaveatsSection.tsx` the same way.
6. Check: `cd viz && npx tsc -b && npm test && npm run build`. Then run a headless Playwright pass over `?tab=about&about=<section>` for each section, checking for console errors.

## Running
- Dev server on port 5173: `cd viz && npx vite --port 5173 --strictPort`

## Don't redo
- **Chamber sizes:** "871" and "100" (with "102 with DC statehood") are already correct; DC is off by default.
- **DC wording:** describe DC as taken away, never added.
- **Voice:** follow the CLAUDE.md voice rules. Use party labels, never candidate codes. Use the Oxford comma. Write no editorial commentary. Propose moving UI elements rather than removing them.
- **Ballot copy (2026-12-09 concordance pass):** steps 3-4, the "How a voter becomes a ranked ballot" card, the worked-ballot slates, and the Senate slate sentence describe the hybrid ballot and the Droop rule with 5 seats. `CaveatsSection.tsx` slate-discipline card and "Ballot scoring" line, and `TurnoutRobustnessCard.tsx`'s prose, were updated in the same pass.
