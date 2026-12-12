"""Today's House wasted-vote baseline, 2024 general election, from official returns.

Source: Office of the Clerk, U.S. House of Representatives, "Statistics of the Presidential and
Congressional Election of November 5, 2024" (published 2025-03-10, PDF modified 2025-03-19),
https://clerk.house.gov/member_info/electionInfo/2024/statistics2024.pdf, downloaded 2026-12-10
to data/raw/clerk_house_2024/statistics2024.pdf (sha256 in that folder's README). Compiled by the
Clerk from each state's certified returns.
Scope: 435 voting-member districts, 50 states; the DC delegate and the territories are excluded.
Text is extracted with poppler's `pdftotext -layout`.

The MIT Election Data and Science Lab file (Harvard Dataverse doi:10.7910/DVN/IG0UN2) was the first
choice; its download requires a guestbook with name, email, institution and position, so this
script reads the Clerk's compilation of the same certified returns instead.

Writes viz/src/data/currentHouseBaseline.json and data/processed/current_house_2024_districts.csv.

Definitions (shares of all votes cast for House candidates in districts with reported votes):
  lostShare    votes for candidates who did not win their district (named losers plus write-in and
               scattering votes); these voters elected no one.
  surplusShare each winner's votes above 50% of the district's candidate votes (the one-seat Droop
               quota V/2; plurality winners under 50% contribute 0).
  wastedShare  lostShare + surplusShare.
A candidate on several fusion lines (New York, Connecticut) is one candidate: line votes are summed.
Blank, void, over/under votes and Maine's continuing/exhausted ballot rows are not votes for a
candidate and are excluded from numerator and denominator.
Maine 2 is reported by the Clerk at the final ranked-choice round and Alaska at the first round;
both are used as reported (the leader in each won).

Run: python3 -I pipeline/build_current_house_baseline.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "data/raw/clerk_house_2024/statistics2024.pdf"
OUT_JSON = ROOT / "viz/src/data/currentHouseBaseline.json"
OUT_CSV = ROOT / "data/processed/current_house_2024_districts.csv"
PDF_SHA256 = "d4ba800fc17135b616ae556c92861080ab962d95916ace34b546c5aac824aec4"
SOURCE_URL = "https://clerk.house.gov/member_info/electionInfo/2024/statistics2024.pdf"

# 2020 apportionment, 435 seats.
SEATS = {
    "ALABAMA": 7, "ALASKA": 1, "ARIZONA": 9, "ARKANSAS": 4, "CALIFORNIA": 52, "COLORADO": 8,
    "CONNECTICUT": 5, "DELAWARE": 1, "FLORIDA": 28, "GEORGIA": 14, "HAWAII": 2, "IDAHO": 2,
    "ILLINOIS": 17, "INDIANA": 9, "IOWA": 4, "KANSAS": 4, "KENTUCKY": 6, "LOUISIANA": 6,
    "MAINE": 2, "MARYLAND": 8, "MASSACHUSETTS": 9, "MICHIGAN": 13, "MINNESOTA": 8,
    "MISSISSIPPI": 4, "MISSOURI": 8, "MONTANA": 2, "NEBRASKA": 3, "NEVADA": 4,
    "NEW HAMPSHIRE": 2, "NEW JERSEY": 12, "NEW MEXICO": 3, "NEW YORK": 26, "NORTH CAROLINA": 14,
    "NORTH DAKOTA": 1, "OHIO": 15, "OKLAHOMA": 5, "OREGON": 6, "PENNSYLVANIA": 17,
    "RHODE ISLAND": 2, "SOUTH CAROLINA": 7, "SOUTH DAKOTA": 1, "TENNESSEE": 9, "TEXAS": 38,
    "UTAH": 4, "VERMONT": 1, "VIRGINIA": 11, "WASHINGTON": 10, "WEST VIRGINIA": 2,
    "WISCONSIN": 8, "WYOMING": 1,
}
TERRITORIES = {"AMERICAN SAMOA", "DISTRICT OF COLUMBIA", "GUAM", "NORTHERN MARIANA ISLANDS",
               "PUERTO RICO", "VIRGIN ISLANDS"}

# Rows that are not a vote for any candidate.
NOT_A_VOTE = {"Blank", "Blanks", "Blank Votes", "Void", "Over Votes", "Under Votes", "Overvotes",
              "Undervotes", "Continuing Ballots", "Exhausted Ballots"}
# Rows that are votes for unnamed write-in candidates; none of them won a seat.
WRITE_IN = {"Write-in", "Write-ins", "Other Write-ins", "Scattering", "Write-in (Scattering)",
            "Others", "All Others", "Miscellaneous"}

# Fusion-line labels that never head a named candidate's own row, so the party set misses them.
FUSION_ONLY = {"Common Sense Suffolk"}

NUM = r"([\d,]+|\(1\))"
DISTRICT_RE = re.compile(r"^(\d+)\.\s+(.+?)\s*\.{2,}\s*" + NUM + r"$")
ROW_RE = re.compile(r"^(.+?)\s*\.{2,}\s*" + NUM + r"$")
RECAP_RE = re.compile(r"^(\d+)(?:st|d|nd|rd|th) district\b(.*)$")


def extract_text() -> list[str]:
    digest = hashlib.sha256(PDF.read_bytes()).hexdigest()
    if digest != PDF_SHA256:
        sys.exit(f"{PDF} sha256 {digest} does not match the recorded {PDF_SHA256}")
    exe = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
    out = subprocess.run([exe, "-layout", str(PDF), "-"], capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def heading_state(s: str) -> str | None:
    base = s.replace("—Continued", "").strip()
    if base in SEATS or base in TERRITORIES:
        return base
    return None


def parse(lines: list[str]):
    """Return {(state, district): [row dicts]} for every House race, plus the Clerk's recap totals."""
    races: dict[tuple[str, int], list[dict]] = defaultdict(list)
    recap: dict[tuple[str, int], int] = {}
    unparsed: list[str] = []
    state = section = None
    district = None
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        st = heading_state(s)
        if st:
            state = st
            continue
        if s.startswith("FOR "):
            section = "rep" if s.startswith("FOR UNITED STATES REPRESENTATIVE") else "other"
            continue
        if s.startswith("Recapitulation of Votes Cast in"):
            section = "recap"
            continue
        if state not in SEATS:
            continue
        if section == "recap":
            m = RECAP_RE.match(s)
            if m:
                nums = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", m.group(2))]
                # The row's total is its largest number; a trailing page number is small.
                if nums:
                    recap[(state, int(m.group(1)))] = max(nums)
            elif s.startswith("At large") or s.startswith("At Large"):
                nums = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", s)]
                if nums:
                    recap[(state, 1)] = max(nums)
            continue
        if section != "rep":
            continue
        if s == "AT LARGE":
            district = 0
            continue
        m = DISTRICT_RE.match(s)
        if m:
            district = int(m.group(1))
            label, votes = m.group(2), m.group(3)
        else:
            m = ROW_RE.match(s)
            if not m:
                if not re.fullmatch(r"\(?\d+\)?|(\(1\)\s*)+", s):
                    unparsed.append(f"{state}: {s}")
                continue
            label, votes = m.group(1), m.group(2)
        if district is None:
            unparsed.append(f"{state} (no district): {s}")
            continue
        key = (state, 1 if (SEATS[state] == 1 and district in (0, 1)) else district)
        races[key].append({"label": label.strip(), "votes": None if votes == "(1)" else int(votes.replace(",", ""))})
    return races, recap, unparsed


def clerk_state_totals(lines: list[str]) -> dict[str, int]:
    """Total column of the Clerk's national recapitulation for Representatives, by state."""
    out, on = {}, False
    for raw in lines:
        s = raw.strip()
        if s.startswith("Recapitulation of Votes Cast for United States Representatives"):
            on = True
            continue
        if on:
            name = re.match(r"^([A-Z][A-Za-z ]+?)\s*\.{2,}", s)
            if s.startswith("Total"):
                break
            if name and name.group(1).upper() in SEATS:
                nums = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", s[name.end():])]
                out[name.group(1).upper()] = max(nums)
    return out


def build():
    lines = extract_text()
    races, recap, unparsed = parse(lines)
    if unparsed:
        print("Unparsed lines in House sections:", *unparsed[:40], sep="\n  ")

    # Party labels: the last comma segment of every named-candidate row.
    parties = {r["label"].rsplit(",", 1)[1].strip() for rows in races.values() for r in rows if "," in r["label"]} | FUSION_ONLY

    districts, fusion_lines, labels_seen = [], [], Counter()
    for (state, d), rows in sorted(races.items()):
        cands: dict[str, dict] = {}
        order: list[str] = []
        writein = notvote = 0
        last = None
        unreported = False
        for r in rows:
            lab, v = r["label"], r["votes"]
            if v is None:
                unreported = True
            segs = [x.strip() for x in lab.split(",")]
            if lab in NOT_A_VOTE:
                labels_seen[("not a vote", lab)] += 1
                notvote += v or 0
            elif lab in WRITE_IN:
                labels_seen[("write-in", lab)] += 1
                writein += v or 0
            elif all(x in parties for x in segs):
                # A row with no person's name: an extra fusion line for the candidate above it.
                if last is None:
                    raise ValueError(f"{state}-{d}: party-only row with no candidate above: {lab}")
                fusion_lines.append(f"{state}-{d}: {lab} {v:,} -> {last}")
                cands[last]["votes"] += v or 0
                cands[last]["lines"].append(lab)
            elif "," not in lab:
                raise ValueError(f"{state}-{d}: unclassified row label {lab!r}")
            else:
                i = next((k for k in range(1, len(segs)) if segs[k] in parties), len(segs) - 1)
                name, party = ", ".join(segs[:i]), ", ".join(segs[i:])
                if name not in cands:
                    cands[name] = {"party": party, "votes": 0, "lines": []}
                    order.append(name)
                cands[name]["votes"] += v or 0
                cands[name]["lines"].append(party)
                last = name
        ranked = sorted(order, key=lambda n: -cands[n]["votes"])
        winner = ranked[0]
        if len(ranked) > 1 and cands[ranked[1]]["votes"] == cands[winner]["votes"] and not unreported:
            raise ValueError(f"{state}-{d}: tie at the top")
        cand_total = sum(c["votes"] for c in cands.values()) + writein
        w = cands[winner]["votes"]
        districts.append({
            "state": state.title(), "district": d, "unreported": unreported,
            "namedCandidates": len(order), "winner": winner,
            "winnerParty": cands[winner]["party"], "winnerVotes": w,
            "runnerUpVotes": cands[ranked[1]]["votes"] if len(ranked) > 1 else 0,
            "writeInVotes": writein, "candidateVotes": cand_total, "notAVoteRows": notvote,
            "allRows": cand_total + notvote, "clerkRecapTotal": recap.get((state, d)),
            "lost": cand_total - w,
            "surplus": max(0.0, w - cand_total / 2),
        })

    # --- Validation ---------------------------------------------------------------------------
    per_state = Counter(x["state"].upper() for x in districts)
    bad = {s: (per_state.get(s, 0), n) for s, n in SEATS.items() if per_state.get(s, 0) != n}
    assert not bad, f"district counts off (parsed, expected): {bad}"
    assert len(districts) == 435

    def side(p: str) -> str:
        return "D" if "Democrat" in p else "R" if "Republican" in p else p
    seats_by_side = Counter(side(x["winnerParty"]) for x in districts)
    assert seats_by_side == Counter({"R": 220, "D": 215}), seats_by_side  # Clerk: 119th Congress at election

    recap_mismatch = [x for x in districts if not x["unreported"] and x["clerkRecapTotal"] is not None
                      and x["clerkRecapTotal"] not in (x["allRows"], x["candidateVotes"])]
    state_tot = clerk_state_totals(lines)
    rows_by_state = Counter()
    for x in districts:
        rows_by_state[x["state"].upper()] += x["allRows"]
    state_mismatch = {s: (rows_by_state[s], state_tot.get(s)) for s in SEATS if rows_by_state[s] != state_tot.get(s)}
    recap_missing = [x for x in districts if not x["unreported"] and x["clerkRecapTotal"] is None]

    # --- Figures ------------------------------------------------------------------------------
    rep = [x for x in districts if not x["unreported"]]
    V = sum(x["candidateVotes"] for x in rep)
    lost = sum(x["lost"] for x in rep)
    surplus = sum(x["surplus"] for x in rep)
    unreported = [f'{x["state"]}-{x["district"]}' for x in districts if x["unreported"]]
    one_named = [x for x in rep if x["namedCandidates"] == 1]
    under_half = [x for x in rep if x["winnerVotes"] * 2 <= x["candidateVotes"]]

    pct = lambda a: round(100 * a / V, 2)
    payload = {
        "election": "2024 U.S. House general election",
        "source": "Office of the Clerk, U.S. House of Representatives, Statistics of the Presidential "
                  "and Congressional Election of November 5, 2024 (published 2025-03-10), "
                  "compiled from state certified returns",
        "sourceUrl": SOURCE_URL,
        "builtBy": "pipeline/build_current_house_baseline.py",
        "districts": 435,
        "districtsWithVotes": len(rep),
        "districtsNoVotesReported": len(unreported),
        "districtsNoVotesReportedList": unreported,
        "districtsOneNamedCandidate": len(one_named),
        "winnersUnderHalf": len(under_half),
        "totalVotes": V,
        "lostVotes": lost,
        "surplusVotes": round(surplus),
        "wastedVotes": round(lost + surplus),
        "lostShare": pct(lost),
        "surplusShare": pct(surplus),
        "wastedShare": pct(lost + surplus),
        "note": (
            f"Shares are of all votes cast for House candidates in the {len(rep)} districts with reported "
            "votes. Florida and Oklahoma do not print unopposed candidates on the ballot, so "
            f"{', '.join(unreported)} report no votes and are left out of numerator and denominator. "
            "Candidates on several fusion lines (New York, Connecticut) count once, with their lines "
            "summed. Write-in and scattering votes count as votes for losing candidates; blank, void "
            "and over/under votes are excluded. Lost: votes for candidates who did not win their "
            "district. Surplus: each winner's votes above 50% of the district's votes (the one-seat "
            "Droop quota); winners under 50% add none. Maine 2 is the final ranked-choice round and "
            "Alaska the first round, as the Clerk reports them. Lost plus surplus is 50% in every "
            "district a winner carries with a majority, so wastedShare sits near 50% by construction."
        ),
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n")

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(districts[0].keys()))
        wr.writeheader()
        wr.writerows(districts)

    # --- Diagnostics (stdout only) -------------------------------------------------------------
    print(f"Districts 435; with votes {len(rep)}; no votes reported {unreported}")
    print(f"Winners by side: {dict(seats_by_side)}")
    print(f"One named candidate (votes reported): {len(one_named)}; winners at or under 50%: {len(under_half)}")
    print(f"Recap totals: mismatched {len(recap_mismatch)}, missing "
          f"{[x['state'] + '-' + str(x['district']) for x in recap_missing]}")
    for x in recap_mismatch[:10]:
        print(f'  {x["state"]}-{x["district"]}: recap {x["clerkRecapTotal"]:,} vs rows {x["allRows"]:,} / cand {x["candidateVotes"]:,}')
    print(f"Clerk state totals parsed {len(state_tot)}; states whose row sum differs: {state_mismatch}")
    print(f"Row labels outside named candidates: {dict(labels_seen)}")
    print(f"Fusion lines merged: {len(fusion_lines)}")
    for fl in fusion_lines:
        print("  ", fl)
    print(f"Total candidate votes {V:,}; lost {lost:,} ({pct(lost)}%); surplus {surplus:,.0f} ({pct(surplus)}%); "
          f"wasted {pct(lost + surplus)}%")
    return districts, rep, payload


if __name__ == "__main__":
    build()
