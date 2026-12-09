# Agent summary: the nine-party simulation

Generated 2026-12-09 by `scripts/build_agent_summary.py` from the site's payloads. Do not edit by hand; rerun the script after the pipeline. Party order is left to right (`pipeline/party_codes.LEFT_RIGHT`, from `data/processed/party_order.csv`).

| Setting | Value | Source |
| --- | --- | --- |
| Respondents | 49,431 | `viz/src/data/crossPartyAffinity.json` nVoters |
| Parties | 9 | `pipeline/party_codes.py` |
| Field | rawMulti | app default (`scenario` URL param) |
| Ballot depth | top7 | app default (`depth`) |
| Turnout gap stop | 5% | app default (`part`) |
| Turnout stops in payloads | 0%, 5%, 10%, 15%, 20%, 25%, 30% | tab sources |
| Magnitude | double | app default (`wyoming`) |
| House seats (double) | 873 | `viz/src/data/houseDepthNational.json` |
| House seats (triple) | 1726 | same |
| Electors | 975 | `viz/src/data/houseStateMap.json` seats + 2 per state |
| Senate races / seats | 51 / 102 | `viz/src/data/pureMultiSenate*.json` (one race per state); chamber seats two per state |
| Legislation bills | 37 | `viz/src/data/candidateVoteModel.json` |
| Legislation default vote model | free | app default (`voteModel`) |
| DC statehood | off | app default (`dc`); see the note below |

Every table below counts DC as a state, as every payload is built. The app's default drops DC's seats (DC statehood off): the double House has 871 seats without DC's 2 (LBR 1, PRG 1 at the defaults, `viz/src/data/dcHouseSeats.json`), and the Senate has 100 seats without DC's 2 (LBR 2 under Condorcet), so a Senate majority is 51. DC keeps its electors under the 23rd Amendment, so the Electoral College is unchanged.

Sections: [Parties](#parties) · [House](#house) · [Presidency](#presidency) · [Senate](#senate) · [Legislation](#legislation) · [Coalitions by domain](#coalitions-by-domain) · [Budget priorities](#budget-priorities) · [Further analyses](#further-analyses)

## Parties

Sources: `viz/src/data/partyPopulation.json` (shares), `viz/src/data/clusterProfiles.json` (factor z-scores, key positions), `viz/src/data/factorLoadings.json` (η²), `viz/src/constants/parties.ts` (names, taglines).

Population share is each party's first-choice share of adults (post-weighted). Voter share re-weights the same head count by validated 2024 turnout (the 2024 electorate as cast). Factor z-scores are SDs from the national mean; high = more of the named trait.

| Party | Pop % | Voter % (2024) | Cultural Conservatism z (F4, η² 0.74) | Security & Order z (F1, η² 0.69) | Economic Conservatism z (F5, η² 0.69) | Government Distrust z (F2, η² 0.23) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **DSA** Democratic Socialists | 3.3 | 3.8 | -1.56 | -2.02 | -1.07 | +0.47 |
| **PRG** Progressive | 6.1 | 8.7 | -1.59 | -0.75 | -1.11 | -0.44 |
| **LBR** Labor | 11.7 | 13.4 | -1.13 | -0.99 | -0.71 | -0.22 |
| **CUP** Civic Union | 10.8 | 11.3 | -0.79 | +0.43 | -0.03 | -0.51 |
| **STY** Solidarity | 22.1 | 11.7 | +0.38 | -0.60 | -0.29 | -0.13 |
| **OAO** Order and Opportunity | 7.5 | 6.3 | +0.03 | +0.28 | -1.21 | -0.85 |
| **CON** Conservative | 17.6 | 19.0 | +0.56 | +0.88 | +0.39 | +0.18 |
| **LP** Libertarian | 2.9 | 1.7 | -0.31 | -0.83 | +1.38 | +1.12 |
| **NAT** Nationalist | 18.0 | 24.0 | +1.07 | +0.90 | +1.30 | +0.67 |

| Factor | Key | η² | Between/within | High pole | Low pole |
| --- | --- | ---: | ---: | --- | --- |
| Cultural Conservatism | F4 | 0.745 | 1.71 | Restricts abortion and gender transition for minors; backs school vouchers; born-again | Protects abortion access, same-sex marriage and contraception |
| Security & Order | F1 | 0.693 | 1.5 | More police and border patrols, more law-enforcement spending | Fewer police, more spending on other services |
| Economic Conservatism | F5 | 0.686 | 1.48 | Cuts state spending on health care, education and welfare; opposes Medicaid expansion | Raises state social spending, expands Medicaid, taxes high earners |
| Government Distrust | F2 | 0.233 | 0.55 | Little or no trust in federal and state government; doubts elections are fair | Trusts federal and state government and elections |

Profiles (tagline from the app; positions are the party's top differentiators: % of members who support, and the gap vs the nation in points):

| Party | Tagline | Top positions |
| --- | --- | --- |
| **DSA** | Against police, border enforcement, and surveillance; the youngest and most secular party | Increase border patrols 1% (-59); Decrease police by 10%, increase other funding 100% (+43); Ban TikTok unless China sells to a US company 11% (-30) |
| **PRG** | The professional left: progressive across the board, the most politically active, and pro-Ukraine | School voucher subsidies 3% (-18); Extend the 2017 tax cuts 7% (-17); Increase border patrols 67% (+40) |
| **LBR** | Progressive on rights, climate, and taxes; three in ten cross over on tax cuts and vouchers | Increase state spending on transportation & infrastructure 78% (-15); Renew post-9/11 surveillance programs 25% (+11); Halt new oil and gas leases on federal lands 81% (-15) |
| **CUP** | Socially liberal and pro-police; funds public services and resists aid paid to individuals | Prohibit women traveling to another state for abortion 8% (-18); Increase state spending on welfare 20% (-34); Decrease police by 10%, increase other funding 8% (-19) |
| **STY** | The working-class middle: economically left, culturally traditional, and least engaged in politics | Make abortion illegal in all circumstances 17% (+11); Spend $150B/yr on infrastructure 75% (-21); Increase spending on mental health & school safety 90% (-8) |
| **OAO** | Spends on health care, schools, and police alike, and trusts government the most | Increase state spending on transportation & infrastructure 92% (+33); Increase state spending on law enforcement 88% (+40); Forgive up to $20k of student loan debt per person 95% (+34) |
| **CON** | United on borders, police, energy, and tax cuts; split on abortion, guns, and climate | Build a wall between the U.S. and Mexico 93% (+24); Increase fossil fuel production in the U.S. 90% (+20); Require background checks on all gun sales 94% (+6) |
| **LP** | Distrusts elections and government, opposes public spending of every kind, and wants out of foreign wars | Increase state spending on law enforcement 11% (-49); Increase state spending on transportation & infrastructure 20% (-35); Ban TikTok unless China sells to a US company 32% (-29) |
| **NAT** | Conservative on every issue at near-unanimity, and the most politically engaged right | Prevent government from banning gas stoves 94% (+25); Repeal the Affordable Care Act 91% (+36); Always allow abortion as a matter of personal choice 10% (-37) |

## House

Sources: STV and party list from `viz/src/data/houseDepthNational.json` [top7][magnitude][stop] (what the House tab shows at a ranked depth); MMP from `viz/src/data/houseMmpNational.json` (MMP uses the 436 real districts plus a per-state top-off; it has no depth setting). Turnout stop 5%.

### Double magnitude

| Party | Vote % | STV seats | STV % | List seats | List % | MMP seats | MMP % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DSA | 3.8 | 7 | 0.8 | 13 | 1.5 | 31 | 3.6 |
| PRG | 8.5 | 72 | 8.2 | 67 | 7.7 | 68 | 7.8 |
| LBR | 13.2 | 139 | 15.9 | 130 | 14.9 | 119 | 13.6 |
| CUP | 11.3 | 114 | 13.1 | 112 | 12.8 | 98 | 11.2 |
| STY | 12.6 | 140 | 16.0 | 127 | 14.5 | 112 | 12.8 |
| OAO | 6.4 | 36 | 4.1 | 42 | 4.8 | 58 | 6.6 |
| CON | 18.9 | 175 | 20.0 | 168 | 19.2 | 160 | 18.3 |
| LP | 1.8 | 1 | 0.1 | 1 | 0.1 | 8 | 0.9 |
| NAT | 23.5 | 189 | 21.6 | 213 | 24.4 | 219 | 25.1 |
| **Total** |  | 873 |  | 873 |  | 873 |  |

| Metric | STV | Party list | MMP |
| --- | ---: | ---: | ---: |
| Gallagher index | 4.7 | 3.27 | 1.5 |
| Unrepresented voters % | 0.76 | 16.65 | 10.46 |
| Wasted votes % | 15.03 | 20.98 |  |
| MMP district / top-off / overhang seats |  |  | 436 / 437 / 23 |

### Triple magnitude

| Party | Vote % | STV seats | STV % | List seats | List % | MMP seats | MMP % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DSA | 3.8 | 24 | 1.4 | 29 | 1.7 | 61 | 3.5 |
| PRG | 8.5 | 133 | 7.7 | 134 | 7.8 | 144 | 8.3 |
| LBR | 13.2 | 274 | 15.9 | 240 | 13.9 | 231 | 13.4 |
| CUP | 11.3 | 223 | 12.9 | 210 | 12.2 | 195 | 11.3 |
| STY | 12.6 | 257 | 14.9 | 253 | 14.7 | 223 | 12.9 |
| OAO | 6.4 | 86 | 5.0 | 87 | 5.0 | 114 | 6.6 |
| CON | 18.9 | 334 | 19.4 | 339 | 19.6 | 323 | 18.7 |
| LP | 1.8 | 6 | 0.3 | 11 | 0.6 | 34 | 2.0 |
| NAT | 23.5 | 389 | 22.5 | 423 | 24.5 | 401 | 23.2 |
| **Total** |  | 1726 |  | 1726 |  | 1726 |  |

| Metric | STV | Party list | MMP |
| --- | ---: | ---: | ---: |
| Gallagher index | 3.65 | 2.78 | 0.43 |
| Unrepresented voters % | 0.16 | 14.77 | 1.52 |
| Wasted votes % | 13.89 | 18.96 |  |
| MMP district / top-off / overhang seats |  |  | 436 / 1290 / 1 |

STV seats by turnout stop (double, top7):

| Party | 0% | 5% | 10% | 15% | 20% | 25% | 30% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DSA | 6 | 7 | 7 | 7 | 6 | 7 | 6 |
| PRG | 76 | 72 | 70 | 68 | 64 | 59 | 59 |
| LBR | 139 | 139 | 136 | 137 | 139 | 140 | 140 |
| CUP | 113 | 114 | 121 | 117 | 114 | 116 | 112 |
| STY | 127 | 140 | 141 | 148 | 153 | 155 | 164 |
| OAO | 39 | 36 | 41 | 43 | 43 | 47 | 50 |
| CON | 175 | 175 | 174 | 171 | 172 | 169 | 170 |
| LP | 0 | 1 | 1 | 1 | 1 | 1 | 2 |
| NAT | 198 | 189 | 182 | 181 | 181 | 179 | 170 |

### Effective number of parties

Laakso–Taagepera on seats, STV double top7 at 5%, from the per-district winners in `viz/public/data/housePartyList.json` (the map the House tab shows at a depth; `districtStvResults*.json` holds the full-ranking tree). Seat Product Model: Taagepera 2007, M̄ = 873 seats / 154 districts. Write-up: `docs/analysis/house_enpp.md`.

| Measure | Value |
| --- | ---: |
| National ENPP | 6.11 |
| National effective parties on first-choice votes | 6.67 |
| Mean / median district ENPP | 4.59 / 4.50 |
| Mean / median distinct parties per district | 4.90 / 5 |
| Mean magnitude M̄ | 5.67 |
| SPM ENPP (M̄·S)^(1/6) | 4.13 |
| SPM largest seat share (M̄·S)^(−1/8) / observed | 34.5% / 21.6% |
| National ÷ mean-district ENPP | 1.33 |

| Tier | Districts | Seats | Mean M | Mean district ENPP | Median district ENPP | Mean distinct parties | Pooled tier ENPP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Urban | 91 | 538 | 5.91 | 4.92 | 5.00 | 5.20 | 6.51 |
| Suburban | 45 | 261 | 5.80 | 4.46 | 4.45 | 4.84 | 5.40 |
| Rural | 18 | 74 | 4.11 | 3.30 | 3.57 | 3.50 | 4.56 |

## Presidency

Sources: primary from `viz/public/data/primaryDepth.json` [top7]; general from `viz/public/data/generalDepth.json` [top7] (identical to `rawMultiPresidentialElectionTurnoutL5.json` at the default); top-two reduction from `viz/public/data/topTwo.json`; per-state elector rules computed here with a port of `viz/src/lib/ecAllocation.ts` over `irvStateWinners`, weights `houseStateMap.json` seats + 2.

### Primary (27 candidates, stages Retail → Pod A → Pod C → Pod BD; turnout 5%)

Finalists: LBR_1, CUP_1, STY_1, CON_1, NAT_1. Cells are the vote % held after each stage's STV count; survivors are elected at the quota, so they tie by construction. ✗ marks the stage a candidate was cut.

| Candidate | Retail % | Pod A % | Pod C % | Pod BD % |
| --- | ---: | ---: | ---: | ---: |
| NAT_1 | 7.7 | 10.0 | 12.5 | 16.7 |
| CON_1 | 7.7 | 10.0 | 12.5 | 16.7 |
| LBR_1 | 7.7 | 10.0 | 12.5 | 16.7 |
| STY_1 | 7.7 | 10.0 | 12.5 | 16.7 |
| CUP_1 | 7.7 | 10.0 | 12.5 | 16.7 |
| PRG_1 | 7.7 | 10.0 | 12.5 | 0.0 ✗ |
| NAT_2 | 7.7 | 10.0 | 12.5 | 0.0 ✗ |
| OAO_1 | 7.7 | 10.0 | 0.0 ✗ |  |
| CON_2 | 7.7 | 10.0 | 0.0 ✗ |  |
| CON_3 | 7.7 | 0.0 ✗ |  |  |
| LBR_2 | 7.7 | 0.0 ✗ |  |  |
| NAT_3 | 7.7 | 0.0 ✗ |  |  |
| DSA_1 | 0.0 ✗ |  |  |  |
| LP_1 | 0.0 ✗ |  |  |  |
| CUP_2 | 0.0 ✗ |  |  |  |
| CUP_3 | 0.0 ✗ |  |  |  |
| DSA_2 | 0.0 ✗ |  |  |  |
| DSA_3 | 0.0 ✗ |  |  |  |
| LBR_3 | 0.0 ✗ |  |  |  |
| LP_2 | 0.0 ✗ |  |  |  |
| LP_3 | 0.0 ✗ |  |  |  |
| OAO_2 | 0.0 ✗ |  |  |  |
| OAO_3 | 0.0 ✗ |  |  |  |
| PRG_2 | 0.0 ✗ |  |  |  |
| PRG_3 | 0.0 ✗ |  |  |  |
| STY_2 | 0.0 ✗ |  |  |  |
| STY_3 | 0.0 ✗ |  |  |  |

### General: winners and finalists by turnout stop

| Stop | Finalists (national first-choice %) | Condorcet | IRV | FPTP (first choice) |
| --- | --- | --- | --- | --- |
| 0% | LBR_1 27.1, NAT_1 24.4, CON_1 19.2, STY_1 15.7, CUP_1 13.6 | STY_1 | CON_1 | LBR_1 |
| 5% | LBR_1 26.7, NAT_1 23.9, CON_1 19.1, STY_1 16.7, CUP_1 13.6 | STY_1 | CON_1 | LBR_1 |
| 10% | LBR_1 26.4, NAT_1 23.5, CON_1 19.0, STY_1 17.5, CUP_1 13.6 | STY_1 | CON_1 | LBR_1 |
| 15% | LBR_1 26.1, NAT_1 23.1, CON_1 18.9, STY_1 18.3, CUP_1 13.6 | STY_1 | LBR_1 | LBR_1 |
| 20% | LBR_1 25.8, NAT_1 22.7, STY_1 19.1, CON_1 18.9, CUP_1 13.6 | STY_1 | LBR_1 | LBR_1 |
| 25% | LBR_1 25.5, NAT_1 22.3, STY_1 19.8, CON_1 18.8, CUP_1 13.6 | STY_1 | STY_1 | LBR_1 |
| 30% | LBR_1 25.2, NAT_1 22.0, STY_1 20.5, CON_1 18.7, CUP_1 13.6 | STY_1 | STY_1 | LBR_1 |

### Head-to-head matrix (turnout 5%): % of voters ranking row above column

|  | LBR_1 | CUP_1 | STY_1 | CON_1 | NAT_1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LBR_1 | — | 31.8 | 32.8 | 43.1 | 51.2 |
| CUP_1 | 68.2 | — | 40.9 | 51.0 | 59.9 |
| STY_1 | 67.2 | 59.1 | — | 53.6 | 62.1 |
| CON_1 | 56.9 | 49.0 | 46.4 | — | 76.0 |
| NAT_1 | 48.8 | 40.1 | 37.9 | 24.0 | — |

### IRV rounds (turnout 5%)

| Candidate | R1 | R2 | R3 | R4 |
| --- | ---: | ---: | ---: | ---: |
| LBR_1 | 26.7 | 32.6 | 43.1 | 43.1 |
| CUP_1 | 13.6 ✗ |  |  |  |
| STY_1 | 16.6 | 21.1 ✗ |  |  |
| CON_1 | 19.1 | 22.3 | 32.9 | 56.9 |
| NAT_1 | 23.9 | 23.9 | 24.0 ✗ |  |

### Electors by rule and turnout stop

Total electors 975, majority 488. Top-2 rules: every ballot counts for whichever of the two national finalists it ranks higher (pair from the Condorcet or the IRV route), then each state allocates proportionally or winner-take-all. Per-state rules ignore the national result. A blank winner means no majority (the House decides).

| Stop | Rule | Electors | Winner | Note |
| --- | --- | --- | --- | --- |
| 0% | Top-2 proportional (condorcet pair) | STY_1 570, CUP_1 405 | STY_1 | pop STY_1 58.8% |
| 0% | Top-2 WTA (condorcet pair) | STY_1 924, CUP_1 51 | STY_1 | pop STY_1 58.8% |
| 0% | Top-2 proportional (irv pair) | CON_1 551, LBR_1 424 | CON_1 | pop CON_1 56.9% |
| 0% | Top-2 WTA (irv pair) | CON_1 699, LBR_1 276 | CON_1 | pop CON_1 56.9% |
| 0% | Per-state proportional to first choice | LBR_1 262, NAT_1 228, CON_1 188, STY_1 162, CUP_1 135 |  |  |
| 0% | Per-state WTA, first choice | LBR_1 502, NAT_1 451, CON_1 17, STY_1 5 | LBR_1 |  |
| 0% | Per-state IRV, WTA | CON_1 432, STY_1 304, LBR_1 144, NAT_1 90, CUP_1 5 |  |  |
| 0% | Per-state Condorcet, WTA | STY_1 624, CON_1 300, CUP_1 43, LBR_1 8 | STY_1 |  |
| 5% | Top-2 proportional (condorcet pair) | STY_1 573, CUP_1 402 | STY_1 | pop STY_1 59.1% |
| 5% | Top-2 WTA (condorcet pair) | STY_1 924, CUP_1 51 | STY_1 | pop STY_1 59.1% |
| 5% | Top-2 proportional (irv pair) | CON_1 551, LBR_1 424 | CON_1 | pop CON_1 56.9% |
| 5% | Top-2 WTA (irv pair) | CON_1 699, LBR_1 276 | CON_1 | pop CON_1 56.9% |
| 5% | Per-state proportional to first choice | LBR_1 259, NAT_1 226, CON_1 187, STY_1 170, CUP_1 133 |  |  |
| 5% | Per-state WTA, first choice | LBR_1 561, NAT_1 392, CON_1 17, STY_1 5 | LBR_1 |  |
| 5% | Per-state IRV, WTA | CON_1 389, STY_1 370, LBR_1 126, NAT_1 90 |  |  |
| 5% | Per-state Condorcet, WTA | STY_1 639, CON_1 285, CUP_1 43, LBR_1 8 | STY_1 |  |
| 10% | Top-2 proportional (condorcet pair) | STY_1 575, CUP_1 400 | STY_1 | pop STY_1 59.5% |
| 10% | Top-2 WTA (condorcet pair) | STY_1 924, CUP_1 51 | STY_1 | pop STY_1 59.5% |
| 10% | Top-2 proportional (irv pair) | CON_1 551, LBR_1 424 | CON_1 | pop CON_1 56.8% |
| 10% | Top-2 WTA (irv pair) | CON_1 699, LBR_1 276 | CON_1 | pop CON_1 56.8% |
| 10% | Per-state proportional to first choice | LBR_1 255, NAT_1 220, CON_1 186, STY_1 177, CUP_1 137 |  |  |
| 10% | Per-state WTA, first choice | LBR_1 561, NAT_1 378, CON_1 31, STY_1 5 | LBR_1 |  |
| 10% | Per-state IRV, WTA | STY_1 419, CON_1 385, LBR_1 118, NAT_1 53 |  |  |
| 10% | Per-state Condorcet, WTA | STY_1 649, CON_1 275, CUP_1 43, LBR_1 8 | STY_1 |  |
| 15% | Top-2 proportional (condorcet pair) | STY_1 578, CUP_1 397 | STY_1 | pop STY_1 59.8% |
| 15% | Top-2 WTA (condorcet pair) | STY_1 944, CUP_1 31 | STY_1 | pop STY_1 59.8% |
| 15% | Top-2 proportional (irv pair) | LBR_1 507, NAT_1 468 | LBR_1 | pop LBR_1 51.8% |
| 15% | Top-2 WTA (irv pair) | LBR_1 566, NAT_1 409 | LBR_1 | pop LBR_1 51.8% |
| 15% | Per-state proportional to first choice | LBR_1 254, NAT_1 218, CON_1 185, STY_1 183, CUP_1 135 |  |  |
| 15% | Per-state WTA, first choice | LBR_1 502, NAT_1 378, STY_1 74, CON_1 21 | LBR_1 |  |
| 15% | Per-state IRV, WTA | STY_1 478, CON_1 281, LBR_1 161, NAT_1 55 |  |  |
| 15% | Per-state Condorcet, WTA | STY_1 702, CON_1 242, CUP_1 23, LBR_1 8 | STY_1 |  |
| 20% | Top-2 proportional (condorcet pair) | STY_1 581, CUP_1 394 | STY_1 | pop STY_1 60.1% |
| 20% | Top-2 WTA (condorcet pair) | STY_1 944, CUP_1 31 | STY_1 | pop STY_1 60.1% |
| 20% | Top-2 proportional (irv pair) | LBR_1 510, NAT_1 465 | LBR_1 | pop LBR_1 52.1% |
| 20% | Top-2 WTA (irv pair) | LBR_1 596, NAT_1 379 | LBR_1 | pop LBR_1 52.1% |
| 20% | Per-state proportional to first choice | LBR_1 252, NAT_1 208, STY_1 190, CON_1 189, CUP_1 136 |  |  |
| 20% | Per-state WTA, first choice | LBR_1 502, NAT_1 259, STY_1 193, CON_1 21 | LBR_1 |  |
| 20% | Per-state IRV, WTA | STY_1 399, CON_1 317, LBR_1 204, NAT_1 55 |  |  |
| 20% | Per-state Condorcet, WTA | STY_1 726, CON_1 218, CUP_1 23, LBR_1 8 | STY_1 |  |
| 25% | Top-2 proportional (condorcet pair) | STY_1 584, CUP_1 391 | STY_1 | pop STY_1 60.3% |
| 25% | Top-2 WTA (condorcet pair) | STY_1 944, CUP_1 31 | STY_1 | pop STY_1 60.3% |
| 25% | Top-2 proportional (irv pair) | STY_1 633, NAT_1 342 | STY_1 | pop STY_1 63.9% |
| 25% | Top-2 WTA (irv pair) | STY_1 944, NAT_1 31 | STY_1 | pop STY_1 63.9% |
| 25% | Per-state proportional to first choice | LBR_1 251, NAT_1 208, STY_1 194, CON_1 186, CUP_1 136 |  |  |
| 25% | Per-state WTA, first choice | LBR_1 502, NAT_1 239, STY_1 193, CON_1 41 | LBR_1 |  |
| 25% | Per-state IRV, WTA | STY_1 399, CON_1 326, LBR_1 181, NAT_1 55, CUP_1 14 |  |  |
| 25% | Per-state Condorcet, WTA | STY_1 756, CON_1 188, CUP_1 23, LBR_1 8 | STY_1 |  |
| 30% | Top-2 proportional (condorcet pair) | STY_1 584, CUP_1 391 | STY_1 | pop STY_1 60.6% |
| 30% | Top-2 WTA (condorcet pair) | STY_1 948, CUP_1 27 | STY_1 | pop STY_1 60.6% |
| 30% | Top-2 proportional (irv pair) | STY_1 633, NAT_1 342 | STY_1 | pop STY_1 64.3% |
| 30% | Top-2 WTA (irv pair) | STY_1 944, NAT_1 31 | STY_1 | pop STY_1 64.3% |
| 30% | Per-state proportional to first choice | LBR_1 247, NAT_1 206, STY_1 203, CON_1 184, CUP_1 135 |  |  |
| 30% | Per-state WTA, first choice | LBR_1 502, NAT_1 239, STY_1 193, CON_1 41 | LBR_1 |  |
| 30% | Per-state IRV, WTA | STY_1 444, CON_1 280, LBR_1 182, NAT_1 55, CUP_1 14 |  |  |
| 30% | Per-state Condorcet, WTA | STY_1 756, CON_1 188, CUP_1 23, LBR_1 8 | STY_1 |  |

## Senate

Sources: `viz/src/data/uncertainty<stop>.json` senate (re-clustering bootstrap; the Senate map and chamber read this) and `viz/src/data/pureMultiSenate{Condorcet,IRV}<stop>.json` (the single observed run, the map's fallback fill). Delegations computed with a port of `viz/src/lib/senateDelegations.ts`. Rank-7 ballots, one modelled race per state (51).

The chamber is two senators per state (102 seats). Each state sends its bootstrap-modal winner twice, unless the runner-up is within 21 points of resample win share, in which case it splits one each.

Chamber seats by turnout stop (split states in the last column):

| Stop | Method | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT | Total | Splits |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0% | Condorcet |  |  | 4 | 20 | 33 |  | 45 |  |  | 102 | 9 |
| 0% | IRV |  | 1 | 22 | 4 | 12 | 1 | 51 |  | 11 | 102 | 23 |
| 5% | Condorcet |  |  | 4 | 17 | 37 |  | 44 |  |  | 102 | 11 |
| 5% | IRV |  | 1 | 23 | 3 | 16 | 1 | 48 |  | 10 | 102 | 21 |
| 10% | Condorcet |  |  | 4 | 16 | 40 |  | 42 |  |  | 102 | 12 |
| 10% | IRV |  | 1 | 20 | 5 | 20 | 2 | 47 |  | 7 | 102 | 20 |
| 15% | Condorcet |  |  | 4 | 13 | 45 |  | 40 |  |  | 102 | 13 |
| 15% | IRV |  | 1 | 19 | 5 | 24 | 2 | 44 |  | 7 | 102 | 20 |
| 20% | Condorcet |  |  | 4 | 10 | 50 |  | 38 |  |  | 102 | 10 |
| 20% | IRV |  | 2 | 17 | 5 | 28 | 1 | 42 |  | 7 | 102 | 22 |
| 25% | Condorcet |  |  | 4 | 6 | 56 |  | 36 |  |  | 102 | 6 |
| 25% | IRV |  | 2 | 17 | 5 | 29 | 1 | 42 |  | 6 | 102 | 20 |
| 30% | Condorcet |  |  | 4 | 5 | 59 |  | 34 |  |  | 102 | 7 |
| 30% | IRV |  | 2 | 17 | 4 | 31 | 1 | 42 |  | 5 | 102 | 20 |

Single observed run, one winner per state (51 races):

| Stop | Method | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0% | Condorcet |  |  | 2 | 7 | 18 | 1 | 23 |  |  |
| 0% | IRV |  | 1 | 12 |  | 6 | 1 | 26 |  | 5 |
| 5% | Condorcet |  |  | 2 | 6 | 21 |  | 22 |  |  |
| 5% | IRV |  | 1 | 11 |  | 11 | 1 | 22 |  | 5 |
| 10% | Condorcet |  |  | 2 | 5 | 23 |  | 21 |  |  |
| 10% | IRV |  | 1 | 11 | 1 | 13 |  | 21 |  | 4 |
| 15% | Condorcet |  |  | 2 | 3 | 26 |  | 20 |  |  |
| 15% | IRV |  | 1 | 12 | 1 | 14 |  | 19 |  | 4 |
| 20% | Condorcet |  |  | 2 | 2 | 29 |  | 18 |  |  |
| 20% | IRV |  |  | 13 | 1 | 13 |  | 20 |  | 4 |
| 25% | Condorcet |  |  | 2 | 2 | 31 |  | 16 |  |  |
| 25% | IRV |  |  | 10 | 3 | 13 | 1 | 20 |  | 4 |
| 30% | Condorcet |  |  | 2 | 2 | 31 |  | 16 |  |  |
| 30% | IRV |  |  | 11 | 2 | 14 | 2 | 18 |  | 4 |

Bootstrap at turnout 5% (1000 draws), on the 102-seat basis with each state's winner doubled: expected [95% range]

| Party | Condorcet | IRV |
| --- | --- | --- |
| DSA |  | 0.0 [0–0] |
| PRG | 0.1 [0–2] | 2.4 [0–8] |
| LBR | 4.3 [2–8] | 20.5 [10–30] |
| CUP | 21.1 [4–73] | 9.0 [0–41] |
| STY | 35.6 [0–56] | 16.3 [0–32] |
| OAO | 1.1 [0–4] | 1.9 [0–6] |
| CON | 39.5 [18–56] | 39.9 [20–58] |
| LP | 0.0 [0–1] | 0.0 [0–1] |
| NAT | 0.2 [0–2] | 11.9 [2–24] |

By state (turnout 5%): observed winner · resample leader and its share · delegation

| State | Cond observed | Cond resample | Cond seats | IRV observed | IRV resample | IRV seats |
| --- | --- | --- | --- | --- | --- | --- |
| AK | STY | STY 83%, CON 10% | STY/STY | LBR | LBR 54%, STY 28% | LBR/LBR |
| AL | CON | CON 88%, STY 9% | CON/CON | STY | CON 43%, STY 35% | CON/STY (split) |
| AR | CON | CON 50%, STY 47% | CON/STY (split) | STY | STY 41%, CON 38% | STY/CON (split) |
| AZ | CON | CON 98%, CUP 1% | CON/CON | NAT | NAT 78%, CON 22% | NAT/NAT |
| CA | STY | STY 55%, CUP 45% | STY/CUP (split) | STY | STY 46%, LBR 28% | STY/LBR (split) |
| CO | STY | STY 45%, CUP 43% | STY/CUP (split) | LBR | LBR 75%, CON 11% | LBR/LBR |
| CT | STY | STY 70%, CUP 29% | STY/STY | LBR | STY 42%, LBR 41% | STY/LBR (split) |
| DC | LBR | LBR 93%, PRG 4% | LBR/LBR | LBR | LBR 62%, PRG 36% | LBR/LBR |
| DE | CUP | STY 40%, CUP 39% | STY/CUP (split) | OAO | OAO 39%, CUP 35% | OAO/CUP (split) |
| FL | STY | STY 76%, CUP 14% | STY/STY | CON | CON 48%, STY 45% | CON/STY (split) |
| GA | STY | STY 64%, CON 26% | STY/STY | STY | STY 59%, CON 24% | STY/STY |
| HI | STY | STY 46%, CUP 46% | STY/CUP (split) | LBR | LBR 40%, CON 37% | LBR/CON (split) |
| IA | CON | CON 75%, CUP 18% | CON/CON | CON | CON 48%, NAT 31% | CON/NAT (split) |
| ID | CON | CON 96%, NAT 4% | CON/CON | CON | CON 79%, NAT 20% | CON/CON |
| IL | STY | STY 77%, CUP 22% | STY/STY | CON | CON 68%, LBR 22% | CON/CON |
| IN | CON | CON 77%, STY 18% | CON/CON | CON | CON 87%, STY 8% | CON/CON |
| KS | CON | CON 62%, STY 31% | CON/CON | NAT | NAT 42%, CON 39% | NAT/CON (split) |
| KY | CON | CON 78%, STY 17% | CON/CON | CON | CON 84%, STY 12% | CON/CON |
| LA | CON | CON 72%, STY 24% | CON/CON | STY | STY 55%, NAT 23% | STY/STY |
| MA | CUP | CUP 54%, STY 40% | CUP/STY (split) | LBR | LBR 77%, PRG 10% | LBR/LBR |
| MD | STY | STY 74%, CUP 25% | STY/STY | STY | STY 41%, LBR 38% | STY/LBR (split) |
| ME | STY | CUP 60%, STY 26% | CUP/CUP | CON | CON 55%, LBR 26% | CON/CON |
| MI | CON | CON 79%, STY 13% | CON/CON | NAT | NAT 52%, CON 44% | NAT/CON (split) |
| MN | CUP | CUP 80%, STY 12% | CUP/CUP | LBR | CON 60%, LBR 34% | CON/CON |
| MO | CON | CON 86%, STY 10% | CON/CON | STY | STY 43%, CON 40% | STY/CON (split) |
| MS | CON | CON 66%, STY 29% | CON/CON | CON | CON 74%, STY 21% | CON/CON |
| MT | CON | CON 87%, STY 8% | CON/CON | CON | CON 73%, NAT 14% | CON/CON |
| NC | STY | STY 74%, CON 18% | STY/STY | CON | CON 60%, STY 24% | CON/CON |
| ND | CON | CON 66%, CUP 18% | CON/CON | CON | CON 39%, CUP 31% | CON/CUP (split) |
| NE | CON | CON 69%, CUP 19% | CON/CON | CON | CON 39%, NAT 29% | CON/NAT (split) |
| NH | CUP | CUP 77%, STY 12% | CUP/CUP | CON | CON 64%, LBR 20% | CON/CON |
| NJ | STY | STY 65%, CUP 30% | STY/STY | CON | CON 49%, LBR 43% | CON/LBR (split) |
| NM | STY | STY 68%, OAO 17% | STY/STY | LBR | LBR 51%, OAO 24% | LBR/LBR |
| NV | STY | STY 71%, CUP 17% | STY/STY | CON | CON 40%, LBR 31% | CON/LBR (split) |
| NY | STY | STY 68%, CUP 31% | STY/STY | STY | LBR 43%, STY 34% | LBR/STY (split) |
| OH | CON | CON 61%, STY 30% | CON/CON | CON | CON 84%, STY 6% | CON/CON |
| OK | CON | CON 86%, STY 9% | CON/CON | NAT | NAT 42%, CON 20% | NAT/NAT |
| OR | CUP | CUP 52%, STY 33% | CUP/STY (split) | LBR | LBR 93%, PRG 5% | LBR/LBR |
| PA | STY | CUP 50%, STY 44% | CUP/STY (split) | CON | CON 80%, LBR 14% | CON/CON |
| RI | STY | STY 41%, CUP 40% | STY/CUP (split) | LBR | LBR 44%, CUP 34% | LBR/CUP (split) |
| SC | STY | STY 52%, CON 41% | STY/CON (split) | STY | STY 57%, CON 27% | STY/STY |
| SD | CON | CON 85%, STY 8% | CON/CON | CON | CON 73%, NAT 15% | CON/CON |
| TN | CON | CON 100%, NAT 0% | CON/CON | CON | CON 70%, NAT 30% | CON/CON |
| TX | STY | STY 74%, CON 16% | STY/STY | STY | STY 80%, CON 14% | STY/STY |
| UT | CON | CON 80%, STY 17% | CON/CON | CON | CON 60%, NAT 25% | CON/CON |
| VA | STY | STY 85%, CUP 8% | STY/STY | STY | CON 61%, STY 15% | CON/CON |
| VT | LBR | LBR 71%, OAO 13% | LBR/LBR | PRG | PRG 44%, LBR 39% | PRG/LBR (split) |
| WA | CUP | CUP 61%, STY 36% | CUP/CUP | LBR | LBR 82%, CUP 12% | LBR/LBR |
| WI | STY | CUP 38%, STY 37% | CUP/STY (split) | NAT | NAT 27%, CON 27% | NAT/CON (split) |
| WV | CON | CON 97%, CUP 2% | CON/CON | CON | CON 97%, CUP 2% | CON/CON |
| WY | CON | CON 87%, NAT 6% | CON/CON | CON | CON 50%, NAT 39% | CON/NAT (split) |

## Legislation

Source: `viz/src/data/candidateVoteModel.json` (37 bills, each party's observed support), computed with a port of `viz/src/components/legislation/PartyAgreement.tsx`. Position-based, so it does not move with seats or turnout.

### Free vote: 100 − average gap in support across the bills

|  | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DSA | — | 92 | 88 | 68 | 63 | 69 | 42 | 53 | 26 |
| PRG | 92 | — | 93 | 75 | 69 | 75 | 48 | 57 | 32 |
| LBR | 88 | 93 | — | 80 | 75 | 81 | 54 | 64 | 38 |
| CUP | 68 | 75 | 80 | — | 85 | 88 | 73 | 74 | 56 |
| STY | 63 | 69 | 75 | 85 | — | 88 | 78 | 78 | 61 |
| OAO | 69 | 75 | 81 | 88 | 88 | — | 72 | 70 | 55 |
| CON | 42 | 48 | 54 | 73 | 78 | 72 | — | 80 | 83 |
| LP | 53 | 57 | 64 | 74 | 78 | 70 | 80 | — | 71 |
| NAT | 26 | 32 | 38 | 56 | 61 | 55 | 83 | 71 | — |

### Whipped: % of bills where both parties' majorities fall on the same side

|  | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DSA | — | 95 | 92 | 73 | 68 | 62 | 24 | 24 | 14 |
| PRG | 95 | — | 97 | 78 | 73 | 68 | 30 | 30 | 19 |
| LBR | 92 | 97 | — | 81 | 76 | 70 | 32 | 32 | 22 |
| CUP | 73 | 78 | 81 | — | 73 | 78 | 51 | 35 | 41 |
| STY | 68 | 73 | 76 | 73 | — | 89 | 57 | 41 | 46 |
| OAO | 62 | 68 | 70 | 78 | 89 | — | 57 | 35 | 46 |
| CON | 24 | 30 | 32 | 51 | 57 | 57 | — | 73 | 89 |
| LP | 24 | 30 | 32 | 35 | 41 | 35 | 73 | — | 84 |
| NAT | 14 | 19 | 22 | 41 | 46 | 46 | 89 | 84 | — |

### Bills at turnout 5% (pass probability; president from the party-line field)

Sources: `houseVoteModelTurnoutL5.json` (houseRawMultiProbPass = STV double, houseListProbPass = party list double), `senateVoteModelTurnoutL5.json` (cond/irvRawMultiProbPass, presRawMultiCond/IRVSigns).

| Bill | Nation % | House STV | House list | Senate Cond | Senate IRV | Pres (Cond) | Pres (IRV) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Extend the 2017 tax cuts | 63 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Raise corporate income tax from 21% to 28% | 58 | 1.00 | 1.00 | 0.79 | 0.64 | SIGN | VETO |
| Allow rates on $400k+ earners to rise to 35% | 65 | 1.00 | 1.00 | 1.00 | 0.98 | SIGN | SIGN |
| Spend $150B/yr on infrastructure | 80 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Grant legal status to long-term undocumented immigrants | 59 | 1.00 | 1.00 | 0.84 | 0.67 | SIGN | VETO |
| Increase border patrols | 80 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Permanent status/pathway for Dreamers | 70 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Forgive up to $20k of student loan debt per person | 54 | 0.11 | 0.00 | 0.22 | 0.04 | SIGN | VETO |
| Deny asylum for illegal border crossings | 63 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Ban assault rifles | 60 | 1.00 | 1.00 | 0.88 | 0.73 | SIGN | VETO |
| Easier concealed-carry permits | 39 | 0.00 | 0.00 | 0.08 | 0.16 | VETO | SIGN |
| Require background checks on all gun sales | 93 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Increase police by 10% | 57 | 1.00 | 1.00 | 0.99 | 0.99 | VETO | SIGN |
| Decrease police by 10%, increase other funding | 27 | 0.00 | 0.00 | 0.00 | 0.00 | VETO | VETO |
| Increase spending on mental health & school safety | 86 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Prohibit restrictions on abortion access | 63 | 1.00 | 1.00 | 0.90 | 0.91 | SIGN | VETO |
| Prohibit abortion-inducing drugs by mail | 41 | 0.00 | 0.00 | 0.37 | 0.39 | SIGN | SIGN |
| Prohibit women traveling to another state for abortion | 18 | 0.00 | 0.00 | 0.00 | 0.00 | VETO | VETO |
| Federal recognition of same-sex & interracial marriages | 66 | 1.00 | 1.00 | 0.95 | 0.95 | SIGN | VETO |
| Ban TikTok unless China sells to a US company | 55 | 1.00 | 1.00 | 0.92 | 0.95 | VETO | SIGN |
| Renew post-9/11 surveillance programs | 34 | 0.00 | 0.00 | 0.12 | 0.01 | VETO | VETO |
| Prevent gender transition surgery for minors | 60 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Parental consent for name/pronoun changes at school | 63 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Age verification for adult web content | 79 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| School voucher subsidies | 56 | 1.00 | 1.00 | 0.94 | 0.95 | SIGN | SIGN |
| Give EPA power to regulate CO2 emissions | 62 | 1.00 | 1.00 | 0.95 | 0.79 | SIGN | VETO |
| Require 20% renewable electricity | 66 | 1.00 | 1.00 | 1.00 | 0.95 | SIGN | VETO |
| Strengthen Clean Air/Water Act enforcement (even if it costs jobs) | 55 | 0.97 | 0.76 | 0.48 | 0.20 | SIGN | VETO |
| Increase fossil fuel production in the U.S. | 57 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Halt new oil and gas leases on federal lands | 45 | 0.00 | 0.00 | 0.02 | 0.00 | SIGN | VETO |
| Prevent government from banning gas stoves | 67 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Relax local zoning laws to allow more apartments/condos | 50 | 0.24 | 0.18 | 0.36 | 0.27 | SIGN | VETO |
| Expand federal tax incentives for affordable housing | 72 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Require able-bodied Medicaid recipients under 64 to work | 53 | 1.00 | 1.00 | 0.87 | 0.86 | SIGN | SIGN |
| Repeal the Affordable Care Act | 38 | 0.00 | 0.00 | 0.08 | 0.17 | VETO | SIGN |
| Expand Medicaid (income <$25k individual / <$40k family) | 79 | 1.00 | 1.00 | 1.00 | 1.00 | SIGN | SIGN |
| Build a wall between the U.S. and Mexico | 54 | 1.00 | 1.00 | 1.00 | 1.00 | VETO | SIGN |

## Coalitions by domain

### Where parties stand, by domain (port of `domainPositions`)

0-100 between each domain's end labels (`viz/src/constants/domains.ts`): across the domain's items, the average share of a party's members taking the side at the 100 end. Item directions come from the data (sign of each item's loading on the first principal axis of party support).

| Domain | 0 end | 100 end | Parties, 0 to 100 |
| --- | --- | --- | --- |
| Taxes & Economy | Tax and spend more | Tax and spend less | PRG 3, DSA 4, LBR 13, OAO 20, CUP 32, STY 36, CON 60, LP 63, NAT 82 |
| Immigration | More permissive | More restrictive | DSA 1, PRG 18, LBR 19, OAO 44, STY 46, CUP 51, LP 58, CON 79, NAT 90 |
| Police & Guns | More gun limits, less policing | Fewer gun limits, more policing | DSA 2, PRG 10, LBR 13, OAO 33, CUP 33, STY 33, LP 46, CON 52, NAT 71 |
| Abortion | Protect access | Restrict access | DSA 1, PRG 3, LBR 5, CUP 19, OAO 30, LP 38, STY 39, CON 47, NAT 58 |
| Civil Liberties | Fewer restrictions | More restrictions | DSA 11, PRG 21, LBR 29, LP 45, CUP 46, STY 60, OAO 60, CON 70, NAT 77 |
| Environment & Climate | More climate rules | More fossil fuels | DSA 5, PRG 8, LBR 17, OAO 32, CUP 35, STY 42, LP 59, CON 75, NAT 95 |
| Healthcare & Housing | Larger public role | Smaller public role | DSA 10, PRG 11, LBR 18, OAO 23, STY 32, CUP 33, CON 51, LP 53, NAT 72 |
| Budget | More social spending | Less social spending, more law enforcement | DSA 3, PRG 10, LBR 21, OAO 26, STY 43, CUP 46, CON 58, LP 69, NAT 75 |

### Winning side and needed, by chamber

Which parties form the majority on each kind of issue, at the app defaults (House STV double magnitude, depth top7, turnout 5%; Senate condorcet delegations), with every party casting all its seats the way its majority leans (support > 50%). Port of `domainCoalitions` / `coalitionSegments` in `viz/src/components/legislation/voteBloc.ts`, over the 37 bills plus the 5 Budget items. Each cell: % of the domain's items on which the party is on the winning side (yes on a pass, no on a defeat), then in brackets % that pass only with its seats (without them the yes side falls to half the chamber or less). The grid always counts party-line votes, whatever the Vote Model toggle says.

### House: 873 seats, majority 437

| Party | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seats | 7 | 72 | 139 | 114 | 140 | 36 | 175 | 1 | 189 |

| Domain | Items | Pass | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Taxes & Economy | 5 | 4/5 | 60 | 60 (20) | 60 (20) | 80 (20) | 80 (40) | 80 | 80 (20) | 40 | 60 (20) |
| Immigration | 5 | 4/5 | 60 | 80 (20) | 80 (20) | 100 (20) | 100 (20) | 100 | 60 | 40 | 40 |
| Police & Guns | 6 | 4/6 | 67 | 67 (17) | 67 (17) | 100 (33) | 83 (17) | 100 | 67 (17) | 50 | 67 (17) |
| Abortion | 3 | 2/3 | 67 | 67 (33) | 67 (33) | 67 (33) | 100 (67) | 67 | 67 (33) | 33 | 67 (33) |
| Civil Liberties | 7 | 6/7 | 29 | 43 (14) | 43 (14) | 57 (29) | 86 (57) | 86 | 86 (57) | 71 | 86 (57) |
| Environment & Climate | 6 | 5/6 | 50 | 50 (50) | 67 (50) | 83 (50) | 83 (67) | 83 | 50 (17) | 33 | 50 (17) |
| Healthcare & Housing | 5 | 4/5 | 80 | 80 (20) | 80 (20) | 100 (20) | 100 (20) | 100 | 60 | 0 | 20 |
| Budget | 5 | 4/5 | 60 | 60 | 60 | 100 (20) | 80 | 80 | 100 (20) | 20 | 60 (20) |

| Domain | Most common winning side | Votes | Items | Items that fail |
| --- | --- | ---: | ---: | --- |
| Taxes & Economy | DSA PRG LBR CUP STY OAO CON NAT | yes | 1/5 | Forgive up to $20k of student loan debt per person |
| Immigration | PRG LBR CUP STY OAO CON LP NAT | yes | 1/5 | Build a wall between the U.S. and Mexico |
| Police & Guns | DSA PRG LBR CUP STY OAO CON LP NAT | yes | 2/6 | Easier concealed-carry permits; Decrease police by 10%, increase other funding |
| Abortion | DSA PRG LBR CUP STY OAO CON LP NAT | no | 1/3 | Prohibit women traveling to another state for abortion |
| Civil Liberties | STY OAO CON LP NAT | yes | 3/7 | Renew post-9/11 surveillance programs |
| Environment & Climate | DSA PRG LBR CUP STY OAO | yes | 3/6 | Halt new oil and gas leases on federal lands |
| Healthcare & Housing | DSA PRG LBR CUP STY OAO CON | yes | 2/5 | Repeal the Affordable Care Act |
| Budget | DSA PRG LBR CUP STY OAO CON | yes | 2/5 | Increase state spending on welfare |

### Senate: 102 seats, majority 52

| Party | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seats | 0 | 0 | 4 | 17 | 37 | 0 | 44 | 0 | 0 |

| Domain | Items | Pass | DSA | PRG | LBR | CUP | STY | OAO | CON | LP | NAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Taxes & Economy | 5 | 4/5 |  |  | 60 | 80 (20) | 80 (40) |  | 80 (20) |  |  |
| Immigration | 5 | 4/5 |  |  | 80 | 100 (20) | 100 (20) |  | 60 |  |  |
| Police & Guns | 6 | 4/6 |  |  | 67 | 100 (33) | 83 (17) |  | 67 (17) |  |  |
| Abortion | 3 | 2/3 |  |  | 67 | 67 (33) | 100 (67) |  | 67 (33) |  |  |
| Civil Liberties | 7 | 6/7 |  |  | 43 | 57 (29) | 86 (57) |  | 86 (57) |  |  |
| Environment & Climate | 6 | 5/6 |  |  | 67 | 83 (50) | 83 (67) |  | 50 (17) |  |  |
| Healthcare & Housing | 5 | 4/5 |  |  | 80 | 100 (20) | 100 (20) |  | 60 |  |  |
| Budget | 5 | 4/5 |  |  | 60 | 100 (20) | 80 |  | 100 (20) |  |  |

| Domain | Most common winning side | Votes | Items | Items that fail |
| --- | --- | ---: | ---: | --- |
| Taxes & Economy | LBR CUP STY CON | yes | 2/5 | Forgive up to $20k of student loan debt per person |
| Immigration | LBR CUP STY CON | yes | 2/5 | Build a wall between the U.S. and Mexico |
| Police & Guns | LBR CUP STY CON | yes | 2/6 | Easier concealed-carry permits; Decrease police by 10%, increase other funding |
| Abortion | LBR CUP STY CON | no | 1/3 | Prohibit women traveling to another state for abortion |
| Civil Liberties | STY CON | yes | 3/7 | Renew post-9/11 surveillance programs |
| Environment & Climate | LBR CUP STY | yes | 3/6 | Halt new oil and gas leases on federal lands |
| Healthcare & Housing | LBR CUP STY CON | yes | 2/5 | Repeal the Affordable Care Act |
| Budget | LBR CUP STY CON | yes | 3/5 | Increase state spending on welfare |

## Budget priorities

Source: `viz/src/data/budgetPriorities.json` (`pipeline/build_budget_priorities.py`), CES CC24_443_1..5: should the respondent's state legislature increase or decrease spending on each category. Each cell is the weighted % choosing slightly or greatly increase, against maintain or decrease. These are state spending preferences, not federal bills; they are not in the bill set the party order is computed from. Port of `viz/src/components/legislation/BudgetPriorities.tsx`.

### Level and share by category (% wanting more; level = mean of the 5, national 57)

| Party | Level | Welfare | Health care | Education | Law enforcement | Transportation & infrastructure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| OAO | 89 | 68 | 100 | 98 | 88 | 92 |
| PRG | 79 | 81 | 100 | 99 | 24 | 93 |
| DSA | 77 | 94 | 100 | 100 | 0 | 94 |
| LBR | 65 | 55 | 89 | 88 | 16 | 79 |
| CUP | 58 | 19 | 71 | 70 | 60 | 69 |
| CON | 55 | 15 | 57 | 59 | 83 | 63 |
| STY | 52 | 39 | 69 | 64 | 37 | 51 |
| NAT | 38 | 1 | 18 | 29 | 84 | 59 |
| LP | 15 | 11 | 18 | 17 | 11 | 20 |
| National | 57 | 33 | 64 | 65 | 55 | 66 |

### Mix: category minus the party's own level, in points

| Party | Welfare | Health care | Education | Law enforcement | Transportation & infrastructure |
| --- | ---: | ---: | ---: | ---: | ---: |
| OAO | -21 | +11 | +9 | -1 | +3 |
| PRG | +2 | +20 | +19 | -56 | +14 |
| DSA | +16 | +22 | +22 | -77 | +17 |
| LBR | -11 | +24 | +23 | -49 | +13 |
| CUP | -38 | +13 | +12 | +2 | +11 |
| CON | -41 | +2 | +3 | +27 | +8 |
| STY | -13 | +17 | +12 | -15 | -1 |
| NAT | -37 | -20 | -9 | +46 | +21 |
| LP | -5 | +3 | +2 | -4 | +5 |

### Chamber outcome at the defaults (free vote: P(pass), port of `passProbability`; whipped: pass/fail)

| Category | Nation % | House free | House whipped | House yes side | Senate free | Senate whipped | Senate yes side |
| --- | ---: | ---: | --- | --- | ---: | --- | --- |
| Welfare | 33 | 0.00 | fails | DSA PRG OAO LBR | 0.00 | fails | LBR |
| Health care | 64 | 1.00 | passes, pivotal STY | DSA OAO PRG LBR CUP STY CON | 1.00 | passes, pivotal STY | LBR CUP STY CON |
| Education | 65 | 1.00 | passes, pivotal STY | DSA PRG OAO LBR CUP STY CON | 1.00 | passes, pivotal STY | LBR CUP STY CON |
| Law enforcement | 55 | 1.00 | passes, pivotal CUP | OAO NAT CON CUP | 0.98 | passes, pivotal CUP | CON CUP |
| Transportation & infrastructure | 66 | 1.00 | passes, pivotal CON | DSA PRG OAO LBR CUP CON NAT STY | 0.98 | passes, pivotal CON | LBR CUP CON STY |

## Further analyses

Fusion + plurality (`analysis/fusion/fusion_plurality.py` with `analysis/fusion/coalitions.py` → `viz/src/data/fusionPlurality.json`, write-up `docs/analysis/fusion_plurality.md`; same ballots and 5% turnout weights as the general). Every party starts alone; the two lines whose factor-space shapes (weighted mean and covariance of their voters, recomputed as parties join) overlap most merge, until no two lines overlap by the floor setting (no majority target; the most votes wins). Voters vote their own party's line, which counts for the nominee it endorses (endorsement pull 100%). A party stays on its line when more than half its voters rank the line's nominee above the strongest rival line's nominee, and otherwise moves to that rival's line if it would pass there (nominees and that line's strongest rival recomputed), staying put if not. Each line nominates the member most acceptable to its own voters (best average ballot position, or best shape fit). By default coalitions form nationally and run in every Senate race (a toggle lets each state form its own); they form again in every resample. Defaults: national coalitions, overlap floor 21, fit nominee, rank vote for voters without a candidate, endorsement pull 100%. Coalitions are the seat-holding lines that clear 52 of 102, not fixed blocs.

| Measure | Value |
| --- | ---: |
| National lines at the defaults (nominee ← endorsers) | DSA; CON ← NAT; STY ← CUP, LBR, OAO, LP, PRG |
| National formation at the defaults | NAT + CON (33.5); LBR + PRG (31.2); STY + CUP (25.2); OAO + CUP,STY (31.3); LP + CUP,STY,OAO (25.7); PRG,LBR + CUP,STY,OAO,LP (23.8) |
| Electoral College at the defaults | STY 747, CON 228 |
| EC winner across resamples at the defaults | STY 100% |
| Senate seats at the defaults | STY 40, NAT 19, CON 17, LBR 15, CUP 11 |
| Lines clearing 52 at the defaults (each named by its nominee) | STY's line alone (66) |
| All 96 settings by Electoral College winner | CON 39.6%, NAT 37.5%, STY 18.8%, none 4.2% |
| All 96 settings by line holding a Senate majority alone (named by its nominee) | NAT 43.8%, CON 20.8%, STY 5.2%, none 30.2% |
| Races that did not settle | 0 of 4,992 |
| Senate seats, IRV on the same resamples | CON 48, LBR 24, STY 17, NAT 9, CUP 2, OAO 1, PRG 1 |
| Senate seats, ranked pairs on the same resamples | CON 44, STY 43, CUP 11, LBR 4 |
| Presidency, IRV / ranked pairs | CON / STY |

IRV vs Condorcet on real ballots (`analysis/australia/`, write-up `docs/analysis/irv_vs_condorcet_real_ballots.md`): contests where IRV and ranked pairs pick different winners.

| Ballots | Divergent / contests |
| --- | ---: |
| NSW Assembly + Alaska, as cast | 1 / 376 (cycles 0) |
| NSW Assembly + Alaska, truncated ballots completed | 4 / 376 (cycles 0) |
| AEC Senate, statewide party-level | 1 / 32 (cycles 0) |
| AEC Senate ballots by House division, raw | 1 / 602 (cycles 2) |
| AEC Senate ballots by House division, reweighted to House first preferences | 2 / 602 (cycles 0) |
