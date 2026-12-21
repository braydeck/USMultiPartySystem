# DECISIONS: STV app, main line

Rulings on what the app shows and how, newest first. Typology and pipeline rulings live in
`analysis/efa/exploration/listwise_check/DECISIONS.md` and CLAUDE.md.

## 2026-12-20

- **"Qualifying round" and "Runoff" replace "primary" and "general"** on the Presidency and Senate. Both
  offices hold the same two rounds: an STV qualifying round cuts the field to five, and a ranked runoff picks
  one. The rounds are official stages of the national election, not party primaries run by the federal
  government. Renamed app-wide 2026-12-20; RCV case-study copy keeps real primaries.
- **Why the House is doubled, for the intro copy:** 435 seats since 1913, the most residents per member of
  any OECD democracy (about 760,000), and a Congress short of members and staff to write law and oversee the
  executive. Capacity, representation, and the balance of power.
- **Tab intros: a one-line lede plus a three-part strip** ("Constitutional requirement", "What this page
  does", "Why"; citations behind the "?"), built on Presidency (runoff view), Senate, and House
  (`src/components/shared/TabIntro.tsx`, copy in `src/constants/tabIntros.ts`). The runoff favors, never
  "ensures", the most acceptable candidate: IRV elects Conservative over the Condorcet winner at the defaults.
  "Every vote matters" was rejected for the House (Party List wastes 20.9%). Legislation, Parties, Overview, and
  Alaska and Maine drafts await the researcher. The URL keeps `view=primary`/`general` as aliases of
  `qualifying`/`runoff`.

- **The Presidency's rule cards become a comparison table built like the Senate's**
  (`src/components/presidency/PresidencyRuleTable.tsx`): rule with description and pills, ballot glyph, rank
  from all voters, winner, and cost pips. Rank is the average place voters give the president's party among all
  nine, read at the live turnout stop for the live winner (`src/data/presidencyFit.json` from
  `analysis/presidency_fit/presidency_fit.py`, DC respondents included). The winner column carries the
  resample win share in place of the Senate's chamber strip. Rejected: a home-state rank (a president has one
  national electorate) and an IRV-only head-to-head column (Condorcet's winner wins it by definition).
- **The Instructive Ballot banner becomes three numbered steps in the method-steps design**
  (`InstructiveBallotSteps.tsx`, sharing `NumberedSteps` with `MethodSteps.tsx`): rank and name two finalists,
  the ballot counts for the higher-ranked finalist, the state splits its electors so one finalist holds a
  majority. Neutral slate (not a counting rule) and generic candidates, because Condorcet and IRV find the
  two finalists differently. Rejected: a paragraph over a separate diagram strip (left half the row empty).

## 2026-12-17

- **Coalition formation chart greys out absorbed parties** ("How the Coalitions Formed", fusion views).
  At each step every member of a coalition except its receiving party drains toward light slate (dot, shell,
  label) at 70%, with no ring (a ring was first chosen, then dropped on the final settings). The receiving
  party is the chart's existing coalition color rule: the nominee once the coalition matches a final ballot
  line, else its largest member (no nominee exists until formation ends). Absorbed shells keep normal
  shell opacity when today's parties are off. Rejected: plain opacity, tinting to the receiving party's
  color (repeats the spokes), hollow dots (busy where small parties cluster), a stronger absorbed-shell fade.
- **Today's parties toggle steps the rest of the chart back** (full strength, no separate control): every
  party shell drops out, absorbed dots go to 30% and their labels to 40%, receiving and lone-party dots to
  70%, spokes, merger arrows and merged-from outlines dim. Coalition shells, diamonds and the Democrat and
  Republican shells stay as they are, so the coalitions' overlap with today's parties reads first.
- **Democrat and Republican shells at full color in this chart** (#1d4ed8, #b91c1c; fill 8%), not the muted
  status-quo palette, which disappeared into Solidarity's violet. The global `DEM`/`REP` colors are unchanged.
  Rejected: muted palette. Known cost: Republican red sits near Conservative's; the dash and rim label separate them.

## 2026-12-16

- **Framework Cox M+1 sentence stays as written** ("districts of four to nine seats"). Only 6 of 154 double-map districts have 2 seats, all in the smallest states. Rejected: checking or rewording it.

## 2026-12-15

- **Each House rule answers to its own measure** (framework, "Each House rule answers to its own
  measure"). Seats out of line against first choices is Party List's standard; wasted votes (a ballot
  that helps elect no one it ranked) is STV's. The House table's "?" definitions say so, one sentence
  per row. Rejected: presenting seats out of line as a neutral score that STV loses. Party List's
  below-quota count (436 of 873) stays off the site; below-quota stays an STV measure.
- **Framework states what the model cannot show for STV:** candidate-level choice inside parties is
  held fixed by the slate assumption, so STV differs from Party List here only through transfers between
  parties and depth; shallow STV resembling a list comes from that assumption. And STV's ballot carries
  each voter's position relative to every party, so it uses the typology's assignment uncertainty in
  order (not strength), which Party List's first-choice count drops. The tested prediction that this
  makes STV less border-sensitive did not hold and is stated beside it.

- **One source for STV House seats:** every displayed STV seat count reads `houseDepthNational.json`
  (depth, map, turnout stop, then `dcHouse`). The House comparison bar used the full-ranking tree
  (`houseSeatsTurnout*`, NAT 181) beside the rank-7 headline (NAT 185), and the quiz used an older
  run (`houseSeats.json`, Solidarity 221 against 137 at rank-7, 5%). Rejected: keeping the
  full-ranking files as a second source. Whether to delete them waits on the reader count.

- **The Legislation agreement matrix on phones is the full 9×9 in the Party Overlap style** (codes as row labels,
  cells taller than wide, 11px numbers), superseding the same-day lower triangle (L1). In the triangle a party's
  values run along its row and then down its column, so reading one party means switching direction partway.
- **Party Overlap keeps its full 9×9 on phones** with party codes as row labels and cells taller than wide
  (about 31×40px, 11px numbers), plus a code-to-name key. The overflow came from full-name row labels, not the
  cell count. Rejected: a lower triangle (the matrix is not symmetric) and a pick-a-party list.
- **Survey over-reporting of turnout stays cut from the About Turnout note** (ruled in the About refresh session;
  6b9f58d7). The scratch figure (97.7% self-reported against 94.2% validated) has no committed script.
- **The Caveats returner profile is corrected** (a2bbca8d): `analysis/about/returner_profile.py` gives the 49,431
  scored respondents an average age of 55.4 against 38.7 for the 10,569 not scored (unweighted), and 54.2%
  against 30.2% following the news most of the time; after weighting, age matches the full sample (49.5 against
  49.4) and the engagement gap is 2.6 points. Replaces "about eleven years older," which had no source and was wrong.
- **Parties positions on phones use Q1** (`docs/design/rule_card_mockups.html`, "Phone: Parties, Legislation"):
  below 640px each position's text sits on its own line with the nine party cells under it, party header pinned,
  US average beside the text; the C/M/D badges become a tap-open sentence naming the united parties and those far
  from the US. Rejected: Q2, one dot per party on a 0-100 line (close parties overlap; identity rests on color).
- **The Legislation agreement matrix on phones is the lower triangle (L1):** each pair once, 8 columns, no
  sideways scroll. Desktop keeps the full matrix. Rejected: L2, pick a party and rank the rest (loses the
  whole-chamber view).
- **The state map sizes its labels from its own width** (the resize observer never attached, so labels drew at
  about 9.3px on desktop against the intended 11px). Desktop labels grow to the intended size.

## 2026-12-14

- **About tab House resample copy is computed from the bootstrap payload**, not typed, because draws that refit
  the parties widen the seat bands to tens of seats. Logged from the About refresh (`docs/about_refresh/NEXT.md`).
- **Electoral-college map state labels hide below 640px and the state shows on tap** (the labels render at about
  3.5px on a phone). The map keeps its shape. Same tap pattern as the rule tables.
- **About tab explains plurality + fusion** in Voting Systems, beside STV, IRV, Condorcet, List, MMP, and the
  reserve; **DC statehood is listed in the tab guide** as a settings option, not explained. The distrust card is
  replaced by the measured ordering: parties separate most on Cultural Conservatism (η² 0.74; 0.7447 unrounded, and the 0.75 first written here was a double rounding), then Security &
  Order and Economic Conservatism (0.69), least on Government Distrust (0.23). Rejected: re-deriving the old
  "Institutional Distrust cuts across the parties" card (the factor separates parties least).
- **The TikTok item (CC24_340d) is dropped from "What sets X apart"** (quiz result and any other party
  distinguisher list) but stays in factor loadings and factor influences. It is tied to a place and time that no
  other item is, the same reason it left the quiz (2026-11-05). It stays in the factor model.
- **Phone layout for the rule tables is P1** (`docs/design/rule_card_mockups.html`, Phone tab): below 640px the
  table keeps every rule and every measure as numbers only, and each rule opens on tap to its glyph, description,
  pills, and (Senate) chamber strip and cost. Sub-rows stay visible with their change. Baselines move into the
  "?". Senate summary columns are home state, nationwide, and parties seated (IRV's strongest number stays on the
  summary); cost moves into the tap panel. Rejected: one card per rule (P2; comparing rules means scrolling past
  whole cards), a transposed table (six House rows become six columns), and horizontal scroll (awkward).
- **Senate fit reads as a rank**: "Rank from home-state voters" / "Rank from all voters" (phone: "Home state" /
  "Nationwide"), values to one decimal with "th" ("3.8th of 9"), under an always-visible key: 1st is the voter's
  own party, 9th their last choice, a party at random averages 5th. One decimal keeps every rule's order on both
  columns. Rejected: "Place among their state's voters, 3.83 of 9 parties" (read as meaningless) and the key behind
  a "?" (it is needed to read the numbers at all).

## 2026-12-11

- **The House tab's three mechanism cards (multi-member districts, STV, Party List) are removed**: the rule table
  and method steps now carry what they said. Ruled by Brayden on seeing the built table.
- **One wasted-vote definition for every House row:** a vote is wasted when it helped elect no one in its
  district and, where the rule has a statewide count (the reserve, MMP), its first-choice party won no seat in
  the state; plus over-votes. List + reserve stays 7.9% at the defaults; STV + reserve is recomputed (was the
  district figure, 4.4%). Rejected: the state-level first-choice recount for STV + reserve (8.6%), which ignores
  transfers and so counts STV more harshly than the STV row itself, and showing two definitions side by side.
- **No floor on the House table.** Exact proportionality within each state reaches 1.7% seats out of line
  (double map), but nationally apportioned seats reach 0.1%, so the floor needs a qualifier and reads as a
  hypothetical benchmark, as "closest possible" did on the Senate. The figure stays in
  `docs/analysis/house_rule_card_measures.md`.

## 2026-12-10

- **Under strategic voting, MMP's disproportionality is measured against sincere first choices.** A switched vote
  gives up the voter's preference to stay relevant; measured on counted votes, the switch reads as agreement and
  the Gallagher index falls (1.50 sincere to 1.10 at the default 10%, rises-with-closeness, double map) while
  against first choices it rises (1.86; 10.54 when every eligible voter switches). Rejected: counted votes
  (hides the cost the setting exists to show), and showing both (the counted figure invites the wrong reading).
  The counted-vote figure stays in the payload.
- **The wasted-vote row is House-only.** Single-winner Condorcet has no final round to count surplus from, and
  the Senate and Presidency cards keep their own measures (spoiler cost, Condorcet failures).
- **Every STV count drops the +1 from the Droop quota**: votes ÷ (seats + 1) plus 1e-6 (framework, ballots and
  slates). The +1 is the whole-ballot convention of real counts (Droop 1881; Scottish rules floor(V/(S+1))+1);
  on survey weights of about 197 per House district it raised House quotas 3.6% (double) and 7.2% (triple) and
  moved 19 and 59 seats. Scaling weights to real district electorates was considered: the +1 then shrinks to
  about one part in a million and gives the same result as dropping it, with more machinery. Applies to House,
  Senate winnow and presidential primary.
- **The ~20% reserve is shown as a change to STV and Party List, not as its own rule** (supersedes a same-day
  ruling that gave it its own card). Party List with the reserve is the primary list proposal, so the House
  comparison reads "Party List, then Party List with the reserve," and the same for STV, with a note on how the
  reserve works. Rejected: a separate reserve card or row.
- **The Senate comparison table (mockup C3, `docs/design/rule_card_mockups.html`) replaces the rule cards at the
  top of the Senate tab**: description and pills, ballot glyph, place among the state's voters, place among all
  voters, chamber strip with parties seated, cost pips. The "FPTP today vs. multi-party Senate" panel stays as it
  is. Supersedes the same-day number-first cards (mockup B).
- **House C4 is the House design**, with each column's baseline tag on a second header line so the columns stay
  narrow.
- **Senate fit is the average place voters give their senator's party among all nine parties** (1 best, 9 worst),
  read over the senator's own state and over the country, averaged over the 100 seats
  (`analysis/senate_fit/senate_fit.py`). At the defaults: Condorcet 3.83 state / 4.13 country, fusion 4.01 / 4.41,
  IRV 4.12 / 4.51. The scale is all nine parties, not the five-finalist Senate ballot, because fusion has no
  finalists and the voter's full preference order is what the senator should fit. Rejected: top three of nine
  (supersedes the same-day ruling; the cut decided the winner, IRV at top three, Condorcet at top four), and
  factor-space overlap (rules within 1.4 points; four-dimensional shapes too narrow).
  Both fit columns are anchored by "Party at random: 5th" (a voter's average place for a random party among nine).
  Rejected as the anchor: the closest possible chamber (3.76, each state's highest-placed party in both seats),
  which needed a hypothetical chamber explained and has no clean country-level counterpart.
- **Rule tables use neutral colors** for rule names, glyphs and bars (mockup C4): the system colors (Party List
  #0369a1 is Labor's azure) collide with party colors. Rules are told apart by name and description.
- **Definitions open from a "?" button** that shows on hover and toggles on tap, since phones have no hover;
  no definition lists or run-on notes under tables. Pills sit in a row under each rule's description.
- **The Senate is not measured by party seat shares.** A single-winner seat credits a coalition-elected or
  compromise senator to one party, so party-level proportionality misreads fusion and Condorcet. Rejected: seats
  out of line with national first choices (27% fusion, 40% IRV, 55% Condorcet at the defaults). Proposed instead,
  pending measurement: one voter-level fit read two ways, against the senator's own state and against the country
  (Golder and Stramski 2010, many-to-one and many-to-many congruence).
- **House table is mockup C3** (`docs/design/rule_card_mockups.html`): each rule named with a one-line description
  ("Rank candidates. Your vote moves to your next choice until it helps elect someone."), wasted votes and seats
  out of line as percentages on short bars, baselines as tags in the column headers, the reserve under STV and
  Party List and 10% local switching under MMP as indented change lines, advantages and tradeoffs as the app's
  outline badges (Legislation verdict tints). Definitions sit in a short two-column list under the table, never as
  run-on inline text. Seats out of line (share of seats that would change party to match first choices)
  replaces the Gallagher index in the display.
- **House rules move to one comparison table** (mockup C2) rather than four text cards: wasted votes and seat fit
  on shared axes, each number at the end of its own bar. The first table put the wasted-vote total beside the
  Gallagher column, where it read as describing the index.
- **IRV's Senate card counts the seated parties from the chamber the page draws** (split-rule delegations,
  `delegationSeats` on the bootstrap). At the defaults that is seven under IRV, four under Condorcet and five under
  fusion; the card's "six" dated from the 2026-12-04 cards, before the hybrid ballots.

## 2026-12-09

- **House rule cards: cost pips measure the vote a small party loses by running alone.** STV almost nothing
  (its votes transfer), Party List a little (votes below a district's threshold elect no one); MMP's pip is set
  from the measures (`docs/analysis/house_rule_card_measures.md`). The Senate meaning (spoiler cost) does not
  carry to multi-member districts.
- **Multi-member districts move into step 1** of the STV and Party List method steps ("each district elects
  4 to 9 members"), replacing that item of the House `MechanismStrip`. MMP's step 1 names the 436 real districts.
- **List + reserve is the preferred list option**, not list alone; the reserve cards report their own
  disproportionality. The reserve is per state because House seats are apportioned to states (framework,
  "Constitutional limits"); the card says so.
- **House cards lead with wasted votes**, in two parts measured alike for every rule: surplus beyond what a
  party's seats needed, and votes that elect no one the voter marked. Today's House sits beside them once its
  baseline is traced (the app's 35.8 and 14.2 have no source yet).
- **STV's card leads with transfers.** Later preferences count only under STV; that is its differentiator. Its
  first-choice shut-out (17.4%, close to List's 16.7%) is not the card's measure.
- **No reserve in small states is not a tradeoff.** Every state without a reserve (22 of 50 double, 12 triple)
  elects its whole delegation in one statewide district, already proportional within the state.
- **The model's MMP is single-vote**: one first choice decides the plurality district race and the state top-off.
  The card describes it that way.
- **Single-vote MMP gets a strategic-voting range** (framework, "Mechanical effect only"). Like fusion, the
  plurality tier is modelled with the response it invites: a share of voters whose party finishes third or
  lower switch to one of the top two, and under one vote that also moves the state top-off. Multi-member
  districts stay sincere (Cox's M+1 rule). Purpose: design choices inside a reform (one vote or two, how
  overhang is handled) change the result. Sizing at the defaults: `analysis/house_rule_cards/mmp_dilemma.py`.
- **MMP strategic-voting setting:** voters whose party finishes third or lower switch to their preferred of the
  district's top two (viability read once from the sincere count); stops 0/10/25/50/100% of those voters, default
  10% (about 5% of all voters, near Johnston and Pattie's 1983-87 British estimates); two shapes, Even and Rises
  with closeness (same number of switchers, concentrated where their party trails most and the top two are close).
- **Wasted votes are counted where the vote counts:** surplus beyond the seats' quota plus votes that elect no
  one, at the district for STV and List, at the state for MMP and the reserve.
- **Today's House baseline gets a source:** 2024 district returns (House Clerk's *Statistics of the Presidential and Congressional Election*; MEDSL's
  download needs a personal-details form), committed with a builder, replacing
  the hard-coded 35.8% and 14.2%.
- **Rule cards get shorter on every tab** (House, Senate, Presidency): one-line "what", short points.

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
