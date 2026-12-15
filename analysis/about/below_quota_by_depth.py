"""Seats elected below the Droop quota, by ballot depth.

Provenance: committed outputs only, no pipeline reruns. House STV, double-magnitude map,
rawMulti (pure_multi) field, 5% turnout stop. Generated 2026-12-15.
  District source: data/outputs/pure_multi_turnout_l5[_top{3,5,7,10}]/house/stv_representation_by_district.csv
    column below_quota_seats (rank-all is the folder with no _topN suffix); 154 districts each.
  Cross-check: viz/public/data/housePartyList.json  [depth]['double']['5']['byState'][fips]['belowQuota']['stv']
    (percent of the state's seats, depth keys full/top3/top5/top7/top10) and
    viz/src/data/houseDepthNational.json [depth]['double']['5']['national']['belowQuota']['stv'] (percent of 873).
  DC = state_fips 11 (one 2-seat district, 11-01).
Run: python3 analysis/about/below_quota_by_depth.py
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_suffix(".csv")
DEPTHS = [("top3", "_top3", "top3"), ("top5", "_top5", "top5"),
          ("top7", "_top7", "top7"), ("top10", "_top10", "top10"), ("rank-all", "", "full")]

pl = json.load(open(ROOT / "viz/public/data/housePartyList.json"))
nat = json.load(open(ROOT / "viz/src/data/houseDepthNational.json"))

rows = []
for label, suffix, key in DEPTHS:
    f = ROOT / f"data/outputs/pure_multi_turnout_l5{suffix}/house/stv_representation_by_district.csv"
    d = pd.read_csv(f, dtype={"district_id": str})
    by_state = pl[key]["double"]["5"]["byState"]
    pl_state_seats = sum(round(s["belowQuota"]["stv"] / 100 * s["totalSeats"]) for s in by_state.values())
    for scope, dd in (("with DC", d), ("DC dropped", d[d.state_fips != 11])):
        seats, nd = int(dd.seat_count.sum()), len(dd)
        bq, nbq = int(dd.below_quota_seats.sum()), int((dd.below_quota_seats > 0).sum())
        rows.append(dict(
            depth=label, scope=scope, total_seats=seats, districts=nd,
            below_quota_seats=bq, below_quota_seat_pct=round(100 * bq / seats, 2),
            districts_with_below_quota=nbq, districts_with_below_quota_pct=round(100 * nbq / nd, 2),
            benchmark_one_per_district_pct=round(100 * nd / seats, 2),
            payload_housePartyList_national_pct=pl[key]["double"]["5"]["national"]["belowQuota"]["stv"],
            payload_houseDepthNational_national_pct=nat[key]["double"]["5"]["national"]["belowQuota"]["stv"],
            payload_byState_implied_seats=pl_state_seats if scope == "with DC" else None))

out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
print(out.to_string(index=False))
