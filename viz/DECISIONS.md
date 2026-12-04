# DECISIONS: STV app, main line

Rulings on what the app shows and how, newest first. Typology and pipeline rulings live in
`analysis/efa/exploration/listwise_check/DECISIONS.md` and CLAUDE.md.

## 2026-12-04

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
