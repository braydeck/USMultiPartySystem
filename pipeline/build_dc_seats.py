#!/usr/bin/env python3
"""
build_dc_seats.py
-----------------
DC's House seats in every House configuration, so the app can drop them when DC is not a state
(the default). Every House payload is built with DC as a state; this reads DC's own row out of
each one's per-state results.

Inputs (all written by the house pipeline, all carry `byState`):
  viz/public/data/housePartyList.json   STV and party-list seats, depth x magnitude x turnout stop
  viz/public/data/houseMmp.json         MMP seats, magnitude x turnout stop
  viz/public/data/houseReserve.json     reserve tier on STV or list, depth x magnitude x turnout stop
  viz/src/data/fdDistrictStvResults{,Triple}Turnout{,L5..L30}.json   crossover field's STV districts
Output:
  viz/src/data/dcHouseSeats.json        {system: {depth: {magnitude: {stop: {"seats": {party: n},
                                         "tier": density tier of DC's district}}}}}; MMP has no
                                         depth level ("all"), nor does the crossover
                                         field ("crossover", rank-7 STV only)

No randomness; a pure read of committed payloads.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PUB = BASE / "viz/public/data"
SRC = BASE / "viz/src/data"
STOPS = ["0", "5", "10", "15", "20", "25", "30"]
OUT = BASE / "viz/src/data/dcHouseSeats.json"
DC = "11"


def nonzero(d: dict) -> dict:
    return {p: n for p, n in sorted(d.items()) if n}


def dc_tier(cell: dict) -> str | None:
    """Density tier of DC's district(s), lower case to match the payloads' tier keys."""
    rows = cell.get("districts", {}).get(DC, [])
    if isinstance(rows, dict):  # keyed by district id
        rows = list(rows.values())
    tiers = {str(r.get("densityTier", "")).lower() for r in rows if r.get("densityTier")}
    return tiers.pop() if len(tiers) == 1 else None


def main() -> None:
    out: dict = {"stv": {}, "list": {}, "mmp": {"all": {}}, "reserveStv": {}, "reserveList": {}, "crossover": {"all": {}}}
    pl = json.loads((PUB / "housePartyList.json").read_text())
    for depth, mags in pl.items():
        for mag, stops in mags.items():
            for stop, cell in stops.items():
                st = cell["byState"][DC]
                tier = dc_tier(cell)
                for sysk, key in (("stv", "stvSeats"), ("list", "listSeats")):
                    out[sysk].setdefault(depth, {}).setdefault(mag, {})[stop] = {"seats": nonzero(st[key]), "tier": tier}
    mmp = json.loads((PUB / "houseMmp.json").read_text())
    for mag, stops in mmp.items():
        for stop, cell in stops.items():
            st = cell["byState"][DC]
            out["mmp"]["all"].setdefault(mag, {})[stop] = {
                "seats": nonzero(st["mmpSeats"]), "districtSeats": nonzero(st["districtSeats"]),
                "districts": st.get("districtCount", 1), "tier": dc_tier(cell)}
    res = json.loads((PUB / "houseReserve.json").read_text())
    for depth, mags in res.items():
        for mag, stops in mags.items():
            for stop, cell in stops.items():
                st = cell["byState"][DC]
                for sysk, pre in (("reserveStv", "stv"), ("reserveList", "list")):
                    out[sysk].setdefault(depth, {}).setdefault(mag, {})[stop] = {
                        "seats": nonzero(st[f"{pre}Seats"]),
                        "districtSeats": nonzero(st.get(f"{pre}DistrictSeats", {})),
                        "reserveSeats": nonzero(st.get(f"{pre}ReserveSeats", {})),
                        "tier": dc_tier(cell)}
    for mag, tag in (("double", ""), ("triple", "Triple")):
        for stop in STOPS:
            rows = json.loads((SRC / f"fdDistrictStvResults{tag}Turnout{'' if stop == '0' else 'L' + stop}.json").read_text())[DC]
            seats: dict = {}
            for r in rows:
                for cand in r["elected"]:
                    p = cand.split("_")[0]
                    seats[p] = seats.get(p, 0) + 1
            tiers = {str(r.get("densityTier", "")).lower() for r in rows if r.get("densityTier")}
            out["crossover"]["all"].setdefault(mag, {})[stop] = {
                "seats": nonzero(seats), "tier": tiers.pop() if len(tiers) == 1 else None}
    OUT.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True) + "\n")
    print(f"wrote {OUT.relative_to(BASE)} ({OUT.stat().st_size / 1e3:.1f} kB)")


if __name__ == "__main__":
    main()
