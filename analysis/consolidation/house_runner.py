"""House STV and Party List seats for one set of posteriors, through the dissolve harness's path.

This follows pipeline/build_dissolve_scenarios.run_combo step for step, cut down to the two
contests the consolidation view needs (House STV and Party List, one ballot depth, one turnout
stop, the double and triple maps):
  1. drop the folded parties from party_codes in place, before any runner imports, so they field
     no candidates;
  2. write the posteriors into a stand-in typology file (`cluster` = argmax) and swap it in for
     data/processed/typology_cluster_assignments.csv with analysis/bootstrap/inject.resampled_inputs;
  3. run pipeline/pure_only/run_pure_multi_house_stv.main on the map's apportionment, checkpoint
     and county file (analysis/bootstrap/contests.HOUSE_MAPS) with tw.TURNOUT_LAMBDA set to the stop.
Party List is analysis/bootstrap_partylist.allocate on the same first choices: Sainte-Lague per
district from pipeline/build_house_partylist.sainte_lague, state vote vector for empty districts.
Ties follow pipeline/tiebreak.py inside the House runner. The House runner reads only the
typology and turnout files, so ballots and state profiles (which run_combo also rebuilds for the
Senate and presidency) are not needed here.

Each call runs in a fresh spawned process because party_codes and turnout_weights are module state.
"""
import contextlib
import io
import multiprocessing as mp
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[2]
PROCESSED = BASE / "data" / "processed"
PROB_COLS = [f"prob_cluster_{k}" for k in range(10)]
LIST_MAP = {"double": "double", "triple": "triple"}


def _quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def _child(args):
    P_path, dropped, maps, depth, part = args
    os.environ["TURNOUT_WEIGHT"] = "1"
    os.environ["TURNOUT_LAMBDA"] = "0"
    sys.path[:0] = [str(BASE / "pipeline" / "pure_only"), str(BASE / "pipeline"),
                    str(BASE / "analysis"), str(BASE)]
    import pandas as pd

    import party_codes as pc
    gone = {pc.PARTY_TO_CLUSTER[p] for p in dropped}
    pc.LIVE_CLUSTERS[:] = [k for k in pc.LIVE_CLUSTERS if k not in gone]
    for k in gone:
        del pc.PARTY_TO_CLUSTER[pc.CLUSTER_TO_PARTY.pop(k)]
    pc.PARTIES[:] = list(pc.CLUSTER_TO_PARTY.values())
    pc.LEFT_RIGHT[:] = [p for p in pc.LEFT_RIGHT if p not in dropped]
    pc.EMPTY_PARTIES[:] = [p for k, p in pc.ALL_PARTIES.items() if k not in pc.CLUSTER_TO_PARTY]

    import turnout_weights as tw
    import run_pure_multi_house_stv as hou
    from analysis.bootstrap.inject import resampled_inputs
    from analysis.bootstrap.contests import HOUSE_MAPS
    import bootstrap_partylist as bpl

    ws = Path(tempfile.mkdtemp(prefix="consolidation_"))
    try:
        typ = pd.read_csv(PROCESSED / "typology_cluster_assignments.csv")
        subs = None
        if P_path is not None:
            P = np.load(P_path)
            assert P.shape == (len(typ), 10)
            if gone:
                assert np.all(P[:, sorted(gone)] == 0), "a dropped party still holds posterior mass"
            typ[PROB_COLS] = P
            typ["cluster"] = P.argmax(axis=1).astype(float)
            standin = ws / "in_typology_cluster_assignments.csv"
            typ.to_csv(standin, index=False)
            subs = {PROCESSED / "typology_cluster_assignments.csv": standin}
        P = typ[PROB_COLS].values.astype(np.float64)
        onehot = np.zeros_like(P)
        onehot[np.arange(len(P)), P.argmax(axis=1)] = 1.0

        out = {}
        with resampled_inputs(np.arange(len(typ)), substitutes=subs):
            tw.TURNOUT_LAMBDA = part / 100.0
            tw._cache = None
            for map_key in maps:
                cfg = HOUSE_MAPS[map_key]
                run_out = ws / map_key / "house"
                _quiet(hou.main, apportionment_path=cfg["apport"], checkpoint_path=cfg["checkpoint"],
                       county_dist_path=cfg["county"], output_dir=run_out, label="CONSOLIDATION",
                       ballot_depth=depth)
                run_dir = run_out.parent.parent / (run_out.parent.name + f"_top{depth}") / run_out.name if depth else run_out
                hs = pd.read_csv(run_dir / "stv_seat_summary.csv")
                stv = {pc.ALL_PARTIES[int(r.party)]: int(r.NATIONAL) for r in hs.itertuples()}
                d = bpl.load(LIST_MAP[map_key])
                lst = bpl.allocate(d, np.arange(len(P)), part / 100.0, probs=onehot)
                lst = {pc.ALL_PARTIES[k]: int(v) for k, v in enumerate(lst) if v}
                out[map_key] = {"stv": stv, "list": lst}
        return out
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run_many(jobs, procs=4):
    """jobs: list of (P or None, dropped codes, maps). Returns results in job order."""
    tmp = Path(tempfile.mkdtemp(prefix="consolidation_P_"))
    try:
        args = []
        for i, (P, dropped, maps) in enumerate(jobs):
            path = None
            if P is not None:
                path = str(tmp / f"P{i}.npy")
                np.save(path, P)
            args.append((path, list(dropped), list(maps), 7, 5))
        ctx = mp.get_context("spawn")
        with ctx.Pool(min(procs, len(args)), maxtasksperchild=1) as pool:
            return pool.map(_child, args)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
