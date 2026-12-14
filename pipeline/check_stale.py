#!/usr/bin/env python3
"""
check_stale.py
--------------
Find committed outputs that were built from inputs that have since changed.

This catches the failure mode that cost 73 of 74 house trees six weeks of drift: an input
changes, nothing re-runs, and the stale outputs keep serving the app. Nothing signals it —
the pipeline still runs clean, the app still builds, and the tests still pass.

  python3 pipeline/check_stale.py              # hash check, ~1s, no side effects
  python3 pipeline/check_stale.py --regenerate # rebuild everything and diff, ~4min
  The dissolve-a-party scenarios are checked against their own manifest and rebuilt separately.

HOW IT DECIDES
The fast check hashes the declared inputs and compares them to `.verified.json`, a stamp
written by the last successful --regenerate. An input whose hash differs from the stamp means
that group has not been rebuilt since the input changed.

Two designs that do NOT work, both tried on 2026-09-12:
  - mtimes: git does not preserve them, so any clone or checkout resets everything and the
    check goes blind.
  - commit dates: a regeneration that produces byte-identical output creates no commit, so a
    file that is perfectly current keeps its old date and reads as stale forever.
The stamp avoids both because it records what the inputs *were* at the last verification,
which is the actual question.

MAINTAINING IT
GROUPS maps an output glob to the inputs that feed it, verified against each script's own path
constants on 2026-09-12, with the hex cartograms added 2026-09-16. When a runner gains an
input, add it here or this check silently stops covering it. That is the one way this file
rots — and it did: the cartograms were outside GROUPS, so a change to how seats are cut left
all four committed maps stale while every group reported ok.
"""

import argparse
import collections
import hashlib
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
STAMP = BASE / "data" / "outputs" / ".verified.json"

PROCESSED = "data/processed/"
# party_codes.py derives the party set from the typology and the order from party_order.csv, so both travel with it
# Every count breaks ties through tiebreak.py and ranks parties through hybrid_ballots.py, so both
# ride with the survey inputs into each group.
SURVEY = [PROCESSED + "efa_factor_scores.csv", PROCESSED + "typology_cluster_assignments.csv",
          "pipeline/party_codes.py", PROCESSED + "party_order.csv", "pipeline/tiebreak.py",
          "pipeline/hybrid_ballots.py"]
# The drawn map: whole counties, ZIP-area pieces of split counties, and how respondents are placed.
GEO = [PROCESSED + "county_to_district.csv", PROCESSED + "county_split_zcta.csv",
       PROCESSED + "county_to_district_triple.csv", PROCESSED + "county_split_zcta_triple.csv",
       PROCESSED + "voter_county_fips.csv", "pipeline/district_assign.py",
       "pipeline/draw_geographic_districts.py"]
TURNOUT = [PROCESSED + "turnout_propensity.csv"]
CANON = ["data/outputs/canonical/district_apportionment.csv",
         "data/outputs/canonical/ballots_checkpoint.parquet",
         "data/outputs/canonical_triple/district_apportionment.csv",
         "data/outputs/canonical_triple/ballots_checkpoint.parquet"]
RUNNERS = ["pipeline/pure_only/run_pure_multi_house_stv.py",
           "pipeline/pure_only/turnout_weights.py"]

GROUPS = [
    ("house (party-line)", SURVEY + GEO + TURNOUT + CANON + RUNNERS),
    ("house (crossover)", SURVEY + GEO + TURNOUT + CANON + [
        "pipeline/run_fd_house_stv.py", "pipeline/generate_factor_deviation_ballots.py",
        "pipeline/generate_factor_deviation_candidates.py"]),
    ("house (reserve)", SURVEY + TURNOUT + RUNNERS + [
        PROCESSED + "county_to_district_reserve.csv",
        PROCESSED + "county_to_district_triple_reserve.csv",
        "data/outputs/canonical_reserve/district_apportionment.csv",
        "data/outputs/canonical_reserve/ballots_checkpoint.parquet",
        PROCESSED + "county_split_zcta_reserve.csv", PROCESSED + "county_split_zcta_triple_reserve.csv",
        PROCESSED + "voter_county_fips.csv", "pipeline/district_assign.py",
        "pipeline/run_reserve_stv.py", "pipeline/draw_geographic_districts.py",
        "pipeline/build_reserve_checkpoints.py"]),
    ("senate", SURVEY + TURNOUT + [
        "data/outputs/pure_multi/state_candidate_profiles.csv",
        "pipeline/pure_only/run_pure_multi_senate.py"]),
    ("primary", SURVEY + TURNOUT + [
        "data/outputs/pure_multi/presidential_ballots.csv",
        "data/outputs/pure_multi/state_pod_assignments.csv",
        "pipeline/pure_only/run_pure_multi_primary.py"]),
    ("presidential", SURVEY + TURNOUT + [
        "data/outputs/pure_multi/presidential_ballots.csv",
        "pipeline/pure_only/run_pure_multi_presidential.py"]),
    ("ballots", SURVEY + ["pipeline/pure_only/generate_pure_multi_ballots.py",
                          "pipeline/pure_only/generate_party_ballots.py"]),
    ("viz payloads", SURVEY + TURNOUT + [
        "viz/scripts/prepare_data.py", "pipeline/build_house_partylist.py",
        "pipeline/build_house_reserve.py", "pipeline/build_legislation_rank7.py",
        "pipeline/build_senate_rank7.py", "pipeline/build_house_mmp.py"]),
    ("budget priorities", SURVEY + [
        "pipeline/build_budget_priorities.py", "pipeline/candidate_vote_model.py",
        "data/outputs/profiles/cluster_stats.csv"]),
    # The hex maps sat outside this check until 2026-09-16, and a change to the seat
    # partition in build_hex_seat_cartogram.py left all four committed cartograms stale
    # while every group here still reported ok. They are geometry, not results, so
    # nothing downstream complains — which is exactly why they need covering.
    ("hex cartograms", [
        "pipeline/build_hex_seat_cartogram.py", "pipeline/hexmap_io.py",
        PROCESSED + "county_to_district.csv", PROCESSED + "county_to_district_triple.csv",
        PROCESSED + "county_to_district_reserve.csv",
        PROCESSED + "county_to_district_triple_reserve.csv",
        PROCESSED + "county_split_zcta.csv", PROCESSED + "county_split_zcta_triple.csv",
        PROCESSED + "county_split_zcta_reserve.csv", PROCESSED + "county_split_zcta_triple_reserve.csv",
        "viz/src/data/districtStvResults.json",
        "viz/src/data/districtStvResultsTriple.json",
        "data/outputs/canonical_reserve/district_apportionment.csv",
        "data/outputs/canonical_triple_reserve/district_apportionment.csv",
        "viz/public/data/houseReserve.json",
        "viz/src/constants/parties.ts"]),
    ("party factor ellipses", SURVEY + ["pipeline/build_party_factor_ellipses.py"]),
    ("representation by choice", SURVEY + TURNOUT + GEO + CANON + RUNNERS + [
        PROCESSED + "county_to_district_triple.csv",
        PROCESSED + "county_to_district_reserve.csv",
        PROCESSED + "county_to_district_triple_reserve.csv",
        "data/outputs/canonical_reserve/district_apportionment.csv",
        "data/outputs/canonical_reserve/ballots_checkpoint.parquet",
        "data/outputs/canonical_triple_reserve/district_apportionment.csv",
        "data/outputs/canonical_triple_reserve/ballots_checkpoint.parquet",
        "viz/public/data/housePartyList.json", "viz/public/data/houseReserve.json",
        "viz/public/data/houseMmp.json", "pipeline/build_house_rep_by_rank.py"]),
    ("mmp cartogram", [
        "pipeline/build_hex_mmp_cartogram.py", "pipeline/build_hex_seat_cartogram.py",
        "pipeline/hexmap_io.py", PROCESSED + "voter_county_fips.csv",
        "viz/public/data/houseMmp.json"]),
    ("cross-party affinity", SURVEY + ["pipeline/build_cross_party_affinity.py"]),
    # Analyses that read the payloads above and write their own (docs/analysis/*.md).
    ("house enpp", [
        "analysis/enpp/house_enpp.py", "scripts/sim_data.py",
        "viz/public/data/housePartyList.json", "viz/src/data/houseDepthNational.json"]),
    ("dc house seats", [
        "pipeline/build_dc_seats.py", "viz/public/data/housePartyList.json",
        "viz/public/data/houseMmp.json", "viz/public/data/houseReserve.json"] + [
        f"viz/src/data/fdDistrictStvResults{t}Turnout{'' if s == 0 else f'L{s}'}.json"
        for t in ("", "Triple") for s in (0, 5, 10, 15, 20, 25, 30)]),
    ("fusion plurality", SURVEY + TURNOUT + [
        "analysis/fusion/fusion_plurality.py", "analysis/fusion/coalitions.py", "scripts/sim_data.py",
        "data/processed/typology_cluster_assignments.csv",
        "data/outputs/pure_multi/presidential_ballots.csv",
        "data/outputs/pure_multi_turnout_l5_top7/senate/senate_stv_buckets.csv",
        "viz/src/data/partyFactorEllipses.json", "viz/public/data/generalDepth.json", "viz/src/data/uncertaintyTurnoutL5.json",
        "viz/src/data/pureMultiSenateIRVTurnoutL5.json",
        "viz/src/data/pureMultiSenateCondorcetTurnoutL5.json",
        "viz/src/data/houseStateMap.json", "viz/src/lib/senateDelegations.ts"]),
    # Writes viz/src/data/singleRaceMeta.json and viz/public/data/singleRaceVoters.json. The CES
    # .dta it reads for cdid119 is raw survey data, left unhashed like every other group's.
    ("single race", SURVEY + [
        "pipeline/build_single_race_data.py", "pipeline/factor_keys.py", "pipeline/stv_config.py",
        "data/outputs/factor_deviation/candidate_factor_centroids.csv"]),
    # Writes viz/public/data/houseMmpStrategic.json. It imports the sincere builder's counting
    # and asserts its share-0 run reproduces houseMmp.json, so both ride along as inputs.
    ("mmp strategic", SURVEY + TURNOUT + [
        "pipeline/build_house_mmp_strategic.py", "pipeline/build_house_mmp.py",
        "pipeline/run_house_canonical.py", "pipeline/stv_config.py",
        PROCESSED + "voter_county_fips.csv", "viz/public/data/houseMmp.json"]),
    # Writes viz/public/data/houseVoteModelDepth.json: the bill simulator's pass chances from the
    # STV seat counts of every depth x turnout tree, both maps, plus the crossover trees.
    ("house vote model depth", SURVEY + GEO + TURNOUT + CANON + RUNNERS + [
        "pipeline/build_house_votemodel_depth.py", "viz/scripts/prepare_data.py",
        "pipeline/run_fd_house_stv.py", "pipeline/generate_factor_deviation_ballots.py",
        "pipeline/generate_factor_deviation_candidates.py"]),
    # Writes viz/src/data/currentHouseBaseline.json and data/processed/current_house_2024_districts.csv
    # from the Clerk's 2024 returns; independent of the survey.
    ("current house baseline", [
        "pipeline/build_current_house_baseline.py", "data/raw/clerk_house_2024/statistics2024.pdf"]),
    # Writes analysis/house_rule_cards/wasted_votes.json, wasted_votes_bootstrap.csv and
    # wasted_votes_section.md (and splices section 12 into docs/analysis/house_rule_card_measures.md).
    # Recounts STV on the respondent ballots through the runner's own functions (so the runner,
    # district assignment and checkpoints ride along), reads the four n_candidates trees' district
    # results and the three House national payloads it checks itself against.
    ("wasted votes", SURVEY + GEO + TURNOUT + CANON + RUNNERS + [
        "data/outputs/canonical_reserve/district_apportionment.csv",
        "data/outputs/canonical_reserve/ballots_checkpoint.parquet",
        "data/outputs/canonical_triple_reserve/district_apportionment.csv",
        "data/outputs/canonical_triple_reserve/ballots_checkpoint.parquet",
        PROCESSED + "county_to_district_reserve.csv", PROCESSED + "county_to_district_triple_reserve.csv",
        "pipeline/stv_config.py", "analysis/house_rule_cards/wasted_votes.py"] + [
        f"data/outputs/{t}_turnout_l5_top7/house/{f}.csv"
        for t in ("pure_multi", "pure_multi_triple", "pure_multi_reserve", "pure_multi_triple_reserve")
        for f in ("stv_results_by_district", "stv_representation_by_district")] + [
        f"viz/src/data/{n}.json" for n in ("houseDepthNational", "houseMmpNational", "houseReserveNational")]),
    # Writes viz/src/data/houseRuleTable.json, analysis/house_rule_cards/measures.json and
    # docs/analysis/house_rule_card_measures.md. Reads the House payloads, the four n_candidates
    # trees (double, triple, and both reserve), and imports wasted_votes.py, which recounts STV on
    # the respondent ballots (so the runner, district assignment and checkpoints ride along) and
    # whose saved output files the measures script reads back.
    ("house rule cards", SURVEY + GEO + TURNOUT + CANON + RUNNERS + [
        "data/outputs/canonical_reserve/district_apportionment.csv",
        "data/outputs/canonical_reserve/ballots_checkpoint.parquet",
        "data/outputs/canonical_triple_reserve/district_apportionment.csv",
        "data/outputs/canonical_triple_reserve/ballots_checkpoint.parquet",
        PROCESSED + "county_to_district_reserve.csv", PROCESSED + "county_to_district_triple_reserve.csv",
        "pipeline/stv_config.py",
        "analysis/house_rule_cards/house_rule_card_measures.py", "analysis/house_rule_cards/wasted_votes.py",
        "analysis/house_rule_cards/wasted_votes.json", "analysis/house_rule_cards/wasted_votes_bootstrap.csv",
        "analysis/house_rule_cards/wasted_votes_section.md"] + [
        f"data/outputs/{t}_turnout_l5_top7/house/stv_results_by_district.csv"
        for t in ("pure_multi", "pure_multi_triple", "pure_multi_reserve", "pure_multi_triple_reserve")] + [
        f"viz/src/data/{n}.json" for n in (
            "houseDepthNational", "houseMmpNational", "houseReserveNational", "dcHouseSeats", "houseEnpp",
            "fptpDisproportionality", "uncertaintyTurnoutL5", "partyListSeatRange")] + [
        f"viz/public/data/{n}.json" for n in (
            "housePartyList", "houseMmp", "houseReserve", "houseRepByRank", "houseSeatRanges",
            "houseMmpStrategic")]),
    # Writes viz/src/data/senateFit.json and the CSVs beside the script. senateDelegations.ts holds
    # the split rule the script mirrors; the ellipse builder supplies FACTORS and the chi2 cutoff.
    ("senate fit", SURVEY + TURNOUT + [
        "analysis/senate_fit/senate_fit.py", "pipeline/pure_only/turnout_weights.py",
        "pipeline/build_party_factor_ellipses.py", "viz/src/lib/senateDelegations.ts",
        "viz/src/data/uncertaintyTurnoutL5.json", "viz/public/data/fusion/fusionL5.json",
        "viz/src/data/partyFactorEllipses.json"]),
]

# Full rebuild in dependency order. resync stage 3 covers the 74 house trees; the rest are the
# pieces it does not reach. prepare_data.py chains the two rank-7 rebuilds itself.
REGEN = [
    ("house trees (74)", ["python3", "pipeline/resync_district_map.py", "--run",
                          "--stage", "3", "--jobs", "3"]),
    ("reserve trees (70)", ["python3", "pipeline/run_reserve_stv.py"]),
    ("party list", ["python3", "pipeline/build_house_partylist.py"]),
    ("reserve payload", ["python3", "pipeline/build_house_reserve.py"]),
    ("viz payloads (+rank7)", ["python3", "viz/scripts/prepare_data.py"]),
    ("house vote model depth", ["python3", "pipeline/build_house_votemodel_depth.py"]),
    ("mmp payload", ["python3", "pipeline/build_house_mmp.py"]),
    ("mmp strategic", ["python3", "pipeline/build_house_mmp_strategic.py"]),
    ("budget priorities", ["python3", "pipeline/build_budget_priorities.py"]),
    ("representation by choice", ["python3", "pipeline/build_house_rep_by_rank.py"]),
    ("hex cartograms (4)", ["python3", "pipeline/build_hex_seat_cartogram.py"]),
    ("hex cartograms (4)", ["python3", "pipeline/build_hex_seat_cartogram.py", "--triple"]),
    ("hex cartograms (4)", ["python3", "pipeline/build_hex_seat_cartogram.py", "--reserve"]),
    ("hex cartograms (4)", ["python3", "pipeline/build_hex_seat_cartogram.py",
                            "--reserve", "--triple"]),
    ("party factor ellipses", ["python3", "pipeline/build_party_factor_ellipses.py"]),
    ("mmp cartogram (2)", ["python3", "pipeline/build_hex_mmp_cartogram.py"]),
    ("mmp cartogram (2)", ["python3", "pipeline/build_hex_mmp_cartogram.py", "--triple"]),
    ("cross-party affinity", ["python3", "pipeline/build_cross_party_affinity.py"]),
    ("house enpp", ["python3", "analysis/enpp/house_enpp.py"]),
    ("dc house seats", ["python3", "pipeline/build_dc_seats.py"]),
    ("fusion plurality", ["python3", "analysis/fusion/fusion_plurality.py"]),
    ("single race", ["python3", "pipeline/build_single_race_data.py"]),
    ("wasted votes", ["python3", "analysis/house_rule_cards/wasted_votes.py"]),
    ("house rule cards", ["python3", "analysis/house_rule_cards/house_rule_card_measures.py"]),
    ("senate fit", ["python3", "analysis/senate_fit/senate_fit.py"]),
    ("current house baseline", ["python3", "-I", "pipeline/build_current_house_baseline.py"]),
]


def digest(rel: str) -> str | None:
    p = BASE / rel
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def all_inputs() -> list:
    seen, out = set(), []
    for _, ins in GROUPS:
        for i in ins:
            if i not in seen:
                seen.add(i); out.append(i)
    return out


def check() -> int:
    if not STAMP.exists():
        print(f"  No stamp at {STAMP.relative_to(BASE)}.")
        print("  Run --regenerate once to record the verified state.")
        return 1
    stamp = json.loads(STAMP.read_text())
    now = {i: digest(i) for i in all_inputs()}
    stale = 0
    for name, ins in GROUPS:
        changed = [i for i in ins if now.get(i) != stamp["inputs"].get(i)]
        if changed:
            stale += 1
            print(f"  {name:22s} STALE — {len(changed)} input(s) changed since verification:")
            for c in changed[:4]:
                was = "absent" if stamp["inputs"].get(c) is None else "changed"
                print(f"      {c}  ({was})")
            if len(changed) > 4:
                print(f"      … and {len(changed) - 4} more")
        else:
            print(f"  {name:22s} ok")
    stale += check_dissolve()
    print(f"\n  verified {stamp['verified_at']} at commit {stamp['commit']}")
    return stale


DISSOLVE_MANIFEST = BASE / "data" / "dissolve_store" / "manifest.json"


def check_dissolve() -> int:
    """The dissolve scenarios carry their own stamp (a six-hour build, outside --regenerate):
    manifest.json records the hash of every input and script they were built from."""
    if not DISSOLVE_MANIFEST.exists():
        print(f"  {'dissolve scenarios':22s} not built (pipeline/build_dissolve_scenarios.py --run)")
        return 0
    m = json.loads(DISSOLVE_MANIFEST.read_text())
    changed = [i for i, h in m["inputs"].items() if digest(i) != h]
    if changed or m["built"] < m["combinations"]:
        print(f"  {'dissolve scenarios':22s} STALE — {m['built']} of {m['combinations']} built"
              + (f", {len(changed)} input(s) changed:" if changed else ""))
        for c in changed[:4]:
            print(f"      {c}")
        print(f"      rebuild: python3 pipeline/build_dissolve_scenarios.py --run{' --force' if changed else ''} --procs 6"
              + (" (~9 h)" if changed else " (resumes; finished combinations are kept)"))
        return 1
    print(f"  {'dissolve scenarios':22s} ok ({m['built']} combinations)")
    return 0


def regenerate() -> int:
    for label, cmd in REGEN:
        print(f"  running {label} …", flush=True)
        r = subprocess.run(cmd, cwd=BASE, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"  FAILED: {' '.join(cmd)}\n{(r.stderr or r.stdout)[-1200:]}")
            return 1
    # The hex maps live outside data/outputs, so they have to be named here too or a
    # cartogram rebuilt into a different shape shows up as clean.
    dirty = [c for c in subprocess.run(
        ["git", "status", "--porcelain", "data/outputs", "viz/src/data", "viz/public/data",
         "viz/public/hexmap", "data/processed"],
        cwd=BASE, capture_output=True, text=True).stdout.splitlines() if c[:2] != "??"]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=BASE,
                            capture_output=True, text=True).stdout.strip()
    STAMP.write_text(json.dumps({
        "verified_at": subprocess.run(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"],
                                      capture_output=True, text=True).stdout.strip(),
        "commit": commit,
        "note": "Written by pipeline/check_stale.py --regenerate. Records the inputs as they "
                "stood when every committed output last reproduced. Commit this with the "
                "regenerated outputs.",
        "inputs": {i: digest(i) for i in all_inputs()},
    }, indent=2, sort_keys=True) + "\n")
    if not dirty:
        print("\n  clean — every committed output reproduces from current code")
        print(f"  stamp written to {STAMP.relative_to(BASE)}")
        return 0
    by_tree = collections.Counter(
        c[3:].split("/")[2] if c[3:].startswith("data/outputs/") else "viz payloads"
        for c in dirty)
    print(f"\n  STALE — {len(dirty)} committed files differ from a fresh run:")
    for tree, n in by_tree.most_common(12):
        print(f"    {tree:52s} {n}")
    print("\n  The regenerated files are the correct ones. Review, then commit them together")
    print(f"  with {STAMP.relative_to(BASE)}.")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--regenerate", action="store_true",
                    help="rebuild every output group, diff, and rewrite the stamp")
    a = ap.parse_args()
    if a.regenerate:
        print("Rebuilding every output group (~3 min). Files are rewritten in place.\n")
        return regenerate()
    print("Comparing declared inputs against the last verified stamp.\n")
    n = check()
    print(f"  {n} group(s) stale." if n else "  all groups current.")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
