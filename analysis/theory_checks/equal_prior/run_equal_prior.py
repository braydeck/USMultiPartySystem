#!/usr/bin/env python3
"""Headline results with ballots ranked by the equal-prior likelihood instead of the DPGMM posterior.

Today a ballot ranks parties by p_k ∝ π_k · N(x | μ_k, Σ_k). Option (b) ranks by
p'_k ∝ p_k / π_k, renormalized over the nine live slots: same component shapes, no mixing weight.
Only the ballots change. Each respondent's `cluster` (argmax p) and therefore their cluster turnout
and the descriptive party centroids stay on p.

Provenance
  data/processed/typology_cluster_assignments.csv  n = 49,431 CES 2024 respondents, typology of
      2026-11-04 (analysis/efa/pipeline/dpgmm_clustering.py, seed 52); prob_cluster_0..9 positional,
      slot 4 empty. π_k = unweighted mean of prob_cluster_k (a seed-52 refit matched it to 0.0003,
      analysis/theory_checks/party_size_prior.py).
  data/processed/efa_factor_scores.csv, turnout_propensity.csv, voter_county_fips.csv and the
      committed House maps under data/outputs/canonical*, read through the pipeline runners.
  Committed payloads used for the parity check: viz/public/data/housePartyList.json,
      viz/public/data/generalDepth.json, viz/public/data/primaryDepth.json,
      viz/src/data/pureMultiSenate{IRV,Condorcet}TurnoutL5.json, viz/src/data/houseStateMap.json
      (electors = double-map seats + 2).

Elections (no pipeline code edited, no random draws; the runners are deterministic and break ties
by pipeline/tiebreak.py):
  House   analysis/consolidation/house_runner._child, unchanged, called in a spawned process with its
          scratch directory kept so the district file can be read for seats won below quota.
  Senate, primary, general
          the path of pipeline/build_dissolve_scenarios.run_combo cut to the app defaults (5% stop,
          top-7 ballots): stand-in typology, ballots and state profiles swapped in through
          analysis/bootstrap/inject.resampled_inputs; run_pure_multi_senate.main(ballot_depth=7),
          run_pure_multi_primary.main and run_pure_multi_presidential.main with BALLOT_DEPTH=7;
          payloads built by viz/scripts/prepare_data.py's own builders.
Each run first reproduces the committed payloads from the saved posteriors (asserted), then reruns
with p'.

  python3 analysis/theory_checks/equal_prior/run_equal_prior.py | tee analysis/theory_checks/equal_prior/outputs/equal_prior.log
(~10 s on 6 processes.) Writes outputs/equal_prior.json beside this file.
"""
import contextlib
import io
import json
import multiprocessing as mp
import os
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
PROCESSED = BASE / "data" / "processed"
OUT = HERE / "outputs"
WORK = HERE / "_work"  # inside the repo: the reused builders print paths relative to it
PROB_COLS = [f"prob_cluster_{k}" for k in range(10)]
STOP, DEPTH = 5, 7
MAPS = ["double", "triple"]
DC_FIPS = "11"
SEED = 42  # convention; nothing here draws random numbers


def posteriors():
    typ = pd.read_csv(PROCESSED / "typology_cluster_assignments.csv")
    P = typ[PROB_COLS].to_numpy(np.float64)
    sys.path.insert(0, str(BASE / "pipeline"))
    from party_codes import LIVE_CLUSTERS
    live = sorted(LIVE_CLUSTERS)
    pi = P[:, live].mean(axis=0)
    Q = np.zeros_like(P)
    Q[:, live] = P[:, live] / pi
    Q /= Q.sum(axis=1, keepdims=True)
    return typ, P, Q, dict(zip(live, pi))


def _quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


# ── House: house_runner._child with its scratch directory kept ───────────────

def house_job(args):
    P_path, keep, slate_p = args
    t0 = time.time()
    sys.path[:0] = [str(BASE / "analysis" / "consolidation")]
    import house_runner as hr
    keep = Path(keep)
    keep.mkdir(parents=True, exist_ok=True)
    hr.tempfile = types.SimpleNamespace(mkdtemp=lambda prefix="": str(keep))
    hr.shutil = types.SimpleNamespace(rmtree=lambda *a, **k: None)
    if slate_p:
        # Sensitivity: slate sizes from the district shares under p, ballots under p'. The runner
        # sizes slates from the same posterior matrix it ranks by, so record the p-run's district
        # shares (one call per district, in district order) and replay them in the p' run.
        os.environ["TURNOUT_WEIGHT"] = "1"
        os.environ["TURNOUT_LAMBDA"] = "0"
        sys.path[:0] = [str(BASE / "pipeline" / "pure_only"), str(BASE / "pipeline"),
                        str(BASE / "analysis"), str(BASE)]
        import run_pure_multi_house_stv as hou
        real, tape = hou.build_district_candidates, []
        hou.build_district_candidates = lambda sh, n: (tape.append((sh, n)), real(sh, n))[1]
        hr._child((None, [], MAPS, DEPTH, STOP))
        shutil.rmtree(keep, ignore_errors=True)
        keep.mkdir(parents=True)
        replay = iter(tape)

        def from_tape(sh, n):
            p_sh, p_n = next(replay)
            assert p_n == n
            return real(p_sh, n)
        hou.build_district_candidates = from_tape
    seats = hr._child((P_path, [], MAPS, DEPTH, STOP))
    if slate_p:
        assert next(replay, None) is None, "district order differs between the p and p' runs"
    for m in MAPS:
        d = pd.read_csv(keep / f"{m}_top{DEPTH}" / "house" / "stv_representation_by_district.csv")
        seats[m]["below_quota"] = int(d["below_quota_seats"].sum())
        seats[m]["districts"] = int(len(d))
        res = pd.read_csv(keep / f"{m}_top{DEPTH}" / "house" / "stv_results_by_district.csv")
        cols = [c for c in res.columns if c.startswith("elected_")]
        seats[m]["by_district"] = {str(r["district_id"]): {k: int(v) for k, v in pd.Series([r[c] for c in cols]).dropna().value_counts().items()}
                                   for _, r in res.iterrows()}
    shutil.rmtree(keep, ignore_errors=True)
    seats["seconds"] = round(time.time() - t0, 1)
    return seats


# ── Senate, primary, general: run_combo's path at the defaults ───────────────

def statewide_job(args):
    P_path, keep, slate_p = args
    t0 = time.time()
    os.environ["TURNOUT_WEIGHT"] = "1"
    os.environ["TURNOUT_LAMBDA"] = "0"
    sys.path[:0] = [str(BASE / "pipeline" / "pure_only"), str(BASE / "pipeline"),
                    str(BASE / "viz" / "scripts"), str(BASE / "analysis"), str(BASE)]
    import party_codes as pc
    import turnout_weights as tw
    import generate_pure_multi_ballots as gb
    import run_pure_multi_senate as sen
    import run_pure_multi_primary as prim
    import run_pure_multi_presidential as pres
    import prepare_data as pdm
    from analysis.bootstrap.inject import resampled_inputs, ballots_path

    captured = {}
    pdm.write_json = lambda data, name: captured.__setitem__(name, data)

    def cap(fn, *a, **k):
        captured.clear()
        _quiet(fn, *a, **k)
        return next(iter(captured.values()))

    ws = Path(keep)
    ws.mkdir(parents=True, exist_ok=True)
    timing = {}
    try:
        typ = pd.read_csv(PROCESSED / "typology_cluster_assignments.csv")
        efa = pd.read_csv(PROCESSED / "efa_factor_scores.csv")
        P_saved = typ[PROB_COLS].to_numpy(np.float64)
        P = P_saved if P_path is None else np.load(P_path)
        # Ballot posteriors only; `cluster` stays argmax p (membership, turnout, centroids).
        typ[PROB_COLS] = P
        t1 = time.time()
        ballots = gb.build_ballot_df(gb.generate_ballots(gb.compute_candidate_scores_prob(P), None))
        # The Senate sizes each party's slate from the profiles' prob_cluster_k state shares; the
        # sensitivity run keeps those on p.
        profiles = gb.build_state_profiles(ballots, P_saved if slate_p else P, efa["inputstate"].values,
                                           efa["commonpostweight"].values)
        timing["ballots"] = round(time.time() - t1, 1)
        subs = {}
        for real, df, keep_index in (
                (PROCESSED / "typology_cluster_assignments.csv", typ, False),
                (ballots_path("pure_multi"), ballots, True),
                (BASE / "data" / "outputs" / "pure_multi" / "state_candidate_profiles.csv", profiles, False)):
            subs[real] = ws / f"in_{real.name}"
            df.to_csv(subs[real], index=keep_index)
        tree = ws / "data" / "outputs" / f"pure_multi_turnout_l{STOP}"
        d7 = tree.parent / (tree.name + f"_top{DEPTH}")

        with resampled_inputs(np.arange(len(typ)), extra_paths=(ballots_path("pure_multi"),), substitutes=subs):
            tw.TURNOUT_LAMBDA = STOP / 100.0
            tw._cache = None
            w = efa["commonpostweight"].to_numpy(np.float64) * tw.turnout_multiplier(len(efa))
            first = ballots["rank_1"].str.rsplit("_", n=1).str[0].to_numpy()
            fc = {p: round(100 * w[first == p].sum() / w.sum(), 2) for p in pc.LEFT_RIGHT}

            t1 = time.time()
            sen.OUTPUT_DIR = tree / "senate"
            _quiet(sen.main, ballot_depth=DEPTH)
            timing["senate"] = round(time.time() - t1, 1)

            t1 = time.time()
            os.environ["BALLOT_DEPTH"] = str(DEPTH)
            prim.OUTPUT_DIR = tree
            _quiet(prim.main)
            timing["primary"] = round(time.time() - t1, 1)
            t1 = time.time()
            pres.OUTPUT_DIR = tree / "irv"
            pres.PRIMARY_PATH = tree / "primary_results_2028.csv"
            _quiet(pres.main)
            os.environ["BALLOT_DEPTH"] = "0"
            timing["general"] = round(time.time() - t1, 1)

            senate = {}
            pdm.write_json = lambda data, name: senate.__setitem__(name, data)
            _quiet(pdm.build_pure_multi_senate, src_dir=d7, cond_name="c", irv_name="i")
            pdm.write_json = lambda data, name: captured.__setitem__(name, data)
            general = cap(pdm.build_raw_multi_presidential_election, d7, "x")
            primary = cap(pdm.build_pure_multi_primary, d7, "x")
        timing["total"] = round(time.time() - t0, 1)
        return {"first_choice": fc, "senate_irv": senate["i"], "senate_condorcet": senate["c"],
                "general": general, "primary": primary, "seconds": timing}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def _dispatch(job):
    kind, args = job
    return (house_job if kind == "house" else statewide_job)(args)


# ── summaries ────────────────────────────────────────────────────────────────

def enp(seats: dict) -> float:
    s = np.array([v for v in seats.values() if v], dtype=float)
    s /= s.sum()
    return round(float(1 / (s ** 2).sum()), 2)


def senate_by_state(rows):
    return {r["stateFips"]: (r["stateAbbr"], r["senatorParty"]) for r in rows}


def senate_totals(by_state, drop_dc):
    out = {}
    for fips, (_, party) in by_state.items():
        if drop_dc and fips == DC_FIPS:
            continue
        out[party] = out.get(party, 0) + 2
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def electors(general):
    ev = {f: e["totalSeats"] + 2 for f, e in
          json.loads((BASE / "viz/src/data/houseStateMap.json").read_text()).items()}
    out = {}
    for method, key in (("irv", "winner"), ("condorcet", "condorcetWinner")):
        tot = {}
        for fips, s in general["irvStateWinners"].items():
            p = s[key].split("_")[0]
            tot[p] = tot.get(p, 0) + ev[fips]
        out[method] = dict(sorted(tot.items(), key=lambda kv: -kv[1]))
    out["total"] = sum(ev[f] for f in general["irvStateWinners"])
    return out


def finalists(primary):
    last = primary["stagesOrder"][-1]
    return sorted(c["party"] for c in primary["candidates"]
                  if c["stages"].get(last, {}).get("status") in ("surviving", "winner", "elected"))


def h2h(general):
    return {f"{m['candidateA'].split('_')[0]}-{m['candidateB'].split('_')[0]}":
            {"a_pct": m["aWinsPct"], "winner": m["winner"].split("_")[0]} for m in general["condorcetMatchups"]}


def main():
    t_all = time.time()
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    typ, P, Q, pi = posteriors()
    names = {k: v for k, v in __import__("party_codes").CLUSTER_TO_PARTY.items()}
    q_path = WORK / "Q.npy"
    np.save(q_path, Q)
    jobs = [("house", (None, str(WORK / "house_p"), False)),
            ("house", (str(q_path), str(WORK / "house_q"), False)),
            ("house", (str(q_path), str(WORK / "house_qs"), True)),
            ("state", (None, str(WORK / "state_p"), False)),
            ("state", (str(q_path), str(WORK / "state_q"), False)),
            ("state", (str(q_path), str(WORK / "state_qs"), True))]
    with mp.get_context("spawn").Pool(6, maxtasksperchild=1) as pool:
        hp, hq, hqs, sp, sq, sqs = pool.map(_dispatch, jobs)
    shutil.rmtree(WORK, ignore_errors=True)

    # parity with the committed payloads (saved posteriors)
    hpl = json.loads((BASE / "viz/public/data/housePartyList.json").read_text())[f"top{DEPTH}"]
    gd = json.loads((BASE / "viz/public/data/generalDepth.json").read_text())[f"top{DEPTH}"][str(STOP)]
    pdp = json.loads((BASE / "viz/public/data/primaryDepth.json").read_text())[f"top{DEPTH}"]["primary"][str(STOP)]
    src = lambda n: json.loads((BASE / "viz/src/data" / f"{n}TurnoutL{STOP}.json").read_text())
    parity = {}
    for m in MAPS:
        nat = hpl[m][str(STOP)]["national"]
        parity[f"house_{m}_stv"] = hp[m]["stv"] == nat["stvSeats"]
        parity[f"house_{m}_list"] = hp[m]["list"] == nat["listSeats"]
        parity[f"house_{m}_below_quota_pct"] = round(hp[m]["below_quota"] / sum(hp[m]["stv"].values()) * 100, 2) == nat["belowQuota"]["stv"]
    parity["first_choice_vs_housePartyList_voteShare"] = sp["first_choice"] == {
        p: v for p, v in hpl["double"][str(STOP)]["national"]["voteShare"].items()}
    parity["senate_irv"] = sp["senate_irv"] == src("pureMultiSenateIRV")
    parity["senate_condorcet"] = sp["senate_condorcet"] == src("pureMultiSenateCondorcet")
    parity["general"] = sp["general"] == gd
    parity["primary"] = sp["primary"] == pdp
    print("parity with committed payloads:", json.dumps(parity, indent=1))
    assert all(parity.values()), "a path does not reproduce the committed defaults"

    res = {"stop": STOP, "depth": DEPTH, "pi": {names[k]: round(v, 5) for k, v in pi.items()},
           "parity": parity, "current": {}, "equal_prior": {}, "equal_prior_slates_on_p": {}}
    for tag, h, s in (("current", hp, sp), ("equal_prior", hq, sq), ("equal_prior_slates_on_p", hqs, sqs)):
        r = res[tag]
        r["first_choice_pct"] = s["first_choice"]
        r["house"] = {m: {"stv": h[m]["stv"], "list": h[m]["list"], "enp_stv": enp(h[m]["stv"]),
                          "enp_list": enp(h[m]["list"]), "below_quota_seats": h[m]["below_quota"],
                          "total": sum(h[m]["stv"].values())} for m in MAPS}
        r["senate"] = {}
        for meth in ("irv", "condorcet"):
            bs = senate_by_state(s[f"senate_{meth}"])
            r["senate"][meth] = {"by_state": {f: v[1] for f, v in sorted(bs.items())},
                                 "abbr": {f: v[0] for f, v in bs.items()},
                                 "seats_with_dc": senate_totals(bs, False),
                                 "seats_without_dc": senate_totals(bs, True)}
        g = s["general"]
        r["presidency"] = {"finalists": finalists(s["primary"]),
                           "irv_winner": g["irvWinner"].split("_")[0],
                           "condorcet_winner": (g["condorcetWinner"] or "none").split("_")[0],
                           "irv_rounds": [{c["code"].split("_")[0]: c["pct"] for c in rd["candidates"]}
                                          for rd in g["irvRounds"]],
                           "head_to_head": h2h(g), "electors": electors(g)}
        r["seconds"] = {"house_both_maps": h["seconds"], **s["seconds"]}
    cur = res["current"]["senate"]
    res["senate_changes"] = {
        meth: [{"state": cur[meth]["abbr"][f], "fips": f, "current": cur[meth]["by_state"][f],
                "equal_prior": res["equal_prior"]["senate"][meth]["by_state"][f],
                "equal_prior_slates_on_p": res["equal_prior_slates_on_p"]["senate"][meth]["by_state"][f]}
               for f in cur[meth]["by_state"]
               if len({res[t]["senate"][meth]["by_state"][f] for t in ("current", "equal_prior",
                                                                       "equal_prior_slates_on_p")}) > 1]
        for meth in ("irv", "condorcet")}
    res["wall_seconds"] = round(time.time() - t_all, 1)
    (OUT / "equal_prior.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("pi", "senate_changes", "wall_seconds")}))
    for tag in ("current", "equal_prior", "equal_prior_slates_on_p"):
        r = res[tag]
        print(f"\n== {tag} ==")
        print("first choice:", r["first_choice_pct"])
        for m in MAPS:
            print(m, r["house"][m])
        for meth in ("irv", "condorcet"):
            print("senate", meth, r["senate"][meth]["seats_with_dc"], r["senate"][meth]["seats_without_dc"])
        print("presidency:", {k: v for k, v in r["presidency"].items() if k != "irv_rounds"})
        print("seconds:", r["seconds"])


if __name__ == "__main__":
    main()
