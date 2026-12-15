# Framework: what the simulation claims and why

The agreed theory behind the app. When code and this file disagree, ask first whether this file is
right, then treat the code as the gap. Rulings that change this file are logged in `viz/DECISIONS.md`.
Adopted 2026-12-07.

## The claim

The simulation does not predict which parties America would have under proportional representation.
It makes four narrower claims:

1. American opinion already divides along durable lines, and those lines mark where parties could form.
2. The divides are measurable now: four policy dimensions, and nine groups of voters along them.
3. The groups are spread across the country in ways that decide where each could win seats.
4. The counting rule decides how those groups turn into seats, offices, and laws.

The app shows the broad version: every group fields its own party. It also shows what happens if
parties stay together instead of dividing (the consolidation and dissolve scenarios, and fusion under
plurality). Those are scenarios, not expectations.

## Where the model sits in the literature

**Cleavages.** Bartolini and Mair (*Identity, Competition, and Electoral Availability*, 1990) define a
cleavage by three elements: a social-structural divide (class, religion, region), a set of values and
a group identity attached to it, and an organization that mobilizes it (Lipset and Rokkan 1967 is the
origin). The survey measures the values directly: the four factors and the nine clusters are policy
opinion. It measures the social-structural element indirectly, through each cluster's demographics
(region, income, religion, education). It does not measure organization. Engagement (validated
turnout) is the closest proxy for how easily a group could be organized.

**Divisions times rules.** The number of parties depends on how divided society is, multiplied by how
permissive the electoral rules are (Ordeshook and Shvetsova 1994; Clark and Golder 2006; Cox,
*Making Votes Count*, 1997). The app holds the divisions fixed (one set of ballots) and varies the
rules. That is what makes "the counting rule changes the answer" a controlled comparison.

**Mechanical effect only.** Duverger separated how a rule converts votes to seats (the mechanical
effect) from how voters and parties change their behavior in anticipation (the psychological effect;
Blais and Carty 1991). Ballots here are sincere and the parties are fixed, so the proportional
systems show the mechanical effect alone. Two measured excesses are consistent with the missing
psychological effect (an inference, not a measurement):
- The default House seats 6.10 effective parties against 4.13 from the Seat Product Model
  (Taagepera, *Predicting Party Sizes*, 2007), which predicts party counts from assembly size and
  average district size alone.
- IRV and Condorcet disagree in 29 of the 49 Senate races with a Condorcet winner against about 1 in 5 Scottish council wards
  with four or more competitive parties. In real races, candidates who would split a bloc often do not run.

Senate representation is measured by voters, not by party seat shares: a single-winner seat credits a
compromise or coalition-elected senator to one party. Each senator's fit is the average place voters give the
senator's party among all nine parties on their ballot order, read over the senator's own state and over the
country (many-to-one and many-to-many congruence: Golder and Stramski, "Ideological Congruence and Electoral
Institutions," 2010; the ranked analogue of Achen's 1978 distance measures).

**Each House rule answers to its own measure.** Disproportionality against first choices (Loosemore and
Hanby 1971) is Party List's own standard: a list counts first choices and rounds what is left over, so its
seats should track them. STV departs from first choices by design, sending each vote on through the voter's
rankings, so the same measure marks it down for working as intended (9.5 seats out of line at the defaults,
against Party List's 6.5). STV's standard is whether a ballot helps elect someone the voter ranked: under
the one wasted-vote definition, STV with the reserve tier wastes 4.3% of votes and Party List with the
reserve 7.9% (double map). Every proportional rule has to place the fraction of a quota a party has left
over. Party List rounds it by formula, so a seat can go to a party holding part of a quota: 436 of 873
double-map list seats go to a party short of a Droop quota for that seat. STV lets each voter's rankings
send it on, so at top-10 and full ranking every winner reaches a full quota of ballots, lower preferences
counted at full weight among them. Gallagher (1992, "Comparing Proportional Representation Electoral
Systems: Quotas, Thresholds, Paradoxes and Majorities") finds STV about as proportional as a
largest-remainder list on a Droop quota at the same district size.

Plurality is where the app models a response to the rule, because a plurality race with nine sincere
parties shows a result no one would see. Under fusion, parties form coalitions before the election. Under
single-vote MMP, voters whose party finishes third or lower in their district can vote for one of the top
two; the same vote sets the statewide top-off, so it leaves their party's statewide total (contamination
between tiers: Ferrara, Herron and Nishikawa, *Mixed Electoral Systems*, 2005). Two-vote MMP would keep that
pressure inside the district race. The app shows this as a range of how many such voters switch, not a
forecast, and measures disproportionality across that range against voters' sincere first choices: a switched
vote counts for the party it went to, so a measure on counted votes reads the switch as agreement. Multi-member districts stay sincere: Cox's M+1 rule (*Making Votes Count*, 1997) bounds strategic
desertion at M+1 viable parties, which in districts of four to nine seats leaves room for every party that
wins seats now. The proportional systems' counterpart is pre-electoral coalitions and mergers (Golder,
*The Logic of Pre-Electoral Coalition Formation*, 2006), which the dissolve scenarios stand in for.
In a dissolve scenario the remaining parties absorb the dissolved party's voters, and each party's
center is recomputed from the voters it now holds, so ballots rank by distance to the parties that
would form.
Under fusion each party keeps its own ballot line, and voters vote their own party's line, which
counts for the nominee it endorses (Argersinger, "A Place on the Ballot," 1980). A party endorses a
coalition's nominee when most of its voters prefer that nominee to the strongest rival line's
nominee, the comparison plurality makes decisive (Cox, *Making Votes Count*, 1997); a candidate who
cannot win does not count against the endorsement.

## Where the simulated House sits among real systems

The broad view is what the counting rules produce from sincere ballots when every group fields its own
party. It is not a forecast of a first election that later consolidates: real proportional systems show
no general tendency to consolidate. Across 66 elections with average district sizes of 4 to 12 seats (20
countries), effective parties on seats rise by 0.16 per decade of system age and the largest party's
share falls by 1.45 points per decade; across all proportional democracies, the first election under a
system seats 0.51 fewer effective parties than later ones (`analysis/theory_checks/cross_national/`).
Age and calendar year rise together, so this is partly the fragmentation of party systems since the
1990s, and founding elections in new democracies are often won by broad fronts that later split. New
Zealand, the closest case to an American reform (plurality to proportional, two established parties),
consolidated for two decades after 1996 (National and Labour 62% of the party vote in 1996, 81% in 2017)
and has since fragmented again (each just under 30% in the preliminary 2026 count).

The Seat Product Model (Taagepera, *Predicting Party Sizes*, 2007) is an average with wide scatter, and
it runs low: real elections at these district sizes average 0.75 effective parties above it. Belgium's
and Finland's largest parties hold about a sixth and a quarter of seats (Belgium 2024: N-VA 24 of 150;
Finland 2023: National Coalition 48 of 200). Across 67 proportional elections with average district sizes
of 4 to 12 seats, the median is 4.18 effective parties on seats and a largest party with 37.5% of seats;
the largest party usually sits about 1.7 points from the mean voter on a 0-10 scale, on either side.

**Presidential systems seat more parties, not fewer.** Presidential systems at these district sizes sit
1.41 effective parties above the Seat Product Model [0.58, 2.33] (14 elections, 6 countries; fragile to
how Switzerland is coded), against 0.71 for parliamentary systems. Adjusted for presidentialism, the
reference for the double map is about 5.5 [4.7, 6.5], and the simulated House's 6.10 falls inside it.
Same-day elections pull the number down: across the electoral-systems dataset, presidential systems
voting the same day sit 0.28 above the model and those voting on other days 1.08 above (difference 0.79,
24 countries). For this design that suggests about 4.4 for House elections in presidential years and
about 5.2 for midterms.

**A presidency pulls legislative parties together only under conditions.** The literature names
three: legislative and presidential elections on the same day (Shugart and Carey, *Presidents and
Assemblies*, 1992; Amorim Neto and Cox 1997), a plurality rather than runoff presidency (Mainwaring and
Shugart, *Presidentialism and Democracy in Latin America*, 1997), and few presidential candidates
(Golder, "Presidential Coattails and Legislative Fragmentation," 2006). The cross-national data support
the first; plurality against runoff is inconclusive in them. On the third, Golder finds that with many candidates the effect fades and can reverse. Brazil, with a runoff presidency, crowded first
rounds, and open-list PR, keeps one of the most fragmented legislatures in the world despite same-day
elections. The default presidency is a first-round STV primary that winnows 27 candidates to 5, then a
ranked general among those 5: closer to a runoff than to plurality, so its pull should be weak. Every
party can run its own candidate without splitting its side, and coalitions form inside the count
through transfers. Half of US House elections are midterms with no presidential race, so the pull would
act on every other House election at most. Plurality with fusion is the case where all three
conditions line up, and parties merge before the vote. Ranked counting also rewards finalists who win other parties' voters as second
preferences (Horowitz, *Ethnic Groups in Conflict*, 1985; Reilly, *Democracy in Divided Societies*,
2001), which moves positioning in the general, not the number of parties. Australia elects its House by
single-member IRV: minor parties survive by trading preferences, and government alternates between two
blocs, one a standing two-party coalition.

**The final five may be its own attractor (hypothesis).** A contest with M places supports up to about
M+1 viable candidates (Cox, *Making Votes Count*, 1997), so a winnow to five could settle presidential
competition at five or six parties, with House parties aligning behind them. At the defaults the five
finalists (LBR, NAT, CON, STY, CUP) are exactly the five parties above the House's effective threshold;
the four below it (DSA, LP, OAO, PRG) reach neither.

**STV's competition inside parties favors broad parties.** STV lets voters choose among a party's own
candidates, which rewards candidates for cultivating a personal vote (Carey and Shugart 1995). Factions
can then compete inside one party instead of splitting off, as in Ireland's and Malta's large parties.
The model has no competition inside parties: slates vote in a fixed order at the strong-discipline limit.
So the model cannot show STV's candidate-level advantage, electing the candidates a quota of voters find
acceptable across and within parties. In the simulation STV differs from Party List only through
transfers between parties and through ballot depth. A shallow ballot passes votes mostly along the
voter's own party's slate, so STV at top-3 behaves close to a list with transfers inside each party. That
resemblance comes from the slate assumption, not from STV in general: with no transfers at all, STV
becomes the single non-transferable vote, which is only semi-proportional and costs a party that runs
too many candidates.

**Party cohesion under STV.** STV lets voters choose among a party's own candidates, which rewards a
personal following and constituency service (Katz, *A Theory of Parties and Electoral Systems*, 1980;
Carey and Shugart 1995). The competition is over service, not ideology: Ireland's two large parties are
loose catch-all parties for reasons rooted in the civil war, while Malta's STV parties are among the
most polarized in Europe. Both parliaments vote cohesively because governments must survive confidence
votes. A US House has no confidence vote, and legislators answering to more than one principal vote
together less (Carey, "Competing Principals, Political Institutions, and Party Unity in Legislative
Voting," 2007). So floor cohesion in a US STV House would likely look more like today's Congress than
like a parliament. The model's fixed slate order is the strong-discipline limit, an upper bound on
cohesion; the Legislation tab's free-vote mode uses observed support rates instead.

## Assumptions, and where each is strongest

**Each party stands at the middle of its own voters.** Real parties choose where to stand. Cox (1990,
"Centripetal and Centrifugal Incentives in Electoral Systems") shows that large multi-member
districts reward parties for staying near their own voters, while plurality pushes parties toward
the median. So the assumption is most realistic for STV, Party List, and MMP. It is least realistic
under plurality, which is why the plurality views use fusion: coalitions form and nominate the
member that best fits the coalition's voters.

**A ballot ranks the voter's own party first, then the rest by distance.** The first choice is the
party whose voters the respondent most resembles, the membership probability that also assigns
respondents to parties. Lower preferences follow the distance from the voter to each party's center,
measured with one covariance shared by every party, so no party gains from being large or broad.
Across 18 electorates in the 2019 European Election Study, distance predicts voters' ratings of the
parties they did not vote for better than size-weighted membership (rank correlation 0.220 against
0.175, 12,512 respondents, strong signal), membership predicts the party rated highest slightly
better, and party size adds nothing to ratings beyond distance (`analysis/theory_checks/ballot_test/`).
Party positions hold under the distance rule: reassigning every respondent to the nearest center once
moves 20% of respondents and no center more than 0.53 (Mahalanobis). Slates vote as blocks (strong
party discipline). Every STV count uses the exact Droop quota, votes ÷ (seats + 1), plus a negligible margin
so no more candidates than seats can reach it; the whole-ballot +1 of real counts is dropped because the
model's votes are survey weights (about 197 per House district), where it would raise the quota 4 to 7%.
A party's slate is sized by the Droop rule from its expected vote, its average
membership probability among the voters who turn out at the selected turnout stop: a party expecting
k quotas runs k+1 candidates. The Senate's first round, which narrows the field to five finalists,
uses the same rule with five seats. Solidarity wins every
presidential head-to-head; the national IRV count eliminates it in round 2 (21.1% against
Conservative's 22.3%) because Civic Union's transfers follow distance.

Party List counts each voter's first choice only (each voter's top party, matching STV's first
preference), so a voter who sits between two parties counts the same as one at a party's center. An STV
ballot carries the voter's position relative to every party: a voter near a border ranks the neighboring
party next, and the vote moves there when the first choice is eliminated or elected with a surplus. STV
therefore uses more of what the typology measures about each voter, including how uncertain the
assignment is. It uses the order, not the strength: two voters with the same ranking cast the same ballot
however close they sit to a border. The prediction that this makes STV results depend less on exact
borders did not hold (Party borders are approximate).

**Opinion is held fixed.** Voters take positions from party leaders (Lenz, *Follow the Leader?*,
2012; Barber and Pope 2019), so 2024 opinion was measured under two-party cues. Divides that neither
party mobilizes are probably under-measured (Schattschneider, *The Semisovereign People*, 1960).
Cultural Conservatism, which separates the nine parties most (η² 0.74), is the dimension the two
parties sort on hardest.

**Party borders are approximate.** Most voters sit in one continuous mass, and a cluster is a region
of it. The bootstrap refits the parties in every draw, so seat intervals carry border uncertainty.
The prediction that ranked counting depends on exact borders less than single-choice counting did not
hold: across 1,000 re-clustered draws, Party List and STV seat intervals are the same width (median
ratio 1.00 over 140 configurations), and the two rules' seats correlate 0.69-0.98 across draws because
both count the same refit parties. List ranges run wider for the flank-side parties CON, DSA, and NAT;
STV ranges run wider for the center parties STY and CUP (`analysis/theory_checks/`).

**Turnout is observed, with a mobilization range.** Each group votes at its validated 2024 rate. The
turnout stops close part of the gap between groups, standing in for mobilization under a system
where every vote counts toward seats.

## Constitutional limits

House seats are apportioned to states, so every compensating tier (MMP's top-up and the reserve)
corrects within a state, never nationally. A party's statewide share can be made whole; its national
share cannot.

## Geography

A party's voters hold nearly the same positions everywhere (about 6 points of within-party spread by
region or by urban/rural; memory `parties-are-ideological-not-regional`). Geography acts through how
many of each group live where, not through regional parties. This fits the nationalization of
American political attention and behavior (Hopkins, *The Increasingly United States*, 2018) and the
stacking of social identities onto partisanship (Mason, *Uncivil Agreement*, 2018).

Nationalization cuts two ways for the party count. It removes the regional route to extra parties,
the route that gave Canada the Bloc Québécois (Caramani, *The Nationalization of Politics*, 2004, on
Europe). It also spreads small parties evenly, and an evenly spread small party wins no seats in
districts of four to nine. Under single-member districts, concentrated urban voters waste votes
(Rodden, *Why Cities Lose*, 2019); under the app's multi-member districts, city districts seat more
parties than rural ones (pooled effective parties 6.23 urban, 4.57 rural).

District make-up comes from CES respondents placed into districts, with no MRP step (multilevel
regression and poststratification: Park, Gelman, and Bafumi 2004; Lax and Phillips 2009). State and
density-tier readings are solid; single districts are estimates whose sampling noise the bootstrap carries.

## Which groups would consolidate

A district of M seats needs roughly 75%/(M+1) of the vote to win a seat reliably (Lijphart,
*Electoral Systems and Party Systems*, 1994): about 11% on the double map (average 5.67 seats) and
10% on the triple map (6.21). A larger House raises the Seat Product Model's expected party count
(4.13 double, 4.70 triple) through assembly size more than through district size.

Four parties fall below the threshold: DSA, LP, OAO, and PRG. They differ on every other
characteristic that bears on whether a group would organize or fold:

| Party | Voters % | Seat share ÷ vote share, double / triple STV | Voters ÷ adults (engagement) | Under fusion (defaults) |
| --- | ---: | --- | ---: | --- |
| DSA | 3.8 | 0.09 / 0.27 | 1.15 | runs alone |
| LP | 1.8 | 0.06 / 0.35 | 0.59 | joins the STY line |
| OAO | 6.4 | 0.55 / 0.64 | 0.84 | joins the STY line |
| PRG | 8.5 | 0.80 / 0.82 | 1.43 | merges with LBR first |

Sources: `docs/AGENT_SUMMARY.md` (House, top 7, 5% stop; party table), `docs/analysis/fusion_plurality.md`.

Hypotheses this supports, untested: LP is the likeliest to fold (small, low engagement, close to a
larger line). DSA is small but engaged and ideologically distant, the profile of a persistent minor
party where districts are large. PRG and OAO win seats; under-seated is not the same as unviable.

STV already consolidates mechanically: a small party's votes transfer to its neighbors when it is
eliminated. DSA wins 7 seats under STV, 13 under Party List, and 31 under MMP on the double map.

## Fusion's argument

Plurality with fusion collapses the nine parties into two competitive lines; proportional counting
gives each of the nine its own seats. At the defaults the national lines are CON ← NAT, STY ← CUP,
LBR, OAO, LP, PRG, and DSA alone. Two separate claims follow, and they need separate evidence:
- **Count.** Plurality produces two competitive blocs (Duverger's law at the level of coalitions).
- **Composition.** The coalitions rebuild two parties, not necessarily today's two. The right forms
  in one merge (NAT and CON, the closest pair, overlap 33.5); the center and left take five merges to
  form STY's line, and DSA joins none. That fits the Republicans as an ideological movement and the
  Democrats as a coalition of groups (Grossmann and Hopkins, *Asymmetric Politics*, 2016). The
  Harris/Trump and party-ID mapping is on the page (`TwoPartyCard.tsx`).

The strongest counterargument is that fusion gives minor parties leverage: the threat to withhold an
endorsement moves the major party (Argersinger 1980; Disch, *The Tyranny of the Two-Party System*,
2002). Leverage can move a coalition's nominee or platform, but the count still falls to two
competitive lines. The endorsement-pull setting partly models the leverage.

## Validation program

- **Cross-wave stability.** Factor structure is near-identical 2018-2024 (Tucker φ 0.90-0.99), and
  STY and CON are the most recoverable groups. That work predates the score correction and the
  nine-party typology; rerun it on 2018 and 2020. CES 2022 stays held back as the confirmation run.
- **Retrodiction.** New Zealand moved from first-past-the-post to MMP by referendum in 1993 and held
  its first MMP election in 1996. Clustering pre-1996 opinion and checking it against the parties
  that emerged tests claim 1 against a known answer. It tests which groups became parties, not the
  counting rule (New Zealand uses MMP).
- **Cross-national shape (run 2026-12-07, `analysis/theory_checks/cross_national/`, CSES IMD plus Bormann
  and Golder's electoral-systems data).** Left-right self-placement has one interior peak in all 124
  proportional-democracy election studies (35 countries), usually at 5. Opinion in proportional systems is
  slightly more spread than in majoritarian ones, with fewer people at 5 (26.7% against 32.2%). The US sits
  between the two (SD 2.37, 28.7% at 5). Shape does not predict party count or the largest party's share
  across 20 countries, though 20 countries cannot resolve correlations below about 0.45. One left-right
  scale, not four policy dimensions.
- **External typologies.** Other typologies show the same single overlapping mass (Echelon Insights' three-axis plot: economic conservatism, social conservatism, anti-establishment; source to cite). Pew's 2021 Political Typology also found nine groups. Echelon Insights'
  factors are reported to resemble these four (citation needed). Security & Order has no external
  corroboration yet.

## The consolidation view (ruled 2026-12-07)

The broad view gives every group its own party. The consolidation view asks which of them would
fold. Rules, fixed before any result is seen:
1. A party folds when its House STV seat share is under half its vote share.
2. Parties fold one at a time, lowest seat return first, rechecking after each.
3. The absorbing party is the one whose voters' positions overlap the folded party's most (the
   overlap measure fusion uses).
4. The absorbing party widens to take in the folded party's voters (accommodation; Meguid 2005). Its
   platform moves toward the folded party in proportion to the folded party's share of their combined
   voters, so a small party moves a large one little. The share of the absorber's own voters who then
   prefer another party measures what accommodation costs it.

The Seat Product Model's figure sits beside the result as a reference. It is never a target.

First run (2026-12-07, `analysis/consolidation/`, STV, top 7, 5% stop): on the triple map Libertarian folds
into Solidarity and DSA into Progressive, leaving seven parties at 6.01 effective parties (reference 4.70). On
the double map Organisation and Opportunity also folds, into Civic Union, leaving six at 5.64 (reference 4.13).
That third fold is marginal: a seat return of 0.470 against the 0.5 cutoff, and Civic Union (overlap 25.3)
only narrowly ahead of Solidarity (24.6) as its absorber. Folding the parties that win few seats barely moves the
effective number of parties; the remaining parties are all mid-sized, and further consolidation would mean
mid-sized parties merging, the merging fusion does. Both results sit inside the presidential reference range
above. The fusion and consolidation views show what happens if parties stay together; they are scenarios, not
expectations. The even party sizes are not a product of the clustering method: the same fit on a single bell-shaped
cloud with the observed spread gives a largest cluster of 37% and 3.7 effective clusters (fits not fully
converged), and on the observed data blurred enough to erase local clumps (h = 0.5) gives 28% and 5.6,
against 17.6% and 7.2 observed (unweighted). Only lightly blurred data (h = 0.25) comes out about as even.
The evenness reflects structure in American opinion (`analysis/theory_checks/mass_null/`).

## Open

- How to measure the social-structural element per group (demographic distinctiveness).
