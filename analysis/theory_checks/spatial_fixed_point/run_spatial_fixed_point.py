#!/usr/bin/env python3
"""Spatial fixed point: hard nearest-mean assignment under one pooled covariance, iterated.

Starting point is the "pooled" ballot of analysis/theory_checks/equal_prior/run_middle_ballots.py,
built the same way: consolidate.m_step(X, P, unit weights) on the saved responsibilities gives each
live party's soft count W_k, mean mu_k and covariance S_k; pooled = sum W_k S_k / sum W_k.

Each iteration: assign every respondent to the nearest mean by Mahalanobis distance under the pooled
covariance (equal priors, shared covariance, so this is the pooled ballot's first choice), then
recompute means and pooled covariance with m_step on the one-hot assignments, unit weights (the
starting point's convention). Stop when no assignment changes, or at 200 iterations.

Iteration 1 assignment = argmax of the pooled ballot; it reproduces the 79.81% weighted agreement with
`cluster` (middle_ballots.json, first_choice_equals_current_cluster_pct.pooled) and the script
asserts it.

Sensitivity (not the main result): the same loop with commonpostweight as the M-step weight
throughout, start included. Sampling intervals: 200 bootstrap resamples of respondents (seed 42),
each rerunning the whole loop from the starting point rebuilt on the resample, with the typology's
posteriors held fixed (no re-clustering).

Provenance
  data/processed/typology_cluster_assignments.csv  n = 49,431 CES 2024 respondents (fielded
      fall 2024 / post-election wave), typology of 2026-11-04; prob_cluster_0..9 positional,
      slot 4 empty; `cluster` = current party.
  data/processed/efa_factor_scores.csv  FS_RT/TR/SO/PC (raw clustering scores), commonpostweight.
  Files are row-aligned on caseid (asserted). Live parties from pipeline/party_codes.py.

  python3 analysis/theory_checks/spatial_fixed_point/run_spatial_fixed_point.py
Writes outputs/spatial_fixed_point.json and outputs/spatial_fixed_point.log beside this script.
"""
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path[:0] = [str(BASE / "pipeline"), str(BASE / "analysis" / "consolidation")]
from consolidate import FACTORS, m_step  # noqa: E402
from party_codes import CLUSTER_TO_PARTY, LEFT_RIGHT, LIVE_CLUSTERS, PARTY_TO_CLUSTER  # noqa: E402

PROB_COLS = [f"prob_cluster_{k}" for k in range(10)]
MAX_ITER = 200
N_BOOT = 200
SEED = 42
OUT = HERE / "outputs"
LIVE = sorted(LIVE_CLUSTERS)
ORDER = [PARTY_TO_CLUSTER[p] for p in LEFT_RIGHT]


def load():
    typ = pd.read_csv(BASE / "data/processed/typology_cluster_assignments.csv")
    efa = pd.read_csv(BASE / "data/processed/efa_factor_scores.csv")
    assert np.array_equal(typ.caseid.values, efa.caseid.values), "not row-aligned on caseid"
    assert not typ.caseid.duplicated().any()
    X = efa[FACTORS].to_numpy(np.float64)
    assert np.isfinite(X).all()
    cpw = efa["commonpostweight"].to_numpy(np.float64)
    P = typ[PROB_COLS].to_numpy(np.float64)
    cur = typ["cluster"].to_numpy().astype(int)
    assert np.array_equal(cur, P.argmax(1))
    return X, cpw, P, cur


def pooled_params(X, R, w):
    """Means (10 x d, NaN for empty slots), pooled covariance, counts, as run_middle_ballots builds them."""
    comp = m_step(X, R, w)
    mu = np.full((10, X.shape[1]), np.nan)
    W = np.zeros(10)
    for k, (Wk, m, _) in comp.items():
        mu[k], W[k] = m, Wk
    pooled = sum(c[0] * c[2] for c in comp.values()) / sum(c[0] for c in comp.values())
    return mu, pooled, W


def assign(X, mu, pooled):
    Pinv = np.linalg.inv(pooled)
    D = np.full((len(X), 10), np.inf)
    for k in range(10):
        if np.isfinite(mu[k]).all():
            d = X - mu[k]
            D[:, k] = np.einsum("ij,jk,ik->i", d, Pinv, d)
    return D.argmin(1)


def one_hot(a):
    R = np.zeros((len(a), 10))
    R[np.arange(len(a)), a] = 1.0
    return R


def fixed_point(X, P, w_mstep, start_R=None):
    """Returns start params, per-iteration assignments, and per-iteration recomputed means.
    start_R, if given, seeds the first assignment's means/covariance instead of P (drift is still
    measured from the P-based starting centers)."""
    mu0, pooled0, _ = pooled_params(X, P, w_mstep)
    mu, pooled = (mu0, pooled0) if start_R is None else pooled_params(X, start_R, w_mstep)[:2]
    assigns, mus, prev = [], [], None
    for it in range(1, MAX_ITER + 1):
        a = assign(X, mu, pooled)
        mu, pooled, _ = pooled_params(X, one_hot(a), w_mstep)
        assigns.append(a)
        mus.append(mu)
        if prev is not None and np.array_equal(a, prev):
            return mu0, pooled0, assigns, mus, it, True
        prev = a
    return mu0, pooled0, assigns, mus, MAX_ITER, False


def shares(a, w):
    return {CLUSTER_TO_PARTY[k]: float(w[a == k].sum() / w.sum()) for k in LIVE}


def drift(mu, mu0, pooled0):
    sd = np.sqrt(np.diag(pooled0))
    Pinv = np.linalg.inv(pooled0)
    out = {}
    for k in LIVE:
        if not np.isfinite(mu[k]).all():
            out[CLUSTER_TO_PARTY[k]] = None
            continue
        d = mu[k] - mu0[k]
        out[CLUSTER_TO_PARTY[k]] = {"per_factor_sd": dict(zip(FACTORS, (d / sd).tolist())),
                                    "mahalanobis": float(np.sqrt(d @ Pinv @ d))}
    return out


def summarize(X, cpw, P, cur, w_mstep, start_R=None):
    mu0, pooled0, assigns, mus, iters, converged = fixed_point(X, P, w_mstep, start_R)
    ones = np.ones(len(X))
    res = {"iterations": iters, "converged_flag": converged,
           "current_share_weighted": shares(cur, cpw), "current_share_unweighted": shares(cur, ones),
           "pooled_sd": dict(zip(FACTORS, np.sqrt(np.diag(pooled0)).tolist())),
           "changes_per_iteration": [int((assigns[i] != assigns[i - 1]).sum()) for i in range(1, len(assigns))]}
    # reference: means rebuilt from hard current clusters, same weights (what hardening alone does)
    mu_hard, _, _ = pooled_params(X, one_hot(cur), w_mstep)
    res["reference_hard_current_cluster_drift"] = drift(mu_hard, mu0, pooled0)
    for tag, i in (("iteration_1", 0), ("converged", len(assigns) - 1)):
        a = assigns[i]
        res[tag] = {
            "share_weighted": shares(a, cpw), "share_unweighted": shares(a, ones),
            "n": {CLUSTER_TO_PARTY[k]: int((a == k).sum()) for k in LIVE},
            "differs_from_cluster_weighted": float(cpw[a != cur].sum() / cpw.sum()),
            "differs_from_cluster_unweighted": float((a != cur).mean()),
            "drift_of_recomputed_center": drift(mus[i], mu0, pooled0),
            "below_1pct_weighted": [CLUSTER_TO_PARTY[k] for k in LIVE if cpw[a == k].sum() / cpw.sum() < 0.01],
            "empty": [CLUSTER_TO_PARTY[k] for k in LIVE if not (a == k).any()]}
    return res, assigns


def bootstrap(X, cpw, P, cur):
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(N_BOOT):
        idx = rng.integers(0, len(X), len(X))
        r, _ = summarize(X[idx], cpw[idx], P[idx], cur[idx], np.ones(len(idx)))
        draws.append(r)
    return draws


def q(v):
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def main():
    OUT.mkdir(exist_ok=True)
    X, cpw, P, cur = load()
    main_res, assigns = summarize(X, cpw, P, cur, np.ones(len(X)))
    agree = round(100 * (1 - main_res["iteration_1"]["differs_from_cluster_weighted"]), 2)
    ref = json.loads((BASE / "analysis/theory_checks/equal_prior/outputs/middle_ballots.json").read_text())
    assert agree == ref["first_choice_equals_current_cluster_pct"]["pooled"], (agree, ref)
    main_res["pooled_ballot_agreement_pct_weighted"] = agree

    sens, _ = summarize(X, cpw, P, cur, cpw)
    sens_hard, a_hard = summarize(X, cpw, P, cur, np.ones(len(X)), one_hot(cur))
    sens_hard["same_fixed_point_as_main"] = bool(np.array_equal(a_hard[-1], assigns[-1]))

    draws = bootstrap(X, cpw, P, cur)
    boot = {"n_draws": N_BOOT, "seed": SEED,
            "iterations": q([d["iterations"] for d in draws]),
            "converged_all": all(d["converged_flag"] for d in draws)}
    for tag in ("iteration_1", "converged"):
        boot[tag] = {"differs_from_cluster_weighted": q([d[tag]["differs_from_cluster_weighted"] for d in draws]),
                     "share_weighted": {p: q([d[tag]["share_weighted"][p] for d in draws]) for p in LEFT_RIGHT},
                     "mahalanobis_drift": {p: q([(d[tag]["drift_of_recomputed_center"][p] or {"mahalanobis": np.nan})["mahalanobis"]
                                                 for d in draws]) for p in LEFT_RIGHT},
                     "any_below_1pct_draws": sum(bool(d[tag]["below_1pct_weighted"]) for d in draws),
                     "any_empty_draws": sum(bool(d[tag]["empty"]) for d in draws)}

    kish = cpw.sum() ** 2 / (cpw ** 2).sum()
    out = {"n": len(X), "kish_effective_n": kish, "main_unit_weights": main_res,
           "sensitivity_cpw_weighted_mstep": sens,
           "sensitivity_start_from_hard_clusters": sens_hard, "bootstrap_unit_weights": boot}
    (OUT / "spatial_fixed_point.json").write_text(json.dumps(out, indent=1))

    buf = io.StringIO()
    with redirect_stdout(buf):
        report(out)
    (OUT / "spatial_fixed_point.log").write_text(buf.getvalue())
    print(buf.getvalue())


def report(out):
    m, s, b = out["main_unit_weights"], out["sensitivity_cpw_weighted_mstep"], out["bootstrap_unit_weights"]
    print(f"n = {out['n']}, Kish effective n = {out['kish_effective_n']:.0f}")
    print(f"pooled-ballot agreement with cluster (weighted): {m['pooled_ballot_agreement_pct_weighted']}%")
    print(f"iterations: {m['iterations']} converged={m['converged_flag']}; changes per iteration: {m['changes_per_iteration']}")
    print("pooled SD per factor:", {k: round(v, 3) for k, v in m["pooled_sd"].items()})
    for tag in ("iteration_1", "converged"):
        r = m[tag]
        print(f"\n== {tag} (unit-weight M-step) ==")
        print(f"assignment differs from cluster: weighted {100*r['differs_from_cluster_weighted']:.2f}%  "
              f"unweighted {100*r['differs_from_cluster_unweighted']:.2f}%  boot95 {[round(100*x,2) for x in b[tag]['differs_from_cluster_weighted']]}")
        print("below 1%:", r["below_1pct_weighted"], " empty:", r["empty"],
              f" (bootstrap draws with any <1%: {b[tag]['any_below_1pct_draws']}/{b['n_draws']}, any empty: {b[tag]['any_empty_draws']})")
        print(f"{'party':5} {'cur_w':>6} {'new_w':>6} {'boot95':>13} {'cur_u':>6} {'new_u':>6} {'n':>6} "
              + " ".join(f"{f:>6}" for f in FACTORS) + f" {'mahal':>6} {'boot95':>12}")
        for p in LEFT_RIGHT:
            d = r["drift_of_recomputed_center"][p]
            lo, hi = b[tag]["share_weighted"][p]
            mlo, mhi = b[tag]["mahalanobis_drift"][p]
            print(f"{p:5} {100*m['current_share_weighted'][p]:6.2f} {100*r['share_weighted'][p]:6.2f} "
                  f"{100*lo:6.2f}-{100*hi:5.2f} {100*m['current_share_unweighted'][p]:6.2f} {100*r['share_unweighted'][p]:6.2f} "
                  f"{r['n'][p]:6d} " + " ".join(f"{d['per_factor_sd'][f]:+6.2f}" for f in FACTORS)
                  + f" {d['mahalanobis']:6.2f} {mlo:5.2f}-{mhi:5.2f}")
    print("\nreference: drift of means rebuilt from hard current clusters (no reassignment), Mahalanobis:")
    print({p: round(v["mahalanobis"], 3) for p, v in m["reference_hard_current_cluster_drift"].items()})
    print(f"\n== sensitivity: commonpostweight in the M-step ==  iterations {s['iterations']} converged={s['converged_flag']}")
    print(f"differs from cluster at convergence (weighted): {100*s['converged']['differs_from_cluster_weighted']:.2f}%; "
          f"iteration 1: {100*s['iteration_1']['differs_from_cluster_weighted']:.2f}%")
    print("below 1%:", s["converged"]["below_1pct_weighted"], " empty:", s["converged"]["empty"])
    for p in LEFT_RIGHT:
        print(f"{p:5} share_w {100*s['converged']['share_weighted'][p]:6.2f}  mahal drift {s['converged']['drift_of_recomputed_center'][p]['mahalanobis']:.2f}")
    h = out["sensitivity_start_from_hard_clusters"]
    print(f"\n== sensitivity: start from means of hard current clusters ==  iterations {h['iterations']} "
          f"converged={h['converged_flag']} same fixed point as main={h['same_fixed_point_as_main']}")
    print(f"differs from cluster at convergence (weighted): {100*h['converged']['differs_from_cluster_weighted']:.2f}%")
    print(f"\nbootstrap: iterations 95% {b['iterations']}, all converged={b['converged_all']}")


if __name__ == "__main__":
    main()
