"""Re-measure two Senate figures after the Droop quota change (V/(S+1)+1 -> V/(S+1)+1e-6).

Provenance
  Source: viz/src/data/senateCondorcetTurnoutL5.json, senateIrvRoundsTurnoutL5.json (full-sample
  Senate finals, rank-7 winnow, turnout stop 5) and uncertaintyTurnoutL5.json (1,000 re-clustering
  bootstrap draws, stop 5). Working tree (rebuilt 2026-12-10/11 on the new quota) versus git HEAD
  (c04278ba payloads, 2026-12-08, old quota). Electorate: 49,431 CES 2024 respondents.
Definitions reused, not redefined:
  1. Condorcet failures: failures() from analysis/irv_condorcet/condorcet_failure_swing.py (DC out,
     states with a Condorcet winner as the denominator), same as CondorcetFailureCard.tsx.
  2. Split gaps: delegations() in viz/src/lib/senateDelegations.ts (top-two resample win-share gap,
     in points; split when gap <= SPLIT_THRESHOLD_PP). Empty-stretch rule from memory
     senate-split-cutoff.md: the cutoff should fall where neither IRV nor RP has a state gap.
Deterministic; no randomness (seed 42 noted for convention only).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "analysis/irv_condorcet"))
from condorcet_failure_swing import failures  # noqa: E402

OUT = Path(__file__).resolve().parent
DATA = "viz/src/data"
CUT = 21.0
SEED = 42


def load(rel: str, rev: str | None):
    if rev is None:
        return json.loads((ROOT / rel).read_text())
    return json.loads(subprocess.check_output(["git", "-C", str(ROOT), "show", f"{rev}:{rel}"]))


def cycles(cond: dict) -> list[str]:
    out = []
    for fips, s in cond["states"].items():
        if fips == "11":
            continue
        cands = {c for m in s["matchups"] for c in (m["candidateA"], m["candidateB"])}
        wins: dict[str, int] = {}
        for m in s["matchups"]:
            wins[m["winner"]] = wins.get(m["winner"], 0) + 1
        if not any(wins.get(c, 0) == len(cands) - 1 for c in cands):
            out.append(s["abbr"])
    return out


def gaps(states: dict) -> pd.DataFrame:
    rows = []
    for fips, st in states.items():
        ranked = sorted(st["dist"].items(), key=lambda kv: -kv[1])
        top = ranked[0]
        run = ranked[1] if len(ranked) > 1 else (None, 0.0)
        rows.append({"fips": fips, "top": top[0], "topPct": top[1] * 100, "runner": run[0],
                     "gapPP": (top[1] - run[1]) * 100, "modal": st["modal"]})
    return pd.DataFrame(rows).sort_values("gapPP").reset_index(drop=True)


def summarise(rev: str | None) -> dict:
    tag = "HEAD" if rev else "working"
    cond = load(f"{DATA}/senateCondorcetTurnoutL5.json", rev)
    irv = load(f"{DATA}/senateIrvRoundsTurnoutL5.json", rev)
    u = load(f"{DATA}/uncertaintyTurnoutL5.json", rev)
    rows, n_with = failures(cond, irv)
    abbr = {f: s["abbr"] for f, s in cond["states"].items()}
    res = {"tag": tag, "fail": len(rows), "with_winner": n_with, "cycles": cycles(cond),
           "fail_states": sorted(f"{r['abbr']}:{r['irv']}->{r['cond']}" for r in rows)}

    g = {m: gaps(u["senate"][m]["states"]) for m in ("irv", "cond")}
    for m, df in g.items():
        df["abbr"] = df.fips.map(abbr)
        df.to_csv(OUT / f"gaps_{m}_{tag}.csv", index=False)
    for scope, drop in (("all51", None), ("noDC", "11")):
        both = []
        for m, df in g.items():
            d = df[df.fips != drop] if drop else df
            below = d[d.gapPP <= CUT + 1e-9].gapPP
            above = d[d.gapPP > CUT + 1e-9].gapPP
            res[f"{m}_{scope}"] = {"n": len(d), "split": len(below), "max_below": round(below.max(), 2),
                                   "min_above": round(above.min(), 2)}
            both.append((below.max(), above.min()))
        res[f"empty_{scope}"] = (round(max(b for b, _ in both), 2), round(min(a for _, a in both), 2))
    c = g["cond"]
    res["cond_split_states"] = sorted(c[c.gapPP <= CUT + 1e-9].abbr)
    i = g["irv"]
    res["irv_split_states"] = sorted(i[i.gapPP <= CUT + 1e-9].abbr)
    # Bootstrap modal IRV vs Condorcet winner, DC out (memory: "modal winners differ in 18 of 50").
    mi = {f: s["modal"] for f, s in u["senate"]["irv"]["states"].items() if f != "11"}
    mc = {f: s["modal"] for f, s in u["senate"]["cond"]["states"].items() if f != "11"}
    res["modal_differ"] = (sum(mi[f] != mc[f] for f in mi), len(mi))
    # Chamber seats under the split rule, DC out (app default), per method.
    for m, df in g.items():
        d = df[df.fips != "11"]
        seats: dict[str, int] = {}
        for _, r in d.iterrows():
            for p in ([r.top, r.runner] if r.gapPP <= CUT + 1e-9 and r.runner else [r.top, r.top]):
                seats[p] = seats.get(p, 0) + 1
        res[f"seats_{m}"] = dict(sorted(seats.items(), key=lambda kv: -kv[1]))
    # Full-sample IRV winners, DC out.
    res["irv_winners"] = {abbr[f]: s["winner"].split("_")[0] for f, s in irv["states"].items()}
    return res


def main() -> None:
    cur, old = summarise(None), summarise("HEAD")
    for r in (old, cur):
        print(f"\n== {r['tag']} ==")
        print(f"Condorcet failures: {r['fail']} of {r['with_winner']} (DC out); cycles: {r['cycles']}")
        print("  ", ", ".join(r["fail_states"]))
        for k in ("irv_all51", "cond_all51", "irv_noDC", "cond_noDC"):
            print(f"  {k}: {r[k]}")
        print(f"  empty stretch for both rules, all 51: {r['empty_all51']}; DC out: {r['empty_noDC']}")
        print(f"  RP split states: {r['cond_split_states']}")
        print(f"  IRV split states: {r['irv_split_states']}")
        print(f"  seats (DC out) IRV {r['seats_irv']}; RP {r['seats_cond']}")
        print(f"  bootstrap modal winners differ IRV vs RP: {r['modal_differ'][0]} of {r['modal_differ'][1]}")
    changed = {s: (old["irv_winners"][s], w) for s, w in cur["irv_winners"].items() if old["irv_winners"].get(s) != w}
    print(f"\nFull-sample IRV winner changes HEAD -> working: {changed}")
    pd.DataFrame([{k: (json.dumps(v) if isinstance(v, (list, dict, tuple)) else v) for k, v in r.items()}
                  for r in (old, cur)]).to_csv(OUT / "summary.csv", index=False)


if __name__ == "__main__":
    main()
