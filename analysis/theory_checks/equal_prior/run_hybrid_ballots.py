#!/usr/bin/env python3
"""Hybrid ballots: first choice from the posterior, lower ranks from distance; and a plain Euclidean ballot.

Prompted by analysis/theory_checks/ballot_test/ (EES 2019): the size-weighted posterior predicts the
voted party slightly better, while distance to party positions tracks ratings of the other parties
better, and standardized Euclidean distance edged pooled Mahalanobis.

Ballots compared (party order; candidate ballots follow the harness's slate convention):
  current        the saved posterior p.
  pooled         equal priors, pooled within-party covariance (run_middle_ballots.py).
  hybrid         rank 1 = argmax p; ranks 2+ = the other parties by pooled Mahalanobis distance.
  hybrid_euclid  rank 1 = argmax p; ranks 2+ by Euclidean distance on FS_RT/TR/SO/PC, each
                 standardized to unit commonpostweight-weighted SD.
  euclid         full ranking by that standardized Euclidean distance, equal priors.
Party positions are the means from one unweighted M-step on the saved responsibilities
(consolidate.m_step), as for pooled.

The harness ranks by a score matrix and sizes slates from the same matrix's district (House) and
state (Senate) means, so each ballot needs a matrix, and its values set slate sizes:
  euclid   softmax of -d²/2 in the standardized space (an isotropic unit-variance Gaussian).
  hybrids  0.5 on the argmax-p party; the other 0.5 split over the remaining parties in proportion
           to their pooled (or Euclidean) likelihood. Rank order is exactly the hybrid order; the
           slate sizes this implies (half first-choice share, half proximity share) are a choice the
           framework does not make. Sensitivity: each hybrid is rerun with slates sized on p
           (run_equal_prior.py's record-and-replay of the p district shares; Senate profiles from p).

Provenance: data/processed/typology_cluster_assignments.csv and efa_factor_scores.csv (n = 49,431
CES 2024, typology of 2026-11-04). Elections and parity checks as in run_equal_prior.py and
run_middle_ballots.py. Deterministic, no random draws.

  python3 analysis/theory_checks/equal_prior/run_hybrid_ballots.py | tee analysis/theory_checks/equal_prior/outputs/hybrid_ballots.log
Writes outputs/hybrid_ballots.json.
"""
import json
import multiprocessing as mp
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from scipy.special import logsumexp
from scipy.stats import multivariate_normal

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "consolidation")]
import run_equal_prior as rep  # noqa: E402
import run_middle_ballots as mb  # noqa: E402
from consolidate import FACTORS, m_step  # noqa: E402

RUNS = [("current", False), ("pooled", False), ("hybrid", False), ("hybrid_euclid", False), ("euclid", False),
        ("hybrid", True), ("hybrid_euclid", True)]
WORK = HERE / "_work_hybrid"


def run_key(b, slate_p):
    return b + ("_slates_on_p" if slate_p else "")


def matrices():
    typ, efa, mats, _ = mb.ballot_matrices()
    P = mats["current"]
    live = sorted(rep.posteriors()[3])
    X = efa[FACTORS].to_numpy(np.float64)
    w = efa["commonpostweight"].to_numpy(np.float64)
    comp = m_step(X, P, np.ones(len(X)))
    W = np.array([comp[k][0] for k in live])
    pooled = sum(comp[k][0] * comp[k][2] for k in live) / W.sum()
    mean = np.average(X, axis=0, weights=w)
    sd = np.sqrt(np.average((X - mean) ** 2, axis=0, weights=w))
    Z = (X - mean) / sd
    L_pool = np.column_stack([multivariate_normal(comp[k][1], pooled).logpdf(X) for k in live])
    L_euc = np.column_stack([-0.5 * (((Z - (comp[k][1] - mean) / sd) ** 2).sum(axis=1)) for k in live])
    top = np.searchsorted(live, P.argmax(axis=1))  # column of the argmax-p party within `live`

    def full(L):
        out = np.zeros((len(X), 10))
        out[:, live] = np.exp(L - logsumexp(L, axis=1, keepdims=True))
        return out

    def hybrid(L):
        L = L.copy()
        L[np.arange(len(L)), top] = -np.inf
        rest = np.exp(L - logsumexp(L, axis=1, keepdims=True))
        H = 0.5 * (1 - 1e-9) * rest
        H[np.arange(len(H)), top] = 0.5
        H /= H.sum(axis=1, keepdims=True)
        assert np.array_equal(H.argmax(axis=1), top)
        out = np.zeros((len(X), 10))
        out[:, live] = H
        return out

    mats = {"current": P, "pooled": mats["pooled"], "euclid": full(L_euc),
            "hybrid": hybrid(L_pool), "hybrid_euclid": hybrid(L_euc)}
    assert np.allclose(mats["pooled"][:, live], full(L_pool)[:, live])
    # the hybrids' ranks 2+ must equal the pooled / Euclidean ranking with the argmax-p party removed
    for name, L in (("hybrid", L_pool), ("hybrid_euclid", L_euc)):
        H = mats[name][:, live]
        r_h = np.argsort(-H, axis=1, kind="stable")[:, 1:]
        r_l = np.argsort(-L, axis=1, kind="stable")
        r_l = np.array([row[row != t] for row, t in zip(r_l, top)])
        distinct = (np.diff(np.sort(L, axis=1), axis=1) > 0).all(axis=1)
        assert np.array_equal(r_h[distinct], r_l[distinct]), name
    return typ, efa, mats


def seats_changed(cur, new):
    """Seats whose party differs from current, summed over districts (each district's party multiset)."""
    n = 0
    for d, c in cur.items():
        m = new.get(d, {})
        n += sum(max(0, v - m.get(p, 0)) for p, v in c.items())
    return n


def main():
    t0 = time.time()
    rep.OUT.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    typ, efa, mats = matrices()
    cpw = efa["commonpostweight"].to_numpy(np.float64)
    cur_cluster = typ["cluster"].to_numpy().astype(int)
    agree = {b: round(100 * cpw[mats[b].argmax(1) == cur_cluster].sum() / cpw.sum(), 2) for b in mats}

    paths = {}
    for b, M in mats.items():
        if b != "current":
            paths[b] = str(WORK / f"{b}.npy")
            np.save(paths[b], M)
    jobs = []
    for b, sp in RUNS:
        k = run_key(b, sp)
        jobs += [("house", (paths.get(b), str(WORK / f"house_{k}"), sp)),
                 ("state", (paths.get(b), str(WORK / f"state_{k}"), sp))]
    with mp.get_context("spawn").Pool(12, maxtasksperchild=1) as pool:
        out = pool.map(rep._dispatch, jobs)
    shutil.rmtree(WORK, ignore_errors=True)
    keys = [run_key(b, sp) for b, sp in RUNS]
    H = {k: out[2 * i] for i, k in enumerate(keys)}
    S = {k: out[2 * i + 1] for i, k in enumerate(keys)}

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
        parity[f"house_{m}_district_sum"] = sum(sum(v.values()) for v in hp[m]["by_district"].values()) == nat["totalSeats"]
    parity["first_choice_vs_voteShare"] = sp["first_choice"] == hpl["double"]["5"]["national"]["voteShare"]
    parity["senate_irv"] = sp["senate_irv"] == src("pureMultiSenateIRV")
    parity["senate_condorcet"] = sp["senate_condorcet"] == src("pureMultiSenateCondorcet")
    parity["general"] = sp["general"] == gd
    parity["primary"] = sp["primary"] == pdp
    print("parity:", parity)
    assert all(parity.values()), "a path does not reproduce the committed defaults"

    res = {"parity": parity, "first_choice_equals_current_cluster_pct": agree, "ballots": {}}
    base_sen = {meth: rep.senate_by_state(sp[f"senate_{meth}"]) for meth in ("irv", "condorcet")}
    for k in keys:
        h, s = H[k], S[k]
        sen = {meth: rep.senate_by_state(s[f"senate_{meth}"]) for meth in ("irv", "condorcet")}
        g = s["general"]
        changes = {meth: [f"{abbr} {base_sen[meth][f][1]}→{p}" for f, (abbr, p) in sorted(sen[meth].items())
                          if p != base_sen[meth][f][1]] for meth in sen}
        res["ballots"][k] = {
            "first_choice_pct": {p: float(v) for p, v in s["first_choice"].items()},
            "house": {m: {"stv": h[m]["stv"], "list": h[m]["list"], "enp_stv": rep.enp(h[m]["stv"]),
                          "enp_list": rep.enp(h[m]["list"]), "below_quota_seats": h[m]["below_quota"],
                          "stv_seats_changed_vs_current": seats_changed(hp[m]["by_district"], h[m]["by_district"]),
                          "total": sum(h[m]["stv"].values())} for m in rep.MAPS},
            "senate_changes": changes,
            "senate_changes_without_dc": {meth: [c for c in v if not c.startswith("DC ")] for meth, v in changes.items()},
            "senate_seats_without_dc": {meth: rep.senate_totals(sen[meth], True) for meth in sen},
            "presidency": {"finalists": rep.finalists(s["primary"]), "irv_winner": g["irvWinner"].split("_")[0],
                           "condorcet_winner": (g["condorcetWinner"] or "none").split("_")[0],
                           "head_to_head": rep.h2h(g), "electors": rep.electors(g),
                           "irv_rounds": [{c["code"].split("_")[0]: c["pct"] for c in rd["candidates"]}
                                          for rd in g["irvRounds"]]},
            "seconds": {"house_both_maps": h["seconds"], **s["seconds"]}}
    res["wall_seconds"] = round(time.time() - t0, 1)
    (rep.OUT / "hybrid_ballots.json").write_text(json.dumps(res, indent=1))
    print("first choice = current cluster (%):", agree)
    for k in keys:
        r = res["ballots"][k]
        print(f"\n== {k} ==")
        print("first choice:", r["first_choice_pct"])
        for m in rep.MAPS:
            print(m, r["house"][m])
        print("senate changes:", r["senate_changes"])
        print("senate seats (no DC):", r["senate_seats_without_dc"])
        print("presidency:", {x: r["presidency"][x] for x in ("finalists", "irv_winner", "condorcet_winner", "electors")})
        print("seconds:", r["seconds"])
    print("wall seconds:", res["wall_seconds"])


if __name__ == "__main__":
    main()
