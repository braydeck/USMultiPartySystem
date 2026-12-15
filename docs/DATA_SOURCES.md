# Data Sources — Single Source of Truth

Before quoting any simulation number in a doc, post, or README, get it from the file
listed here (or run `python pipeline/print_canonical_numbers.py`). **Do not hand-read
`clusterProfiles.json` for seat counts** — that is the mistake that put wrong numbers in
every write-up.

The **viz data files (`viz/src/data/*.json`) are canonical** — they are what's published
and what the app displays. Treat them as ground truth for public-facing claims.

## House party sizes ("seats won", "largest party")

**Source:** `viz/src/data/houseDepthNational.json`, `["top7"]["double"]["5"]["national"]["stvSeats"]` (ballot depth 7, double magnitude, 5% turnout gap: the app defaults; built by `viz/scripts/prepare_data.py` from the depth-7 House runs).
This is the **party-line** (a.k.a. `rawMulti` / pure_multi) STV result, the House tab's default view. The old `houseSeats*.json` files (full-ranking counts) were retired 2026-12-15. `python pipeline/print_canonical_numbers.py` prints this table.

| Party | Seats | Seat % | Pop % |
|-------|------:|------:|------:|
| Nationalist | 185 | 21.2% | 18.0% |
| Conservative | 177 | 20.3% | 17.6% |
| Labor | 143 | 16.4% | 11.7% |
| Solidarity | 137 | 15.7% | 22.1% |
| Civic Union | 115 | 13.2% | 10.8% |
| Progressive | 72 | 8.2% | 6.1% |
| Order and Opportunity | 40 | 4.6% | 7.5% |
| DSA | 3 | 0.3% | 3.3% |
| Libertarian | 1 | 0.1% | 2.9% |

**Nationalist is the largest party (185).** Total = 873 with DC counted as a state (871 with DC's district dropped, the app default: Labor 142, Progressive 71). Pop % is `populationShareRange.json` `population.shares[code].point`. The crossover-field House result is `fdHouseSeats.json` (a different scenario, candidates shift on one axis).

### `clusterProfiles.json` carries no seat counts
`seatsHouse` (the full-ranking run, Solidarity 221) was removed 2026-12-15. Quote `houseDepthNational.json` for seats won.

Party codes join across files on `party` (the code), not `partyName`: cluster 8 is `DSA` in some files and `Democratic Socialists` in `clusterProfiles.json`.

*The `canonical` / `canonical_triple` directories are kept for their inputs:* the pure_multi
and factor_deviation runs read their `ballots_checkpoint.parquet` + `district_apportionment.csv`.
The outdated 850-seat `canonical/stv_seat_summary.csv` was deleted 2026-09-12, along with the
`transfer_matrix_10party.csv` that predated OAO — `transferMatrix.json` is now built from
`pure_multi/house/transfer_matrix_10party.csv`.

## Senate seats (51, four scenarios)

| Scenario | Source file |
|----------|-------------|
| Crossover × Condorcet | `viz/src/data/fdSenateCondorcet.json` |
| Crossover × IRV | `viz/src/data/fdSenateIRV.json` |
| Pure-partisan × Condorcet | `viz/src/data/pureMultiSenateCondorcet.json` |
| Pure-partisan × IRV | `viz/src/data/pureMultiSenateIRV.json` |

Each is an array of 51 records; `senatorParty` = winning party, `senatorCode` = winning
candidate variant, `stateAbbr`/`stateFips` = state. Party totals:

| Party | Cross-Cond | Cross-IRV | Pure-Cond | Pure-IRV |
|-------|:--:|:--:|:--:|:--:|
| LBR | 15 | 30 | 17 | 33 |
| STY | 29 | 12 | 30 | 6 |
| CON | 1 | 7 | 1 | 12 |
| LP | 5 | 2 | 2 | 0 |
| CUP | 1 | 0 | 1 | 0 |

These four files are the no-turnout-weighting (λ=0) runs. The app defaults to a 5% turnout gap
and reads `pureMultiSenate{Condorcet,IRV}TurnoutL5.json` instead, where the totals differ.

## Party policy %s and demographics

**Source:** `viz/src/data/clusterProfiles.json` → `variables[KEY]` per party.
- `variables[KEY].pct` = that party's support/share; `.overall` = national average; `.question` = label.
- `keyPositions` = the party's top differentiating positions (what the viz card shows).
- Factor scores `F1`–`F5` and `z_F*`/`pctile_F*` are stable; the per-policy `pct` values
  were **regenerated at least once**, so older write-ups drifted. Always re-pull.
- Solidarity (STY) has **below-average union membership** (4.4% current vs 5.8% national;
  9.1% former vs 16.0%). Despite the name, do **not** describe them as a union/labor party.

Variable-key quirks (EFA doc key vs data key, non-percentage items) are documented inline in
the viz; check `clusterProfiles.json` to confirm a key before mapping it.

## Quick check

```
python pipeline/print_canonical_numbers.py
```
Prints the House party-line totals, all four Senate scenarios, and the "do not use" list.
