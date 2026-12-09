# DECISIONS: STV app, main line

Rulings on what the app shows and how, newest first. Typology and pipeline rulings live in
`analysis/efa/exploration/listwise_check/DECISIONS.md` and CLAUDE.md.

## 2026-12-07

- **Ballots are hybrid: own party first, the rest by distance** (framework, ballot assumption). Rank 1 is the
  membership-posterior party; ranks 2+ order the other parties by Mahalanobis distance to each party's center
  under the pooled within-party covariance. Slates keep the existing Droop rule on mean membership probability
  (`n_candidates_for_district`, Senate share thresholds), unchanged. Why: on EES 2019 (18 electorates, official party
  mapping), distance beats size-weighted membership at predicting ratings of non-voted parties (0.220 vs 0.175), membership predicts
  the top party slightly better, and party size adds nothing beyond distance. Accepted that the app's outcomes move:
  national IRV president STY to CON (STY stays the Condorcet winner), 18 Senate states change under IRV, 54 House
  STV seats on the double map. Rejected: the size-weighted posterior for every rank (lower preferences drift toward
  big parties, unsupported by the EES ratings); equal prior (hands edge voters to LP, the broadest party); equal
  volume and fully pooled ballots (move first choices off the typology and favor DSA); tempered prior (no theory
  behind it); rebuilding the parties by nearest center (no stable solution). The 2026 "posterior beats proximity"
  ruling rested on agreement with each respondent's own party, which the posterior wins by construction; that test
  is dropped.
- **Ranks 2+ use pooled Mahalanobis distance, not plain standardized distance.** The four factors are correlated
  (oblimin), and plain distance counts their shared ground twice. Rejected: standardized Euclidean, which scored
  0.236 against pooled's 0.220 on EES ratings, untested as a paired difference and measured on seven separate
  issue items, not correlated factors; it would change 8 more Senate IRV winners than the pooled hybrid.
- **Slates size on expected votes, one rule across chambers.** A party's slate follows the Droop rule (k expected
  quotas, k+1 candidates) on its turnout-weighted average membership probability, recomputed at every turnout stop,
  since parties nominate for the electorate they expect. The Senate winnow uses the same rule with 5 seats.
  Rejected: population-weighted shares (sizes slates for voters who do not turn out); the Senate's 12/5/1%
  thresholds (no stated basis; a 12% party ran three candidates). Under the hybrid, 11 House seats move (double),
  21 (triple); the Senate drops from 977 to 571 candidates and 4 winners change; the presidency does not move.
- **The turnout card counts the Senate the Senate tab shows** (ruled 2026-12-09): split delegations over the
  100-seat chamber with DC off, 51 for a majority, Condorcet count (`TurnoutRobustnessCard.tsx`, 72a0e33b). Under
  Condorcet Conservative holds the largest delegation through the 10% stop, Solidarity from 15%, and Solidarity
  reaches 51 from 25%. Rejected: one modal winner per state out of 50, which disagreed with the Senate tab.
- **Dissolve scenarios recompute party centers from the absorbed voters** (ruled 2026-12-09). A dissolved
  party's posterior is zeroed and renormalized, and each remaining party's center and the pooled covariance
  come from those posteriors, as in the bootstrap. Rejected: keeping the published centers, which models
  parties that absorb voters without changing.
- **A failing fusion endorser moves only to a line where it would pass** (ruled 2026-12-08). Under the
  strongest-rival check a move can change which line is the rival, and 3 of 10,200 state resamples flip-flopped
  forever. The rule mirrors the merge step's "the ballot check would not undo the merger at once." Majority
  coalitions under fusion count lines, not parties, per the 2026-11-29 ruling; the party-arithmetic list (STY + NAT)
  reached only the generated docs, never the app.
- **Fusion voters follow their party's line; endorsements compare against the strongest rival** (ruled 2026-12-08).
  A voter votes their own party's line, which counts for the nominee it endorses (endorsement pull 100%, the new
  default; 0/25/50 stay as sensitivity stops). The ballot check asks whether more than half of a party's voters
  prefer the line's nominee to the strongest rival line's nominee, not to every nominee on the ballot. Why: on
  hybrid ballots 68% of Labor voters are nearer DSA's lone candidate than Solidarity's, so the old check let a
  candidate who cannot win veto the center-left merger (fusion default went to six lines and a Conservative
  presidency with 962 of 975 electors); 100% of Labor voters prefer Solidarity to Conservative. Rejected: keeping
  sincere nominee voting with pull 0, which ignores the voter's own party on a ballot that lists it.
- **The turnout slider stays.** It is the framework's mobilization range, and the House and Senate depend on it.
  Under hybrid ballots (rebuilt 2026-12-08) the observed IRV president depends on it too: CON at the 0-10% stops,
  LBR at 15-20%, STY at 25-30%; Condorcet stays STY and the bootstrap modal IRV winner is CON at every stop.
- **Ballot test uses the official EES party mapping with Slovakia corrected.** The GESIS appendix swaps Smer and
  SaS; vote labels, ratings and both left-right measures put code 2505 on Smer.
- **House seat ranges keep all 1,000 re-clustered draws.** The widest swings are STY and CUP merging in a refit,
  real border uncertainty; only 6 outlier draws are naming artefacts and dropping them moves no bound over 8 seats.
- **Framework adopted** (`docs/framework.md`). The claim is where parties could form and how counting rules
  translate the divides, not a forecast. The survey measures the values element of a cleavage directly, the
  social-structural element through cluster demographics, and not the organizing element. Proportional
  systems show the mechanical effect only; fusion and the dissolve scenarios stand in for consolidation.
- **Dissolve gets a below-threshold indicator**, starting from the four parties under the effective threshold
  (DSA, LP, OAO, PRG; about 11% double, 10% triple). How the consolidation view chooses and absorbs parties is open.
- **Consolidation rules:** a party folds when its STV seat share is under half its vote share, one at a time,
  lowest first; the most-overlapping party absorbs it and widens in proportion to the folded party's share of
  their combined voters. The Seat Product Model is a reference line, never a target. Rejected: folding on the
  vote threshold alone (PRG and OAO win seats); next-choice dissolve as the consolidation model (no party moves).
- **Fusion view leads with the count claim:** plurality with fusion leaves two competitive lines; the right
  forms in one merge, the center and left in five. The existing Harris/Trump mapping is the composition evidence.
- **The broad view is a first election.** The Seat Product Model is a reference for a consolidated system,
  not a target. The default presidency (STV winnow to five, ranked general) is built against consolidation;
  the final five may still pull toward five or six parties. STV's competition inside parties is named as a force
  for broad parties the model omits (framework, "The broad view is a first election").
- **Presidential pull is conditional** (same day, plurality, few candidates; Brazil as the counterexample;
  midterms have none). Party cohesion under STV added: competition inside parties is over service, not
  ideology; presidentialism, not STV, is the reason to expect looser floor votes in a US House.
- **Framework revised on the cross-national results.** Dropped "first election, then consolidation": proportional
  systems fragment with age (+0.16 effective parties per decade), and New Zealand consolidated after 1996 then
  fragmented again. The Seat Product Model reference is adjusted for presidentialism (about 5.5 [4.7, 6.5] for the
  double map; the House's 5.91 is inside). Same-day elections lower fragmentation; plurality against runoff is
  inconclusive. Consolidation, dissolve, and fusion views are scenarios of parties staying together, not expectations.
- **Where theory docs live:** `docs/framework.md` is committed to this (public) repo. Any other theory
  document goes only to the private repo `braydeck/multiparty-america-theory`, not to `docs/` here.
- **New Zealand retrodiction noted** as a validation study (tests which groups became parties; NZ is MMP).

## 2026-12-04

- **Scottish benchmark on the Condorcet-failure card.** The card's hint names the real-ballot rate: IRV and
  Condorcet pick different parties in about 1 in 5 Scottish council wards with four or more competitive
  parties (1,070 wards, 2007-2022, party level, incomplete ballots completed). US and Australian single-member
  data are not the benchmark: too few competitive third parties. Model ballots stay ranked to all five
  finalists; no rank-3 truncation rerun ("rank 5 is the design").
- **Bill passage grouped by issue area.** The Legislation table groups bills by issue area. Areas order by
  the share of their bills likely to pass both chambers (free vote: at least 65% in each chamber; whipped:
  passes both), ties broken by the average chance; bills within an area sort by their chance in the weaker
  chamber. The per-row issue tag is gone; the group header carries it.
- **Rule cards on Presidency and Senate.** Each counting rule gets a card: what it does, advantages,
  tradeoffs, and the cost of running its own candidate (Condorcet almost nothing, IRV a little,
  plurality a lot). The selected rule is ringed; on phones only it shows. A three-step card with small
  diagrams sits under the settings bar and follows the selected method (`RuleCards.tsx`, `MethodSteps.tsx`).
- **Condorcet does not claim third-party seats.** IRV seats more parties in the Senate (six to four at
  stops 0-25, four each at 30). Condorcet's card claims broad acceptability; its tradeoff is a lean to the center.
- **Fusion assumes negotiation.** Plurality makes running alone costly, so the fusion counts assume parties
  agree on shared nominees before the election. Stated in the fusion card's tradeoffs, not a separate block.
- **FPTP leaves the presidency headline.** The headline compares Condorcet and IRV; FPTP and a compact
  fusion winner card sit under "Election Results w/o Ranked Ballots". The instructive ballot is a banner.
- **One Senate composition chart for every method:** Today's Senate, Condorcet, IRV, Plurality + fusion,
  titled "FPTP Today vs Multiparty Senate".
- **Condorcet failures shown on the Senate tab:** states where IRV elects a finalist another beats head
  to head, as a pairing grid and share-of-voters bands (60%+, 55-60%, under 55%). No margin bars.
- **Party cards:** the fourth factor is "Government Trust". Each bar names both ends in policy terms
  (civil liberties / law and order, trusts / distrusts government, culturally progressive /
  conservative, more / less social spending). The lean sits beside the factor name, with direction
  ("Security · slightly civil libertarian"); within half a standard deviation reads "near average".
