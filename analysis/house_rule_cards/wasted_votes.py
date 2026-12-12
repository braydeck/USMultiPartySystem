#!/usr/bin/env python3
"""
wasted_votes.py
---------------
Wasted votes for every House rule card, split the same way for each rule:
  A. surplus: votes a seated party (or elected STV candidate) held beyond what its seats needed,
     that elected no one further;
  B. no preference elected: votes whose ballot elects no one it marked.
Total = A + B. Every share is % of turnout-weighted voters, DC off (DC's voters and seats
dropped; DC-in values are computed alongside to reproduce the payloads).

Read-only. Nothing here edits pipeline code or payloads. List, MMP and the reserve tier are
recomputed with the builders' own rules (pipeline/build_house_{partylist,mmp,reserve}.py) and
checked against the payload values. STV's round-by-round count is not on disk: the runner
(pipeline/pure_only/run_pure_multi_house_stv.py) writes only who won, per-district vote weight,
unrepresented weight and below-quota seats. So this script reruns the runner's own ballot
construction (imported, not copied) through a line-for-line copy of its run_stv() with a ledger
added, and asserts every district elects the same parties in the same order and reproduces the
runner's unrepresented weight.

Provenance
  data/processed/typology_cluster_assignments.csv  49,431 respondents (CES 2024, nine-party
      typology of 2026-11-04), posteriors, commonpostweight, inputstate
  data/processed/turnout_propensity.csv             per-respondent validated cluster turnout
  data/processed/efa_factor_scores.csv              FS_RT/TR/SO/PC (hybrid ballot geometry)
  data/processed/voter_county_fips.csv              cd119 (MMP districts), county/ZIP (STV districts)
  data/outputs/canonical{,_triple,_reserve,_triple_reserve}/  district apportionment + checkpoints
  data/outputs/pure_multi{,_triple,_reserve,_triple_reserve}_turnout_l5_top7/house/  STV runner output
      (built 2026-12-09 14:14)
  viz/src/data/houseDepthNational.json, houseMmpNational.json, houseReserveNational.json  payloads
      checked against (built 2026-12-08/09)
Settings: ballot depth top7, turnout stop 5% (weight = commonpostweight x (t + 0.05(1 - t))),
field rawMulti, double and triple maps.

Uncertainty: a respondent bootstrap (fixed parties, resample within state, seed 42, 500 draws,
WASTED_N_BOOT to change) rerunning every rule, STV included. Sensitivity: STV with the old
whole-ballot quota V/(S+1) + 1, and with the weights doubled.

Outputs: analysis/house_rule_cards/wasted_votes.json, wasted_votes_section.md (spliced into
docs/analysis/house_rule_card_measures.md as section 12).
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
STOP, DEPTH, DC = 5, 7, 11
os.environ["TURNOUT_WEIGHT"] = "1"            # turnout_weights.py reads these at import
os.environ["TURNOUT_LAMBDA"] = str(STOP / 100)

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "pipeline"))
sys.path.insert(0, str(BASE / "pipeline" / "pure_only"))
import run_pure_multi_house_stv as R          # noqa: E402  (imported for its functions only)
from tiebreak import History                  # noqa: E402
from hybrid_ballots import hybrid_scores      # noqa: E402
from stv_config import STATE_POPS, LP_PER_SEAT, LP_PER_SEAT_TRIPLE  # noqa: E402
from party_codes import CLUSTER_TO_PARTY      # noqa: E402

OUT = Path(__file__).resolve().parent
OUT_JSON = OUT / "wasted_votes.json"
OUT_FRAG = OUT / "wasted_votes_section.md"
OUT_MD = BASE / "docs" / "analysis" / "house_rule_card_measures.md"
SRC = BASE / "viz" / "src" / "data"
N_BOOT = int(os.environ.get("WASTED_N_BOOT", "500"))

# ── respondents ──────────────────────────────────────────────────────────────────────────
typ = pd.read_csv(BASE / "data" / "processed" / "typology_cluster_assignments.csv")
efa = pd.read_csv(BASE / "data" / "processed" / "efa_factor_scores.csv")
tp = pd.read_csv(BASE / "data" / "processed" / "turnout_propensity.csv")
cds = pd.read_csv(BASE / "data" / "processed" / "voter_county_fips.csv")
N = len(typ)
assert len(efa) == len(tp) == len(cds) == N == 49431
assert (typ.caseid.values == efa.caseid.values).all() and (tp.caseid.values == typ.caseid.values).all()
P = typ[[f"prob_cluster_{k}" for k in range(10)]].values.astype(float)
fc = P.argmax(1)
cpw = typ.commonpostweight.values.astype(float)
t = tp.turnout_cluster.values.astype(float)
W = cpw * (t + STOP / 100 * (1 - t))
assert np.allclose(W, efa.commonpostweight.values * R.turnout_multiplier(N))   # same weight as the runner
state = typ.inputstate.astype(int).values
notdc = state != DC

payN = json.loads((SRC / "houseDepthNational.json").read_text())["top7"]
payM = json.loads((SRC / "houseMmpNational.json").read_text())
payR = json.loads((SRC / "houseReserveNational.json").read_text())["top7"]

MAPS = {
    "double": dict(canon="canonical", cdist="county_to_district.csv", tree="pure_multi"),
    "triple": dict(canon="canonical_triple", cdist="county_to_district_triple.csv", tree="pure_multi_triple"),
    "double_reserve": dict(canon="canonical_reserve", cdist="county_to_district_reserve.csv", tree="pure_multi_reserve"),
    "triple_reserve": dict(canon="canonical_triple_reserve", cdist="county_to_district_triple_reserve.csv",
                           tree="pure_multi_triple_reserve"),
}


def pct(num, den):
    return float(num / den * 100)


_CACHE = {}


def geo(mkey):
    """Apportionment and checkpoint district index lists for one map, read once."""
    if mkey not in _CACHE:
        cfg = MAPS[mkey]
        app = pd.read_csv(BASE / "data" / "outputs" / cfg["canon"] / "district_apportionment.csv")
        chk = pd.read_parquet(BASE / "data" / "outputs" / cfg["canon"] / "ballots_checkpoint.parquet")
        d = chk.district_id.values
        _CACHE[mkey] = (app, d, {x: np.nonzero(d == x)[0] for x in app.district_id})
    return _CACHE[mkey]


CD_KEY = np.array([f"{s:02d}-{d:02d}" for s, d in zip(state, cds.cd119.astype(int).values)])
CD_IDX = {f: [np.nonzero(CD_KEY == k)[0] for k in sorted(set(CD_KEY[state == f]))] for f in sorted(STATE_POPS)}


# ── STV: the runner's count with a ledger ────────────────────────────────────────────────
QUOTA_PLUS = R.QUOTA_MARGIN   # the runner's exact Droop margin; 1.0 (old whole-ballot +1) is a sensitivity run


def run_stv_ledger(ballots_arr, weights, cand_codes, n_seats, lot_label):
    """run_pure_multi_house_stv.run_stv(), same control flow and tie-breaks, plus per-ballot
    tracking of where surplus value ends up. Returns elected codes and per-ballot arrays:
      exh_surplus  value exhausted at a surplus transfer (no continuing preference)
      last_surplus surplus of the candidate who filled the last seat by quota, which the runner
                   scales and moves to continuing candidates although no seat is left
      end_excess   value above quota held by a candidate elected when the field collapsed
      exh_elim     value exhausted when the ballot's candidate was excluded
    and the end-of-count holdings for a ledger check."""
    active = set(cand_codes)
    bw = weights.astype(float).copy()
    V = float(weights.sum())
    quota = V / (n_seats + 1) + QUOTA_PLUS
    elected, quota_winners, collapse_totals = [], [], {}
    history = History(lot_label)
    n = len(bw)
    exh_s, last_s, end_x, exh_e = (np.zeros(n) for _ in range(4))
    held_unelected = 0.0
    collapse_rescue = 0.0
    fs = R.first_surviving_choice
    while len(elected) < n_seats and active:
        remaining = n_seats - len(elected)
        if len(active) <= remaining:
            fsc = fs(ballots_arr, active)
            totals = {c: 0.0 for c in active}
            for code, w in zip(fsc, bw):
                if code in totals:
                    totals[code] += w
            history.push(totals)
            for c in history.order_desc(active, totals):
                elected.append(c)
                collapse_totals[c] = totals.get(c, 0.0)
                if totals.get(c, 0.0) > quota:
                    m = np.asarray(fsc) == c
                    end_x[m] += bw[m] * (totals[c] - quota) / totals[c]
            xs = sum(max(0.0, v - quota) for v in collapse_totals.values())
            sh = sum(max(0.0, quota - v) for v in collapse_totals.values())
            collapse_rescue = min(xs, sh)
            active.clear()
            break
        fsc = fs(ballots_arr, active)
        totals = {c: 0.0 for c in active}
        for code, w in zip(fsc, bw):
            if code in totals:
                totals[code] += w
        history.push(totals)
        over = history.order_desc([c for c in active if totals[c] >= quota], totals)
        if over:
            winner = over[0]
            sf = (totals[winner] - quota) / totals[winner]
            elected.append(winner)
            quota_winners.append(winner)
            m = np.asarray(fsc) == winner
            bw[m] *= sf
            active.discard(winner)
            nxt = fs(ballots_arr, active)
            ex = m & (nxt == "__exhausted__")
            exh_s[ex] += bw[ex]
            if len(elected) == n_seats:
                last_s[m & ~ex] += bw[m & ~ex]
                fin = fs(ballots_arr, active)
                held_unelected = float(bw[fin != "__exhausted__"].sum())
        else:
            loser = history.exclude(active, totals)
            m = np.asarray(fsc) == loser
            active.discard(loser)
            nxt = fs(ballots_arr, active)
            ex = m & (nxt == "__exhausted__")
            exh_e[ex] += bw[ex]
    ledger = dict(V=V, quota=quota, quotaHeld=quota * len(quota_winners),
                  collapseHeld=sum(collapse_totals.values()), exhausted=float(exh_s.sum() + exh_e.sum()),
                  heldUnelected=held_unelected, nCollapse=len(collapse_totals),
                  nBelowQuota=sum(1 for v in collapse_totals.values() if v < quota),
                  collapseRescuable=collapse_rescue)
    return elected, exh_s, last_s, end_x, exh_e, ledger


def stv_geo(mkey):
    if ("stv", mkey) not in _CACHE:
        cfg = MAPS[mkey]
        app = pd.read_csv(BASE / "data" / "outputs" / cfg["canon"] / "district_apportionment.csv")
        chk_path = BASE / "data" / "outputs" / cfg["canon"] / "ballots_checkpoint.parquet"
        dids = R.assign_voter_districts(app, BASE / "data" / "processed" / cfg["cdist"], chk_path, N)
        n_mismatch = int((pd.read_parquet(chk_path).district_id.values != dids).sum())
        X = efa[R.FACTOR_COLS].values.astype(float)
        bm = hybrid_scores(P, X, efa.commonpostweight.values.astype(float))
        hdir = BASE / "data" / "outputs" / f"{cfg['tree']}_turnout_l{STOP}_top{DEPTH}" / "house"
        res = pd.read_csv(hdir / "stv_results_by_district.csv").set_index("district_id")
        rep = pd.read_csv(hdir / "stv_representation_by_district.csv").set_index("district_id")
        _CACHE[("stv", mkey)] = (app, dids, n_mismatch, bm, res, rep, {})
    return _CACHE[("stv", mkey)]


def stv_map(mkey, Wt=None):
    """One STV map. With Wt=None, the committed run at weight W, checked district by district
    against the runner's output; with a bootstrap weight vector, the same count unchecked."""
    check = Wt is None
    Wt = W if Wt is None else Wt
    app, dids, n_mismatch, bm, res, rep, bcache = stv_geo(mkey)
    ecols = [c for c in res.columns if c.startswith("elected_")]
    per = {k: np.zeros(N) for k in ("exh_s", "last_s", "end_x", "exh_e")}
    unrep = np.zeros(N, bool)
    rows = []
    n_fallback = 0
    for _, a in app.iterrows():
        did, S = a.district_id, int(a.seat_count)
        mask = dids == did
        if mask.sum() < R.MIN_RESPONDENTS:
            n_fallback += 1          # the runner would borrow the state's voters; none occur here
            mask = (state == int(a.state_fips))
        idx = np.nonzero(mask)[0]
        w = Wt[idx]
        sh = np.average(P[idx], weights=w, axis=0)
        cands = R.build_district_candidates({f"prob_cluster_{k}": float(sh[k]) for k in range(10)}, S)
        codes = [c["code"] for c in cands]
        Seff = min(S, len(cands))
        bkey = (did, tuple(codes))
        if bkey not in bcache:       # ballots depend on the slates only, never on the weights
            bcache[bkey] = R.generate_ballots(R.compute_candidate_scores_prob(bm[idx], cands), None, cands)
        ballots = bcache[bkey]
        el, es, ls, ex, ee, led = run_stv_ledger(ballots[:, :DEPTH], w, codes, Seff, did)
        parties = [c.rsplit("_", 1)[0] for c in el]
        got = [v for v in res.loc[did, ecols].tolist() if isinstance(v, str)]
        es_ = set(el)
        K = min(Seff, DEPTH)
        u = np.array([not any(c in es_ for c in b[:K]) for b in ballots])
        if check:
            assert parties == got, (mkey, did, parties, got)
            assert abs(float(w[u].sum()) - rep.loc[did, "unrep_weight"]) < 1e-3, (mkey, did)
            assert abs(float(w.sum()) - rep.loc[did, "vote_weight"]) < 1e-3, (mkey, did)
            assert led["nBelowQuota"] == rep.loc[did, "below_quota_seats"], (mkey, did)
        tot = led["quotaHeld"] + led["collapseHeld"] + led["exhausted"] + led["heldUnelected"]
        assert abs(tot - led["V"]) < 1e-6 * led["V"], (mkey, did, tot, led["V"])
        for k, arr in (("exh_s", es), ("last_s", ls), ("end_x", ex), ("exh_e", ee)):
            per[k][idx] += arr
        unrep[idx] = u
        rows.append(dict(district=did, state=int(a.state_fips), seats=Seff, elected="|".join(sorted(parties)),
                         **led,
                         exhSurplus=float(es.sum()), lastSurplus=float(ls.sum()), endExcess=float(ex.sum()),
                         exhElim=float(ee.sum())))
    return dict(per=per, unrep=unrep, rows=pd.DataFrame(rows), n_mismatch=n_mismatch, n_fallback=n_fallback,
                district=dids)


def stv_summary(s, base, Wt=None):
    """A and B for one STV run. `base` restricts voters (DC off = notdc)."""
    Wt = W if Wt is None else Wt
    per, u = s["per"], s["unrep"]
    den = Wt[base].sum()
    A_parts = {k: pct(per[k][base].sum(), den) for k in ("exh_s", "last_s", "end_x")}
    A_vec = per["exh_s"] + per["last_s"] + per["end_x"]
    out = dict(
        A=pct(A_vec[base].sum(), den), A_parts=A_parts,
        A_nonB=pct(A_vec[base & ~u].sum(), den), A_onB=pct(A_vec[base & u].sum(), den),
        B=pct(Wt[base & u].sum(), den),
        exhElim=pct(per["exh_e"][base].sum(), den),
        nVoters=int(base.sum()), weight=float(den),
    )
    out["total"] = out["B"] + out["A_nonB"]
    rows = s["rows"]
    r = rows[rows.state != DC] if base is notdc else rows
    out["ledger"] = {k: pct(r[k].sum(), r["V"].sum()) for k in
                     ("quotaHeld", "collapseHeld", "exhausted", "heldUnelected", "collapseRescuable")}
    out["A_ifCollapseExcessToppedUp"] = out["A"] - out["ledger"]["collapseRescuable"]
    out["meanDistrictV"] = float(r["V"].mean())
    out["quotaPlusOneShare"] = float((1 / (r["V"] / (r["seats"] + 1))).mean() * 100)
    out["ledger"]["droopFloor"] = pct((r["V"] / (r["seats"] + 1)).sum(), r["V"].sum())
    out["nDistricts"] = int(len(r))
    out["nSeats"] = int(r.seats.sum())
    out["districtsWithAnyA"] = int(((r.exhSurplus + r.lastSurplus + r.endExcess) > 1e-9).sum())
    return out


# ── list, MMP, reserve: builders' allocation rules ───────────────────────────────────────
def sainte_lague(votes, seats, seed=None):
    s = np.zeros(10, int) if seed is None else seed.astype(int).copy()
    added = np.zeros(10, int)
    for _ in range(int(seats)):
        q = np.where(votes > 0, votes / (2 * s + 1), -1.0)
        if q.max() <= 0:
            break
        k = int(q.argmax())
        s[k] += 1
        added[k] += 1
    return added


def surplus(V, seats, S):
    q = V.sum() / S
    return float(sum(max(0.0, V[k] - seats[k] * q) for k in range(10) if seats[k] > 0))


def onehot_votes(idx, w):
    return np.bincount(fc[idx], weights=w, minlength=10)


def list_rule(mkey, w, keep):
    """Party list per district (build_house_partylist.py). Returns A in weight units over
    respondents in `keep`, and the per-voter B flag."""
    app, _, IDX = geo(mkey)
    A = 0.0
    B = np.zeros(N, bool)
    seats_by = {}
    for d, S in zip(app.district_id, app.seat_count):
        idx = IDX[d]
        V = onehot_votes(idx, w[idx])
        s = sainte_lague(V, S)
        seats_by[d] = s
        if keep[idx].all():
            A += surplus(V, s, S)
        else:
            assert not keep[idx].any()
        B[idx] = s[fc[idx]] == 0
    return A, B, seats_by


def mmp_rule(w, wyo, keep):
    pps = LP_PER_SEAT if wyo == "double" else LP_PER_SEAT_TRIPLE
    A = 0.0
    B_pay = np.zeros(N, bool)
    B_state = np.zeros(N, bool)
    seats_tot = 0
    dbl = 0.0          # bound on votes counted in both A and B_pay
    for f in sorted(STATE_POPS):
        m = state == f
        T = max(1, round(STATE_POPS[f] / pps))
        V = np.bincount(fc[m], weights=w[m], minlength=10)
        dist = np.zeros(10, int)
        won_own = np.zeros(N, bool)
        for i in CD_IDX[f]:
            h = np.bincount(fc[i], weights=w[i], minlength=10)
            kw = int(h.argmax())
            won_own[i] = fc[i] == kw
            dist[kw] += 1
        top = sainte_lague(V, T - dist.sum(), dist)
        seats = dist + top
        B_pay[m] = ~won_own[m] & (top[fc[m]] == 0)
        B_state[m] = seats[fc[m]] == 0
        if keep[m].all():
            A += surplus(V, seats, T)
            q = V.sum() / T
            for k in range(10):
                if seats[k] > 0:
                    sk = max(0.0, V[k] - seats[k] * q)
                    dbl += min(sk, w[m & B_pay & (fc == k)].sum())
            seats_tot += T
    gap = B_pay & ~B_state & keep
    gap_by_party = {CLUSTER_TO_PARTY[k]: float(w[gap & (fc == k)].sum()) for k in CLUSTER_TO_PARTY}
    return A, B_pay, B_state, dbl, seats_tot, gap_by_party


def reserve_rule(w, mkey, keep, stv_seats_csv):
    """List + reserve and STV + reserve (build_house_reserve.py)."""
    app, _, IDX = geo(mkey)
    key = ("stvseats", str(stv_seats_csv))
    if key not in _CACHE:
        res = pd.read_csv(stv_seats_csv)
        ecols = [c for c in res.columns if c.startswith("elected_")]
        p2k = {v: k for k, v in CLUSTER_TO_PARTY.items()}
        _CACHE[key] = {r.district_id: np.bincount([p2k[getattr(r, c)] for c in ecols if isinstance(getattr(r, c), str)],
                                                  minlength=10) for r in res.itertuples()}
    stv_seats = _CACHE[key]
    out = {"multiDistrictNoReserveStates": 0}
    out.update({s: dict(A_mixed=0.0, A_state=0.0, B_pay=np.zeros(N, bool), B_state=np.zeros(N, bool), dbl=0.0)
                for s in ("list", "stv")})
    nseats = 0
    for f, g in app.groupby("state_fips"):
        f = int(f)
        Rf = int(g.reserve.iloc[0])
        m = state == f
        V = np.bincount(fc[m], weights=w[m], minlength=10)
        T = int(g.seat_count.sum()) + Rf
        for sysk in ("list", "stv"):
            won = np.zeros(10, int)
            own = np.zeros(N, bool)
            dsur = 0.0
            for d, S in zip(g.district_id, g.seat_count):
                idx = IDX[d]
                Vd = onehot_votes(idx, w[idx])
                sd = sainte_lague(Vd, S) if sysk == "list" else stv_seats[d]
                won += sd
                own[idx] = sd[fc[idx]] > 0
                dsur += surplus(Vd, sd, S)
            rs = sainte_lague(V, Rf, won) if Rf > 0 else np.zeros(10, int)
            tot = won + rs
            o = out[sysk]
            o["B_pay"][m] = ~own[m] & (rs[fc[m]] == 0)
            o["B_state"][m] = tot[fc[m]] == 0
            if keep[m].all():
                st_sur = surplus(V, tot, T)
                o["A_state"] += st_sur
                o["A_mixed"] += st_sur if Rf > 0 else dsur      # seats allocated statewide only where a reserve exists
                q = V.sum() / T
                for k in range(10):
                    if tot[k] > 0:
                        o["dbl"] += min(max(0.0, V[k] - tot[k] * q), w[m & o["B_pay"] & (fc == k)].sum())
        if keep[m].all():
            nseats += T
        if Rf == 0 and len(g) > 1:
            out["multiDistrictNoReserveStates"] = out.get("multiDistrictNoReserveStates", 0) + 1
    return out, nseats


def pr_rules(w, keep):
    """List, MMP, list + reserve (and the STV + reserve state-level sensitivity) for one weight
    vector; returns shares of the kept voters' weight."""
    den = w[keep].sum()
    r = {}
    for wyo, rk in (("double", "double_reserve"), ("triple", "triple_reserve")):
        A, B, _ = list_rule(wyo, w, keep)
        r[(wyo, "list")] = dict(A=pct(A, den), B=pct(w[keep & B].sum(), den))
        A, Bp, Bs, dbl, ns, gp = mmp_rule(w, wyo, keep)
        r[(wyo, "mmp")] = dict(A=pct(A, den), B=pct(w[keep & Bs].sum(), den), B_payloadDef=pct(w[keep & Bp].sum(), den),
                               doubleCountBound=pct(dbl, den), seats=ns,
                               gapByParty={p: pct(v, den) for p, v in gp.items() if v > 0})
        hdir = BASE / "data" / "outputs" / f"{MAPS[rk]['tree']}_turnout_l{STOP}_top{DEPTH}" / "house"
        rr, ns = reserve_rule(w, rk, keep, hdir / "stv_results_by_district.csv")
        for sysk in ("list", "stv"):
            o = rr[sysk]
            r[(wyo, "listReserve" if sysk == "list" else "stvReserveStateSurplus")] = dict(A=pct(o["A_mixed"], den), A_allStateLevel=pct(o["A_state"], den),
                                              B=pct(w[keep & o["B_pay"]].sum(), den),
                                              B_noSeatInState=pct(w[keep & o["B_state"]].sum(), den),
                                              doubleCountBound=pct(o["dbl"], den), seats=ns,
                                              multiDistrictNoReserveStates=rr["multiDistrictNoReserveStates"])
    for v in r.values():
        v["total"] = v["A"] + v["B"]
    return r


RULES = [("stv", "STV"), ("list", "Party list"), ("mmp", "MMP"), ("stvReserve", "STV + reserve"),
         ("listReserve", "List + reserve")]
STV_KEY = {("double", "stv"): "double", ("triple", "stv"): "triple",
           ("double", "stvReserve"): "double_reserve", ("triple", "stvReserve"): "triple_reserve"}


def all_rules(Wt, keep, pr=None, stv_runs=None):
    """{(map, rule): {A, B, total}} for the five rules."""
    pr = pr if pr is not None else pr_rules(Wt, keep)
    out = {}
    for wyo in ("double", "triple"):
        for rk, _ in RULES:
            if (wyo, rk) in STV_KEY:
                sm = stv_runs[STV_KEY[(wyo, rk)]] if stv_runs else stv_summary(stv_map(STV_KEY[(wyo, rk)], Wt), keep, Wt)
                out[(wyo, rk)] = dict(A=sm["A_nonB"], B=sm["B"], total=sm["total"], A_all=sm["A"])
            else:
                out[(wyo, rk)] = {m: pr[(wyo, rk)][m] for m in ("A", "B", "total")}
    return out


def main():
    t0 = time.time()
    alln = np.ones(N, bool)
    pr_in, pr_off = pr_rules(W, alln), pr_rules(W, notdc)
    checks = {}
    for wyo in ("double", "triple"):
        nat = payN[wyo][str(STOP)]["national"]
        L = pr_in[(wyo, "list")]
        checks[f"{wyo} list excess"] = (round(L["A"], 2), nat["excess"]["list"])
        checks[f"{wyo} list unrepresented"] = (round(L["B"], 2), nat["unrepresented"]["list"])
        checks[f"{wyo} list wasted = A + B"] = (round(L["A"] + L["B"], 2), nat["wasted"]["list"])
        M = pr_in[(wyo, "mmp")]
        checks[f"{wyo} mmp excess"] = (round(M["A"], 2), payM[wyo][str(STOP)]["excess"])
        checks[f"{wyo} mmp unrepresented (payload def)"] = (round(M["B_payloadDef"], 2), payM[wyo][str(STOP)]["unrepresented"])
        rn = payR[wyo][str(STOP)]
        checks[f"{wyo} list+reserve unrepresented"] = (round(pr_in[(wyo, "listReserve")]["B"], 2), rn["list"]["unrepresented"])
        checks[f"{wyo} stv+reserve first-choice unrepresented"] = (
            round(pr_in[(wyo, "stvReserveStateSurplus")]["B"], 2), rn["stv"]["unrepresented"])
    stv = {}
    for mkey in MAPS:
        s = stv_map(mkey)
        stv[mkey] = {"in": stv_summary(s, alln), "off": stv_summary(s, notdc),
                     "districtMismatchVsCheckpoint": s["n_mismatch"], "fallbackDistricts": s["n_fallback"]}
    for wyo, rk in (("double", "double_reserve"), ("triple", "triple_reserve")):
        checks[f"{wyo} stv unrepresented (top-K)"] = (round(stv[wyo]["in"]["B"], 2),
                                                      payN[wyo][str(STOP)]["national"]["unrepresented"]["stv"])
        checks[f"{wyo} stv+reserve ballotPathUnrep"] = (round(stv[rk]["in"]["B"], 2),
                                                        payR[wyo][str(STOP)]["stv"]["ballotPathUnrep"])
    bad = {k: v for k, v in checks.items() if abs(v[0] - v[1]) > 0.011}
    assert not bad, bad
    point = all_rules(W, notdc, pr_off, {k: v["off"] for k, v in stv.items()})

    # Sensitivity: the old whole-ballot quota V/(S+1) + 1 made STV depend on the scale of the
    # weights. Rerun with that +1, and with the weights doubled under the runner's exact quota.
    global QUOTA_PLUS
    sens = {}
    base_rows = {k: stv_map(k)["rows"].set_index("district").elected for k in MAPS}
    for lab, plus, scale in (("quotaPlusOne", 1.0, 1.0), ("weightsDoubled", R.QUOTA_MARGIN, 2.0)):
        QUOTA_PLUS = plus
        sens[lab] = {}
        for k in MAPS:
            s = stv_map(k, W * scale)
            sm = stv_summary(s, notdc, W * scale)
            el = s["rows"].set_index("district").elected
            changed = el.index[(el != base_rows[k]) & (s["rows"].set_index("district").state != DC)]
            seat_moves = 0
            for d in changed:
                a_, b_ = base_rows[k][d].split("|"), el[d].split("|")
                seat_moves += sum(max(0, b_.count(x) - a_.count(x)) for x in set(b_))
            sens[lab][k] = dict(A=sm["A_nonB"], B=sm["B"], total=sm["total"], districtsChanged=int(len(changed)),
                                seatsMoved=int(seat_moves))
    QUOTA_PLUS = R.QUOTA_MARGIN
    print(f"point estimates and checks done {time.time() - t0:.0f}s")

    # Respondent bootstrap: fixed parties, fixed districts and ballots; resample respondents with
    # replacement within state (each state keeps its n) and rerun every count, STV included
    # (slates are re-sized from each draw's shares, as the runner sizes them).
    rng = np.random.default_rng(SEED)
    by_state = {f: np.nonzero(state == f)[0] for f in np.unique(state)}
    draws = []
    for b in range(N_BOOT):
        cnt = np.zeros(N)
        for f, idx in by_state.items():
            np.add.at(cnt, rng.choice(idx, size=len(idx), replace=True), 1)
        rb = all_rules(W * cnt, notdc)
        draws.append({f"{k[0]}|{k[1]}|{m}": v[m] for k, v in rb.items() for m in ("A", "B", "total")})
        if (b + 1) % 25 == 0:
            print(f"  bootstrap {b + 1}/{N_BOOT} {time.time() - t0:.0f}s", flush=True)
    D = pd.DataFrame(draws)
    D.to_csv(OUT / "wasted_votes_bootstrap.csv", index=False)
    ci = {c: (float(D[c].quantile(.025)), float(D[c].quantile(.975))) for c in D.columns}

    result = {"checks": checks, "point": {f"{k[0]}|{k[1]}": v for k, v in point.items()},
              "pr_off": {f"{k[0]}|{k[1]}": v for k, v in pr_off.items()},
              "pr_in": {f"{k[0]}|{k[1]}": v for k, v in pr_in.items()}, "stv": stv, "ci": ci, "nBoot": N_BOOT,
              "stvSensitivity": sens,
              "bootMean": {c: float(D[c].mean()) for c in D.columns}}
    OUT_JSON.write_text(json.dumps(result, indent=1, default=float))
    write_md(result, D)
    print(f"wrote {OUT_JSON}\nwrote {OUT_FRAG}\nupdated {OUT_MD}  ({time.time() - t0:.0f}s)")


def prevalence_label(lo, hi, est):
    """research-statistics prevalence table (distance from the 50% midpoint)."""
    d, side = abs(est - 50), ("low" if est < 50 else "high")
    if not (lo <= 50 <= hi):
        return f"{'Strong evidence, Clearly' if d >= 20 else 'Moderate evidence, Likely'} {side}"
    return f"{'Weak, Possibly' if d >= 7.5 else 'Inconclusive, Mixed signal'} {side}"


def comparison_label(p):
    """research-statistics directional-probability table."""
    return ("Strong evidence" if p >= .95 else "Moderate evidence" if p >= .90
            else "Directional" if p >= .80 else "Inconclusive")


def write_md(res, D):
    pt, off, stv, ci = res["point"], res["pr_off"], res["stv"], res["ci"]
    f2 = lambda x: f"{x:.2f}"
    civ = lambda k, m: "{:.2f}-{:.2f}".format(*ci[f"{k}|{m}"])
    n_off = stv["double"]["off"]["nVoters"]
    L = []
    w = L.append
    w("## 12. Wasted votes, split into surplus and no preference elected")
    w("")
    w("Generated by `analysis/house_rule_cards/wasted_votes.py` (writes `wasted_votes.json`, `wasted_votes_bootstrap.csv`, "
      "and this section). Settings: top7, turnout stop 5%, rawMulti. Every share is % of turnout-weighted voters with DC "
      f"off: DC's {N - n_off} respondents and DC's seats leave numerator and denominator ({n_off:,} of {N:,} respondents; "
      f"{off['double|mmp']['seats']} seats double, {off['triple|mmp']['seats']:,} triple). A is surplus that elected no one "
      "further; B is voters whose ballot elected no one it marked; total = A + B. Intervals are 95% from "
      f"{res['nBoot']} respondent bootstrap draws (see Uncertainty).")
    w("")
    for wyo in ("double", "triple"):
        w(f"### {wyo.capitalize()} map")
        w("")
        w("| Rule | A surplus | B no preference elected | Total | Total, bootstrap 95% | Total, bootstrap mean |")
        w("|---|---:|---:|---:|---:|---:|")
        for rk, lab in RULES:
            v = pt[f"{wyo}|{rk}"]
            w(f"| {lab} | {f2(v['A'])} | {f2(v['B'])} | {f2(v['total'])} | {civ(wyo + '|' + rk, 'total')} | "
              f"{f2(res['bootMean'][wyo + '|' + rk + '|total'])} |")
        w("")
    labs = {prevalence_label(*ci[f"{wyo}|{rk}|total"], pt[f"{wyo}|{rk}"]["total"]) for wyo in ("double", "triple") for rk, _ in RULES}
    w(f"Signal, each total against the 50% midpoint: {', '.join(sorted(labs))} for all ten.")
    w("")
    w("Paired comparisons of totals on the same draws, P(first rule wastes fewer votes than the second):")
    w("")
    w("| Map | Comparison | Difference (pp) | P | Signal |")
    w("|---|---|---:|---:|---|")
    name = dict(RULES)
    order = {}
    for wyo in ("double", "triple"):
        ranked = sorted((rk for rk, _ in RULES), key=lambda rk: pt[f"{wyo}|{rk}"]["total"])
        order[wyo] = ranked
        for a, b in zip(ranked, ranked[1:]):
            p = float((D[f"{wyo}|{a}|total"] < D[f"{wyo}|{b}|total"]).mean())
            dlt = pt[f"{wyo}|{b}"]["total"] - pt[f"{wyo}|{a}"]["total"]
            w(f"| {wyo} | {name[a]} < {name[b]} | {dlt:.2f} | {p:.3f} | {comparison_label(p)} |")
    w("")
    w("### Reproduction checks (DC in, against the payloads)")
    w("")
    w("| Check | Recomputed | Payload |")
    w("|---|---:|---:|")
    for k, (a, b) in res["checks"].items():
        w(f"| {k} | {a} | {b} |")
    w("")
    w("List A + B reproduces `wasted.list` (20.98 double, 18.96 triple) because the builder defines wasted as exactly these "
      "two parts. With DC off the list figures move to A " + f"{f2(pt['double|list']['A'])} + B {f2(pt['double|list']['B'])}"
      + " double.")
    w("")
    s2, s3, sr2, sr3 = (stv[k]["off"] for k in ("double", "triple", "double_reserve", "triple_reserve"))
    lr2, lr3 = off["double|listReserve"], off["triple|listReserve"]
    m2, m3 = off["double|mmp"], off["triple|mmp"]
    w("### A: surplus, by rule")
    w("")
    w("- Party list: per district, each seated party's first-choice votes above seats x V/S (Hare quota, V the district's "
      "vote, S its seats). This is `national.excess.list`.")
    w("- MMP: per state, each seated party's votes above (district + top-off seats) x V/T, T the state's Wyoming-rule total. "
      "This is `houseMmpNational.json` `excess`.")
    w("- List + reserve: per state, each seated party's votes above (district + reserve seats) x V/T, T the state's total "
      "seats. States without a reserve (under 10 seats) allocate at district level; "
      f"{lr2['multiDistrictNoReserveStates']} (double) and {lr3['multiDistrictNoReserveStates']} (triple) of them have more "
      f"than one district. Counting every state at state level gives A {f2(lr2['A_allStateLevel'])} double / "
      f"{f2(lr3['A_allStateLevel'])} triple, against {f2(lr2['A'])} / {f2(lr3['A'])} as measured.")
    w("- STV and STV + reserve: `excess.stv` = 0.0 is a constant in `build_house_partylist.py`, not a count. The runner's "
      "round-by-round count is not on disk: it writes winners, vote weight, unrepresented weight and below-quota seats per "
      "district, nothing per round. Writing it would take a per-district ledger from `run_stv()` (per transfer: winner, "
      "surplus, value exhausted; at the end: holdings by elected and continuing candidate). Instead the script reruns the "
      "runner's own ballot construction (imported) through a copy of `run_stv()` with that ledger. All "
      f"{s2['nDistricts']}, {s3['nDistricts']}, {sr2['nDistricts']} and {sr3['nDistricts']} DC-off districts (double, triple, "
      "double reserve, triple reserve) reproduce the committed winners in election order, the unrepresented weight, the vote "
      "weight and the below-quota seat count; the runner and the checkpoint put every respondent in the same district. "
      "A for STV is surplus value that elected no one further, in three parts (% of voters):")
    w("")
    w("| Map | Exhausted at a surplus transfer | Last seat's surplus | Above quota at field collapse | A, all ballots |")
    w("|---|---:|---:|---:|---:|")
    for lab, s in (("double", s2), ("triple", s3), ("double reserve", sr2), ("triple reserve", sr3)):
        p = s["A_parts"]
        w(f"| {lab} | {f2(p['exh_s'])} | {f2(p['last_s'])} | {f2(p['end_x'])} | {f2(s['A'])} |")
    w("")
    w("  The headline tables' A drops the part carried by ballots already counted in B (see Total, below).")
    w(f"  - Exhausted at a surplus transfer: the winner's ballots carry their scaled surplus value to no continuing candidate.")
    w(f"  - Last seat's surplus: the candidate who fills the last seat by quota. The runner scales those ballots and moves "
      f"them to continuing candidates although no seat is left; a hand count would leave that surplus with the winner, so it "
      f"counts here.")
    w(f"  - Above quota at field collapse: when the continuing candidates number the seats left, the runner elects them all "
      f"without transfers, and a candidate already above quota keeps the excess. This part is most of STV's A, and it is "
      f"fragile to that end-game rule: if each collapse district's excess first topped up its below-quota winners, all-ballot A would "
      f"fall to {f2(s2['A_ifCollapseExcessToppedUp'])} double / {f2(s3['A_ifCollapseExcessToppedUp'])} triple "
      f"({f2(sr2['A_ifCollapseExcessToppedUp'])} / {f2(sr3['A_ifCollapseExcessToppedUp'])} reserve). That is a lower bound; "
      "ballots would have to rank those winners for the transfer to happen.")
    w(f"  - Quota is the runner's exact Droop quota, V/(S+1) in weighted vote units. Mean district V is "
      f"{s2['meanDistrictV']:.0f} (double), so the old whole-ballot +1 would raise each quota by "
      f"{s2['quotaPlusOneShare']:.1f}% on average ({s3['quotaPlusOneShare']:.1f}% triple).")
    w(f"  - STV + reserve A covers the district tier only, per the brief. Measured the list + reserve way (state-level "
      f"surplus on STV + reserve seats), A would be {f2(off['double|stvReserveStateSurplus']['A'])} double / "
      f"{f2(off['triple|stvReserveStateSurplus']['A'])} triple.")
    w(f"  - A counts {s2['districtsWithAnyA']} of {s2['nDistricts']} double districts and {s3['districtsWithAnyA']} of "
      f"{s3['nDistricts']} triple.")
    w("")
    w("### B: no preference elected, by rule")
    w("")
    w("- Party list: the first-choice party wins no seat in the voter's district (`unrepresented.list`).")
    w(f"- List + reserve: no seat for the first-choice party in the district and no reserve seat in the state "
      f"(`list.unrepresented`). The stricter reading, no seat anywhere in the state, gives {f2(lr2['B_noSeatInState'])} "
      f"double / {f2(lr3['B_noSeatInState'])} triple.")
    gp = sorted(m2["gapByParty"].items(), key=lambda x: -x[1])
    w(f"- MMP: the first-choice party holds no seat at all in the voter's state: {f2(m2['B'])} double / {f2(m3['B'])} "
      f"triple. The payload's `unrepresented` ({f2(m2['B_payloadDef'])} / {f2(m3['B_payloadDef'])} with DC off; 10.46 / "
      "1.52 with DC in) counts a voter as represented only by their own district's winner or a top-off seat in their state. "
      f"The difference, {f2(m2['B_payloadDef'] - m2['B'])} double / {f2(m3['B_payloadDef'] - m3['B'])} triple, is voters "
      "whose party won district seats elsewhere in the state, lost the voter's own district, and got no top-off seat. "
      "By party, double: " + ", ".join(f"{p} {v:.2f}" for p, v in gp) + ". NAT holds 192 of the 435 DC-off district seats and 27 of "
      "the 436 top-off seats on the double map (section 7).")
    w("- STV: none of the voter's top K = min(seats, 7) candidates won (`unrepresented.stv`). STV + reserve: the same test "
      "in the reserve map's districts (`stv.ballotPathUnrep`); reserve seats do not enter it.")
    w("")
    w("### Total, and where A and B overlap")
    w("")
    w("- List and MMP (state-level B): A and B are disjoint. B voters' parties hold no seat where A is measured, and A "
      "counts seated parties only.")
    w(f"- STV: a ballot can be in B and still carry surplus that exhausted (its candidate ranked below position K won). "
      f"Total = B + A on ballots outside B; the table's A is that. A on B ballots: {s2['A_onB']:.3f} double, "
      f"{s3['A_onB']:.3f} triple, {sr2['A_onB']:.3f} double reserve, {sr3['A_onB']:.3f} triple reserve.")
    w(f"- List + reserve with the payload's B: a party seated in the state can also have B voters, so some votes can sit "
      f"in both parts. Upper bound on that double count: {lr2['doubleCountBound']:.2f} double / "
      f"{lr3['doubleCountBound']:.2f} triple. With the stricter B (no seat in the state) the parts are disjoint and the "
      f"total is {f2(lr2['A'] + lr2['B_noSeatInState'])} / {f2(lr3['A'] + lr3['B_noSeatInState'])}. MMP with the "
      f"payload's B: bound {m2['doubleCountBound']:.2f} / {m3['doubleCountBound']:.2f}; A + payload B = "
      f"{f2(m2['A'] + m2['B_payloadDef'])} / {f2(m3['A'] + m3['B_payloadDef'])}.")
    w("")
    w("### STV vote ledger (DC off, % of voters)")
    w("")
    w("Where each STV vote sits when the count ends. Collapse-elected holdings include their value above quota.")
    w("")
    w("| Map | Winners elected at quota | Winners elected at collapse | Exhausted | With unelected candidates | One Droop quota per district |")
    w("|---|---:|---:|---:|---:|---:|")
    for lab, s in (("double", s2), ("triple", s3), ("double reserve", sr2), ("triple reserve", sr3)):
        g = s["ledger"]
        w(f"| {lab} | {f2(g['quotaHeld'])} | {f2(g['collapseHeld'])} | {f2(g['exhausted'])} | {f2(g['heldUnelected'])} | {f2(g['droopFloor'])} |")
    w("")
    w(f"Exhausted at an exclusion (neither A nor B): {f2(s2['exhElim'])} double, {f2(s3['exhElim'])} triple. The payload's "
      "`wasted.stv` (15.03 double, DC in) is the last column, one Droop quota per district, set rather than counted.")
    w("")
    w("### Uncertainty")
    w("")
    w(f"{res['nBoot']} bootstrap draws, seed 42: respondents resampled with replacement within state, then every count rerun "
      "(list, MMP, reserve allocation, and the STV count with slates re-sized from each draw's shares). Parties, ballots' "
      "party order and district assignments stay fixed, so the intervals carry vote noise only, not party uncertainty (the "
      "app's seat ranges re-cluster each draw).")
    w("")
    w("| Map | Rule | A | A 95% | B | B 95% |")
    w("|---|---|---:|---:|---:|---:|")
    outside = []
    for wyo in ("double", "triple"):
        for rk, lab in RULES:
            k = wyo + "|" + rk
            w(f"| {wyo} | {lab} | {f2(pt[k]['A'])} | {civ(k, 'A')} | {f2(pt[k]['B'])} | {civ(k, 'B')} |")
            for m in ("A", "B", "total"):
                lo, hi = ci[f"{k}|{m}"]
                if not lo <= pt[k][m] <= hi:
                    outside.append(f"{wyo} {lab} {m}")
    w("")
    w(f"Fragile: the bootstrap mean sits away from the point value for several rules, and {len(outside)} of 30 point "
      f"values fall outside their own percentile interval ({'; '.join(outside) if outside else 'none'}). Each part is a "
      "threshold count (a seat or a district winner flips when a party crosses a quotient), so it need not resample "
      "around its observed value; why it shifts which way is not tested here. Read the intervals as spread and the point "
      "values as the app's numbers. The paired comparisons difference each draw.")
    w("")
    sv = res["stvSensitivity"]
    w("STV sensitivity to the quota (the runner's quota is the exact V/(S+1); the old whole-ballot V/(S+1) + 1 made STV "
      "results depend on the arbitrary scale of the survey weights):")
    w("")
    w("| Map | As run: A / B / total | Quota V/(S+1) + 1: A / B / total, districts changed, seats moved | Weights doubled: A / B / total, districts changed, seats moved |")
    w("|---|---:|---:|---:|")
    for k, lab in (("double", "double"), ("triple", "triple"), ("double_reserve", "double reserve"), ("triple_reserve", "triple reserve")):
        b0 = stv[k]["off"]
        a1, a2 = sv["quotaPlusOne"][k], sv["weightsDoubled"][k]
        w(f"| {lab} | {f2(b0['A_nonB'])} / {f2(b0['B'])} / {f2(b0['total'])} | {f2(a1['A'])} / {f2(a1['B'])} / "
          f"{f2(a1['total'])}, {a1['districtsChanged']}, {a1['seatsMoved']} | {f2(a2['A'])} / {f2(a2['B'])} / "
          f"{f2(a2['total'])}, {a2['districtsChanged']}, {a2['seatsMoved']} |")
    w("")
    w("### D: today's House baseline (35.8 and 14.2)")
    w("")
    w("- Not available to recompute. Both constants entered in 58f05d6e (2026-07-21, `PartyListView.tsx`) with the comment "
      "\"Real 2024 U.S. House (computed from district returns, 435 seats): 35.8% of voters backed a losing candidate; 14.2% "
      "of votes were surplus above 50% for winners.\" The district returns were never committed: no 2024 House "
      "district-level file exists in the working tree or in git history. The commit message and `docs/` do not name a "
      "source.")
    w("- The one 2024 House file, `results/post_recs/Current Congressional Inequality.csv` (read into "
      "`fptpDisproportionality.json`), holds per-state GOP and DEM vote percentages and seat counts for 50 states: no "
      "district rows, no vote totals. Neither part can be computed from it.")
    w("- The comment's definitions are the ones asked for here (B = votes for losing candidates; A = winner's votes above "
      "50%). Two things it does not record: whether A is above 50% or above 50% + 1 vote, and how uncontested races were "
      "handled. Today's House B is measured on real ballots and the rules above on modelled ones.")
    w("")
    frag = "\n".join(L) + "\n"
    OUT_FRAG.write_text(frag)
    md = OUT_MD.read_text()
    md = re.split(r"\n## 12\. ", md)[0].rstrip("\n") + "\n\n" + frag
    OUT_MD.write_text(md)


if __name__ == "__main__":
    if "--render" in sys.argv:      # re-render the md from saved outputs, no recount
        write_md(json.loads(OUT_JSON.read_text()), pd.read_csv(OUT / "wasted_votes_bootstrap.csv"))
    else:
        main()
