#!/usr/bin/env python3
"""
build_house_mmp_strategic.py
----------------------------
Single-vote MMP with strategic district voting (docs/framework.md, "Mechanical effect only";
viz/DECISIONS.md 2026-12-09, "Single-vote MMP gets a strategic-voting range").

The sincere MMP (build_house_mmp.py, left untouched) gives each voter one first choice that decides
both the plurality race in their real 119th-Congress district and their state's top-off. Here a
share of voters whose first-choice party finishes third or lower in their own district, on the
sincere count, vote instead for whichever of that district's top two (sincere count) they rank
higher on the hybrid ballot (pipeline/hybrid_ballots.party_order: own party first, the rest by
pooled Mahalanobis distance, geometry from the saved typology). With one vote the switch moves
their vote in the district race AND in the state top-off. Viability is read once from the sincere
count; there is no iteration.

Who switches, as a probability p_i per eligible voter, applied as a fractional weight (expected
values, no random draws, so every result is deterministic):
  even    p_i = share.
  close   w_i = (r_k - s_i) * (1 - m_k), with s_i the voter's own party's district vote share,
          r_k the district's second-place share, m_k the winner's margin over second (all in
          [0, 1], sincere count). p_i = min(1, c * w_i), with c solved so the turnout-weighted
          mean of p_i over every eligible voter nationally equals the share. Solved per turnout
          stop; the district tier is the same 436 districts on both maps, so c is too.
  At 100 both shapes are p_i = 1 for every eligible voter.
"Turnout-weighted" is the vote weight itself: commonpostweight x the turnout multiplier at the
stop. Eligibility, calibration and every national figure count DC as a state, like every other
House payload; the app drops DC's rows (viz/src/lib/dcHouse.ts).

Counting is build_house_mmp's, line for line: district winner = argmax of the district tally
(ties to the lower cluster id), top-off by its sainte_lague seeded at district wins over the
fixed Wyoming-rule delegation, overhang against its hare_lr entitlement, Gallagher against the
counted vote. Unrepresented and soft coverage keep the sincere payload's definitions (first-choice
party, `build_house_mmp.py`), applied to the strategic seats. At share 0 this code path must
reproduce viz/public/data/houseMmp.json exactly (seats, overhang, district winners, vote shares,
Gallagher, coverage) at every turnout stop and map; the build asserts it.

Disproportionality is also measured against voters' sincere first choices (framework, "Plurality is
where the app models a response to the rule"; viz/DECISIONS.md 2026-12-10): a switched vote counts
for the party it went to, so Gallagher on the counted vote reads the switch as agreement. The
first-choice vote is the share-0 count at the same turnout stop. That index is what the app shows;
the counted-vote index stays alongside it.

Provenance (CES 2024, 49,431-respondent nine-party typology):
  data/processed/typology_cluster_assignments.csv  posteriors, commonpostweight, inputstate
  data/processed/efa_factor_scores.csv             raw FS_RT/TR/SO/PC for the hybrid ranking (joined on caseid)
  data/processed/turnout_propensity.csv            turnout_cluster (row-aligned)
  data/processed/voter_county_fips.csv             cd119 (row-aligned)
  pipeline/stv_config.STATE_POPS, LP_PER_SEAT(_TRIPLE)  Wyoming-rule delegation sizes
  viz/public/data/houseMmp.json                    read only, for the share-0 check

Deterministic; no random draws (seed 42 kept by convention).

Output: viz/public/data/houseMmpStrategic.json (lazy-loaded by the House tab's MMP view)
  meta                  parties (index order for every array and winner string), shares,
                        shapes, stops, maps, districts {fips: [district keys in winner order]}
  <stop>.<shape>.<share>
    eligible, switched  % of all voters (turnout-weighted) eligible to switch, and switching
    winners             {fips: one digit per district, index into meta.parties}
    voteShare           {fips: [% of the state's counted vote per party]}
    <map>.national      the MmpNational block, same fields as houseMmp.json, plus
                        gallagher.sincere {mmp, districtOnly}: the same seats against first-choice
                        shares (national, DC in, like gallagher.mmp/districtOnly)
    <map>.topoff        {fips: [top-off seats per party]}
    <map>.overhang      {fips: seats}, states with overhang only
    <map>.dcOff         DC's voters and seats dropped (871 / 1,722 seats): seatsOutOfLine, the
                        Loosemore-Hanby index 0.5 x sum |seat share - first-choice share| in %, and
                        wasted {surplus, noSeat, total, noSeatFirstChoice}, state level as for sincere
                        MMP (see count())
    switchedDcOff       `switched` over DC-off voters (calibration of `close` stays DC-in)
  <stop>.sincere.<map>.dcOff  the same measures for the sincere count (share 0)
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
np.random.seed(SEED)

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from build_house_mmp import (CD_PATH, OUT_PATH as MMP_JSON, PARTS, PROB_COLS, TURNOUT_PATH,  # noqa: E402
                             TYPO_PATH, WYOMING, as_party_map, gallagher, hare_lr, sainte_lague)
from hybrid_ballots import FACTOR_COLS, party_order  # noqa: E402
from party_codes import CLUSTER_TO_PARTY, LEFT_RIGHT, PARTY_TO_CLUSTER  # noqa: E402
from run_house_canonical import assign_density_tiers  # noqa: E402
from stv_config import FIPS_TO_ABBR, STATE_POPS  # noqa: E402

EFA_PATH = BASE / "data" / "processed" / "efa_factor_scores.csv"
OUT_PATH = BASE / "viz" / "public" / "data" / "houseMmpStrategic.json"
SHARES = [10, 25, 50, 100]
SHAPES = ["even", "close"]
ORDER = [PARTY_TO_CLUSTER[p] for p in LEFT_RIGHT]  # payload index -> cluster id
DC_FIPS = 11


def solve_close(weight: np.ndarray, closeness: np.ndarray, share: float) -> np.ndarray:
    """p = min(1, c * closeness) with the weight-averaged p equal to `share`, c by bisection.
    `weight` and `closeness` cover eligible voters only."""
    if share >= 1.0:
        return np.ones_like(closeness)
    reach = weight[closeness > 0].sum() / weight.sum()
    assert share < reach, f"share {share} unreachable: only {reach:.4f} of eligible weight has closeness > 0"
    mean = lambda c: (weight * np.minimum(1.0, c * closeness)).sum() / weight.sum()  # noqa: E731
    lo, hi = 0.0, 1.0
    while mean(hi) < share:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mean(mid) < share:
            lo = mid
        else:
            hi = mid
    p = np.minimum(1.0, hi * closeness)
    assert abs(mean(hi) - share) < 1e-9, mean(hi)
    return p


def count(w, p, fc, tgt, P, inputstate, states, cds_by_state, idx_by_cd, tier_of_cd, targets,
          first_choice_V=None, first_choice_V_off=None):
    """One election: build_house_mmp.main's per-stop loop with each voter's weight split
    w*(1-p) to their first choice and w*p to their switch target. At p = 0 the moved term adds
    exactly 0.0, so the arithmetic is the sincere builder's. With `first_choice_V` (national
    first-choice votes per cluster), each map's Gallagher block also gets `sincere`: the seats
    against those shares. With `first_choice_V_off` (the same, DC's voters dropped), each map
    also gets `dcOff` (DC's voters and seats dropped):
      seatsOutOfLine  0.5 x sum |seat share - first-choice share| (Loosemore-Hanby), %
      wasted          state level, as for sincere MMP (analysis/house_rule_cards/wasted_votes.py):
                      surplus = counted votes above seats x V/T per seated party; noSeat = counted
                      votes for a party holding no seat in the voter's state; % of voters.
                      noSeatFirstChoice: voters whose first-choice party holds no seat in the state."""
    w_own, w_mov = w * (1.0 - p), w * p
    winners, vote_share = {}, {}
    nat_V = np.zeros(10)
    nat_dist = np.zeros(10, dtype=int)
    per_state = {}
    dist_tiers = {t: np.zeros(10, int) for t in ("urban", "suburban", "rural")}
    won_own = np.zeros(len(fc), dtype=bool)
    for f in states:
        m = inputstate == f
        V = np.array([w_own[m & (fc == k)].sum() + w_mov[m & (tgt == k)].sum() for k in range(10)])
        dist = np.zeros(10, dtype=int)
        codes = []
        for key in cds_by_state[f]:
            i = idx_by_cd[key]
            h = np.array([w_own[i][fc[i] == k].sum() + w_mov[i][tgt[i] == k].sum() for k in range(10)])
            k_win = int(h.argmax())
            won_own[i] = fc[i] == k_win
            dist[k_win] += 1
            dist_tiers[tier_of_cd[key]][k_win] += 1
            codes.append(str(ORDER.index(k_win)))
        fips = f"{f:02d}"
        winners[fips] = "".join(codes)
        vote_share[fips] = [round(float(V[k] / V.sum() * 100), 2) for k in ORDER]
        nat_V += V
        nat_dist += dist
        per_state[f] = (V, dist, m)

    out = {}
    for wyo in WYOMING:
        nat_top = np.zeros(10, dtype=int)
        nat_over = 0
        nat_shut = nat_w = nat_scov = nat_surp = nat_totV = 0.0
        topoff, overhang = {}, {}
        off_seats = np.zeros(10, dtype=int)
        off_w = off_surp = off_noseat = off_noseat_fc = 0.0
        for f in states:
            V, dist, m = per_state[f]
            target = targets[wyo][f]
            top = sainte_lague(V, target - int(dist.sum()), dist)
            seats = dist + top
            over = int(np.maximum(dist - hare_lr(V, target), 0).sum())
            sw = w[m]
            shut = float(sw[~won_own[m] & (top[fc[m]] == 0)].sum())
            scov = float((P[m][:, seats > 0].sum(1) * sw).sum())
            totV = float(V.sum())
            quota = totV / target if target else 0.0
            surplus = sum(max(0.0, V[k] - seats[k] * quota) for k in range(10) if seats[k] > 0)
            nat_top += top; nat_over += over
            nat_shut += shut; nat_w += float(sw.sum()); nat_scov += scov
            nat_surp += surplus; nat_totV += totV
            if first_choice_V_off is not None and f != DC_FIPS:
                off_seats += seats
                off_w += float(sw.sum())
                off_surp += surplus
                off_noseat += float((w_own[m] * (seats[fc[m]] == 0)).sum() + (w_mov[m] * (seats[tgt[m]] == 0)).sum())
                off_noseat_fc += float(sw[seats[fc[m]] == 0].sum())
            fips = f"{f:02d}"
            topoff[fips] = [int(top[k]) for k in ORDER]
            if over:
                overhang[fips] = over
        total = int(nat_dist.sum() + nat_top.sum())
        vs = nat_V / nat_V.sum()
        mmp = nat_dist + nat_top
        gal = {
            "mmp": round(gallagher(vs, mmp / total), 2),
            "districtOnly": round(gallagher(vs, nat_dist / int(nat_dist.sum())), 2),
        }
        if first_choice_V is not None:
            vs_fc = first_choice_V / first_choice_V.sum()
            gal["sincere"] = {
                "mmp": round(gallagher(vs_fc, mmp / total), 2),
                "districtOnly": round(gallagher(vs_fc, nat_dist / int(nat_dist.sum())), 2),
            }
        out[wyo] = {
            "national": {
                "totalSeats": total,
                "districtTotal": int(nat_dist.sum()),
                "topoffTotal": int(nat_top.sum()),
                "voteShare": as_party_map(vs * 100, rnd=2),
                "districtSeats": as_party_map(nat_dist, cast=int),
                "topoffSeats": as_party_map(nat_top, cast=int),
                "mmpSeats": as_party_map(mmp, cast=int),
                "overhang": nat_over,
                "unrepresented": round(nat_shut / nat_w * 100, 2),
                "softCoverage": round(nat_scov / nat_w * 100, 2),
                "excess": round(nat_surp / nat_totV * 100, 2) if nat_totV else 0.0,
                "gallagher": gal,
                "districtTiers": {t: as_party_map(v, cast=int) for t, v in dist_tiers.items()},
            },
            "topoff": topoff,
            "overhang": overhang,
        }
        if first_choice_V_off is not None:
            fc_off = first_choice_V_off / first_choice_V_off.sum()
            surp, noseat = off_surp / off_w * 100, off_noseat / off_w * 100
            out[wyo]["dcOff"] = {
                "totalSeats": int(off_seats.sum()),
                "seatsOutOfLine": round(float(0.5 * np.abs(off_seats / off_seats.sum() - fc_off).sum() * 100), 2),
                "wasted": {"surplus": round(surp, 2), "noSeat": round(noseat, 2), "total": round(surp + noseat, 2),
                           "noSeatFirstChoice": round(off_noseat_fc / off_w * 100, 2)},
            }
    return winners, vote_share, out


def check_sincere(stop: int, winners: dict, vote_share: dict, blocks: dict, sincere: dict,
                  cds_by_state: dict) -> None:
    """The share-0 run must reproduce houseMmp.json at this stop on both maps."""
    for wyo, blk in blocks.items():
        ref = sincere[wyo][str(stop)]
        assert blk["national"] == ref["national"], (wyo, stop, blk["national"], ref["national"])
        for fips, st in ref["byState"].items():
            keys = cds_by_state[int(fips)]
            got = {k: LEFT_RIGHT[int(c)] for k, c in zip(keys, winners[fips])}
            assert got == {k: d["winner"] for k, d in ref["districts"][fips].items()}, (wyo, stop, fips)
            top = {LEFT_RIGHT[j]: n for j, n in enumerate(blk["topoff"][fips]) if n}
            assert top == st["topoffSeats"], (wyo, stop, fips)
            assert blk["overhang"].get(fips, 0) == st["overhang"], (wyo, stop, fips)
            vs = {LEFT_RIGHT[j]: v for j, v in enumerate(vote_share[fips]) if v}
            assert vs == st["voteShare"], (wyo, stop, fips)


def main():
    t0 = time.perf_counter()
    typ = pd.read_csv(TYPO_PATH)
    N = len(typ)
    P = typ[PROB_COLS].values.astype(np.float64)
    fc = P.argmax(axis=1)
    cpw = typ["commonpostweight"].values.astype(np.float64)
    inputstate = typ["inputstate"].astype(int).values
    tp = pd.read_csv(TURNOUT_PATH)
    assert len(tp) == N, "turnout rows misaligned"
    t = tp["turnout_cluster"].values.astype(np.float64)
    cds = pd.read_csv(CD_PATH)
    assert len(cds) == N, "voter_county_fips rows misaligned"
    cd_num = cds["cd119"].astype(int).values
    cd_key = np.array([f"{s:02d}-{d:02d}" for s, d in zip(inputstate, cd_num)])
    efa = pd.read_csv(EFA_PATH).set_index("caseid").loc[typ["caseid"]]
    order = party_order(P, efa[FACTOR_COLS].values.astype(np.float64), efa["commonpostweight"].values)
    pos = np.empty_like(order)
    pos[np.arange(N)[:, None], order] = np.arange(order.shape[1])[None, :]  # pos[n, k] = ballot position of slot k

    states = sorted(STATE_POPS.keys())
    cds_by_state = {f: sorted(set(cd_key[inputstate == f])) for f in states}
    idx_by_cd = {k: np.where(cd_key == k)[0] for k in np.unique(cd_key)}
    # Density tiers exactly as build_house_mmp assigns them.
    cd_resp = {key: len(idx_by_cd[key]) for key in idx_by_cd}
    tier_of_cd: dict[str, str] = {}
    for f in states:
        keys = cds_by_state[f]
        sorted_keys = sorted(keys, key=lambda k: cd_resp.get(k, 0), reverse=True)
        for key, tier in zip(sorted_keys, assign_density_tiers([1] * len(keys), f)):
            tier_of_cd[key] = tier.lower()
    targets = {wyo: {f: max(1, round(STATE_POPS[f] / pps)) for f in states} for wyo, pps in WYOMING.items()}
    sincere = json.loads(MMP_JSON.read_text())

    out = {"meta": {
        "parties": list(LEFT_RIGHT), "shares": SHARES, "shapes": SHAPES, "stops": PARTS,
        "maps": list(WYOMING),
        "districts": {f"{f:02d}": cds_by_state[f] for f in states},
    }}
    for stop in PARTS:
        lam = stop / 100.0
        w = cpw * (t + lam * (1.0 - t))

        # Sincere district tallies: top two, eligibility, switch target, closeness weight.
        k_win = np.empty(N, dtype=int); k_run = np.empty(N, dtype=int)
        s_own = np.zeros(N); r_sec = np.zeros(N); margin = np.zeros(N)
        for key, i in idx_by_cd.items():
            h = np.array([w[i][fc[i] == k].sum() for k in range(10)])
            ranked = np.argsort(-h, kind="stable")
            assert ranked[0] == int(h.argmax())
            tot = h.sum()
            k_win[i], k_run[i] = ranked[0], ranked[1]
            s_own[i] = h[fc[i]] / tot
            r_sec[i] = h[ranked[1]] / tot
            margin[i] = (h[ranked[0]] - h[ranked[1]]) / tot
        elig = (fc != k_win) & (fc != k_run)
        rows = np.arange(N)
        tgt = np.where(pos[rows, k_win] < pos[rows, k_run], k_win, k_run)
        tgt = np.where(elig, tgt, fc)
        closeness = np.where(elig, (r_sec - s_own) * (1.0 - margin), 0.0)
        assert (closeness >= -1e-12).all()
        closeness = np.maximum(closeness, 0.0)

        a = (fc, tgt, P, inputstate, states, cds_by_state, idx_by_cd, tier_of_cd, targets)
        # First-choice votes, summed exactly as count() sums them at p = 0.
        first_choice_V = np.zeros(10)
        first_choice_V_off = np.zeros(10)
        for f in states:
            m = inputstate == f
            v_f = np.array([w[m & (fc == k)].sum() for k in range(10)])
            first_choice_V += v_f
            if f != DC_FIPS:
                first_choice_V_off += v_f
        winners0, vs0, blocks0 = count(w, np.zeros(N), *a, first_choice_V_off=first_choice_V_off)
        check_sincere(stop, winners0, vs0, blocks0, sincere, cds_by_state)
        notdc = inputstate != DC_FIPS

        out[str(stop)] = {"sincere": {wyo: {"dcOff": blocks0[wyo]["dcOff"]} for wyo in WYOMING}}
        for shape in SHAPES:
            out[str(stop)][shape] = {}
            for share in SHARES:
                p = np.zeros(N)
                if shape == "even" or share == 100:
                    p[elig] = share / 100.0
                else:
                    p[elig] = solve_close(w[elig], closeness[elig], share / 100.0)
                mean_p = (w[elig] * p[elig]).sum() / w[elig].sum()
                assert abs(mean_p - share / 100.0) < 1e-9, (stop, shape, share, mean_p)
                winners, vote_share, blocks = count(w, p, *a, first_choice_V=first_choice_V,
                                                    first_choice_V_off=first_choice_V_off)
                out[str(stop)][shape][str(share)] = {
                    "eligible": round(float(w[elig].sum() / w.sum() * 100), 2),
                    "switched": round(float((w * p).sum() / w.sum() * 100), 2),
                    "switchedDcOff": round(float((w * p)[notdc].sum() / w[notdc].sum() * 100), 2),
                    "winners": winners,
                    "voteShare": vote_share,
                    **blocks,
                }
        print(f"  stop {stop:2d}: share-0 run reproduces houseMmp.json on both maps; "
              f"{w[elig].sum() / w.sum() * 100:.1f}% of voters eligible", flush=True)

    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")))
    print(f"\nWrote {OUT_PATH}  ({OUT_PATH.stat().st_size / 1e3:.0f} KB)")

    for wyo in WYOMING:
        ref = sincere[wyo]["5"]["national"]
        print(f"\n[{wyo}, turnout 5%] seats by party (district + top-off = total), overhang, Gallagher")
        rows = [("sincere", ref)] + [(f"{shape} {share}%", out["5"][shape][str(share)][wyo]["national"])
                                     for shape in SHAPES for share in SHARES]
        print("  " + " " * 12 + "".join(f"{p:>14s}" for p in LEFT_RIGHT) + "   over  Gallagher (counted, first choice)")
        for label, nat in rows:
            cells = "".join(f"{nat['districtSeats'].get(p, 0):>5d}+{nat['topoffSeats'].get(p, 0):>3d}={nat['mmpSeats'].get(p, 0):>3d}"
                            for p in LEFT_RIGHT)
            g = nat["gallagher"]
            fc_g = g.get("sincere", g)["mmp"]
            print(f"  {label:12s}{cells}   {nat['overhang']:>4d}  {g['mmp']:>6.2f} {fc_g:>6.2f}")
    print(f"\nRuntime {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    sys.exit(main())
