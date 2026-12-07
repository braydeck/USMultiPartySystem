#!/usr/bin/env python3
"""Per-draw Party List seat counts, every map x turnout stop, on the re-clustering draws.

viz/src/data/partyListSeatRange.json keeps only lo/hi/expected/point per party. This reruns
analysis/bootstrap_partylist.py's own `load` and `allocate` (imported, not reimplemented) on the
same 1,000 cached fits (analysis/bootstrap/recluster.draw_first_choice) and saves every draw.
Draw -1 is the point estimate (published parties, full sample). Read-only on the repo.

Provenance: data/processed/{efa_factor_scores,typology_cluster_assignments,turnout_propensity}.csv
(n = 49,431 CES 2024), data/outputs/canonical*/{ballots_checkpoint.parquet,district_apportionment.csv},
data/bootstrap_cache/recluster_k9_four (fits of 2026-11-04). Resample seeds 42 + draw.

  python3 analysis/theory_checks/list_per_draw.py --draws 1000 --procs 3
"""
import argparse
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "analysis"))
OUT = Path(__file__).resolve().parent / "outputs" / "list_per_draw.csv"

_D = {}


def _init():
    import bootstrap_partylist as bp
    _D["bp"] = bp
    _D["maps"] = {m: bp.load(m) for m in bp.MAPS}


def _one(draw):
    bp = _D["bp"]
    from analysis.bootstrap import recluster as rc
    from analysis.bootstrap.contests import CLUSTER_TO_PARTY
    rows = []
    if draw < 0:
        fc = turn = None
    else:
        fc, turn, idx = rc.draw_first_choice(draw)
    for m, d in _D["maps"].items():
        ix = np.arange(len(d["base_w"])) if draw < 0 else idx
        for pct, suffix in bp.STOPS:
            seats = bp.allocate(d, ix, pct / 100.0, fc, turn)
            rows += [(draw, m, suffix, CLUSTER_TO_PARTY[k], int(seats[k])) for k in CLUSTER_TO_PARTY]
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
    t0, rows = time.time(), []
    with mp.Pool(a.procs, initializer=_init) as pool:
        for i, r in enumerate(pool.imap(_one, [-1] + list(range(a.draws)), chunksize=4)):
            rows += r
            if i % 100 == 0:
                print(f"  {i} in {time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows, columns=["draw", "map", "stop", "party", "seats"]).to_csv(OUT, index=False)
    print(f"wrote {OUT} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
