#!/usr/bin/env python3
"""
IRV vs Condorcet measures for every ranked-choice contest in Alaska's cast vote records: the 2022
special general (U.S. House), the 2022 general and the 2024 general (U.S. President, U.S. Senate,
U.S. House, Governor, every state Senate and House district on the ballot).

Data: Alaska Division of Elections Dominion CVR exports, unpacked by pipeline/rcv/download_cvrs.sh
into data/raw/rcv/AK_* (gitignored). The download URL for each export is read from that script.

Ballots follow Alaska's tabulation rules as implemented in pipeline/rcv/process_dominion_cvr.py
(`_read_rankings`): an overvote exhausts the ballot at that rank, two consecutive skipped ranks
exhaust it, and a repeat ranking of the same candidate is ignored. Adjudicated sessions use the
Modified record over the Original; ambiguous marks are dropped. Contest occurrences the export flags
InvalidContest (2024 only) are dropped, as the Division's own tabulation does; without this the 2024
counts run 1-2% above the official RCV reports. Write-ins stay as one candidate.
A contest with a single named candidate (plus the write-in line) is skipped and listed in meta.

Each contest yields an as-cast record and a completed record (truncated ballots finished by
`complete_by_resampling`, generator seeded [42, year, contest id]), both via `contest_record`.

Usage:
    python3 analysis/australia/alaska_cvr.py data/raw/rcv/AK_2022_special \
        data/raw/rcv/AK_2022_general data/raw/rcv/AK_2024_general
Output: data/outputs/irv_condorcet/alaska.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "pipeline" / "rcv"))
from rcv_measures import SEED, aggregate, complete_by_resampling, contest_record, irv, rank_matrix  # noqa: E402
from process_dominion_cvr import _read_rankings  # noqa: E402
from candidates import display_name  # noqa: E402

OUT = REPO / "data" / "outputs" / "irv_condorcet" / "alaska.json"
DOWNLOAD_SCRIPT = REPO / "pipeline" / "rcv" / "download_cvrs.sh"


def source_urls() -> dict[str, str]:
    """Export directory name → download URL, as recorded in download_cvrs.sh."""
    text = DOWNLOAD_SCRIPT.read_text()
    return dict(re.findall(r'^fetch\s+(\S+)\s+"([^"]+)"', text, flags=re.M))


def election_label(cvr_dir: Path) -> tuple[str, int]:
    ev = json.loads((cvr_dir / "ElectionEventManifest.json").read_text())["List"][0]
    year = int(ev["ElectionDate"][:4])
    kind = "special" if "special" in ev["Description"].lower() else "general"
    return f"{year} {kind}", year


def office_of(desc: str) -> str:
    d = desc.lower()
    for key, office in (("president", "President"), ("u.s. senator", "US Senate"),
                        ("u.s. representative", "US House"), ("governor", "Governor"),
                        ("senate district", "State Senate"), ("house district", "State House")):
        if key in d:
            return office
    return "Other"


def read_export(cvr_dir: Path):
    """One pass over every CvrExport*.json, collecting rankings for all ranked contests."""
    contests = {c["Id"]: c for c in json.loads((cvr_dir / "ContestManifest.json").read_text())["List"]
                if (c.get("NumOfRanks") or 0) > 1}
    cands: dict[int, list[dict]] = defaultdict(list)
    for c in json.loads((cvr_dir / "CandidateManifest.json").read_text())["List"]:
        if c["ContestId"] in contests:
            cands[c["ContestId"]].append(c)
    cand_name = {c["Id"]: c["Description"] for lst in cands.values() for c in lst}
    max_rank = {cid: c["NumOfRanks"] for cid, c in contests.items()}
    # 2024 exports flag contests a voter was not eligible to vote (e.g. a question ballot cast for the
    # wrong district) as InvalidContest; the Division's tabulation drops them. Older exports lack the flag.
    invalid = next((o["Id"] for o in json.loads((cvr_dir / "OutstackConditionManifest.json").read_text())["List"]
                    if o["Description"] == "InvalidContest"), None)

    ballots: dict[int, Counter] = defaultdict(Counter)
    n_cards: Counter = Counter()
    n_invalid: Counter = Counter()
    for path in sorted(cvr_dir.glob("CvrExport*.json")):
        for session in json.loads(path.read_text())["Sessions"]:
            record = session.get("Modified") or session["Original"]
            for card in record.get("Cards", []):
                for contest in card.get("Contests", []):
                    cid = contest["Id"]
                    if cid not in contests:
                        continue
                    if invalid is not None and invalid in contest.get("OutstackConditionIds", ()):
                        n_invalid[cid] += 1
                        continue
                    n_cards[cid] += 1
                    by_rank: dict[int, list[str]] = {}
                    for mark in contest.get("Marks", []):
                        if mark.get("IsAmbiguous"):
                            continue
                        name = cand_name.get(mark["CandidateId"])
                        if name is not None:
                            by_rank.setdefault(mark["Rank"], []).append(name)
                    ballots[cid][_read_rankings(by_rank, max_rank[cid])] += 1
    return contests, cands, ballots, n_cards, n_invalid


def contest_records(cvr_dir: Path, url: str | None):
    election, year = election_label(cvr_dir)
    contests, cands, ballots, n_cards, n_invalid = read_export(cvr_dir)
    records, skipped = [], []
    for cid in sorted(contests):
        desc = contests[cid]["Description"].strip()
        raw = [c["Description"] for c in cands[cid]]
        named = [c["Description"] for c in cands[cid] if c.get("Type") != "WriteIn"]
        if len(named) < 2:
            skipped.append({"election": election, "contest": desc, "candidates": [display_name(n) for n in named]})
            continue
        index = {n: i for i, n in enumerate(raw)}
        names = [display_name(n) for n in raw]
        keys, counts = aggregate([tuple(index[c] for c in b) for b in ballots[cid]], list(ballots[cid].values()))
        rank = rank_matrix(keys, len(raw))
        extra = {"contestId": cid, "office": office_of(desc), "numRanks": contests[cid]["NumOfRanks"],
                 "nCardsWithContest": int(n_cards[cid]), "nInvalidContestDropped": int(n_invalid[cid]),
                 "source": url}

        def final_tally(r, c):
            _, rounds = irv(r, c)
            return {names[k]: v for k, v in sorted(rounds[-1]["tally"].items(), key=lambda kv: -kv[1])}

        records.append(contest_record("AK", election, desc, names, rank, counts, version="as_cast",
                                      irvFinalTally=final_tally(rank, counts), **extra))
        rng = np.random.default_rng([SEED, year, cid])
        crank, ccount, n_done, n_none = complete_by_resampling(rank, counts, rng)
        records.append(contest_record("AK", election, desc, names, crank, ccount, version="completed",
                                      irvFinalTally=final_tally(crank, ccount),
                                      nCompleted=n_done, nWithoutDonor=n_none, **extra))
    return election, records, skipped


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cvr_dirs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    urls = source_urls()
    sources, all_records, all_skipped = [], [], []
    for d in args.cvr_dirs:
        t0 = time.time()
        d = d.resolve()
        url = urls.get(d.name)
        election, records, skipped = contest_records(d, url)
        retrieved = dt.date.fromtimestamp((d / "ContestManifest.json").stat().st_mtime).isoformat()
        sources.append({"election": election, "export": d.name, "url": url, "retrieved": retrieved})
        all_records += records
        all_skipped += skipped
        n_div = sum(r["divergent"] for r in records if r["version"] == "as_cast")
        print(f"{election}: {len(records) // 2} contests, {len(skipped)} uncontested skipped, "
              f"{n_div} divergent as cast ({time.time() - t0:.0f}s)")

    meta = {
        "sources": sources,
        "retrieved": sorted({s["retrieved"] for s in sources}),
        "notes": [
            "Alaska Division of Elections Dominion CVR exports; download URLs from pipeline/rcv/download_cvrs.sh.",
            "Rankings read with Alaska's rules (pipeline/rcv/process_dominion_cvr.py _read_rankings): an overvote "
            "exhausts the ballot, two consecutive skipped ranks exhaust it, repeat rankings of a candidate are ignored. "
            "Modified session records supersede Original; ambiguous marks are dropped.",
            "Contest occurrences flagged InvalidContest (outstack condition, present in the 2024 export only) are "
            "dropped, matching the Division's RCV detailed reports. pipeline/rcv/process_dominion_cvr.py does not "
            "drop them, so data/outputs/rcv/AK_2024_*.json count these ballots.",
            "Write-ins stay as a single 'Write-in' candidate. Contests with one named candidate are skipped "
            "(skippedUncontested) even though the write-in line makes the ballot technically two-way.",
            "IRV here eliminates one candidate per round with ties broken by earlier rounds then candidate order "
            "(rcv_measures.irv); irvFinalTally is that count's last round.",
            "completed: truncated ballots finished by complete_by_resampling, numpy generator seeded "
            "[42, year, contestId].",
            "Candidate names: statewide candidates use pipeline/rcv/candidates.py display names; legislative "
            "candidates keep the CVR's 'Last, First' form.",
        ],
        "skippedUncontested": all_skipped,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"meta": meta, "contests": all_records}, indent=1))
    print(f"→ {args.out.relative_to(REPO) if args.out.is_relative_to(REPO) else args.out}")


if __name__ == "__main__":
    main()
