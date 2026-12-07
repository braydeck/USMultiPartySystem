#!/usr/bin/env python3
"""Ballots between the posterior and the equal-prior likelihood: equal volume, pooled, tempered.

Five ballot matrices, each a row-normalized score over the nine live parties, ranked as the app ranks
the posterior today:
  current      p_k ∝ π_k · N(x | μ_k, Σ_k), the saved posteriors.
  equal_prior  p'_k ∝ p_k / π_k (run_equal_prior.py).
  equal_volume equal priors; each Σ_k rescaled to det = geometric mean of the nine determinants, so a
               party keeps its shape and orientation but not its size or breadth.
  pooled       equal priors; one shared covariance, the soft-count-weighted within-party pooled
               covariance Σ_k W_k Σ_k / Σ_k W_k. Ranking = Mahalanobis distance to each mean.
  tempered     p_k ∝ π_k^0.5 · N(x | μ_k, Σ_k), computed as p_k · π_k^-0.5 from the saved posteriors
               (same π as equal_prior), a halfway reference.
μ_k, Σ_k, W_k for equal_volume and pooled come from one unweighted M-step on the saved
responsibilities (analysis/consolidation/consolidate.m_step with unit weights), as consolidate.py
builds them. Slates are sized from the same matrix the ballots rank by (the dissolve harness's
convention): the House from district means of the matrix, the Senate from state means.
Turnout and `cluster` stay on p.

Provenance
  data/processed/typology_cluster_assignments.csv  n = 49,431 CES 2024, typology of 2026-11-04,
      prob_cluster_0..9 positional, slot 4 empty.
  data/processed/efa_factor_scores.csv  FS_RT/TR/SO/PC (the raw clustering scores), commonpostweight.
  Elections and parity checks: run_equal_prior.py (house_runner._child; run_combo's path cut to the
  5% stop and depth 7). Deterministic, no random draws.

  python3 analysis/theory_checks/equal_prior/run_middle_ballots.py | tee analysis/theory_checks/equal_prior/outputs/middle_ballots.log
Writes outputs/middle_ballots.json.
"""
import json
import multiprocessing as mp
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import multivariate_normal

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "consolidation")]
import run_equal_prior as rep  # noqa: E402
from consolidate import FACTORS, m_step  # noqa: E402

BALLOTS = ["current", "equal_prior", "equal_volume", "pooled", "tempered"]
WORK = HERE / "_work_middle"


def ballot_matrices():
    typ, P, Q, pi = rep.posteriors()
    efa = pd.read_csv(rep.PROCESSED / "efa_factor_scores.csv")
    assert np.array_equal(efa.caseid.values, typ.caseid.values)
    X = efa[FACTORS].to_numpy(np.float64)
    live = sorted(pi)
    comp = m_step(X, P, np.ones(len(X)))
    assert sorted(comp) == live
    dets = {k: np.linalg.det(comp[k][2]) for k in live}
    g = np.exp(np.mean(np.log(list(dets.values()))))
    d = X.shape[1]
    W = np.array([comp[k][0] for k in live])
    pooled = sum(comp[k][0] * comp[k][2] for k in live) / W.sum()

    def normalize(L):
        out = np.zeros((len(X), 10))
        out[:, live] = np.exp(L - logsumexp(L, axis=1, keepdims=True))
        return out

    L_vol = np.column_stack([multivariate_normal(comp[k][1], comp[k][2] * (g / dets[k]) ** (1 / d)).logpdf(X)
                             for k in live])
    L_pool = np.column_stack([multivariate_normal(comp[k][1], pooled).logpdf(X) for k in live])
    T = np.zeros_like(P)
    T[:, live] = P[:, live] / np.sqrt(np.array([pi[k] for k in live]))
    T /= T.sum(axis=1, keepdims=True)
    mats = {"current": P, "equal_prior": Q, "equal_volume": normalize(L_vol),
            "pooled": normalize(L_pool), "tempered": T}
    names = __import__("party_codes").CLUSTER_TO_PARTY
    info = {"det_quarter_root": {names[k]: round(float(dets[k] ** 0.25), 3) for k in live},
            "geo_mean_det_quarter_root": round(float(g ** 0.25), 3),
            "pooled_det_quarter_root": round(float(np.linalg.det(pooled) ** 0.25), 3)}
    return typ, efa, mats, info


def main():
    t0 = time.time()
    rep.OUT.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    typ, efa, mats, info = ballot_matrices()
    cpw = efa["commonpostweight"].to_numpy(np.float64)
    cur = typ["cluster"].to_numpy().astype(int)
    assert np.array_equal(cur, mats["current"].argmax(1))
    keep_cluster = {b: round(100 * cpw[mats[b].argmax(1) == cur].sum() / cpw.sum(), 2) for b in BALLOTS}

    jobs = []
    for b in BALLOTS:
        path = None
        if b != "current":
            path = str(WORK / f"{b}.npy")
            np.save(path, mats[b])
        jobs += [("house", (path, str(WORK / f"house_{b}"), False)), ("state", (path, str(WORK / f"state_{b}"), False))]
    with mp.get_context("spawn").Pool(10, maxtasksperchild=1) as pool:
        out = pool.map(rep._dispatch, jobs)
    shutil.rmtree(WORK, ignore_errors=True)
    H = {b: out[2 * i] for i, b in enumerate(BALLOTS)}
    S = {b: out[2 * i + 1] for i, b in enumerate(BALLOTS)}

    # parity on the saved posteriors, the same checks as run_equal_prior.py
    hpl = json.loads((rep.BASE / "viz/public/data/housePartyList.json").read_text())["top7"]
    gd = json.loads((rep.BASE / "viz/public/data/generalDepth.json").read_text())["top7"]["5"]
    pdp = json.loads((rep.BASE / "viz/public/data/primaryDepth.json").read_text())["top7"]["primary"]["5"]
    src = lambda n: json.loads((rep.BASE / "viz/src/data" / f"{n}TurnoutL5.json").read_text())
    hp, sp = H["current"], S["current"]
    parity = {}
    for m in rep.MAPS:
        nat = hpl[m]["5"]["national"]
        parity[f"house_{m}_stv"] = hp[m]["stv"] == nat["stvSeats"]
        parity[f"house_{m}_list"] = hp[m]["list"] == nat["listSeats"]
        parity[f"house_{m}_below_quota_pct"] = round(hp[m]["below_quota"] / sum(hp[m]["stv"].values()) * 100, 2) == nat["belowQuota"]["stv"]
    parity["first_choice_vs_voteShare"] = sp["first_choice"] == hpl["double"]["5"]["national"]["voteShare"]
    parity["senate_irv"] = sp["senate_irv"] == src("pureMultiSenateIRV")
    parity["senate_condorcet"] = sp["senate_condorcet"] == src("pureMultiSenateCondorcet")
    parity["general"] = sp["general"] == gd
    parity["primary"] = sp["primary"] == pdp
    print("parity:", parity)
    assert all(parity.values()), "a path does not reproduce the committed defaults"

    res = {"info": info, "parity": parity, "first_choice_equals_current_cluster_pct": keep_cluster, "ballots": {}}
    for b in BALLOTS:
        h, s = H[b], S[b]
        sen = {meth: rep.senate_by_state(s[f"senate_{meth}"]) for meth in ("irv", "condorcet")}
        g = s["general"]
        res["ballots"][b] = {
            "first_choice_pct": {k: float(v) for k, v in s["first_choice"].items()},
            "house": {m: {"stv": h[m]["stv"], "list": h[m]["list"], "enp_stv": rep.enp(h[m]["stv"]),
                          "enp_list": rep.enp(h[m]["list"]), "below_quota_seats": h[m]["below_quota"]}
                      for m in rep.MAPS},
            "senate": {meth: {f: v[1] for f, v in sorted(sen[meth].items())} for meth in sen},
            "senate_abbr": {f: v[0] for f, v in sen["irv"].items()},
            "senate_seats_without_dc": {meth: rep.senate_totals(sen[meth], True) for meth in sen},
            "presidency": {"finalists": rep.finalists(s["primary"]), "irv_winner": g["irvWinner"].split("_")[0],
                           "condorcet_winner": (g["condorcetWinner"] or "none").split("_")[0],
                           "head_to_head": rep.h2h(g), "electors": rep.electors(g)},
            "seconds": {"house_both_maps": h["seconds"], **s["seconds"]}}
    base = res["ballots"]["current"]["senate"]
    abbr = res["ballots"]["current"]["senate_abbr"]
    for b in BALLOTS[1:]:
        res["ballots"][b]["senate_changes"] = {
            meth: [f"{abbr[f]} {base[meth][f]}→{w}" for f, w in res["ballots"][b]["senate"][meth].items()
                   if w != base[meth][f]] for meth in ("irv", "condorcet")}
    res["wall_seconds"] = round(time.time() - t0, 1)
    (rep.OUT / "middle_ballots.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(info))
    print("first choice = current cluster (%):", keep_cluster)
    for b in BALLOTS:
        r = res["ballots"][b]
        print(f"\n== {b} ==")
        print("first choice:", r["first_choice_pct"])
        for m in rep.MAPS:
            print(m, r["house"][m])
        print("senate changes:", r.get("senate_changes"))
        print("senate seats (no DC):", r["senate_seats_without_dc"])
        print("presidency:", r["presidency"])
        print("seconds:", r["seconds"])
    print("wall seconds:", res["wall_seconds"])


if __name__ == "__main__":
    main()
