#!/usr/bin/env python3
"""
house_rule_card_measures.py
---------------------------
Measures for the House tab's rule cards (STV, Party List, MMP, STV + reserve, List + reserve,
and today's FPTP where a payload carries it), read from the payloads the app displays.
Read-only: nothing here recomputes an election; every seat count comes from a payload.

Provenance (all built 2026-12-08/09 from the 49,431-respondent CES 2024 nine-party typology):
  viz/src/data/houseDepthNational.json   STV + list national blocks   <- pipeline/build_house_partylist.py
  viz/public/data/housePartyList.json    same blocks + districts      <- pipeline/build_house_partylist.py
  viz/src/data/houseMmpNational.json     MMP national                 <- pipeline/build_house_mmp.py
  viz/public/data/houseMmp.json          MMP by state                 <- pipeline/build_house_mmp.py
  viz/src/data/houseReserveNational.json reserve national             <- pipeline/build_house_reserve.py
  viz/public/data/houseReserve.json      reserve by state/district    <- pipeline/build_house_reserve.py
  viz/src/data/dcHouseSeats.json         DC's own seats               <- pipeline/build_dc_seats.py
  viz/public/data/houseRepByRank.json    represented-by-choice chart  <- pipeline/build_house_rep_by_rank.py
  viz/src/data/houseEnpp.json            ENPP write-up (not read by the app) <- analysis/enpp/house_enpp.py
  viz/src/data/fptpDisproportionality.json  2024 GOP/DEM by state (50 states, 435 seats)
                                         <- viz/scripts/prepare_data.py (results/post_recs/Current Congressional Inequality.csv)
  viz/src/data/uncertaintyTurnoutL5.json, viz/public/data/houseSeatRanges.json  STV seat 95% bootstrap ranges
                                         <- analysis/bootstrap_uncertainty.py / analysis/bootstrap_house.py
  viz/src/data/partyListSeatRange.json   list seat 95% bootstrap ranges <- analysis/bootstrap_partylist.py
  data/outputs/pure_multi*_turnout_l5_top7/house/stv_results_by_district.csv  n_candidates per district
                                         (runner output, not a displayed payload)
  viz/public/data/houseMmpStrategic.json strategic MMP, DC-off blocks <- pipeline/build_house_mmp_strategic.py
  analysis/house_rule_cards/wasted_votes.json  district-level wasted votes and the respondent recount
                                         the state-level figures are checked against <- wasted_votes.py
  data/processed/typology_cluster_assignments.csv, turnout_propensity.csv  first-choice votes per state
                                         (weight = commonpostweight x (t + 0.05(1 - t)), as the builders)

Settings: depth top7, turnout stop 5, field rawMulti, double and triple maps.
DC-off = payload minus DC's own seats, exactly as viz/src/lib/dcHouse.ts does. The app leaves
Gallagher, coverage and unrepresented rates as built (DC in); a DC-off Gallagher is recomputed
here only as a sensitivity check. Bootstrap ranges are DC-in (the app shows them that way).

Deterministic; no random draws (seed 42 kept by convention).
Outputs: analysis/house_rule_cards/measures.json, docs/analysis/house_rule_card_measures.md
"""

import json
import statistics as st
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
np.random.seed(SEED)

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "pipeline"))
from party_codes import PARTY_TO_CLUSTER  # noqa: E402
SRC, PUB = BASE / "viz" / "src" / "data", BASE / "viz" / "public" / "data"
OUT_JSON = Path(__file__).with_name("measures.json")
OUT_MD = BASE / "docs" / "analysis" / "house_rule_card_measures.md"
DEPTH, STOP, MAPS, DC = "top7", "5", ("double", "triple"), "11"
ORDER = ["DSA", "PRG", "LBR", "CUP", "STY", "OAO", "CON", "LP", "NAT"]  # party_codes.LEFT_RIGHT


def load(p):
    return json.loads(p.read_text())


depthN = load(SRC / "houseDepthNational.json")
plFull = load(PUB / "housePartyList.json")
mmpN = load(SRC / "houseMmpNational.json")
mmpFull = load(PUB / "houseMmp.json")
resN = load(SRC / "houseReserveNational.json")
resFull = load(PUB / "houseReserve.json")
dcS = load(SRC / "dcHouseSeats.json")
rep = load(PUB / "houseRepByRank.json")
enppP = load(SRC / "houseEnpp.json")
fptpToday = load(SRC / "fptpDisproportionality.json")
uL5 = load(SRC / "uncertaintyTurnoutL5.json")
ranges = load(PUB / "houseSeatRanges.json")
plRange = load(SRC / "partyListSeatRange.json")


def sub(a, b):
    out = dict(a)
    for p, n in (b or {}).items():
        out[p] = out.get(p, 0) - n
    return {p: n for p, n in out.items() if n > 0}


def tot(c):
    return sum(c.values())


def enpp(c):
    t = tot(c)
    return 1.0 / sum((n / t) ** 2 for n in c.values())


def gallagher(vs, seats):
    t = tot(seats)
    return float(np.sqrt(0.5 * sum((vs.get(p, 0) - seats.get(p, 0) / t * 100) ** 2 for p in set(vs) | set(seats))))


def dc(system, mag):
    return dcS[system]["all" if system in ("mmp", "crossover") else DEPTH][mag][STOP]


# ── seats per system, DC-in and DC-off ───────────────────────────────────────────────
systems = {}
for m in MAPS:
    nat = depthN[DEPTH][m][STOP]["national"]
    mm = mmpN[m][STOP]
    rs = resN[DEPTH][m][STOP]
    vs = nat["voteShare"]
    assert vs == mm["voteShare"] == rs["voteShare"], "vote shares differ across payloads"
    # housePartyList.json national block must equal its bundled projection
    assert plFull[DEPTH][m][STOP]["national"] == nat
    systems[m] = {
        "voteShare": vs,
        "fptpDrawn": {"in": nat["fptpSeats"], "off": None},  # no DC split for drawn FPTP; see note
        "stv": {"in": nat["stvSeats"], "off": sub(nat["stvSeats"], dc("stv", m)["seats"]),
                "gallagher": nat["gallagher"]["stv"]},
        "list": {"in": nat["listSeats"], "off": sub(nat["listSeats"], dc("list", m)["seats"]),
                 "gallagher": nat["gallagher"]["list"]},
        "mmp": {"in": mm["mmpSeats"], "off": sub(mm["mmpSeats"], dc("mmp", m)["seats"]),
                "gallagher": mm["gallagher"]["mmp"]},
        "stvReserve": {"in": rs["stv"]["seats"], "off": sub(rs["stv"]["seats"], dc("reserveStv", m)["seats"]),
                       "gallagher": rs["stv"]["gallagher"]},
        "listReserve": {"in": rs["list"]["seats"], "off": sub(rs["list"]["seats"], dc("reserveList", m)["seats"]),
                        "gallagher": rs["list"]["gallagher"]},
    }
    # Drawn FPTP: DC's at-large district (2 seats) goes winner-take-all to its plurality party.
    dc_list_state = plFull[DEPTH][m][STOP]["byState"][DC]
    dc_vs = dc_list_state["voteShare"]
    dc_plur = max(dc_vs, key=dc_vs.get)
    dc_seats = dc_list_state["totalSeats"]
    systems[m]["fptpDrawn"]["off"] = sub(nat["fptpSeats"], {dc_plur: dc_seats})
    DC_PLUR = dc_plur
    systems[m]["fptpDrawn"]["gallagher"] = nat["gallagher"]["fptp"]

# Check: payload Gallagher reproduces from payload seats and (rounded) vote shares
for m in MAPS:
    for k in ("stv", "list", "mmp", "stvReserve", "listReserve", "fptpDrawn"):
        g = gallagher(systems[m]["voteShare"], systems[m][k]["in"])
        assert abs(g - systems[m][k]["gallagher"]) < 0.05, (m, k, g, systems[m][k]["gallagher"])
        systems[m][k]["gallagherDcOffRecomputed"] = round(gallagher(systems[m]["voteShare"], systems[m][k]["off"]), 2)
        for side in ("in", "off"):
            c = systems[m][k][side]
            systems[m][k][f"total_{side}"] = tot(c)
            systems[m][k][f"enpp_{side}"] = round(enpp(c), 2)
            big = max(c, key=c.get)
            systems[m][k][f"largest_{side}"] = (big, c[big], round(c[big] / tot(c) * 100, 1))
            systems[m][k][f"majority_{side}"] = tot(c) // 2 + 1
            systems[m][k][f"anyMajority_{side}"] = c[big] >= tot(c) // 2 + 1
            systems[m][k][f"gap_{side}"] = {p: round(c.get(p, 0) / tot(c) * 100 - systems[m]["voteShare"][p], 2)
                                            for p in ORDER}

enep = round(1.0 / sum((v / 100) ** 2 for v in systems["double"]["voteShare"].values()), 2)

# Bootstrap seat ranges (DC-in, 1,000 re-clustered draws, 2.5-97.5 percentiles)
boot = {
    ("double", "stv"): uL5["house"]["seats"],
    ("triple", "stv"): ranges["stops"]["TurnoutL5"]["triple/top7"],
    ("double", "stvReserve"): ranges["stops"]["TurnoutL5"]["reserve/top7"],
    ("triple", "stvReserve"): ranges["stops"]["TurnoutL5"]["triple_reserve/top7"],
    ("double", "list"): plRange["maps"]["double"]["TurnoutL5"]["shares"],
    ("triple", "list"): plRange["maps"]["triple"]["TurnoutL5"]["shares"],
    ("double", "listReserve"): plRange["maps"]["reserve"]["TurnoutL5"]["shares"],
    ("triple", "listReserve"): plRange["maps"]["triple_reserve"]["TurnoutL5"]["shares"],
}
for (m, k), b in boot.items():
    point_key = "observed" if "observed" in next(iter(b.values())) else "point"
    for p, iv in b.items():
        assert iv[point_key] == systems[m][k]["in"].get(p, 0), (m, k, p, iv[point_key], systems[m][k]["in"].get(p))
    big = systems[m][k]["largest_in"][0]
    T = systems[m][k]["total_in"]
    systems[m][k]["largestRange"] = {"lo": b[big]["lo"], "hi": b[big]["hi"],
                                     "loPct": round(b[big]["lo"] / T * 100, 1), "hiPct": round(b[big]["hi"] / T * 100, 1),
                                     "anyPartyHiAtMajority": any(iv["hi"] >= T // 2 + 1 for iv in b.values())}
    systems[m][k]["seatRanges"] = {p: (iv["lo"], iv["hi"]) for p, iv in b.items()}

# ── unrepresented ─────────────────────────────────────────────────────────────────────
unrep = {}
for m in MAPS:
    nat = depthN[DEPTH][m][STOP]["national"]
    rs = resN[DEPTH][m][STOP]
    unrep[m] = {
        "stv_candidate_card": nat["unrepresented"]["stv"],
        "stv_firstChoiceShutOut": nat["firstPartyShutOut"]["stv"],
        "stv_chart_partyLevel": rep["stv"][DEPTH][m][STOP]["off"]["ALL"][-1],
        "list": nat["unrepresented"]["list"],
        "list_chart": rep["list"][m][STOP]["off"]["ALL"][-1],
        "mmp": mmpN[m][STOP]["unrepresented"],
        "mmp_chart": rep["mmp"][m][STOP]["ALL"][-1],
        "stvReserve_ballotPath_card": rs["stv"]["ballotPathUnrep"],
        "stvReserve_firstChoice": rs["stv"]["unrepresented"],
        "stvReserve_chart_partyLevel": rep["stv"][DEPTH][m][STOP]["on"]["ALL"][-1],
        "stvReserve_districtOnly": rs["stv"]["unrepDistrictOnly"],
        "listReserve": rs["list"]["unrepresented"],
        "listReserve_chart": rep["list"][m][STOP]["on"]["ALL"][-1],
        "listReserve_districtOnly": rs["list"]["unrepDistrictOnly"],
        "chart_stateTierOnly": {"stvReserve": rep["stv"][DEPTH][m][STOP]["on"]["ALL"][-2],
                                "listReserve": rep["list"][m][STOP]["on"]["ALL"][-2],
                                "mmp": rep["mmp"][m][STOP]["ALL"][-2]},
    }

# ── wasted / excess ───────────────────────────────────────────────────────────────────
wasted = {m: {"list": depthN[DEPTH][m][STOP]["national"]["wasted"]["list"],
              "stv": depthN[DEPTH][m][STOP]["national"]["wasted"]["stv"],
              "fptpDrawn": depthN[DEPTH][m][STOP]["national"]["wasted"]["fptp"],
              "excessList": depthN[DEPTH][m][STOP]["national"]["excess"]["list"],
              "excessStv": depthN[DEPTH][m][STOP]["national"]["excess"]["stv"],
              "excessMmp": mmpN[m][STOP]["excess"]} for m in MAPS}

# ── MMP tiers ─────────────────────────────────────────────────────────────────────────
mmp = {}
for m in MAPS:
    n = mmpN[m][STOP]
    d = dc("mmp", m)
    bys = mmpFull[m][STOP]["byState"]
    mmp[m] = {"districtIn": n["districtTotal"], "topoffIn": n["topoffTotal"], "overhangIn": n["overhang"],
              "districtOff": n["districtTotal"] - d["districts"],
              "topoffOff": n["topoffTotal"] - (tot(d["seats"]) - tot(d["districtSeats"])),
              "overhangOff": n["overhang"] - bys[DC]["overhang"],
              "statesWithOverhangOff": sum(1 for f, s in bys.items() if f != DC and s["overhang"] > 0),
              "statesOff": sum(1 for f in bys if f != DC),
              "gallagherDistrictOnly": n["gallagher"]["districtOnly"],
              "districtSeatsOff": sub(n["districtSeats"], d["districtSeats"]),
              "topoffSeatsOff": sub(n["topoffSeats"], sub(d["seats"], d["districtSeats"])),
              "overhangByState": sorted(((s["abbr"], s["overhang"]) for f, s in bys.items() if s["overhang"] > 0),
                                        key=lambda x: -x[1])}

# ── reserve tiers and magnitudes ──────────────────────────────────────────────────────
def mags(dists_by_state, include_dc, res=False):
    out = []
    for f, ds in dists_by_state.items():
        if f == DC and not include_dc:
            continue
        items = ds.items() if isinstance(ds, dict) else [(d["districtId"], d) for d in ds]
        for did, d in items:
            if res and did.endswith("-RES"):
                continue
            out.append(d["seatCount"])
    return out


reserve = {}
for m in MAPS:
    rn = resN[DEPTH][m][STOP]
    rfull = resFull[DEPTH][m][STOP]
    base_mags_off = mags(plFull[DEPTH][m][STOP]["districts"], False)
    base_mags_in = mags(plFull[DEPTH][m][STOP]["districts"], True)
    res_mags_off = mags(rfull["districts"], False, res=True)
    res_mags_in = mags(rfull["districts"], True, res=True)
    bys = rfull["byState"]
    dcrow = bys[DC]
    reserve[m] = {
        "reserveSeatsIn": rn["reserveSeats"], "reserveSeatsOff": rn["reserveSeats"] - dcrow["reserveSeats"],
        "districtSeatsIn": rn["districtSeats"], "districtSeatsOff": rn["districtSeats"] - dcrow["districtSeats"],
        "totalIn": rn["totalSeats"], "totalOff": rn["totalSeats"] - dcrow["totalSeats"],
        "statesZeroReserveOff": sum(1 for f, s in bys.items() if f != DC and s["reserveSeats"] == 0),
        "statesWithReserveOff": sum(1 for f, s in bys.items() if f != DC and s["reserveSeats"] > 0),
        "statesOff": sum(1 for f in bys if f != DC),
        "reserveShareOfZeroReserveStatesSeatsOff": sum(s["totalSeats"] for f, s in bys.items()
                                                       if f != DC and s["reserveSeats"] == 0),
        "baseDistrictsOff": len(base_mags_off), "baseMeanMagOff": round(st.mean(base_mags_off), 2),
        "baseMedianMagOff": st.median(base_mags_off),
        "baseDistrictsIn": len(base_mags_in), "baseMeanMagIn": round(st.mean(base_mags_in), 2),
        "resDistrictsOff": len(res_mags_off), "resMeanMagOff": round(st.mean(res_mags_off), 2),
        "resMedianMagOff": st.median(res_mags_off),
        "resDistrictsIn": len(res_mags_in), "resMeanMagIn": round(st.mean(res_mags_in), 2),
        "resMagRangeOff": (min(res_mags_off), max(res_mags_off)),
        "baseMagRangeOff": (min(base_mags_off), max(base_mags_off)),
        "gallagherDistrictOnly": {"stv": rn["stv"]["gallagherDistrictOnly"], "list": rn["list"]["gallagherDistrictOnly"]},
        "reserveSeatsByParty": {"stv": sub(rn["stv"]["reserveSeats"], dc("reserveStv", m)["reserveSeats"]),
                                "list": sub(rn["list"]["reserveSeats"], dc("reserveList", m)["reserveSeats"])},
    }
    assert sum(base_mags_in) == depthN[DEPTH][m][STOP]["national"]["totalSeats"]
    assert sum(res_mags_in) == rn["districtSeats"]

# ── ballot length (runner CSV; not in any payload) ────────────────────────────────────
ballot = {}
for m, tree in (("double", "pure_multi"), ("triple", "pure_multi_triple"),
                ("double_reserve", "pure_multi_reserve"), ("triple_reserve", "pure_multi_triple_reserve")):
    csv = BASE / "data" / "outputs" / f"{tree}_turnout_l{STOP}_{DEPTH}" / "house" / "stv_results_by_district.csv"
    df = pd.read_csv(csv)
    if m in MAPS:   # same run the payload read: per-district STV seats must match housePartyList.json
        pl_d = {d["districtId"]: sorted(d["stvElected"]) for ds in plFull[DEPTH][m][STOP]["districts"].values() for d in ds}
        ecols = [c for c in df.columns if c.startswith("elected_")]
        for r in df.itertuples():
            got = sorted(str(getattr(r, c)).split("_")[0] for c in ecols if isinstance(getattr(r, c), str))
            assert got == pl_d[r.district_id], (m, r.district_id)
    off = df[df.state_fips != int(DC)]
    ballot[m] = {"districtsOff": len(off), "meanOff": round(off.n_candidates.mean(), 2),
                 "medianOff": float(off.n_candidates.median()),
                 "minOff": int(off.n_candidates.min()), "maxOff": int(off.n_candidates.max()),
                 "seatWeightedMeanOff": round(float((off.n_candidates * off.seat_count).sum() / off.seat_count.sum()), 2),
                 "meanIn": round(df.n_candidates.mean(), 2),
                 "dcCandidates": int(df[df.state_fips == int(DC)].n_candidates.iloc[0])}

# ── list threshold proxies ────────────────────────────────────────────────────────────
for m in MAPS:
    M = reserve[m]["baseMedianMagOff"]
    reserve[m]["taageperaThresholdAtMedianM"] = round(75 / (M + 1), 1)

# ── today's FPTP (2024) ───────────────────────────────────────────────────────────────
today = {"states": len(fptpToday), "seats": sum(r["totalSeats"] for r in fptpToday),
         "gop": sum(r["gopFptpSeats"] for r in fptpToday), "dem": sum(r["demFptpSeats"] for r in fptpToday),
         "gopPrSeats": sum(r["gopPrSeats"] for r in fptpToday), "demPrSeats": sum(r["demPrSeats"] for r in fptpToday)}
today["enpp"] = round(enpp({"GOP": today["gop"], "DEM": today["dem"]}), 3)
today["largestShare"] = round(today["gop"] / today["seats"] * 100, 1)

# cross-check: houseEnpp.json (DC-in STV double) vs our recompute
assert abs(enppP["canonical"]["nationalEnpp"] - enpp(systems["double"]["stv"]["in"])) < 1e-9

# ── House rule table (C4): seats out of line, the floor, state-level wasted, strategic MMP ──
# First-choice votes per state from respondents (the payloads carry shares rounded to 0.01 and no
# state vote totals), checked against every payload's per-state and national shares.
typ = pd.read_csv(BASE / "data" / "processed" / "typology_cluster_assignments.csv")
tpr = pd.read_csv(BASE / "data" / "processed" / "turnout_propensity.csv")
assert len(typ) == len(tpr) == 49431 and (typ.caseid.values == tpr.caseid.values).all()
fc = typ[[f"prob_cluster_{k}" for k in range(10)]].values.argmax(1)
t_ = tpr.turnout_cluster.values.astype(float)
W = typ.commonpostweight.values.astype(float) * (t_ + int(STOP) / 100 * (1 - t_))
code = {k: p for p, k in PARTY_TO_CLUSTER.items()}
FC_V = {f"{f:02d}": {code[k]: v for k, v in enumerate(np.bincount(fc[typ.inputstate.values == f], weights=W[typ.inputstate.values == f], minlength=10)) if k in code}
        for f in sorted(set(typ.inputstate.astype(int)))}
assert not any(np.bincount(fc, minlength=10)[k] for k in range(10) if k not in code)   # slot 4 holds no voters


def shares(votes):
    T = sum(votes.values())
    return {p: v / T * 100 for p, v in votes.items()}


def natvotes(dc_in):
    out = dict.fromkeys(ORDER, 0.0)
    for f, v in FC_V.items():
        if dc_in or f != DC:
            for p, x in v.items():
                out[p] += x
    return out


FC_IN, FC_OFF = shares(natvotes(True)), shares(natvotes(False))
for m in MAPS:
    assert all(abs(FC_IN[p] - systems[m]["voteShare"][p]) < 0.006 for p in ORDER)
    for full in (plFull[DEPTH][m][STOP], mmpFull[m][STOP], resFull[DEPTH][m][STOP]):
        for f, row in full["byState"].items():
            s_ = shares(FC_V[f])
            assert all(abs(s_[p] - row["voteShare"].get(p, 0)) < 0.006 for p in ORDER), (m, f)


def out_of_line(seats, fcs):
    """Loosemore-Hanby: half the summed gaps between seat share and first-choice share, % of seats."""
    T = tot(seats)
    return 0.5 * sum(abs(seats.get(p, 0) / T * 100 - fcs[p]) for p in ORDER)


def sainte_lague_party(votes, n):
    """Plain Sainte-Lague, ties to the lower cluster id (the builders' argmax rule)."""
    ks = sorted(votes, key=lambda p: PARTY_TO_CLUSTER[p])
    s = dict.fromkeys(ks, 0)
    for _ in range(n):
        q = [(votes[p] / (2 * s[p] + 1) if votes[p] > 0 else -1.0) for p in ks]
        s[ks[int(np.argmax(q))]] += 1
    return s


def state_wasted(seats_by_state):
    """Wasted at the state, DC off: surplus above seats x V/T per seated party, plus first-choice
    votes for a party with no seat in the state; % of DC-off first-choice votes."""
    A = B = den = 0.0
    for f, seats in seats_by_state.items():
        if f == DC:
            continue
        V, T = FC_V[f], tot(seats)
        q = sum(V.values()) / T
        A += sum(max(0.0, V[p] - seats[p] * q) for p in V if seats.get(p, 0) > 0)
        B += sum(V[p] for p in V if seats.get(p, 0) == 0)
        den += sum(V.values())
    return {"surplus": A / den * 100, "noSeat": B / den * 100, "total": (A + B) / den * 100}


wv = load(Path(__file__).with_name("wasted_votes.json"))
strat = load(PUB / "houseMmpStrategic.json")
sys.path.insert(0, str(Path(__file__).parent))
import wasted_votes as WV  # noqa: E402  (respondent-level STV ledger; importing runs no count)


def stv_reserve_one_definition(m):
    """STV + reserve under the one wasted-vote definition (viz/DECISIONS.md 2026-12-10), DC off, % of voters.
    Wasted = the ballot elected none of its top min(seats, 7) choices in its district AND its first-choice
    party won no seat anywhere in the state (district or reserve), plus over-votes: surplus value that
    exhausted (the same STV ledger, 'A', as the STV row), counted on ballots that are not already wasted.
    A ballot that elected a later choice in its district, or whose first-choice party holds any seat in the
    state, is not wasted."""
    rk = f"{m}_reserve"
    s = WV.stv_map(rk)                                    # asserts the count reproduces the runner's winners
    per = s["per"]
    over = per["exh_s"] + per["last_s"] + per["end_x"]
    csv = BASE / "data" / "outputs" / f"{WV.MAPS[rk]['tree']}_turnout_l{WV.STOP}_top{WV.DEPTH}" / "house" / "stv_results_by_district.csv"
    rr, _ = WV.reserve_rule(WV.W, rk, WV.notdc, csv)
    seatless = rr["stv"]["B_state"]                       # first-choice party holds no seat in the state
    elected_none = s["unrep"]                             # no top-K choice won in the district
    base, Wt = WV.notdc, WV.W
    den = Wt[base].sum()
    wasted_mask = elected_none & seatless
    out = {"noSeat": Wt[base & wasted_mask].sum() / den * 100,
           "surplus": over[base & ~wasted_mask].sum() / den * 100,
           "electedNoneInDistrict": Wt[base & elected_none].sum() / den * 100,
           "seatlessInState": Wt[base & seatless].sum() / den * 100,
           "surplusAll": over[base].sum() / den * 100}
    out["total"] = out["noSeat"] + out["surplus"]
    return out
ruleTable = {"firstChoiceShareDcOff": {p: round(FC_OFF[p], 3) for p in ORDER},
             "firstChoiceShareDcIn": {p: round(FC_IN[p], 3) for p in ORDER}}
for m in MAPS:
    rt = ruleTable[m] = {}
    rt["seatsOutOfLine"] = {k: round(out_of_line(systems[m][k]["off"], FC_OFF), 2)
                            for k in ("fptpDrawn", "stv", "stvReserve", "list", "listReserve", "mmp")}
    # Floor: each state's seats to parties by Sainte-Lague on that state's own first choices.
    st_seats = {f: row["totalSeats"] for f, row in plFull[DEPTH][m][STOP]["byState"].items() if f != DC}
    assert st_seats == {f: r["totalSeats"] for f, r in mmpFull[m][STOP]["byState"].items() if f != DC}
    assert st_seats == {f: r["totalSeats"] for f, r in resFull[DEPTH][m][STOP]["byState"].items() if f != DC}
    floor = dict.fromkeys(ORDER, 0)
    for f, n in st_seats.items():
        for p, s in sainte_lague_party(FC_V[f], n).items():
            floor[p] += s
    assert tot(floor) == systems[m]["stv"]["total_off"]
    rt["floorSeats"] = floor
    rt["floor"] = round(out_of_line(floor, FC_OFF), 2)
    # For reference only: the same seats apportioned nationally, with no state totals.
    rt["floorNationalApportionment"] = round(out_of_line(sainte_lague_party(natvotes(False), tot(floor)), FC_OFF), 2)
    # Wasted votes counted at the state (ruled 2026-12-10), from payload seats and first-choice votes.
    seats_of = lambda full, key: {f: {p: r[key].get(p, 0) for p in ORDER} for f, r in full.items()}  # noqa: E731
    rbs = resFull[DEPTH][m][STOP]["byState"]
    for f, r in rbs.items():
        assert tot(r["listSeats"]) == tot(r["stvSeats"]) == r["totalSeats"], (m, f)
    sw = {"listReserve": state_wasted(seats_of(rbs, "listSeats")),
          "stvReserve": state_wasted(seats_of(rbs, "stvSeats")),
          "mmp": state_wasted(seats_of(mmpFull[m][STOP]["byState"], "mmpSeats"))}
    # Reproduce wasted_votes.py's respondent recount (its state-level variants, DC off).
    for k, wk in (("listReserve", "listReserve"), ("stvReserve", "stvReserveStateSurplus")):
        ref = wv["pr_off"][f"{m}|{wk}"]
        assert abs(sw[k]["surplus"] - ref["A_allStateLevel"]) < 0.005 and abs(sw[k]["noSeat"] - ref["B_noSeatInState"]) < 0.005, (m, k)
    ref = wv["pr_off"][f"{m}|mmp"]
    assert abs(sw["mmp"]["surplus"] - ref["A"]) < 0.005 and abs(sw["mmp"]["noSeat"] - ref["B"]) < 0.005, m
    rt["wastedState"] = {k: {a: round(b, 2) for a, b in v.items()} for k, v in sw.items()}
    rt["wastedDistrict"] = {k: {a: round(wv["point"][f"{m}|{k}"][a], 2) for a in ("A", "B", "total")}
                            for k in ("stv", "list", "stvReserve", "listReserve")}
    # List + reserve is the reference for the one definition: it must still read 7.90 / 4.47.
    assert round(sw["listReserve"]["total"], 2) == {"double": 7.90, "triple": 4.47}[m], (m, sw["listReserve"])
    one = stv_reserve_one_definition(m)
    rt["wastedStvReserveOneDefinition"] = {a: round(b, 3) for a, b in one.items()}
    # Strategic MMP: the builder's share-0 run must match the sincere figures above.
    s0 = strat[STOP]["sincere"][m]["dcOff"]
    assert abs(s0["seatsOutOfLine"] - rt["seatsOutOfLine"]["mmp"]) < 0.006, (m, s0, rt["seatsOutOfLine"]["mmp"])
    assert all(abs(s0["wasted"][a] - sw["mmp"][a]) < 0.006 for a in ("surplus", "noSeat", "total")), (m, s0)
    rt["mmpStrategic"] = {f"{shape}|{share}": {"switched": x["switched"], "switchedDcOff": x["switchedDcOff"],
                                               **x[m]["dcOff"]}
                          for shape in ("even", "close") for share in ("10", "25", "50", "100")
                          for x in [strat[STOP][shape][share]]}

# Bundled for the app's House rule table (viz/src/components/house/HouseRuleTable.tsx): the table's figures only.
RULE_TABLE_OUT = BASE / "viz" / "src" / "data" / "houseRuleTable.json"
bundle = {"provenance": "analysis/house_rule_cards/house_rule_card_measures.py (ruleTable block); % of seats or voters, DC off",
          "settings": {"depth": DEPTH, "turnoutStop": int(STOP), "field": "rawMulti", "dc": "off",
                       "mmpSwitch": "close|10 (10% of third-place-or-lower backers, close districts)"}}
for m in MAPS:
    rt = ruleTable[m]
    sw10 = rt["mmpStrategic"]["close|10"]
    bundle[m] = {
        "seatsOutOfLine": {**{k: rt["seatsOutOfLine"][k] for k in ("fptpDrawn", "stv", "stvReserve", "list", "listReserve", "mmp")},
                           "mmpSwitch": sw10["seatsOutOfLine"]},
        "wasted": {"stv": rt["wastedDistrict"]["stv"]["total"], "stvReserve": rt["wastedStvReserveOneDefinition"]["total"],
                   "list": rt["wastedDistrict"]["list"]["total"], "listReserve": rt["wastedState"]["listReserve"]["total"],
                   "mmp": rt["wastedState"]["mmp"]["total"]},
        "gaveUpFirstChoice": sw10["switchedDcOff"],
        "statesWithoutReserve": reserve[m]["statesZeroReserveOff"],
    }
RULE_TABLE_OUT.write_text(json.dumps(bundle, indent=1) + "\n")

results = {"systems": systems, "unrepresented": unrep, "wasted": wasted, "mmp": mmp, "reserve": reserve,
           "ballotLength": ballot, "today": today, "enep": enep, "ruleTable": ruleTable}
OUT_JSON.write_text(json.dumps(results, indent=1, default=str))

def majority_label(pct, lo, hi):
    """research-statistics prevalence table, applied to the largest party's seat share vs the 50% majority line."""
    dist = abs(pct - 50)
    crosses = lo <= 50 <= hi
    side = "low" if pct < 50 else "high"
    if not crosses:
        return f"{'Strong evidence (Clearly' if dist >= 20 else 'Moderate evidence (Likely'} {side}) that the largest party is {'below' if side == 'low' else 'above'} a majority"
    return f"{'Weak (Possibly' if dist >= 7.5 else 'None (Mixed signal'} {side})"


# ── markdown ──────────────────────────────────────────────────────────────────────────
S = systems
LAB = [("fptpDrawn", "FPTP drawn (winner-take-all on the STV districts)"), ("stv", "STV"), ("list", "Party list"),
       ("mmp", "MMP"), ("stvReserve", "STV + reserve"), ("listReserve", "List + reserve")]
L = []
w = L.append
w("# House rule-card measures")
w("")
w("Generated by `analysis/house_rule_cards/house_rule_card_measures.py` (rerunnable; reads payloads only). "
  "Settings: depth top7, turnout stop 5%, field rawMulti. Every figure is DC-off (871 seats double, 1,722 triple) "
  "unless marked DC-in; DC-in appears only where it differs. Payloads built 2026-12-08/09 from the 49,431-respondent "
  "nine-party typology. `docs/AGENT_SUMMARY.md` (generated 2026-12-09 11:11, DC-in) agrees with every payload value "
  "it carries (checked by hand against this script's DC-in values: seats, Gallagher, unrepresented, wasted, MMP tiers, ENPP).")
w("")
w("Uncertainty: the payloads are deterministic counts on one sample. The only intervals the app carries are 95% "
  "bootstrap seat ranges (1,000 re-clustered draws, seed 42, DC-in) for STV, list, STV + reserve and list + reserve; "
  "MMP has none. Gallagher, ENPP, unrepresented and wasted have no interval in any payload, so they carry no signal label "
  "(not quantified; quantifying them needs the per-draw seat vectors, which the bootstrap does not store).")
w("")
RT = ruleTable
w("## 0. House rule table (C4): seats out of line, wasted votes at the state, strategic MMP")
w("")
w("Seats out of line = 0.5 x sum over parties of |seat share - first-choice share| (Loosemore-Hanby), % of seats. "
  "DC off on both sides: payload seats minus DC's (871 / 1,722) against first-choice shares of the DC-off voters "
  "(respondent first choices at turnout 5%, checked against every payload's per-state and national shares to 0.005). "
  "Floor: each state's seats apportioned by Sainte-Lague on that state's first choices, summed nationally. It is the floor "
  "for counts proportional within each state; apportioning the same seats nationally gives "
  f"{RT['double']['floorNationalApportionment']} / {RT['triple']['floorNationalApportionment']}.")
w("")
w("| Measure | Double | Triple |")
w("|---|---:|---:|")
for k, lab in (("fptpDrawn", "FPTP drawn"), ("stv", "STV"), ("stvReserve", "STV + reserve"), ("list", "Party List"),
               ("listReserve", "List + reserve"), ("mmp", "MMP")):
    w(f"| Seats out of line, {lab} | {RT['double']['seatsOutOfLine'][k]} | {RT['triple']['seatsOutOfLine'][k]} |")
w(f"| Seats out of line, floor | {RT['double']['floor']} | {RT['triple']['floor']} |")
for k, lab in (("stvReserve", "STV + reserve"), ("listReserve", "List + reserve"), ("mmp", "MMP")):
    d, t = RT["double"]["wastedState"][k], RT["triple"]["wastedState"][k]
    w(f"| Wasted at the state, {lab} (surplus + no seat) | {d['surplus']} + {d['noSeat']} = {d['total']} | "
      f"{t['surplus']} + {t['noSeat']} = {t['total']} |")
for k, lab in (("stvReserve", "STV + reserve"), ("listReserve", "List + reserve")):
    d, t = RT["double"]["wastedDistrict"][k], RT["triple"]["wastedDistrict"][k]
    w(f"| Wasted at the district, {lab} (section 12) | {d['A']} + {d['B']} = {d['total']} | {t['A']} + {t['B']} = {t['total']} |")
for k, lab in (("stvReserve", "STV + reserve"),):
    d, t = RT["double"]["wastedStvReserveOneDefinition"], RT["triple"]["wastedStvReserveOneDefinition"]
    w(f"| Wasted, {lab}, one definition (ruled 2026-12-10; displayed) | {d['surplus']} + {d['noSeat']} = {d['total']} | "
      f"{t['surplus']} + {t['noSeat']} = {t['total']} |")
w("")
w("One definition for every House row (ruled 2026-12-10): a vote is wasted when it helped elect no one in its district and, "
  "where the rule has a statewide count (reserve, MMP), its first-choice party won no seat in the state; plus over-votes. "
  "STV + reserve under it: no-seat part = ballots that elected none of their top min(seats, 7) choices in the district and whose "
  "first-choice party holds no district or reserve seat in the state; over-vote part = the STV ledger's surplus value that "
  "exhausted (exhausted at a surplus transfer, last seat's surplus, above quota at field collapse, as in the STV row), on ballots "
  "not already wasted. Context: ballots that elected none of their top choices in the district "
  f"{RT['double']['wastedStvReserveOneDefinition']['electedNoneInDistrict']} double / {RT['triple']['wastedStvReserveOneDefinition']['electedNoneInDistrict']} triple; "
  f"first-choice party seatless in the state {RT['double']['wastedStvReserveOneDefinition']['seatlessInState']} / {RT['triple']['wastedStvReserveOneDefinition']['seatlessInState']}; "
  f"over-votes on all ballots {RT['double']['wastedStvReserveOneDefinition']['surplusAll']} / {RT['triple']['wastedStvReserveOneDefinition']['surplusAll']}. "
  "List + reserve is asserted at 7.90 / 4.47 on every run. Bundled for the app: `viz/src/data/houseRuleTable.json`.")
w("")
w("Wasted at the state (ruled 2026-12-10, \"wasted votes are counted where the vote counts\"): surplus = first-choice votes "
  "above seats x V/T for each party seated in the state (T the state's seats, district plus reserve); no seat = first-choice "
  "votes for a party holding no seat anywhere in the state. Seats from `houseReserve.json` / `houseMmp.json` `byState`; "
  "both parts reproduce `wasted_votes.py`'s respondent recount (`A_allStateLevel`, `B_noSeatInState`). STV + reserve is "
  "measured on first choices because the reserve's Sainte-Lague runs on first choices.")
w("")
w("Strategic MMP (`houseMmpStrategic.json`, turnout 5%): switched = % of all voters who gave up their first choice; "
  "seats out of line against sincere first choices, DC off; wasted at the state on the counted vote (no seat = the counted "
  "party holds no seat in the state; the first-choice reading is `noSeatFirstChoice`).")
w("")
w("| Setting | Switched | Out of line double | Out of line triple | Wasted double | Wasted triple | First choice seatless, double / triple |")
w("|---|---:|---:|---:|---:|---:|---:|")
w(f"| Sincere | 0 | {RT['double']['seatsOutOfLine']['mmp']} | {RT['triple']['seatsOutOfLine']['mmp']} | "
  f"{RT['double']['wastedState']['mmp']['total']} | {RT['triple']['wastedState']['mmp']['total']} | "
  f"{RT['double']['wastedState']['mmp']['noSeat']} / {RT['triple']['wastedState']['mmp']['noSeat']} |")
for key in RT["double"]["mmpStrategic"]:
    d, t = RT["double"]["mmpStrategic"][key], RT["triple"]["mmpStrategic"][key]
    w(f"| {key.replace('|', ' ')}% | {d['switchedDcOff']} | {d['seatsOutOfLine']} | {t['seatsOutOfLine']} | "
      f"{d['wasted']['total']} | {t['wasted']['total']} | {d['wasted']['noSeatFirstChoice']} / {t['wasted']['noSeatFirstChoice']} |")
w("")
w("## 1-2. Gallagher index and effective number of parties on seats")
w("")
w("| Rule | Gallagher double | Gallagher triple | ENPP double | ENPP triple |")
w("|---|---:|---:|---:|---:|")
w(f"| Today's House (2024, 435 seats, 2 parties) | not available | n/a | {today['enpp']:.2f} | n/a |")
for k, lab in LAB:
    d, t = S["double"][k], S["triple"][k]
    w(f"| {lab} | {d['gallagher']} | {t['gallagher']} | {d['enpp_off']} (DC-in {d['enpp_in']}) | {t['enpp_off']} (DC-in {t['enpp_in']}) |")
w("")
w(f"- Gallagher values are the payload keys the app displays: `houseDepthNational.json` / `housePartyList.json` "
  "`national.gallagher.{stv,list,fptp}`, `houseMmpNational.json` `gallagher.mmp`, `houseReserveNational.json` "
  "`{stv,list}.gallagher`. The app does not adjust Gallagher for DC (`dcHouse.ts`: \"Gallagher indices ... stay as built\"), "
  "so the DC-off display equals the DC-in payload. Recomputed with DC's seats removed (vote shares still DC-in): "
  + ", ".join(f"{lab} {S['double'][k]['gallagherDcOffRecomputed']}/{S['triple'][k]['gallagherDcOffRecomputed']}" for k, lab in LAB)
  + f" (double/triple); the largest move is {max(abs(S[m][k]['gallagherDcOffRecomputed'] - S[m][k]['gallagher']) for m in MAPS for k, _ in LAB):.2f}.")
w("- District-tier-only Gallagher (the tier before compensation): MMP's 436 real districts "
  f"{mmp['double']['gallagherDistrictOnly']}; STV + reserve district tier {reserve['double']['gallagherDistrictOnly']['stv']} "
  f"double / {reserve['triple']['gallagherDistrictOnly']['stv']} triple; list + reserve district tier "
  f"{reserve['double']['gallagherDistrictOnly']['list']} / {reserve['triple']['gallagherDistrictOnly']['list']}.")
w("- \"FPTP (drawn)\" (`gallagher.fptp`, labelled \"FPTP (drawn)\" and \"Winner-take-all\" in the app) is the plurality party "
  "taking every seat in each simulated multi-member district. It is not today's House. Today's FPTP has no national "
  "Gallagher in any payload: `fptpDisproportionality.json` holds per-state GOP/DEM vote percentages and seats "
  f"({today['states']} states, {today['seats']} seats, GOP {today['gop']} / DEM {today['dem']}; its proportional "
  f"counterfactual is GOP {today['gopPrSeats']} / DEM {today['demPrSeats']}) but no vote totals to weight states by.")
w(f"- ENPP is Laakso-Taagepera, 1/sum(s_i^2), on national seat counts. Effective parties on first-choice votes: {enep}. "
  "`houseEnpp.json` (6.11, STV double DC-in) matches the recompute but no app file imports it.")
w("")
w("## 3. Unrepresented voters (% of turnout-weighted voters)")
w("")
w("Representation definition (ruled 2026-10-27): first-choice party (list, MMP) or highest-ranked party on the ballot (STV) "
  "holds a seat in the voter's own district or a reserve/top-off seat in their state. All rates are as built (DC-in voters); "
  "the app does not adjust them for DC.")
w("")
w("| Rule | Double | Triple | Key |")
w("|---|---:|---:|---|")
U = unrep
rows = [
    ("Today's House", "35.8", "n/a", "hard-coded `CURRENT_UNREPRESENTED = 35.8` in PartyListView.tsx, ReserveView.tsx, HouseTab.tsx, OverviewTab.tsx; no payload or script writes it"),
    ("STV, candidate-level card (none of top min(seats, 7) candidates won)", U["double"]["stv_candidate_card"], U["triple"]["stv_candidate_card"], "`housePartyList.json` `national.unrepresented.stv`"),
    ("STV, party-level (chart, representation definition)", U["double"]["stv_chart_partyLevel"], U["triple"]["stv_chart_partyLevel"], "`houseRepByRank.json` `stv.top7.<map>.5.off.ALL[-1]`"),
    ("STV, first-choice party won no seat in district (card sub-line)", U["double"]["stv_firstChoiceShutOut"], U["triple"]["stv_firstChoiceShutOut"], "`national.firstPartyShutOut.stv`"),
    ("Party list", U["double"]["list"], U["triple"]["list"], "`national.unrepresented.list` (= chart `list.<map>.5.off.ALL[-1]`)"),
    ("MMP", U["double"]["mmp"], U["triple"]["mmp"], "`houseMmpNational.json` `unrepresented` (= chart `mmp.<map>.5.ALL[-1]`)"),
    ("STV + reserve, ballot-path card", U["double"]["stvReserve_ballotPath_card"], U["triple"]["stvReserve_ballotPath_card"], "`houseReserveNational.json` `stv.ballotPathUnrep` (ReserveView shows this)"),
    ("STV + reserve, party-level (chart)", U["double"]["stvReserve_chart_partyLevel"], U["triple"]["stvReserve_chart_partyLevel"], "`houseRepByRank.json` `stv.top7.<map>.5.on.ALL[-1]`"),
    ("STV + reserve, first-choice party has no district or reserve seat", U["double"]["stvReserve_firstChoice"], U["triple"]["stvReserve_firstChoice"], "`stv.unrepresented` (district tier alone: " + f"{U['double']['stvReserve_districtOnly']} / {U['triple']['stvReserve_districtOnly']})"),
    ("List + reserve", U["double"]["listReserve"], U["triple"]["listReserve"], "`list.unrepresented` (= chart; district tier alone: " + f"{U['double']['listReserve_districtOnly']} / {U['triple']['listReserve_districtOnly']})"),
]
for r in rows:
    w(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
w("")
w("Share of all voters represented only by a state-tier seat (chart segment): " + "; ".join(
    f"{k} {U['double']['chart_stateTierOnly'][k]} double / {U['triple']['chart_stateTierOnly'][k]} triple"
    for k in ("stvReserve", "listReserve", "mmp")) + ". MMP's district tier alone represents "
    f"{rep['mmp']['double'][STOP]['ALL'][0]}% of voters.")
w("")
w("## 4. Seats by party, largest party, majority")
w("")
for m in MAPS:
    w(f"### {m.capitalize()} map (DC-off total {S[m]['stv']['total_off']}, majority {S[m]['stv']['majority_off']}; DC-in {S[m]['stv']['total_in']}, majority {S[m]['stv']['majority_in']})")
    w("")
    w("| Party | Vote % | " + " | ".join(lab.split(" (")[0] for _, lab in LAB) + " |")
    w("|---|---:|" + "---:|" * len(LAB))
    for p in ORDER:
        w(f"| {p} | {S[m]['voteShare'][p]} | " + " | ".join(str(S[m][k]['off'].get(p, 0)) for k, _ in LAB) + " |")
    w("| Total | | " + " | ".join(str(S[m][k]["total_off"]) for k, _ in LAB) + " |")
    w("")
    for k, lab in LAB:
        big, n, pct = S[m][k]["largest_off"]
        line = f"- {lab}: largest party {big} {n} of {S[m][k]['total_off']} ({pct}%); single-party majority: {'yes' if S[m][k]['anyMajority_off'] else 'no'}."
        if "largestRange" in S[m][k]:
            r = S[m][k]["largestRange"]
            line += (f" Bootstrap 95% range for {big} {r['lo']}-{r['hi']} seats of {S[m][k]['total_in']} DC-in "
                     f"({r['loPct']}-{r['hiPct']}%); highest upper bound of any party reaches a majority: "
                     f"{'yes' if r['anyPartyHiAtMajority'] else 'no'}. Signal: {majority_label(pct, r['loPct'], r['hiPct'])}.")
        else:
            line += " No bootstrap range in any payload (not quantified)."
        w(line)
    w("")
w("DC's seats removed (`dcHouseSeats.json`, top7/5): STV double LBR 1, PRG 1; list double LBR 1, PRG 1; MMP double PRG 1 (district), LBR 1 (top-off); "
  "reserve double LBR 1, PRG 1 (both district tier; DC has no reserve seats). Triple: STV CUP, LBR, PRG, STY 1 each; list CUP, DSA, LBR, PRG; "
  "MMP PRG (district) plus CUP, DSA, LBR (top-off). Drawn FPTP: DC's 2 (double) / 4 (triple) seats to its plurality party, "
  + DC_PLUR + ".")
w("")
w("## 5. Seat share minus vote share (pp, DC-off seats against DC-in vote shares)")
w("")
for m in MAPS:
    w(f"### {m.capitalize()}")
    w("")
    w("| Party | Vote % | STV | List | MMP | STV seats minus List seats |")
    w("|---|---:|---:|---:|---:|---:|")
    for p in ORDER:
        d = S[m]["stv"]["off"].get(p, 0) - S[m]["list"]["off"].get(p, 0)
        w(f"| {p} | {S[m]['voteShare'][p]} | {S[m]['stv']['gap_off'][p]:+.2f} | {S[m]['list']['gap_off'][p]:+.2f} | "
          f"{S[m]['mmp']['gap_off'][p]:+.2f} | {d:+d} |")
    w("")
    diffs = {p: S[m]["stv"]["off"].get(p, 0) - S[m]["list"]["off"].get(p, 0) for p in ORDER}
    gain = sorted(diffs.items(), key=lambda x: -x[1])
    w(f"STV relative to list, most gained: {', '.join(f'{p} {v:+d}' for p, v in gain[:3])}; most lost: "
      f"{', '.join(f'{p} {v:+d}' for p, v in gain[::-1][:3])}.")
    if (m, "stv") in boot:
        w("Resolution check: the STV and list bootstrap ranges per party are " + ", ".join(
            f"{p} {S[m]['stv']['seatRanges'][p][0]}-{S[m]['stv']['seatRanges'][p][1]} / {S[m]['list']['seatRanges'][p][0]}-{S[m]['list']['seatRanges'][p][1]}"
            for p in ORDER) + f" (STV / list, DC-in). The STV-minus-list difference is smaller than the narrower of the two range widths for "
            f"{sum(abs(diffs[p]) < min(np.ptp(S[m]['stv']['seatRanges'][p]), np.ptp(S[m]['list']['seatRanges'][p])) for p in ORDER)} of 9 parties, "
            "but the two ranges come from the same resamples and are correlated, so their overlap does not test the difference. "
            "P(STV > list) per party is not quantified: it needs per-draw paired seat vectors, which the bootstrap payloads do not keep.")
    w("")
w("## 6. Wasted votes")
w("")
w("| Measure | Double | Triple |")
w("|---|---:|---:|")
for key, lab in (("list", "List wasted (`national.wasted.list`)"), ("stv", "STV wasted (`national.wasted.stv`)"),
                 ("fptpDrawn", "Drawn FPTP wasted (`national.wasted.fptp`)"),
                 ("excessList", "List over-quota surplus (`national.excess.list`)"),
                 ("excessStv", "STV over-quota surplus (`national.excess.stv`)"),
                 ("excessMmp", "MMP over-quota surplus (`houseMmpNational.json` `excess`)")):
    w(f"| {lab} | {wasted['double'][key]} | {wasted['triple'][key]} |")
w("")
w("Definitions (`build_house_partylist.py`, docstring and lines ~205-222): list wasted = votes for parties that won no seat in "
  "the district + each seated party's votes above seats x Hare quota (V/S). STV wasted is not counted from the STV run: it is set to "
  "one Droop quota per district, V/(S+1), described in the code as the structural floor any Droop STV strands. STV `excess` is the "
  "constant 0.0 (\"STV transfers its surplus\"), also set, not measured. Drawn-FPTP wasted = every vote not for the district's plurality "
  "party. MMP has no `wasted` key; its `excess` is surplus above seats x Hare quota at the state level (votes for seatless parties are "
  "not included). Reserve payloads have no wasted or excess key. No House component reads `wasted` (it is typed in PartyListView.tsx "
  "but not rendered); the displayed card is `excess`, against a hard-coded today's House 14.2 (`CURRENT_SURPLUS`, no payload source).")
w("")
w("## 7. MMP")
w("")
for m in MAPS:
    x = mmp[m]
    w(f"- {m.capitalize()}: {x['districtOff']} district seats + {x['topoffOff']} top-off = {x['districtOff'] + x['topoffOff']} "
      f"(DC-in {x['districtIn']} + {x['topoffIn']}). Overhang {x['overhangOff']} seats (DC has 0), in "
      f"{x['statesWithOverhangOff']} of {x['statesOff']} states.".replace("Overhang 1 seats", "Overhang 1 seat"))
w(f"- Double overhang by state: {', '.join(f'{a} {n}' for a, n in mmp['double']['overhangByState'])}. Triple: "
  f"{', '.join(f'{a} {n}' for a, n in mmp['triple']['overhangByState'])}.")
w("- District seats by party, double DC-off: " + ", ".join(f"{p} {mmp['double']['districtSeatsOff'].get(p, 0)}" for p in ORDER)
  + ". Top-off: " + ", ".join(f"{p} {mmp['double']['topoffSeatsOff'].get(p, 0)}" for p in ORDER) + ". (District tier is identical on both maps.)")
w("- Overhang handling (`build_house_mmp.py` docstring and `sainte_lague()`): each state's total is fixed at its Wyoming-rule size; there are "
  "no leveling seats and the chamber does not grow. Top-off seats are awarded one at a time by Sainte-Lague quotient votes/(2s+1) with s "
  "seeded at district wins, so a party already holding more district seats than its vote justifies never wins a top-off seat and the "
  "other parties split a smaller pool. Overhang is reported as district wins above the party's Hare/largest-remainder entitlement over "
  "the full state delegation. The docstring's \"~39 seats of overhang at double\" is stale; the payload says 23.")
w("- District vote: no separate vote. One ballot, the voter's first choice (argmax posterior), decides both the plurality contest in "
  "the voter's real 119th-Congress district (`cd119`) and the state top-off.")
w("")
w("## 8. Reserve tier")
w("")
for m in MAPS:
    x = reserve[m]
    w(f"- {m.capitalize()}: {x['reserveSeatsOff']} reserve seats of {x['totalOff']} ({x['reserveSeatsOff'] / x['totalOff'] * 100:.1f}%), "
      f"{x['districtSeatsOff']} district seats (DC-in {x['districtSeatsIn']}; DC has no reserve). "
      f"{x['statesZeroReserveOff']} of {x['statesOff']} states get zero reserve seats ({x['reserveShareOfZeroReserveStatesSeatsOff']} seats sit in those states); "
      f"{x['statesWithReserveOff']} have a reserve.")
    w(f"  District magnitude, reserve off: {x['baseDistrictsOff']} districts, mean {x['baseMeanMagOff']}, median {x['baseMedianMagOff']}, "
      f"range {x['baseMagRangeOff'][0]}-{x['baseMagRangeOff'][1]} (DC-in {x['baseDistrictsIn']} districts, mean {x['baseMeanMagIn']}). "
      f"Reserve on: {x['resDistrictsOff']} districts, mean {x['resMeanMagOff']}, median {x['resMedianMagOff']}, range "
      f"{x['resMagRangeOff'][0]}-{x['resMagRangeOff'][1]} (DC-in {x['resDistrictsIn']}, mean {x['resMeanMagIn']}).")
    w(f"  Reserve seats by party, STV + reserve: " + ", ".join(f"{p} {x['reserveSeatsByParty']['stv'].get(p, 0)}" for p in ORDER)
      + "; list + reserve: " + ", ".join(f"{p} {x['reserveSeatsByParty']['list'].get(p, 0)}" for p in ORDER) + ".")
w("- Allocation (`draw_geographic_districts.py` lines 188-192, 590-593; `build_house_reserve.py`): a state with at least 10 seats "
  "carves round(0.20 x its seats) into a statewide reserve and redraws its districts on the rest; states under 10 seats have no reserve. "
  "The chamber does not grow. Reserve seats go by Sainte-Lague on the state's first-choice vote, seeded with each party's district wins "
  "(STV district wins for STV + reserve, list district wins for list + reserve), so compensation is per state and overhang is absorbed "
  "inside the state's fixed total. The reserve runs on its own redrawn district map, not the base map.")
w("")
w("## 9. STV ballot length (candidates per district)")
w("")
w("Not in any displayed payload. Read from the runner output `data/outputs/<tree>_turnout_l5_top7/house/stv_results_by_district.csv` "
  "column `n_candidates` (the same run the payloads read; per-district STV seats checked equal to `housePartyList.json`).")
w("")
w("| Map | Districts | Mean | Median | Range | Seat-weighted mean | DC-in mean |")
w("|---|---:|---:|---:|---:|---:|---:|")
for m, b in ballot.items():
    w(f"| {m} | {b['districtsOff']} | {b['meanOff']} | {b['medianOff']:g} | {b['minOff']}-{b['maxOff']} | {b['seatWeightedMeanOff']} | {b['meanIn']} |")
w("")
w("## 10. Party list mechanics")
w("")
w("- Closed lists at party level: `build_house_partylist.py` allocates seats to parties only (`listElected` holds party codes; no "
  "candidates, no within-list preference). Votes are first choices (argmax posterior), one ballot per voter. Sainte-Lague per "
  "district, no legal threshold, no state or national compensation (without the reserve).")
for m in MAPS:
    x = reserve[m]
    w(f"- {m.capitalize()}: median district magnitude {x['baseMedianMagOff']} (mean {x['baseMeanMagOff']}, {x['baseDistrictsOff']} districts DC-off). "
      f"Smallest district vote share that won a list seat: not available (district vote shares are not in `housePartyList.json`; "
      f"only the per-state `voteShare`). Formula reference, not measured: Taagepera's effective threshold 75%/(M+1) at the median M = {x['taageperaThresholdAtMedianM']}%.")
w("")
# ── 11. MMP district tier: third-place voters and spoiler margins ──────────────────────
mmp_d = mmpFull["double"][STOP]["districts"]
mmp_fields = sorted({k for st_ in mmp_d.values() for v in st_.values() for k in v})
n_mmp_d_off = sum(len(v) for f, v in mmp_d.items() if f != DC)
results["mmpDistrictFields"] = mmp_fields
OUT_JSON.write_text(json.dumps(results, indent=1, default=str))
w("## 11. MMP district tier: voters whose party runs third or lower, and margins")
w("")
w(f"- Not available. `houseMmp.json` `<map>.5.districts` holds {n_mmp_d_off} district rows DC-off (436 DC-in), each with only "
  f"{', '.join('`' + f + '`' for f in mmp_fields)}. It has no per-party district vote shares, no runner-up and no margin, so these "
  "cannot be read from the MMP payloads: the share of voters whose first-choice party finishes third or lower (overall or by party), "
  "the count of districts where third-and-lower parties' votes exceed the winner's margin over the runner-up, or how many of those "
  "winners' parties are at or above their statewide entitlement. `houseMmpNational.json` carries national blocks only.")
w("- Overhang is reported per state (`byState.<fips>.overhang`; 23 seats in 19 states, double), not per district. The payload does not "
  "say which district seat is the overhang seat.")
w("- The script that has the per-district party votes: `pipeline/build_house_mmp.py`. Inside `main()` it builds each district's "
  "turnout-weighted first-choice vote vector `h` (from `cd119` and the typology) and the state's Hare entitlement `ent`, but writes only "
  "`winner` and `winnerShare` per district.")
w("")
# Section 12 comes from wasted_votes.py (it reruns the STV count, so it is not rerun here); keep its last output.
frag = Path(__file__).with_name("wasted_votes_section.md")
OUT_MD.write_text("\n".join(L) + "\n" + ("\n" + frag.read_text() if frag.exists() else ""))
print(f"wrote {OUT_JSON}\nwrote {OUT_MD}")
