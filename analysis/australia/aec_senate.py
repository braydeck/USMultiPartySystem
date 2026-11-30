"""
IRV vs Condorcet on real Australian Senate ballots, collapsed to parties: one statewide contest per
state × election, and one contest per House division rebuilt from the division field on the Senate
ballots (restricted to the parties that ran House candidates there, as cast and reweighted to the
actual House first-preference shares).

Inputs (all from aec_download.py, which discovers every URL from the AEC results index):
  <raw_dir>/manifest.json and <raw_dir>/<year>/... : the per-state Senate formal-preferences zips,
  the Senate first-preferences-by-state-by-candidate file (group letters, ballot order, party
  names), the Senate candidates file (party abbreviations), the Senate first-preferences-by-group
  file and informal-by-state file (validation), and the House first-preferences-by-candidate and
  members-elected files. Federal elections 2016, 2019, 2022, 2025; AEC, retrieved per manifest.

Usage: python3 -I analysis/australia/aec_senate.py <raw_dir> <out_dir> [--years ...] [--workers N]

Formality (Commonwealth Electoral Act 1918, s268A BTL, s269 ATL, s269(2) both): a tick or cross
counts as 1; a repeated number and every higher number are disregarded, and after a missing
number every higher number is disregarded. BTL is formal with 1-6 consecutive (every state has
more than 6 candidates); ATL is formal with a 1. If both are formal only the BTL marks count.

The party unit is the ballot group (one ATL box), labelled with its ATL party name, so joint
tickets (Liberal & Nationals, Sex Party/HEMP) are one party, as they are on the ballot. Each
ungrouped candidate is its own unit. A BTL ranking maps each candidate to its unit, keeping the
unit's first appearance.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rcv_measures import aggregate, contest_record, first_preferences, rank_matrix  # noqa: E402

BTL_MIN = 6
TICK = {"*", "/"}
NO_PARTY_AB = {"", "IND"}
STOPWORDS = {"the", "party", "of", "australia", "australian", "inc", "and"}


# ---------------------------------------------------------------- AEC CSV helpers
def read_aec_csv(path: Path, required: list[str]) -> pd.DataFrame:
    """AEC download CSVs carry a one-line event banner above the header."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        first = f.readline()
    skip = 1 if "Event:" in first else 0
    df = pd.read_csv(path, skiprows=skip, dtype=str, keep_default_na=False)
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name}: expected columns {missing}, header is {list(df.columns)}")
    return df


def norm_name(s: str) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", s.lower().replace("&", " and ")).split()
    return " ".join(w for w in words if w not in STOPWORDS)


def group_sort_key(g: str):
    return (len(g), g)


# ---------------------------------------------------------------- party units per state
def senate_units(year: str, state: str, fpst: pd.DataFrame, cands: pd.DataFrame) -> dict:
    gcol = "Ticket" if "Ticket" in fpst.columns else "Group"
    d = fpst[fpst.StateAb == state].copy()
    if d.empty:
        raise ValueError(f"{year} {state}: no rows in the Senate first-preferences-by-candidate file")
    d["pos"] = d.BallotPosition.astype(int)
    groups = list(dict.fromkeys(g for g in d[gcol] if g != "UG"))
    if groups != sorted(groups, key=group_sort_key):
        raise ValueError(f"{year} {state}: group letters are not in ballot order: {groups}")
    cinfo = cands.set_index("CandidateID")
    units, cand_unit, cand_names, cand_group = [], [], [], []
    for g in groups:
        gd = d[d[gcol] == g]
        atl = gd[gd.pos == 0]
        if len(atl) != 1:
            raise ValueError(f"{year} {state} group {g}: expected one above-the-line row, found {len(atl)}")
        mem = gd[gd.pos > 0].sort_values("pos")
        if list(mem.pos) != list(range(1, len(mem) + 1)):
            raise ValueError(f"{year} {state} group {g}: ballot positions {list(mem.pos)} are not 1..n")
        abs_, names = set(), set()
        for cid in mem.CandidateID:
            if cid not in cinfo.index:
                raise ValueError(f"{year} {state}: candidate {cid} missing from the Senate candidates file")
            ab, nm = cinfo.at[cid, "PartyAb"].strip(), cinfo.at[cid, "PartyNm"].strip()
            if ab not in NO_PARTY_AB:
                abs_.add(ab.upper())
            if nm and nm.lower() != "independent":
                names.add(nm)
        label = atl.PartyName.iloc[0].strip()
        if label:
            names.add(label)
        else:
            label = f"Group {g} ({mem.CandidateDetails.iloc[0].split(',')[0].strip()}, no party)"
        units.append({"label": label, "kind": "group", "group": g, "partyAbs": sorted(abs_),
                      "partyNames": sorted(names), "nCandidates": len(mem)})
        for _, r in mem.iterrows():
            cand_unit.append(len(units) - 1)
            cand_names.append(r.CandidateDetails)
            cand_group.append(g)
    ug = d[d[gcol] == "UG"].sort_values("pos")
    if len(ug) and list(ug.pos) != list(range(1, len(ug) + 1)):
        raise ValueError(f"{year} {state} ungrouped: ballot positions {list(ug.pos)} are not 1..n")
    for _, r in ug.iterrows():
        ab, nm = cinfo.at[r.CandidateID, "PartyAb"].strip(), cinfo.at[r.CandidateID, "PartyNm"].strip()
        party = nm if nm else "Independent"
        units.append({"label": f"{r.CandidateDetails} (ungrouped, {party})", "kind": "ungrouped",
                      "group": "UG", "partyAbs": [ab.upper()] if ab not in NO_PARTY_AB else [],
                      "partyNames": [nm] if nm and nm.lower() != "independent" else [], "nCandidates": 1})
        cand_unit.append(len(units) - 1)
        cand_names.append(r.CandidateDetails)
        cand_group.append("UG")
    seen = Counter(u["label"] for u in units)
    for u in units:
        if seen[u["label"]] > 1:
            u["label"] = f"{u['label']} (Group {u['group']})"
    if len(cand_unit) <= BTL_MIN:
        raise ValueError(f"{year} {state}: {len(cand_unit)} candidates; the 1-6 BTL rule assumes more than 6")
    return {"units": units, "groups": groups, "cand_unit": cand_unit, "cand_names": cand_names,
            "cand_group": cand_group}


# ---------------------------------------------------------------- ballot parsing
def check_header(path: Path, cols: list[str], meta: dict) -> str:
    """Return 'single' (one comma-delimited Preferences field) or 'wide', after checking the layout
    against the group and candidate lists."""
    nG, nC = len(meta["groups"]), len(meta["cand_unit"])
    if cols[-1].strip() == "Preferences" and len(cols) == 6:
        if cols[0].strip() not in ("ElectorateNm", "Division"):
            raise ValueError(f"{path.name}: first column {cols[0]!r}, expected the division name")
        return "single"
    if len(cols) < 6 or cols[1].strip() != "Division":
        raise ValueError(f"{path.name}: unrecognised header {cols[:8]}")
    pref = cols[6:]
    if len(pref) != nG + nC:
        raise ValueError(f"{path.name}: {len(pref)} preference columns, expected {nG} groups + {nC} candidates")
    for g, h in zip(meta["groups"], pref[:nG]):
        if not h.startswith(f"{g}:"):
            raise ValueError(f"{path.name}: ATL column {h!r} does not match group {g}")
    for g, name, h in zip(meta["cand_group"], meta["cand_names"], pref[nG:]):
        surname = name.split(",")[0].strip().upper()
        if not (h.startswith(f"{g}:") and h[len(g) + 1:].upper().startswith(surname)):
            raise ValueError(f"{path.name}: BTL column {h!r} does not match candidate {g}:{name}")
    return "wide"


def read_counts(path: Path, meta: dict):
    """Count identical (division, preference string) pairs without parsing marks."""
    zf = zipfile.ZipFile(path)
    names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
    if len(names) != 1:
        raise ValueError(f"{path.name}: expected one CSV inside, found {zf.namelist()}")
    cnt: Counter = Counter()
    with zf.open(names[0]) as raw:
        f = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
        cols = next(csv.reader([f.readline()]))
        fmt = check_header(path, cols, meta)
        if fmt == "single":
            for line in f:
                if line.startswith("---"):
                    continue
                if line.startswith('"'):
                    row = next(csv.reader([line]))
                    div, key = row[0], row[-1]
                else:
                    div = line[:line.index(",")]
                    q = line.find(',"')
                    if q < 0:
                        raise ValueError(f"{path.name}: preference field not quoted: {line[:120]!r}")
                    key = line[q + 2:].rstrip("\r\n").rstrip('"')
                cnt[(div, key)] += 1
        else:
            for line in f:
                if '"' in line:
                    row = next(csv.reader([line]))
                    div, key = row[1], ",".join(row[6:])
                else:
                    p = line.rstrip("\r\n").split(",", 6)
                    div, key = p[1], (p[6] if len(p) > 6 else "")
                cnt[(div, key.rstrip(","))] += 1
    return fmt, cnt


def sequence(pos_by_num: dict) -> list[int]:
    out, k = [], 1
    while len(pos_by_num.get(k, ())) == 1:
        out.append(pos_by_num[k][0])
        k += 1
    return out


def parse_key(key: str, fmt: str, nG: int, nC: int, cand_unit: list[int]):
    """→ (kind, unit ranking). kind ∈ atl, btl, btl_over_atl, none."""
    fields = key.split(",") if key else []
    if (fmt == "single" and len(fields) != nG + nC) or len(fields) > nG + nC:
        raise ValueError(f"Preference string has {len(fields)} fields, expected {nG + nC}: {key[:120]!r}")
    atl, btl = defaultdict(list), defaultdict(list)
    for i, v in enumerate(fields):
        v = v.strip()
        if not v:
            continue
        if v in TICK:
            n = 1
        elif v.isdigit():
            n = int(v)
        else:
            raise ValueError(f"Unexpected mark {v!r} in preference string {key[:120]!r}")
        (atl if i < nG else btl)[n].append(i if i < nG else i - nG)
    b = sequence(btl)
    a = sequence(atl)
    if len(b) >= BTL_MIN:
        seen, rank = set(), []
        for c in b:
            u = cand_unit[c]
            if u not in seen:
                seen.add(u)
                rank.append(u)
        return ("btl_over_atl" if a else "btl"), tuple(rank)
    if a:
        return "atl", tuple(a)  # group index == unit index: groups are the first units
    return "none", ()


def process_state(args):
    year, state, path, meta = args
    t0 = time.time()
    fmt, cnt = read_counts(Path(path), meta)
    nG, nC = len(meta["groups"]), len(meta["cand_unit"])
    cache: dict = {}
    by_div: dict = defaultdict(Counter)
    kinds: Counter = Counter()
    for (div, key), n in cnt.items():
        r = cache.get(key)
        if r is None:
            r = cache[key] = parse_key(key, fmt, nG, nC, meta["cand_unit"])
        kinds[r[0]] += n
        if r[1]:
            by_div[div][r[1]] += n
    return year, state, fmt, dict(by_div), dict(kinds), len(cnt), time.time() - t0


# ---------------------------------------------------------------- House matching
def build_matcher(units: list[dict]):
    by_ab, by_nm = defaultdict(set), defaultdict(set)
    for i, u in enumerate(units):
        for ab in u["partyAbs"]:
            by_ab[ab].add(i)
        for nm in u["partyNames"]:
            by_nm[norm_name(nm)].add(i)

    def match(ab: str, nm: str):
        ab = ab.strip().upper()
        hits = set()
        if ab not in NO_PARTY_AB:
            hits = by_ab.get(ab, set())
        if not hits and nm.strip() and nm.strip().lower() != "independent":
            hits = by_nm.get(norm_name(nm), set())
        if not hits:
            return None, "unmatched"
        if len(hits) > 1:
            grp = [i for i in hits if units[i]["kind"] == "group"]
            pick = sorted(grp or hits, key=lambda i: -units[i]["nCandidates"])[0]
            return pick, f"ambiguous {sorted(units[i]['label'] for i in hits)}"
        return next(iter(hits)), "ok"
    return match


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("raw_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--years", nargs="+", default=["2016", "2019", "2022", "2025"])
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)
    t_start = time.time()
    man = json.loads((a.raw_dir / "manifest.json").read_text())
    sources = list(man["pages"])
    loaded, tasks = {}, []
    for year in a.years:
        e = man["elections"][year]
        sources += list(e["files"].values()) + list(e["formalPreferences"].values())
        L = {k: a.raw_dir / v for k, v in e["local"].items()}
        fpst = read_aec_csv(L["senate_fp_state_candidate"], ["StateAb", "CandidateID", "BallotPosition",
                                                             "CandidateDetails", "PartyName", "TotalVotes"])
        cands = read_aec_csv(L["senate_candidates"], ["StateAb", "PartyAb", "PartyNm", "CandidateID", "Surname"])
        fpg = read_aec_csv(L["senate_fp_state_group"], ["StateAb", "GroupAb", "GroupNm", "TotalVotes"])
        inf = read_aec_csv(L["senate_informal_state"], ["StateAb", "StateNm", "FormalVotes"])
        hfp = read_aec_csv(L["house_fp_candidate"], ["StateAb", "DivisionNm", "CandidateID", "Surname", "GivenNm",
                                                     "PartyAb", "PartyNm", "TotalVotes"])
        hel = read_aec_csv(L["house_elected"], ["DivisionNm", "StateAb", "CandidateID", "PartyNm", "PartyAb"])
        states = {}
        for st in e["formalPreferences"]:
            meta = senate_units(year, st, fpst, cands)
            states[st] = meta
            tasks.append((year, st, str(L[f"prefs_{st}"]), meta))
        loaded[year] = dict(fpst=fpst, fpg=fpg, inf=inf, hfp=hfp, hel=hel, states=states)

    parsed = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for year, st, fmt, by_div, kinds, nuniq, secs in ex.map(process_state, tasks):
            parsed[(year, st)] = (fmt, by_div, kinds)
            print(f"[{year} {st}] format={fmt} ballots={sum(kinds.values()):,} unique={nuniq:,} "
                  f"kinds={kinds} {secs:.0f}s", flush=True)

    state_recs, div_recs, validation, unmatched_log = [], [], [], []
    for year in a.years:
        D = loaded[year]
        gcol = "Ticket" if "Ticket" in D["fpst"].columns else "Group"
        hfp = D["hfp"][D["hfp"].PartyNm != "Informal"].copy()
        hfp["votes"] = hfp.TotalVotes.astype(float)
        unmatched_parties: Counter = Counter()
        ambiguous: set = set()
        for st, meta in D["states"].items():
            fmt, by_div, kinds = parsed[(year, st)]
            units = meta["units"]
            labels = [u["label"] for u in units]
            C = len(units)
            # ---- statewide
            tot: Counter = Counter()
            for c in by_div.values():
                tot.update(c)
            keys, counts = aggregate(tot.keys(), tot.values())
            rank = rank_matrix(keys, C)
            n_ballots = int(sum(kinds.values()))
            aec_formal = int(D["inf"].set_index("StateAb").at[st, "FormalVotes"])
            state_nm = D["inf"].set_index("StateAb").at[st, "StateNm"]
            rec = contest_record("AEC_SENATE", year, st, labels, rank, counts, version="statewide",
                                 state=st, stateName=state_nm, ballotFormat=fmt, nBallotsFile=n_ballots,
                                 nATL=int(kinds.get("atl", 0)),
                                 nBTL=int(kinds.get("btl", 0) + kinds.get("btl_over_atl", 0)),
                                 nBTLOverFormalATL=int(kinds.get("btl_over_atl", 0)),
                                 nNoFormalSection=int(kinds.get("none", 0)),
                                 aecFormalVotes=aec_formal, units=units)
            state_recs.append(rec)
            # ---- validation: first preferences by group
            fp = first_preferences(rank, counts)
            ours = defaultdict(float)
            for i, u in enumerate(units):
                ours["UG" if u["kind"] == "ungrouped" else u["group"]] += fp[i]
            # The by-group file folds groups with no party name into its ungrouped row (UNAM).
            unnamed = [u["group"] for u in units if u["kind"] == "group" and u["label"].startswith("Group ")
                       and u["label"].endswith("no party)")]
            ours_g = dict(ours)
            ours_g["UG"] = ours.get("UG", 0) + sum(ours.get(x, 0) for x in unnamed)
            f = D["fpst"][D["fpst"].StateAb == st]
            aec_by_letter = f.groupby(gcol).TotalVotes.apply(lambda s: s.astype(int).sum()).to_dict()
            letter_diff = {g: int(round(ours.get(g, 0))) - v for g, v in aec_by_letter.items()
                           if int(round(ours.get(g, 0))) != v}
            g = D["fpg"][D["fpg"].StateAb == st]
            name_to_letter = {norm_name(u["label"]): u["group"] for u in units if u["kind"] == "group"}
            matched, diffs, unjoined = 0, {}, []
            for _, r in g.iterrows():
                if r.GroupAb == "UNAM" or "ungrouped" in r.GroupNm.lower():
                    letter = "UG"
                else:
                    letter = name_to_letter.get(norm_name(r.GroupNm))
                if letter is None:
                    unjoined.append(r.GroupNm)
                    continue
                matched += 1
                if int(round(ours_g.get(letter, 0))) != int(r.TotalVotes):
                    diffs[r.GroupNm] = int(round(ours_g.get(letter, 0))) - int(r.TotalVotes)
            validation.append({"election": year, "state": st, "ballotsInFile": n_ballots,
                               "aecFormalVotes": aec_formal, "ballotDiff": n_ballots - aec_formal,
                               "noFormalSection": int(kinds.get("none", 0)),
                               "groupsCheckedVsCandidateFile": len(aec_by_letter),
                               "groupDiffsVsCandidateFile": letter_diff,
                               "groupsJoinedVsGroupFile": matched, "groupsInGroupFile": len(g),
                               "groupDiffsVsGroupFile": diffs, "groupFileRowsNotJoined": unjoined})

            # ---- divisions
            match = build_matcher(units)
            hs = hfp[hfp.StateAb == st]
            house_divs = set(hs.DivisionNm)
            for dv in sorted(set(by_div) - house_divs):
                print(f"  ! {year} {st}: Senate division {dv!r} has no House result; skipped "
                      f"({sum(by_div[dv].values()):,} ballots)")
            for dv in sorted(house_divs - set(by_div)):
                print(f"  ! {year} {st}: House division {dv!r} has no Senate ballots")
            el = D["hel"][D["hel"].StateAb == st].set_index("DivisionNm")
            for dv in sorted(house_divs & set(by_div)):
                hd = hs[hs.DivisionNm == dv]
                formal = hd.votes.sum()
                cand_unit = {}
                for _, r in hd.iterrows():
                    u, status = match(r.PartyAb, r.PartyNm)
                    if status.startswith("ambiguous"):
                        ambiguous.add(f"{year} {st} {r.PartyAb}/{r.PartyNm}: {status}")
                    if u is None and r.PartyAb.strip().upper() not in NO_PARTY_AB:
                        unmatched_parties[(st, r.PartyAb, r.PartyNm)] += 1
                    cand_unit[r.CandidateID] = u
                um = [{"name": f"{r.GivenNm} {r.Surname}", "party": r.PartyNm or "Independent",
                       "sharePct": round(r.votes / formal * 100, 3)}
                      for _, r in hd.iterrows() if cand_unit[r.CandidateID] is None]
                unit_votes = defaultdict(float)
                unit_ncand = Counter()
                for _, r in hd.iterrows():
                    u = cand_unit[r.CandidateID]
                    if u is not None:
                        unit_votes[u] += r.votes
                        unit_ncand[u] += 1
                kept = sorted(unit_votes)
                if not kept:
                    print(f"  ! {year} {st} {dv}: no House candidate matches a Senate party; skipped")
                    continue
                remap = {u: i for i, u in enumerate(kept)}
                restricted: Counter = Counter()
                n_div = 0
                for rk, n in by_div[dv].items():
                    n_div += n
                    rr = tuple(remap[u] for u in rk if u in remap)
                    if rr:
                        restricted[rr] += n
                keys, counts = aggregate(restricted.keys(), restricted.values())
                rank = rank_matrix(keys, len(kept))
                dlabels = [labels[u] for u in kept]
                if dv not in el.index:
                    raise ValueError(f"{year} {st} {dv}: no row in the House members-elected file")
                w = el.loc[dv]
                w_unit = cand_unit.get(w.CandidateID)
                w_label = labels[w_unit] if w_unit is not None else None
                house_share = {labels[u]: round(unit_votes[u] / formal * 100, 3) for u in kept}
                common = dict(state=st, division=dv, houseWinner=w.PartyNm, houseWinnerAb=w.PartyAb,
                              houseWinnerSenateParty=w_label,
                              unmatchedHouseCandidates=um,
                              unmatchedSharePct=round(sum(x["sharePct"] for x in um), 3),
                              coalitionCollision=any(v > 1 for v in unit_ncand.values()),
                              collisionParties=[labels[u] for u, v in unit_ncand.items() if v > 1],
                              houseFirstPrefPct=house_share, nSenateBallotsDivision=int(n_div),
                              nNoMatchedPreference=int(n_div - counts.sum()))
                raw = contest_record("AEC_DIVISION", year, f"{st} {dv}", dlabels, rank, counts, version="raw",
                                     **common)
                raw["irvMatchesHouse"] = raw["irvWinner"] == w_label
                raw["rpMatchesHouse"] = raw["rankedPairsWinner"] == w_label
                div_recs.append(raw)
                # reweight by restricted first preference to the House shares among matched candidates
                s = first_preferences(rank, counts)
                h = np.array([unit_votes[u] for u in kept])
                s_share, h_share = s / s.sum(), h / h.sum()
                impossible = [dlabels[i] for i in range(len(kept)) if s[i] == 0 and h[i] > 0]
                mult = np.divide(h_share, s_share, out=np.zeros_like(h_share), where=s_share > 0)
                firsts = rank.argmin(axis=1)
                rw = contest_record("AEC_DIVISION", year, f"{st} {dv}", dlabels, rank, counts * mult[firsts],
                                    version="reweighted", reweightMultiplier=dict(zip(dlabels, np.round(mult, 4).tolist())),
                                    reweightUnreachable=impossible, **common)
                rw["irvMatchesHouse"] = rw["irvWinner"] == w_label
                rw["rpMatchesHouse"] = rw["rankedPairsWinner"] == w_label
                div_recs.append(rw)
        print(f"\n[{year}] House parties with no Senate counterpart (state, ab, name: candidates):")
        for (st, ab, nm), n in sorted(unmatched_parties.items()):
            print(f"    {st:3} {ab:6} {nm}: {n}")
            unmatched_log.append({"election": year, "state": st, "partyAb": ab, "partyNm": nm, "nCandidates": n})
        for x in sorted(ambiguous):
            print("    ambiguous:", x)

    notes = ("Party-level ballots from AEC Senate formal-preference files. Formality per Commonwealth Electoral "
             "Act 1918 s268A (BTL formal with 1-6 consecutive), s269 (ATL formal with a 1), s269(2) (BTL counts "
             "when both are formal); ticks/crosses count as 1; repeated or post-gap numbers disregarded. Party "
             "unit = ballot group labelled by its ATL party name (joint tickets stay one party); each ungrouped "
             "candidate is its own unit; unranked units tie at the bottom. Division contests restrict each "
             "ballot to Senate units matched (by party abbreviation, then normalised name) to a House candidate "
             "in that division; 'reweighted' scales ballot weights by restricted first preference to the House "
             "first-preference shares among matched candidates.")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    meta = {"sources": sorted(set(sources)), "retrieved": man.get("retrieved"), "notes": notes}
    (a.out_dir / "aec_senate.json").write_text(json.dumps(
        {"meta": {**meta, "validation": validation}, "contests": state_recs}, indent=1))
    (a.out_dir / "aec_divisions.json").write_text(json.dumps(
        {"meta": {**meta, "unmatchedHouseParties": unmatched_log}, "contests": div_recs}, indent=1))

    # ---- console summary
    print("\nValidation (ballots in file vs AEC formal; group first-preference diffs):")
    for v in validation:
        print(f"  {v['election']} {v['state']:3} ballots {v['ballotsInFile']:>9,} vs AEC {v['aecFormalVotes']:>9,} "
              f"(diff {v['ballotDiff']:+,}); noFormal {v['noFormalSection']}; cand-file groups "
              f"{v['groupsCheckedVsCandidateFile']} diffs {v['groupDiffsVsCandidateFile'] or 0}; group-file "
              f"joined {v['groupsJoinedVsGroupFile']}/{v['groupsInGroupFile']} diffs {v['groupDiffsVsGroupFile'] or 0}"
              + (f" unjoined {v['groupFileRowsNotJoined']}" if v['groupFileRowsNotJoined'] else ""))
    print("\nSummary:")
    for year in a.years:
        sr = [r for r in state_recs if r["election"] == year]
        line = f"  {year}: statewide {len(sr)} contests, {sum(r['divergent'] for r in sr)} divergent"
        for ver in ("raw", "reweighted"):
            dr = [r for r in div_recs if r["election"] == year and r["version"] == ver]
            line += (f"; divisions[{ver}] {len(dr)}, {sum(r['divergent'] for r in dr)} divergent, "
                     f"irv=house {sum(r['irvMatchesHouse'] for r in dr)}, rp=house {sum(r['rpMatchesHouse'] for r in dr)}")
        dr = [r for r in div_recs if r["election"] == year and r["version"] == "raw"]
        line += (f"; collisions {sum(r['coalitionCollision'] for r in dr)}, unmatched>5% "
                 f"{sum(r['unmatchedSharePct'] > 5 for r in dr)}")
        print(line)
    print(f"\nwrote {a.out_dir / 'aec_senate.json'} and {a.out_dir / 'aec_divisions.json'} "
          f"in {time.time() - t_start:.0f}s")


if __name__ == "__main__":
    sys.exit(main())
