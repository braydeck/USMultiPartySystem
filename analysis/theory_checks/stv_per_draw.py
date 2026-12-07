#!/usr/bin/env python3
"""Per-draw House STV seat counts at one turnout stop, for every map x depth the app offers.

The committed STV ranges (viz/public/data/houseSeatRanges.json, viz/src/data/uncertainty*.json)
keep only lo/hi/expected per party, so standard deviations across draws need the draws again.
This reruns analysis/bootstrap/contests.run_house_draw (the function bootstrap_house.py calls)
on the same 1,000 cached re-clustering fits (data/bootstrap_cache/recluster_k9_four, fit
2026-11-04) and saves the per-draw seats instead of summarising them. Read-only on the repo:
every pipeline run writes to a temp dir; output goes to analysis/theory_checks/outputs/.

Provenance: data/processed/{efa_factor_scores,typology_cluster_assignments,turnout_propensity,
voter_county_fips}.csv (n = 49,431 CES 2024 respondents), data/outputs/canonical*/ apportionment
and checkpoints. Draw d uses stratified_indices(state, seed = 42 + d), as bootstrap_house.py does.

  python3 analysis/theory_checks/stv_per_draw.py --stop 5 --draws 1000 --procs 8
"""
import argparse
import multiprocessing as mp
import sys
import time
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[2]
OUTDIR = Path(__file__).resolve().parent / "outputs"


def _configs():
    if str(BASE) not in sys.path:
        sys.path.insert(0, str(BASE))
    from analysis.bootstrap.contests import HOUSE_DEPTHS, HOUSE_MAPS
    return [(m, d) for m in HOUSE_MAPS for d in HOUSE_DEPTHS]  # includes double/top7


def _work(args):
    seed, lam, observed = args
    if str(BASE) not in sys.path:
        sys.path.insert(0, str(BASE))
    from analysis.bootstrap.contests import run_house_draw
    try:
        return run_house_draw(seed=seed, lam=lam, configs=_configs(), observed=observed)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}", "seed": seed}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stop", type=int, default=5)
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    lam = a.stop / 100.0
    jobs = [(0, lam, True)] + [(42 + d, lam, False) for d in range(a.draws)]
    t0 = time.time()
    rows = []
    with mp.Pool(a.procs) as pool:
        for i, r in enumerate(pool.imap(_work, jobs, chunksize=1)):
            if "error" in r:
                raise RuntimeError(r)
            draw = -1 if i == 0 else i - 1  # -1 = observed anchor (published parties, full sample)
            for key, seats in r["house"].items():
                for party, s in seats.items():
                    rows.append({"draw": draw, "config": key, "party": party, "seats": s})
            if i % 50 == 0:
                print(f"  {i}/{len(jobs)} in {time.time() - t0:.0f}s", flush=True)
    out = OUTDIR / f"stv_per_draw_L{a.stop}.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"wrote {out} ({len(jobs)} runs, {time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
