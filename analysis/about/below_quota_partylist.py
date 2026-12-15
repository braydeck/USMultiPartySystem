"""Seats won below a Droop quota under Party List and in MMP, 5% turnout stop, double and triple maps.

Provenance: committed inputs only, read-only; no pipeline reruns. Generated 2026-12-15.
  Votes: data/processed/typology_cluster_assignments.csv (n=49,431; prob_cluster_0..9, commonpostweight,
    inputstate), turnout_propensity.csv (turnout_cluster), row-aligned. Each voter counts for their top
    party (argmax, trap 3); weight = commonpostweight * (t + 0.05*(1-t)), as in pipeline/build_house_partylist.py.
  Party List districts: data/outputs/canonical[_triple]/ballots_checkpoint.parquet (district_id) and
    district_apportionment.csv (seat_count, state_fips): 154 double / 278 triple districts.
    Seats: Sainte-Lague per district (same algorithm as build_house_partylist.py). Checked against
    viz/public/data/housePartyList.json (listElected / national.totalSeats) before counting.
  MMP: data/processed/voter_county_fips.csv (cd119), 436 real districts; district winner = plurality of first
    choices, top-off = Sainte-Lague seeded with district wins over the state pool (as pipeline/build_house_mmp.py),
    state totals from viz/public/data/houseMmp.json byState.totalSeats. Recomputed seats checked against payload.
DEFINITION (fixed in advance): per district, Droop q = V/(S+1); a party with v votes and s seats holds
  max(0, s - floor(v/q)) below-quota seats. Hare (q = V/S) reported as context. MMP: same rule per state with
  total seats T = district + top-off, q = V/(T+1), each party's total seats against it. Excess is attributed to
  top-off seats first (top-off seats are filled after district wins): topoff_bq = min(topoff_s, excess).
  Districts with no respondents (borrowed state vote vector) get the state vector, as in the payload build.
DC dropped = remove state_fips 11 (one 2-seat district / one 2-seat state).
Run: python3 analysis/about/below_quota_partylist.py
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

np.random.seed(42)
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_suffix(".csv")
LAM = 0.05
EPS = 1e-9

typ = pd.read_csv(ROOT / "data/processed/typology_cluster_assignments.csv")
N = len(typ)
P = typ[[f"prob_cluster_{k}" for k in range(10)]].values
fc = P.argmax(1)
FC = np.zeros_like(P); FC[np.arange(N), fc] = 1
t = pd.read_csv(ROOT / "data/processed/turnout_propensity.csv")["turnout_cluster"].values
assert len(t) == N
w = typ["commonpostweight"].values * (t + LAM * (1 - t))
inputstate = typ["inputstate"].astype(int).values
state_V = {int(f): FC[inputstate == f].T @ w[inputstate == f] for f in np.unique(inputstate)}


def sainte_lague(votes, seats, seeded=None):
    s = np.zeros(10, int) if seeded is None else seeded.astype(int).copy()
    added = np.zeros(10, int)
    for _ in range(int(seats)):
        q = np.where(votes > 0, votes / (2 * s + 1), -1.0)
        if q.max() <= 0:
            break
        k = int(q.argmax()); s[k] += 1; added[k] += 1
    return added


def below(v, s, V, S, hare=False):
    """max(0, s - floor(v/q)) per party. EPS guards float noise on exact multiples."""
    q = V / S if hare else V / (S + 1)
    return np.maximum(0, s - np.floor(v / q + EPS)).astype(int)


pl = json.load(open(ROOT / "viz/public/data/housePartyList.json"))
mm = json.load(open(ROOT / "viz/public/data/houseMmp.json"))
rows, checks = [], []

# ---------------- Party List ----------------
for mag, d in (("double", "canonical"), ("triple", "canonical_triple")):
    chk = pd.read_parquet(ROOT / f"data/outputs/{d}/ballots_checkpoint.parquet")
    assert len(chk) == N
    app = pd.read_csv(ROOT / f"data/outputs/{d}/district_apportionment.csv")
    dist = chk["district_id"].values
    recs = []
    for r in app.itertuples():
        idx = np.where(dist == r.district_id)[0]
        S = int(r.seat_count)
        V = state_V[int(r.state_fips)].copy() if len(idx) == 0 else FC[idx].T @ w[idx]
        s = sainte_lague(V, S)
        recs.append(dict(did=r.district_id, fips=int(r.state_fips), S=S, V=V, s=s,
                         bq_d=below(V, s, V.sum(), S), bq_h=below(V, s, V.sum(), S, True)))
    # check vs payload, every depth
    p0 = pl["full"][mag]["5"]
    tot = sum(r["S"] for r in recs)
    assert tot == p0["national"]["totalSeats"] == (873 if mag == "double" else 1726), (mag, tot)
    code_to_cluster = None
    from_payload = {}
    for fips, lst in p0["districts"].items():
        for dd in lst:
            from_payload[dd["districtId"]] = sorted(dd["listElected"])
    # compare as multiset of party codes using cluster->code map from payload shares
    import sys; sys.path.insert(0, str(ROOT / "pipeline"))
    from party_codes import CLUSTER_TO_PARTY
    mism = sum(sorted(CLUSTER_TO_PARTY[k] for k in range(10) for _ in range(r["s"][k])) != from_payload[r["did"]]
               for r in recs if True)
    depth_same = all(
        pl[dk][mag]["5"]["districts"][f]  == p0["districts"][f] or
        [[x["listElected"] for x in dd] for dd in [pl[dk][mag]["5"]["districts"][f]]] ==
        [[x["listElected"] for x in dd] for dd in [p0["districts"][f]]]
        for dk in ("top3", "top5", "top7", "top10") for f in p0["districts"])
    depth_nat_same = all(pl[dk][mag]["5"]["national"]["listSeats"] == p0["national"]["listSeats"]
                         for dk in ("top3", "top5", "top7", "top10"))
    checks.append(dict(check=f"PL {mag}: recomputed total seats == payload", result=f"{tot} == {p0['national']['totalSeats']}"))
    checks.append(dict(check=f"PL {mag}: districts whose recomputed list seats differ from payload listElected",
                       result=f"{mism} of {len(recs)}"))
    checks.append(dict(check=f"PL {mag}: listElected identical in all 5 depth payloads (all districts)", result=str(depth_same)))
    checks.append(dict(check=f"PL {mag}: national listSeats identical in all 5 depth payloads", result=str(depth_nat_same)))
    assert mism == 0 and depth_same and depth_nat_same
    for scope in ("with DC", "DC dropped"):
        rr = [r for r in recs if scope == "with DC" or r["fips"] != 11]
        seats = sum(r["S"] for r in rr)
        for q, key in (("Droop V/(S+1)", "bq_d"), ("Hare V/S (context)", "bq_h")):
            bq = sum(int(r[key].sum()) for r in rr); nd = sum(r[key].sum() > 0 for r in rr)
            rows.append(dict(system="Party List", map=mag, scope=scope, quota=q, total_seats=seats,
                             below_quota_seats=bq, below_quota_pct_of_seats=round(100 * bq / seats, 2),
                             districts=len(rr), districts_with_below_quota=int(nd),
                             districts_pct=round(100 * nd / len(rr), 2),
                             benchmark_one_per_district_pct=round(100 * len(rr) / seats, 2)))

# ---------------- MMP ----------------
cds = pd.read_csv(ROOT / "data/processed/voter_county_fips.csv")
assert len(cds) == N
cd_key = np.array([f"{s:02d}-{d:02d}" for s, d in zip(inputstate, cds["cd119"].astype(int).values)])
for mag in ("double", "triple"):
    p = mm[mag]["5"]
    mrows = []
    for fips, st in p["byState"].items():
        f = int(fips); m = inputstate == f
        T = st["totalSeats"]
        V = FC[m].T @ w[m]
        dist = np.zeros(10, int); n_dist = 0; plural_lt50 = 0
        for key in sorted(set(cd_key[m])):
            i = np.where(cd_key == key)[0]
            h = FC[i].T @ w[i]
            k = int(h.argmax()); dist[k] += 1; n_dist += 1
            plural_lt50 += int(h[k] / h.sum() < 0.5)
        top = sainte_lague(V, T - n_dist, dist)
        pd_, pt_ = st["districtSeats"], st["topoffSeats"]
        ok = all(int(dist[k]) == pd_.get(CLUSTER_TO_PARTY.get(k), 0) and int(top[k]) == pt_.get(CLUSTER_TO_PARTY.get(k), 0) for k in range(10))
        mrows.append(dict(fips=f, T=T, n_dist=n_dist, dist=dist, top=top, V=V, ok=ok, lt50=plural_lt50))
    bad = [r["fips"] for r in mrows if not r["ok"]]
    nat = p["national"]
    checks.append(dict(check=f"MMP {mag}: states whose recomputed district/top-off seats differ from payload",
                       result=f"{len(bad)} of {len(mrows)} {bad}"))
    checks.append(dict(check=f"MMP {mag}: recomputed total/district/top-off vs payload",
                       result=f"{sum(r['T'] for r in mrows)}/{sum(r['n_dist'] for r in mrows)}/{sum(int(r['top'].sum()) for r in mrows)} vs {nat['totalSeats']}/{nat['districtTotal']}/{nat['topoffTotal']}"))
    assert not bad
    for scope in ("with DC", "DC dropped"):
        rr = [r for r in mrows if scope == "with DC" or r["fips"] != 11]
        tot = sum(r["T"] for r in rr); nd = sum(r["n_dist"] for r in rr); ntop = sum(int(r["top"].sum()) for r in rr)
        for q, hare in (("Droop V/(T+1)", False), ("Hare V/T (context)", True)):
            ex = [below(r["V"], r["dist"] + r["top"], r["V"].sum(), r["T"], hare) for r in rr]
            tb = [min(int(r["top"][k]), int(e[k])) for r, e in zip(rr, ex) for k in range(10)]
            tot_ex = sum(int(e.sum()) for e in ex); top_bq = sum(tb)
            st_top = sum(any(min(int(r["top"][k]), int(e[k])) > 0 for k in range(10)) for r, e in zip(rr, ex))
            rows.append(dict(system="MMP", map=mag, scope=scope, quota=q, total_seats=tot,
                             below_quota_seats=tot_ex, below_quota_pct_of_seats=round(100 * tot_ex / tot, 2),
                             districts=len(rr), districts_with_below_quota=st_top,
                             districts_pct=round(100 * st_top / len(rr), 2),
                             benchmark_one_per_district_pct=None,
                             topoff_seats=ntop, topoff_below_quota=top_bq,
                             topoff_below_quota_pct_of_topoff=round(100 * top_bq / ntop, 2),
                             district_tier_seats=nd, district_seats_below_quota=tot_ex - top_bq,
                             note="MMP rows: 'districts' = states; 'districts_with_below_quota' = states with >=1 below-quota top-off seat"))
        lt = sum(r["lt50"] for r in rr)
        rows.append(dict(system="MMP district tier", map=mag, scope=scope, quota="plurality winner share < 50%",
                         total_seats=nd, below_quota_seats=lt, below_quota_pct_of_seats=round(100 * lt / nd, 2),
                         districts=nd, districts_with_below_quota=lt, districts_pct=round(100 * lt / nd, 2)))

out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
pd.DataFrame(checks).to_csv(OUT.with_name(OUT.stem + "_checks.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(pd.DataFrame(checks).to_string(index=False)); print(out.to_string(index=False))
