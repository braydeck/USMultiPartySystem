#!/usr/bin/env python3
"""Task 2: how much the DPGMM mixing weight (party size) changes each voter's party ranking.

Ballots rank candidates by posterior membership p_k ∝ π_k · N(x | μ_k, Σ_k)
(pipeline/pure_only/generate_pure_multi_ballots.compute_candidate_scores_prob). The
equal-prior posterior p'_k ∝ p_k / π_k removes the size term. This compares the party
ranking under p and p' per respondent. It measures; it changes nothing in the pipeline.

Provenance
  data/processed/typology_cluster_assignments.csv  (n = 49,431 CES 2024 respondents, written
  2026-11-04 by analysis/efa/pipeline/dpgmm_clustering.py, seed 52; prob_cluster_0..9
  positional, slot 4 empty; commonpostweight). Fitted mixing weights are not saved anywhere.
  π_k is estimated two ways:
    (a) primary, as briefed: unweighted mean of prob_cluster_k over all rows;
    (b) check: refit seed 52 with the production settings and read exp(E[log π_k]) from
        sklearn's _estimate_log_weights(), the exact term predict_proba multiplies in.
        Only used if the refit reproduces the saved posteriors.
Seed 42 for the bootstrap of the summary shares; the refit uses the production seed 52.

  python3 analysis/theory_checks/party_size_prior.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(BASE / "pipeline"))
from party_codes import CLUSTER_TO_PARTY  # noqa: E402

PROB_COLS = [f"prob_cluster_{k}" for k in range(10)]
FINALISTS = ["LBR", "NAT", "CON", "STY", "CUP"]
rng = np.random.default_rng(42)


def beta_ci(k, n):
    a, b = k + 1, n - k + 1
    return stats.beta.median(a, b), stats.beta.ppf(0.025, a, b), stats.beta.ppf(0.975, a, b)


def prevalence_label(med, lo, hi):
    crosses = lo <= 0.5 <= hi
    dist = abs(med - 0.5)
    side = "high" if med > 0.5 else "low"
    if not crosses:
        return f"{'Clearly' if dist >= 0.20 else 'Likely'} {side}"
    return f"Possibly {side}" if dist >= 0.075 else "Mixed signal"


def share_with_ci(flag, w=None):
    """Share of respondents with flag. Unweighted: Beta(k+1, n-k+1). Weighted: Beta on the
    Kish effective n, holding the weighted share."""
    flag = flag.astype(float)
    if w is None:
        n, k = len(flag), flag.sum()
    else:
        n = w.sum() ** 2 / (w ** 2).sum()
        k = n * np.average(flag, weights=w)
    med, lo, hi = beta_ci(k, n)
    point = flag.mean() if w is None else np.average(flag, weights=w)
    return dict(share=point, lo=lo, hi=hi, n=round(n), label=prevalence_label(med, lo, hi))


# ---------------------------------------------------------------- inspect
typ = pd.read_csv(BASE / "data" / "processed" / "typology_cluster_assignments.csv")
fs = pd.read_csv(BASE / "data" / "processed" / "efa_factor_scores.csv")
assert (fs.caseid.values == typ.caseid.values).all()
P_all = typ[PROB_COLS].values
w = typ["commonpostweight"].values
live = sorted(CLUSTER_TO_PARTY)  # the nine live slots
names = [CLUSTER_TO_PARTY[k] for k in live]
inspect = {
    "n_rows": len(typ),
    "dup_caseid": int(typ.caseid.duplicated().sum()),
    "na_probs": int(np.isnan(P_all).sum()),
    "slot4_max": float(P_all[:, 4].max()),
    "row_sum_min": float(P_all.sum(1).min()), "row_sum_max": float(P_all.sum(1).max()),
    "weight_min": float(w.min()), "weight_max": float(w.max()), "weight_na": int(np.isnan(w).sum()),
    "kish_n_eff": float(w.sum() ** 2 / (w ** 2).sum()),
    "argmax_equals_cluster": float((P_all.argmax(1) == typ.cluster.values).mean()),
    "exact_zero_probs_share": float((P_all[:, live] == 0).mean()),
}
P = P_all[:, live]

# ---------------------------------------------------------------- π estimates
pi_mean = P.mean(0)
pi_mean_w = np.average(P, axis=0, weights=w)

refit_ok, pi_exact, refit_note = False, None, ""
try:
    from sklearn.mixture import BayesianGaussianMixture
    X = fs[["FS_RT", "FS_TR", "FS_SO", "FS_PC"]].values
    m = BayesianGaussianMixture(n_components=9, covariance_type="full",
                                weight_concentration_prior_type="dirichlet_process",
                                n_init=5, random_state=52, max_iter=2000).fit(X)
    R = m.predict_proba(X)
    # map refit components to party slots by the saved posteriors
    comp_of = {k: int(np.argmax([np.abs(R[:, c] - P_all[:, k]).sum() * -1 for c in range(9)])) for k in live}
    diff = max(np.abs(R[:, comp_of[k]] - P_all[:, k]).max() for k in live)
    lw = m._estimate_log_weights()
    pi_exact = np.exp(np.array([lw[comp_of[k]] for k in live]))
    refit_ok = diff < 1e-8 and len(set(comp_of.values())) == 9
    refit_note = f"refit seed 52: max |posterior - saved| = {diff:.2e}; weights_ = " + \
        ", ".join(f"{n} {m.weights_[comp_of[k]]:.4f}" for k, n in zip(live, names))
except Exception as e:  # pragma: no cover
    refit_note = f"refit failed: {e}"


def analyse(pi, tag):
    Pp = P / pi
    Pp = Pp / Pp.sum(1, keepdims=True)
    # stable sorts so exact ties (posteriors that underflow to 0) keep slot order under both
    r_p = np.argsort(-P, axis=1, kind="stable")
    r_q = np.argsort(-Pp, axis=1, kind="stable")
    rank1 = r_p[:, 0] != r_q[:, 0]
    top3_ord = (r_p[:, :3] != r_q[:, :3]).any(1)
    top3_set = np.sort(r_p[:, :3], 1) != np.sort(r_q[:, :3], 1)
    top3_set = top3_set.any(1)
    # how much posterior mass sits in the parties that move: a rank-3 swap between two parties
    # each under 1% is a change on paper that a depth-7 ballot rarely reaches
    sorted_p = -np.sort(-P, axis=1)
    third_mass = sorted_p[:, 2]
    rows = []
    for lab, flag in [("rank-1 party changes", rank1), ("top-3 order changes", top3_ord),
                      ("top-3 set changes", top3_set),
                      ("top-3 order changes, rank-3 party >= 1% under p",
                       top3_ord & (third_mass >= 0.01)),
                      ("top-3 set changes, rank-3 party >= 1% under p",
                       top3_set & (third_mass >= 0.01))]:
        for wt, ww in [("weighted", w), ("unweighted", None)]:
            rows.append(dict(pi=tag, measure=lab, weighting=wt, **share_with_ci(flag, ww)))
    per = pd.DataFrame(rows)

    # rank-1 shares, weighted
    sh = []
    for j, n in enumerate(names):
        a = np.average(r_p[:, 0] == j, weights=w)
        b = np.average(r_q[:, 0] == j, weights=w)
        sh.append(dict(pi=tag, party=n, pi_k=pi[j], rank1_share_p=a, rank1_share_pprime=b,
                       change_pp=100 * (b - a)))
    shares = pd.DataFrame(sh)

    # pairwise head-to-heads among the five finalists, party level, weighted, no turnout
    ix = {n: names.index(n) for n in FINALISTS}
    pw = []
    for i, a in enumerate(FINALISTS):
        for b in FINALISTS[i + 1:]:
            for which, M in (("p", P), ("p'", Pp)):
                pa, pb = M[:, ix[a]], M[:, ix[b]]
                pw.append(dict(pi=tag, A=a, B=b, posterior=which,
                               A_over_B=np.average(pa > pb, weights=w),
                               B_over_A=np.average(pb > pa, weights=w),
                               tie=np.average(pa == pb, weights=w)))
    pw = pd.DataFrame(pw)
    pw["A_share_of_decided"] = pw.A_over_B / (pw.A_over_B + pw.B_over_A)
    return per, shares, pw


results = [analyse(pi_mean, "mean posterior (unweighted)")]
if refit_ok:
    results.append(analyse(pi_exact, "refit exp(E[log pi])"))
per = pd.concat([r[0] for r in results])
shares = pd.concat([r[1] for r in results])
pw = pd.concat([r[2] for r in results])

# bootstrap the weighted rank-1 share changes over respondents (seed 42), primary π only;
# π is held fixed, so this is sampling noise in the shares, not uncertainty in π
Pp0 = P / pi_mean
Pp0 /= Pp0.sum(1, keepdims=True)
a1, b1 = P.argmax(1), Pp0.argmax(1)
B = 1000
boot = np.empty((B, len(names)))
for i in range(B):
    idx = rng.integers(0, len(P), len(P))
    ww = w[idx]
    boot[i] = [100 * (np.average(b1[idx] == j, weights=ww) - np.average(a1[idx] == j, weights=ww))
               for j in range(len(names))]
prim = shares[shares.pi == "mean posterior (unweighted)"].copy()
prim["change_lo"] = np.percentile(boot, 2.5, axis=0)
prim["change_hi"] = np.percentile(boot, 97.5, axis=0)
prim["P_change_gt_0"] = (boot > 0).mean(0)

# same bootstrap for the finalist head-to-heads: change in weighted share ranking A over B
pairs = [(a, b) for i, a in enumerate(FINALISTS) for b in FINALISTS[i + 1:]]
ix = {n: names.index(n) for n in FINALISTS}
d_ab = np.column_stack([(Pp0[:, ix[a]] > Pp0[:, ix[b]]).astype(float) - (P[:, ix[a]] > P[:, ix[b]])
                        for a, b in pairs])
bootp = np.empty((B, len(pairs)))
for i in range(B):
    idx = rng.integers(0, len(P), len(P))
    bootp[i] = np.average(d_ab[idx], axis=0, weights=w[idx])
pw_boot = pd.DataFrame(dict(A=[a for a, _ in pairs], B=[b for _, b in pairs],
                            change_pp=100 * np.average(d_ab, axis=0, weights=w),
                            change_lo=100 * np.percentile(bootp, 2.5, axis=0),
                            change_hi=100 * np.percentile(bootp, 97.5, axis=0),
                            P_change_gt_0=(bootp > 0).mean(0),
                            flip_share=np.average(d_ab != 0, axis=0, weights=w)))
pw_boot.to_csv(OUT / "prior_pairwise_finalists_boot.csv", index=False)
print(pw_boot.to_string(index=False))

per.to_csv(OUT / "prior_rank_changes.csv", index=False)
shares.to_csv(OUT / "prior_rank1_shares.csv", index=False)
prim.to_csv(OUT / "prior_rank1_shares_boot.csv", index=False)
pw.to_csv(OUT / "prior_pairwise_finalists.csv", index=False)
meta = dict(inspect=inspect, pi_mean=dict(zip(names, pi_mean.round(5))),
            pi_mean_weighted=dict(zip(names, pi_mean_w.round(5))),
            pi_exact=dict(zip(names, pi_exact.round(5))) if pi_exact is not None else None,
            refit_ok=refit_ok, refit_note=refit_note)
(OUT / "prior_meta.json").write_text(json.dumps(meta, indent=1, default=float))

pd.set_option("display.width", 200)
print(json.dumps(meta, indent=1, default=float))
print(per.to_string(index=False))
print(prim.to_string(index=False))
print(shares[shares.pi != "mean posterior (unweighted)"].to_string(index=False))
print(pw.to_string(index=False))
