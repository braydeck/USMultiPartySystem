#!/usr/bin/env python3
"""Print the canonical, published simulation numbers straight from the viz data files.

WHY THIS EXISTS
---------------
Write-ups kept drifting from the simulation because authors hand-transcribed numbers
from the wrong file. The most common mistake was `clusterProfiles.json` -> `seatsHouse` (since
removed; once a cluster *population baseline*, where SD=166 looked "largest") instead of the actual STV
election result the viz displays (`houseDepthNational.json` at the app defaults, where NAT=185 is the largest party).

The viz's data files are the single source of truth for anything public-facing. Run this
script and copy numbers from its output instead of reading the JSON by hand.

    python pipeline/print_canonical_numbers.py

See docs/DATA_SOURCES.md for the full map of which file backs which claim.
"""
import json
from collections import Counter
from pathlib import Path

VIZ_DATA = Path(__file__).resolve().parent.parent / "viz" / "src" / "data"


def load(name):
    return json.loads((VIZ_DATA / name).read_text())


def house_party_line():
    nat = load("houseDepthNational.json")["top7"]["double"]["5"]["national"]
    seats = nat["stvSeats"]
    pop = load("populationShareRange.json")["population"]["shares"]
    names = {r["party"]: r["partyName"] for r in load("clusterProfiles.json")}
    dc = load("dcHouseSeats.json")["stv"]["top7"]["double"]["5"]["seats"]
    total = sum(seats.values())
    rows = sorted(seats.items(), key=lambda kv: -kv[1])
    print("HOUSE — STV, party-line / pure_multi (the viz default House view: top7, double, 5% turnout gap)")
    print("  source: viz/src/data/houseDepthNational.json  top7 > double > 5 > national > stvSeats")
    print(f"  {'Party':8s} {'Seats':>5s} {'Seat%':>6s} {'Pop%':>6s}   (DC-dropped seats)")
    for code, n in rows:
        dropped = n - dc.get(code, 0)
        print(f"  {code:8s} {n:5d} {100 * n / total:6.1f} {pop[code]['point']:6.1f}   ({dropped})")
    dc_total = sum(dc.values())
    print(f"  TOTAL {total} seats with DC counted as a state; {total - dc_total} with DC's district dropped (the app default). "
          f"Largest = {rows[0][0]} ({rows[0][1]}).")
    print()


def senate():
    files = [
        ("Crossover x Condorcet", "fdSenateCondorcet.json"),
        ("Crossover x IRV", "fdSenateIRV.json"),
        ("Pure-partisan x Condorcet", "pureMultiSenateCondorcet.json"),
        ("Pure-partisan x IRV", "pureMultiSenateIRV.json"),
    ]
    print("SENATE — 51 seats, four scenarios (party totals)")
    for label, fname in files:
        c = Counter(r["senatorParty"] for r in load(fname))
        totals = "  ".join(f"{k}={v}" for k, v in c.most_common())
        print(f"  {label:28s} ({fname}): {totals}")
    print()


def caveats():
    print("FIELD NOTES for 'seats won':")
    print("  - clusterProfiles.json carries no seat counts (seatsHouse was removed 2026-12-15); use houseDepthNational.json.")
    print("    (The canonical* DIRS are kept on purpose: pure_multi/factor_deviation read their")
    print("     ballots_checkpoint + district_apportionment, and the viz transfer matrix sources from them.")
    print("     Their outdated seat summaries were deleted 2026-09-12.)")
    print()
    print("PARTY POLICY %s and demographics: read live from viz/src/data/clusterProfiles.json")
    print("  (variables[*].pct per party; variables[*].overall = national average). These were")
    print("  regenerated at least once, so older write-ups are stale. Re-pull before quoting.")


if __name__ == "__main__":
    house_party_line()
    senate()
    caveats()
