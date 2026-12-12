#!/usr/bin/env python3
"""
senate_fit.py
-------------
How well each Senate rule's senators fit voters (viz/DECISIONS.md 2026-12-10), at the app defaults:
turnout stop 5% (TURNOUT_WEIGHT=1, TURNOUT_LAMBDA=0.05), rank-7 Senate, DC off (50 states, 100 seats).

Data provenance
  Respondents  data/processed/efa_factor_scores.csv + typology_cluster_assignments.csv +
               turnout_propensity.csv, row-aligned by caseid (asserted). CES 2024, 49,431 respondents;
               the 50 states hold 49,303 (DC's 128 dropped; no PR rows).
  Chambers     viz/src/data/uncertaintyTurnoutL5.json senate.cond / senate.irv (1,000 re-clustering
               draws), split rule of viz/src/lib/senateDelegations.ts (SPLIT_THRESHOLD_PP = 21).
               viz/public/data/fusion/fusionL5.json at national / floor 21 / fit / rank / pull 100: each
               state's `pair` (checked against the split rule on the cell's resample win shares, which
               is what the Senate page draws).
  Ellipses     viz/src/data/partyFactorEllipses.json's definition (pipeline/build_party_factor_ellipses.py),
               recomputed the same way here and checked against the payload's alsoIn.

Each senator is a party (slate discipline: the senator sits at the party's center).
  Measure 1 "fits": the voter ranks the senator's party in their top three of nine under
    pipeline/hybrid_ballots.party_order (own party first by posterior, the rest by pooled Mahalanobis).
  Measure 2 "in the senator's factor space": the voter is inside the party's 90% four-factor shape
    (alsoIn: squared Mahalanobis to the party mean under its covariance <= chi2(4) 90% quantile).
  (a) state fit   = mean over the 100 seats of the turnout-weighted share of the seat's own state's voters
                    the senator fits.
  (b) country fit = mean over the 100 seats of the turnout-weighted share of all 50-state voters it fits.
  (c) coverage    = turnout-weighted share of 50-state voters fitted by at least one of their two senators.
  Best possible   = per state, the party with the highest state fit, holding both seats.
  Measure 3 "mean position" (cut-free): the position 1-9 a voter gives the senator's party on the same hybrid
    party ballot; lower = better. (a) and (b) as above with mean position in place of the share; (c) is
    each voter's better (lower) position of their two senators, weighted mean over 50-state voters; best
    possible minimizes the state mean position. In the summary these sit in the state_fit / country_fit /
    coverage columns with units "position".
Bootstrap (seed 42, 200 draws): respondents resampled with replacement within each state, chambers and each
  respondent's ballot held fixed (no refit), for (a) and (b) on top3 and mean_position; percentile 95%
  interval of every rule-minus-rule difference among the three rules.
Bundled for the app's Senate rule table (viz/src/components/senate/SenateRuleTable.tsx): viz/src/data/senateFit.json,
  the mean-position rows of the summary (state, country, and the closer of each voter's two senators).
  `python3 senate_fit.py --bundle` rewrites it from senate_fit_summary.csv without recomputing.
Outputs beside this script: senate_fit_summary.csv, senate_fit_by_state.csv, senate_fit_party_national.csv,
  senate_fit_party_positions.csv, senate_fit_bootstrap_diffs.csv.
"""

import json
import os
import sys
from pathlib import Path

os.environ["TURNOUT_WEIGHT"] = "1"
os.environ["TURNOUT_LAMBDA"] = "0.05"

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "pipeline"))
sys.path.insert(0, str(BASE / "pipeline" / "pure_only"))
from hybrid_ballots import party_order, FACTOR_COLS  # noqa: E402
from turnout_weights import turnout_multiplier, TURNOUT_LAMBDA  # noqa: E402
from party_codes import CLUSTER_TO_PARTY, PARTIES, LEFT_RIGHT  # noqa: E402
from build_party_factor_ellipses import FACTORS, CHI2_4DF_90  # noqa: E402

SEED = 42
N_BOOT = 200
OUT = Path(__file__).resolve().parent
PROCESSED = BASE / "data" / "processed"
SPLIT_THRESHOLD_PP = 21
EPS = 1e-9
DC = 11
assert TURNOUT_LAMBDA == 0.05


def delegations(states: dict) -> dict:
    """senateDelegations.ts delegations(): {fips: (seat1, seat2)}."""
    out = {}
    for fips in sorted(states):
        dist = states[fips]["dist"]
        ranked = sorted(dist.items(), key=lambda kv: -kv[1])  # stable, as JS sort
        top, top_p = ranked[0]
        runner = ranked[1] if len(ranked) > 1 else None
        gap = (top_p - runner[1]) * 100 if runner else np.inf
        out[int(fips)] = (top, runner[0]) if (gap <= SPLIT_THRESHOLD_PP + EPS and runner) else (top, top)
    return out


def fusion_pairs(f: dict) -> tuple[dict, dict]:
    setting = {"scope": "national", "floor": 21, "rule": "fit", "model": "rank", "pull": 100}
    i = 0
    for axis, values in f["axes"]:
        i = i * len(values) + values.index(setting[axis])
    row = f["cells"][i]
    pair, dists = {}, {}
    for j, fips in enumerate(f["states"]):
        dist, _, _, _, p = f["st"][j][row[j + 1]]
        pair[int(fips)] = tuple(p)
        dists[fips] = {"dist": dist}
    return pair, delegations(dists)


def bootstrap(state, w, keep, states, chambers, col, values):
    """Within-state respondent resamples, chambers and ballots fixed; percentile intervals of rule differences."""
    rng = np.random.default_rng(SEED)
    rules = list(chambers)
    idx_by_state = {s: np.flatnonzero(state == s) for s in states}
    s_of = {s: i for i, s in enumerate(states)}
    draws = {(m, q, r): [] for m in values for q in ("state", "country") for r in rules}
    for _ in range(N_BOOT):
        idx = np.concatenate([rng.choice(ix, size=len(ix), replace=True) for ix in idx_by_state.values()])
        g = np.array([s_of[s] for s in state[idx]])
        wi = w[idx]
        W_st = np.bincount(g, weights=wi, minlength=len(states))
        for m, V in values.items():
            Vi = V[idx] * wi[:, None]
            st_mean = np.vstack([np.bincount(g, weights=Vi[:, j], minlength=len(states)) for j in range(V.shape[1])]).T
            st_mean /= W_st[:, None]
            nat_mean = Vi.sum(axis=0) / wi.sum()
            for r in rules:
                seats = [(s, p) for s in states for p in chambers[r][s]]
                draws[(m, "state", r)].append(np.mean([st_mean[s_of[s], col[p]] for s, p in seats]))
                draws[(m, "country", r)].append(np.mean([nat_mean[col[p]] for _, p in seats]))
    out = []
    for m in values:
        scale = 1 if m == "mean_position" else 100
        for q in ("state", "country"):
            for i, a in enumerate(rules):
                for b in rules[i + 1:]:
                    d = (np.array(draws[(m, q, a)]) - np.array(draws[(m, q, b)])) * scale
                    # P(a better than b): higher share is better for top3, lower position for mean_position
                    p_better = float((d < 0).mean() if m == "mean_position" else (d > 0).mean())
                    out.append({"measure": m, "read": q, "diff": f"{a} minus {b}",
                                "mean": round(float(d.mean()), 3), "lo95": round(float(np.percentile(d, 2.5)), 3),
                                "hi95": round(float(np.percentile(d, 97.5)), 3),
                                "P_first_better": round(p_better, 3)})
    return pd.DataFrame(out)


RULE_KEY = {"Condorcet (Ranked Pairs)": "condorcet", "IRV": "irv", "Plurality + fusion": "fusion"}


def write_bundle(summ: pd.DataFrame) -> Path:
    mp = summ[(summ.measure == "mean_position") & summ.rule.isin(RULE_KEY)]
    assert len(mp) == 3
    out = {"provenance": "analysis/senate_fit/senate_fit.py, mean position of the senator's party among all nine "
                         "(1 best, 9 worst); app defaults: turnout stop 5%, rank-7 Senate, DC off (100 seats)",
           "settings": {"turnoutStop": 5, "dc": "off", "seats": 100},
           "partyAtRandom": 5,
           "rules": {RULE_KEY[r.rule]: {"state": float(r.state_fit), "country": float(r.country_fit),
                                        "closerOfTwo": float(r.coverage)} for r in mp.itertuples()}}
    path = BASE / "viz" / "src" / "data" / "senateFit.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    return path


def main():
    eff = pd.read_csv(PROCESSED / "efa_factor_scores.csv")
    typ = pd.read_csv(PROCESSED / "typology_cluster_assignments.csv")
    assert (eff.caseid.values == typ.caseid.values).all()
    tp = pd.read_csv(PROCESSED / "turnout_propensity.csv")
    assert (tp.caseid.values == eff.caseid.values).all()

    cpw = eff.commonpostweight.to_numpy(float)
    w = cpw * turnout_multiplier(len(eff))  # the 5% stop's counting weights, as the Senate runner
    state = eff.inputstate.to_numpy(int)
    P = typ[[f"prob_cluster_{k}" for k in range(10)]].to_numpy(float)
    codes = [CLUSTER_TO_PARTY[k] for k in sorted(CLUSTER_TO_PARTY)]
    col = {p: i for i, p in enumerate(codes)}

    # Measure 1: top three of nine, hybrid ballots on the full sample (as run_pure_multi_senate.py).
    order = party_order(P, eff[FACTOR_COLS].to_numpy(float), cpw)
    assert (order[:, 0] == typ.cluster.to_numpy()).all()
    assert not np.isin(order[:, :9], [k for k in range(10) if k not in CLUSTER_TO_PARTY]).any()

    def top_k(K):
        out = np.zeros((len(eff), len(codes)), bool)
        for k, p in CLUSTER_TO_PARTY.items():
            out[:, col[p]] = (order[:, :K] == k).any(axis=1)
        return out
    fit1 = top_k(3)
    pos = np.zeros((len(eff), len(codes)))  # position 1-9 of each party on each voter's party ballot
    for r in range(len(codes)):
        pos[np.arange(len(eff)), [col[CLUSTER_TO_PARTY[k]] for k in order[:, r]]] = r + 1
    assert (np.sort(pos, axis=1) == np.arange(1, len(codes) + 1)).all()

    # Measure 2: alsoIn's 90% four-factor shapes, built exactly as build_party_factor_ellipses.py.
    X = eff[[f"FS_{f}" for f in FACTORS]].to_numpy()
    mu = np.average(X, axis=0, weights=cpw)
    sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=cpw))
    Z = (X - mu) / sd
    fit2 = np.zeros_like(fit1)
    ell = json.loads((BASE / "viz/src/data/partyFactorEllipses.json").read_text())
    for k, p in CLUSTER_TO_PARTY.items():
        m = typ.cluster.to_numpy() == k
        mean = np.round(np.average(Z[m], axis=0, weights=cpw[m]), 4)
        cov = np.round(np.cov(Z[m], rowvar=False, aweights=cpw[m]), 4)
        assert np.allclose(mean, ell["parties"][p]["mean"]) and np.allclose(cov, ell["parties"][p]["cov"])
        d = Z - mean
        fit2[:, col[p]] = np.einsum("ni,ij,nj->n", d, np.linalg.inv(cov), d) <= CHI2_4DF_90
    for a in codes:  # reproduce the payload's alsoIn
        ma = typ.cluster.to_numpy() == [k for k, p in CLUSTER_TO_PARTY.items() if p == a][0]
        for b in codes:
            if b != a:
                got = round(float(np.average(fit2[ma, col[b]], weights=cpw[ma]) * 100), 1)
                assert abs(got - ell["alsoIn"][a][b]) < 0.051, (a, b, got, ell["alsoIn"][a][b])

    keep = state != DC
    states = sorted(set(state[keep]))
    assert len(states) == 50

    # Chambers.
    u = json.loads((BASE / "viz/src/data/uncertaintyTurnoutL5.json").read_text())["senate"]
    chambers = {"Condorcet (Ranked Pairs)": delegations(u["cond"]["states"]),
                "IRV": delegations(u["irv"]["states"])}
    f = json.loads((BASE / "viz/public/data/fusion/fusionL5.json").read_text())
    fpair, fdeleg = fusion_pairs(f)
    mismatch = [s for s in fpair if s != DC and sorted(fpair[s]) != sorted(fdeleg[s])]
    chambers["Plurality + fusion"] = fpair
    for name in chambers:
        chambers[name] = {s: chambers[name][s] for s in states}

    rows, by_state, party_nat = [], [], []
    # top2 / top4 are a sensitivity check on the ruled top-three cut, written to their own rows.
    # mean_position: lower is better, so best possible minimizes and (c) takes the lower of the two seats.
    measures = (("top3", fit1), ("factor_space", fit2), ("mean_position", pos), ("top2", top_k(2)), ("top4", top_k(4)))
    for mname, fit in measures:
        lower = mname == "mean_position"
        scale = 1 if lower else 100
        st_share = {s: {p: float(np.average(fit[state == s, col[p]], weights=w[state == s])) for p in codes}
                    for s in states}
        nat_share = {p: float(np.average(fit[keep, col[p]], weights=w[keep])) for p in codes}
        for p in codes:
            if mname in ("top3", "factor_space", "mean_position"):
                party_nat.append({"measure": mname, "party": p, "national_fit": round(nat_share[p] * scale, 3)})
        best = {}
        for s in states:  # ties break in left-right order; none occurred at the defaults
            best[s] = ((min if lower else max)(LEFT_RIGHT, key=lambda p: st_share[s][p]),) * 2
        for name, ch in list(chambers.items()) + [("Best possible (per state)", best)]:
            seats = [(s, p) for s in states for p in ch[s]]
            assert len(seats) == 100
            a = np.mean([st_share[s][p] for s, p in seats])
            b = np.mean([nat_share[p] for _, p in seats])
            cov_any = np.zeros(len(eff))
            for s in states:
                m = state == s
                sub = fit[m][:, [col[p] for p in set(ch[s])]]
                cov_any[m] = sub.min(axis=1) if lower else sub.max(axis=1)
            c = float(np.average(cov_any[keep], weights=w[keep]))
            counts = pd.Series([p for _, p in seats]).value_counts()
            rows.append({"measure": mname, "units": "position" if lower else "%",
                         "rule": name, "split_states": sum(ch[s][0] != ch[s][1] for s in states),
                         "state_fit": round(a * scale, 3),
                         "country_fit": round(b * scale, 3), "coverage": round(c * scale, 3),
                         "seats": " ".join(f"{p}={counts[p]}" for p in LEFT_RIGHT if p in counts)})
            for s in states if mname in ("top3", "factor_space", "mean_position") else []:
                m = state == s
                by_state.append({"measure": mname, "rule": name, "fips": s, "n": int(m.sum()),
                                 "eff_n": round(float(w[m].sum() ** 2 / (w[m] ** 2).sum()), 1),
                                 "seat1": ch[s][0], "seat2": ch[s][1],
                                 "fit1": round(st_share[s][ch[s][0]] * scale, 2),
                                 "fit2": round(st_share[s][ch[s][1]] * scale, 2),
                                 "coverage": round(float(np.average(cov_any[m], weights=w[m])) * scale, 2)})

    # Why a party tops the top-three measure: its national mean position and first/second/third shares.
    ppos = pd.DataFrame([{"party": p, "mean_position": round(float(np.average(pos[keep, col[p]], weights=w[keep])), 3),
                          **{f"pct_rank{r}": round(float(np.average(pos[keep, col[p]] == r, weights=w[keep])) * 100, 2)
                             for r in (1, 2, 3)}} for p in LEFT_RIGHT])
    ppos["pct_top3"] = ppos[["pct_rank1", "pct_rank2", "pct_rank3"]].sum(axis=1).round(2)
    ppos.to_csv(OUT / "senate_fit_party_positions.csv", index=False)

    boot = bootstrap(state, w, keep, states, chambers, col, {"top3": fit1.astype(float), "mean_position": pos})
    boot.to_csv(OUT / "senate_fit_bootstrap_diffs.csv", index=False)

    summ = pd.DataFrame(rows)
    summ.to_csv(OUT / "senate_fit_summary.csv", index=False)
    write_bundle(summ)
    pd.DataFrame(by_state).to_csv(OUT / "senate_fit_by_state.csv", index=False)
    pd.DataFrame(party_nat).to_csv(OUT / "senate_fit_party_national.csv", index=False)

    print(f"voters: {keep.sum():,} respondents in 50 states (DC {int((~keep).sum())} dropped); "
          f"turnout-weighted total {w[keep].sum():,.1f}")
    print(f"fusion pair vs split rule on its resample shares: {len(mismatch)} states differ {mismatch}")
    pd.set_option("display.width", 200)
    print(summ.to_string(index=False))
    print(ppos.to_string(index=False))
    print(boot.to_string(index=False))


if __name__ == "__main__":
    if "--bundle" in sys.argv:
        print(f"wrote {write_bundle(pd.read_csv(OUT / 'senate_fit_summary.csv'))}")
    else:
        main()
