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
1. η² for Cultural Conservatism shows as 0.74 on the page (stored 0.745; the factor list and `docs/AGENT_SUMMARY.md` both print 0.74). The 2026-12-14 ruling text says 0.75. Say if the page should round up.
2. "Grimmer & Hersh (2018)" in the Turnout validation note is unverified: I could not confirm that paper makes the unmatched-as-non-voter claim. Give the right citation or cut the clause.
3. Cut for lack of a committed source: Solidarity turnout "as high as 41%" and survey over-reporting "roughly 3 points". A scratch computation gives 97.7% self-reported against 94.2% validated among matched respondents (3.5 points); it returns to the page if a script for it is committed.
4. "Members vote like their party's voters" replaces the "Perfect party cohesion" assumption, tagged as a scope choice with Whipped as the other bound. The claim that real legislators are more unified than their voters carries no citation on the page.
5. "Government Distrust is a floor" still states that post-wave returners "run about eleven years older"; no source was checked.

## Proposed for the main line (it owns these files)
- `CLAUDE.md` invariants say House districts run 4-9 seats (double) and 4-10 (triple). The payloads give 2-9 and 3-10: the single-district small states have 2 or 3 seats (`districtStvResultsTurnoutL5.json`, `...TripleTurnoutL5.json`, `seatCount`).
- `CLAUDE.md` trap 5 below-quota figures are stale (now 19.6 / 4.2 / 0.8 / 0 / 0%).
- `CLAUDE.md` says the candidate vote model uses 5 factors; `candidate_vote_params.csv` has four, and the docstring of `pipeline/candidate_vote_model.py` still says 5.
- The bundled `houseSeatsTurnout*.json` are not top-7 and disagree with `houseDepthNational.json` (stop 5: Nationalist 181 against 185). Check nothing displayed reads them.
- Party List's system color `#0369a1` equals Labor's party color in the About tab's Voting Systems cards.
- `viz/DECISIONS.md` entry to log: About tab House resample copy is computed from the bootstrap payload, since refit-party draws widen the bands to tens of seats.

## Running
- `cd viz && npx vite --port 5184 --strictPort`

## Don't redo
- Senate Condorcet failures benchmark only against Scottish multi-party wards (the sentence is reused from `CondorcetFailureCard.tsx`); never the NSW/Alaska 1-of-376 rate.
- Typed numbers in the two files carry a comment naming their payload and key; re-measure from those after any payload rebuild.
- The Caveats Senate strips drop DC when DC statehood is off; the sample-size figures count DC among 51 and say so in a comment.
