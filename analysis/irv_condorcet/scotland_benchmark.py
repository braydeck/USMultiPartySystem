"""IRV versus Condorcet on real multi-party ranked ballots: Scottish council wards, 2007-2022.

Scottish wards elect three or four councillors by STV from fields of four to seven parties, so they
are the closest real counterpart to the model's five-finalist Senate races. Each ward's ballots are
counted as single-winner contests at the PARTY level, the model's definition of a failure (the IRV
winner's party differs from the Condorcet winner's party):

  - a ballot's party order is the order in which it first reaches each party; every Independent
    counts as its own party (Scottish independents run as individuals, not a slate);
  - "all parties": IRV and ranked pairs over every party in the ward;
  - "top five": the same over the ward's five largest parties by first preference, the model's
    finalist count, with ballots projected onto them.

Each is counted as cast (unranked parties tied at the bottom, exhausted ballots drop out of IRV)
and with truncated ballots completed from same-first-preference donors (rcv_measures, seed 42).
Rates by first-preference effective number of candidates (ENC) and by parties in the contest, with
Beta(1,1) posterior medians and 95% credible intervals, set beside the model's Senate finals at stop
5 (full field and all 510 dissolved fields).

Source: David McCune's cast vote records via MGGG, github.com/mggg/scot-elex (1,070 wards with party
labels; 30 by-elections without labels set aside by the source). Cloned to data/raw/irv_real/scot/.
Output: data/outputs/condorcet_failures/scotland.csv; summary to stdout.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/australia"))
sys.path.insert(0, str(ROOT / "analysis/irv_condorcet"))
import rcv_measures as M  # noqa: E402
from condorcet_failure_swing import load, failures  # noqa: E402

SCOT = ROOT / "data/raw/irv_real/scot"
OUT = ROOT / "data/outputs/condorcet_failures"
ENC_BINS = [0, 2, 2.5, 3, 3.5, 4, 4.5, 9]


def read_ward(path: Path):
    """(party ballots as tuples of party indices, counts, party labels, ward name)."""
    rows = list(csv.reader(path.open(encoding="utf-8", errors="replace")))
    n_cand = int(rows[0][0])
    ballots, counts, i = [], [], 1
    while i < len(rows) and rows[i] and not rows[i][0].startswith("Candidate"):
        vals = [v for v in rows[i] if v.strip()]
        if vals:
            counts.append(float(vals[0]))
            ballots.append([int(v) - 1 for v in vals[1:]])
        i += 1
    cands = [r for r in rows[i:i + n_cand]]
    ward = rows[i + n_cand][0] if len(rows) > i + n_cand and rows[i + n_cand] else path.stem
    party_of = []
    for k, r in enumerate(cands):
        m = re.search(r"\(([^()]*)\)\s*$", r[2] if len(r) > 2 else "")
        abbr = m.group(1) if m else f"?{k}"
        party_of.append(f"Ind#{k}" if abbr.lower().startswith("ind") or abbr == "" else abbr)
    labels = sorted(set(party_of), key=party_of.index)
    pidx = {p: j for j, p in enumerate(labels)}
    party_ballots = []
    for b in ballots:
        seen, order = set(), []
        for c in b:
            if 0 <= c < n_cand:
                p = pidx[party_of[c]]
                if p not in seen:
                    seen.add(p)
                    order.append(p)
        party_ballots.append(tuple(order))
    return party_ballots, np.array(counts), labels, ward


def contest(ballots, counts, n: int, completed: bool):
    keys, cnt = M.aggregate(ballots, counts)
    rank = M.rank_matrix(keys, n)
    if completed:
        rank, cnt, _, _ = M.complete_by_resampling(rank, cnt, np.random.default_rng(M.SEED))
    fp = M.first_preferences(rank, cnt)
    iw, _ = M.irv(rank, cnt)
    P = M.pairwise(rank, cnt)
    cw = M.condorcet_winner(P)
    rp = M.ranked_pairs(P)
    return {"enc": M.effective_candidates(fp), "irv": iw, "rp": rp, "cycle": cw is None, "diverge": iw != rp}


def project(ballots, keep: list[int]):
    remap = {p: j for j, p in enumerate(keep)}
    return [tuple(remap[p] for p in b if p in remap) for b in ballots]


def scotland() -> pd.DataFrame:
    files = sorted(p for d in SCOT.glob("*_seats") for p in d.glob("*.csv"))
    recs = []
    for f in files:
        ballots, counts, labels, ward = read_ward(f)
        n = len(labels)
        keys, cnt = M.aggregate(ballots, counts)
        fp = M.first_preferences(M.rank_matrix(keys, n), cnt)
        top5 = [int(j) for j in np.argsort(-fp, kind="stable")[:5]]
        for version, completed in (("as cast", False), ("completed", True)):
            for scope, (b, k) in (("all parties", (ballots, n)), ("top five", (project(ballots, top5), len(top5)))):
                r = contest(b, counts, k, completed)
                recs.append({"file": f.stem, "year": re.search(r"_(\d{4})_", f.stem).group(1), "ward": ward,
                             "version": version, "scope": scope, "parties": k, **r})
    return pd.DataFrame(recs)


def model() -> pd.DataFrame:
    """Every model Senate final at stop 5: full field and the 510 dissolved fields."""
    def rows(cond, irv, field):
        fail = {r["fips"] for r in failures(cond, irv)[0]}
        out = []
        for f, s in irv["states"].items():
            if f == "11":
                continue
            r0 = [c for c in s["rounds"][0]["candidates"] if c["pct"] > 0]
            sh = np.array([c["pct"] for c in r0]) / 100
            out.append({"field": field, "parties": len({c["party"] for c in r0}),
                        "enc": float(1 / np.sum(sh ** 2)), "diverge": f in fail})
        return out
    data = ROOT / "viz/src/data"
    recs = rows(load(data / "senateCondorcetTurnoutL5.json"), load(data / "senateIrvRoundsTurnoutL5.json"), "full")
    for d in sorted(p for p in (ROOT / "data/dissolve_store").iterdir() if p.is_dir() and not p.name.startswith("_")):
        recs += rows(load(d / "senateCondorcet.json")["5"], load(d / "senateIrvRounds.json")["5"], d.name.split("_")[0])
    return pd.DataFrame(recs)


def rate(g: pd.Series) -> str:
    k, n = int(g.sum()), len(g)
    lo, md, hi = beta.ppf([0.025, 0.5, 0.975], k + 1, n - k + 1)
    return f"{k}/{n}, {md * 100:.1f}% [{lo * 100:.1f}-{hi * 100:.1f}]"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sc = scotland()
    sc.to_csv(OUT / "scotland.csv", index=False)
    md = model()
    print(f"Scotland: {sc.file.nunique()} wards. Parties per ward: median {sc[sc.scope == 'all parties'].parties.median():.0f}.")
    for (scope, version), g in sc.groupby(["scope", "version"]):
        print(f"\n{scope}, {version}: {rate(g.diverge)}; cycles {int(g.cycle.sum())}; ENC median {g.enc.median():.2f}")
        print(g.groupby(pd.cut(g.enc, ENC_BINS, right=False), observed=True).diverge.agg(rate).to_string())
    full = md[md.field == "full"]
    print(f"\nModel, full field: {int(full.diverge.sum())}/{len(full)}; ENC median {full.enc.median():.2f}")
    print("Model, all 511 fields pooled (state races share voters, so descriptive):")
    print(md.groupby(pd.cut(md.enc, ENC_BINS, right=False), observed=True).diverge.agg(rate).to_string())


if __name__ == "__main__":
    main()
