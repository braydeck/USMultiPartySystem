#!/usr/bin/env python3
"""Does the production DPGMM cut one continuous mass with no sub-groups into evenly sized clusters?

Fits the production clustering (analysis/efa/pipeline/dpgmm_clustering.py: BayesianGaussianMixture,
n_components=9, covariance_type='full', weight_concentration_prior_type='dirichlet_process',
n_init=5, max_iter=2000, unweighted fit, every other setting at sklearn defaults) to the observed
factor scores and to two kinds of null data with no sub-groups by construction, and compares the
sizes of the clusters it returns.

Provenance
  data/processed/typology_cluster_assignments.csv: n = 49,431 CES 2024 respondents (post-election
  wave), written 2026-11-04 by dpgmm_clustering.py (seed 52). Raw factor scores FS_RT, FS_TR,
  FS_SO, FS_PC (identical to efa_factor_scores.csv, checked), `cluster` (production hard labels),
  commonpostweight.

Nulls (n = 49,431 each, draw seeds 42..46)
  gauss     multivariate normal, observed unweighted mean and covariance
  smooth50  smoothed bootstrap: resample observed rows with replacement, add N(0, h^2 * Sigma_obs),
            h = 0.5. Resampled rows keep their commonpostweight for weighted shares.
  smooth25  the same with h = 0.25 (sensitivity)
Every dataset is fit at DPGMM seeds 52 (production) and 1..4. The observed data is also fit at
seeds 1..4 to show seed variation on the real scores.

Statistics per fit (hard assignment = predict()): components holding >= 1% of points, sorted
shares, largest and smallest share among components holding >= 1%, effective number of clusters
1/sum(s^2) over all assigned components. Weighted versions use commonpostweight.

  python3 analysis/theory_checks/mass_null/mass_null.py            # ~40 min on 6 workers, resumable
  python3 analysis/theory_checks/mass_null/mass_null.py --summarize  # tables only, from the cache
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "2")

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from sklearn.mixture import BayesianGaussianMixture

BASE = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)
CACHE = OUT / "fits.jsonl"
COLS = ["FS_RT", "FS_TR", "FS_SO", "FS_PC"]
DRAW_SEEDS = [42, 43, 44, 45, 46]
FIT_SEEDS = [52, 1, 2, 3, 4]
N_WORKERS = 6

ap = argparse.ArgumentParser()
ap.add_argument("--summarize", action="store_true")
ARGS = ap.parse_args()

typ = pd.read_csv(BASE / "data" / "processed" / "typology_cluster_assignments.csv")
X_OBS = typ[COLS].values
W_OBS = typ["commonpostweight"].values
N = len(typ)
MU = X_OBS.mean(axis=0)
SIGMA = np.cov(X_OBS, rowvar=False)


def make_data(kind, draw_seed):
    """Returns (X, w or None). w is the commonpostweight carried by each row, where defined."""
    if kind == "observed":
        return X_OBS, W_OBS
    rng = np.random.default_rng(draw_seed)
    if kind == "gauss":
        return rng.multivariate_normal(MU, SIGMA, size=N), None
    h = {"smooth50": 0.5, "smooth25": 0.25}[kind]
    idx = rng.integers(0, N, N)
    noise = rng.multivariate_normal(np.zeros(4), h ** 2 * SIGMA, size=N)
    return X_OBS[idx] + noise, W_OBS[idx]


def fit(X, seed):
    return BayesianGaussianMixture(
        n_components=9, covariance_type="full", weight_concentration_prior_type="dirichlet_process",
        n_init=5, random_state=seed, max_iter=2000,
    ).fit(X)


def share_stats(labels, w=None):
    w = np.ones(len(labels)) if w is None else w
    s = np.bincount(labels, weights=w, minlength=9) / w.sum()
    s_sorted = np.sort(s)[::-1]
    big = s_sorted[s_sorted >= 0.01]
    return dict(shares=[round(float(x), 5) for x in s_sorted], n_ge1pct=int(len(big)),
                largest=float(big[0]), smallest=float(big[-1]), eff_n=float(1 / (s ** 2).sum()))


def run_one(kind, draw_seed, fit_seed):
    t0 = time.time()
    X, w = make_data(kind, draw_seed)
    m = fit(X, fit_seed)
    lab = m.predict(X)
    rec = dict(kind=kind, draw_seed=draw_seed, fit_seed=fit_seed, converged=bool(m.converged_),
               n_iter=int(m.n_iter_), lower_bound=float(m.lower_bound_),
               n_weights_gt1pct=int((m.weights_ > 0.01).sum()),
               mixing_weights=[round(float(x), 5) for x in np.sort(m.weights_)[::-1]],
               unweighted=share_stats(lab), weighted=share_stats(lab, w) if w is not None else None,
               seconds=round(time.time() - t0, 1))
    if kind == "observed" and fit_seed == 52:
        np.save(OUT / "observed_seed52_labels.npy", lab)
    return rec


def jobs():
    js = [("observed", 0, s) for s in FIT_SEEDS]
    for kind in ["gauss", "smooth50", "smooth25"]:
        js += [(kind, d, s) for d in DRAW_SEEDS for s in FIT_SEEDS]
    return js


def load_cache():
    if not CACHE.exists():
        return []
    return [json.loads(l) for l in CACHE.read_text().splitlines() if l.strip()]


def inspect():
    lines = [f"rows {N}", f"duplicate caseid {int(typ.caseid.duplicated().sum())}",
             f"missing in factor columns {int(typ[COLS].isna().sum().sum())}",
             f"rows with identical factor-score vectors (beyond first) {int(typ.duplicated(subset=COLS).sum())}",
             "skew " + json.dumps(typ[COLS].skew().round(3).to_dict()),
             "excess kurtosis " + json.dumps(typ[COLS].kurt().round(3).to_dict()),
             "mean " + json.dumps(dict(zip(COLS, MU.round(4)))),
             "commonpostweight min/median/max " + f"{W_OBS.min():.4g}/{np.median(W_OBS):.4g}/{W_OBS.max():.4g}"]
    fs = pd.read_csv(BASE / "data" / "processed" / "efa_factor_scores.csv")
    same = bool((fs.caseid.values == typ.caseid.values).all() and np.array_equal(fs[COLS].values, X_OBS))
    lines.append(f"identical to efa_factor_scores.csv (production fit input): {same}")
    return lines


def reproduction():
    lab = np.load(OUT / "observed_seed52_labels.npy")
    prod = typ["cluster"].values
    ct = pd.crosstab(lab, prod)
    r, c = linear_sum_assignment(-ct.values)
    agree = ct.values[r, c].sum() / N
    prod_sizes = np.sort(np.bincount(prod[prod >= 0]))[::-1]
    refit_sizes = np.sort(np.bincount(lab))[::-1]
    return dict(agreement=float(agree), ari=float(adjusted_rand_score(lab, prod)),
                prod_sizes=prod_sizes[prod_sizes > 0].tolist(), refit_sizes=refit_sizes[refit_sizes > 0].tolist())


def summarize(recs):
    rows = []
    for rec in recs:
        for wkey in ["unweighted", "weighted"]:
            st = rec[wkey]
            if st is None:
                continue
            rows.append(dict(kind=rec["kind"], weighting=wkey, draw_seed=rec["draw_seed"], fit_seed=rec["fit_seed"],
                             converged=rec["converged"], n_ge1pct=st["n_ge1pct"],
                             n_weights_gt1pct=rec["n_weights_gt1pct"], largest=st["largest"],
                             smallest=st["smallest"], eff_n=st["eff_n"],
                             shares=" ".join(f"{x:.3f}" for x in st["shares"])))
    df = pd.DataFrame(rows).sort_values(["kind", "weighting", "draw_seed", "fit_seed"])
    df.to_csv(OUT / "fit_stats.csv", index=False)

    obs = {wk: df[(df.kind == "observed") & (df.weighting == wk) & (df.fit_seed == 52)].iloc[0]
           for wk in ["unweighted", "weighted"]}
    summ = []
    order = [("observed", "unweighted"), ("observed", "weighted"), ("gauss", "unweighted"),
             ("smooth50", "unweighted"), ("smooth50", "weighted"), ("smooth25", "unweighted"), ("smooth25", "weighted")]
    for kind, wk in order:
        g = df[(df.kind == kind) & (df.weighting == wk)]
        ref = obs[wk]
        row = dict(kind=kind, weighting=wk, fits=len(g), converged=int(g.converged.sum()),
                   n_ge1pct=f"{int(g.n_ge1pct.median())} [{g.n_ge1pct.min()}-{g.n_ge1pct.max()}]")
        for stat in ["largest", "smallest", "eff_n"]:
            fmt = "{:.2f}" if stat == "eff_n" else "{:.1%}"
            row[stat] = f"{fmt.format(g[stat].median())} [{fmt.format(g[stat].min())}-{fmt.format(g[stat].max())}]"
        if kind != "observed":
            # share of null fits at least as even as the observed seed-52 fit, on each statistic
            row["P(null largest <= obs)"] = round(float((g.largest <= ref.largest).mean()), 2)
            row["P(null smallest >= obs)"] = round(float((g.smallest >= ref.smallest).mean()), 2)
            row["P(null eff_n >= obs)"] = round(float((g.eff_n >= ref.eff_n).mean()), 2)
        summ.append(row)
    s = pd.DataFrame(summ)
    s.to_csv(OUT / "summary.csv", index=False)
    return df, s


if __name__ == "__main__":
    if not ARGS.summarize:
        done = {(r["kind"], r["draw_seed"], r["fit_seed"]) for r in load_cache()}
        todo = [j for j in jobs() if j not in done]
        print(f"{len(todo)} fits to run, {len(done)} cached", flush=True)
        with open(CACHE, "a") as fh:
            for rec in Parallel(n_jobs=N_WORKERS, return_as="generator_unordered")(delayed(run_one)(*j) for j in todo):
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                print(rec["kind"], rec["draw_seed"], rec["fit_seed"], rec["unweighted"]["n_ge1pct"],
                      f"{rec['unweighted']['largest']:.3f}", f"{rec['seconds']}s", flush=True)
    recs = load_cache()
    lines = inspect()
    if (OUT / "observed_seed52_labels.npy").exists():
        rep = reproduction()
        lines.append("seed-52 refit vs saved `cluster`: agreement after label matching "
                     f"{rep['agreement']:.6f}, ARI {rep['ari']:.6f}")
        lines.append(f"  saved sizes {rep['prod_sizes']}")
        lines.append(f"  refit sizes {rep['refit_sizes']}")
    df, s = summarize(recs)
    (OUT / "inspection.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    pd.set_option("display.width", 250)
    print(s.to_string(index=False))
