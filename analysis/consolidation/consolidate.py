#!/usr/bin/env python3
"""Consolidation view prototype: under-seated parties fold one at a time into their closest neighbour.

Rules (docs/framework.md "The consolidation view", ruled 2026-12-07, fixed before any result):
  1. Fold test: a party qualifies when its House STV seat share is under half its first-choice vote
     share (seat return < 0.5). STV, top-7 ballots, 5% turnout stop; double and triple maps separately.
  2. One fold at a time: the qualifying party with the lowest seat return folds; rerun; re-test.
  3. Absorber: the party whose shape overlaps the folding party's most, by the Bhattacharyya
     coefficient of analysis/fusion/coalitions.py. A shape is party_shapes(): the weighted mean and
     covariance of a party's first-choice voters on FS_RT, FS_TR, FS_SO, FS_PC, weighted as fusion
     weights them (commonpostweight x cluster turnout at the stop). The coefficient is unchanged by
     any invertible linear map of the factors, so raw and fusion's keyed, standardized scores agree.
  4. Widening: the absorber's mixture component becomes the moment-matched merge of the two
     components (weights add, mean is the weight-weighted mean, covariance includes the
     between-means term). Components come from one M-step on the saved responsibilities,
     unweighted as the DPGMM was fit (--mstep weighted: by commonpostweight). Every respondent's
     posterior is then recomputed with the merged component
     in the absorber's slot and the folded slot empty. Parameters carry forward from fold to fold:
     each fold touches only the two components it merges.
  Elections: house_runner.py, the dissolve harness's path (pipeline/build_dissolve_scenarios.py).
  Comparison: the same fold sequence as a next-choice dissolve (posterior column zeroed, renormalized).

Provenance
  data/processed/typology_cluster_assignments.csv  n = 49,431 CES 2024 respondents; prob_cluster_0..9
      positional, slot 4 empty; written 2026-11-04 by analysis/efa/pipeline/dpgmm_clustering.py (seed 52)
  data/processed/efa_factor_scores.csv             FS_RT/TR/SO/PC, commonpostweight; row-aligned by caseid
  data/processed/turnout_propensity.csv            per-respondent cluster turnout (validated 2024)
  data/outputs/canonical{,_triple}/                district apportionment and voter-district checkpoint
  data/dissolve_store/<KEY>/housePartyList.top7.json  cross-check for the dissolve runs, when present
Deterministic: the House runner seeds its own RNGs (42, 43) and breaks ties by pipeline/tiebreak.py;
nothing here draws random numbers. SEED is recorded for convention.

  python3 analysis/consolidation/consolidate.py                    # ~30 s; outputs/consolidation_unweighted.json
  python3 analysis/consolidation/consolidate.py --mstep weighted   # outputs/consolidation_weighted.json
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import multivariate_normal

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path[:0] = [str(HERE), str(BASE), str(BASE / "pipeline")]
import house_runner as hr  # noqa: E402
from analysis.fusion.coalitions import bhattacharyya, party_shapes  # noqa: E402
from party_codes import ALL_PARTIES, LEFT_RIGHT, PARTY_TO_CLUSTER  # noqa: E402

SEED = 42
STOP = 5
FACTORS = ["FS_RT", "FS_TR", "FS_SO", "FS_PC"]
PROB_COLS = hr.PROB_COLS
FOLD_BELOW = 0.5
MAPS = {"double": "canonical", "triple": "canonical_triple"}
OUT = HERE / "outputs"
STORE = BASE / "data" / "dissolve_store"


# ── data ─────────────────────────────────────────────────────────────────────

def load():
    typ = pd.read_csv(BASE / "data/processed/typology_cluster_assignments.csv")
    efa = pd.read_csv(BASE / "data/processed/efa_factor_scores.csv")
    turn = pd.read_csv(BASE / "data/processed/turnout_propensity.csv")
    assert np.array_equal(typ.caseid.values, efa.caseid.values), "typology and EFA files not row-aligned"
    assert np.array_equal(turn.caseid.values, efa.caseid.values), "turnout file not row-aligned"
    X = efa[FACTORS].to_numpy(np.float64)
    cpw = efa["commonpostweight"].to_numpy(np.float64)
    t = turn["turnout_cluster"].to_numpy(np.float64)
    w_stop = cpw * (t + STOP / 100 * (1 - t))  # pipeline/pure_only/turnout_weights.py, fusion stop_weights
    R = typ[PROB_COLS].to_numpy(np.float64)
    return X, cpw, w_stop, R


# ── mixture components ───────────────────────────────────────────────────────

def m_step(X, R, w):
    """{slot: (weight, mean, covariance)} from responsibilities R, observations weighted by w.
    Weight is the component's weighted soft count; mixing proportions are weight / total."""
    comp = {}
    for k in range(R.shape[1]):
        r = R[:, k] * w
        W = r.sum()
        if W <= 0:
            continue
        mu = r @ X / W
        d = X - mu
        comp[k] = (W, mu, (d * r[:, None]).T @ d / W)
    return comp


def e_step(X, comp):
    L = np.full((len(X), 10), -np.inf)
    total = sum(c[0] for c in comp.values())
    for k, (W, mu, S) in comp.items():
        L[:, k] = np.log(W / total) + multivariate_normal(mu, S).logpdf(X)
    return np.exp(L - logsumexp(L, axis=1, keepdims=True))


def merge(comp, a, f):
    """Moment-matched merge of component f into a; f's slot is removed."""
    Wa, ma, Sa = comp[a]
    Wf, mf, Sf = comp[f]
    W = Wa + Wf
    m = (Wa * ma + Wf * mf) / W
    S = (Wa * (Sa + np.outer(ma - m, ma - m)) + Wf * (Sf + np.outer(mf - m, mf - m))) / W
    out = {k: v for k, v in comp.items() if k not in (a, f)}
    out[a] = (W, m, S)
    return out, Wf / W, m - ma


# ── measures ─────────────────────────────────────────────────────────────────

def first_choice(P):
    return P.argmax(axis=1)


def vote_shares(P, w):
    fc = first_choice(P)
    v = np.bincount(fc, weights=w, minlength=10)
    return v / v.sum()


def enpp(seats: dict) -> float:
    s = np.array([v for v in seats.values() if v], dtype=float)
    s /= s.sum()
    return float(1 / (s ** 2).sum())


def seat_returns(stv: dict, vs: np.ndarray, live: list) -> dict:
    total = sum(stv.values())
    return {p: float((stv.get(p, 0) / total) / vs[PARTY_TO_CLUSTER[p]]) for p in live}


def overlaps(X, P, w, f: str, live: list) -> dict:
    mean, cov = party_shapes(X, first_choice(P), w, 10)
    k = PARTY_TO_CLUSTER[f]
    return {p: bhattacharyya(mean[k], cov[k], mean[PARTY_TO_CLUSTER[p]], cov[PARTY_TO_CLUSTER[p]])
            for p in live if p != f}


def core_loss(P_before, P_after, w, a: str) -> tuple[float, dict]:
    """Share (weighted) of the absorber's pre-merge first-choice voters whose first choice changes,
    and where they go (% of the absorber's pre-merge voters)."""
    k = PARTY_TO_CLUSTER[a]
    own = first_choice(P_before) == k
    moved = own & (first_choice(P_after) != k)
    dest = np.bincount(first_choice(P_after)[moved], weights=w[moved], minlength=10) / w[own].sum() * 100
    return float(w[moved].sum() / w[own].sum()), {ALL_PARTIES[j]: round(float(v), 2) for j, v in enumerate(dest) if v > 0}


def spm(map_key: str) -> float:
    app = pd.read_csv(BASE / "data/outputs" / MAPS[map_key] / "district_apportionment.csv")
    S = app["seat_count"].sum()
    return float((S / len(app) * S) ** (1 / 6))


def store_dissolve(dropped: list, map_key: str):
    key = "-".join(p for p in LEFT_RIGHT if p in dropped)
    f = STORE / key / "housePartyList.top7.json"
    if not f.exists():
        return None
    nat = json.load(gzip.open(f, "rt"))[map_key][str(STOP)]["national"]
    return {"stv": nat["stvSeats"], "list": nat["listSeats"]}


def ordered(seats: dict) -> dict:
    return {p: seats.get(p, 0) for p in LEFT_RIGHT}


# ── the sequence ─────────────────────────────────────────────────────────────

def fold_sequence(map_key, X, w_stop, R, comp0, baseline):
    live = list(LEFT_RIGHT)
    P, comp, res = R, comp0, baseline
    steps = [{"step": 0, "folded": None, "stv": ordered(res["stv"]), "list": ordered(res["list"]),
              "enpp_stv": enpp(res["stv"]), "enpp_list": enpp(res["list"])}]
    while True:
        vs = vote_shares(P, w_stop)
        ret = seat_returns(res["stv"], vs, live)
        steps[-1]["vote_share"] = {p: round(100 * vs[PARTY_TO_CLUSTER[p]], 2) for p in live}
        steps[-1]["seat_return"] = {p: round(r, 4) for p, r in ret.items()}
        qual = sorted((r, p) for p, r in ret.items() if r < FOLD_BELOW)
        if not qual:
            break
        if len(qual) > 1 and qual[0][0] == qual[1][0]:
            raise SystemExit(f"{map_key}: tie for lowest seat return {qual[:2]}; the rules give no tie-break")
        r_f, f = qual[0]
        ov = overlaps(X, P, w_stop, f, live)
        a = max(ov, key=ov.get)
        if sorted(ov.values())[-1] == sorted(ov.values())[-2]:
            raise SystemExit(f"{map_key}: tie for the closest shape to {f}; the rules give no tie-break")
        comp_new, share_f, shift = merge(comp, PARTY_TO_CLUSTER[a], PARTY_TO_CLUSTER[f])
        P_new = e_step(X, comp_new)
        loss, dest = core_loss(P, P_new, w_stop, a)
        # Of that loss, the part the reparameterization alone causes (nonzero only at the first fold,
        # where P is the saved posterior rather than e_step of the current components).
        loss_recon, _ = core_loss(P, e_step(X, comp), w_stop, a)
        live = [p for p in live if p != f]
        dropped = [p for p in LEFT_RIGHT if p not in live]
        res = hr.run_many([(P_new, dropped, [map_key])], procs=1)[0][map_key]
        steps.append({
            "step": len(steps), "folded": f, "absorber": a, "seat_return_at_fold": round(r_f, 4),
            "overlap_with_folded": {p: round(v, 2) for p, v in sorted(ov.items(), key=lambda kv: -kv[1])},
            "folded_share_of_combined_weight": round(share_f, 4),
            "absorber_mean_shift_raw_factors": dict(zip(FACTORS, np.round(shift, 4).tolist())),
            "core_voter_loss": round(loss, 4), "core_voter_loss_from_reconstruction_alone": round(loss_recon, 4),
            "core_voters_moved_to_pct": dest,
            "stv": ordered(res["stv"]), "list": ordered(res["list"]),
            "enpp_stv": enpp(res["stv"]), "enpp_list": enpp(res["list"]),
        })
        P, comp = P_new, comp_new
    return steps


def dissolve_sequence(map_key, R, w_stop, folds):
    jobs = []
    for i in range(1, len(folds) + 1):
        P = R.copy()
        P[:, [PARTY_TO_CLUSTER[p] for p in folds[:i]]] = 0
        P /= P.sum(axis=1, keepdims=True)
        jobs.append((P, folds[:i], [map_key]))
    out = []
    for i, r in enumerate(hr.run_many(jobs, procs=4) if jobs else []):
        r = r[map_key]
        P = jobs[i][0]
        live = [p for p in LEFT_RIGHT if p not in folds[:i + 1]]
        vs = vote_shares(P, w_stop)
        store = store_dissolve(folds[:i + 1], map_key)
        out.append({"dissolved": folds[:i + 1], "stv": ordered(r["stv"]), "list": ordered(r["list"]),
                    "enpp_stv": enpp(r["stv"]), "enpp_list": enpp(r["list"]),
                    "seat_return": {p: round(v, 4) for p, v in seat_returns(r["stv"], vs, live).items()},
                    "matches_dissolve_store": None if store is None else
                    (store["stv"] == {k: v for k, v in r["stv"].items() if v} and
                     store["list"] == {k: v for k, v in r["list"].items() if v})})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mstep", choices=["unweighted", "weighted"], default="unweighted",
                    help="observation weights in the component rebuild: none, as the DPGMM was fit "
                         "(default, ruled after the first run), or commonpostweight")
    mode = ap.parse_args().mstep
    X, cpw, w_stop, R = load()
    comp0 = m_step(X, R, cpw if mode == "weighted" else np.ones(len(X)))
    Q = e_step(X, comp0)
    diff = np.abs(Q - R)
    fc_changed = first_choice(Q) != first_choice(R)
    recon = {
        "max_abs_diff": float(diff.max()), "mean_abs_diff": float(diff.mean()),
        "p99_row_max_abs_diff": float(np.quantile(diff.max(axis=1), 0.99)),
        "first_choice_changed_unweighted_pct": float(100 * fc_changed.mean()),
        "first_choice_changed_weighted_pct": float(100 * w_stop[fc_changed].sum() / w_stop.sum()),
    }
    recon["mstep"] = mode
    print("M-step reconstruction vs saved posteriors:", json.dumps(recon, indent=1))

    base, ctrl = hr.run_many([(None, [], list(MAPS)), (Q, [], list(MAPS))], procs=2)
    committed = json.loads((BASE / "viz/public/data/housePartyList.json").read_text())["top7"]
    parity = {m: (base[m]["stv"] == committed[m][str(STOP)]["national"]["stvSeats"] and
                  base[m]["list"] == committed[m][str(STOP)]["national"]["listSeats"]) for m in MAPS}
    print("harness baseline reproduces committed housePartyList.json top7/5%:", parity)
    assert all(parity.values()), "harness does not reproduce the committed baseline"

    result = {"seed": SEED, "stop": STOP, "depth": 7, "reconstruction": recon,
              "baseline_parity_with_committed": parity, "maps": {}}
    for m in MAPS:
        steps = fold_sequence(m, X, w_stop, R, comp0, base[m])
        folds = [s["folded"] for s in steps[1:]]
        result["maps"][m] = {
            "seat_product_model": spm(m),
            "total_seats": sum(base[m]["stv"].values()),
            "reconstruction_control": {"stv": ordered(ctrl[m]["stv"]), "list": ordered(ctrl[m]["list"]),
                                       "enpp_stv": enpp(ctrl[m]["stv"]), "enpp_list": enpp(ctrl[m]["list"])},
            "merge": steps,
            "dissolve": dissolve_sequence(m, R, w_stop, folds),
        }
        report(m, result["maps"][m])
    OUT.mkdir(exist_ok=True)
    result["mstep"] = mode
    out = OUT / f"consolidation_{mode}.json"
    out.write_text(json.dumps(result, indent=1))
    print(f"\nwrote {out}")


def report(m, r):
    print(f"\n=== {m} map: {r['total_seats']} seats, Seat Product Model reference {r['seat_product_model']:.2f} ===")
    print("baseline seat return:", r["merge"][0]["seat_return"])
    c = r["reconstruction_control"]
    print(f"reconstruction control (no merge): STV {c['stv']}  ENPP {c['enpp_stv']:.2f} / list {c['enpp_list']:.2f}")
    for s in r["merge"]:
        head = "baseline" if not s["step"] else (
            f"fold {s['step']}: {s['folded']} -> {s['absorber']} at seat return {s['seat_return_at_fold']:.3f}; "
            f"overlap {s['overlap_with_folded']}; folded share {s['folded_share_of_combined_weight']:.3f}; "
            f"core loss {100 * s['core_voter_loss']:.2f}% (reconstruction alone {100 * s['core_voter_loss_from_reconstruction_alone']:.2f}%) "
            f"to {s['core_voters_moved_to_pct']}")
        print(head)
        print(f"   STV {s['stv']}  ENPP {s['enpp_stv']:.2f}")
        print(f"   List {s['list']}  ENPP {s['enpp_list']:.2f}")
        if "seat_return" in s:
            print(f"   seat return after: {s['seat_return']}")
    for d in r["dissolve"]:
        print(f"dissolve {d['dissolved']}: STV {d['stv']} ENPP {d['enpp_stv']:.2f}; List ENPP {d['enpp_list']:.2f}; "
              f"store match {d['matches_dissolve_store']}")
        print(f"   seat return: {d['seat_return']}")


if __name__ == "__main__":
    main()
