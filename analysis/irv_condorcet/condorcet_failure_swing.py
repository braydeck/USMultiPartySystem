"""How big is each Senate Condorcet failure, and does it shrink with fewer parties?

A Condorcet failure: IRV elects a finalist whom another finalist (the Condorcet winner) beats head to
head. Two questions, both at turnout stop 5 (the app default), DC left out:

1. Swing. Distance in factor space between the IRV winner and the Condorcet winner, on the app's one
   position scale (party z = weighted-centred / weighted SD of all adults, keyed FS_F* columns), and
   each winner's distance from the state's electorate centre (turnout-weighted mean voter, same scale).
2. Field size. Failure count in every dissolved field (all 510 combinations, one to eight parties out),
   grouped by how many parties remain.

Inputs (all committed or built by the pipeline):
  viz/src/data/senateCondorcetTurnoutL5.json, senateIrvRoundsTurnoutL5.json  full-field head-to-heads, IRV
  viz/src/data/clusterProfiles.json                                          party z on the four factors
  data/processed/efa_factor_scores.csv, turnout_propensity.csv               voters, weights, turnout
  data/dissolve_store/<key>/senateCondorcet.json, senateIrvRounds.json        dissolved fields (gitignored)
Outputs: data/outputs/condorcet_failures/{by_state.csv, by_dissolve.csv}; summary to stdout.
Deterministic; no randomness.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
STOP = "5"
FACTORS = ["F1", "F2", "F4", "F5"]
FACTOR_NAMES = {"F1": "security", "F2": "government trust", "F4": "culture", "F5": "economy"}
OUT = ROOT / "data/outputs/condorcet_failures"


def load(path: Path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def failures(cond: dict, irv: dict) -> tuple[list[dict], int]:
    """Per state with a Condorcet winner: the failure rows, and how many states had a winner."""
    rows, with_winner = [], 0
    for fips, s in cond["states"].items():
        if fips == "11" or fips not in irv["states"]:
            continue
        cands = {c for m in s["matchups"] for c in (m["candidateA"], m["candidateB"])}
        wins: dict[str, int] = {}
        for m in s["matchups"]:
            wins[m["winner"]] = wins.get(m["winner"], 0) + 1
        cw = next((c for c in cands if wins.get(c, 0) == len(cands) - 1), None)
        if cw is None:
            continue
        with_winner += 1
        iw = irv["states"][fips]["winner"]
        if iw.split("_")[0] == cw.split("_")[0]:
            continue
        m = next(x for x in s["matchups"] if {x["candidateA"], x["candidateB"]} == {cw, iw})
        rows.append({"fips": fips, "abbr": s["abbr"], "irv": iw.split("_")[0], "cond": cw.split("_")[0],
                     "prefer_cond_pct": 50 + m["margin"] / 2})
    return rows, with_winner


def state_centres() -> pd.DataFrame:
    """Turnout-weighted mean voter per state at the stop, on the party-z scale."""
    efa = pd.read_csv(ROOT / "data/processed/efa_factor_scores.csv")
    turn = pd.read_csv(ROOT / "data/processed/turnout_propensity.csv")
    assert np.allclose(efa["caseid"].values, turn["caseid"].values), "files not row-aligned by caseid"
    post = efa["commonpostweight"].values
    lam = int(STOP) / 100
    w = post * (turn["turnout_cluster"].values + lam * (1 - turn["turnout_cluster"].values))
    out = {}
    for f in FACTORS:
        x = efa[f"FS_{f}"].values
        mu = np.average(x, weights=post)
        sd = np.sqrt(np.average((x - mu) ** 2, weights=post))
        z = (x - mu) / sd
        out[f] = pd.Series(z * w).groupby(efa["inputstate"].astype(int)).sum() / pd.Series(w).groupby(efa["inputstate"].astype(int)).sum()
    df = pd.DataFrame(out)
    df.index = [f"{i:02d}" for i in df.index]
    return df


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = ROOT / "viz/src/data"
    cond = load(data / f"senateCondorcetTurnoutL{STOP}.json")
    irv = load(data / f"senateIrvRoundsTurnoutL{STOP}.json")
    party_z = {c["party"]: np.array([c[f"z_{f}"] for f in FACTORS]) for c in load(data / "clusterProfiles.json")}
    centres = state_centres()

    rows, n_with = failures(cond, irv)
    for r in rows:
        a, b, c = party_z[r["irv"]], party_z[r["cond"]], centres.loc[r["fips"], FACTORS].values
        d = b - a
        r["swing_sd"] = float(np.linalg.norm(d))
        r["main_factor"] = FACTOR_NAMES[FACTORS[int(np.argmax(np.abs(d)))]]
        r["main_factor_sd"] = float(np.max(np.abs(d)))
        r["irv_from_centre_sd"] = float(np.linalg.norm(a - c))
        r["cond_from_centre_sd"] = float(np.linalg.norm(b - c))
    by_state = pd.DataFrame(rows).sort_values("swing_sd", ascending=False)
    by_state.to_csv(OUT / "by_state.csv", index=False)

    parties = list(party_z)
    pair_d = [np.linalg.norm(party_z[p] - party_z[q]) for i, p in enumerate(parties) for q in parties[i + 1:]]
    closer = int((by_state.cond_from_centre_sd < by_state.irv_from_centre_sd).sum())
    print(f"Stop {STOP}, full field: {len(by_state)} of {n_with} states fail.")
    print(f"  Swing (IRV winner to Condorcet winner, SD): median {by_state.swing_sd.median():.2f}, "
          f"range {by_state.swing_sd.min():.2f}-{by_state.swing_sd.max():.2f}; all party pairs median {np.median(pair_d):.2f}")
    print(f"  Condorcet winner closer to the state's electorate centre in {closer} of {len(by_state)}; "
          f"median distance IRV {by_state.irv_from_centre_sd.median():.2f} vs Condorcet {by_state.cond_from_centre_sd.median():.2f}")
    print("  Largest single-factor move:", by_state.main_factor.value_counts().to_dict())
    print(by_state[["abbr", "irv", "cond", "prefer_cond_pct", "swing_sd", "main_factor", "irv_from_centre_sd", "cond_from_centre_sd"]]
          .round(2).to_string(index=False))

    # Field size: every dissolved field at the same stop.
    store = ROOT / "data/dissolve_store"
    recs = [{"dissolved": "", "n_out": 0, "failures": len(by_state), "with_winner": n_with}]
    for d in sorted(p for p in store.iterdir() if p.is_dir() and not p.name.startswith("_")):
        out = d.name.split("_")[0].split("-")
        if not set(out) <= set(parties):
            continue
        c, i = load(d / "senateCondorcet.json")[STOP], load(d / "senateIrvRounds.json")[STOP]
        f, n = failures(c, i)
        recs.append({"dissolved": "-".join(out), "n_out": len(out), "failures": len(f), "with_winner": n})
    dz = pd.DataFrame(recs)
    dz["rate"] = dz.failures / dz.with_winner
    dz.to_csv(OUT / "by_dissolve.csv", index=False)
    print(f"\nDissolved fields read: {len(dz) - 1}")
    g = dz.groupby("n_out").agg(fields=("rate", "size"), median_fail=("failures", "median"),
                                min_fail=("failures", "min"), max_fail=("failures", "max"), median_rate=("rate", "median"))
    g.index = [f"{9 - k} parties" for k in g.index]
    print(g.round(2).to_string())
    print("\nOne party out:")
    print(dz[dz.n_out == 1].sort_values("failures")[["dissolved", "failures", "with_winner"]].to_string(index=False))


if __name__ == "__main__":
    main()
