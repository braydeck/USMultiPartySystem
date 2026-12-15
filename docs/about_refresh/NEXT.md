# NEXT: About tab refresh   (DONE 2026-12-14; written by the session that brought the About tab to the nine-party model and re-measured its numbers)

## Where it stands
- Done and pushed: 975ef391 (counts, content, re-measured numbers) and 8c95fb67 (voice pass). Files: `viz/src/tabs/AboutTab.tsx`, `viz/src/components/about/CaveatsSection.tsx`.
- Verified on 8c95fb67: `npx tsc -b`, `npm test` (113), `npm run build`, and a headless sweep of `?tab=about&about=` overview, data, parties, voting, turnout, and caveats at 390 and 1280 px (no console errors, no page wider than the viewport).
- Every brief item is closed: respondents 49,431, 41 items, nine parties, four factors, the η² card, party order, MMP, the reserve and plurality + fusion in Voting Systems, the tab guide (Single Race row, DC statehood listed), turnout figures, the strategic-voting line, and the Wyoming legend overflow.
- Numbers re-measured from payloads at the defaults, beyond the brief:
  - Below-quota House seats by depth: 19.6 / 4.2 / 0.8 / 0 / 0% (`viz/public/data/housePartyList.json`). The old tiles (24.4 ... 1.8) predated the exact Droop quota.
  - Turnout card: House at 30% is Conservative 171, Solidarity 170, Nationalist 169 (no tie); Solidarity runs 125 to 170 seats; Solidarity reaches 51 Senate seats under Condorcet from 20%, confirmed with the real `delegationSeats`.
  - Caveats sampling card: sample size against winner stability is r −0.09 (Condorcet) and +0.21 (IRV); the 13 least stable Condorcet races have median n 850 against 715. House 95% bands are tens of seats wide on refit-party draws (Nationalist ±56), so the "House barely moves" copy is replaced with computed text.
  - Robustness card now cites the nine-party evidence (17 of 20 seeds; 8 of 9 clusters stable, Libertarian at the 0.75 line) and links `analysis/efa/exploration/listwise_check/DECISIONS.md`.
- Not verified: dark mode; the lab-only "Two Scenarios" section (`?lab=crossover`) was not touched.

## Waiting on the researcher
Nothing open.

## Resolved 2026-12-14 (log in `viz/DECISIONS.md`)
- Cultural Conservatism's η² is 0.7447 unrounded, so the page's 0.74 stands. The 0.75 in `CLAUDE.md` and the 2026-12-14 ruling is a double rounding; fix both.
- The Grimmer & Hersh (2018) citation is dropped: that paper argues coding unmatched respondents as non-voters adds measurement error.
- The cohesion assumption cites Bafumi and Herron (2010, APSR): members of Congress are more extreme than the voters they represent. No party-unity percentage is given.
- Solidarity turnout "as high as 41%" stays cut (no source).
- Ruled 2026-12-15: the survey over-reporting sentence stays out of the Turnout note. The 3.5-point gap (97.7% self-reported against 94.2% validated) covers matched respondents only, and the note already names the unmatched respondents as the larger uncertainty.
- Measured 2026-12-15 (`analysis/about/returner_profile.py`): "about eleven years older than the full 60,000" was wrong. The 49,431 scored respondents average 55.4 years against 38.7 for the 10,569 not scored and 52.5 for all 60,000 (unweighted); 54.2% follow the news most of the time against 30.2%. Weighted, age matches the full sample (49.5 against 49.4) and the engagement gap is 2.6 points (47.4% against 44.8%). The caveat now states these.

## Proposed for the main line (it owns these files)
- `CLAUDE.md` invariants say House districts run 4-9 seats (double) and 4-10 (triple). The payloads give 2-9 and 3-10: the single-district small states have 2 or 3 seats (`districtStvResultsTurnoutL5.json`, `...TripleTurnoutL5.json`, `seatCount`).
- `CLAUDE.md` trap 5, measured 2026-12-15 by `analysis/about/below_quota_by_depth.py` (5% stop, double map; CSV beside it). Replace everything from "Depth explains the movement" through "re-measure before quoting." with:
  > Depth explains the movement: 19.6% of seats sit below quota at top-3 (171 of 873, in 122 of 154 districts), 4.2% at top-5 (37 seats), 0.8% at top-7 (7 seats, 7 districts), and none at top-10 or full ranking. Benchmark a figure before calling it high: one such seat in each of the 154 districts would be 17.6%. Measured 2026-12-15 at the 5% stop on the double map by `analysis/about/below_quota_by_depth.py`; re-measure after any rebuild.
  
  With DC dropped the shares are 19.6 / 4.2 / 0.8 / 0 / 0% of 871 and the benchmark is 153 of 871, 17.6%. Two things outside that replacement no longer match the data and are the main line's call: the trap's title and opening describe a floor at full ranking, and full ranking now has no below-quota seats; the "Concentration is a plausible story for which districts sit at the floor" sentence has no floor left to explain.
- `pipeline/candidate_vote_model.py` docstring fixed (b88f9a57); the main line restamps `check_stale`.
- `houseSeatsTurnout*.json` are read by `App.tsx`, `LegislationTab.tsx`, and `HouseTab.tsx`, so no deletion is proposed; the main line traces the 181-against-185 disagreement.
- `CLAUDE.md` says the candidate vote model uses 5 factors; `candidate_vote_params.csv` has four, and the docstring of `pipeline/candidate_vote_model.py` still says 5.
- The bundled `houseSeatsTurnout*.json` are not top-7 and disagree with `houseDepthNational.json` (stop 5: Nationalist 181 against 185). Check nothing displayed reads them.
- Done 2026-12-15: the About Voting Systems cards use neutral ink (the `RuleTableParts.tsx` tokens, per the 2026-12-11 rule-table ruling); the per-system colors are gone. Checked at 390 and 1280 px in light mode. The lab-only `SCENARIOS` cards keep their colors.
- `viz/DECISIONS.md` entry to log: About tab House resample copy is computed from the bootstrap payload, since refit-party draws widen the bands to tens of seats.

## Running
- `cd viz && npx vite --port 5184 --strictPort`

## Don't redo
- Senate Condorcet failures benchmark only against Scottish multi-party wards (the sentence is reused from `CondorcetFailureCard.tsx`); never the NSW/Alaska 1-of-376 rate.
- Typed numbers in the two files carry a comment naming their payload and key; re-measure from those after any payload rebuild.
- The Caveats Senate strips drop DC when DC statehood is off; the sample-size figures count DC among 51 and say so in a comment.
