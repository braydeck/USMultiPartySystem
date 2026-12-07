#!/usr/bin/env python3
"""Two slate-size rules under the hybrid ballot, alone and together, against hybrid with slates on p.

Ballot throughout: the hybrid (rank 1 = argmax p, ranks 2+ by pooled Mahalanobis distance;
run_hybrid_ballots.py). Baseline: slates sized on p, as the runners size them today.
  house_turnout  House slates sized from district mean p under the turnout-scaled count weights
                 (commonpostweight x cluster turnout at the 5% stop) instead of the population
                 weights the runner uses (run_pure_multi_house_stv.py:441). Same
                 n_candidates_for_district rule.
  senate_droop   Senate slates sized by n_candidates_for_district(state share, 5) instead of the
                 12% / 5% / 1% thresholds (run_pure_multi_senate.py:53, applied only in
                 build_state_candidates; build_state_profiles writes the shares and applies no
                 threshold). State share = population-weighted mean p, as today. Parties with a zero
                 share field no one, as in the House builder.
  both           the two together.
No pipeline file is edited. House: the p run's district shares are recorded and replayed into the
hybrid run (run_equal_prior.py's slates-on-p mechanism); for house_turnout the recording run reads a
stand-in EFA file whose commonpostweight is multiplied by the 5%-stop turnout multiplier, so its
population-weighted district means are the count-weighted means. Senate: build_state_candidates is
replaced in the spawned process.

Also measured: the turnout-weighted mean number of distinct parties among a voter's first seven
ranked candidates (House double map), read off the depth-7 ballots each district's STV count gets.

Provenance as run_equal_prior.py / run_hybrid_ballots.py (CES 2024, n = 49,431, typology of
2026-11-04). Deterministic, no random draws.

  python3 analysis/theory_checks/equal_prior/run_slate_rules.py | tee analysis/theory_checks/equal_prior/outputs/slate_rules.log
Writes outputs/slate_rules.json.
"""
import json
import multiprocessing as mp
import os
import shutil
import sys
import time
import types
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "consolidation")]
import run_equal_prior as rep  # noqa: E402
import run_hybrid_ballots as hb  # noqa: E402

BASE = rep.BASE
WORK = HERE / "_work_slates"
SENATE_SEATS = 5


def _paths():
    os.environ["TURNOUT_WEIGHT"] = "1"
    os.environ["TURNOUT_LAMBDA"] = "0"
    sys.path[:0] = [str(BASE / "pipeline" / "pure_only"), str(BASE / "pipeline"),
                    str(BASE / "viz" / "scripts"), str(BASE / "analysis"), str(BASE)]


def house_job(args):
    """slates: None (slates from the ballot matrix), 'pop' (on p, today's weights) or 'count'."""
    P_path, keep, slates = args
    t0 = time.time()
    _paths()
    import house_runner as hr
    import run_pure_multi_house_stv as hou
    keep = Path(keep)
    keep.mkdir(parents=True, exist_ok=True)
    hr.tempfile = types.SimpleNamespace(mkdtemp=lambda prefix="": str(keep))
    hr.shutil = types.SimpleNamespace(rmtree=lambda *a, **k: None)
    real_build, real_stv, real_efa = hou.build_district_candidates, hou.run_stv, hou.EFA_PATH

    reach = {}

    def stv_spy(ballots, weights, codes, n_seats, lot_label=None, **kw):
        # called twice per district; the second call gets the depth-7 ballots and overwrites the first
        party = np.vectorize(lambda c: c.rsplit("_", 1)[0])(np.asarray(ballots[:, :7], dtype=object))
        s = np.sort(party, axis=1)
        distinct = 1 + (s[:, 1:] != s[:, :-1]).sum(axis=1)
        reach[lot_label] = (float((distinct * weights).sum()), float(weights.sum()))
        return real_stv(ballots, weights, codes, n_seats, lot_label=lot_label, **kw)
    hou.run_stv = stv_spy

    if slates == "count":
        efa = pd.read_csv(real_efa)
        tp = pd.read_csv(BASE / "data" / "processed" / "turnout_propensity.csv")
        assert np.array_equal(efa.caseid.values, tp.caseid.values)
        t = tp["turnout_cluster"].to_numpy(np.float64)
        efa["commonpostweight"] = efa["commonpostweight"] * (t + rep.STOP / 100 * (1 - t))
        count_efa = keep / "efa_countweighted.csv"
        efa.to_csv(count_efa, index=False)

    out = {}
    for m in rep.MAPS:
        fielded = []
        if slates:
            tape = []
            hou.build_district_candidates = lambda sh, n: (tape.append((sh, n)), real_build(sh, n))[1]
            if slates == "count":
                hou.EFA_PATH = count_efa
            hr._child((None, [], [m], rep.DEPTH, rep.STOP))
            hou.EFA_PATH = real_efa
            replay = iter(tape)

            def from_tape(sh, n):
                p_sh, p_n = next(replay)
                assert p_n == n
                c = real_build(p_sh, n)
                fielded.append(pd.Series([x["party"] for x in c]).value_counts().to_dict())
                return c
            hou.build_district_candidates = from_tape
        else:
            def spy(sh, n):
                c = real_build(sh, n)
                fielded.append(pd.Series([x["party"] for x in c]).value_counts().to_dict())
                return c
            hou.build_district_candidates = spy
        reach.clear()
        seats = hr._child((P_path, [], [m], rep.DEPTH, rep.STOP))[m]
        if slates:
            assert next(replay, None) is None
        res = pd.read_csv(keep / f"{m}_top{rep.DEPTH}" / "house" / "stv_results_by_district.csv")
        cols = [c for c in res.columns if c.startswith("elected_")]
        seats["by_district"] = {str(r["district_id"]): {k: int(v) for k, v in pd.Series([r[c] for c in cols]).dropna().value_counts().items()}
                                for _, r in res.iterrows()}
        seats["below_quota"] = int(pd.read_csv(keep / f"{m}_top{rep.DEPTH}" / "house" /
                                               "stv_representation_by_district.csv")["below_quota_seats"].sum())
        seats["fielded"] =[{k: int(v) for k, v in f.items()} for f in fielded]
        seats["reach_depth7"] = round(sum(a for a, _ in reach.values()) / sum(b for _, b in reach.values()), 3)
        out[m] = seats
    shutil.rmtree(keep, ignore_errors=True)
    out["seconds"] = round(time.time() - t0, 1)
    return out


def droop_state_candidates(cluster_shares: dict) -> list:
    import run_pure_multi_house_stv as hou
    import run_pure_multi_senate as sen
    cands = []
    for party, k_cl in sen.PARTY_CLUSTER.items():
        share = cluster_shares.get(f"prob_cluster_{k_cl}", 0.0)
        if share <= 0:
            continue
        k = hou.n_candidates_for_district(share, SENATE_SEATS)
        for i, prom in enumerate(hou.prominence_weights(k), start=1):
            cands.append({"code": f"{party}_{i}", "party": party, "cluster": k_cl, "prominence": prom})
    return cands


def state_job(args):
    P_path, keep, slate_p, droop = args
    _paths()
    import run_pure_multi_senate as sen
    if droop:
        sen.build_state_candidates = droop_state_candidates
    return rep.statewide_job((P_path, keep, slate_p))


def _dispatch(job):
    kind, args = job
    return (house_job if kind == "house" else state_job)(args)


def senate_slates(P, efa):
    """Per state, party -> slate size under the 12/5/1 thresholds and under the 5-seat Droop rule,
    from the population-weighted mean p the runner reads off the state profiles."""
    _paths()
    import run_pure_multi_senate as sen
    w = efa["commonpostweight"].to_numpy(np.float64)
    st = efa["inputstate"].to_numpy()
    out = {}
    for f in np.unique(st):
        m = st == f
        sh = {f"prob_cluster_{k}": float(np.average(P[m, k], weights=w[m])) for k in range(10)}
        cnt = lambda cs: pd.Series([c["party"] for c in cs]).value_counts().to_dict() if cs else {}
        out[sen.FIPS_TO_ABBR.get(int(f), str(f))] = {"thresholds": cnt(sen.build_state_candidates(sh)),
                                                    "droop": cnt(droop_state_candidates(sh))}
    return out


def slate_diff(a: dict, b: dict) -> int:
    return sum(1 for p in set(a) | set(b) if a.get(p, 0) != b.get(p, 0))


def main():
    t0 = time.time()
    rep.OUT.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    typ, efa, mats = hb.matrices()
    hyb = str(WORK / "hybrid.npy")
    np.save(hyb, mats["hybrid"])
    variants = {"baseline": ("pop", False), "house_turnout": ("count", False),
                "senate_droop": ("pop", True), "both": ("count", True)}
    jobs = [("house", (None, str(WORK / "h_current"), None)), ("state", (None, str(WORK / "s_current"), False, False))]
    for v, (hs, droop) in variants.items():
        jobs += [("house", (hyb, str(WORK / f"h_{v}"), hs)), ("state", (hyb, str(WORK / f"s_{v}"), True, droop))]
    with mp.get_context("spawn").Pool(10, maxtasksperchild=1) as pool:
        out = pool.map(_dispatch, jobs)
    shutil.rmtree(WORK, ignore_errors=True)
    names = ["current"] + list(variants)
    H = {n: out[2 * i] for i, n in enumerate(names)}
    S = {n: out[2 * i + 1] for i, n in enumerate(names)}

    # parity on the saved posteriors
    hpl = json.loads((BASE / "viz/public/data/housePartyList.json").read_text())["top7"]
    gd = json.loads((BASE / "viz/public/data/generalDepth.json").read_text())["top7"]["5"]
    pdp = json.loads((BASE / "viz/public/data/primaryDepth.json").read_text())["top7"]["primary"]["5"]
    src = lambda n: json.loads((BASE / "viz/src/data" / f"{n}TurnoutL5.json").read_text())
    parity = {}
    for m in rep.MAPS:
        nat = hpl[m]["5"]["national"]
        parity[f"house_{m}_stv"] = H["current"][m]["stv"] == nat["stvSeats"]
        parity[f"house_{m}_list"] = H["current"][m]["list"] == nat["listSeats"]
    parity["senate_irv"] = S["current"]["senate_irv"] == src("pureMultiSenateIRV")
    parity["senate_condorcet"] = S["current"]["senate_condorcet"] == src("pureMultiSenateCondorcet")
    parity["general"] = S["current"]["general"] == gd
    parity["primary"] = S["current"]["primary"] == pdp
    # the baseline must reproduce run_hybrid_ballots.py's hybrid_slates_on_p
    prev = json.loads((rep.OUT / "hybrid_ballots.json").read_text())["ballots"]["hybrid_slates_on_p"]
    parity["baseline_equals_hybrid_slates_on_p"] = all(
        H["baseline"][m]["stv"] == prev["house"][m]["stv"] for m in rep.MAPS) and \
        rep.senate_totals(rep.senate_by_state(S["baseline"]["senate_irv"]), True) == prev["senate_seats_without_dc"]["irv"]
    print("parity:", parity)
    assert all(parity.values())

    sen_sl = senate_slates(mats["current"], efa)
    base = H["baseline"]
    res = {"parity": parity, "senate_slates": sen_sl, "variants": {}}
    bsen = {meth: rep.senate_by_state(S["baseline"][f"senate_{meth}"]) for meth in ("irv", "condorcet")}
    for n in names:
        h, s = H[n], S[n]
        r = {"house": {}, "presidency_equals_baseline": s["general"] == S["baseline"]["general"] and
             s["primary"] == S["baseline"]["primary"]}
        for m in rep.MAPS:
            same_len = len(h[m]["fielded"]) == len(base[m]["fielded"])
            r["house"][m] = {
                "stv": h[m]["stv"], "enp_stv": rep.enp(h[m]["stv"]), "list": h[m]["list"],
                "below_quota_seats": h[m]["below_quota"],
                "seats_changed_vs_baseline": hb.seats_changed(base[m]["by_district"], h[m]["by_district"]),
                "slates_changed_vs_baseline": sum(slate_diff(a, b) for a, b in zip(h[m]["fielded"], base[m]["fielded"])) if same_len else None,
                "districts_with_slate_change": sum(1 for a, b in zip(h[m]["fielded"], base[m]["fielded"]) if slate_diff(a, b)) if same_len else None,
                "candidates_fielded": sum(sum(f.values()) for f in h[m]["fielded"]),
                "district_party_slates": sum(len(f) for f in h[m]["fielded"]),
                "reach_depth7": h[m]["reach_depth7"]}
        sen = {meth: rep.senate_by_state(s[f"senate_{meth}"]) for meth in ("irv", "condorcet")}
        r["senate_changes_vs_baseline"] = {meth: [f"{bsen[meth][f][0]} {bsen[meth][f][1]}→{sen[meth][f][1]}"
                                                  for f in sorted(sen[meth]) if sen[meth][f][1] != bsen[meth][f][1]]
                                           for meth in sen}
        r["senate_seats_without_dc"] = {meth: rep.senate_totals(sen[meth], True) for meth in sen}
        r["presidency"] = {"irv_winner": s["general"]["irvWinner"].split("_")[0],
                           "condorcet_winner": (s["general"]["condorcetWinner"] or "none").split("_")[0],
                           "finalists": rep.finalists(s["primary"])}
        r["seconds"] = {"house": h["seconds"], **s["seconds"]}
        res["variants"][n] = r
    res["senate_slate_changes"] = {
        "party_slates_changed": sum(slate_diff(v["thresholds"], v["droop"]) for v in sen_sl.values()),
        "states_with_change": sum(1 for v in sen_sl.values() if slate_diff(v["thresholds"], v["droop"])),
        "candidates_thresholds": sum(sum(v["thresholds"].values()) for v in sen_sl.values()),
        "candidates_droop": sum(sum(v["droop"].values()) for v in sen_sl.values())}
    res["wall_seconds"] = round(time.time() - t0, 1)
    (rep.OUT / "slate_rules.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["senate_slate_changes"]))
    for n in names:
        print(f"\n== {n} ==")
        print(json.dumps({k: v for k, v in res["variants"][n].items()}, ensure_ascii=False))
    print("wall seconds:", res["wall_seconds"])


if __name__ == "__main__":
    main()
