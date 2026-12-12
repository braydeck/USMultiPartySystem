#!/usr/bin/env python3
"""
mmp_districts.py
----------------
Per-district, per-party detail of the single-vote MMP House at the app defaults (turnout stop 5%),
for sizing the one-vote dilemma: voters whose first-choice party cannot win their district.

The model's MMP (pipeline/build_house_mmp.py) is single-vote: each voter's first choice (argmax
posterior) decides both the plurality race in their real 119th-Congress district and the state
top-off. The payload keeps only each district's winner and winnerShare; this file keeps every
party's district vote, its rank, and its state entitlement and seats, so overhang is visible.

Counting is the payload's: first-choice votes weighted by commonpostweight x the turnout
multiplier at stop 5, district winner = argmax (ties to the lower cluster id, as np.argmax),
top-off by build_house_mmp.sainte_lague seeded at district wins, entitlement by
build_house_mmp.hare_lr over the state's full Wyoming-rule delegation. The district tier is the
same 436 real districts (435 + DC) on both maps; only the delegation size differs, so map-specific
columns carry a _double / _triple suffix. The script asserts its winners, district seats,
final seats and overhang reproduce viz/public/data/houseMmp.json at stop 5 on both maps.

Dilemma votes: turnout-weighted first-choice votes of voters whose first-choice party finished
third or lower in their district AND who rank the district's runner-up above its winner on the
hybrid ballot (pipeline/hybrid_ballots.party_order: own party first, the rest by Mahalanobis
distance under the pooled within-party covariance, geometry from the saved typology). Reported
per district (district_dilemma_votes) and per first-choice party (party_dilemma_votes, which sums
to the district figure). Rank within a district orders parties by votes, ties to the lower
cluster id, so rank 1 is always the winner.

DC's rows are kept and flagged (is_dc) so a DC-off reader can drop them.

Provenance (CES 2024, 49,431-respondent nine-party typology):
  data/processed/typology_cluster_assignments.csv  posteriors, commonpostweight, inputstate
  data/processed/efa_factor_scores.csv             raw FS_RT/TR/SO/PC for the hybrid ranking (joined on caseid)
  data/processed/turnout_propensity.csv            turnout_cluster (row-aligned)
  data/processed/voter_county_fips.csv             cd119 (row-aligned)
  pipeline/stv_config.STATE_POPS, LP_PER_SEAT(_TRIPLE)  Wyoming-rule delegation sizes
  viz/public/data/houseMmp.json                    read only, for the cross-check

Deterministic; no random draws (seed 42 kept by convention).
Output: analysis/house_rule_cards/mmp_districts.csv
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
np.random.seed(SEED)

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "pipeline"))
from build_house_mmp import (CD_PATH, OUT_PATH as MMP_JSON, PROB_COLS, TURNOUT_PATH,  # noqa: E402
                             TYPO_PATH, WYOMING, hare_lr, sainte_lague)
from hybrid_ballots import FACTOR_COLS, party_order  # noqa: E402
from party_codes import CLUSTER_TO_PARTY  # noqa: E402
from stv_config import FIPS_TO_ABBR, STATE_POPS  # noqa: E402

EFA_PATH = BASE / "data" / "processed" / "efa_factor_scores.csv"
OUT_CSV = Path(__file__).with_name("mmp_districts.csv")
STOP = 5
DC = 11
LIVE = sorted(CLUSTER_TO_PARTY)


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
    efa = pd.read_csv(EFA_PATH)
    assert np.array_equal(efa["caseid"].values, typ["caseid"].values), "efa and typology rows differ"

    # Same weight and tally as build_house_mmp.main at one turnout stop.
    lam = STOP / 100.0
    w = cpw * (t + lam * (1.0 - t))
    order = party_order(P, efa[FACTOR_COLS].values.astype(np.float64), efa["commonpostweight"].values)
    pos = np.empty_like(order)
    pos[np.arange(N)[:, None], order] = np.arange(order.shape[1])[None, :]  # pos[n, k] = ballot position of slot k

    states = sorted(STATE_POPS.keys())
    cds_by_state = {f: sorted(set(cd_key[inputstate == f])) for f in states}
    idx_by_cd = {k: np.where(cd_key == k)[0] for k in np.unique(cd_key)}

    state_rows = {}  # (fips, map) -> per-cluster arrays
    district_rows = []
    for f in states:
        m = inputstate == f
        V = np.array([w[m & (fc == k)].sum() for k in range(10)])
        dist = np.zeros(10, dtype=int)
        for key in cds_by_state[f]:
            i = idx_by_cd[key]
            h = np.array([w[i][fc[i] == k].sum() for k in range(10)])
            ranked = np.argsort(-h, kind="stable")
            assert ranked[0] == int(h.argmax())
            k_win, k_run = int(ranked[0]), int(ranked[1])
            dist[k_win] += 1
            rank_of = np.empty(10, dtype=int)
            rank_of[ranked] = np.arange(1, 11)
            third_or_lower = rank_of[fc[i]] >= 3
            prefers_runner_up = pos[i, k_run] < pos[i, k_win]
            dilemma = third_or_lower & prefers_runner_up
            party_dilemma = np.array([w[i][dilemma & (fc[i] == k)].sum() for k in range(10)])
            district_rows.append({
                "fips": f, "key": key, "h": h, "rank_of": rank_of, "k_win": k_win, "k_run": k_run,
                "n_resp": len(i), "party_dilemma": party_dilemma,
            })
        for wyo, pps in WYOMING.items():
            target = max(1, round(STATE_POPS[f] / pps))
            top = sainte_lague(V, target - int(dist.sum()), dist)
            ent = hare_lr(V, target)
            state_rows[(f, wyo)] = {"total": target, "V": V, "ent": ent, "dist": dist, "top": top,
                                    "seats": dist + top, "over": np.maximum(dist - ent, 0)}

    rows = []
    for d in district_rows:
        f, h = d["fips"], d["h"]
        tot = h.sum()
        for k in LIVE:
            r = {
                "state_fips": f"{f:02d}",
                "state_abbr": FIPS_TO_ABBR.get(f, str(f)),
                "district": d["key"],
                "is_dc": f == DC,
                "n_respondents": d["n_resp"],
                "party": CLUSTER_TO_PARTY[k],
                "cluster": k,
                "votes": h[k],
                "share": h[k] / tot * 100 if tot else 0.0,
                "rank": int(d["rank_of"][k]),
                "winner": k == d["k_win"],
                "district_total_votes": tot,
                "district_winner": CLUSTER_TO_PARTY[d["k_win"]],
                "district_runner_up": CLUSTER_TO_PARTY[d["k_run"]],
                "district_dilemma_votes": d["party_dilemma"].sum(),
                "party_dilemma_votes": d["party_dilemma"][k],
                "state_votes": state_rows[(f, "double")]["V"][k],
            }
            for wyo in WYOMING:
                s = state_rows[(f, wyo)]
                r[f"state_total_seats_{wyo}"] = s["total"]
                r[f"entitlement_{wyo}"] = int(s["ent"][k])
                r[f"district_seats_{wyo}"] = int(s["dist"][k])
                r[f"topoff_seats_{wyo}"] = int(s["top"][k])
                r[f"final_seats_{wyo}"] = int(s["seats"][k])
                r[f"overhang_{wyo}"] = int(s["over"][k])
            rows.append(r)
    df = pd.DataFrame(rows)
    for c in ("votes", "district_total_votes", "district_dilemma_votes", "party_dilemma_votes", "state_votes"):
        df[c] = df[c].round(6)
    df["share"] = df["share"].round(4)

    cross_check(df, state_rows)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV}  ({len(df):,} rows: {df['district'].nunique()} districts x {len(LIVE)} parties)")
    print(f"Runtime {time.perf_counter() - t0:.1f}s")


def cross_check(df: pd.DataFrame, state_rows: dict) -> None:
    """Winners, winner shares, and every state's district/top-off/final seats and overhang must
    match houseMmp.json at this stop on both maps."""
    mmp = json.loads(MMP_JSON.read_text())
    win = df[df["winner"]].set_index("district")
    n_win = n_state = 0
    for wyo in WYOMING:
        blk = mmp[wyo][str(STOP)]
        assert blk["districts"] == mmp["double"][str(STOP)]["districts"], "district tier differs across maps"
        for fips, dists in blk["districts"].items():
            for key, rec in dists.items():
                assert win.at[key, "party"] == rec["winner"], key
                assert win.at[key, "n_respondents"] == rec["nRespondents"], key
                assert abs(win.at[key, "share"] - rec["winnerShare"]) <= 0.0051, key  # CSV share is at 4 dp
                n_win += 1
        for fips, st in blk["byState"].items():
            s = state_rows[(int(fips), wyo)]
            assert s["total"] == st["totalSeats"], fips
            for col, field in (("dist", "districtSeats"), ("top", "topoffSeats"), ("seats", "mmpSeats")):
                got = {CLUSTER_TO_PARTY[k]: int(s[col][k]) for k in LIVE if s[col][k]}
                assert got == st[field], (wyo, fips, field)
            assert int(s["over"].sum()) == st["overhang"], (wyo, fips)
            n_state += 1
        csv_seats = df.drop_duplicates(["state_fips", "party"])[f"final_seats_{wyo}"].sum()
        assert csv_seats == blk["national"]["totalSeats"], wyo
        print(f"  cross-check {wyo}: {len(blk['districts'])} states' winners, "
              f"{len(blk['byState'])} states' seats, {csv_seats} seats total match houseMmp.json")
    assert n_win == 2 * df["district"].nunique() and n_state == 2 * df["state_fips"].nunique()


if __name__ == "__main__":
    sys.exit(main())
